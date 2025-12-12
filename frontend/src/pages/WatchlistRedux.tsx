import { useEffect, useState } from 'react';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchWatchlist, addToWatchlist, removeFromWatchlist } from '../store/slices/watchlistSlice';
import PageMeta from '../components/common/PageMeta';
import SkeletonLoader from '../components/common/SkeletonLoader';
import { RootState } from '../store';

// Live update interval in milliseconds (30 seconds)
const LIVE_UPDATE_INTERVAL = 30000;

interface WatchlistItem {
  symbol: string;
  companyName: string;
  currentPrice: number;
  change_percent?: number | null;  // Match backend field name
  change?: number | null;
  direction?: string;
  marketOpen?: boolean;
  addedAt?: string;
}

export default function Watchlist() {
  const dispatch = useAppDispatch();
  const watchlistState = useAppSelector((state: RootState) => state.watchlist);
  const { items, isLoading, marketOpen } = watchlistState;
  const [localNewSymbol, setLocalNewSymbol] = useState('');
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  useEffect(() => {
    dispatch(fetchWatchlist());
    
    // Set up live updates only when market is open
    const intervalId = setInterval(() => {
      dispatch(fetchWatchlist());
      setLastUpdated(new Date());
    }, marketOpen ? LIVE_UPDATE_INTERVAL : 300000); // Update every 5 minutes when market is closed (since showing static prices)

    // Cleanup interval on component unmount
    return () => clearInterval(intervalId);
  }, [dispatch, marketOpen]);

  // Update last updated time when data is fetched
  useEffect(() => {
    if (!isLoading && items.length > 0) {
      setLastUpdated(new Date());
    }
  }, [isLoading, items]);

  const handleAddToWatchlist = async () => {
    if (!localNewSymbol.trim()) {
      return;
    }

    try {
      await dispatch(addToWatchlist(localNewSymbol.toUpperCase())).unwrap();
      setLocalNewSymbol('');
    } catch (error) {
      console.error('Failed to add to watchlist:', error);
    }
  };

  const handleRemoveFromWatchlist = async (symbol: string) => {
    try {
      await dispatch(removeFromWatchlist(symbol)).unwrap();
    } catch (error) {
      console.error('Failed to remove from watchlist:', error);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleAddToWatchlist();
    }
  };

  const formatChange = (value: number | undefined | null) => {
    if (value === undefined || value === null) {
      return '₹0.00';
    }
    const sign = value >= 0 ? '+' : '';
    return `${sign}${value.toFixed(2)}`;
  };

  const formatCurrency = (value: number | undefined | null) => {
    if (value === undefined || value === null) {
      return '₹0.00';
    }
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(value);
  };

  const formatPercent = (value: number | undefined | null) => {
    if (value === undefined || value === null) {
      return '0.00%';
    }
    const sign = value >= 0 ? '+' : '';
    return `${sign}${value.toFixed(2)}%`;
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
            {/* Header with Add Symbol */}
            <div className="border-b border-gray-200 dark:border-gray-800 px-6 py-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                    My Watchlist
                  </h3>
                  {lastUpdated && (
                    <div className="flex items-center space-x-2 mt-1">
                      <div className={`w-2 h-2 rounded-full ${marketOpen ? 'bg-green-500 animate-pulse' : 'bg-gray-400'}`}></div>
                      <p className="text-xs text-gray-500 dark:text-gray-400">
                        {marketOpen ? 'Live' : 'Market Closed'} • Last updated: {lastUpdated.toLocaleTimeString()}
                      </p>
                    </div>
                  )}
                </div>
                <div className="flex items-center space-x-2">
                  <input
                    type="text"
                    value={localNewSymbol}
                    onChange={(e) => setLocalNewSymbol(e.target.value)}
                    onKeyPress={handleKeyPress}
                    placeholder="Add symbol (e.g., RELIANCE)"
                    className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 dark:border-gray-600 dark:bg-gray-800 dark:text-white"
                  />
                  <button
                    onClick={handleAddToWatchlist}
                    disabled={!localNewSymbol.trim()}
                    className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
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
              ) : items.length === 0 ? (
                <div className="px-6 py-8 text-center">
                  <p className="text-gray-500 dark:text-gray-400 mb-4">
                    Your watchlist is empty.
                  </p>
                  <p className="text-sm text-gray-400 dark:text-gray-500">
                    Add stocks to track their performance.
                  </p>
                </div>
              ) : (
                <>
                  {!marketOpen && (
                    <div className="px-6 py-4 bg-blue-50 border-b border-blue-200 dark:bg-blue-900/20 dark:border-blue-800">
                      <p className="text-sm text-blue-800 dark:text-blue-200 text-center">
                        📊 Market is currently closed. Showing last trading prices. Live updates available during market hours (9:15 AM - 3:30 PM IST).
                      </p>
                    </div>
                  )}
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
                        Change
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
                    {items.map((item: WatchlistItem) => (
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
                        <td
                          className={`px-6 py-4 whitespace-nowrap font-semibold ${
                            (item.change ?? 0) >= 0 ? 'text-green-600' : 'text-red-600'
                          }`}
                        >
                          {formatChange(item.change)}
                        </td>
                        <td
                          className={`px-6 py-4 whitespace-nowrap font-semibold ${
                            (item.change_percent ?? 0) >= 0 ? 'text-green-600' : 'text-red-600'
                          }`}
                        >
                          {formatPercent(item.change_percent)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <button
                            onClick={() => handleRemoveFromWatchlist(item.symbol)}
                            className="text-red-600 hover:text-red-800 dark:text-red-400 dark:hover:text-red-300"
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
