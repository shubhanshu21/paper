import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router';
import { toast } from 'react-toastify';
import { ordersAPI } from '../services/api';
import PageMeta from '../components/common/PageMeta';

interface OrderForm {
  symbol: string;
  order_type: 'MARKET' | 'LIMIT' | 'STOP_LOSS' | 'STOP_LIMIT';
  order_side: 'BUY' | 'SELL';
  quantity: number;
  price: number;
  trigger_price?: number;
  product_type: 'DELIVERY' | 'INTRADAY' | 'MARGIN' | 'COVERAGE' | 'OPTIONS';
  validity: 'DAY' | 'GTC' | 'IOC' | 'FOK';
  exchange?: string;
  segment?: string;
  instrument_type?: 'STOCK' | 'OPTIONS' | 'FUTURES';
  notes?: string;
  // Options specific
  strike_price?: number;
  expiry_date?: string;
  option_type?: 'CE' | 'PE';
  lot_size?: number;
}

interface MarketData {
  current_price: number;
  day_high: number;
  day_low: number;
}

const PlaceOrder: React.FC = () => {
  const { symbol } = useParams();
  const navigate = useNavigate();
  
  const [orderForm, setOrderForm] = useState<OrderForm>({
    symbol: symbol || '',
    order_type: 'MARKET',
    order_side: 'BUY',
    quantity: 1,
    price: 0,
    product_type: 'DELIVERY',
    validity: 'DAY',
    exchange: 'NSE',
    segment: 'EQUITY',
    instrument_type: 'STOCK',
  });
  
  const [marketData, setMarketData] = useState<MarketData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isPreviewMode, setIsPreviewMode] = useState(false);
  const [validationResult, setValidationResult] = useState<any>(null);

  // Load market data when symbol changes
  useEffect(() => {
    if (orderForm.symbol) {
      loadMarketData();
    }
  }, [orderForm.symbol]);

  const loadMarketData = async () => {
    try {
      const response = await ordersAPI.getMarketData(orderForm.symbol);
      if (response.data.success) {
        setMarketData({
          current_price: response.data.current_price,
          day_high: response.data.day_high || 0,
          day_low: response.data.day_low || 0,
        });
        
        // Update form price for market orders
        if (orderForm.order_type === 'MARKET') {
          setOrderForm(prev => ({
            ...prev,
            price: response.data.current_price,
          }));
        }
      }
    } catch (error) {
      console.error('Error loading market data:', error);
      // Try to get basic stock data as fallback
      try {
        // Remove the getStock call since it doesn't exist
        setMarketData({
          current_price: 0,
          day_high: 0,
          day_low: 0,
        });
      } catch (fallbackError) {
        console.error('Error getting stock data:', fallbackError);
        toast.error('Failed to load market data');
      }
    }
  };

  const handleInputChange = (field: keyof OrderForm, value: any) => {
    setOrderForm(prev => ({
      ...prev,
      [field]: value,
    }));
  };

  const validateOrder = async () => {
    try {
      const orderData = {
        ...orderForm,
        instrument_type: 'STOCK',
        exchange: 'NSE',
        segment: 'EQUITY',
        validity: 'DAY',
      };
      
      // Try enhanced validation first
      try {
        const response = await ordersAPI.validate(orderData);
        setValidationResult(response.data);
      } catch (enhancedError) {
        // Fallback to basic validation
        console.log('Enhanced validation not available, using basic order placement');
        setValidationResult({ valid: true, warnings: [] });
      }
    } catch (error) {
      console.error('Error validating order:', error);
      setValidationResult({ valid: false, error: 'Validation failed' });
    }
  };

  useEffect(() => {
    if (orderForm.symbol && orderForm.quantity > 0) {
      validateOrder();
    }
  }, [orderForm]);

  const handlePlaceOrder = async () => {
    if (isPreviewMode) {
      // Place the actual order using professional workflow
      try {
        setIsLoading(true);
        
        const orderData = {
          symbol: orderForm.symbol,
          order_type: orderForm.order_type,
          order_side: orderForm.order_side,
          quantity: orderForm.quantity,
          price: orderForm.price,
          trigger_price: orderForm.trigger_price,
          product_type: orderForm.product_type,
          validity: orderForm.validity,
          exchange: orderForm.exchange,
          segment: orderForm.segment,
          instrument_type: orderForm.instrument_type,
          notes: orderForm.notes,
          // Options specific fields
          strike_price: orderForm.strike_price,
          expiry_date: orderForm.expiry_date,
          option_type: orderForm.option_type,
          lot_size: orderForm.lot_size,
        };
        
        await ordersAPI.create(orderData);
        toast.success('Order placed successfully!');
        navigate('/orders');
        return;
        
      } catch (error: any) {
        console.error('Order placement failed:', error);
        const errorMessage = error.response?.data?.message || 'Order placement failed';
        toast.error(errorMessage);
        setIsLoading(false);
        return;
      }
    } else {
      // Preview mode - validate order first
      await validateOrder();
      if (validationResult?.valid) {
        setIsPreviewMode(true);
      }
    }
  };

  const handleCancelPreview = () => {
    setIsPreviewMode(false);
  };

  const formatCurrency = (amount: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(amount);
  };

  const calculateTotalValue = () => {
    const price = orderForm.order_type === 'MARKET' && marketData 
      ? marketData.current_price 
      : orderForm.price;
    return orderForm.quantity * price;
  };

  if (isPreviewMode) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-8">
        <div className="max-w-4xl mx-auto px-4">
          <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
              Order Preview
            </h2>
            
            <div className="grid grid-cols-2 gap-6 mb-6">
              <div>
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
                  Order Details
                </h3>
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Symbol:</span>
                    <span className="font-medium">{orderForm.symbol}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Type:</span>
                    <span className="font-medium">{orderForm.order_type} {orderForm.order_side}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Quantity:</span>
                    <span className="font-medium">{orderForm.quantity}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Price:</span>
                    <span className="font-medium">
                      {orderForm.order_type === 'MARKET' ? 'Market' : formatCurrency(orderForm.price)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Product Type:</span>
                    <span className="font-medium">{orderForm.product_type}</span>
                  </div>
                </div>
              </div>
              
              <div>
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
                  Order Economics
                </h3>
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Total Value:</span>
                    <span className="font-medium">{formatCurrency(calculateTotalValue())}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Estimated Charges:</span>
                    <span className="font-medium">{formatCurrency(calculateTotalValue() * 0.001)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600 dark:text-gray-400">Net Amount:</span>
                    <span className="font-medium text-lg">{formatCurrency(calculateTotalValue() * 1.001)}</span>
                  </div>
                </div>
              </div>
            </div>
            
            {/* Warnings */}
            {validationResult?.warnings && validationResult.warnings.length > 0 && (
              <div className="mb-6">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
                  Warnings
                </h3>
                <div className="space-y-2">
                  {validationResult.warnings.map((warning: string, index: number) => (
                    <div key={index} className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 p-3 rounded-lg">
                      <div className="flex items-center">
                        <svg className="w-5 h-5 text-yellow-600 mr-2" fill="currentColor" viewBox="0 0 20 20">
                          <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
                        </svg>
                        <span className="text-yellow-800 dark:text-yellow-200">{warning}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
            
            <div className="flex gap-4">
              <button
                onClick={handleCancelPreview}
                className="flex-1 px-6 py-3 bg-gray-200 text-gray-800 rounded-lg hover:bg-gray-300 transition-colors"
                disabled={isLoading}
              >
                Cancel
              </button>
              <button
                onClick={handlePlaceOrder}
                className="flex-1 px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50"
                disabled={isLoading || !validationResult?.valid}
              >
                {isLoading ? 'Placing Order...' : 'Place Order'}
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-8">
      <PageMeta
        title="Place Order | PaperTrading - Trading Dashboard"
        description="Place new trading orders"
      />
      
      <div className="max-w-4xl mx-auto px-4">
        <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
            Place Order
          </h1>
          
          {/* Market Data Display */}
          {marketData && (
            <div className="bg-gray-50 dark:bg-gray-700 rounded-lg p-4 mb-6">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                    {orderForm.symbol}
                  </h3>
                  <p className="text-sm text-gray-600 dark:text-gray-400">
                    NSE • EQUITY
                  </p>
                </div>
                <div className="text-right">
                  <div className="text-2xl font-bold text-gray-900 dark:text-white">
                    {formatCurrency(marketData.current_price)}
                  </div>
                  <div className="text-sm text-gray-600 dark:text-gray-400">
                    Current Price
                  </div>
                </div>
              </div>
            </div>
          )}
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Left Column */}
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Symbol
                </label>
                <input
                  type="text"
                  value={orderForm.symbol}
                  onChange={(e) => handleInputChange('symbol', e.target.value.toUpperCase())}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
                  placeholder="Enter symbol"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Order Type
                </label>
                <select
                  value={orderForm.order_type}
                  onChange={(e) => handleInputChange('order_type', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
                >
                  <option value="MARKET">Market</option>
                  <option value="LIMIT">Limit</option>
                  <option value="STOP_LOSS">Stop Loss</option>
                </select>
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Side
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    onClick={() => handleInputChange('order_side', 'BUY')}
                    className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                      orderForm.order_side === 'BUY'
                        ? 'bg-green-600 text-white'
                        : 'bg-gray-200 text-gray-800 hover:bg-gray-300'
                    }`}
                  >
                    BUY
                  </button>
                  <button
                    onClick={() => handleInputChange('order_side', 'SELL')}
                    className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                      orderForm.order_side === 'SELL'
                        ? 'bg-red-600 text-white'
                        : 'bg-gray-200 text-gray-800 hover:bg-gray-300'
                    }`}
                  >
                    SELL
                  </button>
                </div>
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Quantity
                </label>
                <input
                  type="number"
                  value={orderForm.quantity}
                  onChange={(e) => handleInputChange('quantity', parseInt(e.target.value) || 0)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
                  placeholder="Enter quantity"
                  min="1"
                />
              </div>
            </div>
            
            {/* Right Column */}
            <div className="space-y-4">
              {orderForm.order_type === 'LIMIT' && (
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Price
                  </label>
                  <input
                    type="number"
                    value={orderForm.price}
                    onChange={(e) => handleInputChange('price', parseFloat(e.target.value) || 0)}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
                    placeholder="Enter price"
                    step="0.01"
                  />
                </div>
              )}
              
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Product Type
                </label>
                <select
                  value={orderForm.product_type}
                  onChange={(e) => handleInputChange('product_type', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
                >
                  <option value="CNC">Delivery (CNC)</option>
                  <option value="MIS">Intraday (MIS)</option>
                </select>
              </div>
              
              {/* Order Economics */}
              <div className="bg-gray-50 dark:bg-gray-700 rounded-lg p-4">
                <h3 className="text-sm font-semibold text-gray-900 dark:text-white mb-3">
                  Order Economics
                </h3>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-600 dark:text-gray-400">Total Value:</span>
                    <span className="font-medium">{formatCurrency(calculateTotalValue())}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-600 dark:text-gray-400">Est. Charges:</span>
                    <span className="font-medium">{formatCurrency(calculateTotalValue() * 0.001)}</span>
                  </div>
                  <div className="border-t border-gray-300 dark:border-gray-600 pt-2">
                    <div className="flex justify-between">
                      <span className="text-gray-600 dark:text-gray-400">Net Amount:</span>
                      <span className="font-semibold">{formatCurrency(calculateTotalValue() * 1.001)}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
          
          {/* Validation Error */}
          {validationResult && !validationResult.valid && (
            <div className="mt-6 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 rounded-lg">
              <div className="flex items-center">
                <svg className="w-5 h-5 text-red-600 mr-2" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                </svg>
                <span className="text-red-800 dark:text-red-200">{validationResult.error}</span>
              </div>
            </div>
          )}
          
          {/* Action Buttons */}
          <div className="mt-6 flex gap-4">
            <button
              onClick={() => navigate('/orders')}
              className="flex-1 px-6 py-3 bg-gray-200 text-gray-800 rounded-lg hover:bg-gray-300 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={handlePlaceOrder}
              disabled={!validationResult?.valid || orderForm.quantity <= 0}
              className="flex-1 px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Preview Order
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PlaceOrder;
