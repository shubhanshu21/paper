import { useState, useEffect } from 'react';
import { toast } from 'react-toastify';
import { instrumentsAPI } from '../../services/api';
import { useWebSocketSync } from '../../hooks/useWebSocketSync';

interface SyncStats {
  total_processed: number;
  new_instruments: number;
  updated_instruments: number;
  errors: number;
  duration: number;
  progress_percentage?: number;
  current_batch?: number;
  total_batches?: number;
  batch_processed?: number;
}

// Constants for localStorage keys
const SYNC_STATE_KEY = 'instrument_sync_state';
const SYNC_START_TIME_KEY = 'instrument_sync_start_time';

const SyncButton: React.FC = () => {
  const [showProgress, setShowProgress] = useState(false);
  const [fallbackStats, setFallbackStats] = useState<SyncStats | null>(null);
  const [isCheckingSyncStatus, setIsCheckingSyncStatus] = useState(true);
  
  const {
    isConnected,
    isSyncing,
    progress,
    syncStats,
    syncMessage,
    error,
    reset: resetWebSocket
  } = useWebSocketSync();

  // Check sync status on component mount
  useEffect(() => {
    const checkSyncStatus = async () => {
      try {
        setIsCheckingSyncStatus(true);
        
        // Check if there's a sync in progress from localStorage
        const syncState = localStorage.getItem(SYNC_STATE_KEY);
        const syncStartTime = localStorage.getItem(SYNC_START_TIME_KEY);
        
        if (syncState === 'syncing' && syncStartTime) {
          const startTime = parseInt(syncStartTime);
          const currentTime = Date.now();
          const elapsedMinutes = (currentTime - startTime) / (1000 * 60);
          
          // If sync has been running for more than 10 minutes, assume it's stuck
          if (elapsedMinutes > 10) {
            console.log('🚨 Sync appears to be stuck, clearing state');
            localStorage.removeItem(SYNC_STATE_KEY);
            localStorage.removeItem(SYNC_START_TIME_KEY);
            setIsCheckingSyncStatus(false);
            return;
          }
          
          console.log('🔄 Sync in progress from previous session, waiting...');
          // Check with backend if sync is actually still running
          try {
            const response = await instrumentsAPI.getSyncStatus();
            if (!response.data.is_syncing) {
              console.log('✅ Backend reports sync completed, clearing state');
              localStorage.removeItem(SYNC_STATE_KEY);
              localStorage.removeItem(SYNC_START_TIME_KEY);
              setIsCheckingSyncStatus(false);
              return;
            }
          } catch (error) {
            console.log('⚠️ Could not check sync status with backend');
          }
        }
        
        setIsCheckingSyncStatus(false);
      } catch (error) {
        console.error('Error checking sync status:', error);
        setIsCheckingSyncStatus(false);
      }
    };
    
    checkSyncStatus();
  }, []);

  // Clean up sync state when sync completes
  useEffect(() => {
    if (!isSyncing && (syncStats || error)) {
      // Sync completed or failed, clean up persistent state
      localStorage.removeItem(SYNC_STATE_KEY);
      localStorage.removeItem(SYNC_START_TIME_KEY);
      console.log('✅ Sync completed, cleaned up persistent state');
    }
  }, [isSyncing, syncStats, error]);

  // Calculate if button should be disabled
  const isSyncInProgress = isSyncing || localStorage.getItem(SYNC_STATE_KEY) === 'syncing';

  const handleSync = async () => {
    // Prevent multiple clicks - double check sync state
    if (isSyncing || localStorage.getItem(SYNC_STATE_KEY) === 'syncing') {
      console.log('🚫 Sync already in progress, ignoring click');
      return;
    }

    console.log('🚀 Starting sync...');
    
    // Set persistent sync state
    localStorage.setItem(SYNC_STATE_KEY, 'syncing');
    localStorage.setItem(SYNC_START_TIME_KEY, Date.now().toString());
    console.log('💾 Set persistent sync state');
    
    setShowProgress(true);
    setFallbackStats(null);
    resetWebSocket();

    // Use HTTP API directly (WebSocket is optional and not configured)
    // WebSocket would be used only for real-time updates if available
    try {
      const response = await instrumentsAPI.sync(100);  // Small batch size for better progress visibility
      const stats: SyncStats = response.data;
      setFallbackStats(stats);
      
      toast.success(`Sync completed! ${stats.new_instruments} new, ${stats.updated_instruments} updated`);
      
    } catch (error: any) {
      console.error('Sync error:', error);
      const errorMessage = error.response?.data?.message || error.message || 'Failed to sync instruments';
      toast.error(errorMessage);
    } finally {
      setTimeout(() => {
        setShowProgress(false);
      }, 2000);
    }
  };

  useEffect(() => {
    if (syncStats && !isSyncing) {
      toast.success(`Sync completed! ${syncStats.new_instruments} new, ${syncStats.updated_instruments} updated`);
      setTimeout(() => {
        setShowProgress(false);
      }, 2000);
    }
  }, [syncStats, isSyncing]);

  useEffect(() => {
    if (error && !isSyncing) {
      toast.error(error);
      setTimeout(() => {
        setShowProgress(false);
      }, 2000);
    }
  }, [error, isSyncing]);

  const currentStats = syncStats || fallbackStats;
  // Calculate progress based on HTTP API stats
  const currentProgress = currentStats ? 
    (currentStats.progress_percentage || 100) : 
    (isConnected ? progress : 0);
  const currentMessage = isConnected ? syncMessage : (currentStats ? 'Sync completed' : '');

  return (
    <div className="relative">
      <button
        onClick={handleSync}
        disabled={isSyncInProgress || isCheckingSyncStatus}
        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-300 relative overflow-hidden ${
          isSyncInProgress || isCheckingSyncStatus
            ? 'bg-blue-500 text-white shadow-lg shadow-blue-500/25 cursor-not-allowed'
            : 'bg-gray-100 text-gray-700 hover:bg-gray-200 dark:bg-gray-800 dark:text-gray-300 dark:hover:bg-gray-700'
        }`}
        style={{
          transform: (isSyncInProgress || isCheckingSyncStatus) ? 'scale(1.05)' : 'scale(1)',
          transition: 'all 0.3s ease'
        }}
      >
        {/* Debug info */}
        {(isSyncing || isSyncInProgress) && (
          <div className="absolute -top-8 left-0 text-xs bg-red-500 text-white px-2 py-1 rounded">
            SYNCING!
          </div>
        )}
        
        {/* Sync Icon with simple animation */}
        <div className="relative z-10">
          {isCheckingSyncStatus ? (
            // Loading spinner while checking status
            <svg
              className="animate-spin"
              style={{
                animation: 'spin 1s linear infinite',
                color: 'white'
              }}
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M21 12a9 9 0 11-6.219-8.56" />
            </svg>
          ) : isSyncing ? (
            // Simple spinning loader
            <svg
              className="w-4 h-4"
              style={{
                animation: 'spin 1s linear infinite',
                color: 'white'
              }}
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={3}
                d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
              />
            </svg>
          ) : (
            // Static sync icon
            <svg
              className="w-4 h-4"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
              />
            </svg>
          )}
        </div>
        
        {/* Text with simple animation */}
        <span 
          className={`relative z-10 ${(isSyncing || isSyncInProgress) ? 'font-semibold' : ''}`}
          style={{
            animation: (isSyncing || isSyncInProgress) ? 'pulse 1.5s ease-in-out infinite' : 'none'
          }}
        >
          {isCheckingSyncStatus ? 'Checking...' : 
           (isSyncing || isSyncInProgress) ? 'Syncing...' : 'Sync'}
        </span>
        
        {/* WebSocket indicator */}
        {isConnected && (
          <div className="relative z-10">
            <div 
              className={`w-2 h-2 rounded-full`}
              style={{
                backgroundColor: isSyncing ? 'white' : '#10b981',
                animation: isSyncing ? 'pulse 1s ease-in-out infinite' : 'none'
              }}
              title="WebSocket connected" 
            />
          </div>
        )}
        
        {/* Disabled overlay for extra protection */}
        {isSyncing && (
          <div 
            className="absolute inset-0 bg-white bg-opacity-10 cursor-not-allowed"
            style={{ pointerEvents: 'none' }}
          />
        )}
      </button>

      {showProgress && (
        <div className="absolute top-full mt-2 left-0 right-0 bg-white dark:bg-gray-800 rounded-lg shadow-lg border border-gray-200 dark:border-gray-700 p-4 z-50 min-w-[320px]">
          <div className="space-y-3">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium text-gray-700 dark:text-gray-300">
                {currentMessage || (isSyncing ? 'Syncing...' : 'Sync Complete')}
              </span>
              {currentStats && (
                <span className="text-green-600 dark:text-green-400 font-medium">
                  {currentStats.total_processed} processed
                </span>
              )}
            </div>
            
            {/* Enhanced Progress Bar */}
            <div className="space-y-2">
              <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-3 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-blue-500 to-blue-600 dark:from-blue-400 dark:to-blue-500 transition-all duration-300 ease-out relative"
                  style={{ width: `${currentProgress}%` }}
                >
                  <div className="absolute inset-0 bg-white bg-opacity-20 animate-pulse" />
                </div>
              </div>
              
              {/* Progress Percentage */}
              <div className="flex justify-between text-xs text-gray-600 dark:text-gray-400">
                <span>Progress: {currentStats?.progress_percentage || currentProgress}%</span>
                <span>
                  {isConnected && currentStats?.current_batch && currentStats?.total_batches 
                    ? `Batch ${currentStats.current_batch}/${currentStats.total_batches}`
                    : currentStats ? 'Complete' : 'Processing...'
                  }
                </span>
              </div>
            </div>
            
            {/* Batch Details */}
            {currentStats && currentStats.current_batch && (
              <div className="text-xs text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-gray-700 rounded p-2">
                <div className="flex justify-between">
                  <span>Current Batch:</span>
                  <span className="font-medium">{currentStats.batch_processed || 0} records</span>
                </div>
                <div className="flex justify-between">
                  <span>Total Batches:</span>
                  <span className="font-medium">{currentStats.total_batches} (100 records each)</span>
                </div>
              </div>
            )}
            
            {/* Stats Grid */}
            {currentStats && (
              <div className="grid grid-cols-2 gap-2 text-xs text-gray-600 dark:text-gray-400">
                <div className="flex justify-between">
                  <span>New:</span>
                  <span className="font-medium text-green-600 dark:text-green-400">
                    {currentStats.new_instruments}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Updated:</span>
                  <span className="font-medium text-blue-600 dark:text-blue-400">
                    {currentStats.updated_instruments}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Errors:</span>
                  <span className="font-medium text-red-600 dark:text-red-400">
                    {currentStats.errors}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Duration:</span>
                  <span className="font-medium">
                    {currentStats.duration.toFixed(1)}s
                  </span>
                </div>
              </div>
            )}
            
            {isSyncing && (
              <div className="text-xs text-gray-500 dark:text-gray-400 text-center">
                🔄 Processing instruments in batches of 100...
                {isConnected && ' (Live progress via WebSocket)'}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default SyncButton;
