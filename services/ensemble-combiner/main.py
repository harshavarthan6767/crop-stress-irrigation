import asyncio
import json
import logging
import time
from collections import deque
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from dataclasses import dataclass

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from fastapi import FastAPI
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Ensemble Combiner Service")

# Configuration
KAFKA_BROKER = "kafka:9092"
KAFKA_XGB_TOPIC = "stress-predictions-xgb"
KAFKA_LSTM_TOPIC = "stress-predictions-lstm"
KAFKA_OUT_TOPIC = "stress-predictions"

# Ensemble weights (from spec)
XGB_WEIGHT = 0.55
LSTM_WEIGHT = 0.45

# Buffer settings
PREDICTION_TIMEOUT_MS = 5000  # Wait up to 5s for both predictions
MAX_BUFFER_SIZE = 1000


@dataclass
class PredictionBuffer:
    """Buffer to hold XGBoost and LSTM predictions until both arrive"""
    xgb_prediction: Optional[Dict[str, Any]] = None
    lstm_prediction: Optional[Dict[str, Any]] = None
    first_arrived_at: Optional[datetime] = None
    zone_id: Optional[str] = None


class EnsembleCombiner:
    """Combines XGBoost and LSTM predictions with weighted voting"""

    def __init__(self, xgb_weight: float = 0.55, lstm_weight: float = 0.45):
        self.xgb_weight = xgb_weight
        self.lstm_weight = lstm_weight
        self.prediction_buffer: Dict[str, PredictionBuffer] = {}
        self.buffer_timestamps = deque()

    def add_prediction(self, prediction_type: str, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Add prediction to buffer. Returns combined result if both predictions received.

        Args:
            prediction_type: "xgb" or "lstm"
            message: Prediction message from upstream service

        Returns:
            Combined prediction if ready, None otherwise
        """
        zone_id = message.get("zone_id", "unknown")
        prediction_id = message.get("prediction_id", f"pred-{datetime.now().isoformat()}")

        # Initialize buffer for this prediction if needed
        if prediction_id not in self.prediction_buffer:
            self.prediction_buffer[prediction_id] = PredictionBuffer(
                zone_id=zone_id,
                first_arrived_at=datetime.now(timezone.utc)
            )
            self.buffer_timestamps.append((prediction_id, datetime.now(timezone.utc)))

        buffer = self.prediction_buffer[prediction_id]

        # Add the prediction
        if prediction_type == "xgb":
            buffer.xgb_prediction = message
        elif prediction_type == "lstm":
            buffer.lstm_prediction = message
        else:
            logger.error(f"Unknown prediction type: {prediction_type}")
            return None

        # Check if both predictions received
        if buffer.xgb_prediction and buffer.lstm_prediction:
            # Both predictions available - combine and clean up
            combined = self.combine_predictions(prediction_id, buffer)
            self._cleanup_prediction(prediction_id)
            return combined

        return None

    def combine_predictions(self, prediction_id: str, buffer: PredictionBuffer) -> Dict[str, Any]:
        """
        Combine XGBoost and LSTM predictions using weighted voting.

        Args:
            prediction_id: Unique prediction ID
            buffer: Prediction buffer with both XGB and LSTM results

        Returns:
            Combined prediction result
        """
        try:
            # Extract probabilities
            xgb_pred = buffer.xgb_prediction["xgb_prediction"]
            lstm_pred = buffer.lstm_prediction["lstm_prediction"]

            xgb_probs = np.array([
                xgb_pred["probabilities"]["healthy"],
                xgb_pred["probabilities"]["moderate_stress"],
                xgb_pred["probabilities"]["high_stress"]
            ])

            lstm_probs = np.array([
                lstm_pred["probabilities"]["healthy"],
                lstm_pred["probabilities"]["moderate_stress"],
                lstm_pred["probabilities"]["high_stress"]
            ])

            # Weighted ensemble
            ensemble_probs = self.xgb_weight * xgb_probs + self.lstm_weight * lstm_probs

            # Final prediction
            pred_class = int(np.argmax(ensemble_probs))
            confidence = float(ensemble_probs[pred_class])

            # Combine metadata
            combined = {
                "prediction_id": prediction_id,
                "zone_id": buffer.zone_id,
                "timestamp_xgb": buffer.xgb_prediction.get("timestamp"),
                "timestamp_lstm": buffer.lstm_prediction.get("timestamp"),
                "calculated_at": datetime.now(timezone.utc).isoformat(),

                # Final ensemble prediction
                "stress_level": ["healthy", "moderate_stress", "high_stress"][pred_class],
                "confidence": confidence,
                "probabilities": {
                    "healthy": float(ensemble_probs[0]),
                    "moderate_stress": float(ensemble_probs[1]),
                    "high_stress": float(ensemble_probs[2])
                },

                # Component predictions
                "xgb_prediction": xgb_pred,
                "lstm_prediction": lstm_pred,

                # Confidence breakdown
                "confidence_breakdown": {
                    "xgb_contribution": float(xgb_probs[pred_class] * self.xgb_weight),
                    "lstm_contribution": float(lstm_probs[pred_class] * self.lstm_weight),
                    "xgb_weight": self.xgb_weight,
                    "lstm_weight": self.lstm_weight
                },

                # Metadata
                "ensemble_weights": {
                    "xgb_weight": self.xgb_weight,
                    "lstm_weight": self.lstm_weight
                },
                "features_snapshot": buffer.xgb_prediction.get("features_snapshot", {}),
                "zone_id": buffer.xgb_prediction.get("zone_id", buffer.zone_id)
            }

            # Add disagreement flag if predictions differ significantly
            xgb_class = ["healthy", "moderate_stress", "high_stress"].index(xgb_pred["stress_level"])
            lstm_class = ["healthy", "moderate_stress", "high_stress"].index(lstm_pred["stress_level"])

            if abs(xgb_class - lstm_class) > 1:
                combined["warning"] = "High model disagreement"
                logger.warning(
                    f"Model disagreement for {buffer.zone_id}: "
                    f"XGB={xgb_pred['stress_level']}, LSTM={lstm_pred['stress_level']}"
                )

            return combined

        except Exception as e:
            logger.error(f"Failed to combine predictions: {e}", exc_info=True)
            # Fall back to XGBoost if combination fails
            return buffer.xgb_prediction

    def _cleanup_prediction(self, prediction_id: str):
        """Remove prediction from buffer"""
        if prediction_id in self.prediction_buffer:
            del self.prediction_buffer[prediction_id]

    def cleanup_stale_predictions(self, timeout_ms: int = 10000):
        """Remove stale predictions from buffer"""
        now = datetime.now(timezone.utc)
        cleaned = 0

        # Check buffer size
        if len(self.buffer_timestamps) > MAX_BUFFER_SIZE:
            logger.warning(f"Buffer size exceeded: {len(self.buffer_timestamps)}")

        # Clean old entries
        while self.buffer_timestamps:
            pid, timestamp = self.buffer_timestamps[0]
            age_ms = (now - timestamp).total_seconds() * 1000

            if age_ms > timeout_ms:
                self._cleanup_prediction(pid)
                self.buffer_timestamps.popleft()
                cleaned += 1
            else:
                break

        if cleaned > 0:
            logger.info(f"Cleaned {cleaned} stale predictions")


# Global ensemble combiner
combiner = EnsembleCombiner(XGB_WEIGHT, LSTM_WEIGHT)


@app.on_event("startup")
async def startup_event():
    """Initialize ensemble combiner"""
    logger.info("Starting Ensemble Combiner Service")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down Ensemble Combiner Service")


async def kafka_consumer():
    """Consumer for XGBoost and LSTM predictions"""
    consumer = AIOKafkaConsumer(
        KAFKA_XGB_TOPIC,
        KAFKA_LSTM_TOPIC,
        bootstrap_servers=KAFKA_BROKER,
        group_id="ensemble-combiner",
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
        logger.info("Ensemble combiner connected to Kafka")

        async for msg in consumer:
            try:
                data = msg.value
                if not data:
                    continue

                # Determine prediction type from topic
                if msg.topic == KAFKA_XGB_TOPIC and "xgb_prediction" in data:
                    result = combiner.add_prediction("xgb", data)
                elif msg.topic == KAFKA_LSTM_TOPIC and "lstm_prediction" in data:
                    result = combiner.add_prediction("lstm", data)
                else:
                    logger.warning(f"Unknown message format from topic {msg.topic}")
                    continue

                # If we have a combined result, publish it
                if result:
                    await producer.send_and_wait(KAFKA_OUT_TOPIC, result)
                    logger.debug(
                        f"Ensembled: {result['zone_id']} | "
                        f"Stress: {result['stress_level']} | "
                        f"Confidence: {result['confidence']:.3f}"
                    )

                # Periodic cleanup of stale predictions
                if len(combiner.buffer_timestamps) % 100 == 0:
                    combiner.cleanup_stale_predictions(PREDICTION_TIMEOUT_MS)

            except Exception as e:
                logger.error(f"Failed to process message: {e}", exc_info=True)

    finally:
        await consumer.stop()
        await producer.stop()


@app.on_event("startup")
async def start_kafka():
    """Start Kafka consumer in background"""
    asyncio.create_task(kafka_consumer())


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    buffer_size = len(combiner.prediction_buffer)
    return {
        "status": "healthy",
        "buffer_size": buffer_size,
        "xgb_weight": XGB_WEIGHT,
        "lstm_weight": LSTM_WEIGHT
    }


@app.get("/stats")
async def stats():
    """Get service statistics"""
    return {
        "prediction_buffer_size": len(combiner.prediction_buffer),
        "xgb_weight": XGB_WEIGHT,
        "lstm_weight": LSTM_WEIGHT,
        "timeout_ms": PREDICTION_TIMEOUT_MS
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)

