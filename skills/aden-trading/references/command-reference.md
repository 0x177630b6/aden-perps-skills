# ADEN Trading CLI — Command Reference

Base command: `.venv/bin/python trade.py`

## Market Data Commands

### markets
List all available perpetual markets.
```
trade.py markets
```
No arguments. Shows: Symbol, Base, Mark Price, Index Price, Open Interest, Funding Rate.

### price
Get current price and 24h stats for a symbol.
```
trade.py price <symbol>
```
- `symbol` (required): e.g. PERP_BTC_USDC
- Shows: mark_price, index_price, last_funding_rate, est_funding_rate, open_interest, 24h OHLCV

### orderbook
Show orderbook levels.
```
trade.py orderbook <symbol> [--depth N]
```
- `symbol` (required): e.g. PERP_BTC_USDC
- `--depth` (optional, default 10): number of levels to show
- Shows: Bid Qty, Bid Price, Ask Price, Ask Qty

### funding
Show funding rate details.
```
trade.py funding <symbol>
```
- `symbol` (required): e.g. PERP_ETH_USDC
- Shows: last_funding_rate, est_funding_rate, last_funding_rate_timestamp, next_funding_time, sum_unitary_funding

## Account Commands

### account
Show account info and holdings.
```
trade.py account
```
No arguments. Shows: account_id, account_mode, max_leverage, taker/maker fee rates, plus a Holdings table (Token, Holding, Frozen, Pending Short).

### positions
Show all open positions.
```
trade.py positions
```
No arguments. Shows: Symbol, Side (LONG/SHORT), Qty, Avg Price, Mark Price, Unrealized PnL, Liq. Price.

### position
Show position for a specific symbol.
```
trade.py position <symbol>
```
- `symbol` (required): e.g. PERP_BTC_USDC
- Shows: position_qty, average_open_price, mark_price, unrealized_pnl, unsettled_pnl, est_liq_price, cost_position, timestamp

### orders
Show orders.
```
trade.py orders [--symbol SYMBOL] [--status STATUS]
```
- `--symbol` (optional): filter by symbol
- `--status` (optional, default INCOMPLETE): filter by status
  - Values: NEW, INCOMPLETE, COMPLETED, FILLED, CANCELLED
- Shows: Order ID, Symbol, Side, Type, Price, Qty, Filled, Status

### trades
Show recent trade history.
```
trade.py trades [--symbol SYMBOL]
```
- `--symbol` (optional): filter by symbol
- Shows: Trade ID, Symbol, Side, Price, Qty, Fee, PnL

### leverage
Get current leverage setting for a symbol.
```
trade.py leverage <symbol>
```
- `symbol` (required): e.g. PERP_BTC_USDC
- Output: "Leverage for PERP_BTC_USDC: 5x"

## Trading Commands

### buy
Place a buy order.
```
trade.py buy <symbol> <quantity> [--price PRICE] [--type TYPE] [--reduce-only] [-y]
```
- `symbol` (required): e.g. PERP_BTC_USDC
- `quantity` (required): order quantity (e.g. 0.001)
- `--price` (optional): limit price (required for LIMIT orders)
- `--type` (optional, default MARKET): order type
  - Values: MARKET, LIMIT, IOC, FOK, POST_ONLY
- `--reduce-only` (optional): only reduce existing position
- `-y` / `--yes` (optional): skip confirmation prompt. **ALWAYS USE THIS FLAG** since Claude cannot interact with stdin.

### sell
Place a sell order. Same arguments as `buy`.
```
trade.py sell <symbol> <quantity> [--price PRICE] [--type TYPE] [--reduce-only] [-y]
```

### cancel
Cancel a specific order.
```
trade.py cancel <order_id> <symbol>
```
- `order_id` (required): numeric order ID
- `symbol` (required): symbol the order belongs to

### cancel-all
Cancel all open orders.
```
trade.py cancel-all [symbol]
```
- `symbol` (optional): if provided, only cancel orders for this symbol

### set-leverage
Set maximum account leverage.
```
trade.py set-leverage <leverage>
```
- `leverage` (required): integer value (1, 2, 3, 4, 5, or 10)

## Deposit & Withdraw Commands

Base command: `.venv/bin/python deposit.py`

### balance
Show wallet (on-chain) ETH & USDC balance + Orderly trading balance.
```
deposit.py balance
```
No arguments. Shows: Wallet Address, ETH balance, USDC balance, Orderly USDC balance.

### deposit
Deposit USDC from Arbitrum wallet into Orderly Network for trading.
```
deposit.py deposit <amount>
```
- `amount` (required): Amount of USDC to deposit (e.g. 50, 95.5)
- Flow: Checks balance → Approves USDC spend (if needed) → Gets deposit fee → Deposits to Vault
- Costs ETH gas (~0.00002 ETH for the deposit tx, plus ~0.00001 for approval if needed)
- Deposits take 1-2 minutes to appear in Orderly trading balance

### withdraw
Withdraw USDC from Orderly Network back to Arbitrum wallet.
```
deposit.py withdraw <amount>
```
- `amount` (required): Amount of USDC to withdraw (e.g. 50)
- Flow: Gets withdraw nonce → Submits signed withdrawal request via Orderly API
- Withdrawals take 1-24 hours to process

### status
Show Orderly account balance and recent deposit/withdrawal history.
```
deposit.py status
```
No arguments. Shows: Token holdings (with frozen amounts), Recent Transactions (last 5).

## Order Types

| Type | Description |
|------|-------------|
| MARKET | Execute immediately at best available price |
| LIMIT | Execute at specified price or better |
| IOC | Immediate-or-Cancel: fill what you can immediately, cancel the rest |
| FOK | Fill-or-Kill: fill entire order immediately or cancel entirely |
| POST_ONLY | Only add liquidity (maker order). Rejected if it would match immediately |

## Output Format

All commands use Rich library tables for formatted output. The output is human-readable with colored text:
- Green: BUY side, positive PnL, LONG positions
- Red: SELL side, negative PnL, SHORT positions
- Cyan: symbols and identifiers
- Yellow: warnings and empty states

## Configuration

Credentials in `config.ini`:
```ini
[keys]
orderly_key = ed25519:...
orderly_secret = ed25519:...
orderly_account_id = 0x...
orderly_testnet = False
wallet_secret = ...
wss_id = aden-trading-bot
```

### On-chain Details

- **Network**: Arbitrum One (Chain ID: 42161) / Arbitrum Sepolia (testnet: 421614)
- **USDC Contract**: `0xaf88d065e77c8cC2239327C5EDb3A432268e5831` (Native USDC, 6 decimals)
- **Vault Contract**: `0x816f722424B49Cf1275cc86DA9840Fbd5a6167e9` (Orderly Vault for deposits)
