# 🔔 Alert & Notification Service Guide

## Overview

The Alert & Notification Service monitors stress predictions from the ML pipeline and sends notifications to farmers via:
- **SMS** (via Twilio)
- **Email** (via SendGrid)
- **Push notifications** (mock mode for development)

## Features

✅ **Smart Deduplication**: Alerts don't repeat within 30-minute cooldown period
✅ **Multi-Channel**: SMS, Email, and Push support
✅ **Configurable Thresholds**: High/moderate stress alerts
✅ **Escalation Ready**: Can escalate to multiple contacts
✅ **Test Mode**: Easy testing endpoint for validation

## Configuration

### 1. SMS (Twilio Setup)

```bash
# Create Twilio account (https://www.twilio.com/)
# Get Account SID and Auth Token from dashboard
# Get a phone number from Twilio

export TWILIO_ACCOUNT_SID=AC_xxxxx
export TWILIO_AUTH_TOKEN=your_auth_token
export TWILIO_PHONE_NUMBER=+1234567890
```

### 2. Email (SendGrid Setup)

```bash
# Create SendGrid account (https://sendgrid.com/)
# Generate API key at Settings → API Keys
# Verify sender email at Settings → Sender Authentication

export SENDGRID_API_KEY=SG.xxxxx
export SENDGRID_FROM_EMAIL=alerts@yourfarming.com
```

### 3. Alert Thresholds

```bash
# Adjust thresholds as needed
export ALERT_HIGH_STRESS_THRESHOLD=0.70      # 70% confidence
export ALERT_MODERATE_STRESS_THRESHOLD=0.50    # 50% confidence
export ALERT_COOLDOWN_MINUTES=30               # 30 min cooldown
```

## Testing Alerts

### Test Mode (No Configuration Required)

```bash
# Start service (will use mock notifications)
docker-compose up -d alert-notification

# Test alert
curl http://localhost:8008/test-alert?zone_id=zone01&stress_level=high_stress&confidence=0.85
```

Expected log output:
```
[DEV] ALERT: 🚜 zone01: HIGH stress (85%) - IMMEDIATE action required
```

### Full SMS/Email Testing

1. **Configure credentials** in `.env`
2. **Start service**: `docker-compose up -d`
3. **Send realistic prediction**: Simulate high stress conditions

## Alert Message Formats

### SMS Alert
```
🚜 north-tomato: HIGH stress (82%) - IMMEDIATE action required
```

### Email Alert
```
Crop Stress Alert
=================

Zone: north-tomato
Stress Level: high_stress
Confidence: 82%
Soil Moisture: 22% VWC
Trend: worsening

Next Steps: Irrigation needed NOW
Action Required: YES - Schedule irrigation
```

## Production Setup

### Adding Recipients

In production, recipients should be queried from database:

```sql
-- PostgreSQL: alert_subscriptions table
CREATE TABLE alert_subscriptions (
    subscription_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    farm_id UUID REFERENCES farms(farm_id),
    zone_id UUID REFERENCES zones(zone_id),
    email TEXT,
    phone TEXT,
    push_token TEXT,
    alert_types TEXT[], -- ['high_stress', 'moderate_stress']
    is_active BOOLEAN DEFAULT TRUE
);
```

### Alert Flow

```
stress-predictions (Kafka topic)
    ↓
Alert Service consumes
    ↓
Check thresholds & cooldown
    ↓
Format messages
    ↓
Send via configured channels:
    ├── SMS (Twilio) → Farmer's phone
    ├── Email (SendGrid) → Farmer's email
    └── Push → Mobile app
```

## Testing Examples

### High Stress Alert
```bash
curl http://localhost:8008/test-alert?zone_id=north-tomato&stress_level=high_stress&confidence=0.82
```

### Moderate Stress Alert
```bash
curl http://localhost:8008/test-alert?zone_id=south-corn&stress_level=moderate_stress&confidence=0.68
```

## Health Check

```bash
curl http://localhost:8008/health

# Response
{
  "status": "healthy",
  "twilio_enabled": true,
  "sendgrid_enabled": true,
  "alert_cooldown_min": 30,
  "recent_alerts": 5
}
```

## Statistics

```bash
curl http://localhost:8008/stats

# Response
{
  "total_alerts_sent": 42,
  "high_stress_alerts": 12,
  "moderate_stress_alerts": 30,
  "providers": {
    "sms": true,
    "email": true
  }
}
```

## Recent Alert History

```bash
curl http://localhost:8008/alerts/recent?limit=5

# Response
{
  "recent_alerts": [
    {
      "zone_id": "north-tomato",
      "alert_type": "high_stress",
      "stress_level": "high_stress",
      "confidence": "82%",
      "sent_at": "2025-04-03T15:30:00Z"
    }
  ],
  "count": 5
}
```

## Alert Thresholds Guide

| Stress Level | Confidence Threshold | Action Required | Typical Response Time |
|--------------|----------------------|-----------------|----------------------|
| High Stress | ≥70% | **IMMEDIATE** | Within 1 hour |
| Moderate Stress | ≥50% | **Same day** | Within 4-6 hours |
| Healthy | <50% | None | Monitor only |

## Smart Features

### 1. **Cooldown Deduplication**
- Same zone + same alert type = No repeat within cooldown period (30 min default)
- Prevents spam while ensuring critical info gets through

### 2. **Confidence Weighting**
- Only alerts when confidence exceeds threshold
- Reduces false positives

### 3. **Multi-Channel Fallback**
- If SMS fails, email still sent
- If both fail, log and retry later

### 4. **Context in Messages**
- Soil moisture levels included
- Specific next steps recommended
- Action required clearly stated

## Troubleshooting

### Alerts Not Sending

1. **Check service logs**
   ```bash
   docker-compose logs alert-notification
   ```

2. **Verify configuration**
   ```bash
   curl http://localhost:8008/health
   ```

3. **Test prediction threshold**
   - Check if prediction confidence exceeds threshold
   - Check alert_cooldown_minutes setting

### SMS Not Received

1. **Verify Twilio credentials**
   - Check Account SID & Auth Token
   - Ensure phone number is verified
   - Check Twilio console for message logs

2. **Check recipient phone format**
   - Must be in E.164 format: +1234567890

### Email Not Received

1. **Verify SendGrid API key**
2. **Check sender authentication** in SendGrid dashboard
3. **Verify recipient email address**
4. **Check spam/junk folder**

## Integration with Full System

To test alerts in full pipeline:

```bash
# 1. Send sensor data indicating stress
mosquitto_pub -h localhost -t "farms/farm01/zones/north/sensors" -m '{
  "sensor_id": "moisture01",
  "farm_id": "farm01",
  "zone_id": "north",
  "readings": {"soil_moisture_vwc": 0.18, "air_temp": 32}
}'

# 2. Monitor Kafka stress predictions
kafka-console-consumer --bootstrap-server localhost:9092 \
  --topic stress-predictions --from-beginning

# 3. Check alerts are triggered:
# - SMS arrives on phone
# - Email arrives in inbox
# - Alert logged in service

# 4. Query alert history
curl http://localhost:8008/alerts/recent
```

## Production Checklist

- [ ] Twilio account created & verified
- [ ] SendGrid account created & API key generated
- [ ] Sender email verified in SendGrid
- [ ] Environment variables configured with real credentials
- [ ] Recipients database/table created
- [ ] Farmer phone numbers & emails added to subscriptions
- [ ] Alert thresholds tuned for your crops
- [ ] Cooldown period adjusted (30 min default)
- [ ] Test alerts sent and received successfully

## 🎯 Success Criteria

✅ Alert service is working when:
- Health check returns status="healthy"
- Test alerts can be triggered via API
- Real predictions from ML pipeline trigger alerts
- SMS/email Notifications are received by farmers
- Deduplication prevents spam (30 min cooldown active)
- Alert history shows recent activity

---

**Service Status**: ✅ READY FOR PRODUCTION
**Port**: 8008
**Kafka Topic**: stress-predictions (consumes)
**Dependencies**: None (standalone service)
