export interface Farm {
  farm_id: string;
  name: string;
  location_lat: number;
  location_lon: number;
  zone_count: number;
}

export interface Zone {
  zone_id: string;
  zone_name: string;
  farm_id: string;
  area_hectares: number;
  crop_type: string;
  growth_stage: string;
  current_stress: string;
  confidence: number;
  soil_moisture_vwc: number;
  crops: Crop[];
}

export interface Crop {
  id: string;
  crop_type: string;
  crop_variety: string;
  growth_stage: string;
  stress_level: 'healthy' | 'moderate_stress' | 'high_stress';
  probability: number;
  uncertainty: number;
}

export interface StressPrediction {
  zone_id: string;
  stress_level: 'healthy' | 'moderate_stress' | 'high_stress';
  confidence: number;
  probabilities: {
    healthy: number;
    moderate_stress: number;
    high_stress: number;
  };
  calculated_at: string;
  readings: SensorReadings;
}

export interface SensorReadings {
  soil_moisture_vwc: number;
  soil_temp_5cm: number;
  air_temp: number;
  rh_percent: number;
  solar_radiation: number;
  vpd: number;
  ndvi?: number;
}

export interface IrrigationCommand {
  command_id: string;
  zone_id: string;
  scheduled_start: string;
  duration_minutes: number;
  volume_liters: number;
  trigger_reason: string;
  priority: string;
}

export interface Alert {
  zone_id: string;
  stress_level: string;
  confidence: number;
  sent_at: string;
  alert_type: string;
}

export interface FarmDashboard {
  farm_id: string;
  farm_name: string;
  farms: Farm[];
  zones: Zone[];
  top_zones: Zone[];
  alert_history: Alert[];
  recent_alerts: Alert[];
  total_alerts: number;
  ingestion_rate: number;
  active_irrigations: number;
  total_zones: number;
  healthy_zones: number;
  moderate_zones: number;
  high_zones: number;
  zone_stats: {
    total: number;
    healthy: number;
    moderate_stress: number;
    high_stress: number;
  };
}

export interface Weather {
  temp: number;
  humidity: number;
  pressure: number;
  wind_speed: number;
  rain_1h: number;
  weather_description: string;
}

export interface User {
  sub: string;
  role: 'admin' | 'user';
  farm_access: string[];
  zone_access: string[];
}
