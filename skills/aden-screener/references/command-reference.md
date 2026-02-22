# ADEN Screener CLI — Command Reference

Base command: `.venv/bin/python screener.py`

## Commands

### scan
Full market scan showing key metrics for all markets.
```
screener.py scan [--top N]
```
- `--top` (optional, default 20): Number of markets to show
- Sorted by: 24h volume (highest first)
- Shows: Symbol, Price, 24h Change, 24h Volume ($), Open Interest, Funding (8h), Fund APR

### funding
Rank all markets by funding rate — find funding farming opportunities.
```
screener.py funding [--top N]
```
- `--top` (optional, default 20): Number of markets to show
- Sorted by: Absolute funding rate (most extreme first)
- Shows: Symbol, Last 8h Rate, Estimated Next Rate, APR, Direction (Longs/Shorts pay), 24h Volume, Strategy

### movers
Rank all markets by price change across multiple timeframes.
```
screener.py movers [--top N] [--timeframe TF]
```
- `--top` (optional, default 20): Number of markets to show
- `--timeframe` (optional, default "24h"): Sort by timeframe. Values: `1h`, `4h`, `24h`, `7d`
- Sorted by: Absolute price change in selected timeframe
- Shows: Symbol, Price, 1h/4h/24h/7d changes, 24h Volume

### oi
Open interest analysis — long/short ratios and imbalances.
```
screener.py oi [--top N]
```
- `--top` (optional, default 20): Number of markets to show
- Sorted by: Most imbalanced (lopsided long/short ratio) first
- Shows: Symbol, Price, Long %, Short %, Bias, Total OI ($), Signal

### opportunities
Combined signal detection — scores markets based on multiple aligned signals.
```
screener.py opportunities [--top N]
```
- `--top` (optional, default 15): Number of opportunities to show
- Sorted by: Score (highest first)
- Shows: Symbol, Price, 24h Change, Funding, L/S Ratio, Score, Signals
- Filters out: Markets with <$10k 24h volume

## Signal Scoring (opportunities command)

| Signal | Condition | Points |
|--------|-----------|--------|
| Extreme funding | Rate >0.1%/8h | 3 |
| High funding | Rate >0.05%/8h | 2 |
| Moderate funding | Rate >0.03%/8h | 1 |
| Big mover | 24h change >5% | 2 |
| Notable mover | 24h change >3% | 1 |
| OI imbalance | >65% one side | 2 |
| Combo: funding + OI | Paying side is also crowded | 3 |
| Funding flip | Est rate flipping direction | 1 |

## Data Sources

All data comes from Orderly Network public API endpoints:
- `get_futures_info_for_all_markets()` — Prices, OI, volume, funding
- `get_predicted_funding_rate_for_all_markets()` — Funding rates (last + estimated)
- `get_market_info_price_changes()` — Multi-timeframe price data
- `get_market_info_traders_open_interests()` — Long/short OI breakdown

No authentication required. Rate limit: 10 requests/second per IP.
