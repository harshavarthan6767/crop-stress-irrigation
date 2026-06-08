#!/usr/bin/env python3
"""
XGBoost Model Training Pipeline
Trains crop stress prediction model using sensor data
"""

import os
import sys
import argparse
import logging
from datetime import datetime
from pathlib import Path
import pandas as pd
import numpy as np
import mlflow
import mlflow.sklearn
import xgboost as xgb
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.metrics import classification_report, confusion_matrix, f1_score, accuracy_score
from sklearn.preprocessing import StandardScaler
import joblib

# Setup paths
sys.path.append('/app')
from feature_engineering import build_feature_vector, compute_ndvi_delta, calculate_vpd, calculate_cwsi

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# MLflow setup
MLFLOW_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
mlflow.set_tracking_uri(MLFLOW_URI)

class XGBTrainer:
    """XGBoost training class"""

    def __init__(self, experiment_name: str = "crop-stress-xgboost", run_name: str = None):
        self.experiment_name = experiment_name
        self.run_name = run_name or f"xgb_run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.training_params = {
            "model_type": "xgboost",
            "class_weight": "balanced",
            "random_state": 42
        }
        self.model = None
        self.scaler = None

    def load_training_data(self, csv_path: str) -> pd.DataFrame:
        """Load training data from CSV"""
        logger.info(f"Loading training data from {csv_path}")

        df = pd.read_csv(csv_path)

        logger.info(f"Loaded {len(df)} rows, {len(df.columns)} columns")
        logger.info(f"Columns: {df.columns.tolist()}")
        logger.info(f"Class distribution:")
        logger.info(f"\n{df['stress_level'].value_counts()}")

        return df

    def feature_engineering(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create and enhance features"""
        logger.info("Engineering features...")

        # Add derived features
        df['vpd'] = df.apply(lambda row: calculate_vpd(row['air_temp'], row['rh_percent']), axis=1)

        # Add CWSI if canopy temp available
        if 'canopy_temp' in df.columns:
            df['cwsi'] = df.apply(lambda row: calculate_cwsi(
                row['canopy_temp'],
                row['air_temp'],
                row['vpd'],
                row['solar_radiation']
            ), axis=1)

        # Add rolling averages (simulated)
        df['soil_moisture_mean_24h'] = df['soil_moisture_vwc'].rolling(8, min_periods=1).mean()
        df['soil_moisture_std_24h'] = df['soil_moisture_vwc'].rolling(8, min_periods=1).std()
        df['soil_moisture_trend'] = df['soil_moisture_vwc'].diff().fillna(0)

        # NDVI deltas
        if 'ndvi' in df.columns:
            df['ndvi_delta_24h'] = df['ndvi'].diff().fillna(0)

        logger.info(f"Feature engineering complete: {len(df.columns)} features")
        return df

    def prepare_features(self, df: pd.DataFrame):
        """Extract and prepare feature matrix"""
        # Define the 28 features
        feature_columns = [
            'soil_moisture_vwc', 'soil_temp_5cm', 'soil_ec',
            'air_temp', 'rh_percent', 'solar_radiation', 'ndvi',
            'soil_moisture_mean_24h', 'soil_moisture_trend',
            'vpd', 'temp_max_forecast', 'days_since_last_irrigation'
        ]

        # Add optional features if present
        optional = ['soil_ph', 'canopy_temp', 'cwsi', 'ndvi_delta_24h']
        for col in optional:
            if col in df.columns:
                feature_columns.append(col)

        # Select features
        X = df[feature_columns].fillna(0)
        y = df['stress_level']  # Should be: healthy, moderate_stress, high_stress

        logger.info(f"Feature matrix shape: {X.shape}")
        logger.info(f"Features: {X.columns.tolist()}")

        return X, y

    def split_data(self, X, y):
        """Split into train/validation/test sets"""
        logger.info("Splitting data...")

        # First split: train + temp
        X_train, X_temp, y_train, y_temp = train_test_split(
            X, y, test_size=0.3, random_state=42, stratify=y
        )

        # Second split: validation + test
        X_val, X_test, y_val, y_test = train_test_split(
            X_temp, y_temp, test_size=0.5, random_state=42, stratify=y_temp
        )

        logger.info(f"Train: {len(X_train)}, Val: {len(X_val)}, Test: {len(X_test)}")

        return X_train, X_val, X_test, y_train, y_val, y_test

    def train(self, X_train, y_train, X_val, y_val):
        """Train XGBoost model"""
        logger.info("Training XGBoost model...")

        # Encode labels
        label_mapping = {'healthy': 0, 'moderate_stress': 1, 'high_stress': 2}
        y_train_enc = y_train.map(label_mapping)
        y_val_enc = y_val.map(label_mapping)

        # Scale features
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_val_scaled = self.scaler.transform(X_val)

        # XGBoost parameters
        xgb_params = {
            'objective': 'multi:softprob',
            'num_class': 3,
            'max_depth': 6,
            'learning_rate': 0.1,
            'n_estimators': 200,
            'subsample': 0.8,
            'colsample_bytree': 0.8,
            'random_state': 42,
            'eval_metric': ['mlogloss', 'merror']
        }

        # Create DMatrix
        dtrain = xgb.DMatrix(X_train_scaled, label=y_train_enc)
        dval = xgb.DMatrix(X_val_scaled, label=y_val_enc)

        # Training callbacks
        callbacks = [
            xgb.callback.EvaluationMetric(metric='merror', name='val_error'),
            xgb.callback.EarlyStopping(rounds=50, save_best=True)
        ]

        # Train model
        self.model = xgb.train(
            xgb_params,
            dtrain,
            num_boost_round=200,
            evals=[(dval, 'validation')],
            callbacks=callbacks,
            verbose_eval=10
        )

        logger.info("Training complete!")

        return self.model

    def evaluate(self, X_test, y_test):
        """Evaluate model on test set"""
        logger.info("Evaluating model...")

        # Encode labels
        label_mapping = {'healthy': 0, 'moderate_stress': 1, 'high_stress': 2}
        y_test_enc = y_test.map(label_mapping)

        # Scale features
        X_test_scaled = self.scaler.transform(X_test)

        # Predict
        dtest = xgb.DMatrix(X_test_scaled)
        y_pred_proba = self.model.predict(dtest)
        y_pred = np.argmax(y_pred_proba, axis=1)

        # Calculate metrics
        accuracy = accuracy_score(y_test_enc, y_pred)
        f1_macro = f1_score(y_test_enc, y_pred, average='macro')

        logger.info(f"Test Accuracy: {accuracy:.4f}")
        logger.info(f"Test F1 (macro): {f1_macro:.4f}")
        logger.info(f"\nClassification Report:\n{classification_report(y_test_enc, y_pred, target_names=['healthy', 'moderate_stress', 'high_stress'])}")

        # Confusion matrix
        cm = confusion_matrix(y_test_enc, y_pred)
        logger.info(f"\nConfusion Matrix:\n{cm}")

        return {
            'accuracy': accuracy,
            'f1_macro': f1_macro,
            'confusion_matrix': cm
        }

    def log_to_mlflow(self, metrics: Dict[str, float], model_path: str):
        """Log training run to MLflow"""
        logger.info("Logging to MLflow...")

        mlflow.set_experiment(self.experiment_name)

        with mlflow.start_run(run_name=self.run_name) as run:
            # Log parameters
            mlflow.log_params(self.training_params)
            mlflow.log_params({
                'feature_count': 28,
                'feature_list': ['soil_moisture_vwc', 'soil_temp_5cm', 'air_temp', 'rh_percent', 'ndvi', 'vpd', 'cwsi']
            })

            # Log metrics
            for metric, value in metrics.items():
                if metric != 'confusion_matrix':
                    mlflow.log_metric(metric, value)

            # Log model
            mlflow.sklearn.log_model(
                self.scaler,
                "scaler",
                registered_model_name="crop-stress-scaler"
            )

            # Log XGBoost model (custom artifact)
            if os.path.exists(model_path):
                mlflow.log_artifact(model_path, "model")

            # Tag run
            mlflow.set_tag("model_type", "xgboost")
            mlflow.set_tag("dataset_version", "v1.0")

            logger.info(f"MLflow run: {run.info.run_id}")
            logger.info(f"MLflow experiment: {self.experiment_name}")

            return run.info.run_id

    def save_model(self, model_path: str):
        """Save model and scaler to disk"""
        # Save XGBoost model
        self.model.save_model(model_path)
        logger.info(f"Model saved to {model_path}")

        # Save scaler
        scaler_path = model_path.replace('.xgb', '_scaler.joblib')
        joblib.dump(self.scaler, scaler_path)
        logger.info(f"Scaler saved to {scaler_path}")


def main():
    parser = argparse.ArgumentParser(description='Train XGBoost crop stress model')
    parser.add_argument('--data', type=str, required=True, help='Path to training CSV')
    parser.add_argument('--model-out', type=str, default='./models/xgboost.xgb', help='Path to save model')
    parser.add_argument('--experiment', type=str, default='crop-stress-xgboost', help='MLflow experiment name')
    parser.add_argument('--run-name', type=str, default=None, help='MLflow run name')
    parser.add_argument('--register-model', action='store_true', help='Register model in MLflow')

    args = parser.parse_args()

    # Create output directory
    Path(args.model_out).parent.mkdir(parents=True, exist_ok=True)

    # Initialize trainer
    trainer = XGBTrainer(args.experiment, args.run_name)

    # Load data
    df = trainer.load_training_data(args.data)

    # Feature engineering
    df = trainer.feature_engineering(df)

    # Prepare features
    X, y = trainer.prepare_features(df)

    # Split data
    X_train, X_val, X_test, y_train, y_val, y_test = trainer.split_data(X, y)

    # Train
    model = trainer.train(X_train, y_train, X_val, y_val)

    # Evaluate
    metrics = trainer.evaluate(X_test, y_test)

    # Save model
    trainer.save_model(args.model_out)

    # Log to MLflow
    trainer.log_to_mlflow(metrics, args.model_out)

    logger.info("Training pipeline complete!")


if __name__ == "__main__":
    main()

