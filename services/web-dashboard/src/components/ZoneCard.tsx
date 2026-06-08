import { Zone } from '@/types';

interface ZoneCardProps {
  zone: Zone;
  onClick?: () => void;
}

export default function ZoneCard({ zone, onClick }: ZoneCardProps) {
  const getStressColor = (stressLevel?: string) => {
    switch (stressLevel) {
      case 'healthy':
        return { bg: 'bg-green-100', border: 'border-green-500', text: 'text-green-800' };
      case 'moderate_stress':
        return { bg: 'bg-yellow-100', border: 'border-yellow-500', text: 'text-yellow-800' };
      case 'high_stress':
        return { bg: 'bg-red-100', border: 'border-red-500', text: 'text-red-800' };
      default:
        return { bg: 'bg-gray-100', border: 'border-gray-400', text: 'text-gray-700' };
    }
  };

  const stressClass = getStressColor(zone.current_stress || 'unknown');

  return (
    <div
      onClick={onClick}
      className={`cursor-pointer bg-white rounded-lg shadow-md border ${stressClass.border} hover:shadow-lg transition-all duration-300 p-6`}
    >
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <h3 className="text-lg font-semibold text-gray-900">
            {zone.zone_name || 'Unnamed Zone'}
          </h3>
          <p className="text-sm text-gray-500 mt-1">
            {zone.crop_type || 'Unknown Crop'} - {zone.growth_stage || 'Unknown Stage'}
          </p>
        </div>
        <div className={`px-2 py-1 rounded-full ${stressClass.bg} ${stressClass.text}`}>
          <span className="text-xs font-medium capitalize">
            {(zone.current_stress || 'Unknown').replace('_', ' ')}
          </span>
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {/* Confidence */}
        {zone.confidence !== undefined && (
          <div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Confidence</span>
              <span className="font-medium">{Math.round((zone.confidence || 0) * 100)}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2 mt-1">
              <div
                className={`h-2 rounded-full ${zone.current_stress === 'high_stress' ? 'bg-red-500' : zone.current_stress === 'moderate_stress' ? 'bg-yellow-500' : 'bg-green-500'}`}
                style={{ width: `${Math.round((zone.confidence || 0) * 100)}%` }}
              />
            </div>
          </div>
        )}

        {/* Soil Moisture */}
        {zone.soil_moisture_vwc !== undefined && (
          <div className="flex justify-between text-sm">
            <span className="text-gray-500">Soil Moisture</span>
            <span className="font-medium">{((zone.soil_moisture_vwc || 0) * 100).toFixed(1)}%</span>
          </div>
        )}

        {/* Next Irrigation */}
        {(zone as any).next_irrigation && (
          <div className="flex justify-between text-sm pt-2 border-t border-gray-100">
            <span className="text-gray-500 text-xs">Next Irrigation</span>
            <span className="text-xs font-medium text-blue-600">
              {(zone as any).next_irrigation?.duration_minutes} min
            </span>
          </div>
        )}
      </div>

      {/* Quick Actions */}
      <div className="mt-4 flex space-x-2">
        <button
          className="flex-1 text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded hover:bg-blue-200 transition-colors"
          onClick={(e) => {
            e.stopPropagation();
            // TODO: Navigate to zone details
            console.log('View details:', zone.zone_id);
          }}
        >
          Details
        </button>
        {zone.current_stress !== 'healthy' && (
          <button
            className="flex-1 text-xs bg-green-100 text-green-700 px-2 py-1 rounded hover:bg-green-200 transition-colors"
            onClick={(e) => {
              e.stopPropagation();
              // TODO: Trigger irrigation
              console.log('Irrigate:', zone.zone_id);
            }}
          >
            Irrigate
          </button>
        )}
      </div>
    </div>
  );
}
