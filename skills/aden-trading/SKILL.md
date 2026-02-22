---
name: aden-trading
description: Trade perps on ADEN exchange — buy, sell, positions, orders, prices, funding, leverage, deposit, withdraw, balance.
allowed-tools: Bash
---

# ADEN Trading

Trade perpetual futures on ADEN (Orderly Network) using the CLI tools.

## Working Directory & Base Commands

All commands must run from the project root (where `trade.py` lives). Find it relative to this skill file:

```bash
# This skill is at: <project>/skills/aden-trading/SKILL.md
# The scripts are at: <project>/trade.py, <project>/deposit.py
# cd to the project root before running commands

# Trading commands
.venv/bin/python trade.py <command>

# Deposit/withdraw commands
.venv/bin/python deposit.py <command>
```

If installed via `cp -r skills/aden-trading ~/.claude/skills/`, the project root is wherever you cloned the repo.

## Important Safety Rules

1. **Always confirm trades with the user** before executing buy/sell/cancel commands. Show the symbol, quantity, type, and price.
2. **Always use the `-y` flag** on buy/sell commands — Claude cannot interact with stdin confirmation prompts.
3. **Never place orders without explicit user intent.** If the user says "check BTC price", only run the price command, do NOT place an order.
4. **Double-check quantities.** A typo (1 BTC vs 0.001 BTC) can mean thousands of dollars difference.
5. **Confirm deposit/withdraw amounts** with the user before executing. These are on-chain transactions that cost ETH gas.

## API Rate Limits

Orderly Network API: **10 requests/second per IP**. Space out rapid-fire commands. Don't loop through all 98 markets individually — use bulk endpoints (`markets`, `screener.py`) instead.

## Symbol Resolution

Users say short names. Map them to Orderly symbols:

| User says | Symbol |
|-----------|--------|
| BTC, Bitcoin | PERP_BTC_USDC |
| ETH, Ethereum | PERP_ETH_USDC |
| SOL, Solana | PERP_SOL_USDC |
| BNB | PERP_BNB_USDC |
| XRP | PERP_XRP_USDC |
| DOGE | PERP_DOGE_USDC |
| LINK | PERP_LINK_USDC |
| AVAX | PERP_AVAX_USDC |
| ADA | PERP_ADA_USDC |
| SUI | PERP_SUI_USDC |
| APT | PERP_APT_USDC |
| LTC | PERP_LTC_USDC |
| BCH | PERP_BCH_USDC |
| HBAR | PERP_HBAR_USDC |
| HYPE | PERP_HYPE_USDC |
| ONDO | PERP_ONDO_USDC |
| ORDER | PERP_ORDER_USDC |
| TRX | PERP_TRX_USDC |
| SHIB, 1000SHIB | PERP_1000SHIB_USDC |

Stocks/indices: TSLA, NVDA, GOOGL, US500, USTECH100 also available as PERP_{TICKER}_USDC.

For the full list, consult `references/symbol-map.md` or run the `markets` command.

## Quick Reference

### Market Data (no credentials needed)

```bash
.venv/bin/python trade.py markets
.venv/bin/python trade.py price PERP_BTC_USDC
.venv/bin/python trade.py orderbook PERP_BTC_USDC --depth 20
.venv/bin/python trade.py funding PERP_ETH_USDC
```

### Account & Positions (credentials required)

```bash
.venv/bin/python trade.py account
.venv/bin/python trade.py positions
.venv/bin/python trade.py position PERP_BTC_USDC
.venv/bin/python trade.py orders
.venv/bin/python trade.py orders --symbol PERP_BTC_USDC --status FILLED
.venv/bin/python trade.py trades --symbol PERP_BTC_USDC
.venv/bin/python trade.py leverage PERP_BTC_USDC
.venv/bin/python trade.py set-leverage 5
```

### Deposit & Withdraw (on-chain USDC operations)

```bash
.venv/bin/python deposit.py balance
.venv/bin/python deposit.py deposit 50
.venv/bin/python deposit.py withdraw 50
.venv/bin/python deposit.py status
```

**Deposit flow**: approve USDC → get deposit fee → deposit to Vault contract. Costs ~0.00002 ETH gas.
**Withdraw flow**: Submits request via Orderly API. Takes 1-24 hours to process.
**Important**: Wallet needs both USDC (to deposit) and ETH (for gas fees, ~0.005 ETH is sufficient).

### Trading (credentials required, always confirm with user first)

```bash
# Market buy (always include -y)
.venv/bin/python trade.py buy PERP_BTC_USDC 0.001 -y

# Market sell
.venv/bin/python trade.py sell PERP_ETH_USDC 0.01 -y

# Limit buy
.venv/bin/python trade.py buy PERP_BTC_USDC 0.001 --type LIMIT --price 65000 -y

# Limit sell
.venv/bin/python trade.py sell PERP_SOL_USDC 1.0 --type LIMIT --price 100 -y

# Close a position (reduce-only)
.venv/bin/python trade.py sell PERP_BTC_USDC 0.001 --reduce-only -y

# Cancel order
.venv/bin/python trade.py cancel 12345678 PERP_BTC_USDC

# Cancel all orders
.venv/bin/python trade.py cancel-all
.venv/bin/python trade.py cancel-all PERP_BTC_USDC
```

## Common Workflows

### Check price and trade

1. Run `trade.py price PERP_BTC_USDC` to get current price
2. Show the price to the user
3. If user confirms they want to trade, run `trade.py buy/sell PERP_BTC_USDC <qty> -y`
4. Show the order result

### Monitor positions

1. Run `trade.py positions` to see all open positions
2. For details on one: `trade.py position PERP_BTC_USDC`
3. Check unrealized PnL, liquidation price, and mark price
4. If user wants to close: `trade.py sell/buy <symbol> <qty> --reduce-only -y`

### Market scan

1. Run `trade.py markets` for an overview of all markets
2. Check specific prices with `trade.py price <symbol>`
3. Compare funding rates with `trade.py funding <symbol>`

### Fund account for trading

1. Run `deposit.py balance` to check wallet USDC + ETH and Orderly USDC balances
2. If wallet has USDC but Orderly is empty: `deposit.py deposit <amount>` (confirm amount with user)
3. Wait ~1-2 minutes for deposit to process
4. Verify with `deposit.py status` or `trade.py account`

### Withdraw funds

1. Run `deposit.py status` to see available Orderly balance
2. Confirm there are no open positions that need the margin
3. Run `deposit.py withdraw <amount>` (confirm amount with user)
4. Withdrawals take 1-24 hours to process to the wallet

### Automated position monitoring (scheduled/cron)

When invoked by a cron or schedule to check on a position:

1. Run `trade.py positions` to see if any positions are open
2. If no positions, report "No open positions" and stop
3. For each position, run `trade.py position <symbol>` and `trade.py funding <symbol>`
4. Report: symbol, side, size, entry price, current mark price, unrealized PnL, distance to liquidation, current funding rate
5. Check exit rules if provided in the prompt (e.g. stop loss threshold, funding flip, max hold time)
6. If an exit rule triggers: close the position with `trade.py sell/buy <symbol> <qty> --reduce-only -y` and report what happened
7. If no exit rules trigger: report status and confirm position is healthy

**Example scheduled prompt:**
```
Check my ADEN position. Report PnL, distance to liquidation, and current
funding rate. If unrealized loss exceeds $8, close the position with
--reduce-only. If funding rate flipped direction, alert me.
```

**Recommended check intervals:**
- Funding farming (stable assets like XAU): every 4 hours
- Directional trades on majors (BTC, ETH, SOL): every 30-60 minutes
- Altcoin or high-leverage positions: every 15 minutes

## Error Handling

### "config.ini not found"
Credentials are missing. Run `setup_account.py` to create an account, or copy `config.ini.example` to `config.ini` and fill in credentials.

### "Error" on buy/sell
Common causes:
- **Insufficient balance**: Check `trade.py account` for available USDC
- **Invalid quantity**: Each market has minimum order sizes (typically 0.001 for BTC, 0.01 for ETH)
- **Price out of range**: For limit orders, price must be within a reasonable range of mark price

### "Insufficient USDC" on deposit
The wallet doesn't have enough USDC on Arbitrum. Check `deposit.py balance` — the user needs to bridge/send USDC to the wallet address.

### "Insufficient ETH" or transaction fails
On-chain operations (deposit, approve) need ETH for gas. The wallet needs ~0.005 ETH minimum on Arbitrum One.

### Deposit not showing in Orderly
Deposits take 1-2 minutes to process. Run `deposit.py status` to check. If still pending after 5 minutes, the deposit may have failed on-chain.

### Connection timeout
The Orderly Network API may be slow. Retry the command.

## Domain Knowledge

- **Long** = buy (profit when price goes up)
- **Short** = sell (profit when price goes down)
- **Funding rate**: Paid every 8 hours. Positive = longs pay shorts. Negative = shorts pay longs.
- **Leverage**: Amplifies gains AND losses. Higher leverage = higher liquidation risk. Default max is 10x.
- **Liquidation price**: The price at which your position is automatically closed to prevent further losses.
- **Reduce-only**: An order that can only reduce an existing position, not open a new one. Use for closing positions.
- **Mark price**: Fair price used for liquidation and PnL calculations.
- **Index price**: Spot price aggregated from multiple exchanges.

For full command details, see `references/command-reference.md`.
