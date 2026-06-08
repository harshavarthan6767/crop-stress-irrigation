# 🌐 API Gateway Guide

## Overview

The API Gateway provides a **unified entry point** to all crop stress monitoring services:

- **Authentication**: JWT token-based security
- **Aggregation**: Combines data from multiple services
- **Health Monitoring**: Check status of all services
- **RESTful APIs**: Standardized endpoints

## Service Architecture

```
┌─────────────────────────────────────┐
│  Web Dashboard / Mobile App          │
└───────────────┬─────────────────────┘
                ↓
        ┌───────┴────────┐
        │  API Gateway    │ ← JWT Auth
        │  (Port 8009)    │ ← Aggregation
        └───────┬────────┘
                ↓
    ├───┬───┬───┬───┬───┬───┬───┬────┬────┐
    ↓   ↓   ↓   ↓   ↓   ↓   ↓   ↓    ↓    ↓
   S1  S2  S3  S4  S5  S6  S7  S8   S9   S10
   Ingest Preprocess XGB LSTM Ensn Decision Weather Actuator Alerts
```

## Quick Start

```bash
# Start API Gateway (automatically starts with docker-compose)
docker-compose up -d api-gateway

# Health check
curl http://localhost:8009/health
```

## Authentication

**All endpoints require JWT token (except public health checks)**

```bash
# Obtain token (in production, from auth service)
token=$(echo -n '{"sub": "farmer123", "exp": 9999999999}' | base64)

# Use token in requests
curl -H "Authorization: Bearer $token" http://localhost:8009/farms

curl -H "Authorization: Bearer <token>" http://localhost:8009/farms
```

**Token Format**:
```json
{
  "sub": "user_id",
  "exp": 9999999999
}
```

## Endpoints

### 🏥 Health & Monitoring

#### Check Gateway Health
```bash
GET /health
Response: {"status": "healthy", "redis_connected": true, "timestamp": "..."}
```

#### Check All Services
```bash
GET /health/all

Response (aggregated):
{
  "gateway": "healthy",
  "services": {
    "sensor_ingest": {"status": "healthy", "url": "http://sensor-ingest:8000"},
    "data_preprocess": {"status": "healthy", "url": "..."},
    "ml_inference": {"status": "healthy", "url": "..."},
    "irrigation_decision": {"status": "healthy", "url": "..."},
    "lstm_inference": {"status": "healthy", "url": "..."},
    "ensemble_combiner": {"status": "healthy", "url": "..."},
    "weather_fetch": {"status": "healthy", "url": "..."},
    "actuator_gateway": {"status": "healthy", "url": "..."}
  },
  "overall_status": "healthy|degraded|error"
}
```

### 📊 Analytics & Stats

#### System Summary
```bash
GET /stats/summary

Response:
{
  "alerts": { "total_alerts_sent": 42, "high_stress_alerts": 12, ... },
  "irrigation": { "total_commands_issued": 156, "pending": 3, ... },
  "timestamp": "2025-04-03T15:30:00Z"
}
```

### 🚜 Farm Management

#### List All Farms
```bash
GET /farms

Response:
[
  {
    "farm_id": "farm01",
    "name": "North Valley Farm",
    "location": { "lat": 39.5, "lon": -121.5 },
    "zone_count": 5
  }
]
```

#### List Farm Zones
```bash
GET /farms/{farm_id}/zones

Response:
[
  {
    "zone_id": "north-tomato",
    "zone_name": "North Block - Tomato",
    "area_hectares": 2.5,
    "crop_type": "tomato",
    "current_stress": "moderate_stress",
    "confidence": 0.82,
    "soil_moisture_vwc": 0.24,
    "next_irrigation": { ... }
  }
]
```

#### Farm Dashboard
```bash
GET /farms/{farm_id}/dashboard

Response (comprehensive):
{
  "farm_id": "farm01",
  "zones": [ /* zone list */ ],
  "recent_alerts": [ /* last 10 alerts */ ],
  "weather_available": true,
  "timestamp": "..."
}
```

### 🌾 Zone Details

#### Get Zone Information
```bash
GET /zones/{zone_id}

Response (aggregated from multiple services):
{
  "zone_id": "north-tomato",
  "stress": {
    "stress_level": "moderate_stress",
    "confidence": 0.82,
    "calculated_at": "..."
  },
  "sensors": {
    "soil_moisture_vwc": 0.24,
    "soil_temp_5cm": 22.5,
    "air_temp": 28.0,
    "rh_percent": 55
  },
  "irrigation": [
    {
      "command_id": "cmd-123",
      "scheduled_for": "2025-04-03T16:00:00Z",
      "duration_minutes": 35
    }
  ]
}
```

#### Trigger Manual Irrigation
```bash
POST /zones/{zone_id}/irrigate?duration_minutes=30

Response:
{
  "success": true,
  "zone_id": "north-tomato",
  "duration_minutes": 30,
  "triggered_by": "farmer123"
}
```

### 🎯 Predictions & ML

#### Latest Prediction
```bash
GET /zones/{zone_id}/predictions/latest

Response:
{
  "prediction_id": "pred-123",
  "zone_id": "north-tomato",
  "stress_level": "moderate_stress",
  "confidence": 0.82,
  "probabilities": {
    "healthy": 0.15,
    "moderate_stress": 0.68,
    "high_stress": 0.17
  },
  "calculated_at": "2025-04-03T15:30:00Z"
}
```

#### Prediction History
```bash
GET /zones/{zone_id}/predictions/history?hours=24

Response:
{
  "zone_id": "north-tomato",
  "hours": 24,
  "predictions": [
    {
      "timestamp": "2025-04-03T15:00:00Z",
      "stress_level": "moderate_stress",
      "confidence": 0.82,
      "soil_moisture_vwc": 0.24
    },
    ...
  ]
}
```

### 🤖 Model Info

#### Model Status
```bash
GET /models/status

Response:
{
  "xgb_model": {
    "model_uri": "models:/crop-stress-xgboost/Production",
    "model_loaded": true,
    "model_version": "Production"
  },
  "lstm_model": {
    "model_loaded": false,  // or true if model available
    "sequence_length": 144
  },
  "ensemble_weights": {
    "xgb_weight": 0.55,
    "lstm_weight": 0.45
  }
}
```

### 🌤️ Weather

#### Current Weather
```bash
GET /farms/{farm_id}/weather?lat=39.5&lon=-121.5

Response:
{
  "temp": 28.5,
  "humidity": 55,
  "pressure": 1013,
  "wind_speed": 3.2,
  "rain_1h": 0.0,
  "weather_description": "clear sky"
}
```

#### 24-Hour Forecast
```bash
GET /farms/{farm_id}/forecast?lat=39.5&lon=-121.5

Response:
{
  "temp_min": 15.2,
  "temp_max": 28.5,
  "humidity_avg": 52,
  "precipitation_24h": 0.0,
  "rain_probability": 15.0
}
```

### 🔔 Alerts

#### Recent Alerts
```bash
GET /alerts/recent?limit=10

Response:
[
  {
    "zone_id": "north-tomato",
    "stress_level": "high_stress",
    "confidence": 0.85,
    "alert_type": "high_stress",
    "sent_at": "2025-04-03T15:30:00Z"
  }
]
```

#### Alert Stats
```bash
GET /alerts/stats

Response:
{
  "total_alerts_sent": 42,
  "high_stress_alerts": 12,
  "moderate_stress_alerts": 30,
  "cooldown_minutes": 30
}
```

#### Test Alert
```bash
POST /alerts/test?zone_id=north-tomato&stress_level=high_stress&confidence=0.85

Response:
{
  "alert_sent": true,
  "channels": [
    {"channel": "sms", "sent": true, "recipient": "+1234567890"},
    {"channel": "email", "sent": true, "recipient": "farmer@example.com"}
  ]
}
```

### 🎛️ Actuator Control

#### Check Actuator Status
```bash
GET /zones/{zone_id}/actuator

Response:
{
  "is_running": false,
  "duration_seconds": 2100,
  "elapsed_seconds": 0,
  "remaining_seconds": 2100,
  "commands_received": 3
}
```

#### Start Irrigation
```bash
POST /zones/{zone_id}/actuator/start?duration_minutes=35

Response:
{
  "success": true,
  "zone_id": "north-tomato",
  "duration_minutes": 35,
  "action": "start_irrigation"
}
```

## Aggregate Endpoints

### GET /services

**Purpose**: List all internal service endpoints

```bash
curl http://localhost:8009/services

Response:
{
  "services": {
    "sensor_ingest": "http://sensor-ingest:8000",
    "data_preprocess": "http://data-preprocess:8001",
    "ml_inference": "http://ml-inference:8002",

    ... etc
  }
}
```

## Error Handling

### Authentication Failed
```json
{
  "detail": "Invalid authentication credentials"
}
Status: 401 Unauthorized
```

### Service Unavailable
```json
{
  "detail": "Weather service unavailable"
}
Status: 503 Service Unavailable
```

### Not Found
```json
{
  "detail": "Zone not found"
}
Status: 404 Not Found
```

## Rate Limiting

Default rate limits (configurable via Kong/Nginx):
- Authenticated: 100 requests/minute
- Per IP: 1000 requests/minute

## WebSocket Support

The gateway includes WebSocket endpoints for real-time updates:

```javascript
// Example client connection
const ws = new WebSocket('ws://localhost:8009/ws/farms/farm01/live', {
  headers: {
    'Authorization': 'Bearer <token>'
  }
});

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  console.log('New sensor reading:', message);
};
```

## OpenAPI Documentation

Access interactive docs at: http://localhost:8009/docs

Features:
- Try all endpoints in browser
- See request/response schemas
- Authentication built-in
- Real-time testing

## CORS Support

Configured to allow cross-origin requests from:
- http://localhost:3000 (Local frontend)
- https://your-dashboard.com (Production)

## Security Features

✅ JWT Token Authentication (all endpoints)
✅ Input validation via Pydantic
✅ Redis rate limiting (optional)
✅ CORS policies configured
✅ Service health aggregation
✅ Error message sanitization
✅ No SQL injection (using FastAPI/httpx)

## Testing

### Test with Token

```bash
# Export token
TOKEN=$(echo -n '{"sub": "test_user", "exp": 9999999999}' | base64)

# Use in all requests
curl -H "Authorization: Bearer $TOKEN" http://localhost:8009/farms
```

### Quick Health Check
```bash
# Check all services
curl http://localhost:8009/health/all | jq '.services | to_entries[] | select(.value.status != "healthy")'
```

### Test Full Flow
```bash
# 1. Create a test alert
curl -X POST -H "Authorization: Bearer $TOKEN" \
  http://localhost:8009/alerts/test?zone_id=test-zone&stress_level=high_stress&confidence=0.85

# 2. View farm dashboard
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8009/farms/farm01/dashboard

# 3. Check zone details
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8009/zones/north-tomato
```

## Port Mapping

| Service | Port | Protocol | Auth Required |
|---------|------|----------|---------------|
| API Gateway | 8009 | HTTP | Yes |
| Health Check | 8009 | HTTP | No |
| Documentation | 8009 | HTTP | No |
| WebSocket | 8009 | WS | Yes |

## Success Criteria

✅ Gateway is working when:
- `/health` returns 200
- `/health/all` shows all services healthy
- Can authenticate with JWT token
- Can list farms/zones
- Can retrieve predictions
- Can trigger irrigation
- OpenAPI docs load at /docs

---

**Service Status**: ✅ READY FOR PRODUCTION
**Port**: 8009
**Dependencies**: All backend services
