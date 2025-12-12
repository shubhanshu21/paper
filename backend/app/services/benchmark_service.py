from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from app.services.nse_service import NseService
from app.models import PortfolioSnapshot
from app import db

class BenchmarkService:
    def __init__(self):
        self.dhan_service = NseService()

    def get_nifty_historical_data(self, period: str):
        today = datetime.now()
        from_date = None

        if period == "1M":
            from_date = today - timedelta(days=30)
        elif period == "3M":
            from_date = today - timedelta(days=90)
        elif period == "6M":
            from_date = today - timedelta(days=180)
        elif period == "1Y":
            from_date = today - timedelta(days=365)
        elif period == "YTD":
            from_date = datetime(today.year, 1, 1)
        elif period == "ALL":
            # For "ALL", we might need a very early date or handle it differently
            # For now, let's set a reasonable default or raise an error if not supported
            from_date = today - timedelta(days=5*365) # Example: 5 years
        else:
            raise ValueError("Invalid period specified")

        from_date_str = from_date.strftime('%Y-%m-%d')
        to_date_str = today.strftime('%Y-%m-%d')

        # Nifty symbol and exchange
        symbol = "NIFTY"
        exchange = "NSE"

        historical_data = self.dhan_service.get_historical_data(
            symbol=symbol,
            from_date=from_date_str,
            to_date=to_date_str,
            exchange=exchange
        )
        return historical_data

    def get_portfolio_snapshots(self, user_id: str, period: str):
        today = datetime.now()
        from_date = None

        if period == "1M":
            from_date = today - timedelta(days=30)
        elif period == "3M":
            from_date = today - timedelta(days=90)
        elif period == "6M":
            from_date = today - timedelta(days=180)
        elif period == "1Y":
            from_date = today - timedelta(days=365)
        elif period == "YTD":
            from_date = datetime(today.year, 1, 1)
        elif period == "ALL":
            # For "ALL", fetch all available snapshots for the user
            from_date = datetime(1900, 1, 1) # A very early date to get all
        else:
            raise ValueError("Invalid period specified")

        snapshots = PortfolioSnapshot.query.filter(
            PortfolioSnapshot.user_id == user_id,
            PortfolioSnapshot.snapshot_date >= from_date.date(),
            PortfolioSnapshot.snapshot_date <= today.date()
        ).order_by(PortfolioSnapshot.snapshot_date).all()

        return [snapshot.to_dict() for snapshot in snapshots]

    def get_benchmark_comparison_data(self, user_id: str, period: str):
        portfolio_snapshots = self.get_portfolio_snapshots(user_id, period)
        nifty_data = self.get_nifty_historical_data(period)

        # Align data by date
        portfolio_df = pd.DataFrame(portfolio_snapshots)
        if not portfolio_df.empty:
            portfolio_df['snapshot_date'] = pd.to_datetime(portfolio_df['snapshot_date'])
            portfolio_df = portfolio_df.set_index('snapshot_date')
            portfolio_df = portfolio_df['total_value'].resample('D').last().ffill().bfill()

        nifty_df = pd.DataFrame(nifty_data['candles'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
        if not nifty_df.empty:
            nifty_df['date'] = pd.to_datetime(nifty_df['date'])
            nifty_df = nifty_df.set_index('date')
            nifty_df = nifty_df['close'].resample('D').last().ffill().bfill()

        # Combine dataframes and calculate daily returns
        combined_df = pd.DataFrame({'portfolio_value': portfolio_df, 'nifty_close': nifty_df})
        combined_df = combined_df.dropna()

        if combined_df.empty or len(combined_df) < 2:
            return {
                "portfolio_snapshots": portfolio_snapshots,
                "nifty_historical_data": nifty_data,
                "metrics": {
                    "portfolio_returns": 0,
                    "nifty_returns": 0,
                    "correlation": 0,
                    "alpha": 0,
                    "beta": 0,
                    "outperformance_days": 0,
                    "underperformance_days": 0
                }
            }

        combined_df['portfolio_returns'] = combined_df['portfolio_value'].pct_change()
        combined_df['nifty_returns'] = combined_df['nifty_close'].pct_change()

        # Drop the first row which will have NaN for returns
        combined_df = combined_df.dropna()

        # Calculate metrics
        portfolio_returns = combined_df['portfolio_returns'].sum() # Cumulative return
        nifty_returns = combined_df['nifty_returns'].sum() # Cumulative return

        correlation = combined_df['portfolio_returns'].corr(combined_df['nifty_returns'])

        # Beta calculation (requires market returns and risk-free rate, simplifying for now)
        # Simplified beta: Cov(Rp, Rm) / Var(Rm)
        if combined_df['nifty_returns'].var() != 0:
            beta = combined_df['portfolio_returns'].cov(combined_df['nifty_returns']) / combined_df['nifty_returns'].var()
        else:
            beta = 0

        # Alpha calculation (simplified: portfolio return - (beta * market return))
        alpha = portfolio_returns - (beta * nifty_returns)

        outperformance_days = (combined_df['portfolio_returns'] > combined_df['nifty_returns']).sum()
        underperformance_days = (combined_df['portfolio_returns'] < combined_df['nifty_returns']).sum()

        metrics = {
            "portfolio_returns": portfolio_returns,
            "nifty_returns": nifty_returns,
            "correlation": correlation,
            "alpha": alpha,
            "beta": beta,
            "outperformance_days": outperformance_days,
            "underperformance_days": underperformance_days
        }

        # Prepare data for charting (date and normalized values)
        # Normalize to start at 100 for easier comparison on chart
        chart_data = []
        if not combined_df.empty:
            initial_portfolio_value = combined_df['portfolio_value'].iloc[0]
            initial_nifty_close = combined_df['nifty_close'].iloc[0]

            for index, row in combined_df.iterrows():
                chart_data.append({
                    "date": index.strftime('%Y-%m-%d'),
                    "portfolio_value": (row['portfolio_value'] / initial_portfolio_value) * 100,
                    "nifty_close": (row['nifty_close'] / initial_nifty_close) * 100,
                    "outperformed": row['portfolio_returns'] > row['nifty_returns']
                })

        return {
            "chart_data": chart_data,
            "metrics": metrics
        }
