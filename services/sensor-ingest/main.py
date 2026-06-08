import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any

import paho.mqtt.client as mqtt
from aiokafka import AIOKafkaProducer
from fastapi import FastAPI
from pydantic import BaseModel, Field
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Sensor Ingest Service")

# Configuration
def get_config():
    """Load configuration from environment variables."""
    return {
        "mqtt_broker": os.getenv("MQTT_BROKER_HOST", "mosquitto"),
        "mqtt_port": int(os.getenv("MQTT_BROKER_PORT", "1883")),
        "mqtt_username": os.getenv("MQTT_USERNAME", ""),
        "mqtt_password": os.getenv("MQTT_PASSWORD", ""),
        "kafka_bootstrap": os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
        "kafka_topic_out": os.getenv("KAFKA_TOPIC_OUT", "raw-telemetry"),
    }

config = get_config()

# Shared objects
kafka_producer: AIOKafkaProducer = None
mqtt_client: mqtt.Client = None


class SensorReading(BaseModel):
    """Pydantic model for sensor reading validation."""
    sensor_id: str = Field(..., min_length=3)
    farm_id: str = Field(..., min_length=1)
    zone_id: str = Field(..., min_length=1)
    readings: Dict[str, float]
    timestamp: str = Field(None)
    data_quality: str = Field("good")

    class Config:
        schema_extra = {
            "example": {
                "sensor_id": "farm01_zone03_moisture",
                "farm_id": "farm01",
                "zone_id": "zone03",
                "readings": {
                    "soil_moisture_vwc": 0.24,
                    "soil_temp_5cm": 22.3,
                    "soil_ec": 1.1
                },
                "data_quality": "good"
            }
        }


def validate_reading_schema(payload: Dict[str, Any]) -> bool:
    """
    Validates the sensor reading payload has required fields.

    Args:
        payload: Dictionary containing sensor reading

    Returns:
        bool: True if valid, False otherwise
    """
    required_fields = {"sensor_id", "farm_id", "zone_id", "readings"}
    return required_fields.issubset(payload.keys())


def detect_outliers(readings: Dict[str, float]) -> Dict[str, str]:
    """
    Detect outliers in sensor readings using simple thresholds.
    Real implementation would use z-score or rolling statistics.

    Args:
        readings: Dictionary of sensor readings

    Returns:
        Dict with outlier flags for each metric
    """
    outlier_flags = {}
    thresholds = {
        "soil_moisture_vwc": (0.0, 1.0),
        "soil_temp_5cm": (-10.0, 60.0),
        "soil_ec": (0.0, 10.0),
        "soil_ph": (4.0, 9.0),
        "air_temp": (-20.0, 50.0),
        "rh_percent": (0.0, 100.0),
    }

    for metric, (min_val, max_val) in thresholds.items():
        if metric in readings:
            value = readings[metric]
            if value < min_val or value > max_val:
                outlier_flags[metric] = "outlier"
            else:
                outlier_flags[metric] = "good"

    return outlier_flags


async def publish_to_kafka(payload: Dict[str, Any]) -> None:
    """
    Publish processed sensor readings to Kafka.

    Args:
        payload: Validated and processed sensor reading
    """
    try:
        # Add processing timestamp
        payload["ingested_at"] = datetime.now(timezone.utc).isoformat()

        # Detect outliers
        outlier_flags = detect_outliers(payload.get("readings", {}))
        payload["data_quality"] = "good" if all(
            flag == "good" for flag in outlier_flags.values()
        ) else "questionable"
        payload["outlier_flags"] = outlier_flags

        # Publish to Kafka
        await kafka_producer.send_and_wait(
            config["kafka_topic_out"],
            json.dumps(payload).encode()
        )

        logger.info(
            f"Published to Kafka: {payload['sensor_id']} | "
            f"Quality: {payload['data_quality']}"
        )
    except Exception as e:
        logger.error(f"Failed to publish to Kafka: {e}")
        raise


def on_connect(client, userdata, flags, rc):
    """MQTT callback for when client connects to broker."""
    if rc == 0:
        # Subscribe to all farm/zone/sensor topics
        client.subscribe("farms/+/zones/+/sensors/+")
        logger.info("MQTT connected and subscribed to sensor topics")
    else:
        logger.error(f"MQTT connection failed: {rc}")


def on_message(client, userdata, msg):
    """MQTT callback for when message is received."""
    try:
        # Decode MQTT payload
        payload = json.loads(msg.payload.decode())

        # Validate schema
        if not validate_reading_schema(payload):
            logger.warning(f"Invalid schema from {msg.topic}: {payload}")
            return

        # Process and publish to Kafka asynchronously
        asyncio.run_coroutine_threadsafe(
            publish_to_kafka(payload),
            asyncio.get_event_loop()
        )

    except json.JSONDecodeError:
        logger.error(f"Invalid JSON from MQTT: {msg.payload}")
    except Exception as e:
        logger.error(f"Error processing MQTT message: {e}")


@app.on_event("startup")
async def startup_event():
    """Initialize Kafka producer and connect to MQTT broker on startup."""
    global kafka_producer, mqtt_client

    # Initialize Kafka producer
    kafka_producer = AIOKafkaProducer(
        bootstrap_servers=config["kafka_bootstrap"],
        value_serializer=lambda v: json.dumps(v).encode()
    )
    await kafka_producer.start()

    # Initialize MQTT client
    mqtt_client = mqtt.Client()

    # Set authentication if configured
    if config["mqtt_username"] and config["mqtt_password"]:
        mqtt_client.username_pw_set(
            config["mqtt_username"],
            config["mqtt_password"]
        )

    # Set callbacks
    mqtt_client.on_connect = on_connect
    mqtt_client.on_message = on_message

    # Connect to MQTT broker
    try:
        mqtt_client.connect(
            config["mqtt_broker"],
            config["mqtt_port"],
            keepalive=60
        )
        mqtt_client.loop_start()
        logger.info(f"Connected to MQTT server at {config['mqtt_broker']}:{config['mqtt_port']}")
    except Exception as e:
        logger.error(f"Failed to connect to MQTT: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    if kafka_producer:
        await kafka_producer.stop()
        logger.info("Kafka producer stopped")

    if mqtt_client:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()
        logger.info("MQTT disconnected")


@app.get("/health")
async def health_check():
    """Health check endpoint for container orchestration."""
    return {
        "status": "healthy",
        "kafka_connected": kafka_producer is not None,
        "topic": config["kafka_topic_out"]
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    # In production, use prometheus_client library
    return {
        "messages_processed": 0,  # Implement counter
        "mqtt_messages_received": 0,
        "kafka_published": 0
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
