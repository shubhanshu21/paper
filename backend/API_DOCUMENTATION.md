# API Documentation

This document outlines the API endpoints available in the Broker application backend, including their purpose, request payloads, and usage context within the frontend application.

## 1. Authentication (`/auth`)

**Used In:** `Login`, `Signup`, `Account`, `AccountSettings`

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/auth/register` | POST | Register a new user | `{"email": "...", "password": "...", "username": "...", "full_name": "..."}` | `{"access_token": "...", "user": {...}}` |
| `/auth/login` | POST | Authenticate user | `{"email": "...", "password": "..."}` or `{"username": "...", "password": "..."}` | `{"access_token": "...", "user": {...}}` |
| `/auth/refresh` | POST | Refresh access token | (Cookie: refresh_token) | `{"access_token": "..."}` |
| `/auth/me` | GET | Get current user (short) | - | `{"email", "username", "full_name", ...}` |
| `/auth/profile` | GET | Get user profile | - | `{"email", "username", "full_name", "avatar_url", ...}` |
| `/auth/profile` | PUT | Update profile | `{"full_name": "...", "username": "..."}` | `{"email", ...}` |
| `/auth/change-password` | POST | Change password | `{"current_password": "...", "new_password": "..."}` | `{"message": "..."}` |
| `/auth/preferences` | GET | Get preferences | - | `{"preferences": {...}}` |
| `/auth/preferences` | PUT | Update preferences | `{"preferences": {...}}` | `{"preferences": {...}}` |
| `/auth/avatar` | POST | Upload avatar | `Multipart/form-data` (file) | `{"avatar_url": "..."}` |
| `/auth/logout` | POST | Logout | - | `{"message": "Logged out"}` |

## 2. Market Data (`/market`)

**Used In:** `MarketOverview`, `InstrumentDetails`, `Dashboard`, `PlaceOrder`

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/market/indices` | GET | Major indices (Nifty, etc.) | - | `[{"symbol": "NIFTY 50", "value": 21000, ...}, ...]` |
| `/market/instruments` | GET | Get all instruments | `?exchange=NSE` (Optional) | `{"instruments": [...]}` |
| `/market/stocks` | GET | List stocks (paginated) | `?page=1&limit=50&sector=...` | `{"stocks": [...]}` |
| `/market/stocks/<symbol>` | GET | Stock details | - | `{"symbol", "companyName", "currentPrice", ...}` |
| `/market/stocks/<symbol>/quote` | GET | Stock quote | - | `{"symbol", "currentPrice", "changePercent"}` |
| `/market/stocks/<symbol>/historical`| GET | Historical data | `?days=90` | `{"history": [...]}` |
| `/market/search` | GET | Search stocks | `?q=query` | `{"stocks": [...]}` |
| `/market/top-gainers` | GET | Top gainers | `?limit=10` | `{"gainers": [...]}` |
| `/market/top-losers` | GET | Top losers | `?limit=10` | `{"losers": [...]}` |
| `/market/most-active` | GET | Most active stocks | `?limit=10` | `{"active": [...]}` |
| `/market/ltp` | POST | Batch LTP fetch | `{"symbols": ["INFY", "TCS"]}` | `{"data": {"INFY": 1500, ...}}` |
| `/market/ohlc` | POST | Batch OHLC fetch | `{"symbols": [...]}` | `{"data": {...}}` |
| `/market/quote` | POST | Batch Quote fetch | `{"symbols": [...]}` | `{"data": {...}}` |
| `/market/news` | GET | Market news | `?limit=10` | `{"news": [...]}` |

## 3. Orders (`/orders`)

**Used In:** `Orders`, `PlaceOrder`, `InstrumentDetails`

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/orders` | GET | List orders | `?status=...&limit=50` | `[{"orderId": 1, "symbol": "...", ...}, ...]` |
| `/orders` | POST | Place trade order | `{"symbol": "...", "quantity": 10, "side": "BUY", "orderType": "LIMIT", "price": 100}` | `{"orderId": 123, ...}` |
| `/orders/<order_id>` | GET | Get order details | - | Order Object |
| `/orders/<order_id>` | DELETE | Cancel order | - | `{"message": "Order canceled successfully"}` |
| `/orders/<order_id>` | PUT | Modify order | `{"quantity": 10, "limit_price": 105}` | Order Object |
| `/orders/validate` | POST | Validate order parameters | (Same as Place Order) | `{"valid": true, "message": "...", ...}` |
| `/orders/history` | GET | Trade history | `?days=30` | `[{"tradeId": 1, ...}]` |
| `/orders/history/export` | GET | Export history | `?format=json/csv` | File or JSON |
| `/orders/statistics` | GET | Order statistics | - | `{"totalOrders": 100, ...}` |
| `/orders/active` | GET | Get active orders | - | `[Order Objects...]` |
| `/orders/journal` | GET | Get journal entries | `?symbol=...&strategy=...` | `[TradeNote...]` |
| `/orders/trades/<order_id>/notes` | POST | Add/Update Note | `{"entry_reason": "...", "notes": "..."}` | TradeNote Object |

## 4. Positions (`/positions`)

**Used In:** `Positions`, `Dashboard`

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/positions` | GET | All open positions | - | `{"positions": [...], "summary": {...}}` |
| `/positions/closed` | GET | All closed positions | `?start=...&end=...` | `{"positions": [...]}` |
| `/positions/<id>` | GET | Position details | - | Position Object |
| `/positions/<id>/trades` | GET | Position's trades | - | `[Trade Objects...]` |
| `/positions/<id>/square-off` | POST | Square off position | - | `{"settlement": ...}` |
| `/positions/<id>/convert-to-delivery`| POST | Convert Intraday to Delivery| - | Result Object |
| `/positions/pnl/live` | GET | Live PnL | - | `{"items": [{"symbol": "...", "total_pnl": 100, ...}]}` |
| `/positions/pnl/breakdown` | GET | PnL Breakdown | - | `{"by_symbol": ..., "by_sector": ...}` |

## 5. Portfolio (`/portfolio`)

**Used In:** `Dashboard`, `Account`

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/portfolio` | GET | Full portfolio | `?portfolio_id=...` | `{"holdings": [...], "summary": {...}}` |
| `/portfolio/portfolios` | GET | List portfolios | - | `[{"id": "...", "portfolio_name": "..."}]` |
| `/portfolio/portfolios` | POST | Create portfolio | `{"portfolio_name": "..."}` | `{"id": "..."}` |
| `/portfolio/summary` | GET | Portfolio summary | `?portfolio_id=...` | `{"totalValue": 100000, ...}` |
| `/portfolio/holdings` | GET | All holdings | - | `[Holding Objects...]` |
| `/portfolio/holdings/<symbol>`| GET | Specific holding | - | Holding Object |
| `/portfolio/allocation` | GET | Asset allocation | - | `[{"symbol": "...", "allocation": 0.5}, ...]` |
| `/portfolio/performance` | GET | Performance history | `?days=30` | `[{"date": "...", "value": ...}]` |
| `/portfolio/analytics` | GET | Risk analytics | - | `{"sharpeRatio": ..., "volatility": ...}` |
| `/portfolio/benchmark-comparison`| GET | Benchmark vs Nifty | `?period=1M` | `{"chart_data": [...], "metrics": {...}}` |
| `/portfolio/reset` | POST | Reset portfolio | `{"start_balance": 100000}` | `{"message": "..."}` |
| `/portfolio/update-balance` | POST | Add/Update funds | `{"balance": 50000}` | `{"message": "..."}` |
| `/portfolio/export` | GET | PDF Report | `?format=pdf` | PDF File |

## 6. Option Chain & Options (`/option-chain`, `/options`)

**Used In:** `OptionChainPage`, `PlaceOrderProfessional`

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/option-chain/expiry-list` | POST | Get expiry dates | `{"symbol": "NIFTY"}` | `{"expiries": ["2023-...", ...]}` |
| `/option-chain/data` | POST | Get option chain | `{"symbol": "NIFTY", "expiry": "..."}` | `{"strikes": [...], "spot_price": ...}` |
| `/option-chain/search` | POST | Search underlying | `{"query": "NIF"}` | `{"results": [...]}` |
| `/options/chain/<symbol>` | GET | Get chain (GET variant) | `?expiry_date=...` | Chain Object |
| `/options/buy` | POST | Buy Option | `{"contract_symbol": "...", "num_lots": 1}` | Order Object |
| `/options/sell` | POST | Sell Option | `{"contract_symbol": "...", "num_lots": 1}` | Order Object |
| `/options/strategies` | GET | Avail. strategies | - | `{"strategies": [...]}` |
| `/options/strategies/execute` | POST | Execute strategy | `{"strategy_name": "...", "symbol": "...", ...}` | Strategy Object |
| `/options/risk-analysis` | GET | Greeks & Risk | - | `{"portfolio_greeks": {...}, ...}` |
| `/options/scanner` | GET | Scan options | `?min_iv=...&max_iv=...` | `{"by_iv": [...], ...}` |

## 7. Strategy Calculator (`/strategy`)

**Used In:** Strategy Tools (implied)

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/strategy/calculate-payoff` | POST | Payoff chart | `{"legs": [{"strike": 21000, "type": "CE", "action": "buy", ...}], "spot": 21000}` | `{"prices": [...], "pnl": [...], "max_profit": ...}` |
| `/strategy/calculate-greeks` | POST | Greeks calc | `{"legs": [...], "spot": ...}` | `{"total_delta": ..., "legs": [...]}` |
| `/strategy/build-strategy` | POST | Build standardized | `{"strategy_type": "iron_condor", "spot": ..., "option_chain": [...]}` | `{"payoff": {...}, "legs": [...]}` |

## 8. Watchlist (`/watchlist`)

**Used In:** `Watchlist`, `Dashboard`, `MarketOverview`

| Endpoint | Method | Description | Request Payload | Response |
|----------|--------|-------------|-----------------|----------|
| `/watchlist` | GET | Get watchlist | - | `[Stock Objects...]` |
| `/watchlist` | POST | Add stock | `{"symbol": "INFY"}` | `{"message": "..."}` |
| `/watchlist` | PUT | Update list | `{"symbols": ["INFY", "TCS"]}` | `{"message": "..."}` |
| `/watchlist/<symbol>` | DELETE | Remove stock | - | `{"message": "..."}` |
| `/watchlist/options` | GET | Options watchlist | - | `[Option Objects...]` |
| `/watchlist/options` | POST | Add option | `{"contract_symbol": "..."}` | `{"message": "..."}` |
| `/watchlist/alerts` | POST | Set alert | `{"symbol": "...", "alert_price": 100, "price_alert_condition": "ABOVE"}` | `{"message": "..."}` |
