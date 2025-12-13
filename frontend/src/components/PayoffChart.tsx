import React, { useMemo } from 'react';
import Highcharts from 'highcharts';
import HighchartsReact from 'highcharts-react-official';
import HighchartsMore from 'highcharts/highcharts-more';

// Initialize Highcharts More module
if (typeof Highcharts === 'object') {
  const more = HighchartsMore as any;
  if (typeof more === 'function') {
    more(Highcharts);
  } else if (more && typeof more.default === 'function') {
    more.default(Highcharts);
  }
}

// Interfaces
export interface StrategyPayoffPoint {
  price: number;
  payoff: number;
  payoffToday?: number;
  payoffTarget?: number;
}

interface PayoffChartProps {
  data?: StrategyPayoffPoint[];
  currentPrice?: number;
  height?: number;
  iv?: number;
  daysToExpiry?: number;
  onUpdateExpiry?: (days: number) => void;
  sdLevels?: Record<string, number>;
  breakEvenPoints?: number[];
  legs?: any[];
}

const PayoffChart: React.FC<PayoffChartProps> = ({
  data = [],
  currentPrice,
  height = 500,
  iv = 0.15,
  daysToExpiry = 1,
  onUpdateExpiry,
  sdLevels
}) => {
  // Validate Data - No Mock Data
  const chartData = useMemo(() => {
    // Only use real data from backend
    if (!data || data.length === 0) {
      return [];
    }
    return data;
  }, [data]);

  // Transform Data
  const expirySeries = useMemo(() => chartData.map(p => [p.price, p.payoff]), [chartData]);
  const todaySeries = useMemo(() => chartData.map(p => [p.price, p.payoffToday || 0]), [chartData]);
  const targetSeries = useMemo(() => chartData.map(p => [p.price, p.payoffTarget || 0]), [chartData]);

  // Determine Spot Price
  const effectiveSpot = useMemo(() => {
    if (currentPrice) return currentPrice;
    return 26000;
  }, [currentPrice]);

  // SD Levels - Dhan-style blue shaded bands
  const plotBands = useMemo(() => {
    const labelStyle = {
      color: '#666',
      fontSize: '11px',
      fontFamily: 'Roboto, sans-serif',
      fontWeight: '500'
    };

    // Dhan-style: 1σ is darker blue, 2σ is lighter blue
    const createBand = (from: number, to: number, label: string, isOuter: boolean): Highcharts.XAxisPlotBandsOptions => ({
      from,
      to,
      color: isOuter
        ? 'rgba(100, 150, 230, 0.15)'  // 2σ - lighter
        : 'rgba(100, 150, 230, 0.35)', // 1σ - darker (Dhan style)
      label: {
        text: label,
        verticalAlign: 'top',
        y: 15,  // Position labels at top of chart
        style: labelStyle,
        textAlign: 'center'
      },
      zIndex: 1
    });

    const spot = effectiveSpot;

    // Use backend-provided SD levels if available
    if (sdLevels && Object.keys(sdLevels).length > 0) {
      console.log('📊 PayoffChart: Using backend SD levels:', sdLevels, 'daysToExpiry:', daysToExpiry, 'spot:', spot);
      const neg2sd = sdLevels['-2σ'] || sdLevels['-2sd'] || spot;
      const neg1sd = sdLevels['-1σ'] || sdLevels['-1sd'] || spot;
      const pos1sd = sdLevels['+1σ'] || sdLevels['1σ'] || sdLevels['1sd'] || spot;
      const pos2sd = sdLevels['+2σ'] || sdLevels['2σ'] || sdLevels['2sd'] || spot;
      console.log('📊 Parsed bands:', { neg2sd, neg1sd, spot, pos1sd, pos2sd });

      return [
        createBand(neg2sd, neg1sd, '2σ', true),
        createBand(neg1sd, spot, '1σ', false),
        createBand(spot, pos1sd, '1σ', false),
        createBand(pos1sd, pos2sd, '2σ', true)
      ];
    }

    // Fallback Calculation - More accurate SD based on annualized IV
    const safeIv = iv > 1 ? iv / 100 : iv;
    const dayFactor = Math.max(1, daysToExpiry) / 365.0;
    const volMove = spot * safeIv * Math.sqrt(dayFactor);

    return [
      createBand(spot - 2 * volMove, spot - volMove, '2σ', true),
      createBand(spot - volMove, spot, '1σ', false),
      createBand(spot, spot + volMove, '1σ', false),
      createBand(spot + volMove, spot + 2 * volMove, '2σ', true)
    ];
  }, [effectiveSpot, iv, daysToExpiry, sdLevels]);

  // Let Highcharts determine optimal tick interval
  // Use tickAmount to specify approximate number of ticks for clean look

  // Chart Configuration
  const options: Highcharts.Options = {
    chart: {
      type: 'area',
      backgroundColor: '#ffffff',
      height: height,
      style: { fontFamily: 'Roboto, sans-serif' }
    },
    title: { text: undefined },
    credits: { enabled: false },

    legend: {
      align: 'right',
      verticalAlign: 'top',
      itemDistance: 20,
      symbolWidth: 15,
      y: -10,
      itemStyle: { fontSize: '13px', fontWeight: '500', color: '#333' }
    },

    xAxis: {
      gridLineWidth: 0,
      labels: {
        formatter: function () {
          return Highcharts.numberFormat(Number(this.value), 0, '.', ',');
        }
      },
      plotBands: plotBands,
      plotLines: [{
        color: '#4488ff',  // Blue like Dhan
        width: 2,
        value: effectiveSpot,
        dashStyle: 'Solid',  // Solid line like Dhan
        zIndex: 5,
        label: {
          text: '',  // Can add 'CMP' label if needed
          rotation: 0,
          y: -5
        }
      }]
    },

    yAxis: {
      title: { text: 'Profit/Loss', style: { color: '#666' } },
      gridLineDashStyle: 'Dot',
      gridLineColor: '#e6e6e6',
      startOnTick: true,
      endOnTick: true,
      // Fixed tick intervals like Dhan: 25k for indices, 15k for stocks
      tickPositioner: function () {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const axis = this as any;
        const dataMin = axis.dataMin ?? 0;
        const dataMax = axis.dataMax ?? 0;

        // Fixed intervals based on instrument type (Dhan style)
        // effectiveSpot is captured via closure
        const isIndex = effectiveSpot > 10000;
        const interval = isIndex ? 25000 : 15000;  // 25k for indices, 15k for stocks

        // Generate tick positions
        const positions: number[] = [];
        const start = Math.floor(dataMin / interval) * interval;
        const end = Math.ceil(dataMax / interval) * interval;
        for (let v = start; v <= end; v += interval) {
          positions.push(v);
        }
        return positions;
      },
      plotLines: [{
        color: '#888',
        width: 2,
        value: 0,
        zIndex: 3
      }],
      labels: {
        formatter: function () {
          const v = Number(this.value);
          if (Math.abs(v) >= 1000) return (v / 1000).toFixed(0) + 'k';
          return v.toString();
        }
      }
    },

    tooltip: {
      useHTML: true,
      backgroundColor: 'transparent',
      borderWidth: 0,
      shadow: false,
      shared: true,
      padding: 0,
      formatter: function () {
        const points = this.points || [];
        const xVal = this.x as number;

        const getVal = (name: string) => {
          const p = points.find(pt => pt.series.name === name);
          return p ? Number(p.y) : null;
        };

        const expiryVal = getVal('Expiry');
        const todayVal = getVal('Today');

        const pct = ((xVal - effectiveSpot) / effectiveSpot) * 100;
        const pctStr = `(${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%)`;

        const redColor = '#d32f2f';
        const greenColor = '#00B050';

        const expiryColor = (expiryVal || 0) >= 0 ? greenColor : redColor;
        const todayColor = (todayVal || 0) >= 0 ? greenColor : redColor;
        const priceColor = xVal >= effectiveSpot ? greenColor : redColor;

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
                
                ${expiryVal !== null ? `
                <div style="display:flex; justify-content:space-between; margin-bottom: 4px;">
                    <span>Expiry:</span>
                    <span style="font-weight: bold; color: ${expiryColor}">
                        ${expiryVal >= 0 ? '+' : ''}₹${expiryVal.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                    </span>
                </div>` : ''}
                
                ${todayVal !== null ? `
                <div style="display:flex; justify-content:space-between; margin-bottom: 8px;">
                    <span>Today:</span>
                    <span style="font-weight: bold; color: ${todayColor}">
                        ${todayVal >= 0 ? '+' : ''}₹${todayVal.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                    </span>
                </div>` : ''}
                
                <div style="font-size: 12px; color: #666; margin-bottom: 2px;">If price reaches</div>
                <div>
                  <span style="font-weight: bold; font-size: 14px; color: #333;">₹${xVal.toLocaleString()}</span>
                  <span style="color: ${priceColor}; margin-left: 4px;">${pctStr}</span>
                </div>
            </div>`;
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
      }
    },

    series: [
      {
        name: 'Expiry',
        data: expirySeries,
        type: 'area',
        lineWidth: 2.5,
        zones: [
          {
            value: 0,
            color: '#e53935',  // Red for loss (Dhan style)
            fillColor: {
              linearGradient: { x1: 0, y1: 0, x2: 0, y2: 1 },
              stops: [
                [0, 'rgba(229, 57, 53, 0.05)'],
                [1, 'rgba(229, 57, 53, 0.25)']  // Stronger red fill at bottom
              ]
            }
          },
          {
            color: '#43a047',  // Green for profit (Dhan style)
            fillColor: {
              linearGradient: { x1: 0, y1: 0, x2: 0, y2: 1 },
              stops: [
                [0, 'rgba(67, 160, 71, 0.35)'],  // Stronger green fill at top
                [1, 'rgba(67, 160, 71, 0.05)']
              ]
            }
          }
        ],
        threshold: 0,
        zIndex: 8
      },
      {
        name: 'Today',
        data: todaySeries,
        type: 'spline',
        color: '#3f51b5',  // Indigo blue like Dhan
        lineWidth: 2.5,
        dashStyle: 'Solid',
        zIndex: 10
      },
      {
        name: 'Target',
        data: targetSeries,
        type: 'spline',
        color: 'blue',
        dashStyle: 'ShortDash',
        visible: false,
        zIndex: 9
      }
    ]
  };

  // UI Styles
  const styles = {
    container: { fontFamily: 'Roboto, sans-serif', padding: '20px', backgroundColor: '#f9f9f9', borderRadius: '8px' },
    header: { display: 'flex', gap: '10px', marginBottom: '20px', alignItems: 'center' },
    button: {
      padding: '8px 16px',
      border: '1px solid #e0e0e0',
      borderRadius: '6px',
      background: 'white',
      cursor: 'pointer',
      fontSize: '14px',
      color: '#666',
      fontWeight: 500
    } as React.CSSProperties,
    activeButton: {
      color: '#5533ff',
      borderColor: '#5533ff',
      background: '#f0f0ff'
    },
    controlGroup: { marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '8px' },
    sdControl: {
      display: 'flex',
      alignItems: 'center',
      background: 'white',
      border: '1px solid #eee',
      borderRadius: '4px',
      padding: '2px'
    }
  };

  return (
    <div style={styles.container}>
      <div style={styles.header}>
        <button style={{ ...styles.button, ...styles.activeButton }}>Pay Off</button>

        {onUpdateExpiry && (
          <div style={styles.controlGroup}>
            <span style={{ color: '#666', fontSize: '14px' }}>SD (σ):</span>
            <div style={styles.sdControl}>
              <button
                onClick={() => onUpdateExpiry(Math.max(1, daysToExpiry - 1))}
                style={{ ...styles.button, border: 'none', padding: '4px 10px', fontSize: '16px', color: '#888' }}
              >
                −
              </button>
              <span style={{ fontWeight: 'bold', minWidth: '60px', textAlign: 'center', color: '#333' }}>
                {daysToExpiry} day{daysToExpiry !== 1 ? 's' : ''}
              </span>
              <button
                onClick={() => onUpdateExpiry(daysToExpiry + 1)}
                style={{ ...styles.button, border: 'none', padding: '4px 10px', fontSize: '16px', color: '#888' }}
              >
                +
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Show empty state if no data */}
      {chartData.length === 0 ? (
        <div style={{
          background: 'white',
          padding: '80px 20px',
          borderRadius: '8px',
          boxShadow: '0 2px 5px rgba(0,0,0,0.05)',
          textAlign: 'center',
          color: '#999'
        }}>
          <div style={{ fontSize: '18px', marginBottom: '10px', fontWeight: '600' }}>No Strategy Data</div>
          <div style={{ fontSize: '14px' }}>Add legs to your strategy to see the payoff chart</div>
        </div>
      ) : (
        <div style={{ background: 'white', padding: '10px', borderRadius: '8px', boxShadow: '0 2px 5px rgba(0,0,0,0.05)' }}>
          <HighchartsReact highcharts={Highcharts} options={options} />
        </div>
      )}
    </div>
  );
};

export default PayoffChart;