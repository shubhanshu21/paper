import { useEffect, useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router';
import { ordersAPI } from '../services/api';
import { toast } from 'react-toastify';
import PageMeta from '../components/common/PageMeta';
import SkeletonLoader from '../components/common/SkeletonLoader';

interface Order {
  id: number;
  user_id: string;
  symbol: string;
  exchange?: string;
  segment?: string;
  instrument_type?: string;
  order_type: string;
  order_side: string;
  product_type?: string;
  quantity: number;
  filled_quantity: number;
  remaining_quantity: number;
  price: number;
  trigger_price?: number;
  average_fill_price?: number;
  validity: string;
  expires_at?: string;
  status: string;
  exchange_order_id?: string;
  exchange_status?: string;
  placed_at: string;
  executed_at?: string;
  modified_at?: string;
  total_value?: number;
  brokerage?: number;
  taxes?: number;
  net_amount?: number;
  strike_price?: number;
  expiry_date?: string;
  option_type?: string;
  lot_size?: number;
  contract_code?: string;
  contract_month?: string;
  notes?: string;
  display_symbol?: string;
  can_cancel: boolean;
  can_modify: boolean;
  is_expired: boolean;
  time_in_force: string;
  description: string;
  fill_percentage: number;
}

export default function Orders() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [activeTab, setActiveTab] = useState<'active' | 'history'>('active');
  const [isLoading, setIsLoading] = useState(true);
  const [cancellingOrderId, setCancellingOrderId] = useState<number | null>(null);
  const isFetchingRef = useRef(false);
  const navigate = useNavigate();

  const fetchOrders = useCallback(async () => {
    if (isFetchingRef.current) return;
    isFetchingRef.current = true;

    setIsLoading(true);
    try {
      if (activeTab === 'active') {
        // Get complete order book for active orders
        const response = await ordersAPI.getOrderBook();
        console.log('Order Book Response:', response.data);

        if (response.data.order_book) {
          // Combine all active orders
          const activeOrders = [
            ...(response.data.order_book.pending || []),
            ...(response.data.order_book.validated || []),
            ...(response.data.order_book.sent || []),
            ...(response.data.order_book.partially_filled || [])
          ];
          setOrders(activeOrders);
        }
      } else {
        // Get order history
        const response = await ordersAPI.getHistory(50);
        console.log('Order History Response:', response.data);

        let ordersData = [];
        if (response.data && response.data.orders) {
          ordersData = response.data.orders;
        } else if (Array.isArray(response.data)) {
          ordersData = response.data;
        }
        setOrders(ordersData);
      }
    } catch (error) {
      toast.error('Failed to load orders');
    } finally {
      setIsLoading(false);
      isFetchingRef.current = false;
    }
  }, [activeTab]);

  useEffect(() => {
    fetchOrders();
  }, [fetchOrders]);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(value);
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleString('en-IN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const handleCancelOrder = async (orderId: number) => {
    setCancellingOrderId(orderId);
    try {
      await ordersAPI.cancel(orderId);
      toast.success('Order cancelled successfully');
      fetchOrders(); // Refresh the orders list
    } catch (error: any) {
      const errorMessage = error.response?.data?.message || 'Failed to cancel order';
      toast.error(errorMessage);
    } finally {
      setCancellingOrderId(null);
    }
  };

  const handlePlaceOrder = () => {
    navigate('/place-order');
  };

  const getOrderStatusColor = (status: string) => {
    switch (status?.toUpperCase()) {
      case 'FILLED':
        return 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400';
      case 'CANCELLED':
        return 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400';
      case 'REJECTED':
        return 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400';
      case 'PENDING':
        return 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400';
      case 'VALIDATED':
        return 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400';
      case 'SENT':
        return 'bg-purple-100 text-purple-800 dark:bg-purple-900/30 dark:text-purple-400';
      case 'PARTIALLY_FILLED':
        return 'bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-400';
      case 'EXPIRED':
        return 'bg-gray-100 text-gray-800 dark:bg-gray-900/30 dark:text-gray-400';
      default:
        return 'bg-gray-100 text-gray-800 dark:bg-gray-900/30 dark:text-gray-400';
    }
  };

  const getFillPercentage = (order: Order) => {
    return order.fill_percentage || 0;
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
            {/* Tabs */}
            <div className="border-b border-gray-200 dark:border-gray-800">
              <div className="flex justify-between items-center px-6">
                <div className="flex space-x-8">
                  <button
                    onClick={() => setActiveTab('active')}
                    className={`py-4 border-b-2 font-medium text-sm ${activeTab === 'active'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
                      }`}
                  >
                    Active Orders
                  </button>
                  <button
                    onClick={() => setActiveTab('history')}
                    className={`py-4 border-b-2 font-medium text-sm ${activeTab === 'history'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
                      }`}
                  >
                    Order History
                  </button>
                </div>
                <button
                  onClick={handlePlaceOrder}
                  className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm font-medium"
                >
                  Place Order
                </button>
              </div>
            </div>

            {/* Table */}
            <div className="overflow-x-auto">
              {isLoading ? (
                <SkeletonLoader rows={5} columns={7} />
              ) : orders.length === 0 ? (
                <div className="px-6 py-8 text-center">
                  <p className="text-gray-500 dark:text-gray-400">
                    No {activeTab} orders found.
                  </p>
                </div>
              ) : (
                <table className="w-full">
                  <thead className="bg-gray-50 dark:bg-gray-800/50">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Symbol
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Side
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Type
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Quantity
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Price
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Status
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Fill %
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Total Value
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Time
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200 dark:divide-gray-800">
                    {orders.map((order) => (
                      <tr key={order.id} className="hover:bg-gray-50 dark:hover:bg-gray-800">
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div>
                            <span className="font-semibold text-gray-900 dark:text-white">
                              {order.display_symbol || order.symbol}
                            </span>
                            {order.instrument_type && (
                              <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                                {order.instrument_type}
                              </div>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${order.order_side === 'BUY'
                            ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                            : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
                            }`}>
                            {order.order_side}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div>
                            <div className="text-gray-600 dark:text-gray-400">
                              {order.order_type}
                            </div>
                            {order.product_type && (
                              <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                                {order.product_type}
                              </div>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="text-gray-600 dark:text-gray-400">
                            <div>{order.quantity}</div>
                            {order.filled_quantity && order.filled_quantity !== order.quantity && (
                              <div className="text-xs text-gray-500 dark:text-gray-400">
                                Filled: {order.filled_quantity}
                              </div>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          <div>
                            <div>{formatCurrency(order.average_fill_price || order.price)}</div>
                            {order.trigger_price && (
                              <div className="text-xs text-gray-500 dark:text-gray-400">
                                Trigger: {formatCurrency(order.trigger_price)}
                              </div>
                            )}
                            {order.average_fill_price && order.average_fill_price !== order.price && (
                              <div className="text-xs text-gray-500 dark:text-gray-400">
                                Order: {formatCurrency(order.price)}
                              </div>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${getOrderStatusColor(order.status)}`}>
                            {order.status}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="flex items-center">
                            <div className="text-sm text-gray-600 dark:text-gray-400">
                              {getFillPercentage(order)}%
                            </div>
                            {order.filled_quantity && order.filled_quantity !== order.quantity && (
                              <div className="w-16 bg-gray-200 rounded-full h-2 ml-2">
                                <div
                                  className="bg-blue-600 h-2 rounded-full"
                                  style={{ width: `${getFillPercentage(order)}%` }}
                                ></div>
                              </div>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {order.net_amount ? formatCurrency(order.net_amount) : '-'}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {formatDate(order.placed_at)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="flex space-x-2">
                            {order.can_cancel && (
                              <button
                                onClick={() => handleCancelOrder(order.id)}
                                disabled={cancellingOrderId === order.id}
                                className="text-red-600 hover:text-red-800 text-sm font-medium disabled:opacity-50"
                              >
                                {cancellingOrderId === order.id ? 'Cancelling...' : 'Cancel'}
                              </button>
                            )}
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
