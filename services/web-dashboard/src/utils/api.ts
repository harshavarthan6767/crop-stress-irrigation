import axios from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_GATEWAY_URL || 'http://localhost:8009';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add auth token to requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const authAPI = {
  login: async (token: string) => {
    localStorage.setItem('auth_token', token);
    return api.get('/health');
  },
  logout: () => {
    localStorage.removeItem('auth_token');
  },
};

export const farmAPI = {
  getFarms: () => api.get('/farms'),
  getFarm: (farmId: string) => api.get(`/farms/${farmId}`),
  getFarmDashboard: (farmId: string) => api.get(`/farms/${farmId}/dashboard`),
  getWeather: (farmId: string, lat: number, lon: number) =>
    api.get(`/farms/${farmId}/weather?lat=${lat}&lon=${lon}`),
  getForecast: (farmId: string, lat: number, lon: number) =>
    api.get(`/farms/${farmId}/forecast?lat=${lat}&lon=${lon}`),
};

export const zoneAPI = {
  getZones: (farmId: string) => api.get(`/farms/${farmId}/zones`),
  getZone: (zoneId: string) => api.get(`/zones/${zoneId}`),
  getLatestPrediction: (zoneId: string) => api.get(`/zones/${zoneId}/predictions/latest`),
  getPredictionHistory: (zoneId: string, hours: number = 24) =>
    api.get(`/zones/${zoneId}/predictions/history?hours=${hours}`),
  triggerIrrigation: (zoneId: string, durationMinutes: number) =>
    api.post(`/zones/${zoneId}/irrigate?duration_minutes=${durationMinutes}`),
  getActuatorStatus: (zoneId: string) => api.get(`/zones/${zoneId}/actuator`),
};

export const mlAPI = {
  getModelsStatus: () => api.get('/models/status'),
};

export const alertAPI = {
  getRecentAlerts: (limit: number = 10) => api.get(`/alerts/recent?limit=${limit}`),
  getAlertStats: () => api.get('/alerts/stats'),
  testAlert: (zoneId: string, stressLevel: string, confidence: number) =>
    api.post(`/alerts/test?zone_id=${zoneId}&stress_level=${stressLevel}&confidence=${confidence}`),
};

export const servicesAPI = {
  getAllHealth: () => api.get('/health/all'),
  getServicesList: () => api.get('/services'),
};

export default api;
