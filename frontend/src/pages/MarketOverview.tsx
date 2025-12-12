import React, { useState, useEffect } from 'react';
import PageMeta from '../components/common/PageMeta';
import { marketAPI } from '../services/marketAPI';
import StockChart from '../components/charts/StockChart';
import { formatCurrency, formatIndex } from '../utils/formatters';
import { showErrorToast } from '../utils/toastManager';

interface MarketIndex {
  name: string;
  symbol: string;
  price: number;
  change: number;
  changePercent: number;
  lastUpdated: string;
}

interface MarketMovers {
  topGainers: Array<{
    symbol: string;
    name: string;
    price: number;
    change: number;
    changePercent: number;
  }>;
  topLosers: Array<{
    symbol: string;
    name: string;
    price: number;
    change: number;
    changePercent: number;
  }>;
  mostActive: Array<{
    symbol: string;
    name: string;
    price: number;
    volume: number;
    change: number;
    changePercent: number;
  }>;
}

interface MarketNews {
  id: string;
  title: string;
  summary: string;
  source: string;
  publishedAt: string;
  imageUrl?: string;
  link?: string;
}

const MarketOverview: React.FC = () => {
  const [indices, setIndices] = useState<MarketIndex[]>([]);

  const [marketMovers, setMarketMovers] = useState<MarketMovers>({
    topGainers: [],
    topLosers: [],
    mostActive: [],
  });

  const [marketNews, setMarketNews] = useState<MarketNews[]>([]);

  const [marketStatus, setMarketStatus] = useState<'open' | 'closed' | 'pre-market' | 'post-market'>('open');
  const [isLoading, setIsLoading] = useState(true);
  const [chartModal, setChartModal] = useState<{
    isOpen: boolean;
    stock: { symbol: string; name: string; price: number } | null;
    chartData: Array<{ timestamp: string; price: number; volume?: number }>;
    isLoading: boolean;
  }>({
    isOpen: false,
    stock: null,
    chartData: [],
    isLoading: false,
  });

  // Fetch real historical chart data
  const fetchHistoricalData = async (symbol: string) => {
    try {
      const response = await marketAPI.getHistoricalData(symbol, '30d');
      if (response.data) {
        return response.data.map((item: any) => ({
          timestamp: item.date,
          price: item.close,
          volume: item.volume || 0,
        }));
      }
    } catch (error) {
      console.error('Error fetching historical data:', error);
      // Try alternative endpoint with correct path
      try {
        const altResponse = await fetch(`/api/v1/market/stocks/${encodeURIComponent(symbol)}/historical?days=30`);
        if (altResponse.ok) {
          const data = await altResponse.json();
          return data.map((item: any) => ({
            timestamp: item.date,
            price: item.close,
            volume: item.volume || 0,
          }));
        }
      } catch (altError) {
        console.error('Alternative endpoint also failed:', altError);
      }
    }
    return [];
  };

  // Open chart modal for a specific stock
  const openChartModal = async (stock: { symbol: string; name: string; price: number }) => {
    console.log('Fetching historical data for:', stock.symbol);

    // Show modal loading immediately
    setChartModal({
      isOpen: true,
      stock,
      chartData: [],
      isLoading: true,
    });

    try {
      const chartData = await fetchHistoricalData(stock.symbol);
      console.log('Historical data received:', chartData.length, 'points');

      setChartModal(prev => ({
        ...prev,
        chartData,
        isLoading: false
      }));

      if (chartData.length === 0) {
        showErrorToast('No historical data available for this stock');
      }
    } catch (e) {
      setChartModal(prev => ({ ...prev, isLoading: false }));
      showErrorToast('Failed to load chart data');
    }
  };

  // Close chart modal
  const closeChartModal = () => {
    setChartModal({
      isOpen: false,
      stock: null,
      chartData: [],
      isLoading: false,
    });
  };

  // Fetch market data on component mount
  useEffect(() => {
    const fetchMarketData = async () => {
      try {
        setIsLoading(true);

        // Fetch all market data in parallel
        const [indicesRes, gainersRes, losersRes, activeRes, newsRes] = await Promise.all([
          marketAPI.getMarketIndices(),
          marketAPI.getTopGainers(5), // Use NSE API for gainers
          marketAPI.getTopLosers(5),  // Use NSE API for losers
          marketAPI.getMostActive(5), // Use NSE API for most active
          marketAPI.getMarketNews(6), // Use NDTV Profit RSS feed
        ]);

        // Map indices data
        const indicesData = Array.isArray(indicesRes.data) ? indicesRes.data : (indicesRes.data.indices || []);
        setIndices(indicesData.map((index: any) => ({
          name: index.name,
          symbol: index.symbol,
          price: index.price,
          change: index.change,
          changePercent: index.changePercent,
          lastUpdated: new Date().toISOString(),
        })));

        // Map gainers data
        const gainersData = gainersRes.data.gainers || [];
        setMarketMovers(prev => ({
          ...prev,
          topGainers: gainersData.map((stock: any) => ({
            symbol: stock.symbol,
            name: stock.companyName,
            price: stock.currentPrice,
            change: stock.change,
            changePercent: stock.changePercent,
          })),
        }));

        // Map losers data
        const losersData = losersRes.data.losers || [];
        setMarketMovers(prev => ({
          ...prev,
          topLosers: losersData.map((stock: any) => ({
            symbol: stock.symbol,
            name: stock.companyName,
            price: stock.currentPrice,
            change: stock.change,
            changePercent: stock.changePercent,
          })),
        }));

        // Map most active data
        const activeData = activeRes.data.active || [];
        setMarketMovers(prev => ({
          ...prev,
          mostActive: activeData.map((stock: any) => ({
            symbol: stock.symbol,
            name: stock.companyName,
            price: stock.currentPrice,
            volume: stock.volume,
            change: stock.change,
            changePercent: stock.changePercent,
          })),
        }));

        // Map news data
        const newsData = newsRes.data.news || [];
        console.log('News data received:', newsData.length, 'articles');
        // console.log('First news item:', newsData[0]);
        setMarketNews(newsData.map((news: any) => ({
          id: news.id,
          title: news.title,
          summary: news.summary,
          source: news.source,
          publishedAt: news.publishedAt,
          imageUrl: news.imageUrl,
          link: news.link,
        })));

      } catch (error) {
        console.error('Error fetching market data:', error);

        // Check if it's an authentication error (403)
        if (error instanceof Error && error.message.includes('403')) {
          console.error('Market API authentication error. Please check your API credentials.');
          // Fallback to mock data when API is not available
          // If API fails, handle gracefully without mock data
          showErrorToast('Failed to load market data');
        }
      } finally {
        setIsLoading(false);
      }
    };

    fetchMarketData();
  }, []);

  // Check market status
  useEffect(() => {
    const checkMarketStatus = () => {
      const now = new Date();
      const hours = now.getHours();
      const minutes = now.getMinutes();
      const currentTime = hours * 60 + minutes;

      // Market hours: 9:15 AM to 3:30 PM IST
      const marketOpen = 9 * 60 + 15; // 9:15 AM
      const marketClose = 15 * 60 + 30; // 3:30 PM

      if (currentTime < marketOpen) {
        setMarketStatus('pre-market');
      } else if (currentTime >= marketOpen && currentTime <= marketClose) {
        setMarketStatus('open');
      } else {
        setMarketStatus('closed');
      }
    };

    checkMarketStatus();
    const statusInterval = setInterval(checkMarketStatus, 60000); // Check every minute

    return () => clearInterval(statusInterval);
  }, []);

  const getMarketStatusColor = () => {
    switch (marketStatus) {
      case 'open': return 'text-green-600 bg-green-100';
      case 'closed': return 'text-red-600 bg-red-100';
      case 'pre-market': return 'text-yellow-600 bg-yellow-100';
      case 'post-market': return 'text-blue-600 bg-blue-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getMarketStatusText = () => {
    switch (marketStatus) {
      case 'open': return 'Market Open';
      case 'closed': return 'Market Closed';
      case 'pre-market': return 'Pre-Market';
      case 'post-market': return 'Post-Market';
      default: return 'Unknown';
    }
  };

  return (
    <>
      <PageMeta
        title="Market Overview | PaperTrading - Live Market Data"
        description="Real-time market overview with live indices, top gainers/losers, and market news"
      />

      {isLoading ? (
        <div className="space-y-6">
          {/* Market Status Bar Skeleton */}
          <div className="rounded-xl border border-gray-200 bg-white p-4 dark:border-gray-800 dark:bg-white/[0.03]">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-4">
                <div className="h-8 w-48 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                <div className="h-6 w-24 bg-gray-200 rounded-full dark:bg-gray-700 animate-pulse"></div>
              </div>
              <div className="h-4 w-32 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
            </div>
          </div>

          {/* Market Indices Skeleton */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {Array.from({ length: 3 }).map((_, index) => (
              <div key={index} className="rounded-xl border border-gray-200 bg-white p-6 dark:border-gray-800 dark:bg-white/[0.03]">
                <div className="flex items-center justify-between mb-2">
                  <div className="h-6 w-32 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                  <div className="h-4 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                </div>
                <div className="h-8 w-24 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-2"></div>
                <div className="h-4 w-32 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
              </div>
            ))}
          </div>

          {/* Market Movers Skeleton */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Top Gainers Skeleton */}
            <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
              <div className="border-b border-gray-200 p-4 dark:border-gray-800">
                <div className="h-6 w-24 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
              </div>
              <div className="p-4 space-y-3">
                {Array.from({ length: 5 }).map((_, index) => (
                  <div key={index} className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="h-4 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-2"></div>
                      <div className="h-3 w-24 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                    </div>
                    <div className="text-right">
                      <div className="h-4 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-1"></div>
                      <div className="h-3 w-20 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Top Losers Skeleton */}
            <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
              <div className="border-b border-gray-200 p-4 dark:border-gray-800">
                <div className="h-6 w-20 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
              </div>
              <div className="p-4 space-y-3">
                {Array.from({ length: 5 }).map((_, index) => (
                  <div key={index} className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="h-4 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-2"></div>
                      <div className="h-3 w-24 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                    </div>
                    <div className="text-right">
                      <div className="h-4 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-1"></div>
                      <div className="h-3 w-20 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Most Active Skeleton */}
            <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
              <div className="border-b border-gray-200 p-4 dark:border-gray-800">
                <div className="h-6 w-24 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
              </div>
              <div className="p-4 space-y-3">
                {Array.from({ length: 5 }).map((_, index) => (
                  <div key={index} className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="h-4 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-2"></div>
                      <div className="h-3 w-24 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-1"></div>
                      <div className="h-3 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                    </div>
                    <div className="text-right">
                      <div className="h-4 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse mb-1"></div>
                      <div className="h-3 w-20 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Market News Skeleton */}
          <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
            <div className="border-b border-gray-200 p-4 dark:border-gray-800">
              <div className="h-6 w-28 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
            </div>
            <div className="p-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {Array.from({ length: 3 }).map((_, index) => (
                  <div key={index} className="border border-gray-200 rounded-lg p-4 dark:border-gray-700">
                    <div className="h-32 w-full bg-gray-200 rounded-md mb-3 dark:bg-gray-700 animate-pulse"></div>
                    <div className="h-4 w-full bg-gray-200 rounded mb-2 dark:bg-gray-700 animate-pulse"></div>
                    <div className="h-3 w-full bg-gray-200 rounded mb-2 dark:bg-gray-700 animate-pulse"></div>
                    <div className="h-3 w-16 bg-gray-200 rounded dark:bg-gray-700 animate-pulse"></div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Market Status Bar */}
          <div className="rounded-xl border border-gray-200 bg-white p-4 dark:border-gray-800 dark:bg-white/[0.03]">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-4">
                <h1 className="text-2xl font-semibold text-gray-900 dark:text-white">
                  Market Overview
                </h1>
                <span className={`px-3 py-1 rounded-full text-sm font-medium ${getMarketStatusColor()}`}>
                  {getMarketStatusText()}
                </span>
              </div>
              <div className="text-sm text-gray-500 dark:text-gray-400">
                Last updated: {new Date().toLocaleTimeString()}
              </div>
            </div>
          </div>

          {/* Market Indices */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {indices.map((index) => (
              <div key={index.symbol} className="rounded-xl border border-gray-200 bg-white p-6 dark:border-gray-800 dark:bg-white/[0.03]">
                <div className="flex items-center justify-between mb-2">
                  <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                    {index.name}
                  </h3>
                  <span className={`text-sm font-medium ${index.change >= 0 ? 'text-green-600' : 'text-red-600'
                    }`}>
                    {index.change >= 0 ? '▲' : '▼'} {Math.abs(index.changePercent).toFixed(2)}%
                  </span>
                </div>
                <div className="text-2xl font-bold text-gray-900 dark:text-white">
                  {formatIndex(index.price)}
                </div>
                <div className={`text-sm mt-1 ${index.change >= 0 ? 'text-green-600' : 'text-red-600'
                  }`}>
                  {index.change >= 0 ? '+' : ''}{formatIndex(index.change)} points ({index.changePercent >= 0 ? '+' : ''}{index.changePercent.toFixed(2)}%)
                </div>
              </div>
            ))}
          </div>

          {/* Market Movers */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Top Gainers */}
            <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
              <div className="border-b border-gray-200 p-4 dark:border-gray-800">
                <h3 className="text-lg font-semibold text-green-600">Top Gainers</h3>
              </div>
              <div className="p-4 space-y-3">
                {marketMovers.topGainers.map((stock) => (
                  <div key={stock.symbol} className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="font-medium text-gray-900 dark:text-white">{stock.symbol}</div>
                      <div className="text-sm text-gray-500 dark:text-gray-400">{stock.name}</div>
                    </div>
                    <div className="text-right">
                      <div className="font-medium text-gray-900 dark:text-white">
                        {formatCurrency(stock.price)}
                      </div>
                      <div className="text-sm text-green-600">
                        +{formatCurrency(stock.change)} (+{stock.changePercent.toFixed(2)}%)
                      </div>
                      <button
                        onClick={(e) => {
                          e.preventDefault();
                          console.log('View Chart button clicked for:', stock.symbol);
                          openChartModal(stock);
                        }}
                        className="mt-1 text-xs text-blue-600 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 hover:underline"
                      >
                        View Chart
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Top Losers */}
            <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
              <div className="border-b border-gray-200 p-4 dark:border-gray-800">
                <h3 className="text-lg font-semibold text-red-600">Top Losers</h3>
              </div>
              <div className="p-4 space-y-3">
                {marketMovers.topLosers.map((stock) => (
                  <div key={stock.symbol} className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="font-medium text-gray-900 dark:text-white">{stock.symbol}</div>
                      <div className="text-sm text-gray-500 dark:text-gray-400">{stock.name}</div>
                    </div>
                    <div className="text-right">
                      <div className="font-medium text-gray-900 dark:text-white">
                        {formatCurrency(stock.price)}
                      </div>
                      <div className="text-sm text-red-600">
                        {formatCurrency(stock.change)} ({stock.changePercent.toFixed(2)}%)
                      </div>
                      <button
                        onClick={() => openChartModal(stock)}
                        className="mt-1 text-xs text-blue-600 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 hover:underline"
                      >
                        View Chart
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Most Active */}
            <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
              <div className="border-b border-gray-200 p-4 dark:border-gray-800">
                <h3 className="text-lg font-semibold text-blue-600">Most Active</h3>
              </div>
              <div className="p-4 space-y-3">
                {marketMovers.mostActive.map((stock) => (
                  <div key={stock.symbol} className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="font-medium text-gray-900 dark:text-white">{stock.symbol}</div>
                      <div className="text-sm text-gray-500 dark:text-gray-400">{stock.name}</div>
                    </div>
                    <div className="text-right">
                      <div className="font-medium text-gray-900 dark:text-white">
                        {formatCurrency(stock.price)}
                      </div>
                      <div className={`text-sm ${stock.change >= 0 ? 'text-green-600' : 'text-red-600'
                        }`}>
                        {stock.change >= 0 ? '+' : ''}{formatCurrency(stock.change)} ({stock.changePercent >= 0 ? '+' : ''}{stock.changePercent.toFixed(2)}%)
                      </div>
                      <button
                        onClick={() => openChartModal(stock)}
                        className="mt-1 text-xs text-blue-600 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 hover:underline"
                      >
                        View Chart
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Market News */}
          <div className="rounded-xl border border-gray-200 bg-white dark:border-gray-800 dark:bg-white/[0.03]">
            <div className="border-b border-gray-200 p-4 dark:border-gray-800">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-white">Market News</h3>
            </div>
            <div className="p-4">
              {marketNews.length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {marketNews.map((news) => (
                    <div
                      key={news.id}
                      className="border border-gray-200 rounded-lg p-4 dark:border-gray-700 hover:shadow-md transition-shadow cursor-pointer hover:border-blue-300 dark:hover:border-blue-600"
                      style={{ cursor: 'pointer' }}
                      onClick={(e) => {
                        e.stopPropagation();
                        console.log('News card clicked!', news.link);
                        if (news.link) {
                          console.log('Opening link:', news.link);
                          window.open(news.link, '_blank');
                        } else {
                          console.log('No link available for this news item');
                        }
                      }}
                      onMouseDown={() => {
                        console.log('Mouse down event');
                      }}
                    >
                      {news.imageUrl ? (
                        <img
                          src={news.imageUrl}
                          alt={news.title}
                          className="w-full h-32 object-cover rounded-md mb-3"
                          onError={(e) => {
                            // Fallback to placeholder if image fails to load
                            const target = e.target as HTMLImageElement;
                            target.src = 'https://via.placeholder.com/400x200/e5e7eb/6b7280?text=No+Image';
                          }}
                        />
                      ) : (
                        <div className="w-full h-32 bg-gray-200 dark:bg-gray-700 rounded-md mb-3 flex items-center justify-center">
                          <svg className="w-12 h-12 text-gray-400 dark:text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1m2 13a2 2 0 01-2-2V7m2 13a2 2 0 002-2V9a2 2 0 00-2-2h-2m-4-3H9M7 16h6M7 8h6v4H7V8z" />
                          </svg>
                        </div>
                      )}
                      <h4 className="font-medium text-gray-900 dark:text-white mb-2 line-clamp-2 hover:text-blue-600 dark:hover:text-blue-400 transition-colors">
                        {news.title}
                      </h4>
                      <p className="text-sm text-gray-600 dark:text-gray-400 mb-2 line-clamp-2">
                        {news.summary}
                      </p>
                      <div className="flex items-center justify-between text-xs text-gray-500 dark:text-gray-400">
                        <span>{news.source}</span>
                        <span>{new Date(news.publishedAt).toLocaleDateString()}</span>
                      </div>
                      {news.link && (
                        <div className="mt-2 text-xs text-blue-600 dark:text-blue-400 hover:underline">
                          Read more →
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8">
                  <div className="text-gray-500 dark:text-gray-400 mb-2">
                    <svg className="w-12 h-12 mx-auto mb-4 text-gray-300 dark:text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1m2 13a2 2 0 01-2-2V7m2 13a2 2 0 002-2V9a2 2 0 00-2-2h-2m-4-3H9M7 16h6M7 8h6v4H7V8z" />
                    </svg>
                  </div>
                  <p className="text-gray-600 dark:text-gray-400">No news articles available at the moment.</p>
                  <p className="text-sm text-gray-500 dark:text-gray-500 mt-1">Please check back later for the latest market news.</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Chart Modal */}
      {chartModal.isOpen && chartModal.stock && (
        <>
          {console.log('Rendering chart modal for:', chartModal.stock.symbol)}
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
            <div className="bg-white dark:bg-gray-800 rounded-xl max-w-4xl w-full max-h-[90vh] overflow-y-auto">
              <div className="p-6 border-b border-gray-200 dark:border-gray-700">
                <div className="flex items-center justify-between">
                  <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                    {chartModal.stock.symbol} - {chartModal.stock.name}
                  </h2>
                  <button
                    onClick={closeChartModal}
                    className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
                  >
                    <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </button>
                </div>
              </div>
              <div className="p-6 min-h-[400px] flex items-center justify-center">
                {chartModal.isLoading ? (
                  <div className="flex flex-col items-center justify-center space-y-4">
                    <div className="w-12 h-12 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
                    <p className="text-gray-500 dark:text-gray-400">Loading chart data...</p>
                  </div>
                ) : chartModal.chartData.length > 0 ? (
                  <StockChart
                    symbol={chartModal.stock.symbol}
                    name={chartModal.stock.name}
                    data={chartModal.chartData}
                    type="line"
                    height={400}
                    showVolume={true}
                  />
                ) : (
                  <div className="text-center text-gray-500 dark:text-gray-400">
                    <p>No historical data available for this symbol.</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </>
  );
};

export default MarketOverview;
