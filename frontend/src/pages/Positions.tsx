import { useEffect, useState, useCallback, useRef } from 'react';
import { positionsAPI } from '../services/api';
import { toast } from 'react-toastify';
import PageMeta from '../components/common/PageMeta';
import SkeletonLoader from '../components/common/SkeletonLoader';

interface Position {
  id: string;
  user_id: string;
  portfolio_id: string;
  symbol: string;
  exchange: string;
  segment: string;
  instrument_type: string;
  product_type: string;
  position_type: string;
  quantity: number;
  buy_quantity: number;
  sell_quantity: number;
  average_buy_price: number;
  average_sell_price: number;
  current_price: number;
  day_high?: number;
  day_low?: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_pnl: number;
  pnl_percent: number;
  day_change: number;
  day_change_percent: number;
  invested_amount: number;
  current_value: number;
  return_percent: number;
  margin_used: number;
  margin_required: number;
  leverage?: number;
  strike_price?: number;
  expiry_date?: string;
  option_type?: string;
  lot_size?: number;
  contract_code?: string;
  display_symbol?: string;
  contract_symbol?: string;
  risk_metrics: {
    risk_score: number;
    margin_utilization: number;
    position_value: number;
    daily_change: number;
    daily_change_percent: number;
  };
  is_closed: boolean;
  opened_at?: string;
  closed_at?: string;
  last_updated: string;
  last_price_update?: string;
}

export default function Positions() {
  const [positions, setPositions] = useState<Position[]>([]);
  const [activeTab, setActiveTab] = useState<'open' | 'closed'>('open');
  const [isLoading, setIsLoading] = useState(true);
  const isFetchingRef = useRef(false);

  const fetchPositions = useCallback(async () => {
    if (isFetchingRef.current) return; // Prevent duplicate calls
    isFetchingRef.current = true;

    setIsLoading(true);
    try {
      const response = activeTab === 'open'
        ? await positionsAPI.getOpen()
        : await positionsAPI.getClosed();

      // Handle the response structure correctly
      if (response.data && response.data.positions) {
        setPositions(response.data.positions);
      } else if (Array.isArray(response.data)) {
        setPositions(response.data);
      } else {
        setPositions([]);
      }
    } catch (error) {
      toast.error('Failed to load positions');
    } finally {
      setIsLoading(false);
      isFetchingRef.current = false;
    }
  }, [activeTab]);

  useEffect(() => {
    fetchPositions();
  }, [fetchPositions]);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(value);
  };

  const formatPercent = (value?: number) => {
    if (value === undefined || value === null) return '0.00%';
    return `${value.toFixed(2)}%`;
  };

  return (
    <>
      <PageMeta
        title="Positions | PaperTrading - Trading Dashboard"
        description="View and manage your trading positions"
      />

      <div className="grid grid-cols-12 gap-4 md:gap-6">
        <div className="col-span-12">
          <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
            {/* Tabs */}
            <div className="border-b border-gray-200 dark:border-gray-800">
              <div className="flex space-x-8 px-6">
                <button
                  onClick={() => setActiveTab('open')}
                  className={`py-4 border-b-2 font-medium text-sm ${activeTab === 'open'
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
                    }`}
                >
                  Open Positions
                </button>
                <button
                  onClick={() => setActiveTab('closed')}
                  className={`py-4 border-b-2 font-medium text-sm ${activeTab === 'closed'
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
                    }`}
                >
                  Closed Positions
                </button>
              </div>
            </div>

            {/* Table */}
            <div className="overflow-x-auto">
              {isLoading ? (
                <SkeletonLoader />
              ) : positions.length === 0 ? (
                <div className="px-6 py-8 text-center">
                  <p className="text-gray-500 dark:text-gray-400">
                    No {activeTab} positions found.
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
                        Type
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Quantity
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Avg Price
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Current Price
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Total P&L
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Return %
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Day Change
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Risk
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200 dark:divide-gray-800">
                    {positions.map((position) => (
                      <tr key={position.id} className="hover:bg-gray-50 dark:hover:bg-gray-800">
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className="font-semibold text-gray-900 dark:text-white">
                            {position.display_symbol || position.contract_symbol || position.symbol}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div>
                            <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${position.position_type === 'LONG'
                              ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                              : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
                              }`}>
                              {position.position_type}
                            </span>
                            <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                              {position.product_type}
                            </div>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 dark:text-white font-medium">
                          {Math.abs(position.quantity)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {formatCurrency(position.average_buy_price || position.average_sell_price)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          <div>
                            {formatCurrency(position.current_price)}
                            {position.day_high && position.day_low && (
                              <div className="text-xs text-gray-500 dark:text-gray-400">
                                H: {formatCurrency(position.day_high)} L: {formatCurrency(position.day_low)}
                              </div>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className={position.total_pnl >= 0 ? 'text-green-600' : 'text-red-600'}>
                            {formatCurrency(position.total_pnl)}
                            <div className="text-xs">
                              <span className="text-gray-500">R: {formatCurrency(position.realized_pnl)}</span>
                              <span className="ml-2 text-gray-500">U: {formatCurrency(position.unrealized_pnl)}</span>
                            </div>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={position.pnl_percent >= 0 ? 'text-green-600' : 'text-red-600'}>
                            {formatPercent(position.pnl_percent)}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className={position.day_change >= 0 ? 'text-green-600' : 'text-red-600'}>
                            {formatCurrency(position.day_change)}
                            <div className="text-xs">
                              {formatPercent(position.day_change_percent)}
                            </div>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="flex items-center">
                            <div className={`w-2 h-2 rounded-full mr-2 ${position.risk_metrics.risk_score < 30 ? 'bg-green-500' :
                              position.risk_metrics.risk_score < 70 ? 'bg-yellow-500' : 'bg-red-500'
                              }`}></div>
                            <span className="text-xs text-gray-600 dark:text-gray-400">
                              {position.risk_metrics.risk_score.toFixed(0)}%
                            </span>
                          </div>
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
