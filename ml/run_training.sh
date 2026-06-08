#!/bin/bash
# ML Training Pipeline Execution Script
cd "$(dirname "$0")"

echo "🚀 Starting ML Training Pipeline..."

# Check if training data exists
training_data=${1:-"./ml/datasets/training_data.csv"}

if [ ! -f "$training_data" ]; then
    echo "❌ Training data not found: $training_data"
    echo "Creating sample training data..."

    # Create minimal example dataset with header
    mkdir -p ./ml/datasets
    cat > "$training_data" << 'EOF'
sensor_id,timestamp,soil_moisture_vwc,soil_temp_5cm,soil_ec,soil_ph,canopy_temp,air_temp,rh_percent,solar_radiation,ndvi,days_since_last_irrigation,crop_type,growth_stage,stress_level
farm01_zone01,2025-04-01T00:00:00Z,0.32,22.5,1.2,6.8,25.2,23.1,55,450,0.75,2,tomato,flowering,healthy
farm01_zone01,2025-04-01T06:00:00Z,0.28,23.1,1.3,6.7,26.5,24.2,52,480,0.72,2,tomato,flowering,moderate_stress
farm01_zone01,2025-04-01T12:00:00Z,0.25,24.5,1.4,6.6,27.8,26.8,48,520,0.70,2,tomato,flowering,moderate_stress
farm01_zone01,2025-04-01T18:00:00Z,0.22,24.8,1.4,6.5,28.1,27.2,45,530,0.68,2,tomato,flowering,high_stress
farm01_zone01,2025-04-02T00:00:00Z,0.35,21.5,1.1,6.9,24.2,22.1,58,420,0.77,0,tomato,flowering,healthy
farm01_zone02,2025-04-01T00:00:00Z,0.30,22.1,1.1,6.7,25.5,23.8,54,440,0.73,1,corn,vegetative,healthy
farm01_zone02,2025-04-01T12:00:00Z,0.26,23.8,1.2,6.5,26.9,25.2,50,490,0.71,1,corn,vegetative,moderate_stress
farm01_zone02,2025-04-02T00:00:00Z,0.33,21.8,1.0,6.8,24.8,22.5,57,430,0.75,0,corn,vegetative,healthy
EOF

    echo "✅ Created training data at $training_data"
fi

# Run training pipeline
echo "📊 Using training data: $training_data"
echo "🏃 Running XGBoost training..."

python3 ./ml/train_xgb.py \
    --data "$training_data" \
    --model-out ./models/xgboost.xgb \
    --experiment \
    --run-name "production_run_$(date +%Y%m%d_%H%M)"

echo "✅ Training pipeline completed!"
