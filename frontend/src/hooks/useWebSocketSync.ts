import { useEffect, useRef, useState } from 'react';
import { Socket } from 'socket.io-client';
// import { io } from 'socket.io-client';

/*
interface SyncProgress {
  current_batch: number;
  total_batches: number;
  progress: number;
  batch_stats: {
    total_processed: number;
    new_instruments: number;
    updated_instruments: number;
    errors: number;
  };
  timestamp: string;
}
*/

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

export const useWebSocketSync = () => {
  const [isConnected] = useState(false); // setIsConnected removed
  const [isSyncing, setIsSyncing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [currentBatch, setCurrentBatch] = useState(0);
  const [totalBatches, setTotalBatches] = useState(0);
  const [syncStats, setSyncStats] = useState<SyncStats | null>(null);
  const [syncMessage, setSyncMessage] = useState('');
  const [error, setError] = useState<string | null>(null);

  const socketRef = useRef<Socket | null>(null);

  useEffect(() => {
    // WebSocket support is currently disabled in the backend.
    // Preventing connection attempts to avoid errors.
    return;

    /*
    const token = localStorage.getItem('access_token');
    if (!token) return;

    const socket = io(import.meta.env.VITE_WS_URL || 'http://localhost:5000', {
      auth: { token },
      transports: ['websocket', 'polling']
    });

    socketRef.current = socket;

    socket.on('connect', () => {
      setIsConnected(true);
      console.log('WebSocket connected for sync');
    });

    socket.on('disconnect', () => {
      setIsConnected(false);
      console.log('WebSocket disconnected');
    });

    socket.on('instrument_sync_started', (data: { message: string }) => {
      setIsSyncing(true);
      setSyncMessage(data.message);
      setProgress(0);
      setCurrentBatch(0);
      setTotalBatches(0);
      setSyncStats(null);
      setError(null);
    });

    socket.on('instrument_sync_progress', (data: SyncProgress) => {
      setProgress(data.progress);
      setCurrentBatch(data.current_batch);
      setTotalBatches(data.total_batches);
      setSyncMessage(`Processing batch ${data.current_batch} of ${data.total_batches}...`);
    });

    socket.on('instrument_sync_completed', (data: { message: string; stats: SyncStats }) => {
      setIsSyncing(false);
      setSyncMessage(data.message);
      setSyncStats(data.stats);
      setProgress(100);
      setError(null);
    });

    socket.on('instrument_sync_error', (data: { message: string; error: string }) => {
      setIsSyncing(false);
      setSyncMessage(data.message);
      setError(data.error);
      setProgress(0);
    });

    return () => {
      socket.disconnect();
    };
    */
  }, []);

  const startSync = () => {
    if (socketRef.current && isConnected) {
      socketRef.current.emit('start_instrument_sync');
    }
  };

  const reset = () => {
    setIsSyncing(false);
    setProgress(0);
    setCurrentBatch(0);
    setTotalBatches(0);
    setSyncStats(null);
    setSyncMessage('');
    setError(null);
  };

  return {
    isConnected,
    isSyncing,
    progress,
    currentBatch,
    totalBatches,
    syncStats,
    syncMessage,
    error,
    startSync,
    reset
  };
};
