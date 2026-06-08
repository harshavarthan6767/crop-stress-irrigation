import { Alert } from '@/types';
import { useEffect, useState } from 'react';

interface AlertBannerProps {
  alerts: Alert[];
}

export default function AlertBanner({ alerts }: AlertBannerProps) {
  const [visibleAlerts, setVisibleAlerts] = useState<Alert[]>(alerts);

  useEffect(() => {
    // Deduplicate: Only show latest alerts (no cooldown yet)
    const latest = [...alerts]
      .sort((a, b) => new Date(b.sent_at).getTime() - new Date(a.sent_at).getTime())
      .slice(0, 3);
    setVisibleAlerts(latest);
  }, [alerts]);

  const getAlertColor = (alertType?: string) => {
    switch (alertType) {
      case 'high_stress':
        return { bg: 'bg-red-50', border: 'border-red-400', text: 'text-red-700' };
      case 'moderate_stress':
        return { bg: 'bg-yellow-50', border: 'border-yellow-400', text: 'text-yellow-700' };
      default:
        return { bg: 'bg-gray-50', border: 'border-gray-400', text: 'text-gray-700' };
    }
  };

  if (visibleAlerts.length === 0) {
    return (
      <div className="bg-green-50 border border-green-400 rounded-lg p-4">
        <div className="flex items-center">
          <svg className="w-5 h-5 text-green-600 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
          </svg>
          <p className="text-sm text-green-700">
            All zones are healthy. No action required at this time.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {visibleAlerts.map((alert) => {
        const color = getAlertColor(alert.alert_type);
        const sentAt = new Date(alert.sent_at).toLocaleTimeString();

        return (
          <div
            key={`${alert.zone_id}-${alert.sent_at}`}
            className={`${color.bg} border ${color.border} rounded-lg p-4 animate-in fade-in duration-300`}
          >
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <div className="flex items-center">
                  <svg
                    className={`w-5 h-5 mr-2 ${color.text}`}
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                    />
                  </svg>
                  <p className={`text-sm font-medium ${color.text}`}>
                    <span className="capitalize">
                      {alert.alert_type?.replace('_', ' ') || 'Unknown Alert'}
                    </span>
                  </p>
                </div>
                <p className={`mt-1 text-sm ${color.text} capitalize`}>
                  <strong>Zone:</strong> <span className="font-mono">{alert.zone_id}</span>
                </p>
                <p className={`text-xs ${color.text} mt-1`}>
                  <strong>Time:</strong> {sentAt}
                </p>
              </div>
              <button
                className="text-gray-400 hover:text-gray-600 ml-4"
                onClick={() => {
                  // Dismiss alert
                  console.log('Dismiss alert for zone:', alert.zone_id);
                }}
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          </div>
        );
      })}
      {visibleAlerts.length < alerts.length && (
        <p className="text-xs text-gray-500 mt-2">
          Showing {visibleAlerts.length} of {alerts.length} alerts. View all in Alerts page.
        </p>
      )}
    </div>
  );
}
