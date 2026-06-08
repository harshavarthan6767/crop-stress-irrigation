# 🚀 QUICK START GUIDE
# Intelligent Crop Stress Prediction System

Follow these steps to deploy and run the complete system.

## 📋 Prerequisites

### Required Software
- Docker Desktop (Windows/Mac) or Docker Engine (Linux)
- Docker Compose (included with Docker Desktop)
- Git (for version control)
- curl or httpie (for testing APIs)
- mosquitto-clients (for MQTT testing, optional)

### System Requirements
- **RAM**: 8GB minimum, 16GB recommended
- **Storage**: 10GB free space for containers and data
- **CPU**: 4 cores minimum, 8 cores recommended
- **Ports**: Ports 8000-8006, 1883, 9092, 5432, 6379, 9000, 5000 must be available

## 🏗️ Step 1: Start Infrastructure

```bash
# Navigate to project directory
cd crop-stress-irrigation

# Start infrastructure services (Kafka, databases, MQTT)
docker-compose -f infra/docker-compose.yml up -d

# Wait for services to be ready (2-3 minutes)
# Check health of infrastructure components
docker ps --filter "name=crop-"
```

Expected containers running:
- crop-zookeeper
- crop-kafka
- crop-mosquitto
- crop-timescaledb
- crop-postgres
- crop-redis
- crop-minio
- crop-mlflow
- crop-schema-init

## 🚀 Step 2: Start Application Services

```bash
# Start all application microservices
docker-compose up -d

# Wait for services to initialize (1-2 minutes)
# Check all services are healthy
docker-compose ps
```

Expected services running:
- sensor-ingest (port 8000)
- data-preprocess (port 8001)
- ml-inference (port 8002)
- irrigation-decision (port 8003)
- lstm-inference (port 8004)
- ensemble-combiner (port 8005)

## ✅ Step 3: Verify System Health

```bash
# Check all services respond to health endpoints
curl http://localhost:8000/health  # sensor-ingest
curl http://localhost:8001/health  # data-preprocess
curl http://localhost:8002/health  # ml-inference
curl http://localhost:8003/health  # irrigation-decision
curl http://localhost:8004/health  # lstm-inference
curl http://localhost:8005/health  # ensemble-combiner
```

All should return `{"status": "healthy"}`

## 📝 Step 4: Check Kafka Topics

```bash
# List all Kafka topics
docker exec -i -t crop-kafka kafka-topics --bootstrap-server localhost:9092 --list

# Monitor the main prediction topic
docker exec -i -t crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic stress-predictions \
  --from-beginning
```

You should see messages flowing after simulating sensor data.

## 🌡️ Step 5: Simulate Sensor Data

Option A: Using MQTT (simulate field sensors)

```bash
# Send a sensor reading via MQTT
mosquitto_pub -h localhost -p 1883 \
  -t "farms/farm01/zones/zone01/sensors/moisture" \
  -m '{
    "sensor_id": "farm01_zone01_moisture_001",
    "farm_id": "farm01",
    "zone_id": "zone01",
    "timestamp": "2026-04-03T10:00:00Z",
    "readings": {
      "soil_moisture_vwc": 0.24,
      "soil_temp_5cm": 22.5,
      "soil_ec": 1.2,
      "soil_ph": 6.7,
      "air_temp": 28.0,
      "rh_percent": 55.0,
      "solar_radiation": 450.0,
      "ndvi": 0.72
    }
  }'
```

Option B: Direct REST API test

```bash
# Test XGBoost prediction endpoint
curl -X POST http://localhost:8002/predict \
  -H "Content-Type: application/json" \
  -d '{
    "soil_moisture_vwc": 0.24,
    "soil_temp_5cm": 22.5,
    "soil_ec": 1.2,
    "soil_ph": 6.7,
    "air_temp": 28.0,
    "rh_percent": 55.0,
    "solar_radiation": 450.0,
    "ndvi": 0.72,
    "soil_moisture_mean_24h": 0.26,
    "soil_moisture_trend": -0.001,
    "ndvi_mean_24h": 0.72,
    "vpd": 1.2,
    "cwsi": 0.48,
    "precip_forecast_24h": 0.0,
    "days_since_last_irrigation": 2,
    "crop_type_encoded": 1,
    "growth_stage_encoded": 1
  }'
```

## 👀 Step 6: Monitor Data Flow

```bash
# Monitor sensor readings entering Kafka
docker exec -i -t crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic raw-telemetry

# Monitor preprocessed features
docker exec -i -t crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic preprocessed-data

# Monitor final ensemble predictions
docker exec -i -t crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic stress-predictions

# Monitor irrigation commands
docker exec -i -t crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic irrigation-commands
```

## 🔍 Step 7: View Logs

```bash
# View all service logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f sensor-ingest
docker-compose logs -f ml-inference
docker-compose logs -f irrigation-decision

# View infrastructure logs
docker-compose -f infra/docker-compose.yml logs -f
```

## 🗄️ Step 8: Access Databases

```bash
# Connect to TimescaleDB (sensor data)
docker exec -i -t crop-timescaledb psql -U cropuser -d cropdb -c "SELECT * FROM sensor_readings LIMIT 5;"

# Connect to PostgreSQL (config data)
docker exec -i -t crop-postgres psql -U configuser -d configdb -c "SELECT * FROM farms;"

# Check Redis cache
docker exec -i -t crop-redis redis-cli ping
docker exec -i -t crop-redis redis-cli keys "*"

# Access MinIO console
open http://localhost:9001 (user: minioadmin, pass: minioadmin123)
```

## 📊 Step 9: Test the Full Pipeline

```bash
# 1. Send sensor data (MQTT)
mosquitto_pub -h localhost -t "farms/farm01/zones/north-tomato/sensors/moisture" \
  -m '{"sensor_id": "tomato_north_01", "farm_id": "farm01", "zone_id": "north-tomato", "readings": {"soil_moisture_vwc": 0.22, "soil_temp_5cm": 23.1, "air_temp": 29.5, "rh_percent": 52, "soil_ec": 1.3}}'

# 2. Verify data flows through Kafka topics
docker exec -i -t crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic stress-predictions \
  --max-messages 1

# 3. Check irrigation commands generated
docker exec -i -t crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic irrigation-commands \
  --max-messages 1

# 4. Query predictions from database
docker exec -i -t crop-timescaledb psql -U cropuser -d cropdb \
  -c "SELECT * FROM sensor_readings ORDER BY time DESC LIMIT 3;"
```

## 🧪 Step 10: Performance Testing

```bash
# Simulate high-throughput sensor data
for i in {1..100}; do
  mosquitto_pub -h localhost -t "farms/farm01/zones/zone01/sensors/moisture" \
    -m "{\"sensor_id\": \"sensor_$i\", \"farm_id\": \"farm01\", \"zone_id\": \"zone01\", \"readings\": {\"soil_moisture_vwc\": $(python3 -c "import random; print(round(random.uniform(0.18, 0.35), 2))\")}}"
  sleep 0.1
done

# Monitor Kafka consumer lag
docker exec -i -t crop-kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --group ml-inference-xgb \
  --describe

# Check service metrics
curl http://localhost:8002/health
curl http://localhost:8004/health
```

## 🔧 Configuration

### Environment Variables

Edit `.env` file before starting:

```bash
# MQTT Configuration (match field sensor settings)
MQTT_USERNAME=field_node
MQTT_PASSWORD=your_secure_password

# Weather API (get from OpenWeatherMap)
OPENWEATHERMAP_API_KEY=your_api_key

# Database Credentials (CHANGE THESE IN PRODUCTION)
POSTGRES_PASSWORD=strong_password_here
CONFIG_PASSWORD=strong_password_here
MLFLOW_SECRET=strong_secret_here

# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS=kafka:9092

# Model URIs (when you have trained models in MLflow)
MLFLOW_XGB_MODEL_URI=models:/crop-stress-xgboost/Production
MLFLOW_LSTM_MODEL_URI=models:/crop-stress-lstm/Production
```

### Changing Ports

If ports are already in use, edit `docker-compose.yml` and change port mappings:

```yaml
# Change from 8000:8000 to 9000:8000 if 8000 is taken
ports:
  - "9000:8000"
```

## 🗑️ Stopping Services

```bash
# Stop application services
docker-compose down

# Stop infrastructure
docker-compose -f infra/docker-compose.yml down

# Stop everything and remove volumes (DATA LOSS WARNING)
docker-compose down -v
docker-compose -f infra/docker-compose.yml down -v
```

## 🔍 Troubleshooting

### Services not starting
```bash
# Check logs for errors
docker-compose logs <service-name>

# Restart specific service
docker-compose restart <service-name>

# Rebuild service
docker-compose up -d --build <service-name>
```

### Kafka not connecting
```bash
# Wait for Kafka to be fully ready (2-3 minutes after startup)
# Check Kafka health
docker exec -i -t crop-kafka kafka-broker-api-versions --bootstrap-server localhost:9092
```

### Database connection issues
```bash
# Check if databases are ready
docker exec -i -t crop-timescaledb pg_isready -U cropuser
docker exec -i -t crop-postgres pg_isready -U configuser
```

### Port conflicts
```bash
# Find what's using the port
netstat -an | grep :8000

# Or use Docker on different port (see Configuration section)
```

## 📊 Expected Output

When you send sensor data, you should see:

1. **Raw telemetry** in Kafka topic `raw-telemetry`
2. **Preprocessed features** in `preprocessed-data`
3. **XGBoost prediction** in `stress-predictions-xgb`
4. **LSTM prediction** in `stress-predictions-lstm`
5. **Combined ensemble** in `stress-predictions`
6. **Irrigation command** in `irrigation-commands` (if stress detected)

Example prediction output:
```json
{
  "prediction_id": "pred-12345",
  "zone_id": "north-tomato",
  "stress_level": "moderate_stress",
  "confidence": 0.82,
  "probabilities": {
    "healthy": 0.15,
    "moderate_stress": 0.68,
    "high_stress": 0.17
  }
}
```

## 🎯 Success Criteria

✅ System is running if:
- All health checks return "healthy"
- Kafka topics show data flowing
- Predictions are generated from sensor input
- Database has sensor readings stored
- No errors in service logs

## 📞 Support

- Check `IMPLEMENTATION_STATUS.md` for detailed architecture
- Check README.md for project overview
- Review service logs for specific errors
- Verify Kafka topics with kafka-console-consumer

---

**Ready to run!** 🚀
