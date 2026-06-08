import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import { Zone, Farm } from '@/types';
import { farmAPI } from '@/utils/api';
import Layout from '@/components/Layout';
import ZoneCard from '@/components/ZoneCard';
import LoadingSpinner from '@/components/LoadingSpinner';

export default function ZonesPage() {
  const router = useRouter();
  const { farmId } = router.query;
  const [zones, setZones] = useState<Zone[]>([]);
  const [farms, setFarms] = useState<Farm[]>([]);
  const [selectedFarm, setSelectedFarm] = useState<string>(farmId as string || 'farm01');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [farmsRes, zonesRes] = await Promise.all([
          farmAPI.getFarms(),
          farmAPI.getZones(selectedFarm)
        ]);
        setFarms(farmsRes.data);
        setZones(zonesRes.data.zones || []);
      } catch (error) {
        console.error('Failed to load zones:', error);
      } finally {
        setLoading(false);
      }
    };

    if (selectedFarm) {
      fetchData();
    }
  }, [selectedFarm]);

  const handleSelectFarm = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const farmId = e.target.value;
    setSelectedFarm(farmId);
    router.push(`/zones?farmId=${farmId}`, undefined, { shallow: true });
  };

  const handleZoneClick = (zoneId: string) => {
    router.push(`/zones/${zoneId}`);
  };

  if (loading) return <LoadingSpinner />;

  return (
    <Layout title="Zone Management">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Zone Management</h1>
          <p className="mt-2 text-gray-600">Monitor and control irrigation zones</p>
        </div>

        {/* Farm Selector */}
        <div className="mb-6">
          <label htmlFor="farm" className="block text-sm font-medium text-gray-700 mb-2">
            Select Farm
          </label>
          <select
            id="farm"
            value={selectedFarm}
            onChange={handleSelectFarm}
            className="block w-full max-w-xs px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
          >
            {farms.map((farm) => (
              <option key={farm.farm_id} value={farm.farm_id}>
                {farm.name}
              </option>
            ))}
          </select>
        </div>

        {/* Stats Summary */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">Total Zones</h3>
            <p className="text-2xl font-bold text-gray-900">{zones.length}</p>
          </div>
          <div className="bg-green-50 rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">Healthy</h3>
            <p className="text-2xl font-bold text-green-600">
              {zones.filter(z => z.current_stress === 'healthy').length}
            </p>
          </div>
          <div className="bg-yellow-50 rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">Moderate</h3>
            <p className="text-2xl font-bold text-yellow-600">
              {zones.filter(z => z.current_stress === 'moderate_stress').length}
            </p>
          </div>
          <div className="bg-red-50 rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500">High Stress</h3>
            <p className="text-2xl font-bold text-red-600">
              {zones.filter(z => z.current_stress === 'high_stress').length}
            </p>
          </div>
        </div>

        {/* Zones Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {zones.map((zone) => (
            <ZoneCard
              key={zone.zone_id}
              zone={zone}
              onClick={() => handleZoneClick(zone.zone_id!)}
            />
          ))}
        </div>

        {zones.length === 0 && (
          <div className="text-center py-12">
            <div className="text-gray-400">
              <svg className="mx-auto h-12 w-12" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 13h6m-3-3v6m5 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <h3 className="mt-2 text-sm font-medium text-gray-900">No zones found</h3>
              <p className="mt-1 text-sm text-gray-500">Add zones to get started</p>
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
}
