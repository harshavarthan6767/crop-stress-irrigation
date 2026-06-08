import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Area, AreaChart } from 'recharts';
import { Zone } from '@/types';

interface StressChartProps {
  zones: Zone[];
  title: string;
}

// Mock historical data for visualization
const generateHistoricalData = (zone: Zone, hours: number = 24) => {
  const now = new Date();
  const data = [];

  for (let i = hours; i >= 0; i--) {
    const time = new Date(now.getTime() - i * 60 * 60 * 1000);

    // Simulate realistic stress evolution based on current state
    const baseMoisture = zone.soil_moisture_vwc || 0.25;
    const currentStress = zone.current_stress || 'healthy';

    let stressValue: number;
    switch (currentStress) {
      case 'healthy':
        stressValue = Math.random() * 0.3; // 0-0.3
        break;
      case 'moderate_stress':
        stressValue = 0.3 + Math.random() * 0.4; // 0.3-0.7
        break;
      case 'high_stress':
        stressValue = 0.7 + Math.random() * 0.3; // 0.7-1.0
        break;
      default:
        stressValue = Math.random(); // Unknown
    }

    const gradualChange = (hours - i) * 0.01; // Gradual trend
    const moisture = Math.max(0.1, Math.min(0.5, baseMoisture - gradualChange + (Math.random() - 0.5) * 0.05));

    data.push({
      timestamp: time.toISOString(),
      time: time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      zone: zone.zone_id,
      stress_level: currentStress,
      stress_value: Math.max(0, Math.min(1, stressValue)),
      soil_moisture_vwc: moisture,
    });
  }

  return data;
};

export default function StressChart({ zones, title }: StressChartProps) {
  if (!zones || zones.length === 0) {
    return (
      <div className="text-center py-8 text-gray-500">
        <p>No zones selected for visualization</p>
      </div>
    );
  }

  // Use first zone if multiple
  const zone = zones[0];
  const data = generateHistoricalData(zone, 24);

  return (
    <div className="w-full">
      <div className="mb-4">
        <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
        <p className="text-sm text-gray-500">Zone: {zone.zone_name || zone.zone_id}</p>
      </div>

      <ResponsiveContainer width="100%" height={350}>
        <AreaChart data={data} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="stressGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.8}/>
              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.1}/>
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="time" tick={{ fontSize: 12 }} />
          <YAxis
            tick={{ fontSize: 12 }}
            tickFormatter={(value) => `${Math.round(value * 100)}%`}
            domain={[0, 1]}
          />
          <Tooltip
            contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #e5e7eb', borderRadius: '4px' }}
            formatter={(value: any, name: string, props: any) => {
              if (name === 'stress_value') {
                return [`${Math.round(value * 100)}%`, 'Stress Index'];
              }
              if (name === 'soil_moisture_vwc') {
                return [`${(value * 100).toFixed(1)}%`, 'Soil Moisture'];
              }
              return [value, name];
            }}
          />
          <Legend wrapperStyle={{ fontSize: '14px' }} />
          <Area
            type="monotone"
            dataKey="stress_value"
            stroke="#3b82f6"
            fill="url(#stressGradient)"
            strokeWidth={2}
            name="Stress Index"
          />
          <Line
            type="monotone"
            dataKey="soil_moisture_vwc"
            stroke="#10b981"
            strokeWidth={2}
            dot={false}
            name="Soil Moisture VWC"
          />
        </AreaChart>
      </ResponsiveContainer>

      {/* Legend */}
      <div className="mt-4 flex justify-center space-x-6 text-sm">
        <div className="flex items-center space-x-2">
          <div className="w-3 h-3 bg-blue-500 rounded-full"></div>
          <span className="text-gray-600">Stress Index (0-100%)</span>
        </div>
        <div className="flex items-center space-x-2">
          <div className="w-3 h-3 bg-green-500 rounded-full"></div>
          <span className="text-gray-600">Soil Moisture (VWC)</span>
        </div>
      </div>

      {/* Status */}
      <div className="mt-4 grid grid-cols-3 gap-4 text-center">
        <div>
          <p className="text-sm text-gray-500">Last Updated</p>
          <p className="text-sm font-medium">{new Date().toLocaleTimeString()}</p>
        </div>
        <div>
          <p className="text-sm text-gray-500">Current Stress</p>
          <p className={`text-sm font-medium capitalize ${
            zone.current_stress === 'healthy' ? 'text-green-600' :
            zone.current_stress === 'moderate_stress' ? 'text-yellow-600' :
            'text-red-600'
          }`}>
            {(zone.current_stress || 'Unknown').replace('_', ' ')}
          </p>
        </div>
        <div>
          <p className="text-sm text-gray-500">Confidence</p>
          <p className="text-sm font-medium">{Math.round((zone.confidence || 0) * 100)}%</p>
        </div>
      </div>
    </div>
  );
}
