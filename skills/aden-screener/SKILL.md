---
name: aden-screener
description: Scan ADEN perp markets for opportunities — funding farming, funding rates, biggest movers, open interest, combo signals, what to trade.
allowed-tools: Bash
---

# ADEN Market Screener

Scan all perpetual markets on ADEN (Orderly Network) for trading opportunities.

## Working Directory & Base Command

All commands must run from the project root (where `screener.py` lives). Find it relative to this skill file:

```bash
# This skill is at: <project>/skills/aden-screener/SKILL.md
# The script is at: <project>/screener.py
# cd to the project root before running commands

.venv/bin/python screener.py <command>
```

If installed via `cp -r skills/aden-screener ~/.claude/skills/`, the project root is wherever you cloned the repo.

## API Rate Limits

Orderly Network API: **10 requests/second per IP**. Each screener command makes 2-4 API calls internally. Wait a few seconds between consecutive screener commands.

## Commands

### scan — Full Market Overview
```bash
.venv/bin/python screener.py scan [--top N]
```
Shows all markets ranked by 24h volume. Default top 20.

Output columns: `Symbol | Price | 24h Chg | 24h Vol ($) | Open Interest | Funding (8h) | Fund APR`

### funding — Funding Rate Rankings
```bash
.venv/bin/python screener.py funding [--top N]
```
Shows markets ranked by absolute funding rate (most extreme first). Default top 20.

Output columns: `Symbol | Last (8h) | Est Next | APR | Direction | 24h Vol ($) | Strategy`

**Key insight**: Funding >0.03%/8h (>33% APR) is significant. Take the opposite side to collect.

### movers — Biggest Price Movers
```bash
.venv/bin/python screener.py movers [--top N] [--timeframe 1h|4h|24h|7d]
```
Shows markets ranked by absolute price change in the selected timeframe (default 24h).

Output columns: `Symbol | Price | 1h | 4h | 24h | 7d | 24h Vol ($)`

### oi — Open Interest Analysis
```bash
.venv/bin/python screener.py oi [--top N]
```
Shows long/short breakdown ranked by most imbalanced first. Markets with >65% one side are flagged as squeeze risk.

Output columns: `Symbol | Price | Long % | Short % | Bias | Total OI ($) | Signal`

### opportunities — Combined Signal Detection
```bash
.venv/bin/python screener.py opportunities [--top N]
```
Scores each market by stacking multiple signals. Default top 15. Markets with <$10k 24h volume are excluded.

Output columns: `# | Symbol | Price | 24h Chg | Funding | L/S Ratio | Score | Signals`

## Scoring System (opportunities command)

Scores range from **1 to ~12**. Each detected signal adds points:

| Signal | Condition | Points |
|--------|-----------|--------|
| Extreme funding | Rate >0.1%/8h | 3 |
| High funding | Rate >0.05%/8h | 2 |
| Moderate funding | Rate >0.03%/8h | 1 |
| Big mover | 24h change >5% | 2 |
| Notable mover | 24h change >3% | 1 |
| OI imbalance | >65% one side | 2 |
| **Combo: funding + OI** | Paying side is also crowded | 3 |
| Funding flip | Est rate flipping direction | 1 |

**How to read scores:**
- **1-2**: Mild signal, one indicator triggered. Not enough conviction alone.
- **3-4**: Moderate setup. Two indicators aligned. Worth monitoring.
- **5-6**: Strong setup. Multiple signals converging. Potential trade.
- **7+**: Very strong. Multiple signals + combo detected. Best opportunities.

## Combo Signals Explained

A combo signal fires when the funding rate and OI imbalance point the same direction. These are the highest-conviction setups because two independent forces are aligned:

**Example — Short squeeze setup:**
SOL funding is -0.08%/8h (shorts paying) AND OI shows 85% short. Shorts are crowded AND paying to hold their position. A price spike would trigger cascading liquidations as shorts get squeezed out. Trade: go long to collect funding AND ride the squeeze.

**Example — Long squeeze setup:**
XAU funding is +0.10%/8h (longs paying) AND OI shows 73% long. Longs are crowded and paying premium. A price drop would cascade. Trade: go short to collect funding AND profit from the unwind.

**Why combos are strongest:** Either signal alone has edge. Together, the paying side has a cost to hold AND is vulnerable to forced liquidation. The trade collects funding while positioned for the squeeze.

## How to Use This Data

### Funding farming
1. Run `screener.py funding` to find extreme rates
2. If funding is positive (longs paying), short to collect
3. If funding is negative (shorts paying), long to collect
4. Check volume — avoid markets with <$10k daily volume (can't exit)

### Momentum trading
1. Run `screener.py movers --timeframe 1h` for recent momentum
2. Big moves with high volume = strong trend
3. Big moves with low volume = potential fake-out

### Squeeze detection
1. Run `screener.py oi` to find crowded markets
2. >65% one side = squeeze risk
3. Combine with `screener.py funding` — if crowded side is also paying funding, squeeze is more likely

### Full opportunity scan
1. Run `screener.py opportunities` for the best combined setups
2. Score 5+ = strong opportunity with multiple signals
3. Always verify with price action before entering via aden-trading skill

## Automated Scanning (scheduled/cron)

When invoked by a cron or schedule to scan for opportunities:

1. Run `screener.py opportunities --top 5` to get the highest-scoring setups
2. If any market scores 5+, report it as a strong opportunity with full signal details
3. If no scores above threshold, report "No significant opportunities right now"
4. Optionally run `screener.py funding --top 5` to highlight the best funding farming rates

**Example scheduled prompt:**
```
Run the ADEN screener. If any market scores 5+ on opportunities, send me
the top 3 with their signals. Also show the top 3 funding rates above 30% APR.
If nothing interesting, just say "Markets quiet, no setups."
```

**Recommended scan intervals:**
- Opportunity scanning: every 4-8 hours (signals don't change that fast)
- Funding rate monitoring: every 8 hours (aligned with funding payment cycle)
- Momentum scanning during volatile markets: every 1-2 hours

**Workflow with aden-trading skill:**
1. Screener finds an opportunity (e.g. "SNX score 9, short squeeze setup")
2. Alert the user with the signal details
3. If user approves, switch to aden-trading skill to execute the trade
4. Set up position monitoring via scheduled checks

## Error Handling

### Empty results / "No significant opportunities"
Normal — it means no market currently has signals above the threshold. Markets are quiet.

### Connection timeout or API error
The Orderly Network API may be slow or temporarily down. Wait 30 seconds and retry. If persistent, check https://orderly.network for status.

### All markets showing 0 volume
Likely an API issue returning stale data. Retry once. If it persists, the API may be in maintenance.

### Very few markets returned
Orderly sometimes returns partial data under load. The screener still works — it just scores fewer markets. Retry for a full scan.

## Important Notes

- All data is **public** — no credentials needed
- Data is **real-time** from Orderly Network mainnet
- Markets with <$10k 24h volume are filtered from opportunities (too illiquid)
- APR calculations assume funding rate stays constant (it won't — use as a guide, not a guarantee)
- This is a screener, not a trading bot. Use aden-trading skill to execute trades after identifying opportunities.

For command details, see `references/command-reference.md`.
