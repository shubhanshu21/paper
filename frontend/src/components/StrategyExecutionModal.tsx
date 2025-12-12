import React, { useState, useEffect } from 'react';
import { X, CheckCircle2, AlertCircle, Loader2, Wallet, ArrowRight, ShieldCheck, RefreshCw, Info } from 'lucide-react';
import { OptionLeg, StrategySummary } from '../utils/optionStrategyCalculations';
import apiClient, { accountAPI } from '../services/api';
import { toast } from 'react-toastify';
import { useAuth } from '../context/AuthContext';

interface StrategyExecutionModalProps {
  isOpen: boolean;
  onClose: () => void;
  strategyLegs: OptionLeg[];
  strategySummary: StrategySummary | null;
  selectedInstrument: any;
  selectedExpiry: string;
}

type ExecutionStatus = 'pending' | 'executing' | 'success' | 'failed';

interface LegExecutionState {
  leg: OptionLeg;
  status: ExecutionStatus;
  message?: string;
  orderId?: string;
}

const StrategyExecutionModal: React.FC<StrategyExecutionModalProps> = ({
  isOpen,
  onClose,
  strategyLegs,
  strategySummary,
  selectedInstrument,
  selectedExpiry
}) => {
  const { user } = useAuth();
  const [executionQueue, setExecutionQueue] = useState<LegExecutionState[]>([]);
  const [isExecuting, setIsExecuting] = useState(false);
  const [currentStep, setCurrentStep] = useState(0);
  const [availableFunds, setAvailableFunds] = useState<number | null>(null);
  const [loadingFunds, setLoadingFunds] = useState(false);
  const [executionComplete, setExecutionComplete] = useState(false);

  // Initialize queue with smart sequencing (Buy first)
  useEffect(() => {
    if (isOpen && strategyLegs.length > 0) {
      const buyLegs = strategyLegs.filter(l => l.action === 'buy');
      const sellLegs = strategyLegs.filter(l => l.action === 'sell');

      // Smart Sequence: Buy legs first for hedge benefit
      const sortedLegs = [...buyLegs, ...sellLegs];

      setExecutionQueue(sortedLegs.map(leg => ({
        leg,
        status: 'pending'
      })));

      if (user) {
        setAvailableFunds(user.current_balance);
      }
      fetchFunds();
      setExecutionComplete(false);
      setCurrentStep(0);
      setIsExecuting(false);
    }
  }, [isOpen, strategyLegs, user]);

  const fetchFunds = async () => {
    setLoadingFunds(true);
    try {
      const response = await accountAPI.getBalance();
      console.log('Funds Response:', response);
      if (response.data && response.data.cash !== undefined) {
        setAvailableFunds(response.data.cash);
      } else if (response.data && response.data.summary && response.data.summary.cash !== undefined) {
        setAvailableFunds(response.data.summary.cash);
      }
    } catch (error) {
      console.error('Error fetching funds:', error);
      // Fallback to user context if API fails
      if (user && availableFunds === null) {
        setAvailableFunds(user.current_balance);
      }
    } finally {
      setLoadingFunds(false);
    }
  };

  const executeLeg = async (index: number) => {
    if (index >= executionQueue.length) {
      setIsExecuting(false);
      setExecutionComplete(true);
      toast.success('Strategy execution completed!');
      return;
    }

    setCurrentStep(index);

    // Update status to executing
    setExecutionQueue(prev => prev.map((item, i) =>
      i === index ? { ...item, status: 'executing' } : item
    ));

    const currentItem = executionQueue[index];
    const leg = currentItem.leg;

    try {
      // Simulate API delay for better UX (remove in production if needed)
      await new Promise(resolve => setTimeout(resolve, 800));

      const response = await apiClient.post('/orders', {
        symbol: selectedInstrument.symbol_name,
        order_type: 'LIMIT', // Changed to LIMIT to ensure price is respected
        order_mode: leg.action.toUpperCase(),
        quantity: leg.quantity * (selectedInstrument?.lot_size || 75), // Convert lots to units (default 75 if missing)
        price: leg.premium, // Send premium as limit price
        product_type: 'INTRADAY',
        validity: 'DAY',
        exchange: 'NSE',
        segment: 'FNO',
        instrument_type: 'OPTIONS',
        strike_price: leg.strike,
        option_type: leg.type === 'call' ? 'CE' : 'PE',
        expiry_date: selectedExpiry
      });

      // Update status to success
      setExecutionQueue(prev => prev.map((item, i) =>
        i === index ? { ...item, status: 'success', orderId: response.data.order_id } : item
      ));

      // Proceed to next leg
      executeLeg(index + 1);

    } catch (error: any) {
      console.error('Error executing leg:', error);

      // Update status to failed
      setExecutionQueue(prev => prev.map((item, i) =>
        i === index ? { ...item, status: 'failed', message: error.response?.data?.message || 'Failed' } : item
      ));

      setIsExecuting(false);
      toast.error(`Execution failed at step ${index + 1}`);
    }
  };

  const startExecution = () => {
    const margin = strategySummary?.requiredMargin || 0;
    const premium = strategySummary ? Math.abs(strategySummary.netCost) : 0;
    const isCreditStrategy = strategySummary ? strategySummary.netCost <= 0 : false;
    const totalReq = margin + (isCreditStrategy ? 0 : premium);

    if (!availableFunds || availableFunds < totalReq) {
      // Optional: Block execution if funds insufficient, or just warn
      // For now, we'll allow it but show warning
    }
    setIsExecuting(true);
    executeLeg(0);
  };

  const retryExecution = () => {
    // Find first failed or pending leg
    const firstPendingIndex = executionQueue.findIndex(item => item.status === 'failed' || item.status === 'pending');
    if (firstPendingIndex !== -1) {
      setIsExecuting(true);
      executeLeg(firstPendingIndex);
    }
  };

  if (!isOpen) return null;

  const totalPremium = strategySummary ? Math.abs(strategySummary.netCost) : 0;
  const requiredMargin = strategySummary?.requiredMargin || 0;

  // Check funds against Margin + Net Debit (if any)
  // Backend Convention: Positive Net Cost = DEBIT (Cost to user)
  // Negative Net Cost = CREDIT (Received by user)
  const isCredit = strategySummary ? strategySummary.netCost < 0 : false;

  // Total Required = Required Margin + (Net Debit > 0 ? Net Debit : 0)
  const totalFundsRequired = requiredMargin + (isCredit ? 0 : totalPremium);

  const hasInsufficientFunds = availableFunds !== null && availableFunds < totalFundsRequired;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden border border-slate-200 m-4">
        {/* Header */}
        <div className="bg-slate-50 px-6 py-4 border-b border-slate-200 flex justify-between items-center">
          <div>
            <h3 className="text-lg font-bold text-slate-900">Execute Strategy</h3>
            <p className="text-xs text-slate-500 mt-0.5 flex items-center gap-1">
              <ShieldCheck className="w-3 h-3 text-emerald-600" />
              Smart Hedge Execution Active
            </p>
          </div>
          {!isExecuting && (
            <button onClick={onClose} className="text-slate-400 hover:text-slate-600 transition-colors">
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {/* Body */}
        <div className="p-6">
          {/* Funds Check */}
          <div className={`mb-6 p-4 rounded-xl border ${hasInsufficientFunds ? 'bg-rose-50 border-rose-200' : 'bg-indigo-50 border-indigo-100'}`}>
            <div className="flex justify-between items-center mb-2">
              <span className="text-sm font-medium text-slate-600 flex items-center gap-2">
                <Wallet className="w-4 h-4" /> Available Balance
              </span>
              <span className="font-bold text-slate-900">
                {loadingFunds && availableFunds === null ? 'Loading...' : `₹${(availableFunds || 0).toFixed(2)}`}
              </span>
            </div>

            {/* Required Margin Display */}
            <div className="flex justify-between items-center mb-2 group relative">
              <span className="text-sm font-medium text-slate-600 flex items-center gap-1 cursor-help">
                Required Margin <Info className="w-3.5 h-3.5 text-slate-400" />
              </span>
              <div className="absolute left-0 bottom-full mb-2 hidden group-hover:block w-64 p-2 bg-slate-800 text-white text-xs rounded shadow-lg z-10 pointer-events-none">
                Collateral required by exchange for short/selling positions. For long/buying options, this is ₹0 as you only pay the premium.
                <div className="absolute left-4 top-full w-2 h-2 bg-slate-800 transform rotate-45 -translate-y-1"></div>
              </div>
              <span className="font-bold text-slate-900">
                ₹{requiredMargin.toFixed(2)}
              </span>
            </div>

            <div className="flex justify-between items-center pt-2 border-t border-slate-200/50">
              <span className="text-sm font-medium text-slate-600">Net Premium</span>
              <span className={`font-bold ${isCredit ? 'text-emerald-600' : 'text-slate-900'}`}>
                {isCredit ? '+' : '-'}₹{(totalPremium || 0).toFixed(2)}
              </span>
            </div>

            <div className="flex justify-between items-center mt-3 pt-2 border-t border-slate-300 font-bold text-lg">
              <span className="text-slate-800">Total Funds Required</span>
              <span className="text-indigo-700">
                ₹{totalFundsRequired.toFixed(2)}
              </span>
            </div>

            {hasInsufficientFunds && (
              <div className="mt-3 text-xs font-medium text-rose-600 flex items-center gap-1">
                <AlertCircle className="w-3 h-3" />
                Insufficient funds to execute this strategy.
              </div>
            )}
          </div>

          {/* Execution Queue */}
          <div className="space-y-3 mb-6">
            {executionQueue.map((item, index) => (
              <div
                key={index}
                className={`flex items-center justify-between p-3 rounded-lg border transition-all duration-300 ${item.status === 'executing' ? 'bg-indigo-50 border-indigo-200 shadow-sm scale-[1.02]' :
                  item.status === 'success' ? 'bg-emerald-50 border-emerald-200' :
                    item.status === 'failed' ? 'bg-rose-50 border-rose-200' :
                      'bg-white border-slate-100'
                  }`}
              >
                <div className="flex items-center gap-3">
                  <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${item.status === 'success' ? 'bg-emerald-100 text-emerald-600' :
                    item.status === 'failed' ? 'bg-rose-100 text-rose-600' :
                      item.status === 'executing' ? 'bg-indigo-100 text-indigo-600' :
                        index === currentStep && isExecuting ? 'bg-indigo-50 text-indigo-400 border border-indigo-200' :
                          'bg-slate-100 text-slate-400'
                    }`}>
                    {item.status === 'success' ? <CheckCircle2 className="w-4 h-4" /> :
                      item.status === 'failed' ? <X className="w-4 h-4" /> :
                        item.status === 'executing' ? <Loader2 className="w-3 h-3 animate-spin" /> :
                          index + 1}
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className={`text-xs font-bold uppercase px-1.5 py-0.5 rounded ${item.leg.action === 'buy' ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'
                        }`}>
                        {item.leg.action}
                      </span>
                      <span className="font-medium text-slate-900 text-sm">
                        {(() => {
                          // Format: NIFTY 26 MAR 26250 CE
                          const symbol = selectedInstrument?.symbol_name || '';
                          const strike = item.leg.strike;
                          const type = item.leg.type === 'call' ? 'CE' : 'PE';

                          // Format expiry: 26 MAR
                          let expiryStr = '';
                          try {
                            if (selectedExpiry) {
                              const date = new Date(selectedExpiry);
                              const day = date.getDate().toString().padStart(2, '0');
                              const month = date.toLocaleString('default', { month: 'short' }).toUpperCase();
                              expiryStr = `${day} ${month}`;
                            }
                          } catch (e) {
                            expiryStr = selectedExpiry;
                          }

                          return `${symbol} ${expiryStr} ${strike} ${type}`;
                        })()}
                      </span>
                    </div>
                    {item.message && (
                      <p className="text-xs text-rose-600 mt-0.5">{item.message}</p>
                    )}
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs font-medium text-slate-500">
                    {item.status === 'pending' ? 'Waiting' :
                      item.status === 'executing' ? 'Placing Order...' :
                        item.status === 'success' ? 'Executed' : 'Failed'}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Actions */}
          <div className="flex gap-3">
            {!isExecuting && !executionComplete && (
              <button
                onClick={startExecution}
                disabled={hasInsufficientFunds}
                className={`flex-1 py-3 px-4 rounded-xl font-bold text-white shadow-sm transition-all duration-200 flex items-center justify-center gap-2 ${hasInsufficientFunds
                  ? 'bg-slate-300 cursor-not-allowed'
                  : 'bg-indigo-600 hover:bg-indigo-700 hover:shadow-md hover:-translate-y-0.5'
                  }`}
              >
                Confirm Execution <ArrowRight className="w-4 h-4" />
              </button>
            )}

            {executionComplete && (
              <button
                onClick={onClose}
                className="flex-1 py-3 px-4 bg-slate-900 text-white rounded-xl font-bold hover:bg-slate-800 transition-colors"
              >
                Done
              </button>
            )}

            {!isExecuting && executionQueue.some(i => i.status === 'failed') && (
              <button
                onClick={retryExecution}
                className="flex-1 py-3 px-4 bg-indigo-600 text-white rounded-xl font-bold hover:bg-indigo-700 transition-colors flex items-center justify-center gap-2"
              >
                <RefreshCw className="w-4 h-4" /> Retry Failed
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default StrategyExecutionModal;
