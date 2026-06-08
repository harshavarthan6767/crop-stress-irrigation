import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

import httpx
from fastapi import FastAPI, HTTPException, Depends
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
import os
import redis.asyncio as redis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="API Gateway",
    description="Unified entry point for all crop stress monitoring services",
    version="1.0.0"
)

security = HTTPBearer()

# Configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
JWT_SECRET = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-this")
JWT_ALGORITHM = "HS256"

# Service URLs (internal Docker network)
SERVICES = {
    "sensor_ingest": os.getenv("SENSOR_INGEST_URL", "http://sensor-ingest:8000"),
    "data_preprocess": os.getenv("DATA_PREPROCESS_URL", "http://data-preprocess:8001"),
    "ml_inference": os.getenv("ML_INFERENCE_URL", "http://ml-inference:8002"),
    "irrigation_decision": os.getenv("IRRIGATION_DECISION_URL", "http://irrigation-decision:8003"),
    "lstm_inference": os.getenv("LSTM_INFERENCE_URL", "http://lstm-inference:8004"),
    "ensemble_combiner": os.getenv("ENSEMBLE_COMBINER_URL", "http://ensemble-combiner:8005"),
    "weather_fetch": os.getenv("WEATHER_FETCH_URL", "http://weather-fetch:8006"),
    "actuator_gateway": os.getenv("ACTUATOR_GATEWAY_URL", "http://actuator-gateway:8007"),
    "alerts": os.getenv("ALERTS_URL", "http://alert-notification:8008")
}

# Global Redis connection
redis_client = None


# Authentication functions
def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Verify JWT token"""
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")


# Health check aggregate
@app.get("/health")
async def gateway_health():
    """Gateway health check"""
    return {
        "status": "healthy",
        "service": "api-gateway",
        "redis_connected": redis_client is not None,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/health/all")
async def all_services_health():
    """Check health of all services"""
    results = {}

    async with httpx.AsyncClient() as client:
        for name, url in SERVICES.items():
            try:
                response = await client.get(f"{url}/health", timeout=5.0)
                results[name] = {
                    "status": "healthy" if response.status_code == 200 else "unhealthy",
                    "url": url
                }
            except Exception as e:
                results[name] = {
                    "status": "error",
                    "url": url,
                    "error": str(e)
                }

    return {
        "gateway": "healthy",
        "services": results,
        "overall_status": "healthy" if all(s["status"] == "healthy" for s in results.values()) else "degraded"
    }


# Statistics endpoints
@app.get("/stats/summary")
async def get_summary(current_user: Dict = Depends(verify_token)):
    """Get system summary statistics"""
    # Get from multiple services
    async with httpx.AsyncClient() as client:
        irrigation_stats = await client.get(f"{SERVICES['irrigation_decision']}/stats")
        alerts_stats = await client.get(f"{SERVICES['alerts']}/stats")

    return {
        "alerts": alerts_stats.json(),
        "irrigation": irrigation_stats.json(),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# Farms endpoints
@app.get("/farms")
async def list_farms(current_user: Dict = Depends(verify_token)):
    """List all farms for authenticated user"""
    # Query from irrigation decision service
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['irrigation_decision']}/farms")

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to retrieve farms")

    return response.json()


@app.get("/farms/{farm_id}/zones")
async def list_farm_zones(farm_id: str, current_user: Dict = Depends(verify_token)):
    """List zones for a farm with stress status"""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['irrigation_decision']}/farms/{farm_id}/zones")

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to retrieve zones")

    return response.json()


@app.get("/farms/{farm_id}/dashboard")
async def get_farm_dashboard(farm_id: str, current_user: Dict = Depends(verify_token)):
    """Get comprehensive farm dashboard data"""
    # Aggregate from multiple services
    async with httpx.AsyncClient() as client:
        # Get zone status
        zones_task = client.get(f"{SERVICES['irrigation_decision']}/farms/{farm_id}/zones")

        # Get recent alerts
        alerts_task = client.get(f"{SERVICES['alerts']}/recent?limit=10")

        # Get weather if weather service available
        weather_task = client.get(f"{SERVICES['weather_fetch']}/health")

        zones = await zones_task
        alerts = await alerts_task
        weather = await weather_task

    return {
        "farm_id": farm_id,
        "zones": zones.json(),
        "recent_alerts": alerts.json(),
        "weather_available": weather.status_code == 200,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# Zone endpoints
@app.get("/zones/{zone_id}")
async def get_zone(zone_id: str, current_user: Dict = Depends(verify_token)):
    """Get zone details"""
    async with httpx.AsyncClient() as client:
        # Get from multiple services
        stress_task = client.get(f"{SERVICES['ensemble_combiner']}/zone/{zone_id}/latest")
        sensor_task = client.get(f"{SERVICES['sensor_ingest']}/zones/{zone_id}/latest")
        irrigation_task = client.get(f"{SERVICES['irrigation_decision']}/zones/{zone_id}/commands")

        stress = await stress_task
        sensor = await sensor_task
        irrigation = await irrigation_task

    return {
        "zone_id": zone_id,
        "stress": stress.json() if stress.status_code == 200 else None,
        "sensors": sensor.json() if sensor.status_code == 200 else None,
        "irrigation": irrigation.json() if irrigation.status_code == 200 else [],
        "fetched_at": datetime.now(timezone.utc).isoformat()
    }


@app.post("/zones/{zone_id}/irrigate")
async def manual_irrigation(zone_id: str, duration_minutes: int, current_user: Dict = Depends(verify_token)):
    """Trigger manual irrigation for a zone"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{SERVICES['irrigation_decision']}/manual/{zone_id}",
            json={"duration_minutes": duration_minutes}
        )

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to trigger irrigation")

    return {
        "success": True,
        "zone_id": zone_id,
        "duration_minutes": duration_minutes,
        "triggered_by": current_user.get("sub", "unknown")
    }


# Prediction endpoints
@app.get("/zones/{zone_id}/predictions/latest")
async def get_latest_prediction(zone_id: str, current_user: Dict = Depends(verify_token)):
    """Get latest prediction for a zone"""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['ensemble_combiner']}/zone/{zone_id}/latest")

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to retrieve prediction")

    return response.json()


@app.get("/zones/{zone_id}/predictions/history")
async def get_prediction_history(
        zone_id: str,
        hours: int = 24,
        current_user: Dict = Depends(verify_token)
):
    """Get prediction history for a zone"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{SERVICES['irrigation_decision']}/zones/{zone_id}/predictions",
            params={"hours": hours}
        )

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to retrieve history")

    return response.json()


# Model management
@app.get("/models/status")
async def get_models_status(current_user: Dict = Depends(verify_token)):
    """Get current model status and versions"""
    async with httpx.AsyncClient() as client:
        # Get from XGBoost service
        xgb_task = client.get(f"{SERVICES['ml_inference']}/model/info")

        # Get from LSTM service
        lstm_task = client.get(f"{SERVICES['lstm_inference']}/model/info")

        xgb = await xgb_task
        lstm = await lstm_task

    return {
        "xgb_model": xgb.json() if xgb.status_code == 200 else {"error": "unavailable"},
        "lstm_model": lstm.json() if lstm.status_code == 200 else {"error": "unavailable"},
        "ensemble_weights": {
            "xgb_weight": 0.55,
            "lstm_weight": 0.45
        }
    }


# Weather endpoints
@app.get("/farms/{farm_id}/weather")
async def get_farm_weather(farm_id: str, lat: float, lon: float, current_user: Dict = Depends(verify_token)):
    """Get current weather for farm location"""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['weather_fetch']}/farms/{farm_id}/weather", params={"lat": lat, "lon": lon})

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Weather service unavailable")

    return response.json()


@app.get("/farms/{farm_id}/forecast")
async def get_farm_forecast(farm_id: str, lat: float, lon: float, current_user: Dict = Depends(verify_token)):
    """Get weather forecast for farm"""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['weather_fetch']}/farms/{farm_id}/forecast", params={"lat": lat, "lon": lon})

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Forecast service unavailable")

    return response.json()


# Alert endpoints
@app.get("/alerts/recent")
async def get_recent_alerts(limit: int = 10, current_user: Dict = Depends(verify_token)):
    """Get recent alerts"""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['alerts']}/recent", params={"limit": limit})

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to retrieve alerts")

    return response.json()


@app.post("/alerts/test")
async def test_alert(zone_id: str, stress_level: str, confidence: float, current_user: Dict = Depends(verify_token)):
    """Test alert notification"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{SERVICES['alerts']}/test",
            json={
                "zone_id": zone_id,
                "stress_level": stress_level,
                "confidence": confidence
            }
        )

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to send test alert")

    return response.json()


@app.get("/alerts/stats")
async def get_alert_stats(current_user: Dict = Depends(verify_token)):
    """Get alert statistics"""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['alerts']}/stats")

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to get stats")

    return response.json()


# Actuator control
@app.get("/zones/{zone_id}/actuator")
async def get_actuator_status(zone_id: str, current_user: Dict = Depends(verify_token)):
    """Get actuator status for a zone"""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{SERVICES['actuator_gateway']}/status/{zone_id}")

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Actuator service unavailable")

    return response.json()


@app.post("/zones/{zone_id}/actuator/start")
async def start_actuator(zone_id: str, duration_minutes: int, current_user: Dict = Depends(verify_token)):
    """Start irrigation actuator manually"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{SERVICES['actuator_gateway']}/test-command",
            json={
                "zone_id": zone_id,
                "duration_minutes": duration_minutes
            }
        )

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to control actuator")

    return response.json()


@app.on_event("startup")
async def startup_event():
    """Initialize API Gateway"""
    global redis_client

    logger.info("Starting API Gateway")

    try:
        redis_client = await redis.from_url(REDIS_URL, decode_responses=True)
        logger.info("Connected to Redis")
    except Exception as e:
        logger.warning(f"Redis connection failed: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    if redis_client:
        await redis_client.close()
    logger.info("API Gateway stopped")


# API for other services
@app.get("/services")
async def list_services(current_user: Dict = Depends(verify_token)):
    """List all service endpoints"""
    return {
        "services": SERVICES,
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/")
async def root():
    """API Gateway root"""
    return {
        "service": "api-gateway",
        "version": "1.0.0",
        "status": "healthy",
        "endpoints": "/docs for OpenAPI",
        "services": len(SERVICES),
        "secured": True,
        "web_socket": True
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8009)
