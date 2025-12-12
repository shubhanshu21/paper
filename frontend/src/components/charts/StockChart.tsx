import React from 'react';
import Highcharts from 'highcharts';
import HighchartsReact from 'highcharts-react-official';

// Initialize Highcharts
if (typeof Highcharts === 'object') {
  Highcharts.setOptions({
    colors: ['#10b981', '#ef4444', '#3b82f6', '#f59e0b', '#8b5cf6'],
    chart: {
      backgroundColor: 'transparent',
      style: {
        fontFamily: 'Inter, system-ui, sans-serif',
      },
    },
    title: {
      style: {
        color: '#111827',
        fontSize: '16px',
        fontWeight: '600',
      },
    },
    subtitle: {
      style: {
        color: '#6b7280',
        fontSize: '12px',
      },
    },
    legend: {
      itemStyle: {
        color: '#374151',
        fontWeight: '500',
      },
    },
    xAxis: {
      labels: {
        style: {
          color: '#6b7280',
        },
      },
      lineColor: '#e5e7eb',
      tickColor: '#e5e7eb',
    },
    yAxis: {
      labels: {
        style: {
          color: '#6b7280',
        },
      },
      gridLineColor: '#f3f4f6',
    },
    tooltip: {
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#e5e7eb',
      borderRadius: 8,
      style: {
        color: '#111827',
        fontSize: '12px',
      },
      formatter: function(this: any) {
        const point = this.points?.[0];
        if (!point || point.y === undefined) return '';
        
        let tooltipText = `<strong>${Highcharts.dateFormat('%e %b, %Y', point.x)}</strong><br/>`;
        tooltipText += `Price: ₹${point.y.toFixed(2)}`;
        
        // Add volume if available
        const volumePoint = this.points?.find((p: any) => p.series.name === 'Volume');
        if (volumePoint && volumePoint.y !== undefined) {
          tooltipText += `<br/>Volume: ${volumePoint.y.toFixed(2)}L`;
        }
        
        return tooltipText;
      },
      shared: true,
      useHTML: true,
    },
  });
}

interface StockChartProps {
  symbol: string;
  name: string;
  data: Array<{ timestamp: string; price: number; volume?: number }>;
  type?: 'line' | 'candlestick' | 'area';
  height?: number;
  showVolume?: boolean;
}

const StockChart: React.FC<StockChartProps> = ({
  symbol,
  name,
  data,
  type = 'line',
  height = 300,
  showVolume = false,
}) => {
  // Ensure data is valid and has proper timestamps
  const chartData = data.filter(item => 
    item && 
    item.timestamp && 
    !isNaN(parseInt(item.timestamp)) && 
    item.price !== null && 
    item.price !== undefined
  ).map(item => ({
    ...item,
    timestamp: parseInt(item.timestamp)
  }));

  const chartOptions = {
    title: {
      text: `${symbol} - ${name}`,
    },
    subtitle: {
      text: `Last: ${chartData.length > 0 ? `₹${chartData[chartData.length - 1].price.toFixed(2)}` : 'N/A'}`,
    },
    yAxis: [
      {
        title: {
          text: 'Price (₹)',
        },
        opposite: false,
      },
      ...(showVolume
        ? [
            {
              title: {
                text: 'Volume (L)',
              },
              opposite: true,
              labels: {
                formatter: function(this: any) {
                  const value = this.value;
                  if (value >= 1) {
                    return value.toFixed(0) + 'L';
                  } else {
                    return value.toFixed(1) + 'L';
                  }
                },
                style: {
                  color: '#6b7280',
                },
              },
            },
          ]
        : []),
    ],
    xAxis: {
      type: 'datetime',
      labels: {
        format: '{value:%d %b}',
      },
    },
    legend: {
      enabled: true,
    },
    plotOptions: {
      line: {
        marker: {
          enabled: false,
        },
        lineWidth: 2,
      },
      area: {
        fillColor: {
          linearGradient: {
            x1: 0,
            y1: 0,
            x2: 0,
            y2: 1,
          },
          stops: [
            [0, 'rgba(16, 185, 129, 0.3)'],
            [1, 'rgba(16, 185, 129, 0.05)'],
          ],
        },
        marker: {
          enabled: false,
        },
        lineWidth: 2,
      },
    },
    series: [
      {
        name: 'Price',
        data: chartData.map((item) => [item.timestamp, item.price]),
        type: type,
        color: type === 'area' ? '#10b981' : undefined,
        ...(type === 'candlestick'
          ? {
              type: 'candlestick',
              data: chartData.map((item) => [
                item.timestamp,
                item.price * 0.98, // Open (mock)
                item.price * 1.02, // High (mock)
                item.price * 0.99, // Low (mock)
                item.price, // Close
              ]),
            }
          : {}),
      },
      ...(showVolume
        ? [
            {
              name: 'Volume',
              data: chartData.map((item) => [item.timestamp, (item.volume || 0) / 100000]), // Convert to lakhs
              type: 'column',
              yAxis: 1,
              color: '#6b7280',
            },
          ]
        : []),
    ],
    responsive: {
      rules: [
        {
          condition: {
            maxWidth: 500,
          },
          chartOptions: {
            chart: {
              height: 250,
            },
            yAxis: {
              title: {
                text: undefined,
              },
            },
          },
        },
      ],
    },
  };

  return (
    <div className="w-full">
      {chartData.length > 0 ? (
        <HighchartsReact
          highcharts={Highcharts}
          options={chartOptions}
          style={{ height: `${height}px` }}
        />
      ) : (
        <div className="flex items-center justify-center h-64 bg-gray-100 dark:bg-gray-800 rounded-lg">
          <p className="text-gray-500 dark:text-gray-400">No chart data available</p>
        </div>
      )}
    </div>
  );
};

export default StockChart;
