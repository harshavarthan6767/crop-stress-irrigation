import { Farm } from '@/types';

interface FarmSelectorProps {
  farms: Farm[];
  selectedFarm: string;
  onChange: (farmId: string) => void;
}

export default function FarmSelector({ farms, selectedFarm, onChange }: FarmSelectorProps) {
  if (farms.length === 0) {
    return (
      <div className="flex items-center space-x-2">
        <div className="animate-pulse bg-gray-200 rounded w-32 h-8"></div>
      </div>
    );
  }

  return (
    <div className="flex items-center space-x-2">
      <label htmlFor="farm-select" className="text-sm font-medium text-gray-700">
        Farm:
      </label>
      <select
        id="farm-select"
        value={selectedFarm}
        onChange={(e) => onChange(e.target.value)}
        className="block w-48 pl-3 pr-10 py-2 text-sm border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 rounded-md border bg-white"
      >
        {farms.map((farm) => (
          <option key={farm.farm_id} value={farm.farm_id}>
            {farm.name || farm.farm_id}
          </option>
        ))}
      </select>
    </div>
  );
}
