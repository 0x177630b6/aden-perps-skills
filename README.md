# ADEN Trading Bot

CLI tools for trading perpetual futures on [ADEN](https://aden.io) via the [Orderly Network](https://orderly.network) protocol.

## Overview

ADEN is a decentralized perpetual futures exchange built on Orderly Network. This toolkit provides three CLI scripts:

- **`trade.py`** — Trade execution, positions, orders, market data
- **`screener.py`** — Market scanner for finding opportunities (funding, movers, OI, combos)
- **`deposit.py`** — Deposit/withdraw USDC between Arbitrum wallet and Orderly Network

All trading goes through Orderly Network's REST API with ADEN as the broker (`broker_id: aden`). Authentication uses ed25519 key pairs for API request signing.

## Quick Start

### 1. Set Up the Environment

```bash
python3 -m venv .venv
.venv/bin/pip install orderly-evm-connector requests rich web3
```

### 2. Create an Account

```bash
# Testnet (default, recommended for testing)
.venv/bin/python setup_account.py --testnet

# Mainnet (real funds)
.venv/bin/python setup_account.py --mainnet
```

This will:
1. Generate a new EVM wallet (Arbitrum)
2. Generate ed25519 API keys for Orderly Network
3. Register the account on Orderly Network via ADEN broker
4. Write all credentials to `config.ini`

**Important:** The script prints your wallet address and private key. Save the private key — it's stored in `config.ini` but you should have a backup.

### 3. Fund Your Account

Send **USDC** and **ETH** to your wallet address on **Arbitrum One**:
- **USDC** (native, not bridged) — this is your trading collateral
- **ETH** — for gas fees (~0.005 ETH is enough for many transactions)

You can find your wallet address by running:
```bash
.venv/bin/python deposit.py balance
```

Then deposit USDC into Orderly Network for trading:
```bash
# Deposit USDC from wallet into Orderly
.venv/bin/python deposit.py deposit 50

# Verify it arrived (may take 1-2 minutes)
.venv/bin/python deposit.py status
```

**Note:** Only native USDC on Arbitrum is supported. Not USDT, not bridged USDC.

### 4. Scan for Opportunities

```bash
# Full market scan
.venv/bin/python screener.py scan

# Find best funding farming rates
.venv/bin/python screener.py funding

# Biggest price movers
.venv/bin/python screener.py movers

# Open interest imbalances
.venv/bin/python screener.py oi

# Combined signals — best setups ranked by score
.venv/bin/python screener.py opportunities
```

### 5. Trade

```bash
# Check price
.venv/bin/python trade.py price PERP_BTC_USDC

# Buy 0.001 BTC (market order)
.venv/bin/python trade.py buy PERP_BTC_USDC 0.001 -y

# Check position
.venv/bin/python trade.py positions

# Close position
.venv/bin/python trade.py sell PERP_BTC_USDC 0.001 --reduce-only -y
```

## Commands

### trade.py — Trading & Market Data

#### Market Data (no credentials required)

| Command | Description | Example |
|---------|-------------|---------|
| `markets` | List all available perp markets | `trade.py markets` |
| `price` | Get current price for a symbol | `trade.py price PERP_BTC_USDC` |
| `orderbook` | Show orderbook (top N levels) | `trade.py orderbook PERP_BTC_USDC --depth 20` |
| `funding` | Show funding rate info | `trade.py funding PERP_ETH_USDC` |

#### Account (credentials required)

| Command | Description | Example |
|---------|-------------|---------|
| `account` | Show account info & balances | `trade.py account` |
| `positions` | Show all open positions | `trade.py positions` |
| `position` | Show position for a symbol | `trade.py position PERP_BTC_USDC` |
| `orders` | Show orders (open by default) | `trade.py orders --status FILLED` |
| `trades` | Show recent trade history | `trade.py trades --symbol PERP_BTC_USDC` |
| `leverage` | Get leverage setting | `trade.py leverage PERP_BTC_USDC` |

#### Trading (credentials required)

| Command | Description | Example |
|---------|-------------|---------|
| `buy` | Place a buy order | `trade.py buy PERP_BTC_USDC 0.001 -y` |
| `sell` | Place a sell order | `trade.py sell PERP_ETH_USDC 0.01 --type LIMIT --price 3500 -y` |
| `cancel` | Cancel a specific order | `trade.py cancel 123456 PERP_BTC_USDC` |
| `cancel-all` | Cancel all open orders | `trade.py cancel-all PERP_BTC_USDC` |
| `set-leverage` | Set max leverage | `trade.py set-leverage 5` |

#### Order Options

```
--price PRICE     Limit price (required for LIMIT orders)
--type TYPE       Order type: MARKET (default), LIMIT, IOC, FOK, POST_ONLY
--reduce-only     Close position only, don't open new
-y, --yes         Skip confirmation prompt
```

### screener.py — Market Scanner

All screener commands are public (no credentials needed) and scan all 98 markets on Orderly Network.

| Command | Description | Example |
|---------|-------------|---------|
| `scan` | Full market overview (price, vol, OI, funding) | `screener.py scan --top 10` |
| `funding` | Rank by funding rate with APR and strategy | `screener.py funding --top 10` |
| `movers` | Biggest price movers across timeframes | `screener.py movers --timeframe 1h` |
| `oi` | Open interest long/short analysis | `screener.py oi --top 10` |
| `opportunities` | Combined signal scoring | `screener.py opportunities` |

#### Screener Options

```
--top N              Number of markets to show (default 15-20)
--timeframe TF       Sort movers by: 1h, 4h, 24h (default), 7d
```

#### Signal Scoring (opportunities command)

| Signal | Condition | Points |
|--------|-----------|--------|
| Extreme funding | Rate >0.1%/8h | 3 |
| High funding | Rate >0.05%/8h | 2 |
| OI imbalance | >65% one side | 2 |
| Big mover | 24h change >5% | 2 |
| Combo: funding + OI | Paying side is also crowded | 3 |
| Funding flip | Est rate flipping direction | 1 |

### deposit.py — Wallet & Balance Management

| Command | Description | Example |
|---------|-------------|---------|
| `balance` | Show wallet ETH/USDC + Orderly balance | `deposit.py balance` |
| `deposit` | Deposit USDC into Orderly for trading | `deposit.py deposit 50` |
| `withdraw` | Withdraw USDC from Orderly to wallet | `deposit.py withdraw 50` |
| `status` | Orderly balance + recent tx history | `deposit.py status` |

## Automated Monitoring

These tools are designed to work with scheduled/cron invocations for position monitoring and opportunity scanning.

### Position Monitoring

When you have an open position, schedule periodic checks:

```
Check my ADEN position. Report PnL, distance to liquidation, and current
funding rate. If unrealized loss exceeds $X, close the position with
--reduce-only. If funding rate flipped direction, alert me.
```

**Recommended intervals:**
- Funding farming (low volatility): every 4 hours
- Directional trades: every 30-60 minutes
- High leverage positions: every 15 minutes

### Opportunity Scanning

Schedule periodic scans to catch new setups:

```
Run the ADEN screener opportunities command. If any market scores 5+,
send me the details. Otherwise, just say "no opportunities".
```

**Recommended interval:** every 4-8 hours

### Exit Rules

Define automated exit conditions:

```
Check my ADEN position. Close it if ANY of these are true:
- Unrealized loss > $8 (stop loss)
- Funding rate flipped to the opposite direction
- Position has been open > 24 hours
Use --reduce-only flag when closing.
```

## Claude Code Skills

This project includes [Claude Code Skills](https://docs.anthropic.com/en/docs/claude-code/skills) — instruction sets that teach AI agents how to use these tools.

```
skills/
  aden-trading/              # Trading, positions, orders, deposit/withdraw
    SKILL.md                 # Main skill instructions
    references/
      command-reference.md   # Full CLI reference
      symbol-map.md          # Symbol alias → Orderly symbol mapping
  aden-screener/             # Market scanning, opportunity detection
    SKILL.md                 # Main skill instructions
    references/
      command-reference.md   # Full CLI reference
```

### Installing Skills

Copy the skills to your Claude Code skills directory:

```bash
# Copy both skills
cp -r skills/aden-trading ~/.claude/skills/
cp -r skills/aden-screener ~/.claude/skills/
```

Once installed, Claude Code will automatically use the right skill when you ask about trading, prices, positions, market scans, funding rates, etc.

### What Each Skill Does

- **aden-trading** — Activated when you mention trading, buying, selling, positions, orders, prices, deposits, withdrawals. Includes safety rules, symbol resolution, workflows, and scheduled monitoring instructions.
- **aden-screener** — Activated when you ask about market overview, opportunities, funding rates, movers, or what to trade. Includes automated scanning workflows for cron/scheduled use.

## Configuration

Credentials are stored in `config.ini` (auto-generated by `setup_account.py`):

```ini
[keys]
orderly_key = ed25519:YOUR_ORDERLY_KEY
orderly_secret = ed25519:YOUR_ORDERLY_SECRET
orderly_account_id = 0xYOUR_ACCOUNT_ID
orderly_testnet = False
wallet_secret = YOUR_WALLET_PRIVATE_KEY
wss_id = aden-trading-bot
```

See `config.ini.example` for the template.

## File Structure

```
trading-bot/
  trade.py              # Trading CLI — orders, positions, market data
  screener.py           # Market scanner — funding, movers, OI, opportunities
  deposit.py            # Wallet management — deposit, withdraw, balance
  setup_account.py      # One-time account registration
  config.ini            # Your credentials (git-ignored)
  config.ini.example    # Credential template
  .venv/                # Python virtual environment
  skills/
    aden-trading/       # Claude Code skill for trading
    aden-screener/      # Claude Code skill for screening
```

## Technical Details

- **Exchange:** ADEN (decentralized perp futures)
- **Protocol:** Orderly Network REST API
- **Broker ID:** `aden`
- **Chain:** Arbitrum One (mainnet: 42161) / Arbitrum Sepolia (testnet: 421614)
- **Vault:** `0x816f722424B49Cf1275cc86DA9840Fbd5a6167e9` (USDC deposits)
- **Auth:** ed25519 key signing for API requests, EIP-712 wallet signatures for on-chain ops
- **Dependencies:** `orderly-evm-connector`, `requests`, `rich`, `web3`
- **Python:** 3.12+
