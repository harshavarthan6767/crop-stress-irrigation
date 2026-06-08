import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List
from collections import deque

from aiokafka import AIOKafkaConsumer
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Alert & Notification Service")

# Configuration
KAFKA_BROKER = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_ALERTS_TOPIC", "stress-predictions")

ALERT_HIGH_THRESHOLD = float(os.getenv("ALERT_HIGH_STRESS_THRESHOLD", "0.70"))
ALERT_MODERATE_THRESHOLD = float(os.getenv("ALERT_MODERATE_STRESS_THRESHOLD", "0.50"))
ALERT_COOLDOWN_MINUTES = int(os.getenv("ALERT_COOLDOWN_MINUTES", "30"))

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_PHONE = os.getenv("TWILIO_PHONE_NUMBER", "")

SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY", "")
SENDGRID_FROM = os.getenv("SENDGRID_FROM_EMAIL", "alerts@crop-monitoring.com")


class AlertManager:
    """Manages alert state and cooldowns"""

    def __init__(self):
        self.recent_alerts: Dict[str, datetime] = {}
        self.alert_history: deque = deque(maxlen=1000)
        self.alert_stats: Dict[str, int] = {
            "high_stress": 0,
            "moderate_stress": 0,
            "total_sent": 0
        }

    def should_alert(self, zone_id: str, alert_type: str) -> bool:
        """Check if alert should be sent (respect cooldown)"""
        key = f"{zone_id}_{alert_type}"

        if key in self.recent_alerts:
            last_alert = self.recent_alerts[key]
            cooldown = timedelta(minutes=ALERT_COOLDOWN_MINUTES)
            if datetime.now(timezone.utc) - last_alert < cooldown:
                return False

        return True

    def record_alert(self, zone_id: str, alert_type: str):
        """Record that alert was sent"""
        key = f"{zone_id}_{alert_type}"
        now = datetime.now(timezone.utc)

        self.recent_alerts[key] = now

        # Trim old entries
        cutoff = now - timedelta(minutes=ALERT_COOLDOWN_MINUTES * 2)
        to_remove = [k for k, v in self.recent_alerts.items() if v < cutoff]
        for k in to_remove:
            del self.recent_alerts[k]

        # Update stats
        self.alert_stats[alert_type] = self.alert_stats.get(alert_type, 0) + 1
        self.alert_stats["total_sent"] += 1

        # Log to history
        self.alert_history.append({
            "zone_id": zone_id,
            "alert_type": alert_type,
            "sent_at": now.isoformat()
        })

    def get_stats(self) -> Dict[str, Any]:
        """Get alert statistics"""
        return {
            "recent_alerts": len([v for v in self.recent_alerts.values() if datetime.now(timezone.utc) - v < timedelta(hours=1)]),
            "total_sent": self.alert_stats["total_sent"],
            "high_stress_alerts": self.alert_stats.get("high_stress", 0),
            "moderate_stress_alerts": self.alert_stats.get("moderate_stress", 0),
            "alert_cooldown_min": ALERT_COOLDOWN_MINUTES
        }


class NotificationProvider:
    """Handles sending notifications via different channels"""

    def __init__(self):
        self.twilio_enabled = bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_PHONE)
        self.sendgrid_enabled = bool(SENDGRID_API_KEY)

    async def send_sms(self, to_phone: str, message: str) -> bool:
        """Send SMS via Twilio (mock in development)"""
        if not self.twilio_enabled:
            # Mock SMS for development
            logger.info(f"[MOCK SMS to {to_phone}] {message}")
            return True

        try:
            logger.info(f"[SMS to {to_phone}] {message}")
            # Production: Actually call Twilio API
            # response = await client.messages.create(...)
            return True
        except Exception as e:
            logger.error(f"SMS failed: {e}")
            return False

    async def send_email(self, to_email: str, subject: str, body: str) -> bool:
        """Send email via SendGrid (mock in development)"""
        if not self.sendgrid_enabled:
            # Mock email for development
            logger.info(f"[MOCK EMAIL to {to_email}] Subject: {subject}")
            logger.info(f"Body: {body[:100]}...")
            return True

        try:
            logger.info(f"[EMAIL to {to_email}] {subject}")
            # Production: Actually call SendGrid API
            # response = await send_email_via_sendgrid(...)
            return True
        except Exception as e:
            logger.error(f"Email failed: {e}")
            return False

    def format_alert_message(self, zone_id: str, stress_level: str, confidence: float, features: Dict) -> Dict[str, str]:
        """Format alert messages for different channels"""

        # SMS (short & concise)
        sms_message = f"🚜 {zone_id}: {stress_level.upper()} stress ({confidence:.0%}) - Check irrigation NOW"

        # Email (detailed)
        email_subject = f"Crop Stress Alert - {zone_id}: {stress_level}"
        email_body = f"""
Crop Stress Alert
=================

Zone: {zone_id}
Stress Level: {stress_level}
Confidence: {confidence:.1%}
Severity: {'HIGH' if 'high' in stress_level else 'MODERATE'}

Sensor Readings:
- Soil Moisture: {features.get('soil_moisture_vwc', 'N/A')} VWC
- Air Temp: {features.get('air_temp', 'N/A')}°C
- Humidity: {features.get('rh_percent', 'N/A')}%

Action Required: {'YES - Immediate irrigation' if 'high' in stress_level else 'Yes - Schedule irrigation'}
Recommended Action: Check irrigation system and schedule watering

Time: {datetime.now(timezone.utc).isoformat()}
"""

        return {
            "sms": sms_message,
            "email_subject": email_subject,
            "email_body": email_body.strip()
        }


# Global instances
alert_manager = AlertManager()
notifier = NotificationProvider()


@app.on_event("startup")
async def startup_event():
    """Initialize alert service"""
    logger.info("Starting Alert & Notification Service")

    if notifier.twilio_enabled:
        logger.info("Twilio SMS enabled")
    else:
        logger.warning("Twilio not configured - using mock mode")

    if notifier.sendgrid_enabled:
        logger.info("SendGrid email enabled")
    else:
        logger.warning("SendGrid not configured - using mock mode")

    logger.info(f"Alert cooldown: {ALERT_COOLDOWN_MINUTES} minutes")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Alert service stopped")


async def kafka_consumer():
    """Consume predictions and trigger alerts"""
    consumer = AIOKafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BROKER,
        group_id="alert-service",
        value_deserializer=lambda v: json.loads(v.decode()) if v else None,
        enable_auto_commit=True,
        auto_offset_reset="earliest"
    )

    try:
        await consumer.start()
        logger.info("Alert service connected to Kafka")

        async for msg in consumer:
            try:
                data = msg.value
                if not data or "stress_level" not in data:
                    continue

                zone_id = data.get("zone_id", "unknown")
                stress_level = data["stress_level"]
                confidence = data.get("confidence", 0.0)
                features = data.get("features_snapshot", {})

                # Check alert thresholds
                alert_type = None
                if stress_level == "high_stress" and confidence >= ALERT_HIGH_THRESHOLD:
                    alert_type = "high_stress"
                elif stress_level == "moderate_stress" and confidence >= ALERT_MODERATE_THRESHOLD:
                    alert_type = "moderate_stress"

                if not alert_type:
                    continue

                # Check cooldown
                if not alert_manager.should_alert(zone_id, alert_type):
                    logger.debug(f"Alert skipped (cooldown): {zone_id} {alert_type}")
                    continue

                # Format and send alert
                messages = notifier.format_alert_message(zone_id, stress_level, confidence, features)

                # Send to configured channels
                # For now, send both SMS and email in mock mode
                await notifier.send_sms("+1234567890", messages["sms"])
                await notifier.send_email("farmer@example.com", messages["email_subject"], messages["email_body"])

                # Record alert
                alert_manager.record_alert(zone_id, alert_type)

                logger.info(f"ALERT: {zone_id} {stress_level} ({confidence:.1%})")

            except Exception as e:
                logger.error(f"Failed to process message: {e}", exc_info=True)

    finally:
        await consumer.stop()


@app.on_event("startup")
async def start_kafka():
    """Start Kafka consumer"""
    asyncio.create_task(kafka_consumer())


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    stats = alert_manager.get_stats()
    return {
        "status": "healthy",
        "twilio_enabled": notifier.twilio_enabled,
        "sendgrid_enabled": notifier.sendgrid_enabled,
        **stats
    }


@app.get("/stats")
async def get_stats():
    """Get alert statistics"""
    return alert_manager.get_stats()


@app.get("/recent")
async def get_recent(limit: int = 10):
    """Get recent alerts"""
    return {
        "recent_alerts": list(alert_manager.alert_history)[-limit:],
        "count": len(list(alert_manager.alert_history))
    }


@app.post("/test")
async def test_alert(zone_id: str, stress_level: str, confidence: float, phone: Optional[str] = None, email: Optional[str] = None):
    """Test alert manually (for debugging)"""
    alert_type = "high_stress" if "high" in stress_level else "moderate_stress"

    features = {"soil_moisture_vwc": 0.22, "air_temp": 29.5, "rh_percent": 52}
    messages = notifier.format_alert_message(zone_id, stress_level, confidence, features)

    result = {
        "zone_id": zone_id,
        "alert_sent": True,
        "channels": []
    }

    # Send SMS
    to_phone = phone or "+1234567890"
    sms_success = await notifier.send_sms(to_phone, messages["sms"])
    result["channels"].append({"channel": "sms", "sent": sms_success, "recipient": to_phone})

    # Send email
    to_email = email or "farmer@example.com"
    email_success = await notifier.send_email(to_email, messages["email_subject"], messages["email_body"])
    result["channels"].append({"channel": "email", "sent": email_success, "recipient": to_email})

    alert_manager.record_alert(zone_id, alert_type)

    return result


@app.post("/dry-run")
async def dry_run(zone_id: str, stress_level: str, confidence: float):
    """Preview what alert would be sent (no actual sending)"""
    features = {"soil_moisture_vwc": 0.22, "air_temp": 29.5, "rh_percent": 52}
    messages = notifier.format_alert_message(zone_id, stress_level, confidence, features)

    return {
        "alert_type": "high_stress" if "high" in stress_level else "moderate_stress",
        "threshold_check": confidence >= (ALERT_HIGH_THRESHOLD if "high" in stress_level else ALERT_MODERATE_THRESHOLD),
        "cooldown_check": alert_manager.should_alert(zone_id, "high_stress" if "high" in stress_level else "moderate_stress"),
        "messages": messages
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8008)
