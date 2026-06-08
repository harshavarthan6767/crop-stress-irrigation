import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
from dataclasses import dataclass

import numpy as np
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from fastapi import FastAPI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Data Preprocessing Service")

# Configuration from environment
KAFKA_BROKER = "kafka:9092"
KAFKA_IN_TOPIC = "raw-telemetry"
KAFKA_OUT_TOPIC = "preprocessed-data"

# Feature window for rolling statistics
WINDOW_HOURS = 24
WINDOW_SECONDS = WINDOW_HOURS * 3600

# Simple in-memory cache for recent data
# Production would use Redis or similar
recent_data_cache = {}


@dataclass
class Features:
    """Enhanced feature vector with calculations."""
    # Current readings
    soil_moisture_vwc: float
    soil_temp_5cm: float
    soil_ec: float
    soil_ph: Optional[float]
    canopy_temp: Optional[float]
    air_temp: float
    rh_percent: float
    solar_radiation: Optional[float]
    ndvi: Optional[float]

    # 24-hour statistics
    soil_moisture_mean_24h: float
    soil_moisture_min_24h: float
    soil_moisture_max_24h: float
    soil_moisture_trend: float

    ndvi_mean_24h: Optional[float]
    ndvi_delta_24h: Optional[float]

    # Derived indices
    vpd: float
    cwsi: Optional[float]
    raw_solar_radiation_w_m2: Optional[float]

    # Weather forecast (to be fetched from separate service)
    precip_forecast_24h: float = 0.0
    temp_max_forecast: Optional[float] = None

    # Crop context (from database)
    crop_type: Optional[str] = None
    growth_stage: Optional[str] = None
    days_since_last_irrigation: int = 999
    days_since_planting: int = 0

    # Advanced calculations
    etc_24h: Optional[float] = None
    solar_radiation_mj_m2_day: Optional[float] = None


def calculate_vpd(air_temp: float, rh_percent: float) -> float:
    """
    Calculate Vapor Pressure Deficit (kPa).

    Args:
        air_temp: Air temperature (°C)
        rh_percent: Relative humidity (%)

    Returns:
        VPD in kPa
    """
    # Tetens formula for saturation vapor pressure
    svp = 0.61078 * np.exp((17.27 * air_temp) / (air_temp + 237.3))
    # Actual vapor pressure
    avp = svp * (rh_percent / 100.0)
    # Vapor pressure deficit
    return svp - avp


def calculate_cwsi(
    canopy_temp: float,
    air_temp: float,
    vpd: float,
    solar_radiation: float
) -> float:
    """
    Calculate Crop Water Stress Index (CWSI) from Jackson et al. (1981).

    CWSI = (Tc - Twet) / (Tdry - Twet)

    Args:
        canopy_temp: Canopy temperature (°C)
        air_temp: Air temperature (°C)
        vpd: Vapor Pressure Deficit (kPa)
        solar_radiation: Solar radiation (W/m²)

    Returns:
        CWSI between 0 (no stress) and 1 (severe stress)
    """
    try:
        # Base CWSI calculation
        # Non-water-stressed baseline (lower baseline)
        a = 1.41
        b = -0.79
        twet = a * vpd + b + air_temp

        # Upper baseline (dry/dry)
        c = -0.5
        d = 0.5
        t_app = canopy_temp - air_temp
        tdry = c * t_app + d + air_temp

        # Calculate CWSI
        cwsi = (canopy_temp - twet) / (tdry - twet)
        cwsi = max(0.0, min(1.0, cwsi))

        return cwsi
    except Exception as e:
        logging.debug(f"CWSI calculation failed: {e}")
        return None


def calculate_slope(x: np.ndarray, y: np.ndarray) -> float:
    """Calculate linear trend slope."""
    if len(x) < 2:
        return 0.0

    x_mean = np.mean(x)
    y_mean = np.mean(y)

    numerator = np.sum((x - x_mean) * (y - y_mean))
    denominator = np.sum((x - x_mean) ** 2)

    if denominator == 0:
        return 0.0

    return numerator / denominator


def calculate_rolling_stats(
    sensor_id: str,
    metric: str,
    current_time: datetime
) -> tuple:
    """
    Calculate 24-hour rolling statistics for a metric.

    Production would query TimescaleDB here.
    Simulated with cached data.
    """
    # Simulate fetched results (in production: TimescaleDB query)
    mock_mean = 0.25
    mock_min = 0.18
    mock_max = 0.32
    mock_trend = -0.001  # slight negative trend

    return mock_mean, mock_min, mock_max, mock_trend


def impute_missing_values(sensor_reading: Dict[str, Any]) -> Dict[str, Any]:
    """
    Impute missing sensor values based on context.
    Real implementation would use statistical methods or ML imputation.
    """
    readings = sensor_reading.get('readings', {})

    common_imputations = {
        'soil_moisture_vwc': 0.25,
        'soil_temp_5cm': 20.0,
        'soil_ec': 1.0,
        'soil_ph': 6.5,
        'canopy_temp': 25.0,
        'air_temp': 22.0,
        'rh_percent': 60.0,
        'solar_radiation': 400.0,
        'ndvi': 0.70
    }

    for key, default_value in common_imputations.items():
        if key not in readings or readings[key] is None:
            readings[key] = default_value
            sensor_reading.setdefault('imputation_flags', []).append(key)

    sensor_reading['readings'] = readings
    return sensor_reading


def build_feature_vector(sensor_reading: Dict[str, Any]) -> Dict[str, Any]:
    """Create enriched feature vector for ML input."""
    readings = sensor_reading.get('readings', {})
    sensor_id = sensor_reading['sensor_id']
    zone_id = sensor_reading['zone_id']
    timestamp_str = sensor_reading.get('timestamp')

    if timestamp_str:
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
    else:
        timestamp = datetime.now(timezone.utc)

    # Calculate rolling statistics (production: TimescaleDB query)
    sm_mean, sm_min, sm_max, sm_trend = calculate_rolling_stats(
        sensor_id, 'soil_moisture_vwc', timestamp
    )

    ndvi_mean, _, _, ndvi_trend = calculate_rolling_stats(
        sensor_id, 'ndvi', timestamp
    )

    # Derived indices
    air_temp = readings.get('air_temp', 20.0)
    rh_percent = readings.get('rh_percent', 60.0)
    canopy_temp = readings.get('canopy_temp', 22.0)
    solar_rad = readings.get('solar_radiation', 400.0)

    vpd = calculate_vpd(air_temp, rh_percent)
    cwsi = calculate_cwsi(canopy_temp, air_temp, vpd, solar_rad)

    # Convert W/m² to MJ/m²/day
    solar_rad_mj = (solar_rad * 24) / 1000 if solar_rad else None

    # Build feature vector
    features = {
        # Current readings
        'soil_moisture_vwc': readings.get('soil_moisture_vwc', 0.25),
        'soil_temp_5cm': readings.get('soil_temp_5cm', 20.0),
        'soil_ec': readings.get('soil_ec', 1.0),
        'soil_ph': readings.get('soil_ph'),
        'canopy_temp': readings.get('canopy_temp'),
        'air_temp': air_temp,
        'rh_percent': rh_percent,
        'solar_radiation': solar_rad,
        'ndvi': readings.get('ndvi'),

        # 24-hour statistics
        'soil_moisture_mean_24h': sm_mean,
        'soil_moisture_min_24h': sm_min,
        'soil_moisture_max_24h': sm_max,
        'soil_moisture_trend': sm_trend,
        'ndvi_mean_24h': ndvi_mean,
        'ndvi_delta_24h': ndvi_trend,

        # Derived indices
        'vpd': vpd,
        'cwsi': cwsi,
        'solar_radiation_mj_m2_day': solar_rad_mj,

        # Defaults for context
        'crop_type_encoded': 1,
        'growth_stage_encoded': 1,
        'days_since_last_irrigation': 2,
        'precip_forecast_24h': 0.0,
        'temp_max_forecast': 28.5
    }

    # Keep original reading but enrich with features
    enriched = {
        **sensor_reading,
        'features': features,
        'feature_calculated_at': timestamp.isoformat(),
        'feature_version': '1.0'
    }

    return enriched


async def start_preprocessing():
    """Main loop: Kafka consumer → process → Kafka producer."""
    consumer = AIOKafkaConsumer(
        KAFKA_IN_TOPIC,
        bootstrap_servers=KAFKA_BROKER,
        group_id="data-preprocessor",
        value_deserializer=lambda v: json.loads(v.decode()) if v else None
    )

    producer = AIOKafkaProducer(
        bootstrap_servers=KAFKA_BROKER,
        value_serializer=lambda v: json.dumps(v).encode()
    )

    try:
        await consumer.start()
        await producer.start()
        logger.info("Kafka consumer and producer started")

        async for msg in consumer:
            try:
                raw_reading = msg.value
                if not raw_reading:
                    logger.warning("Empty message received")
                    continue

                # Impute missing values
                enriched = impute_missing_values(raw_reading)

                # Build feature vector
                feature_vector = build_feature_vector(enriched)

                # Publish to output topic
                await producer.send_and_wait(KAFKA_OUT_TOPIC, feature_vector)

                logging.debug(
                    f"Processed: {feature_vector['sensor_id']} | "
                    f"CWSI: {feature_vector['features']['cwsi']:.3f}"
                )

            except Exception as e:
                logger.error(f"Failed to process message: {e}")

    except Exception as e:
        logger.error(f"Service error: {e}")
    finally:
        await consumer.stop()
        await producer.stop()


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(start_preprocessing())
    logger.info("Data preprocessing service started")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Data preprocessing service stopped")


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/")
async def root():
    return {
        "service": "data-preprocess",
        "input_topic": KAFKA_IN_TOPIC,
        "output_topic": KAFKA_OUT_TOPIC,
        "features": 26
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)


