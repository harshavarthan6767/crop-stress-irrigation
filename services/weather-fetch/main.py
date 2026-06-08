import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional

import httpx
from aiokafka import AIOKafkaProducer
from fastapi import FastAPI, HTTPException
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Weather Fetch Service")

# Configuration
KAFKA_BROKER = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_WEATHER_TOPIC", "weather-forecast")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY", "your_api_key")
OPENWEATHER_BASE_URL = "https://api.openweathermap.org/data/2.5"

# Cache configuration
CACHE_TTL_MINUTES = int(os.getenv("WEATHER_CACHE_TTL_MIN", "30"))


class WeatherService:
    """Fetches weather data from OpenWeatherMap API"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.cache: Dict[str, Dict[str, Any]] = {}

    async def fetch_current_weather(self, lat: float, lon: float) -> Optional[Dict[str, Any]]:
        """Fetch current weather conditions"""
        cache_key = f"weather_{lat}_{lon}"

        # Check cache first
        if cache_key in self.cache:
            cached_data = self.cache[cache_key]
            age_minutes = (datetime.now(timezone.utc) - cached_data["cached_at"]).total_seconds() / 60
            if age_minutes < CACHE_TTL_MINUTES:
                logger.debug(f"Using cached weather for {lat}, {lon}")
                return cached_data["data"]

        try:
            # Call OpenWeatherMap API
            url = f"{OPENWEATHER_BASE_URL}/weather"
            params = {
                "lat": lat,
                "lon": lon,
                "appid": self.api_key,
                "units": "metric"  # Celsius
            }

            async with httpx.AsyncClient() as client:
                response = await client.get(url, params=params, timeout=10.0)

            if response.status_code != 200:
                logger.error(f"Weather API error: {response.status_code} - {response.text}")
                return None

            weather_data = response.json()

            # Extract relevant fields
            extracted = {
                "timestamp": datetime.fromtimestamp(weather_data["dt"]).isoformat(),
                "temp": weather_data["main"]["temp"],
                "feels_like": weather_data["main"]["feels_like"],
                "pressure": weather_data["main"]["pressure"],
                "humidity": weather_data["main"]["humidity"],
                "temp_min": weather_data["main"]["temp_min"],
                "temp_max": weather_data["main"]["temp_max"],
                "wind_speed": weather_data["wind"]["speed"],
                "wind_deg": weather_data["wind"]["deg"],
                "clouds": weather_data["clouds"]["all"],
                "rain_1h": weather_data.get("rain", {}).get("1h", 0.0),
                "visibility": weather_data.get("visibility", 0) / 1000,  # km
                "weather_main": weather_data["weather"][0]["main"],
                "weather_description": weather_data["weather"][0]["description"],
                "sunrise": datetime.fromtimestamp(weather_data["sys"]["sunrise"]).isoformat(),
                "sunset": datetime.fromtimestamp(weather_data["sys"]["sunset"]).isoformat(),
                "uvi": weather_data.get("uvi", 5.0)  # Mock UV index if not available
            }

            # Cache the result
            self.cache[cache_key] = {
                "data": extracted,
                "cached_at": datetime.now(timezone.utc)
            }

            logger.info(f"Fetched weather for {lat}, {lon}: {extracted['temp']}°C, humidity: {extracted['humidity']}%")
            return extracted

        except Exception as e:
            logger.error(f"Failed to fetch weather: {e}")
            return None

    async def fetch_forecast_24h(self, lat: float, lon: float) -> Optional[Dict[str, Any]]:
        """Fetch 24-hour weather forecast"""
        try:
            url = f"{OPENWEATHER_BASE_URL}/forecast"
            params = {
                "lat": lat,
                "lon": lon,
                "appid": self.api_key,
                "units": "metric",
                "cnt": 8  # Every 3 hours for 24 hours
            }

            async with httpx.AsyncClient() as client:
                response = await client.get(url, params=params, timeout=10.0)

            if response.status_code != 200:
                logger.error(f"Forecast API error: {response.status_code}")
                return None

            forecast_data = response.json()

            # Extract next 24 hours
            forecast_list = forecast_data["list"][:8]

            # Calculate aggregates
            temps = [f["main"]["temp"] for f in forecast_list]
            hums = [f["main"]["humidity"] for f in forecast_list]
            rains = [f.get("rain", {}).get("3h", 0) for f in forecast_list]

            extracted = {
                "timestamp_start": datetime.fromtimestamp(forecast_list[0]["dt"]).isoformat(),
                "timestamp_end": datetime.fromtimestamp(forecast_list[-1]["dt"]).isoformat(),
                "temp_min": min(temps),
                "temp_max": max(temps),
                "temp_avg": sum(temps) / len(temps),
                "humidity_avg": sum(hums) / len(hums),
                "precipitation_24h": sum(rains),
                "rain_probability": len([r for r in rains if r > 0]) / len(rains) * 100,
                "forecast_hours": 24,
                "forecast_count": len(forecast_list)
            }

            return extracted

        except Exception as e:
            logger.error(f"Failed to fetch forecast: {e}")
            return None


weather_service = WeatherService(OPENWEATHER_API_KEY)


class FarmLocation(BaseModel):
    """Farm location for weather fetch"""
    farm_id: str
    zone_id: Optional[str]
    lat: float
    lon: float


async def broadcast_weather(farm_id: str, zone_id: str, data: Dict[str, Any]):
    """Broadcast weather data to Kafka"""
    try:
        producer = AIOKafkaProducer(
            bootstrap_servers=KAFKA_BROKER,
            value_serializer=lambda v: json.dumps(v).encode()
        )

        await producer.start()

        message = {
            "farm_id": farm_id,
            "zone_id": zone_id,
            "weather": data,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "api_source": "openweathermap"
        }

        await producer.send_and_wait(KAFKA_TOPIC, message)
        await producer.stop()

        logger.info(f"Broadcast weather for {farm_id}/{zone_id}")

    except Exception as e:
        logger.error(f"Failed to broadcast weather: {e}")


@app.get("/health")
async def health():
    """Health check"""
    return {
        "status": "healthy",
        "cache_size": len(weather_service.cache),
        "cache_ttl_min": CACHE_TTL_MINUTES
    }


@app.get("/farms/{farm_id}/weather")
async def get_farm_weather(farm_id: str, lat: float, lon: float):
    """Fetch current weather for a farm"""
    weather = await weather_service.fetch_current_weather(lat, lon)

    if not weather:
        raise HTTPException(status_code=500, detail="Failed to fetch weather")

    # Also broadcast to Kafka
    await broadcast_weather(farm_id, "all-zones", weather)

    return weather


@app.get("/farms/{farm_id}/forecast")
async def get_farm_forecast(farm_id: str, lat: float, lon: float):
    """Fetch 24h forecast for a farm"""
    forecast = await weather_service.fetch_forecast_24h(lat, lon)

    if not forecast:
        raise HTTPException(status_code=500, detail="Failed to fetch forecast")

    return forecast


@app.on_event("startup")
async def startup_event():
    """Validate API key on startup"""
    if OPENWEATHER_API_KEY == "your_api_key":
        logger.warning("OpenWeatherMap API key not configured (using mock data)")
    else:
        logger.info("Weather fetch service started")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
