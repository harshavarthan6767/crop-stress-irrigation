import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import { FarmDashboard, Alert, Zone } from '@/types';
import { farmAPI, alertAPI } from '@/utils/api';
import Layout from '@/components/Layout';
import StressChart from '@/components/StressChart';
import ZoneCard from '@/components/ZoneCard';
import AlertBanner from '@/components/AlertBanner';
import FarmSelector from '@/components/FarmSelector';
import LoadingSpinner from '@/components/LoadingSpinner';

export default function Dashboard() {
  const router = useRouter();
  const [farmId, setFarmId] = useState('farm01');
  const [dashboard, setDashboard] = useState<FarmDashboard | null>(null);
  const [recentAlerts, setRecentAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Check authentication on mount
  useEffect(() => {
    const token = localStorage.getItem('auth_token');
    if (!token) {
      router.push('/login');
      return;
    }

    const fetchDashboard = async () => {
      try {
        setLoading(true);
        const [dashboardRes, alertsRes] = await Promise.all([
          farmAPI.getFarmDashboard(farmId),
          alertAPI.getRecentAlerts(10)
        ]);

        setDashboard(dashboardRes.data);
        setRecentAlerts(alertsRes.data.recent_alerts || []);
      } catch (err: any) {
        setError(err.message || 'Failed to load dashboard');
        if (err.response?.status === 401) {
          localStorage.removeItem('auth_token');
          router.push('/login');
        }
      } finally {
        setLoading(false);
      }
    };

    fetchDashboard();
    // Refresh every 30 seconds
    const interval = setInterval(fetchDashboard, 30000);

    return () => clearInterval(interval);
  }, [farmId, router]);

  if (loading) return <LoadingSpinner />;
  if (error) return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center">
      <div className="bg-red-50 border border-red-200 rounded-lg p-6">
        <h2 className="text-red-800 font-semibold">Error Loading Dashboard</h2>
        <p className="text-red-600 mt-2">{error}</p>
        <button
          onClick={() => window.location.reload()}
          className="mt-4 px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700"
        >
          Retry
        </button>
      </div>
    </div>
  );

  if (!dashboard) return null;

  return (
    <Layout title="Farm Dashboard">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="mb-8">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Crop Stress Dashboard</h1>
              <p className="mt-2 text-gray-600">
                Real-time monitoring for {dashboard.farm_name || 'Farm'}
              </p>
            </div>
            <FarmSelector
              farms={dashboard.farms || []}
              selectedFarm={farmId}
              onChange={setFarmId}
            />
          </div>
        </div>

        {/* Alert Banner */}
        {recentAlerts.length > 0 && (
          <div className="mb-6">
            <AlertBanner alerts={recentAlerts} />
          </div>
        )}

        {/* Stats Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center">
              <div className="p-2 rounded-lg bg-green-100">
                <svg className="w-8 h-8 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 3h18v18H3V3zM7 7h10v10H7V7z" />
                </svg>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Total Zones</p>
                <p className="text-2xl font-semibold text-gray-900">{dashboard.total_zones || 0}</p>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center">
              <div className="p-2 rounded-lg bg-green-100">
                <svg className="w-8 h-8 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Healthy Zones</p>
                <p className="text-2xl font-semibold text-green-600">{dashboard.healthy_zones || 0}</p>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center">
              <div className="p-2 rounded-lg bg-yellow-100">
                <svg className="w-8 h-8 text-yellow-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.94-5h-2.5a2.5 2.5 0 00-2.5 2.5v5a2.5 2.5 0 002.5 2.5h5a2.5 2.5 0 002.5-2.5v-5a2.5 2.5 0 00-2.5-2.5h-2.5z" />
                </svg>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Moderate Stress</p>
                <p className="text-2xl font-semibold text-yellow-600">{dashboard.moderate_zones || 0}</p>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center">
              <div className="p-2 rounded-lg bg-red-100">
                <svg className="w-8 h-8 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">High Stress</p>
                <p className="text-2xl font-semibold text-red-600">{dashboard.high_zones || 0}</p>
              </div>
            </div>
          </div>
        </div>

        {/* Main Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Left: Stress Chart */}
          <div className="lg:col-span-2">
            <div className="bg-white rounded-lg shadow">
              <div className="px-6 py-4 border-b border-gray-200">
                <h2 className="text-lg font-semibold text-gray-900">Stress Level Trends</h2>
                <p className="text-sm text-gray-500">Last 24 hours</p>
              </div>
              <div className="p-6">
                {dashboard.zones?.length > 0 ? (
                  <StressChart
                    zones={dashboard.zones}
                    title={`${dashboard.farm_name} - Stress History`}
                  />
                ) : (
                  <div className="text-center py-8 text-gray-500">
                    No zones with sufficient data for chart
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Right: Top Zones */}
          <div className="lg:col-span-1">
            <div className="bg-white rounded-lg shadow">
              <div className="px-6 py-4 border-b border-gray-200">
                <h2 className="text-lg font-semibold text-gray-900">Top Zones</h2>
                <p className="text-sm text-gray-500">Highest stress levels</p>
              </div>
              <div className="p-6">
                {dashboard.zones && dashboard.zones.length > 0 ? (
                  <div className="space-y-4">
                    {dashboard.zones
                      .filter(zone => zone.current_stress !== 'healthy')
                      .sort((a, b) => {
                        const stressOrder = { healthy: 0, moderate_stress: 1, high_stress: 2 };
                        return stressOrder[(b.current_stress || 'healthy') as keyof typeof stressOrder] -
                               stressOrder[(a.current_stress || 'healthy') as keyof typeof stressOrder];
                      })
                      .slice(0, 5)
                      .map((zone) => (
                        <ZoneCard
                          key={zone.zone_id}
                          zone={zone}
                          onClick={() => router.push(`/zones/${zone.zone_id}`)}
                        />
                      ))}
                  </div>
                ) : (
                  <div className="text-center py-8 text-gray-500">
                    No zones require immediate attention
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </Layout>
  );
}
