import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any

import paho.mqtt.client as mqtt
from aiokafka import AIOKafkaConsumer
from fastapi import FastAPI
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Actuator Gateway Service")

# Configuration
KAFKA_BROKER = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_IN_TOPIC = os.getenv("KAFKA_COMMANDS_TOPIC", "irrigation-commands")
MQTT_BROKER = os.getenv("MQTT_BROKER_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
MQTT_TOPIC_PREFIX = os.getenv("MQTT_TOPIC_PREFIX", "farms/{farm_id}/zones/{zone_id}/actuators")

# Mode: real or simulation
MODE = os.getenv("ACTUATOR_MODE", "simulation")  # simulation | real

# Global MQTT client
mqtt_client: mqtt.Client = None

# Track command history
command_log: list = []


class ActuatorState:
    """Track actuator state per zone"""

    def __init__(self):
        self.is_running = False
        self.start_time = None
        self.duration_seconds = 0
        self.commands_received = 0

    def start_irrigation(self, duration_seconds: int):
        """Start irrigation for specified duration"""
        self.is_running = True
        self.start_time = datetime.now(timezone.utc)
        self.duration_seconds = duration_seconds
        self.commands_received += 1
        logger.info(f"Starting irrigation for {duration_seconds} seconds")

    def stop_irrigation(self):
        """Stop irrigation"""
        self.is_running = False
        logger.info("Stopping irrigation")

    def get_status(self) -> Dict[str, Any]:
        """Get current status"""
        if self.is_running and self.start_time:
            elapsed = (datetime.now(timezone.utc) - self.start_time).total_seconds()
            remaining = max(0, self.duration_seconds - elapsed)
        else:
            elapsed = 0
            remaining = 0

        return {
            "is_running": self.is_running,
            "duration_seconds": self.duration_seconds,
            "elapsed_seconds": int(elapsed),
            "remaining_seconds": int(remaining),
            "commands_received": self.commands_received
        }


# Track state per zone
actuator_states: Dict[str, ActuatorState] = {}


def on_connect(client, userdata, flags, rc):
    """MQTT connection callback"""
    if rc == 0:
        logger.info("Connected to MQTT broker for actuator commands")
    else:
        logger.error(f"MQTT connection failed: {rc}")


def publish_mqtt_command(farm_id: str, zone_id: str, command: Dict[str, Any]) -> bool:
    """Publish irrigation command to MQTT"""
    if not mqtt_client:
        logger.error("MQTT client not initialized")
        return False

    try:
        topic = MQTT_TOPIC_PREFIX.format(farm_id=farm_id, zone_id=zone_id)
        payload = json.dumps(command)

        result = mqtt_client.publish(topic, payload, qos=1)
        if result.rc == 0:
            logger.info(f"Published command to {topic}: {command['command_type']}")
            return True
        else:
            logger.error(f"Failed to publish MQTT: {result.rc}")
            return False

    except Exception as e:
        logger.error(f"MQTT publish error: {e}")
        return False


def execute_simulation_command(farm_id: str, zone_id: str, command: Dict[str, Any]) -> bool:
    """Simulate actuator execution (for development)"""
    state = actuator_states.get(zone_id, ActuatorState())

    if command["command_type"] == "start_irrigation":
        duration = command.get("duration_seconds", 0)
        state.start_irrigation(duration)
        actuator_states[zone_id] = state
        logger.info(f"[SIM] Started irrigation on {zone_id} for {duration}s")
        return True

    elif command["command_type"] == "stop_irrigation":
        state.stop_irrigation()
        actuator_states[zone_id] = state
        logger.info(f"[SIM] Stopped irrigation on {zone_id}")
        return True

    return False


async def process_command(message: Dict[str, Any]):
    """Process irrigation command from Kafka"""
    farm_id = message.get("farm_id", "farm01")
    zone_id = message.get("zone_id", "zone01")

    command = {
        "command_id": message.get("command_id"),
        "command_type": message.get("action", "start_irrigation"),
        "duration_seconds": message.get("duration_minutes", 0) * 60,
        "start_time": message.get("scheduled_start"),
        "flow_rate": message.get("flow_rate", 14.0),
        "zone_id": zone_id,
        "farm_id": farm_id,
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "trigger_reason": message.get("trigger_reason", "scheduled")
    }

    # Log command
    command_log.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "command": command
    })

    # Cap log size
    if len(command_log) > 1000:
        command_log.pop(0)

    # Execute command
    if MODE == "simulation":
        success = execute_simulation_command(farm_id, zone_id, command)
    else:
        success = publish_mqtt_command(farm_id, zone_id, command)

    if success:
        logger.info(f"Command executed: {zone_id} {command['command_type']}")
    else:
        logger.error(f"Command failed: {zone_id}")


@app.on_event("startup")
async def startup_event():
    """Initialize MQTT client on startup"""
    global mqtt_client

    logger.info(f"Starting Actuator Gateway ({MODE} mode)")

    if MODE == "real":
        mqtt_client = mqtt.Client()
        mqtt_client.on_connect = on_connect
        mqtt_client.connect(MQTT_BROKER, MQTT_PORT)
        mqtt_client.loop_start()


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    if mqtt_client:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()
    logger.info("Actuator gateway stopped")


async def kafka_consumer():
    """Consume irrigation commands from Kafka"""
    consumer = AIOKafkaConsumer(
        KAFKA_IN_TOPIC,
        bootstrap_servers=KAFKA_BROKER,
        group_id="actuator-gateway",
        value_deserializer=lambda v: json.loads(v.decode()) if v else None,
        enable_auto_commit=True,
        auto_offset_reset="earliest"
    )

    try:
        await consumer.start()
        logger.info("Actuator gateway connected to Kafka")

        async for msg in consumer:
            try:
                data = msg.value

                if not data or "zone_id" not in data:
                    logger.warning("Invalid command format")
                    continue

                await process_command(data)

            except Exception as e:
                logger.error(f"Failed to process command: {e}", exc_info=True)

    finally:
        await consumer.stop()


@app.on_event("startup")
async def start_kafka():
    """Start Kafka consumer"""
    asyncio.create_task(kafka_consumer())


@app.get("/health")
async def health_check():
    """Health check"""
    return {
        "status": "healthy",
        "mode": MODE,
        "mqtt_connected": mqtt_client is not None if MODE == "real" else True,
        "commands_received": len(command_log)
    }


@app.get("/status/{zone_id}")
async def get_zone_status(zone_id: str):
    """Get actuator status for a zone"""
    state = actuator_states.get(zone_id, ActuatorState())
    return state.get_status()


@app.get("/status")
async def get_all_zones():
    """Get status for all zones"""
    return {
        zone_id: state.get_status()
        for zone_id, state in actuator_states.items()
    }


@app.get("/commands")
async def get_recent_commands(limit: int = 10):
    """Get recent command history"""
    return {
        "recent_commands": command_log[-limit:],
        "total_commands": len(command_log)
    }


@app.post("/test-command")
async def test_command(zone_id: str, duration_minutes: int = 10):
    """Send a test command for debugging"""
    test_command = {
        "farm_id": "farm01",
        "zone_id": zone_id,
        "action": "start_irrigation",
        "duration_minutes": duration_minutes,
        "command_id": f"test-{datetime.now().timestamp()}"
    }

    await process_command(test_command)
    return {"status": "test command sent"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8007)
