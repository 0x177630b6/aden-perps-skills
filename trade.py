#!/usr/bin/env python3
"""
ADEN Trading Bot — CLI for trading perpetuals via Orderly Network.

Usage:
    ./trade.py markets                       — List all available perp markets
    ./trade.py price PERP_BTC_USDC           — Get current price for a symbol
    ./trade.py orderbook PERP_BTC_USDC       — Show orderbook (top 10 levels)
    ./trade.py funding PERP_BTC_USDC         — Show funding rate
    ./trade.py account                       — Show account info & balances
    ./trade.py positions                     — Show open positions
    ./trade.py position PERP_BTC_USDC        — Show position for a specific symbol
    ./trade.py orders [--status INCOMPLETE]  — Show orders (open by default)
    ./trade.py buy PERP_BTC_USDC 0.001 [--price 95000] [--type LIMIT]
    ./trade.py sell PERP_BTC_USDC 0.001 [--price 100000] [--type LIMIT]
    ./trade.py cancel ORDER_ID PERP_BTC_USDC — Cancel a specific order
    ./trade.py cancel-all [PERP_BTC_USDC]    — Cancel all open orders (optionally for symbol)
    ./trade.py leverage PERP_BTC_USDC        — Get leverage setting
    ./trade.py set-leverage 5                — Set max leverage (1,2,3,4,5,10)
    ./trade.py trades [--symbol PERP_BTC_USDC] — Show recent trade history
"""

import argparse
import json
import sys
import os
from configparser import ConfigParser

# Add venv to path if running from project dir
VENV_SITE = os.path.join(os.path.dirname(__file__), ".venv", "lib", "python3.12", "site-packages")
if os.path.isdir(VENV_SITE):
    sys.path.insert(0, VENV_SITE)

from orderly_evm_connector.rest import Rest as Client
from rich.console import Console
from rich.table import Table
from rich import box

console = Console()

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.ini")


def load_client(public_only=False):
    if public_only and not os.path.exists(CONFIG_PATH):
        # Public endpoints work without credentials
        return Client(
            orderly_key="",
            orderly_secret="",
            orderly_account_id="",
            orderly_testnet=False,
            timeout=10,
        )

    if not os.path.exists(CONFIG_PATH):
        console.print("[red]config.ini not found![/red] Copy config.ini.example to config.ini and fill in your credentials.")
        sys.exit(1)

    cfg = ConfigParser()
    cfg.read(CONFIG_PATH)
    k = cfg["keys"]

    return Client(
        orderly_key=k["orderly_key"],
        orderly_secret=k["orderly_secret"],
        orderly_account_id=k["orderly_account_id"],
        orderly_testnet=k.getboolean("orderly_testnet", fallback=True),
        timeout=10,
    )


def fmt_num(val, decimals=4):
    if val is None:
        return "—"
    try:
        return f"{float(val):,.{decimals}f}"
    except (ValueError, TypeError):
        return str(val)


def fmt_pct(val):
    if val is None:
        return "—"
    try:
        return f"{float(val) * 100:.4f}%"
    except (ValueError, TypeError):
        return str(val)


def print_json(data):
    console.print_json(json.dumps(data, indent=2, default=str))


# ── Market Data (public, no auth needed) ──

def cmd_markets(args):
    client = load_client(public_only=True)
    resp = client.get_futures_info_for_all_markets()
    rows = resp.get("data", {}).get("rows", [])

    table = Table(title="Available Perpetual Markets", box=box.SIMPLE_HEAVY)
    table.add_column("Symbol", style="cyan")
    table.add_column("Base", style="green")
    table.add_column("Mark Price", justify="right")
    table.add_column("Index Price", justify="right")
    table.add_column("Open Interest", justify="right")
    table.add_column("Funding Rate", justify="right")

    for r in sorted(rows, key=lambda x: x.get("symbol", "")):
        table.add_row(
            r.get("symbol", ""),
            r.get("symbol", "").split("_")[1] if "_" in r.get("symbol", "") else "",
            fmt_num(r.get("mark_price"), 2),
            fmt_num(r.get("index_price"), 2),
            fmt_num(r.get("open_interest"), 2),
            fmt_pct(r.get("last_funding_rate")),
        )

    console.print(table)
    console.print(f"\n[dim]{len(rows)} markets found[/dim]")


def cmd_price(args):
    client = load_client(public_only=True)
    symbol = args.symbol.upper()
    resp = client.get_futures_info_for_one_market(symbol)
    data = resp.get("data", {})

    table = Table(title=f"Price — {symbol}", box=box.ROUNDED)
    table.add_column("Field", style="cyan")
    table.add_column("Value", justify="right", style="green")

    for key in ["mark_price", "index_price", "sum_unitary_funding", "last_funding_rate",
                "est_funding_rate", "open_interest", "24h_open", "24h_close", "24h_high", "24h_low", "24h_volume"]:
        val = data.get(key)
        if "rate" in key:
            table.add_row(key, fmt_pct(val))
        else:
            table.add_row(key, fmt_num(val, 2))

    console.print(table)


def cmd_orderbook(args):
    client = load_client()
    symbol = args.symbol.upper()
    depth = args.depth or 10
    resp = client.get_orderbook_snapshot(symbol, max_level=depth)
    data = resp.get("data", {})

    asks = data.get("asks", [])[:depth]
    bids = data.get("bids", [])[:depth]

    table = Table(title=f"Orderbook — {symbol}", box=box.SIMPLE_HEAVY)
    table.add_column("Bid Qty", justify="right", style="green")
    table.add_column("Bid Price", justify="right", style="green")
    table.add_column("Ask Price", justify="right", style="red")
    table.add_column("Ask Qty", justify="right", style="red")

    max_len = max(len(asks), len(bids))
    for i in range(max_len):
        bid_p = fmt_num(bids[i][0], 2) if i < len(bids) else ""
        bid_q = fmt_num(bids[i][1], 4) if i < len(bids) else ""
        ask_p = fmt_num(asks[i][0], 2) if i < len(asks) else ""
        ask_q = fmt_num(asks[i][1], 4) if i < len(asks) else ""
        table.add_row(bid_q, bid_p, ask_p, ask_q)

    console.print(table)


def cmd_funding(args):
    client = load_client(public_only=True)
    symbol = args.symbol.upper()
    resp = client.get_predicted_funding_rate_for_one_market(symbol)
    data = resp.get("data", {})

    table = Table(title=f"Funding Rate — {symbol}", box=box.ROUNDED)
    table.add_column("Field", style="cyan")
    table.add_column("Value", justify="right", style="green")

    for key in ["last_funding_rate", "est_funding_rate", "last_funding_rate_timestamp",
                "next_funding_time", "sum_unitary_funding"]:
        val = data.get(key)
        if "rate" in key and "timestamp" not in key:
            table.add_row(key, fmt_pct(val))
        elif "timestamp" in key or "time" in key:
            table.add_row(key, str(val) if val else "—")
        else:
            table.add_row(key, fmt_num(val, 6))

    console.print(table)


# ── Account / Private ──

def cmd_account(args):
    client = load_client()
    info = client.get_account_information()
    data = info.get("data", {})

    table = Table(title="Account Information", box=box.ROUNDED)
    table.add_column("Field", style="cyan")
    table.add_column("Value", justify="right", style="green")

    for key in ["account_id", "email", "account_mode", "max_leverage",
                "taker_fee_rate", "maker_fee_rate", "maintenance_cancel_orders"]:
        table.add_row(key, str(data.get(key, "—")))

    console.print(table)

    # Holdings
    holdings = client.get_current_holdings(all=False)
    rows = holdings.get("data", {}).get("holding", [])

    if rows:
        htable = Table(title="Holdings", box=box.SIMPLE_HEAVY)
        htable.add_column("Token", style="cyan")
        htable.add_column("Holding", justify="right", style="green")
        htable.add_column("Frozen", justify="right", style="yellow")
        htable.add_column("Pending Short", justify="right", style="red")

        for h in rows:
            htable.add_row(
                h.get("token", ""),
                fmt_num(h.get("holding"), 4),
                fmt_num(h.get("frozen"), 4),
                fmt_num(h.get("pending_short"), 4),
            )
        console.print(htable)


def cmd_positions(args):
    client = load_client()
    resp = client.get_all_positions_info()
    data = resp.get("data", {})
    rows = data.get("rows", [])

    if not rows:
        console.print("[yellow]No open positions[/yellow]")
        return

    table = Table(title="Open Positions", box=box.SIMPLE_HEAVY)
    table.add_column("Symbol", style="cyan")
    table.add_column("Side", style="bold")
    table.add_column("Qty", justify="right")
    table.add_column("Avg Price", justify="right")
    table.add_column("Mark Price", justify="right")
    table.add_column("Unrealized PnL", justify="right")
    table.add_column("Liq. Price", justify="right", style="red")

    for p in rows:
        qty = p.get("position_qty", 0)
        side = "LONG" if qty and float(qty) > 0 else "SHORT"
        side_style = "green" if side == "LONG" else "red"
        pnl = p.get("unrealized_pnl", 0)
        pnl_style = "green" if pnl and float(pnl) >= 0 else "red"

        table.add_row(
            p.get("symbol", ""),
            f"[{side_style}]{side}[/{side_style}]",
            fmt_num(abs(float(qty)) if qty else 0, 4),
            fmt_num(p.get("average_open_price"), 2),
            fmt_num(p.get("mark_price"), 2),
            f"[{pnl_style}]{fmt_num(pnl, 2)}[/{pnl_style}]",
            fmt_num(p.get("est_liq_price"), 2),
        )

    console.print(table)


def cmd_position(args):
    client = load_client()
    symbol = args.symbol.upper()
    resp = client.get_one_position_info(symbol)
    data = resp.get("data", {})

    if not data:
        console.print(f"[yellow]No position for {symbol}[/yellow]")
        return

    table = Table(title=f"Position — {symbol}", box=box.ROUNDED)
    table.add_column("Field", style="cyan")
    table.add_column("Value", justify="right", style="green")

    for key in ["symbol", "position_qty", "average_open_price", "mark_price",
                "unrealized_pnl", "unsettled_pnl", "est_liq_price", "cost_position",
                "timestamp"]:
        table.add_row(key, fmt_num(data.get(key), 4) if "price" in key or "pnl" in key or "qty" in key else str(data.get(key, "—")))

    console.print(table)


def cmd_orders(args):
    client = load_client()
    kwargs = {}
    if args.symbol:
        kwargs["symbol"] = args.symbol.upper()
    if args.status:
        kwargs["status"] = args.status.upper()
    else:
        kwargs["status"] = "INCOMPLETE"

    resp = client.get_orders(**kwargs)
    data = resp.get("data", {})
    rows = data.get("rows", [])

    if not rows:
        console.print(f"[yellow]No orders found (status={kwargs.get('status', 'all')})[/yellow]")
        return

    table = Table(title="Orders", box=box.SIMPLE_HEAVY)
    table.add_column("Order ID", style="cyan")
    table.add_column("Symbol")
    table.add_column("Side", style="bold")
    table.add_column("Type")
    table.add_column("Price", justify="right")
    table.add_column("Qty", justify="right")
    table.add_column("Filled", justify="right")
    table.add_column("Status")

    for o in rows:
        side = o.get("side", "")
        side_style = "green" if side == "BUY" else "red"
        status = o.get("status", "")

        table.add_row(
            str(o.get("order_id", "")),
            o.get("symbol", ""),
            f"[{side_style}]{side}[/{side_style}]",
            o.get("type", ""),
            fmt_num(o.get("price"), 2),
            fmt_num(o.get("quantity"), 4),
            fmt_num(o.get("executed"), 4),
            status,
        )

    console.print(table)


# ── Trading ──

def cmd_buy(args):
    _place_order(args, "BUY")


def cmd_sell(args):
    _place_order(args, "SELL")


def _place_order(args, side):
    client = load_client()
    symbol = args.symbol.upper()
    qty = float(args.quantity)
    order_type = (args.type or "MARKET").upper()

    kwargs = {
        "symbol": symbol,
        "order_type": order_type,
        "side": side,
        "order_quantity": qty,
    }

    if order_type != "MARKET" and args.price:
        kwargs["order_price"] = float(args.price)
    elif order_type == "LIMIT" and not args.price:
        console.print("[red]LIMIT orders require --price[/red]")
        sys.exit(1)

    if args.reduce_only:
        kwargs["reduce_only"] = True

    # Confirmation
    console.print(f"\n[bold]Order Preview[/bold]")
    console.print(f"  Symbol:  [cyan]{symbol}[/cyan]")
    console.print(f"  Side:    [{'green' if side == 'BUY' else 'red'}]{side}[/{'green' if side == 'BUY' else 'red'}]")
    console.print(f"  Type:    {order_type}")
    console.print(f"  Qty:     {qty}")
    if "order_price" in kwargs:
        console.print(f"  Price:   {kwargs['order_price']}")
    if args.reduce_only:
        console.print(f"  Reduce:  Yes")

    if not args.yes:
        confirm = input("\nConfirm? [y/N]: ").strip().lower()
        if confirm != "y":
            console.print("[yellow]Order cancelled[/yellow]")
            return

    resp = client.create_order(**kwargs)
    data = resp.get("data", {})

    if resp.get("success"):
        console.print(f"\n[green]Order placed![/green]")
        console.print(f"  Order ID:  {data.get('order_id')}")
        console.print(f"  Type:      {data.get('order_type')}")
        console.print(f"  Price:     {data.get('order_price')}")
        console.print(f"  Qty:       {data.get('order_quantity')}")
    else:
        console.print(f"\n[red]Order failed![/red]")
        print_json(resp)


def cmd_cancel(args):
    client = load_client()
    order_id = int(args.order_id)
    symbol = args.symbol.upper()

    console.print(f"Cancelling order [cyan]{order_id}[/cyan] for [cyan]{symbol}[/cyan]...")
    resp = client.cancel_order(order_id=order_id, symbol=symbol)

    if resp.get("success"):
        console.print(f"[green]Order {order_id} cancel sent[/green]")
    else:
        console.print(f"[red]Cancel failed[/red]")
        print_json(resp)


def cmd_cancel_all(args):
    client = load_client()
    symbol = args.symbol.upper() if args.symbol else None

    msg = f"Cancelling all open orders"
    if symbol:
        msg += f" for [cyan]{symbol}[/cyan]"
    console.print(msg + "...")

    resp = client.cancel_orders(symbol=symbol)

    if resp.get("success"):
        console.print("[green]All orders cancelled[/green]")
    else:
        console.print("[red]Cancel failed[/red]")
        print_json(resp)


def cmd_leverage(args):
    client = load_client()
    symbol = args.symbol.upper()
    resp = client.get_leverage_setting(symbol)
    data = resp.get("data", {})
    console.print(f"Leverage for [cyan]{symbol}[/cyan]: [green]{data.get('leverage', '—')}x[/green]")


def cmd_set_leverage(args):
    client = load_client()
    lev = int(args.leverage)
    resp = client.update_leverage_configuration(lev)

    if resp.get("success"):
        console.print(f"[green]Max leverage set to {lev}x[/green]")
    else:
        console.print("[red]Failed to set leverage[/red]")
        print_json(resp)


def cmd_trades(args):
    client = load_client()
    kwargs = {}
    if args.symbol:
        kwargs["symbol"] = args.symbol.upper()

    resp = client.get_trades(**kwargs)
    data = resp.get("data", {})
    rows = data.get("rows", [])

    if not rows:
        console.print("[yellow]No recent trades[/yellow]")
        return

    table = Table(title="Trade History", box=box.SIMPLE_HEAVY)
    table.add_column("Trade ID", style="cyan")
    table.add_column("Symbol")
    table.add_column("Side", style="bold")
    table.add_column("Price", justify="right")
    table.add_column("Qty", justify="right")
    table.add_column("Fee", justify="right")
    table.add_column("PnL", justify="right")

    for t in rows:
        side = t.get("side", "")
        side_style = "green" if side == "BUY" else "red"
        pnl = t.get("realized_pnl", 0)
        pnl_style = "green" if pnl and float(pnl) >= 0 else "red"

        table.add_row(
            str(t.get("id", "")),
            t.get("symbol", ""),
            f"[{side_style}]{side}[/{side_style}]",
            fmt_num(t.get("executed_price"), 2),
            fmt_num(t.get("executed_quantity"), 4),
            fmt_num(t.get("fee"), 4),
            f"[{pnl_style}]{fmt_num(pnl, 2)}[/{pnl_style}]",
        )

    console.print(table)


def main():
    parser = argparse.ArgumentParser(
        prog="trade",
        description="ADEN Trading Bot — Trade perpetuals via Orderly Network",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Market data
    sub.add_parser("markets", help="List all available perp markets")

    p = sub.add_parser("price", help="Get price for a symbol")
    p.add_argument("symbol")

    p = sub.add_parser("orderbook", help="Show orderbook")
    p.add_argument("symbol")
    p.add_argument("--depth", type=int, default=10)

    p = sub.add_parser("funding", help="Show funding rate")
    p.add_argument("symbol")

    # Account
    sub.add_parser("account", help="Show account info & balances")
    sub.add_parser("positions", help="Show all open positions")

    p = sub.add_parser("position", help="Show position for a symbol")
    p.add_argument("symbol")

    p = sub.add_parser("orders", help="Show orders")
    p.add_argument("--symbol", default=None)
    p.add_argument("--status", default=None, help="NEW/INCOMPLETE/COMPLETED/FILLED/CANCELLED")

    # Trading
    for cmd_name in ["buy", "sell"]:
        p = sub.add_parser(cmd_name, help=f"Place a {cmd_name} order")
        p.add_argument("symbol", help="e.g. PERP_BTC_USDC")
        p.add_argument("quantity", help="Order quantity")
        p.add_argument("--price", type=float, default=None, help="Limit price")
        p.add_argument("--type", default="MARKET", help="LIMIT/MARKET/IOC/FOK/POST_ONLY")
        p.add_argument("--reduce-only", action="store_true")
        p.add_argument("-y", "--yes", action="store_true", help="Skip confirmation")

    p = sub.add_parser("cancel", help="Cancel a specific order")
    p.add_argument("order_id", help="Order ID to cancel")
    p.add_argument("symbol", help="Symbol of the order")

    p = sub.add_parser("cancel-all", help="Cancel all open orders")
    p.add_argument("symbol", nargs="?", default=None, help="Optionally filter by symbol")

    p = sub.add_parser("leverage", help="Get leverage setting for a symbol")
    p.add_argument("symbol")

    p = sub.add_parser("set-leverage", help="Set max leverage (1,2,3,4,5,10)")
    p.add_argument("leverage", type=int)

    p = sub.add_parser("trades", help="Show recent trade history")
    p.add_argument("--symbol", default=None)

    args = parser.parse_args()

    commands = {
        "markets": cmd_markets,
        "price": cmd_price,
        "orderbook": cmd_orderbook,
        "funding": cmd_funding,
        "account": cmd_account,
        "positions": cmd_positions,
        "position": cmd_position,
        "orders": cmd_orders,
        "buy": cmd_buy,
        "sell": cmd_sell,
        "cancel": cmd_cancel,
        "cancel-all": cmd_cancel_all,
        "leverage": cmd_leverage,
        "set-leverage": cmd_set_leverage,
        "trades": cmd_trades,
    }

    try:
        commands[args.command](args)
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
