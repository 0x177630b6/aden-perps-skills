#!/usr/bin/env python3
"""
ADEN Market Screener — Scan all perpetual markets for trading opportunities.

Usage:
    ./screener.py scan                  — Full market scan (price, volume, OI, funding)
    ./screener.py funding               — Rank by funding rate (highest APR first)
    ./screener.py movers                — Rank by price change (biggest movers)
    ./screener.py oi                    — Open interest analysis (long/short ratio)
    ./screener.py opportunities         — Combined signal detection
"""

import argparse
import sys
import os

VENV_SITE = os.path.join(os.path.dirname(__file__), ".venv", "lib", "python3.12", "site-packages")
if os.path.isdir(VENV_SITE):
    sys.path.insert(0, VENV_SITE)

from orderly_evm_connector.rest import Rest as Client
from rich.console import Console
from rich.table import Table
from rich import box

console = Console()


def get_client():
    return Client(
        orderly_key="", orderly_secret="", orderly_account_id="",
        orderly_testnet=False, timeout=10,
    )


def short_symbol(symbol):
    """PERP_BTC_USDC -> BTC"""
    parts = symbol.split("_")
    return parts[1] if len(parts) >= 3 else symbol


def fmt(val, decimals=2):
    if val is None:
        return "—"
    try:
        return f"{float(val):,.{decimals}f}"
    except (ValueError, TypeError):
        return str(val)


def pct_change(current, previous):
    """Calculate percentage change."""
    if not previous or not current:
        return None
    try:
        return (float(current) - float(previous)) / float(previous)
    except (ValueError, TypeError, ZeroDivisionError):
        return None


def fmt_pct(val, with_sign=True):
    if val is None:
        return "—"
    try:
        v = float(val) * 100
        if with_sign:
            return f"{v:+.2f}%"
        return f"{v:.2f}%"
    except (ValueError, TypeError):
        return str(val)


def color_pct(val):
    """Return colored percentage string."""
    if val is None:
        return "[dim]—[/dim]"
    v = float(val) * 100
    color = "green" if v > 0 else "red" if v < 0 else "white"
    return f"[{color}]{v:+.2f}%[/{color}]"


def funding_apr(rate_8h):
    """Convert 8h funding rate to annualized percentage."""
    if rate_8h is None:
        return None
    return float(rate_8h) * 3 * 365


# ── Commands ──

def cmd_scan(args):
    """Full market scan with key metrics."""
    client = get_client()

    futures = client.get_futures_info_for_all_markets()
    rows = futures.get("data", {}).get("rows", [])

    prices = client.get_market_info_price_changes()
    price_rows = prices.get("data", {}).get("rows", [])
    price_map = {r["symbol"]: r for r in price_rows}

    # Filter to only USDC perps, sort by 24h volume
    rows = [r for r in rows if r.get("symbol", "").endswith("_USDC")]
    rows.sort(key=lambda x: float(x.get("24h_amount", 0) or 0), reverse=True)

    if args.top:
        rows = rows[:args.top]

    table = Table(title="Market Scan", box=box.SIMPLE_HEAVY)
    table.add_column("Symbol", style="cyan")
    table.add_column("Price", justify="right")
    table.add_column("24h Chg", justify="right")
    table.add_column("24h Vol ($)", justify="right")
    table.add_column("Open Interest", justify="right")
    table.add_column("Funding (8h)", justify="right")
    table.add_column("Fund APR", justify="right")

    for r in rows:
        symbol = r.get("symbol", "")
        price_data = price_map.get(symbol, {})
        chg_24h = pct_change(price_data.get("last_price"), price_data.get("24h"))

        fr = r.get("last_funding_rate")
        apr = funding_apr(fr)

        table.add_row(
            short_symbol(symbol),
            fmt(r.get("mark_price")),
            color_pct(chg_24h),
            fmt(r.get("24h_amount"), 0),
            fmt(r.get("open_interest"), 0),
            color_pct(fr),
            f"[{'green' if apr and apr > 0 else 'red'}]{fmt(apr, 1)}%[/{'green' if apr and apr > 0 else 'red'}]" if apr is not None else "[dim]—[/dim]",
        )

    console.print(table)
    console.print(f"[dim]{len(rows)} markets shown (sorted by 24h volume)[/dim]")


def cmd_funding(args):
    """Rank markets by funding rate — find funding farming opportunities."""
    client = get_client()

    funding = client.get_predicted_funding_rate_for_all_markets()
    rows = funding.get("data", {}).get("rows", [])

    futures = client.get_futures_info_for_all_markets()
    fut_rows = futures.get("data", {}).get("rows", [])
    fut_map = {r["symbol"]: r for r in fut_rows}

    rows = [r for r in rows if r.get("symbol", "").endswith("_USDC")]

    # Sort by absolute funding rate (most extreme first)
    rows.sort(key=lambda x: abs(float(x.get("last_funding_rate", 0) or 0)), reverse=True)

    if args.top:
        rows = rows[:args.top]

    table = Table(title="Funding Rate Rankings", box=box.SIMPLE_HEAVY)
    table.add_column("Symbol", style="cyan")
    table.add_column("Last (8h)", justify="right")
    table.add_column("Est Next", justify="right")
    table.add_column("APR", justify="right")
    table.add_column("Direction", justify="center")
    table.add_column("24h Vol ($)", justify="right")
    table.add_column("Strategy", justify="left")

    for r in rows:
        symbol = r.get("symbol", "")
        last_fr = r.get("last_funding_rate")
        est_fr = r.get("est_funding_rate")
        apr = funding_apr(last_fr)
        fut = fut_map.get(symbol, {})

        if last_fr is not None and float(last_fr) > 0:
            direction = "[green]Longs pay[/green]"
            strategy = "[green]Short to collect[/green]"
        elif last_fr is not None and float(last_fr) < 0:
            direction = "[red]Shorts pay[/red]"
            strategy = "[red]Long to collect[/red]"
        else:
            direction = "[dim]Neutral[/dim]"
            strategy = "[dim]—[/dim]"

        apr_color = "green" if apr and abs(apr) > 0.1 else "yellow" if apr and abs(apr) > 0.05 else "dim"

        table.add_row(
            short_symbol(symbol),
            color_pct(last_fr),
            color_pct(est_fr),
            f"[{apr_color}]{fmt(abs(apr) * 100 if apr else 0, 1)}%[/{apr_color}]",
            direction,
            fmt(fut.get("24h_amount", 0), 0),
            strategy,
        )

    console.print(table)
    console.print()
    console.print("[dim]Funding is paid every 8 hours. Positive = longs pay shorts. APR assumes rate stays constant.[/dim]")
    console.print("[dim]Strategy: go opposite to the paying side to collect funding.[/dim]")


def cmd_movers(args):
    """Rank by price change across multiple timeframes."""
    client = get_client()

    prices = client.get_market_info_price_changes()
    rows = prices.get("data", {}).get("rows", [])

    futures = client.get_futures_info_for_all_markets()
    fut_rows = futures.get("data", {}).get("rows", [])
    fut_map = {r["symbol"]: r for r in fut_rows}

    rows = [r for r in rows if r.get("symbol", "").endswith("_USDC")]

    # Calculate percentage changes
    for r in rows:
        last = r.get("last_price")
        r["chg_1h"] = pct_change(last, r.get("1h"))
        r["chg_4h"] = pct_change(last, r.get("4h"))
        r["chg_24h"] = pct_change(last, r.get("24h"))
        r["chg_7d"] = pct_change(last, r.get("7d"))

    # Sort by the requested timeframe
    tf = args.timeframe or "24h"
    sort_key = f"chg_{tf}"
    rows.sort(key=lambda x: abs(float(x.get(sort_key, 0) or 0)), reverse=True)

    if args.top:
        rows = rows[:args.top]

    table = Table(title=f"Biggest Movers (sorted by {tf})", box=box.SIMPLE_HEAVY)
    table.add_column("Symbol", style="cyan")
    table.add_column("Price", justify="right")
    table.add_column("1h", justify="right")
    table.add_column("4h", justify="right")
    table.add_column("24h", justify="right")
    table.add_column("7d", justify="right")
    table.add_column("24h Vol ($)", justify="right")

    for r in rows:
        symbol = r.get("symbol", "")
        fut = fut_map.get(symbol, {})
        table.add_row(
            short_symbol(symbol),
            fmt(r.get("last_price")),
            color_pct(r.get("chg_1h")),
            color_pct(r.get("chg_4h")),
            color_pct(r.get("chg_24h")),
            color_pct(r.get("chg_7d")),
            fmt(fut.get("24h_amount", 0), 0),
        )

    console.print(table)
    console.print(f"[dim]{len(rows)} markets shown (sorted by absolute {tf} change)[/dim]")


def cmd_oi(args):
    """Open interest analysis — long/short ratios and imbalances."""
    client = get_client()

    oi_data = client.get_market_info_traders_open_interests()
    rows = oi_data.get("data", {}).get("rows", [])

    futures = client.get_futures_info_for_all_markets()
    fut_rows = futures.get("data", {}).get("rows", [])
    fut_map = {r["symbol"]: r for r in fut_rows}

    rows = [r for r in rows if r.get("symbol", "").endswith("_USDC")]

    # Calculate ratios and USD values
    for r in rows:
        symbol = r.get("symbol", "")
        long_oi = float(r.get("long_oi", 0) or 0)
        short_oi = abs(float(r.get("short_oi", 0) or 0))
        total = long_oi + short_oi

        fut = fut_map.get(symbol, {})
        price = float(fut.get("mark_price", 0) or 0)

        r["long_pct"] = long_oi / total if total > 0 else 0.5
        r["short_pct"] = short_oi / total if total > 0 else 0.5
        r["total_oi"] = total
        r["total_oi_usd"] = float(fut.get("open_interest", 0) or 0) * price
        r["imbalance"] = r["long_pct"] - r["short_pct"]
        r["price"] = price

    # Sort by imbalance (most lopsided first)
    rows.sort(key=lambda x: abs(x.get("imbalance", 0)), reverse=True)

    if args.top:
        rows = rows[:args.top]

    table = Table(title="Open Interest Analysis", box=box.SIMPLE_HEAVY)
    table.add_column("Symbol", style="cyan")
    table.add_column("Price", justify="right")
    table.add_column("Long %", justify="right")
    table.add_column("Short %", justify="right")
    table.add_column("Bias", justify="center")
    table.add_column("Total OI ($)", justify="right")
    table.add_column("Signal", justify="left")

    for r in rows:
        long_pct = r["long_pct"]
        short_pct = r["short_pct"]
        imb = r["imbalance"]

        if long_pct > 0.65:
            bias = "[green]LONG HEAVY[/green]"
            signal = "[yellow]Squeeze risk (short)[/yellow]"
        elif short_pct > 0.65:
            bias = "[red]SHORT HEAVY[/red]"
            signal = "[yellow]Squeeze risk (long)[/yellow]"
        elif long_pct > 0.55:
            bias = "[green]Long lean[/green]"
            signal = "[dim]Mild long bias[/dim]"
        elif short_pct > 0.55:
            bias = "[red]Short lean[/red]"
            signal = "[dim]Mild short bias[/dim]"
        else:
            bias = "[dim]Balanced[/dim]"
            signal = "[dim]—[/dim]"

        table.add_row(
            short_symbol(r.get("symbol", "")),
            fmt(r.get("price")),
            f"[green]{long_pct*100:.1f}%[/green]",
            f"[red]{short_pct*100:.1f}%[/red]",
            bias,
            fmt(r.get("total_oi_usd"), 0),
            signal,
        )

    console.print(table)
    console.print()
    console.print("[dim]Squeeze risk: When one side is heavily crowded, a sudden move against them can trigger cascading liquidations.[/dim]")


def cmd_opportunities(args):
    """Combined signal detection — find the best setups across all metrics."""
    client = get_client()

    # Fetch all data
    futures = client.get_futures_info_for_all_markets()
    fut_rows = futures.get("data", {}).get("rows", [])
    fut_map = {r["symbol"]: r for r in fut_rows}

    funding = client.get_predicted_funding_rate_for_all_markets()
    fund_rows = funding.get("data", {}).get("rows", [])
    fund_map = {r["symbol"]: r for r in fund_rows}

    prices = client.get_market_info_price_changes()
    price_rows = prices.get("data", {}).get("rows", [])
    price_map = {r["symbol"]: r for r in price_rows}

    oi_data = client.get_market_info_traders_open_interests()
    oi_rows = oi_data.get("data", {}).get("rows", [])
    oi_map = {r["symbol"]: r for r in oi_rows}

    # Build combined dataset
    symbols = [s for s in fut_map if s.endswith("_USDC")]
    opportunities = []

    for symbol in symbols:
        fut = fut_map.get(symbol, {})
        fund = fund_map.get(symbol, {})
        price = price_map.get(symbol, {})
        oi = oi_map.get(symbol, {})

        mark_price = float(fut.get("mark_price", 0) or 0)
        volume = float(fut.get("24h_amount", 0) or 0)
        total_oi = float(fut.get("open_interest", 0) or 0)

        last_fr = float(fund.get("last_funding_rate", 0) or 0)
        est_fr = float(fund.get("est_funding_rate", 0) or 0)

        last_price = price.get("last_price")
        chg_24h = pct_change(last_price, price.get("24h"))
        chg_1h = pct_change(last_price, price.get("1h"))

        long_oi = float(oi.get("long_oi", 0) or 0)
        short_oi = abs(float(oi.get("short_oi", 0) or 0))
        total_traders = long_oi + short_oi
        long_pct = long_oi / total_traders if total_traders > 0 else 0.5

        # Skip low-volume markets
        if volume < 10000:
            continue

        signals = []
        score = 0

        # Signal 1: Extreme funding rate (>0.03% or <-0.03% per 8h)
        if abs(last_fr) > 0.0003:
            apr = abs(funding_apr(last_fr)) * 100
            if last_fr > 0:
                signals.append(f"Funding +{apr:.0f}% APR → short to collect")
            else:
                signals.append(f"Funding -{apr:.0f}% APR → long to collect")
            score += 3 if abs(last_fr) > 0.001 else 2 if abs(last_fr) > 0.0005 else 1

        # Signal 2: Big mover (>3% in 24h)
        if chg_24h is not None and abs(chg_24h) > 0.03:
            direction = "up" if chg_24h > 0 else "down"
            signals.append(f"24h {direction} {abs(chg_24h)*100:.1f}%")
            score += 2 if abs(chg_24h) > 0.05 else 1

        # Signal 3: OI imbalance (>65% one side)
        if long_pct > 0.65:
            signals.append(f"Longs crowded ({long_pct*100:.0f}%) — squeeze risk")
            score += 2
        elif long_pct < 0.35:
            signals.append(f"Shorts crowded ({(1-long_pct)*100:.0f}%) — squeeze risk")
            score += 2

        # Signal 4: Funding + OI combo (the best setups)
        if last_fr > 0.0003 and long_pct > 0.6:
            signals.append("COMBO: longs paying + crowded → strong short setup")
            score += 3
        elif last_fr < -0.0003 and long_pct < 0.4:
            signals.append("COMBO: shorts paying + crowded → strong long setup")
            score += 3

        # Signal 5: Funding direction flip (est vs last)
        if last_fr != 0 and est_fr != 0:
            if (last_fr > 0 and est_fr < 0) or (last_fr < 0 and est_fr > 0):
                signals.append("Funding flipping direction")
                score += 1

        if signals:
            opportunities.append({
                "symbol": symbol,
                "price": mark_price,
                "volume": volume,
                "score": score,
                "signals": signals,
                "chg_24h": chg_24h,
                "funding": last_fr,
                "long_pct": long_pct,
            })

    # Sort by score
    opportunities.sort(key=lambda x: x["score"], reverse=True)

    if args.top:
        opportunities = opportunities[:args.top]

    if not opportunities:
        console.print("[yellow]No significant opportunities detected right now.[/yellow]")
        return

    table = Table(title="Trading Opportunities", box=box.SIMPLE_HEAVY)
    table.add_column("#", style="bold", justify="right")
    table.add_column("Symbol", style="cyan")
    table.add_column("Price", justify="right")
    table.add_column("24h Chg", justify="right")
    table.add_column("Funding", justify="right")
    table.add_column("L/S Ratio", justify="right")
    table.add_column("Score", justify="center", style="bold")
    table.add_column("Signals", style="yellow", max_width=50)

    for i, opp in enumerate(opportunities, 1):
        score = opp["score"]
        score_color = "green" if score >= 5 else "yellow" if score >= 3 else "white"

        table.add_row(
            str(i),
            short_symbol(opp["symbol"]),
            fmt(opp["price"]),
            color_pct(opp["chg_24h"]),
            color_pct(opp["funding"]),
            f"[green]{opp['long_pct']*100:.0f}[/green]/[red]{(1-opp['long_pct'])*100:.0f}[/red]",
            f"[{score_color}]{score}[/{score_color}]",
            " | ".join(opp["signals"]),
        )

    console.print(table)
    console.print()
    console.print("[dim]Score: Higher = more signals aligned. Combo signals (funding + OI) are the strongest setups.[/dim]")
    console.print("[dim]Always confirm with price action and volume before entering a trade.[/dim]")


def main():
    parser = argparse.ArgumentParser(
        prog="screener",
        description="ADEN Market Screener — Scan perpetual markets for opportunities",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("scan", help="Full market scan")
    p.add_argument("--top", type=int, default=20, help="Show top N markets (default 20)")

    p = sub.add_parser("funding", help="Rank by funding rate")
    p.add_argument("--top", type=int, default=20, help="Show top N markets")

    p = sub.add_parser("movers", help="Rank by price change")
    p.add_argument("--top", type=int, default=20, help="Show top N markets")
    p.add_argument("--timeframe", choices=["1h", "4h", "24h", "7d"], default="24h",
                    help="Sort by timeframe (default 24h)")

    p = sub.add_parser("oi", help="Open interest analysis")
    p.add_argument("--top", type=int, default=20, help="Show top N markets")

    p = sub.add_parser("opportunities", help="Combined signal detection")
    p.add_argument("--top", type=int, default=15, help="Show top N opportunities")

    args = parser.parse_args()

    commands = {
        "scan": cmd_scan,
        "funding": cmd_funding,
        "movers": cmd_movers,
        "oi": cmd_oi,
        "opportunities": cmd_opportunities,
    }

    try:
        commands[args.command](args)
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
