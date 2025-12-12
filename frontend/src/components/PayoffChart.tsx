import React, { useMemo } from 'react';
import Highcharts from 'highcharts';
import HighchartsReact from 'highcharts-react-official';
import HighchartsMore from 'highcharts/highcharts-more';

// Initialize HighchartsMore (Robust check for ESM/CommonJS)
if (typeof Highcharts === 'object') {
  const more = HighchartsMore as any;
  if (typeof more === 'function') {
    more(Highcharts);
  } else if (more && typeof more.default === 'function') {
    more.default(Highcharts);
  }
}

interface PayoffChartProps {
  data: { price: number; payoff: number; payoffToday?: number }[];
  currentPrice: number;
  iv?: number;
  daysToExpiry?: number;
  height?: number | string;
  breakEvenPoints?: number[];
  onUpdateExpiry?: (days: number) => void;
  legs?: any[];
}

const PayoffChart: React.FC<PayoffChartProps> = ({
  data: payoffData,
  currentPrice,
  iv = 0.15,
  daysToExpiry = 7,
  onUpdateExpiry,
  height
}) => {
  // Generate SD Bands dynamically
  const getSDBands = () => {
    if (!currentPrice || !daysToExpiry) return [];

    // Annualized Vol * sqrt(Time in Years)
    const timeInYears = Math.max(1, daysToExpiry) / 365;
    const sigma = currentPrice * iv * Math.sqrt(timeInYears);

    // 1 SD = 68%, 2 SD = 95%
    const sd1_up = currentPrice + sigma;
    const sd1_down = currentPrice - sigma;
    const sd2_up = currentPrice + 2 * sigma;
    const sd2_down = currentPrice - 2 * sigma;

    const bands: Highcharts.XAxisPlotBandsOptions[] = [
      {
        from: sd2_down,
        to: sd1_down,
        color: 'rgba(200, 220, 255, 0.5)',
        zIndex: 1,
        label: {
          text: '-2σ',
          align: 'center',
          verticalAlign: 'top',
          y: -5,
          style: {
            color: '#666',
            fontWeight: '600',
            fontSize: '11px',
            fontFamily: 'Roboto, sans-serif'
          }
        }
      },
      {
        from: sd1_down,
        to: currentPrice,
        color: 'rgba(200, 220, 255, 0.8)',
        zIndex: 1,
        label: {
          text: '-1σ',
          align: 'center',
          verticalAlign: 'top',
          y: -5,
          style: {
            color: '#666',
            fontWeight: '600',
            fontSize: '11px',
            fontFamily: 'Roboto, sans-serif'
          }
        }
      },
      {
        from: currentPrice,
        to: sd1_up,
        color: 'rgba(200, 220, 255, 0.8)',
        zIndex: 1,
        label: {
          text: '+1σ',
          align: 'center',
          verticalAlign: 'top',
          y: -5,
          style: {
            color: '#666',
            fontWeight: '600',
            fontSize: '11px',
            fontFamily: 'Roboto, sans-serif'
          }
        }
      },
      {
        from: sd1_up,
        to: sd2_up,
        color: 'rgba(200, 220, 255, 0.5)',
        zIndex: 1,
        label: {
          text: '+2σ',
          align: 'center',
          verticalAlign: 'top',
          y: -5,
          style: {
            color: '#666',
            fontWeight: '600',
            fontSize: '11px',
            fontFamily: 'Roboto, sans-serif'
          }
        }
      },
    ];
    return bands;
  };

  const options: Highcharts.Options = useMemo(() => {
    // Map dynamic data props to Highcharts format
    const data = (payoffData || []).map(p => [p.price, p.payoff]);
    // Ensure sorted X
    data.sort((a, b) => a[0] - b[0]);

    // Use Backend Provided 'Today' P&L
    const todayData = (payoffData || [])
      .filter(p => p.payoffToday !== undefined && p.payoffToday !== null)
      .map(p => [p.price, p.payoffToday])
      .sort((a, b) => a[0] - b[0]);

    const chartHeight = height || '100%';

    return {
      chart: {
        type: 'area',
        backgroundColor: '#ffffff',
        height: chartHeight,
        style: {
          fontFamily: 'Roboto, sans-serif'
        }
      },
      title: { text: undefined },
      credits: { enabled: false },

      legend: {
        align: 'right',
        verticalAlign: 'top',
        itemDistance: 15,
        symbolWidth: 15,
        y: -10,
        floating: true
      },

      xAxis: {
        gridLineWidth: 0,
        labels: {
          formatter: function () {
            return Highcharts.numberFormat(this.value as number, 0, '.', ',');
          }
        },
        plotBands: getSDBands() as Highcharts.XAxisPlotBandsOptions[],
        plotLines: [{
          color: '#ff9900',
          width: 1.5,
          value: currentPrice,
          dashStyle: 'Dash',
          zIndex: 5,
          label: {
            text: 'Spot',
            rotation: 0,
            y: -10,
            style: { color: '#ff9900' }
          }
        }]
      },

      yAxis: {
        title: { text: 'Profit/Loss', style: { color: '#666' } },
        gridLineDashStyle: 'Dot',
        gridLineColor: '#e6e6e6',
        plotLines: [{
          color: '#d3d3d3',
          width: 1.5,
          value: 0,
          zIndex: 2
        }],
        labels: {
          formatter: function () {
            const val = this.value as number;
            return (val / 1000) + 'k';
          }
        }
      },

      tooltip: {
        useHTML: true,
        backgroundColor: 'transparent',
        borderWidth: 0,
        shadow: false,
        stickyTracking: false,
        formatter: function (this: any) {
          const x = this.x as number;
          // Find points for Expiry and Today
          const expiryPoint = this.points?.find((p: any) => p.series.name === 'Expiry');
          const todayPoint = this.points?.find((p: any) => p.series.name === 'Today');

          const pnl = expiryPoint ? expiryPoint.y : null;
          const todayPnl = todayPoint ? todayPoint.y : null;

          const pnlFormatted = pnl != null
            ? (pnl >= 0 ? '+' : '') + `₹${Highcharts.numberFormat(pnl, 2)}`
            : '-';

          const todayFormatted = todayPnl != null
            ? (todayPnl >= 0 ? '+' : '') + `₹${Highcharts.numberFormat(todayPnl, 2)}`
            : '-';

          const color = (pnl || 0) >= 0 ? '#00b300' : '#d32f2f';

          const pctChange = currentPrice ? ((x - currentPrice) / currentPrice) * 100 : 0;
          const pctStr = (pctChange >= 0 ? '+' : '') + pctChange.toFixed(2) + '%';

          return `
            <div style="
              background: white; 
              border: 1px solid #ff9900; 
              border-radius: 8px; 
              padding: 12px; 
              box-shadow: 0 2px 10px rgba(0,0,0,0.1);
              font-size: 13px;
              color: #555;
              min-width: 160px;
            ">
              <div style="margin-bottom: 8px;">Probable P&L on</div>
              <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
                <span>Expiry:</span>
                <span style="color: ${color}; font-weight: bold;">${pnlFormatted}</span>
              </div>
              <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
                <span>Today:</span>
                <span style="color: ${todayPnl != null && todayPnl >= 0 ? '#00b300' : '#d32f2f'}; font-weight: bold;">${todayFormatted}</span>
              </div>
              <div style="font-size: 12px; color: #666; margin-bottom: 2px;">If price reaches</div>
              <div>
                <span style="font-weight: bold; font-size: 14px; color: #333;">₹${Highcharts.numberFormat(x, 0)}</span>
                <span style="color: ${pctChange >= 0 ? '#00b300' : '#d32f2f'}; margin-left: 4px;">(${pctStr})</span>
              </div>
            </div>
           `;
        }
      },

      plotOptions: {
        area: {
          marker: { enabled: false },
          lineWidth: 2,
          states: { hover: { lineWidth: 2 } }
        },
        spline: {
          marker: { enabled: false },
          lineWidth: 2
        },
        line: {
          marker: { enabled: false }
        }
      },

      series: [
        {
          name: 'Expiry',
          data: data,
          type: 'area', // Explicit type
          zones: [
            {
              value: 0,
              color: '#ff3333',
              fillColor: {
                linearGradient: { x1: 0, y1: 0, x2: 0, y2: 1 },
                stops: [
                  [0, 'rgba(255, 50, 50, 0.0)'],
                  [1, 'rgba(255, 50, 50, 0.15)']
                ]
              }
            },
            {
              color: '#00b300',
              fillColor: {
                linearGradient: { x1: 0, y1: 0, x2: 0, y2: 1 },
                stops: [
                  [0, 'rgba(0, 180, 0, 0.15)'],
                  [1, 'rgba(0, 180, 0, 0.0)']
                ]
              }
            }
          ],
          threshold: 0
        },
        {
          name: 'Today',
          data: todayData,
          type: 'spline',
          color: '#5533ff',
          dashStyle: 'Solid',
          zIndex: 10,
          visible: todayData.length > 0
        },
        {
          name: 'Target',
          data: [],
          type: 'line',
          color: 'blue',
          dashStyle: 'ShortDash',
          visible: false
        }
      ]
    };
  }, [payoffData, currentPrice, iv, daysToExpiry, height]);

  // Styles object from user snippet
  const styles = {
    container: { fontFamily: 'Roboto, sans-serif', backgroundColor: '#f9f9f9', height: '100%', display: 'flex', flexDirection: 'column' as const },
    header: { display: 'flex', gap: '10px', marginBottom: '0px', alignItems: 'center', padding: '10px 20px', backgroundColor: 'white', borderBottom: '1px solid #eee' },
    button: {
      padding: '8px 16px',
      border: '1px solid #e0e0e0',
      borderRadius: '6px',
      background: 'white',
      cursor: 'pointer',
      fontSize: '14px',
      color: '#666',
      fontWeight: 500,
      transition: 'all 0.2s'
    },
    activeButton: {
      color: '#5533ff',
      borderColor: '#5533ff',
      background: '#f0f0ff'
    },
    controlGroup: { marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '8px' }
  };

  return (
    <div style={styles.container}>
      {/* Header Controls Replica */}
      <div style={styles.header}>
        <button style={{ ...styles.button, ...styles.activeButton }}>Pay Off</button>
        <button style={styles.button}>P&L Table</button>
        <button style={styles.button}>Strategy Chart</button>
        <button style={styles.button}>Multi Strike OI</button>

        <div style={styles.controlGroup}>
          <span style={{ color: '#666', fontSize: '14px' }}>SD (σ):</span>
          <button
            style={{ ...styles.button, padding: '4px 10px' }}
            onClick={() => onUpdateExpiry && onUpdateExpiry(Math.max(0, daysToExpiry - 1))}
          >-</button>
          <span style={{ fontWeight: 'bold', minWidth: '60px', textAlign: 'center' }}>{daysToExpiry} days</span>
          <button
            style={{ ...styles.button, padding: '4px 10px' }}
            onClick={() => onUpdateExpiry && onUpdateExpiry(daysToExpiry + 1)}
          >+</button>
        </div>
      </div>

      {/* The Chart */}
      <div style={{ background: 'white', flex: 1, padding: '10px', borderRadius: '8px', boxShadow: '0 2px 5px rgba(0,0,0,0.05)', margin: '15px 20px 20px 20px', minHeight: '0', overflow: 'hidden', position: 'relative' }}>
        {payoffData && payoffData.length > 0 ? (
          <HighchartsReact
            highcharts={Highcharts}
            options={options}
            containerProps={{ className: 'w-full h-full' }}
          />
        ) : (
          <div className="flex items-center justify-center h-full text-slate-400">
            No payoff data available
          </div>
        )}
      </div>
    </div>
  );
};

export default PayoffChart;