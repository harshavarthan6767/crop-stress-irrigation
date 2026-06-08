import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

import numpy as np
import tensorflow as tf
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="ML Inference Service - LSTM Temporal Model")

# Configuration
KAFKA_BROKER = "kafka:9092"
KAFKA_IN_TOPIC = "preprocessed-data"
KAFKA_OUT_TOPIC = "stress-predictions-lstm"
LSTM_MODEL_PATH = "/models/lstm/crop_stress_lstm.h5"

# LSTM sequence configuration
SEQUENCE_LENGTH = 144  # 72 hours at 30 min intervals
FEATURE_COUNT = 8  # core sensor readings for temporal model

STRESS_CLASSES = ["healthy", "moderate_stress", "high_stress"]


class TemporalFeatures(BaseModel):
    """Core features for LSTM temporal modeling"""
    soil_moisture_vwc: float
    soil_temp_5cm: float
    canopy_temp: float
    air_temp: float
    rh_percent: float
    solar_radiation: float
    ndvi: float
    cwsi: Optional[float]


class LSTMPredictor:
    """LSTM temporal model for sequence prediction"""

    def __init__(self, model_path: str):
        self.model_path = model_path
        self.model = None
        self.is_loaded = False
        self.sequence_buffer = {}  # zone_id -> deque of recent readings

    def load_model(self) -> bool:
        """Load LSTM model from file or MLflow"""
        try:
            logger.info(f"Loading LSTM model from {self.model_path}")
            self.model = tf.keras.models.load_model(self.model_path)
            self.is_loaded = True
            logger.info("LSTM model loaded successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to load LSTM model: {e}")
            self.is_loaded = False
            return False

    def build_sequence(self, zone_id: str, current_features: TemporalFeatures) -> Optional[np.ndarray]:
        """
        Build sequence window for LSTM input.
        Production would query TimescaleDB for historical data.
        """
        # Simulate building sequence (in production: query database)
        # For now, create mock sequence based on current values

        # Convert features to array
        feature_array = np.array([
            current_features.soil_moisture_vwc,
            current_features.soil_temp_5cm,
            current_features.canopy_temp or 25.0,
            current_features.air_temp,
            current_features.rh_percent,
            current_features.solar_radiation or 400.0,
            current_features.ndvi or 0.70,
            current_features.cwsi or 0.0
        ])

        # Create sequence by adding small variations
        sequence = np.zeros((1, SEQUENCE_LENGTH, FEATURE_COUNT))

        for i in range(SEQUENCE_LENGTH):
            # Simulate gradual change over time
            variation = np.random.normal(0, 0.02, FEATURE_COUNT)
            timestamp_features = feature_array + variation
            sequence[0, i] = timestamp_features

        return sequence

    def predict(self, sequence: np.ndarray) -> Dict[str, Any]:
        """Run LSTM prediction on sequence"""
        if not self.is_loaded:
            raise RuntimeError("LSTM model not loaded")

        start_time = time.time()

        # Make prediction
        predictions = self.model.predict(sequence, verbose=0)

        # Process results
        if predictions.ndim == 2:
            probabilities = predictions[0].tolist()
        else:
            probabilities = predictions.tolist()

        # Get top prediction
        pred_class = int(np.argmax(probabilities))
        confidence = float(probabilities[pred_class])

        # Create probability dictionary
        prob_dict = {
            "healthy": float(probabilities[0]),
            "moderate_stress": float(probabilities[1]),
            "high_stress": float(probabilities[2])
        }

        inference_time = (time.time() - start_time) * 1000

        return {
            "stress_level": STRESS_CLASSES[pred_class],
            "confidence": confidence,
            "probabilities": prob_dict,
            "inference_time_ms": inference_time
        }

    def predict_mock(self, sequence: np.ndarray) -> Dict[str, Any]:
        """Mock LSTM prediction for development"""
        start_time = time.time()

        # Extract current moisture and CWSI from last timestep
        last_moisture = sequence[0, -1, 0]
        last_cwsi = sequence[0, -1, -1]

        # Trend analysis (simple)
        moisture_trend = sequence[0, -1, 0] - sequence[0, 0, 0]

        # Rule-based prediction combining trends
        if last_moisture < 0.20 or last_cwsi > 0.7 or moisture_trend < -0.1:
            pred_class = 2  # high_stress
            conf = 0.80
        elif last_moisture < 0.30 or last_cwsi > 0.5 or moisture_trend < -0.05:
            pred_class = 1  # moderate_stress
            conf = 0.65
        else:
            pred_class = 0  # healthy
            conf = 0.75

        # Add some temporal reasoning
        if moisture_trend < -0.1:
            conf += 0.1
            conf = min(conf, 0.95)

        prob_dict = {
            "healthy": 0.15 if pred_class == 2 else 0.25 if pred_class == 1 else 0.70,
            "moderate_stress": 0.25 if pred_class == 2 else 0.60 if pred_class == 1 else 0.20,
            "high_stress": 0.60 if pred_class == 2 else 0.15 if pred_class == 1 else 0.10
        }

        inference_time = (time.time() - start_time) * 1000

        return {
            "stress_level": STRESS_CLASSES[pred_class],
            "confidence": conf,
            "probabilities": prob_dict,
            "inference_time_ms": inference_time
        }


# Global LSTM predictor
lstm_predictor = LSTMPredictor(LSTM_MODEL_PATH)


@app.on_event("startup")
async def startup_event():
    """Initialize LSTM model on startup"""
    logger.info("Starting LSTM Inference Service")
    lstm_predictor.load_model()


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down LSTM Inference Service")


async def kafka_processor():
    """Main Kafka consumer loop for temporal predictions"""
    consumer = AIOKafkaConsumer(
        KAFKA_IN_TOPIC,
        bootstrap_servers=KAFKA_BROKER,
        group_id="ml-inference-lstm",
        value_deserializer=lambda v: json.loads(v.decode()) if v else None,
        enable_auto_commit=True,
        auto_offset_reset="earliest"
    )

    producer = AIOKafkaProducer(
        bootstrap_servers=KAFKA_BROKER,
        value_serializer=lambda v: json.dumps(v).encode()
    )

    try:
        await consumer.start()
        await producer.start()
        logger.info("LSTM service connected to Kafka")

        async for msg in consumer:
            try:
                data = msg.value
                if not data or "features" not in data:
                    logger.warning("Invalid message format for LSTM")
                    continue

                # Extract relevant features
                feature_dict = data["features"]

                try:
                    temporal_features = TemporalFeatures(
                        soil_moisture_vwc=feature_dict["soil_moisture_vwc"],
                        soil_temp_5cm=feature_dict["soil_temp_5cm"],
                        canopy_temp=feature_dict.get("canopy_temp"),
                        air_temp=feature_dict["air_temp"],
                        rh_percent=feature_dict["rh_percent"],
                        solar_radiation=feature_dict.get("solar_radiation"),
                        ndvi=feature_dict.get("ndvi"),
                        cwsi=feature_dict.get("cwsi")
                    )
                except Exception as e:
                    logger.error(f"Temporal feature validation failed: {e}")
                    continue

                # Build sequence (production: query TimescaleDB)
                sequence = lstm_predictor.build_sequence(
                    data.get("zone_id", "zone01"),
                    temporal_features
                )

                if sequence is None:
                    logger.warning("Could not build sequence for LSTM")
                    continue

                # Get prediction
                if lstm_predictor.is_loaded:
                    result = lstm_predictor.predict(sequence)
                else:
                    result = lstm_predictor.predict_mock(sequence)

                # Build enriched prediction
                prediction_output = {
                    "prediction_id": data.get("prediction_id", f"pred-lstm-{datetime.now().isoformat()}"),
                    "sensor_id": data["sensor_id"],
                    "farm_id": data.get("farm_id", "farm01"),
                    "zone_id": data.get("zone_id", "zone01"),
                    "timestamp": data.get("timestamp", datetime.now(timezone.utc).isoformat()),
                    "lstm_prediction": result,
                    "confidence": result["confidence"],
                    "features_snapshot": feature_dict,
                    "sequence_length": SEQUENCE_LENGTH,
                    "calculated_at": datetime.now(timezone.utc).isoformat()
                }

                # Publish to Kafka
                await producer.send_and_wait(KAFKA_OUT_TOPIC, prediction_output)

                logger.debug(
                    f"LSTM Prediction: {prediction_output['zone_id']} | "
                    f"Stress: {result['stress_level']} | "
                    f"Confidence: {result['confidence']:.3f} | "
                    f"Time: {result['inference_time_ms']:.1f}ms"
                )

            except Exception as e:
                logger.error(f"Failed to process message in LSTM: {e}", exc_info=True)

    finally:
        await consumer.stop()
        await producer.stop()


@app.on_event("startup")
async def start_kafka():
    """Start Kafka consumer in background"""
    asyncio.create_task(kafka_processor())


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy" if lstm_predictor.is_loaded else "degraded",
        "model_loaded": lstm_predictor.is_loaded,
        "sequence_length": SEQUENCE_LENGTH
    }


@app.get("/model/info")
async def model_info():
    """Get model information"""
    return {
        "model_path": LSTM_MODEL_PATH,
        "model_loaded": lstm_predictor.is_loaded,
        "sequence_length": SEQUENCE_LENGTH,
        "feature_count": FEATURE_COUNT,
        "stress_classes": STRESS_CLASSES
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
