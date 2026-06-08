-- TimescaleDB Schema for Sensor Data
-- Creates hypertables for time-series sensor readings with 2-year retention

-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- Sensor readings hypertable
CREATE TABLE IF NOT EXISTS sensor_readings (
    time TIMESTAMPTZ NOT NULL,
    sensor_id TEXT NOT NULL,
    farm_id TEXT NOT NULL,
    zone_id TEXT NOT NULL,

    -- Core sensor readings
    soil_moisture_vwc DOUBLE PRECISION,
    soil_temp_5cm DOUBLE PRECISION,
    soil_temp_20cm DOUBLE PRECISION,
    soil_ec DOUBLE PRECISION,
    soil_ph DOUBLE PRECISION,
    canopy_temp DOUBLE PRECISION,
    air_temp DOUBLE PRECISION,
    rh_percent DOUBLE PRECISION,
    solar_radiation DOUBLE PRECISION,
    ndvi DOUBLE PRECISION,

    -- Metadata
    data_quality TEXT DEFAULT 'good',
    imputed BOOLEAN DEFAULT FALSE,
    imputation_method TEXT,
    outlier_flags JSONB,

    -- Index columns
    PRIMARY KEY (time, sensor_id, zone_id)
);

-- Convert to hypertable
SELECT create_hypertable('sensor_readings', 'time',
    if_not_exists => TRUE,
    create_default_indexes => FALSE
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_sensor_readings_sensor_id
    ON sensor_readings (sensor_id, time DESC);
CREATE INDEX IF NOT EXISTS idx_sensor_readings_zone_id
    ON sensor_readings (zone_id, time DESC);
CREATE INDEX IF NOT EXISTS idx_sensor_readings_farm_id
    ON sensor_readings (farm_id, time DESC);
CREATE INDEX IF NOT EXISTS idx_sensor_readings_quality
    ON sensor_readings (data_quality, time DESC);

-- Enable compression for older data
ALTER TABLE sensor_readings SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'sensor_id',
    timescaledb.compress_orderby = 'time DESC'
);

-- Add retention policy: keep 2 years
SELECT add_retention_policy('sensor_readings', INTERVAL '2 years');

-- Add compression policy: compress after 7 days
SELECT add_compression_policy('sensor_readings', compress_after => '7 days'::interval);

-- Continuous aggregate for hourly sensor statistics
CREATE MATERIALIZED VIEW IF NOT EXISTS sensor_hourly_stats
WITH (timescaledb.continuous) AS
SELECT
    time_bucket(INTERVAL '1 hour', time) AS bucket,
    sensor_id,
    zone_id,
    farm_id,
    AVG(soil_moisture_vwc) AS avg_moisture,
    MIN(soil_moisture_vwc) AS min_moisture,
    MAX(soil_moisture_vwc) AS max_moisture,
    STDDEV(soil_moisture_vwc) AS std_moisture,
    AVG(soil_temp_5cm) AS avg_temp,
    AVG(soil_ec) AS avg_ec,
    AVG(canopy_temp) AS avg_canopy_temp,
    COUNT(*) AS sample_count
FROM sensor_readings
GROUP BY bucket, sensor_id, zone_id, farm_id
WITH NO DATA;

-- Refresh policy for continuous aggregate
SELECT add_continuous_aggregate_policy('sensor_hourly_stats',
    start_offset => INTERVAL '1 hour',
    end_offset => INTERVAL '1 hour',
    schedule_interval => INTERVAL '1 hour'
);

-- Table for NDVI imagery (from drones/satellite)
CREATE TABLE IF NOT EXISTS ndvi_readings (
    time TIMESTAMPTZ NOT NULL,
    zone_id TEXT NOT NULL,
    farm_id TEXT NOT NULL,
    ndvi DOUBLE PRECISION,
    evi DOUBLE PRECISION,
    gndvi DOUBLE PRECISION,
    image_url TEXT,
    cloud_cover_percent DOUBLE PRECISION,
    PRIMARY KEY (time, zone_id)
);

SELECT create_hypertable('ndvi_readings', 'time', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_ndvi_zone_id ON ndvi_readings (zone_id, time DESC);

-- Table for weather station data
CREATE TABLE IF NOT EXISTS weather_readings (
    time TIMESTAMPTZ NOT NULL,
    farm_id TEXT NOT NULL,
    air_temp DOUBLE PRECISION,
    rh_percent DOUBLE PRECISION,
    wind_speed DOUBLE PRECISION,
    solar_radiation DOUBLE PRECISION,
    rainfall DOUBLE PRECISION,
    barometric_pressure DOUBLE PRECISION,
    PRIMARY KEY (time, farm_id)
);

SELECT create_hypertable('weather_readings', 'time', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_weather_farm_id ON weather_readings (farm_id, time DESC);

-- Audit log for data quality
CREATE TABLE IF NOT EXISTS data_quality_audit (
    time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sensor_id TEXT,
    zone_id TEXT,
    issue_type TEXT,
    severity TEXT,
    details JSONB,
    PRIMARY KEY (time, sensor_id)
);

SELECT create_hypertable('data_quality_audit', 'time', if_not_exists => TRUE);

-- Temp table for ML feature snapshots
CREATE TABLE IF NOT EXISTS ml_feature_snapshots (
    prediction_id TEXT,
    timestamp TIMESTAMPTZ NOT NULL,
    zone_id TEXT NOT NULL,
    features JSONB,
    PRIMARY KEY (prediction_id, timestamp)
);

SELECT create_hypertable('ml_feature_snapshots', 'timestamp', if_not_exists => TRUE);
