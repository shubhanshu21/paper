import { useEffect, useState, useCallback, useRef } from 'react';
import { watchlistAPI } from '../services/api';
import { toast } from 'react-toastify';
import PageMeta from '../components/common/PageMeta';
import SkeletonLoader from '../components/common/SkeletonLoader';

interface WatchlistItem {
  symbol: string;
  companyName: string;
  currentPrice: number;
  change: number;           // NEW: Use backend change field
  change_percent: number;   // NEW: Use backend change_percent field
  direction: string;        // NEW: Use backend direction field
  addedAt?: string;
}

export default function Watchlist() {
  const [watchlist, setWatchlist] = useState<WatchlistItem[]>([]);
  const [newSymbol, setNewSymbol] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const isFetchingRef = useRef(false);

  const fetchWatchlist = useCallback(async () => {
    if (isFetchingRef.current) return; // Prevent duplicate calls
    isFetchingRef.current = true;

    setIsLoading(true);
    try {
      const response = await watchlistAPI.getAll();
      console.log('Watchlist API Response:', response.data);

      // Handle the response structure correctly - backend returns {stocks: [...], count: N}
      if (response.data && response.data.stocks && Array.isArray(response.data.stocks)) {
        setWatchlist(response.data.stocks);
      } else if (Array.isArray(response.data)) {
        setWatchlist(response.data);
      } else {
        setWatchlist([]);
      }
    } catch (error) {
      toast.error('Failed to load watchlist');
    } finally {
      setIsLoading(false);
      isFetchingRef.current = false;
    }
  }, []);

  useEffect(() => {
    fetchWatchlist();
  }, [fetchWatchlist]);

  const addToWatchlist = async () => {
    if (!newSymbol.trim()) {
      toast.error('Please enter a symbol');
      return;
    }

    try {
      await watchlistAPI.add(newSymbol.toUpperCase());
      setNewSymbol('');
      fetchWatchlist();
      toast.success('Added to watchlist');
    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Failed to add to watchlist');
    }
  };

  const removeFromWatchlist = async (symbol: string) => {
    try {
      await watchlistAPI.remove(symbol);
      fetchWatchlist();
      toast.success('Removed from watchlist');
    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Failed to remove from watchlist');
    }
  };

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(value);
  };



  // Helper function to format price change display
  const formatPriceChange = (change: number, changePercent: number) => {
    const sign = change >= 0 ? '+' : '';
    return `${sign}${change.toFixed(2)} (${changePercent.toFixed(2)}%)`;
  };

  return (
    <>
      <PageMeta
        title="Watchlist | PaperTrading - Trading Dashboard"
        description="Manage your stock watchlist"
      />

      <div className="grid grid-cols-12 gap-4 md:gap-6">
        <div className="col-span-12">
          <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
            {/* Header */}
            <div className="border-b border-gray-200 dark:border-gray-800 px-6 py-4">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-semibold text-gray-900 dark:text-white">
                  My Watchlist
                </h2>
                <div className="flex items-center space-x-2">
                  <input
                    type="text"
                    value={newSymbol}
                    onChange={(e) => setNewSymbol(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && addToWatchlist()}
                    placeholder="Add symbol (e.g., RELIANCE)"
                    className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                  />
                  <button
                    onClick={addToWatchlist}
                    className="px-4 py-2 bg-blue-500 text-white rounded-lg text-sm hover:bg-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    Add
                  </button>
                </div>
              </div>
            </div>

            {/* Table */}
            <div className="overflow-x-auto">
              {isLoading ? (
                <SkeletonLoader rows={5} columns={5} />
              ) : watchlist.length === 0 ? (
                <div className="px-6 py-8 text-center">
                  <p className="text-gray-500 dark:text-gray-400">
                    No stocks in your watchlist. Add some symbols to get started.
                  </p>
                </div>
              ) : (
                <table className="w-full">
                  <thead className="bg-gray-50 border-b border-gray-200 dark:bg-gray-800 dark:border-gray-800">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Symbol
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Company Name
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Current Price
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Change %
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200 dark:divide-gray-800">
                    {watchlist.map((item) => (
                      <tr key={item.symbol} className="hover:bg-gray-50 dark:hover:bg-gray-800">
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className="font-semibold text-gray-900 dark:text-white">
                            {item.symbol}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {item.companyName}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {formatCurrency(item.currentPrice)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${item.direction === 'up'
                            ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                            : item.direction === 'down'
                              ? 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
                              : 'bg-gray-100 text-gray-800 dark:bg-gray-900/30 dark:text-gray-400'
                            }`}>
                            {formatPriceChange(item.change, item.change_percent)}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <button
                            onClick={() => removeFromWatchlist(item.symbol)}
                            className="text-red-600 hover:text-red-800 dark:text-red-400 dark:hover:text-red-300 text-sm"
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
