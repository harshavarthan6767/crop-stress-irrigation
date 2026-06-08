import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import { Zone, Alert } from '@/types';
import { zoneAPI, alertAPI } from '@/utils/api';
import Layout from '@/components/Layout';
import LoadingSpinner from '@/components/LoadingSpinner';
import StressChart from '@/components/StressChart';
import AlertBanner from '@/components/AlertBanner';

export default function ZoneDetailPage() {
  const router = useRouter();
  const { zoneId } = router.query;
  const [zone, setZone] = useState<Zone | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [irrigationMinutes, setIrrigationMinutes] = useState(30);
  const [irrigating, setIrrigating] = useState(false);

  useEffect(() => {
    if (!zoneId) return;

    const fetchData = async () => {
      try {
        const [zoneRes, alertsRes] = await Promise.all([
          zoneAPI.getZone(zoneId as string),
          alertAPI.getRecentAlerts(5)
        ]);

        setZone(zoneRes.data);
        setAlerts(alertsRes.data.filter((a: Alert) => a.zone_id === zoneId));
      } catch (error) {
        console.error('Failed to load zone details:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [zoneId]);

  const handleIrrigate = async () => {
    if (!zoneId || irrigating) return;

    setIrrigating(true);
    try {
      await zoneAPI.triggerIrrigation(zoneId as string, irrigationMinutes);
      alert(`Irrigation triggered for ${irrigationMinutes} minutes`);
    } catch (error) {
      console.error('Failed to trigger irrigation:', error);
      alert('Failed to trigger irrigation');
    } finally {
      setIrrigating(false);
    }
  };

  const getStressBadgeClass = (stress?: string) => {
    switch (stress) {
      case 'healthy': return 'bg-green-100 text-green-800';
      case 'moderate_stress': return 'bg-yellow-100 text-yellow-800';
      case 'high_stress': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!zone) return <div>Zone not found</div>;

  return (
    <Layout title={`Zone: ${zone.zone_name || zone.zone_id}`}>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900">
            {zone.zone_name || 'Unnamed Zone'}
          </h1>
          <p className="mt-2 text-gray-600">Zone ID: {zone.zone_id}</p>
        </div>

        {/* Alerts */}
        {alerts.length > 0 && (
          <div className="mb-8">
            <AlertBanner alerts={alerts} />
          </div>
        )}

        {/* Status Cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">Current Stress</h3>
            <div className="mt-2">
              <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${getStressBadgeClass(zone.current_stress)}`}>
                {(zone.current_stress || 'Unknown').replace('_', ' ')}
              </span>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">Confidence</h3>
            <p className="text-2xl font-bold text-gray-900">
              {Math.round((zone.confidence || 0) * 100)}%
            </p>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">Soil Moisture</h3>
            <p className="text-2xl font-bold text-blue-600">
              {((zone.soil_moisture_vwc || 0) * 100).toFixed(1)}%
            </p>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">Last Updated</h3>
            <p className="text-sm text-gray-900">
              {new Date(zone.last_updated || Date.now()).toLocaleString()}
            </p>
          </div>
        </div>

        {/* Charts */}
        <div className="bg-white rounded-lg shadow mb-8">
          <div className="p-6">
            <StressChart zones={[zone]} title="Stress Index & Soil Moisture Trend" />
          </div>
        </div>

        {/* Zone Information */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
          {/* Details */}
          <div className="bg-white rounded-lg shadow">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Zone Details</h3>
            </div>
            <div className="p-6 space-y-4">
              <div className="flex justify-between">
                <span className="text-sm text-gray-500">Crop Type</span>
                <span className="text-sm font-medium">{zone.crop_type || 'Unknown'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-sm text-gray-500">Growth Stage</span>
                <span className="text-sm font-medium">{zone.growth_stage || 'Unknown'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-sm text-gray-500">Area</span>
                <span className="text-sm font-medium">{zone.area_sqm || 0} m²</span>
              </div>
              {zone.latitude !== undefined && (
                <div className="flex justify-between">
                  <span className="text-sm text-gray-500">Location</span>
                  <span className="text-sm font-mono">{zone.latitude.toFixed(4)}°, {zone.longitude?.toFixed(4)}°</span>
                </div>
              )}
            </div>
          </div>

          {/* Irrigation Controls */}
          <div className="bg-white rounded-lg shadow">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Irrigation Control</h3>
            </div>
            <div className="p-6">
              <div className="mb-4">
                <label htmlFor="irrigation-minutes" className="block text-sm font-medium text-gray-700 mb-2">
                  Duration (minutes)
                </label>
                <input
                  id="irrigation-minutes"
                  type="number"
                  min="5"
                  max="120"
                  value={irrigationMinutes}
                  onChange={(e) => setIrrigationMinutes(Number(e.target.value))}
                  className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
                />
              </div>

              <button
                onClick={handleIrrigate}
                disabled={irrigating}
                className={`w-full py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white ${
                  irrigating
                    ? 'bg-gray-400 cursor-not-allowed'
                    : 'bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500'
                }`}
              >
                {irrigating ? 'Triggering Irrigation...' : 'Trigger Irrigation'}
              </button>

              <div className="mt-4 text-xs text-gray-500">
                <p>• Irrigation decisions are based on stress predictions and soil moisture</p>
                <p>• Manual irrigation will override automatic scheduling for this zone</p>
              </div>
            </div>
          </div>
        </div>

        {/* Recent Alerts */}
        {alerts.length > 0 && (
          <div className="bg-white rounded-lg shadow">
            <div className="px-6 py-4 border-b border-gray-200">
              <h3 className="text-lg font-medium text-gray-900">Recent Alerts</h3>
            </div>
            <div className="p-6">
              <div className="space-y-3">
                {alerts.map((alert) => (
                  <div key={alert.alert_id} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0">
                    <div>
                      <p className="text-sm font-medium text-gray-900">
                        {(alert.alert_type || 'Unknown').replace('_', ' ')}
                      </p>
                      <p className="text-xs text-gray-500">
                        {new Date(alert.sent_at).toLocaleString()}
                      </p>
                    </div>
                    <div className={`px-2 py-1 text-xs font-medium rounded-full ${getStressBadgeClass(alert.alert_type)}`}>
                      {(alert.alert_type || 'Unknown').replace('_', ' ')}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
}