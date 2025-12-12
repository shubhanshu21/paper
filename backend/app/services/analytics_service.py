import numpy as np

class AnalyticsService:
    @staticmethod
    def calculate_sharpe_ratio(returns, risk_free_rate=0.06):
        # Excess return = portfolio_return - risk_free_rate
        excess_returns = [r - risk_free_rate for r in returns]
        
        # Calculate volatility (standard deviation of returns)
        volatility = np.std(returns)
        
        # Sharpe = excess_return / volatility
        if volatility == 0:
            return 0.0  # Avoid division by zero
        
        sharpe_ratio = np.mean(excess_returns) / volatility
        
        # Annualize the Sharpe ratio (assuming daily returns)
        # Typically, Sharpe ratio is annualized by multiplying by sqrt(trading_days)
        # For daily data, this is sqrt(252)
        annualized_sharpe_ratio = sharpe_ratio * np.sqrt(252)
        
    @staticmethod
    def calculate_volatility(portfolio_values):
        # Calculate daily returns
        returns = np.diff(portfolio_values) / portfolio_values[:-1]
        
        # Standard deviation of returns
        std_dev = np.std(returns)
        
        # Annualize: std * sqrt(252)
        annualized_volatility = std_dev * np.sqrt(252)
        
        return annualized_volatility

    @staticmethod
    def calculate_max_drawdown(portfolio_values):
        if not portfolio_values:
            return 0.0

        portfolio_values = np.array(portfolio_values)
        
        # Track running maximum
        running_max = np.maximum.accumulate(portfolio_values)
        
        # Calculate drawdown at each point
        drawdown = (running_max - portfolio_values) / running_max
        
        # Return maximum drawdown percentage
        max_drawdown = np.max(drawdown)
        
        return max_drawdown

    @staticmethod
    def calculate_beta(portfolio_returns, nifty_returns):
        # Ensure inputs are numpy arrays
        portfolio_returns = np.array(portfolio_returns)
        nifty_returns = np.array(nifty_returns)

        # Calculate covariance between portfolio and nifty returns
        covariance_matrix = np.cov(portfolio_returns, nifty_returns)
        covariance_portfolio_nifty = covariance_matrix[0, 1]

        # Calculate variance of nifty returns
        variance_nifty = np.var(nifty_returns)

        # Calculate beta
        if variance_nifty == 0:
            return 0.0  # Avoid division by zero

        beta = covariance_portfolio_nifty / variance_nifty
        
        return beta

    @staticmethod
    def calculate_diversification_score(holdings):
        if not holdings:
            return 0.0

        total_value = sum(holdings)
        if total_value == 0:
            return 0.0

        # Calculate weights
        weights = [h / total_value for h in holdings]

        # Herfindahl index: sum of squared weights
        hhi = sum(w**2 for w in weights)

        # Score = (1 - HHI) * 100
        score = (1 - hhi) * 100
        
        return score