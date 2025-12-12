import { useEffect } from 'react';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { fetchOpenOrders } from '../store/slices/ordersSlice';
import PageMeta from '../components/common/PageMeta';
import Skeleton from '../components/common/SkeletonLoader';
import { RootState } from '../store';

interface Order {
  orderId: number;
  symbol: string;
  display_symbol?: string;  // Professional option display
  side: 'BUY' | 'SELL';
  quantity: number;
  price: number;
  status: string;
  orderType: string;
  createdAt: string;
  executedAt?: string;
  // Option fields
  strikePrice?: number;
  optionType?: string;
  expiryDate?: string;
  instrumentType?: string;
  segment?: string;
  productType?: string;
}

export default function Orders() {
  const dispatch = useAppDispatch();
  const ordersState = useAppSelector((state: RootState) => state.orders) as {
    openOrders: Order[];
    closedOrders: Order[];
    isLoading: boolean;
    activeTab: 'open' | 'closed';
    error: string | null;
  };
  const { openOrders, isLoading } = ordersState;

  useEffect(() => {
    console.log('Orders page - isLoading:', isLoading);
    console.log('Orders page - openOrders:', openOrders);

    dispatch(fetchOpenOrders());
  }, [dispatch]);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(value);
  };

  const formatDate = (dateString: string) => {
    if (!dateString) return '-';
    // Append 'Z' to treat the date as UTC if it doesn't specify timezone
    const date = dateString.endsWith('Z') ? new Date(dateString) : new Date(dateString + 'Z');

    return date.toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true
    });
  };

  return (
    <>
      <PageMeta
        title="Orders | PaperTrading - Trading Dashboard"
        description="View and manage your trading orders"
      />

      <div className="grid grid-cols-12 gap-4 md:gap-6">
        <div className="col-span-12">
          <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
            <div className="overflow-x-auto">
              {isLoading ? (
                <Skeleton rows={5} columns={8} />
              ) : openOrders.length === 0 ? (
                <div className="px-6 py-8 text-center">
                  <p className="text-gray-500 dark:text-gray-400">
                    No orders found.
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
                        Side
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Type
                      </th>
                      <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Qty
                      </th>
                      <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Price
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Status
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Date
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200 dark:divide-gray-800">
                    {openOrders.map((order: Order) => {
                      const isOption = order.instrumentType === 'OPTIONS';
                      const isBuy = order.side === 'BUY';

                      return (
                        <tr key={order.orderId} className="hover:bg-gray-50 dark:hover:bg-gray-800">
                          <td className="px-6 py-4">
                            <div className="flex flex-col">
                              <span className="font-semibold text-gray-900 dark:text-white">
                                {order.display_symbol || order.symbol}
                              </span>
                              <span className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                                {order.segment || (isOption ? 'NFO' : 'EQ')} • {order.productType || 'DELIVERY'}
                              </span>
                            </div>
                          </td>
                          <td className="px-6 py-4">
                            <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${isBuy
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                              : 'bg-rose-100 text-rose-800 dark:bg-rose-900/30 dark:text-rose-400'
                              }`}>
                              {order.side}
                            </span>
                          </td>
                          <td className="px-6 py-4">
                            <span className="text-sm text-gray-600 dark:text-gray-400 font-medium">
                              {order.orderType || 'MARKET'}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-right text-gray-900 dark:text-white font-medium">
                            {order.quantity}
                          </td>
                          <td className="px-6 py-4 text-right text-gray-600 dark:text-gray-400">
                            {formatCurrency(order.price)}
                          </td>
                          <td className="px-6 py-4">
                            <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${order.status === 'FILLED' || order.status === 'EXECUTED'
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                              : order.status === 'PENDING' || order.status === 'SENT' || order.status === 'NEW'
                                ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-400'
                                : 'bg-gray-100 text-gray-800 dark:bg-gray-900/30 dark:text-gray-400'
                              }`}>
                              {order.status}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-gray-600 dark:text-gray-400 text-sm">
                            {formatDate(order.createdAt)}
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
