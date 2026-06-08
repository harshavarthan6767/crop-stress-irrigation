interface LoadingSpinnerProps {
  size?: 'sm' | 'md' | 'lg';
  text?: string;
}

export default function LoadingSpinner({ size = 'md', text = 'Loading...' }: LoadingSpinnerProps) {
  const sizeClasses = {
    sm: 'w-4 h-4',
    md: 'w-8 h-8',
    lg: 'w-12 h-12',
  };

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center">
      <div className={`${sizeClasses[size]} relative`}>
        <div className="animate-spin rounded-full border-4 border-gray-200 border-t-blue-600" style={{ height: '100%', width: '100%' }}>
        </div>
      </div>
      <p className="mt-4 text-gray-500 text-sm font-medium">{text}</p>
    </div>
  );
}
