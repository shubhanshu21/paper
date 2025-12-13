import { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { portfolioAPI, positionsAPI } from '../services/api';
import { toast } from 'react-toastify';
import PageMeta from '../components/common/PageMeta';

interface PortfolioData {
  total_value: number;
  total_invested: number;
  total_pnl: number;
  pnl_percentage?: number;
  cash: number;
}

interface Position {
  id: string;
  symbol: string;
  display_symbol?: string;
  contract_symbol?: string;
  position_type?: string;
  product_type?: string;
  net_quantity: number;
  average_buy_price: number;
  current_price: number;
  unrealized_pnl: number;
  unrealized_pnl_percent?: number;
}

export default function Dashboard() {
  const { user } = useAuth();
  const [portfolio, setPortfolio] = useState<PortfolioData | null>(null);
  const [positions, setPositions] = useState<Position[]>([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [portfolioRes, positionsRes] = await Promise.all([
          portfolioAPI.getSummary(),
          positionsAPI.getOpen(),
        ]);

        console.log('Portfolio API response:', portfolioRes.data);

        // Map backend response to frontend interface
        const portfolioData = portfolioRes.data;
        const mappedPortfolio = {
          total_value: portfolioData.totalValue || 0,
          total_invested: portfolioData.totalCost || 0,
          total_pnl: portfolioData.totalGainLoss || 0,
          pnl_percentage: portfolioData.totalGainLossPercent || 0,
          cash: portfolioData.cash || 0,
        };

        console.log('Mapped portfolio data:', mappedPortfolio);
        setPortfolio(mappedPortfolio);

        setPositions(Array.isArray(positionsRes.data) ? positionsRes.data : (positionsRes.data?.positions || []));
      } catch (error) {
        console.error('Error fetching data:', error);
        toast.error('Failed to load dashboard data');
      }
    };

    fetchData();
  }, []);

  const formatCurrency = (value: number | null | undefined) => {
    if (value === null || value === undefined || isNaN(value)) return '₹0.00';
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
        title="Paper Trading Dashboard | PaperTrading - Trading Dashboard"
        description="Paper trading dashboard with portfolio overview and positions"
      />

      <div className="grid grid-cols-12 gap-4 md:gap-6">
        {/* Welcome Section */}
        <div className="col-span-12">
          <div className="rounded-xl border border-gray-200 bg-white p-6 dark:border-gray-800 dark:bg-white/[0.03]">
            <h1 className="text-2xl font-semibold text-gray-900 dark:text-white">
              Welcome, {user?.full_name}!
            </h1>
            <p className="mt-1 text-gray-600 dark:text-gray-400">
              Paper Trading Dashboard
            </p>
          </div>
        </div>

        {/* Portfolio Summary Cards */}
        <div className="col-span-12 xl:col-span-3">
          <div className="rounded-xl border border-gray-200 bg-white p-6 dark:border-gray-800 dark:bg-white/[0.03]">
            <h3 className="text-sm font-medium text-gray-500 dark:text-gray-400">
              Portfolio Value
            </h3>
            <p className="mt-2 text-2xl font-semibold text-gray-900 dark:text-white">
              {portfolio && portfolio.total_value !== null && portfolio.total_value !== undefined
                ? formatCurrency(portfolio.total_value)
                : '₹0.00'}
            </p>
            <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
              Current account value
            </p>
          </div>
        </div>

        <div className="col-span-12 xl:col-span-3">
          <div className="rounded-xl border border-gray-200 bg-white p-6 dark:border-gray-800 dark:bg-white/[0.03]">
            <h3 className="text-sm font-medium text-gray-500 dark:text-gray-400">
              Total P&L
            </h3>
            <p
              className={`mt-2 text-2xl font-semibold ${portfolio && portfolio.total_pnl !== null && portfolio.total_pnl !== undefined && portfolio.total_pnl >= 0
                ? 'text-green-600'
                : 'text-red-600'
                }`}
            >
              {portfolio && portfolio.total_pnl !== null && portfolio.total_pnl !== undefined
                ? formatCurrency(portfolio.total_pnl)
                : '₹0.00'}
            </p>
            <p
              className={`mt-1 text-xs ${portfolio && (portfolio.pnl_percentage ?? 0) >= 0 ? 'text-green-600' : 'text-red-600'
                }`}
            >
              {portfolio ? formatPercent(portfolio.pnl_percentage) : '0.00%'}
            </p>
          </div>
        </div>

        <div className="col-span-12 xl:col-span-3">
          <div className="rounded-xl border border-gray-200 bg-white p-6 dark:border-gray-800 dark:bg-white/[0.03]">
            <h3 className="text-sm font-medium text-gray-500 dark:text-gray-400">
              Cash Balance
            </h3>
            <p className="mt-2 text-2xl font-semibold text-gray-900 dark:text-white">
              {portfolio && portfolio.cash !== null && portfolio.cash !== undefined
                ? formatCurrency(portfolio.cash)
                : '₹0.00'}
            </p>
            <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
              Available to trade
            </p>
          </div>
        </div>

        <div className="col-span-12 xl:col-span-3">
          <div className="rounded-xl border border-gray-200 bg-white p-6 dark:border-gray-800 dark:bg-white/[0.03]">
            <h3 className="text-sm font-medium text-gray-500 dark:text-gray-400">
              Starting Balance
            </h3>
            <p className="mt-2 text-2xl font-semibold text-gray-900 dark:text-white">
              {portfolio && portfolio.total_invested !== null && portfolio.total_invested !== undefined
                ? formatCurrency(portfolio.total_invested)
                : '₹0.00'}
            </p>
            <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
              Initial capital
            </p>
          </div>
        </div>

        {/* Open Positions */}
        <div className="col-span-12">
          <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
            <div className="border-b border-gray-200 px-6 py-4 dark:border-gray-800">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                Open Positions
              </h3>
            </div>

            {positions.length === 0 ? (
              <div className="px-6 py-8 text-center">
                <p className="text-gray-500 dark:text-gray-400">
                  No open positions. Start trading!
                </p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="bg-gray-50 border-b border-gray-200 dark:bg-gray-800 dark:border-gray-800">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Symbol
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
                        P&L
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider dark:text-gray-400">
                        Return %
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
                          <div className="mt-1">
                            <span className={`inline-flex px-2 py-1 text-xs font-medium rounded-full ${position.position_type === 'LONG'
                              ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                              : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
                              }`}>
                              {position.position_type}
                            </span>
                            <span className="ml-2 text-xs text-gray-500 dark:text-gray-400">
                              {position.product_type}
                            </span>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {Math.abs(position.net_quantity)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {formatCurrency(position.average_buy_price)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-400">
                          {formatCurrency(position.current_price)}
                        </td>
                        <td
                          className={`px-6 py-4 whitespace-nowrap font-semibold ${position.unrealized_pnl >= 0 ? 'text-green-600' : 'text-red-600'
                            }`}
                        >
                          {formatCurrency(position.unrealized_pnl)}
                        </td>
                        <td
                          className={`px-6 py-4 whitespace-nowrap font-semibold ${(position.unrealized_pnl_percent ?? 0) >= 0 ? 'text-green-600' : 'text-red-600'
                            }`}
                        >
                          {formatPercent(position.unrealized_pnl_percent)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div >
    </>
  );
}
