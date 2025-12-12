import { useEffect, useRef, useState } from 'react';

interface UseApiCallOptions {
  immediate?: boolean;
}

export function useApiCall<T>(
  apiFunction: () => Promise<T>,
  options: UseApiCallOptions = { immediate: true }
) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const hasCalledRef = useRef(false);

  const execute = async () => {
    if (hasCalledRef.current && !options.immediate) {
      return; // Prevent duplicate calls
    }

    setLoading(true);
    setError(null);
    hasCalledRef.current = true;

    try {
      const result = await apiFunction();
      setData(result);
    } catch (err) {
      setError(err instanceof Error ? err : new Error('An error occurred'));
    } finally {
      setLoading(false);
    }
  };

  const reset = () => {
    hasCalledRef.current = false;
    setData(null);
    setError(null);
    setLoading(false);
  };

  useEffect(() => {
    if (options.immediate) {
      execute();
    }
  }, []);

  return { data, loading, error, execute, reset };
}
