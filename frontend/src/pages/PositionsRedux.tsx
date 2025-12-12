import { useEffect, useCallback } from 'react';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchOpenPositions } from '../store/slices/positionsSlice';
import PageMeta from '../components/common/PageMeta';
import SkeletonLoader from '../components/common/SkeletonLoader';
import { RootState } from '../store';
import { usePositionsWebSocket } from '../hooks/useWebSocket';

interface Position {
  id: string;
  symbol: string;
  display_symbol?: string;  // Professional option display
  quantity: number;
  average_buy_price: number;
  average_sell_price: number;
  current_price: number;
  unrealized_pnl: number;
  total_pnl: number;
  product_type: string;
  position_type: string;
  buy_quantity: number;
  sell_quantity: number;
  // Option fields
  strike_price?: number;
  option_type?: string;
  expiry_date?: string;
  instrument_type?: string;
  segment?: string;
}

export default function Positions() {
  const dispatch = useAppDispatch();
  const positionsState = useAppSelector((state: RootState) => state.positions);
  const { openPositions, isLoading } = positionsState;

  useEffect(() => {
    dispatch(fetchOpenPositions());
  }, [dispatch]);

  const token = useAppSelector((state: RootState) => state.auth.token);

  const handlePositionUpdate = useCallback((data: any) => {
    console.log('📊 Position updated:', data.symbol, 'P&L:', data.unrealized_pnl);
    dispatch(fetchOpenPositions());
  }, [dispatch]);

  const handlePortfolioPnLUpdate = useCallback((data: any) => {
    console.log('💰 Portfolio P&L:', data.total_unrealized_pnl);
  }, []);

  usePositionsWebSocket(token, handlePositionUpdate, handlePortfolioPnLUpdate);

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

  const calculatePnlPercentage = (position: Position) => {
    const invested = position.average_buy_price * Math.abs(position.quantity);
    if (invested === 0) return 0;
    return (position.unrealized_pnl / Math.abs(invested)) * 100;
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
            <div className="overflow-x-auto">
              {isLoading ? (
                <SkeletonLoader rows={5} columns={9} />
              ) : openPositions.length === 0 ? (
                <div className="px-6 py-8 text-center">
                  <p className="text-gray-500 dark:text-gray-400">
                    No positions found.
                  </p>
                </div>
              ) : (
                <table className="w-full">
                  <thead className="bg-gray-50 border-b border-gray-200 dark:bg-gray-800 dark:border-gray-800">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Instrument
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Type
                      </th>
                      <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Qty
                      </th>
                      <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Avg Price
                      </th>
                      <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        LTP
                      </th>
                      <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        P&L
                      </th>
                      <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Return %
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200 dark:divide-gray-800">
                    {openPositions.map((position: Position) => {
                      const pnlPercent = calculatePnlPercentage(position);
                      const isProfitable = position.unrealized_pnl >= 0;
                      const isOption = position.instrument_type === 'OPTIONS';

                      return (
                        <tr key={position.id} className="hover:bg-gray-50 dark:hover:bg-gray-800">
                          <td className="px-6 py-4">
                            <div className="flex flex-col">
                              <span className="font-semibold text-gray-900 dark:text-white">
                                {position.display_symbol || position.symbol}
                              </span>
                              {isOption && (
                                <span className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                                  {position.segment || 'NFO'} • {position.product_type}
                                </span>
                              )}
                              {!isOption && (
                                <span className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                                  {position.segment || 'EQ'} • {position.product_type}
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="px-6 py-4">
                            <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${position.position_type === 'LONG'
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                              : 'bg-rose-100 text-rose-800 dark:bg-rose-900/30 dark:text-rose-400'
                              }`}>
                              {position.position_type}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-right text-gray-900 dark:text-white font-medium">
                            {Math.abs(position.quantity)}
                          </td>
                          <td className="px-6 py-4 text-right text-gray-600 dark:text-gray-400">
                            {formatCurrency(position.position_type === 'LONG' ? position.average_buy_price : position.average_sell_price)}
                          </td>
                          <td className="px-6 py-4 text-right text-gray-900 dark:text-white font-medium">
                            {formatCurrency(position.current_price)}
                          </td>
                          <td className="px-6 py-4 text-right">
                            <span className={`font-semibold ${isProfitable
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : 'text-rose-600 dark:text-rose-400'
                              }`}>
                              {isProfitable && '+'}
                              {formatCurrency(position.unrealized_pnl)}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-right">
                            <span className={`font-semibold ${isProfitable
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : 'text-rose-600 dark:text-rose-400'
                              }`}>
                              {isProfitable && '+'}
                              {formatPercent(pnlPercent)}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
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
