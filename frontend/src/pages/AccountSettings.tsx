import { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { portfolioAPI } from '../services/api';
import { toast } from 'react-toastify';
import PageMeta from '../components/common/PageMeta';

export default function AccountSettings() {
  const { user, updateUser } = useAuth();
  const [isResetting, setIsResetting] = useState(false);
  const [showAmountDialog, setShowAmountDialog] = useState(false);
  const [resetAmount, setResetAmount] = useState('100000');
  const [resetType, setResetType] = useState<'update' | 'full'>('update');

  const handleResetAccount = () => {
    setShowAmountDialog(true);
  };

  const confirmResetAccount = async () => {
    const amount = parseFloat(resetAmount);
    if (isNaN(amount) || amount <= 0) {
      toast.error('Please enter a valid amount');
      return;
    }

    setIsResetting(true);
    setShowAmountDialog(false);

    try {
      if (resetType === 'full') {
        // Reset portfolio first
        await portfolioAPI.resetPortfolio(amount);
        toast.success(`Account reset successfully! Starting balance set to ₹${amount.toLocaleString('en-IN')}`);
      } else {
        await portfolioAPI.updateBalance(amount);
        toast.success(`Balance updated successfully! Cash set to ₹${amount.toLocaleString('en-IN')}`);
      }

      // Update user context with new balance
      updateUser({
        starting_balance: amount,
        current_balance: amount
      });

    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Failed to reset account');
    } finally {
      setIsResetting(false);
    }
  };

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(value);
  };

  return (
    <>
      <PageMeta
        title="Account Settings | PaperTrading - Trading Dashboard"
        description="Manage your account settings and reset functionality"
      />

      <div className="space-y-6">
        {/* Page Header */}
        <div>
          <h1 className="text-2xl font-semibold text-gray-900 dark:text-white">
            Account Settings
          </h1>
          <p className="mt-2 text-sm text-gray-600 dark:text-gray-400">
            Manage your account settings, reset your portfolio, and control your trading account.
          </p>
        </div>

        <div className="grid grid-cols-12 gap-4 md:gap-6">
          {/* Account Information */}
          <div className="col-span-12 xl:col-span-8">
            {/* Account Reset Section */}
            <div className="mt-6 rounded-xl border border-orange-200 bg-orange-50 dark:border-orange-800 dark:bg-orange-900/20">
              <div className="border-b border-orange-200 px-6 py-4 dark:border-orange-800">
                <h3 className="text-lg font-semibold text-orange-900 dark:text-orange-100">
                  Account Reset
                </h3>
              </div>
              <div className="p-6">
                <div className="space-y-4">
                  <div className="bg-orange-100 dark:bg-orange-900/30 border border-orange-200 dark:border-orange-700 rounded-lg p-4">
                    <h4 className="font-semibold text-orange-900 dark:text-orange-100 mb-2">
                      ⚠️ Important Notice
                    </h4>
                    <ul className="text-sm text-orange-800 dark:text-orange-200 space-y-1">
                      <li>• This will permanently delete all your portfolio data</li>
                      <li>• All open positions will be closed</li>
                      <li>• Order history will be cleared</li>
                      <li>• Your starting balance will be reset</li>
                      <li>• This action cannot be undone</li>
                    </ul>
                  </div>

                  <div>
                    <p className="text-sm text-gray-600 dark:text-gray-400 mb-4">
                      Use the account reset function to start fresh with a new portfolio and starting balance.
                      This is useful for testing strategies or starting over with your trading.
                    </p>
                    <button
                      onClick={handleResetAccount}
                      disabled={isResetting}
                      className="px-6 py-3 bg-orange-600 text-white rounded-lg hover:bg-orange-700 disabled:opacity-50 disabled:cursor-not-allowed font-medium"
                    >
                      {isResetting ? 'Resetting...' : 'Reset Account'}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Account Actions Sidebar */}
          <div className="col-span-12 xl:col-span-4">
            <div className="space-y-6">
              {/* Account Balance */}
              <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
                <div className="border-b border-gray-200 px-6 py-4 dark:border-gray-800">
                  <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                    Account Balance
                  </h3>
                </div>
                <div className="p-6 space-y-4">
                  <div>
                    <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Starting Balance</p>
                    <p className="text-xl font-semibold text-gray-900 dark:text-white">
                      {formatCurrency(user?.starting_balance || 0)}
                    </p>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Current Balance</p>
                    <p className="text-xl font-semibold text-gray-900 dark:text-white">
                      {formatCurrency(user?.current_balance || 0)}
                    </p>
                  </div>
                  {user?.starting_balance && user?.current_balance && (
                    <div className="pt-2 border-t border-gray-200 dark:border-gray-700">
                      <p className="text-sm font-medium text-gray-500 dark:text-gray-400">P&L</p>
                      <p className={`text-lg font-semibold ${(user.pnl ?? (user.current_balance - user.starting_balance)) >= 0
                        ? 'text-green-600 dark:text-green-400'
                        : 'text-red-600 dark:text-red-400'
                        }`}>
                        {formatCurrency(user.pnl ?? (user.current_balance - user.starting_balance))}
                      </p>
                    </div>
                  )}
                </div>
              </div>



              {/* Account Statistics */}
              <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
                <div className="border-b border-gray-200 px-6 py-4 dark:border-gray-800">
                  <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                    Account Statistics
                  </h3>
                </div>
                <div className="p-6 space-y-4">
                  <div>
                    <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Account Status</p>
                    <p className="text-sm font-semibold text-green-600 dark:text-green-400">
                      Active
                    </p>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Email Verified</p>
                    <p className="text-sm font-semibold text-green-600 dark:text-green-400">
                      Verified
                    </p>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-gray-500 dark:text-gray-400">KYC Status</p>
                    <p className="text-sm font-semibold text-yellow-600 dark:text-yellow-400">
                      Pending
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Reset Amount Dialog */}
        {showAmountDialog && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
            <div className="bg-white rounded-lg p-6 w-96 dark:bg-gray-800">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
                {resetType === 'full' ? 'Reset Account' : 'Update Balance'}
              </h3>

              <div className="mb-4 space-y-3">
                <label className="flex items-center space-x-3 cursor-pointer p-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700/50">
                  <input
                    type="radio"
                    checked={resetType === 'update'}
                    onChange={() => setResetType('update')}
                    className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 dark:border-gray-600 dark:bg-gray-700"
                  />
                  <span className="text-sm font-medium text-gray-900 dark:text-white">Update Balance Only</span>
                </label>
                <label className="flex items-center space-x-3 cursor-pointer p-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700/50">
                  <input
                    type="radio"
                    checked={resetType === 'full'}
                    onChange={() => setResetType('full')}
                    className="h-4 w-4 text-orange-600 focus:ring-orange-500 border-gray-300 dark:border-gray-600 dark:bg-gray-700"
                  />
                  <span className="text-sm font-medium text-gray-900 dark:text-white">Full Reset (Clear Data)</span>
                </label>
              </div>

              <p className="text-sm text-gray-500 dark:text-gray-400 mb-4">
                {resetType === 'full'
                  ? "Warning: This will delete all orders, positions, and transaction history. This action cannot be undone."
                  : "This will set your cash balance to the new amount. Open positions and history will be preserved."}
              </p>
              <div className="mb-4">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  New Starting Balance (₹)
                </label>
                <input
                  type="number"
                  value={resetAmount}
                  onChange={(e) => setResetAmount(e.target.value)}
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-gray-900 focus:border-blue-500 focus:outline-hidden focus:ring-2 focus:ring-blue-500/20 dark:border-gray-700 dark:bg-gray-700 dark:text-white dark:focus:border-blue-400"
                  min="1000"
                  step="1000"
                />
              </div>
              <div className="flex gap-3">
                <button
                  onClick={confirmResetAccount}
                  className={`flex-1 px-4 py-2 text-white rounded-lg ${resetType === 'full' ? 'bg-orange-600 hover:bg-orange-700' : 'bg-blue-600 hover:bg-blue-700'
                    }`}
                >
                  {resetType === 'full' ? 'Reset Account' : 'Update Balance'}
                </button>
                <button
                  onClick={() => setShowAmountDialog(false)}
                  className="flex-1 px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 dark:bg-gray-700 dark:text-gray-300 dark:hover:bg-gray-600"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
