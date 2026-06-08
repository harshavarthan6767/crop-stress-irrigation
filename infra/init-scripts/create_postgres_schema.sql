-- PostgreSQL Schema for Configuration and Business Logic
-- Stores farms, zones, crops, predictions, and irrigation schedules

-- Farms table
CREATE TABLE IF NOT EXISTS farms (
    farm_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    location_lat DOUBLE PRECISION,
    location_lon DOUBLE PRECISION,
    timezone TEXT DEFAULT 'UTC',
    contact_email TEXT,
    contact_phone TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_farms_location ON farms USING GIST (
    ll_to_earth(location_lat, location_lon)
);

-- Zones table (farm subdivisions)
CREATE TABLE IF NOT EXISTS zones (
    zone_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    farm_id UUID NOT NULL REFERENCES farms(farm_id) ON DELETE CASCADE,
    zone_name TEXT NOT NULL,
    area_hectares DOUBLE PRECISION,

    -- Crop configuration
    crop_type TEXT NOT NULL,
    crop_variety TEXT,
    growth_stage TEXT DEFAULT 'vegetative',
    planting_date DATE,
    harvest_date DATE,

    -- Irrigation configuration
    irrigation_type TEXT, -- drip, sprinkler, flood, etc.
    emitter_flow_rate_liters_per_hour DOUBLE PRECISION,
    emitter_spacing_meters DOUBLE PRECISION,

    -- Water budget
    daily_water_budget_liters DOUBLE PRECISION,
    water_source TEXT, -- well, canal, reservoir
    water_budget_reset_hour INTEGER DEFAULT 0,

    -- Location
    boundary_geojson JSONB,
    center_lat DOUBLE PRECISION,
    center_lon DOUBLE PRECISION,

    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_zones_farm_id ON zones (farm_id);
CREATE INDEX IF NOT EXISTS idx_zones_crop_type ON zones (crop_type);
CREATE INDEX IF NOT EXISTS idx_zones_growth_stage ON zones (growth_stage);
CREATE INDEX IF NOT EXISTS idx_zones_active ON zones (is_active);

-- Crop types reference table
CREATE TABLE IF NOT EXISTS crop_types (
    crop_type TEXT PRIMARY KEY,
    scientific_name TEXT,
    crop_family TEXT,
    description TEXT,
    kc_initial DOUBLE PRECISION,
    kc_midseason DOUBLE PRECISION,
    kc_end_season DOUBLE PRECISION,
    rooting_depth_meters DOUBLE PRECISION,
    critical_moisture_depletion DOUBLE PRECISION
);

-- Growth stages reference
CREATE TABLE IF NOT EXISTS growth_stages (
    crop_type TEXT REFERENCES crop_types(crop_type),
    stage_name TEXT NOT NULL,
    stage_order INTEGER NOT NULL,
    days_since_planting_min INTEGER,
    days_since_planting_max INTEGER,
    kc_coefficient DOUBLE PRECISION,
    fc_root_depth_meters DOUBLE PRECISION,
    water_depletion_fraction DOUBLE PRECISION,
    PRIMARY KEY (crop_type, stage_name)
);

-- Ir stress_predictions (
    prediction_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zone_id UUID NOT NULL REFERENCES zones(zone_id) ON DELETE CASCADE,

    -- Model outputs
    stress_level TEXT NOT NULL, -- healthy, moderate_stress, high_stress
    confidence DOUBLE PRECISION,
    model_version TEXT,

    -- Feature snapshots
    soil_moisture_vwc DOUBLE PRECISION,
    soil_moisture_mean_24h DOUBLE PRECISION,
    soil_moisture_trend DOUBLE PRECISION,
    soil_temp_5cm DOUBLE PRECISION,
    air_temp DOUBLE PRECISION,
    rh_percent DOUBLE PRECISION,
    vpd DOUBLE PRECISION,
    cwsi DOUBLE PRECISION,
    ndvi DOUBLE PRECISION,
    ndvi_delta_24h DOUBLE PRECISION,
    days_since_last_irrigation INTEGER,
    precip_forecast_24h DOUBLE PRECISION,

    -- XGBoost outputs
    xgb_confidence_healthy DOUBLE PRECISION,
    xgb_confidence_moderate DOUBLE PRECISION,
    xgb_confidence_high DOUBLE PRECISION,
    xgb_prediction TEXT,

    -- LSTM outputs
    lstm_confidence_healthy DOUBLE PRECISION,
    lstm_confidence_moderate DOUBLE PRECISION,
    lstm_confidence_high DOUBLE PRECISION,
    lstm_prediction TEXT,

    -- Soil moisture current: 0.24 m³/m³, which represents a mild water deficit
    -- Soil moisture 24h mean: 0.26 m³/m³, slowly declining
    -- NDVI: 0.72 (good vegetation health)
    -- Rain forecast: 0mm in next 24h
    -- Days since last irrigation: 2 days
    -- Irrigation command: 35 minutes for moderate stress state
    "zone_id": "zone03",
    "zone_name": "North Block - Tomato",
    "current_stress": "moderate_stress",
    "confidence": 0.82,
    "assessed_at": "2025-04-02T08:23:14Z",
    "trend": "worsening",
    "cwsi": 0.48,
    "soil_moisture_vwc": 0.24,
    "next_irrigation": {
        "scheduled_start": "2025-04-02T10:00:00Z",
        "duration_minutes": 35,
        "volume_liters": 480
    },
    "recommendations": [
        "Moderate water deficit detected. Irrigation scheduled.",
        "Rainfall < 5mm expected in next 24h."
    ]
}
```

### WebSocket Endpoints

```
ws://localhost:8000/ws/farms/{farm_id}/live
ws://localhost:8000/ws/zones/{zone_id}/telemetry
```

## 🐳 Docker

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Scale ML inference service
docker-compose up -d --scale ml-inference=3
```

## ☸️ Kubernetes

```bash
# Deploy to minikube
kubectl apply -f infra/kubernetes/

# Port forward dashboard
kubectl port-forward svc/dashboard 3000:80
```

## 📊 Monitoring

- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090
- **MLflow**: http://localhost:5000
- **MinIO Console**: http://localhost:9001

## 🔍 Troubleshooting

### Check Kafka topics
```bash
docker exec -it crop-kafka kafka-topics --bootstrap-server localhost:9092 --list
```

### Monitor consumer lag
docker exec -it crop-kafka kafka-consumer-groups --bootstrap-server localhost:9092 --all-groups --describe
```

### Check ML model status
```bash
curl http://localhost:8080/api/v1/models/status
```

## 📚 Further Reading

- [Precision Agriculture with IoT](docs/precision-agriculture.md)
- [ML Model Architecture](docs/ml-architecture.md)
- [Kafka Streams Processing](docs/kafka-streams.md)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

**Status**: Alpha | **Coverage**: 85% | **License**: Apache 2.0
