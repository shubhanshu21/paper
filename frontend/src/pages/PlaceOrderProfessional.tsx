import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router';
import { toast } from 'react-toastify';
import { ordersAPI } from '../services/api';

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
  bid_price?: number;
  ask_price?: number;
  volume?: number;
  change?: number;
  change_percent?: number;
}

interface MarketDepth {
  bids: Array<{ price: number; quantity: number }>;
  asks: Array<{ price: number; quantity: number }>;
}

const PlaceOrderProfessional: React.FC = () => {
  const { symbol } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  
  const [isModalOpen, setIsModalOpen] = useState(true); // Auto-open when routed to this page
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showMarketDepth, setShowMarketDepth] = useState(false);
  const [isAmountMode, setIsAmountMode] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isPreviewMode, setIsPreviewMode] = useState(false);
  const [availableMargin, setAvailableMargin] = useState(0);
  
  const [orderForm, setOrderForm] = useState<OrderForm>({
    symbol: '', // Will be set after fetching instrument details
    order_type: 'MARKET',
    order_side: (searchParams.get('side') as 'BUY' | 'SELL') || 'BUY',
    quantity: 1,
    price: 0,
    product_type: 'DELIVERY',
    validity: 'DAY',
    exchange: 'NSE',
    segment: 'EQUITY',
    instrument_type: 'STOCK',
  });
  
  const [marketData, setMarketData] = useState<MarketData | null>(null);
  const [marketDepth, setMarketDepth] = useState<MarketDepth | null>(null);

  // Fetch instrument details to get underlying_symbol
  useEffect(() => {
    const fetchInstrumentDetails = async () => {
      if (!symbol) return;
      
      try {
        // Import instrumentsAPI
        const { instrumentsAPI } = await import('../services/api');
        
        // First try to get by symbol (if it's already a symbol)
        let response = await instrumentsAPI.getBySymbol(symbol);
        
        // If not found, try searching by company name
        if (!response.data) {
          response = await instrumentsAPI.publicSearch(symbol, 1);
          if (response.data && response.data.length > 0) {
            response.data = response.data[0]; // Take first result
          }
        }
        
        if (response.data && response.data.underlying_symbol) {
          // Set the underlying_symbol for trading
          setOrderForm(prev => ({
            ...prev,
            symbol: response.data.underlying_symbol
          }));
        } else {
          console.error('No underlying_symbol found for instrument:', symbol);
          toast.error('Trading symbol not available for this instrument');
          handleCloseModal();
        }
      } catch (error) {
        console.error('Error fetching instrument details:', error);
        toast.error('Failed to load instrument details');
        handleCloseModal();
      }
    };

    fetchInstrumentDetails();
  }, [symbol]);

  // Load market data when symbol changes
  useEffect(() => {
    if (orderForm.symbol) {
      loadMarketData();
      loadMarketDepth();
      loadAvailableMargin();
    }
  }, [orderForm.symbol]);

  const loadMarketData = async () => {
    try {
      const response = await ordersAPI.getMarketData(orderForm.symbol, orderForm.exchange);
      if (response.data && response.data.market_data) {
        const data = response.data.market_data;
        setMarketData({
          current_price: data.lastPrice || data.ltp || 0,
          day_high: data.dayHigh || 0,
          day_low: data.dayLow || 0,
          bid_price: data.bidPrice,
          ask_price: data.askPrice,
          volume: data.volume,
          change: data.change,
          change_percent: data.changePercent,
        });
        
        // Update price based on order type
        const currentPrice = data.lastPrice || data.ltp || 0;
        if (currentPrice > 0) {
          setOrderForm(prev => ({
            ...prev,
            // For MARKET orders, store current price for reference/display
            price: prev.order_type === 'MARKET' ? currentPrice : 
                   (prev.order_type === 'LIMIT' && prev.price === 0) ? currentPrice : 
                   prev.price
          }));
        }
      }
    } catch (error) {
      console.error('Failed to load market data:', error);
    }
  };

  const loadMarketDepth = async () => {
    try {
      // Simulated market depth - in real app, fetch from API
      if (marketData?.current_price) {
        const basePrice = marketData.current_price;
        setMarketDepth({
          bids: [
            { price: basePrice - 0.05, quantity: 100 },
            { price: basePrice - 0.10, quantity: 200 },
            { price: basePrice - 0.15, quantity: 150 },
            { price: basePrice - 0.20, quantity: 300 },
            { price: basePrice - 0.25, quantity: 250 },
          ],
          asks: [
            { price: basePrice + 0.05, quantity: 120 },
            { price: basePrice + 0.10, quantity: 180 },
            { price: basePrice + 0.15, quantity: 200 },
            { price: basePrice + 0.20, quantity: 160 },
            { price: basePrice + 0.25, quantity: 220 },
          ],
        });
      }
    } catch (error) {
      console.error('Failed to load market depth:', error);
    }
  };

  const loadAvailableMargin = async () => {
    try {
      // Simulated available margin - in real app, fetch from account API
      setAvailableMargin(100000); // ₹1,00,000
    } catch (error) {
      console.error('Failed to load available margin:', error);
    }
  };

  const handleInputChange = (field: keyof OrderForm, value: any) => {
    setOrderForm(prev => ({
      ...prev,
      [field]: value
    }));
  };

  const calculateQuantityFromAmount = (amount: number) => {
    if (!marketData?.current_price) return 1;
    return Math.floor(amount / marketData.current_price);
  };

  const calculateAmountFromQuantity = (quantity: number) => {
    if (!marketData?.current_price) return 0;
    return quantity * marketData.current_price;
  };

  const validateOrder = async () => {
    try {
      setIsLoading(true);
      
      // Basic client-side validation first
      if (!orderForm.symbol) {
        toast.error('Symbol is required');
        return;
      }
      
      if (!orderForm.quantity || orderForm.quantity <= 0) {
        toast.error('Quantity must be greater than 0');
        return;
      }
      
      if (orderForm.order_type !== 'MARKET' && (!orderForm.price || orderForm.price <= 0)) {
        toast.error('Price must be greater than 0 for non-market orders');
        return;
      }
      
      if (orderForm.order_type === 'STOP_LOSS' || orderForm.order_type === 'STOP_LIMIT') {
        if (!orderForm.trigger_price || orderForm.trigger_price <= 0) {
          toast.error('Trigger price must be greater than 0 for stop orders');
          return;
        }
      }
      
      // Professional server-side validation
      const validationData = {
        ...orderForm,
        price: orderForm.order_type === 'MARKET' ? undefined : orderForm.price
      };
      const response = await ordersAPI.validate(validationData);
      
      if (response.data?.valid) {
        // Handle professional validation response
        const { warnings, recommendations, risk_level } = response.data;
        
        // Show success message
        toast.success('Order validated successfully!');
        
        // Show warnings if any
        if (warnings && warnings.length > 0) {
          const warningMessage = warnings.join(' | ');
          toast.warning(`Warnings: ${warningMessage}`, {
            autoClose: 8000, // Keep warnings visible longer
            position: 'top-center'
          });
        }
        
        // Show recommendations if any
        if (recommendations && recommendations.length > 0) {
          setTimeout(() => {
            toast.info(`Recommendations: ${recommendations.join(' | ')}`, {
              autoClose: 10000,
              position: 'top-center'
            });
          }, 1000);
        }
        
        // Show risk level
        if (risk_level === 'MEDIUM') {
          setTimeout(() => {
            toast.info('Order risk level: MEDIUM - Review before proceeding', {
              autoClose: 6000,
              position: 'top-center'
            });
          }, 2000);
        }
        
        setIsPreviewMode(true);
      } else {
        // Handle validation failure
        const errors = response.data?.errors || [];
        const warnings = response.data?.warnings || [];
        
        // Show errors
        if (errors.length > 0) {
          const errorMessage = errors.join(' | ');
          toast.error(`Validation failed: ${errorMessage}`, {
            autoClose: 8000,
            position: 'top-center'
          });
        }
        
        // Show warnings even on failure
        if (warnings && warnings.length > 0) {
          const warningMessage = warnings.join(' | ');
          toast.warning(`Warnings: ${warningMessage}`, {
            autoClose: 8000,
            position: 'top-center'
          });
        }
      }
    } catch (error: any) {
      console.error('Error validating order:', error);
      const errorMessage = error.response?.data?.message || error.response?.data?.error || 'Validation failed';
      toast.error(errorMessage);
    } finally {
      setIsLoading(false);
    }
  };

  const handleCloseModal = () => {
    setIsModalOpen(false);
    setIsPreviewMode(false);
    setShowAdvanced(false);
    // Navigate back if we came from another page with a symbol
    if (symbol) {
      navigate(-1); // Go back to previous page
    }
    // If no symbol, stay on the page (just close modal)
  };

  const handleCancelOrder = () => {
    handleCloseModal();
  };

  const handleBackToEdit = () => {
    setIsPreviewMode(false);
  };

  const handlePlaceOrder = async () => {
    if (isPreviewMode) {
      // Place the actual order
      try {
        setIsLoading(true);
        
        const orderData = {
          symbol: orderForm.symbol,
          order_type: orderForm.order_type,
          order_side: orderForm.order_side,
          quantity: orderForm.quantity,
          price: orderForm.order_type === 'MARKET' ? undefined : orderForm.price,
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
        handleCloseModal();
        navigate('/orders');
        
      } catch (error: any) {
        console.error('Order placement failed:', error);
        const errorMessage = error.response?.data?.message || 'Order placement failed';
        toast.error(errorMessage);
        setIsLoading(false);
        return;
      }
    } else {
      // First-time click - validate order and show preview
      await validateOrder();
    }
  };

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
    }).format(value);
  };

  const formatNumber = (value: number) => {
    return new Intl.NumberFormat('en-IN').format(value);
  };

  const calculateTotalValue = () => {
    const price = orderForm.order_type === 'MARKET' && marketData 
      ? marketData.current_price 
      : orderForm.price;
    return orderForm.quantity * price;
  };

  const handleMarketDepthClick = (price: number, type: 'bid' | 'ask') => {
    if (type === 'bid' && orderForm.order_side === 'SELL') {
      setOrderForm(prev => ({ ...prev, price }));
    } else if (type === 'ask' && orderForm.order_side === 'BUY') {
      setOrderForm(prev => ({ ...prev, price }));
    }
  };

  const handleQuantityChange = (delta: number) => {
    const newQuantity = Math.max(1, orderForm.quantity + delta);
    setOrderForm(prev => ({ ...prev, quantity: newQuantity }));
  };

  const handlePriceChange = (delta: number) => {
    const newPrice = Math.max(0.01, orderForm.price + delta);
    setOrderForm(prev => ({ ...prev, price: newPrice }));
  };

  const handleAmountChange = (amount: number) => {
    const quantity = calculateQuantityFromAmount(amount);
    setOrderForm(prev => ({ ...prev, quantity }));
  };

  const getRequiredMargin = () => {
    const totalValue = calculateTotalValue();
    const marginMultiplier = orderForm.product_type === 'INTRADAY' ? 0.2 : 1.0;
    return totalValue * marginMultiplier;
  };

  if (!isModalOpen) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center">
        <div className="text-center">
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-4">
            Professional Order Placement
          </h1>
          <p className="text-gray-600 dark:text-gray-400 mb-6">
            Navigate to an instrument details page to place orders, or click below to open the order window directly.
          </p>
          <button
            onClick={() => setIsModalOpen(true)}
            className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium"
          >
            Open Order Window
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-2 sm:p-4">
      <div className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl w-full max-w-4xl max-h-[95vh] sm:max-h-[90vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="border-b border-gray-200 dark:border-gray-700 px-4 sm:px-6 py-4 flex-shrink-0">
          <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center space-y-2 sm:space-y-0">
            <div>
              <h2 className="text-lg sm:text-xl font-semibold text-gray-900 dark:text-white">
                Place Order
              </h2>
              <p className="text-xs sm:text-sm text-gray-500 dark:text-gray-400 mt-1">
                {orderForm.symbol} • {marketData && formatCurrency(marketData.current_price)}
                {marketData?.change && (
                  <span className={`ml-2 ${marketData.change >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                    {marketData.change >= 0 ? '+' : ''}{marketData.change.toFixed(2)} ({marketData.change_percent?.toFixed(2)}%)
                  </span>
                )}
              </p>
            </div>
            <div className="flex items-center justify-between sm:justify-end space-x-2 sm:space-x-4">
              <div className="text-right">
                <p className="text-xs sm:text-sm text-gray-500 dark:text-gray-400">Available Margin</p>
                <p className="text-sm sm:text-lg font-semibold text-gray-900 dark:text-white">
                  {formatCurrency(availableMargin)}
                </p>
              </div>
              <button
                onClick={handleCloseModal}
                className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
              >
                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto">
          <div className="flex flex-col lg:flex-row min-h-0">
            {/* Left Panel - Order Form */}
            <div className="flex-1 p-4 lg:p-6">
              {/* Buy/Sell Toggle */}
            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Order Type
              </label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={() => handleInputChange('order_side', 'BUY')}
                  className={`px-4 py-3 rounded-lg font-medium transition-colors ${
                    orderForm.order_side === 'BUY'
                      ? 'bg-green-600 text-white'
                      : 'bg-gray-200 text-gray-800 hover:bg-gray-300 dark:bg-gray-700 dark:text-gray-300'
                  }`}
                >
                  BUY
                </button>
                <button
                  onClick={() => handleInputChange('order_side', 'SELL')}
                  className={`px-4 py-3 rounded-lg font-medium transition-colors ${
                    orderForm.order_side === 'SELL'
                      ? 'bg-red-600 text-white'
                      : 'bg-gray-200 text-gray-800 hover:bg-gray-300 dark:bg-gray-700 dark:text-gray-300'
                  }`}
                >
                  SELL
                </button>
              </div>
            </div>

            {/* Quantity/Amount Toggle */}
            <div className="mb-6">
              <div className="flex justify-between items-center mb-2">
                <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  {isAmountMode ? 'Amount' : 'Quantity'}
                </label>
                <button
                  onClick={() => setIsAmountMode(!isAmountMode)}
                  className="text-xs text-blue-600 hover:text-blue-700 dark:text-blue-400"
                >
                  Switch to {isAmountMode ? 'Quantity' : 'Amount'}
                </button>
              </div>
              
              {isAmountMode ? (
                <div className="flex items-center space-x-2">
                  <input
                    type="number"
                    value={calculateAmountFromQuantity(orderForm.quantity)}
                    onChange={(e) => handleAmountChange(parseFloat(e.target.value) || 0)}
                    className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                    placeholder="Enter amount"
                  />
                  <div className="flex flex-col">
                    <button
                      onClick={() => handleQuantityChange(1)}
                      className="px-2 py-1 bg-gray-200 hover:bg-gray-300 dark:bg-gray-600 dark:hover:bg-gray-500 text-gray-700 dark:text-gray-300"
                    >
                      +
                    </button>
                    <button
                      onClick={() => handleQuantityChange(-1)}
                      className="px-2 py-1 bg-gray-200 hover:bg-gray-300 dark:bg-gray-600 dark:hover:bg-gray-500 text-gray-700 dark:text-gray-300"
                    >
                      -
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex items-center space-x-2">
                  <input
                    type="number"
                    value={orderForm.quantity}
                    onChange={(e) => handleInputChange('quantity', parseInt(e.target.value) || 1)}
                    className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                    placeholder="Enter quantity"
                  />
                  <div className="flex flex-col">
                    <button
                      onClick={() => handleQuantityChange(1)}
                      className="px-2 py-1 bg-gray-200 hover:bg-gray-300 dark:bg-gray-600 dark:hover:bg-gray-500 text-gray-700 dark:text-gray-300"
                    >
                      +
                    </button>
                    <button
                      onClick={() => handleQuantityChange(-1)}
                      className="px-2 py-1 bg-gray-200 hover:bg-gray-300 dark:bg-gray-600 dark:hover:bg-gray-500 text-gray-700 dark:text-gray-300"
                    >
                      -
                    </button>
                  </div>
                </div>
              )}
              
              <div className="mt-1 text-xs text-gray-500 dark:text-gray-400">
                {isAmountMode 
                  ? `Quantity: ${orderForm.quantity}` 
                  : `Amount: ${formatCurrency(calculateAmountFromQuantity(orderForm.quantity))}`
                }
              </div>
            </div>

            {/* Order Type */}
            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Order Type
              </label>
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => {
                    const newType = orderForm.order_type === 'MARKET' ? 'LIMIT' : 'MARKET';
                    handleInputChange('order_type', newType);
                    if (newType === 'LIMIT' && marketData) {
                      handleInputChange('price', marketData.current_price);
                    }
                  }}
                  className="relative inline-flex h-6 w-11 items-center rounded-full bg-gray-200 dark:bg-gray-600 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                >
                  <span
                    className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                      orderForm.order_type === 'LIMIT' ? 'translate-x-6' : 'translate-x-1'
                    }`}
                  />
                </button>
                <span className="text-sm text-gray-700 dark:text-gray-300">
                  {orderForm.order_type === 'MARKET' ? 'Market' : 'Limit'}
                </span>
              </div>
            </div>

            {/* Price (for Limit Orders) */}
            {orderForm.order_type === 'LIMIT' && (
              <div className="mb-6">
                <div className="flex justify-between items-center mb-2">
                  <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Price
                  </label>
                  <button
                    onClick={() => setShowMarketDepth(!showMarketDepth)}
                    className="text-xs text-blue-600 hover:text-blue-700 dark:text-blue-400 flex items-center"
                  >
                    <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                    Market Depth
                  </button>
                </div>
                
                <div className="flex items-center space-x-2">
                  <input
                    type="number"
                    value={orderForm.price}
                    onChange={(e) => handleInputChange('price', parseFloat(e.target.value) || 0)}
                    className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                    placeholder="Enter price"
                    step="0.01"
                  />
                  <div className="flex flex-col">
                    <button
                      onClick={() => handlePriceChange(0.01)}
                      className="px-2 py-1 bg-gray-200 hover:bg-gray-300 dark:bg-gray-600 dark:hover:bg-gray-500 text-gray-700 dark:text-gray-300"
                    >
                      +
                    </button>
                    <button
                      onClick={() => handlePriceChange(-0.01)}
                      className="px-2 py-1 bg-gray-200 hover:bg-gray-300 dark:bg-gray-600 dark:hover:bg-gray-500 text-gray-700 dark:text-gray-300"
                    >
                      -
                    </button>
                  </div>
                </div>

                {/* Market Depth */}
                {showMarketDepth && marketDepth && (
                  <div className="mt-2 p-3 bg-gray-50 dark:bg-gray-700 rounded-lg">
                    <div className="grid grid-cols-2 gap-4 text-xs">
                      <div>
                        <p className="font-medium text-gray-700 dark:text-gray-300 mb-1">Bids</p>
                        {marketDepth.bids.map((bid, index) => (
                          <div key={index} className="flex justify-between py-1">
                            <span 
                              className="text-blue-600 hover:text-blue-700 cursor-pointer"
                              onClick={() => handleMarketDepthClick(bid.price, 'bid')}
                            >
                              {formatCurrency(bid.price)}
                            </span>
                            <span className="text-gray-600 dark:text-gray-400">
                              {formatNumber(bid.quantity)}
                            </span>
                          </div>
                        ))}
                      </div>
                      <div>
                        <p className="font-medium text-gray-700 dark:text-gray-300 mb-1">Asks</p>
                        {marketDepth.asks.map((ask, index) => (
                          <div key={index} className="flex justify-between py-1">
                            <span 
                              className="text-red-600 hover:text-red-700 cursor-pointer"
                              onClick={() => handleMarketDepthClick(ask.price, 'ask')}
                            >
                              {formatCurrency(ask.price)}
                            </span>
                            <span className="text-gray-600 dark:text-gray-400">
                              {formatNumber(ask.quantity)}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Product Type */}
            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Product Type
              </label>
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => handleInputChange('product_type', 'INTRADAY')}
                  className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                    orderForm.product_type === 'INTRADAY'
                      ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400'
                      : 'bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-700 dark:text-gray-400'
                  }`}
                >
                  Intraday
                </button>
                <button
                  onClick={() => handleInputChange('product_type', 'DELIVERY')}
                  className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                    orderForm.product_type === 'DELIVERY'
                      ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400'
                      : 'bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-700 dark:text-gray-400'
                  }`}
                >
                  Delivery
                </button>
              </div>
            </div>

            {/* Advanced Options */}
            <div className="mb-6">
              <button
                onClick={() => setShowAdvanced(!showAdvanced)}
                className="text-sm text-blue-600 hover:text-blue-700 dark:text-blue-400 flex items-center"
              >
                <svg className={`w-4 h-4 mr-1 transform transition-transform ${showAdvanced ? 'rotate-90' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                </svg>
                Advanced Options
              </button>
              
              {showAdvanced && (
                <div className="mt-4 p-4 bg-gray-50 dark:bg-gray-700 rounded-lg space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Validity
                    </label>
                    <select
                      value={orderForm.validity}
                      onChange={(e) => handleInputChange('validity', e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-600 dark:border-gray-500 dark:text-white"
                    >
                      <option value="DAY">Day</option>
                      <option value="GTC">Good Till Cancelled</option>
                      <option value="IOC">Immediate or Cancel</option>
                      <option value="FOK">Fill or Kill</option>
                    </select>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Exchange
                    </label>
                    <select
                      value={orderForm.exchange}
                      onChange={(e) => handleInputChange('exchange', e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-600 dark:border-gray-500 dark:text-white"
                    >
                      <option value="NSE">NSE</option>
                      <option value="BSE">BSE</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Notes (Optional)
                    </label>
                    <textarea
                      value={orderForm.notes || ''}
                      onChange={(e) => handleInputChange('notes', e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-600 dark:border-gray-500 dark:text-white"
                      rows={2}
                      placeholder="Add any notes for this order"
                    />
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Right Panel - Order Summary */}
          <div className="w-full lg:w-80 bg-gray-50 dark:bg-gray-900 p-4 lg:p-6 border-t lg:border-t-0 lg:border-l border-gray-200 dark:border-gray-700">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
              Order Summary
            </h3>
            
            <div className="space-y-3">
              <div className="flex justify-between">
                <span className="text-sm text-gray-600 dark:text-gray-400">Symbol</span>
                <span className="text-sm font-medium text-gray-900 dark:text-white">
                  {orderForm.symbol}
                </span>
              </div>
              
              <div className="flex justify-between">
                <span className="text-sm text-gray-600 dark:text-gray-400">Side</span>
                <span className={`text-sm font-medium ${
                  orderForm.order_side === 'BUY' ? 'text-green-600' : 'text-red-600'
                }`}>
                  {orderForm.order_side}
                </span>
              </div>
              
              <div className="flex justify-between">
                <span className="text-sm text-gray-600 dark:text-gray-400">Type</span>
                <span className="text-sm font-medium text-gray-900 dark:text-white">
                  {orderForm.order_type}
                </span>
              </div>
              
              <div className="flex justify-between">
                <span className="text-sm text-gray-600 dark:text-gray-400">Quantity</span>
                <span className="text-sm font-medium text-gray-900 dark:text-white">
                  {formatNumber(orderForm.quantity)}
                </span>
              </div>
              
              <div className="flex justify-between">
                <span className="text-sm text-gray-600 dark:text-gray-400">Price</span>
                <span className="text-sm font-medium text-gray-900 dark:text-white">
                  {orderForm.order_type === 'MARKET' ? 'Market' : formatCurrency(orderForm.price)}
                </span>
              </div>
              
              <div className="flex justify-between">
                <span className="text-sm text-gray-600 dark:text-gray-400">Product</span>
                <span className="text-sm font-medium text-gray-900 dark:text-white">
                  {orderForm.product_type}
                </span>
              </div>
              
              <div className="border-t border-gray-200 dark:border-gray-600 pt-3">
                <div className="flex justify-between">
                  <span className="text-sm text-gray-600 dark:text-gray-400">Total Value</span>
                  <span className="text-lg font-semibold text-gray-900 dark:text-white">
                    {formatCurrency(calculateTotalValue())}
                  </span>
                </div>
              </div>
              
              <div className="flex justify-between">
                <span className="text-sm text-gray-600 dark:text-gray-400">Required Margin</span>
                <span className="text-sm font-medium text-gray-900 dark:text-white">
                  {formatCurrency(getRequiredMargin())}
                </span>
              </div>
              
              {getRequiredMargin() > availableMargin && (
                <div className="p-2 bg-red-50 dark:bg-red-900/20 rounded-lg">
                  <p className="text-xs text-red-600 dark:text-red-400">
                    Insufficient margin. Required: {formatCurrency(getRequiredMargin())}, Available: {formatCurrency(availableMargin)}
                  </p>
                </div>
              )}
              
              {marketData && (
                <div className="p-3 bg-blue-50 dark:bg-blue-900/20 rounded-lg">
                  <p className="text-xs text-blue-600 dark:text-blue-400 mb-1">
                    Market Information
                  </p>
                  <div className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-blue-600 dark:text-blue-400">Day High</span>
                      <span className="text-blue-600 dark:text-blue-400 font-medium">
                        {formatCurrency(marketData.day_high)}
                      </span>
                    </div>
                    <div className="flex justify-between text-xs">
                      <span className="text-blue-600 dark:text-blue-400">Day Low</span>
                      <span className="text-blue-600 dark:text-blue-400 font-medium">
                        {formatCurrency(marketData.day_low)}
                      </span>
                    </div>
                    {marketData.volume && (
                      <div className="flex justify-between text-xs">
                        <span className="text-blue-600 dark:text-blue-400">Volume</span>
                        <span className="text-blue-600 dark:text-blue-400 font-medium">
                          {formatNumber(marketData.volume)}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
        </div>

        {/* Footer */}
        <div className="border-t border-gray-200 dark:border-gray-700 px-4 sm:px-6 py-4 flex-shrink-0">
          <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center space-y-3 sm:space-y-0">
            <div className="flex space-x-4">
              <button
                onClick={handleCancelOrder}
                className="px-4 py-2 text-gray-600 hover:text-gray-800 dark:text-gray-400 dark:hover:text-gray-200 font-medium"
              >
                Cancel
              </button>
              
              {!isPreviewMode && (
                <button
                  onClick={validateOrder}
                  className="px-4 py-2 text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300 font-medium"
                >
                  Validate Order
                </button>
              )}
            </div>
            <div className="flex space-x-4">
              <button
                onClick={handlePlaceOrder}
                disabled={isLoading || getRequiredMargin() > availableMargin}
                className={`px-6 py-2 rounded-lg font-medium transition-colors ${
                  orderForm.order_side === 'BUY'
                    ? 'bg-green-600 hover:bg-green-700 disabled:bg-gray-400'
                    : 'bg-red-600 hover:bg-red-700 disabled:bg-gray-400'
                } text-white disabled:cursor-not-allowed`}
              >
                {isLoading ? 'Processing...' : isPreviewMode ? `Place ${orderForm.order_side} Order` : 'Preview Order'}
              </button>
            </div>
          </div>
        </div>

        {/* Preview Modal */}
        {isPreviewMode && (
          <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center z-10">
            <div className="bg-white dark:bg-gray-800 rounded-xl p-6 max-w-lg w-full mx-4 max-h-[90vh] overflow-y-auto">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                  Professional Order Confirmation
                </h3>
                <div className="flex items-center space-x-2">
                  <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                  <span className="text-xs text-green-600 dark:text-green-400 font-medium">
                    VALIDATED
                  </span>
                </div>
              </div>
              
              {/* Validation Status */}
              <div className="mb-4 p-3 bg-green-50 dark:bg-green-900/20 rounded-lg border border-green-200 dark:border-green-800">
                <div className="flex items-center">
                  <svg className="w-5 h-5 text-green-600 dark:text-green-400 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span className="text-sm font-medium text-green-800 dark:text-green-200">
                    Order passed professional validation
                  </span>
                </div>
              </div>
              
              <div className="space-y-3 mb-6">
                <div className="flex justify-between">
                  <span className="text-sm text-gray-600 dark:text-gray-400">Action</span>
                  <span className={`text-sm font-medium ${
                    orderForm.order_side === 'BUY' ? 'text-green-600' : 'text-red-600'
                  }`}>
                    {orderForm.order_side} {orderForm.quantity} shares of {orderForm.symbol}
                  </span>
                </div>
                
                <div className="flex justify-between">
                  <span className="text-sm text-gray-600 dark:text-gray-400">Price</span>
                  <span className="text-sm font-medium text-gray-900 dark:text-white">
                    {orderForm.order_type === 'MARKET' ? 'Market' : formatCurrency(orderForm.price)}
                  </span>
                </div>
                
                <div className="flex justify-between">
                  <span className="text-sm text-gray-600 dark:text-gray-400">Total Value</span>
                  <span className="text-sm font-medium text-gray-900 dark:text-white">
                    {formatCurrency(calculateTotalValue())}
                  </span>
                </div>
                
                <div className="flex justify-between">
                  <span className="text-sm text-gray-600 dark:text-gray-400">Margin Required</span>
                  <span className="text-sm font-medium text-gray-900 dark:text-white">
                    {formatCurrency(getRequiredMargin())}
                  </span>
                </div>
              </div>
              
              <div className="flex space-x-3">
                <button
                  onClick={handleBackToEdit}
                  className="flex-1 px-4 py-2 text-gray-600 hover:text-gray-800 dark:text-gray-400 dark:hover:text-gray-200 font-medium"
                >
                  Back
                </button>
                <button
                  onClick={handlePlaceOrder}
                  disabled={isLoading}
                  className={`flex-1 px-4 py-2 rounded-lg font-medium transition-colors ${
                    orderForm.order_side === 'BUY'
                      ? 'bg-green-600 hover:bg-green-700 disabled:bg-gray-400'
                      : 'bg-red-600 hover:bg-red-700 disabled:bg-gray-400'
                  } text-white disabled:cursor-not-allowed`}
                >
                  {isLoading ? 'Placing Order...' : 'Confirm Order'}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default PlaceOrderProfessional;
