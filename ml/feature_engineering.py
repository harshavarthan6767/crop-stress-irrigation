"""
Feature Engineering Utilities
Used by both training pipeline and real-time preprocessing
"""

import numpy as np


def calculate_vpd(air_temp: float, rh_percent: float) -> float:
    """Calculate Vapor Pressure Deficit (kPa)"""
    # Tetens formula for saturation vapor pressure (kPa)
    svp = 0.61078 * np.exp((17.27 * air_temp) / (air_temp + 237.3))
    # Actual vapor pressure
    avp = svp * (rh_percent / 100.0)
    # Vapor pressure deficit
    vpd = svp - avp
    return max(0, vpd)  # Ensure non-negative


def calculate_cwsi(canopy_temp: float, air_temp: float, vpd: float, solar_radiation: float) -> float:
    """Calculate Crop Water Stress Index (0-1)"""
    if not all([canopy_temp, air_temp, vpd, solar_radiation]):
        return 0.0

    try:
        # Lower baseline (non-water-stressed)
        a = 1.41
        b = -0.79
        twet = a * vpd + b + air_temp

        # Upper baseline (max stress)
        c = -0.5
        d = 0.5
        tdry = c * (canopy_temp - air_temp) + d + air_temp
        # Compute CWSI
        cwsi = (canopy_temp - twet) / (tdry - twet)
        return max(0.0, min(1.0, cwsi))
    except:
        return 0.0


def build_feature_vector(row: dict) -> dict:
    """Build feature vector for crop stress prediction"""
    features = {
        'soil_moisture_vwc': row.get('soil_moisture_vwc', 0.25),
        'soil_temp_5cm': row.get('soil_temp_5cm', 20.0),
        'soil_ec': row.get('soil_ec', 1.0),
        'soil_ph': row.get('soil_ph', 6.5),
        'canopy_temp': row.get('canopy_temp', 25.0),
        'air_temp': row.get('air_temp', 22.0),
        'rh_percent': row.get('rh_percent', 60.0),
        'solar_radiation': row.get('solar_radiation', 400.0),
        'ndvi': row.get('ndvi', 0.70),
        'soil_moisture_mean_24h': row.get('soil_moisture_mean_24h', 0.26),
        'soil_moisture_trend': row.get('soil_moisture_trend', 0.0),
        'ndvi_mean_24h': row.get('ndvi_mean_24h', 0.70),
        'ndvi_delta_24h': row.get('ndvi_delta_24h', 0.0),
        'vpd': calculate_vpd(row.get('air_temp', 22.0), row.get('rh_percent', 60.0)),
        'cwsi': row.get('cwsi', 0.0),
        'solar_radiation_mj_m2_day': (row.get('solar_radiation', 400.0) * 24) / 1000,
        'precip_forecast_24h': row.get('precip_forecast_24h', 0.0),
        'temp_max_forecast': row.get('temp_max_forecast', 28.0),
        'days_since_last_irrigation': row.get('days_since_last_irrigation', 2),
        'crop_type_encoded': row.get('crop_type_encoded', 1),
        'growth_stage_encoded': row.get('growth_stage_encoded', 1)
    }

    return features


def compute_ndvi_delta(current_ndvi: float, historical_ndvi: float) -> float:
    """Compute NDVI change from historical baseline"""
    if historical_ndvi == 0:
        return 0.0
    return (current_ndvi - historical_ndvi) / historical_ndvi

