"""
UW Historical Backtest Engine
================================
Runs the refined backtest on whatever dates exist in uw_history.json.
Run this anytime after you've collected enough days.

Usage:
  python uw_backtest_from_history.py
  python uw_backtest_from_history.py --min-premium 50000
  python uw_backtest_from_history.py --min-delta 0.35 --max-dte 20
"""

import json, re, subprocess, sys, argparse
from datetime import date, datetime
from collections import defaultdict

# ── Config ─────────────────────────────────────────────────────────────────
API_KEY   = "27120b52-9e23-496b-9bec-86f0f76d1e23"
CLIENT_ID = "100001"
DB_FILE   = "C:/Temp/uw_history.json"
STK_CACHE = "C:/Temp/stk_prices.json"

# ── Args ────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--min-delta",   type=float, default=0.30)
parser.add_argument("--max-dte",     type=int,   default=30)
parser.add_argument("--min-dte",     type=int,   default=7)
parser.add_argument("--max-vol-oi",  type=float, default=5.0)
parser.add_argument("--max-ask7d",   type=float, default=0.75)
parser.add_argument("--min-premium", type=float, default=10000)
parser.add_argument("--capital",     type=float, default=1000.0)
parser.add_argument("--per-trade",   type=float, default=200.0)
parser.add_argument("--stop-loss",   type=float, default=0.50, help="fraction e.g. 0.5 = -50pct stop")
parser.add_argument("--calls-only",  action="store_true", default=True)
args = parser.parse_args()

TODAY = date.today().isoformat()

# ── Load history ─────────────────────────────────────────────────────────────
with open(DB_FILE) as f:
    db = json.load(f)

dates_available = sorted(db["data"].keys())
print("Database: %d dates (%s to %s)" % (len(dates_available), dates_available[0], dates_available[-1]))
print("Filters: delta>=%.2f, DTE %d-%d, vol/OI<%.1f, ask7d<%.2f, min_prem=$%s" % (
    args.min_delta, args.min_dte, args.max_dte, args.max_vol_oi, args.max_ask7d,
    "{:,.0f}".format(args.min_premium)))
print()

# ── Parse option symbol ───────────────────────────────────────────────────────
def parse_option(sym):
    m = re.match(r"^([A-Z]+)(\d{6})([CP])(\d+)$", sym)
    if m:
        y = "20" + m.group(2)[:2]; mo = m.group(2)[2:4]; dy = m.group(2)[4:]
        return {"exp": y+"-"+mo+"-"+dy, "cp": m.group(3), "strike": int(m.group(4))/1000}
    return None

# ── Collect all tickers needed ───────────────────────────────────────────────
all_records = []
for alert_date, records in db["data"].items():
    for r in records:
        sym = r.get("option_symbol", "")
        opt = parse_option(sym)
        if not opt: continue
        cp = opt["cp"]
        if args.calls_only and cp != "C": continue
        delta    = float(r.get("delta") or 0)
        vol      = int(r.get("volume") or 0)
        oi       = int(r.get("open_interest") or 1)
        vol_oi   = vol / max(oi, 1)
        ask7d    = float(r.get("ask_side_perc_7_day") or 0)
        premium  = float(r.get("premium") or 0)
        close_p  = float(r.get("close") or r.get("avg_price") or 0)
        open_p   = float(r.get("open") or 0)
        stk_px   = float(r.get("stock_price") or 0)
        d1 = date(*[int(x) for x in alert_date.split("-")])
        d2 = date(*[int(x) for x in opt["exp"].split("-")])
        dte = (d2 - d1).days
        # Apply filters
        if delta < args.min_delta: continue
        if not (args.min_dte <= dte <= args.max_dte): continue
        if vol_oi >= args.max_vol_oi: continue
        if ask7d >= args.max_ask7d: continue
        if premium < args.min_premium: continue
        if not close_p or not stk_px: continue
        all_records.append({
            "date": alert_date, "ticker": r.get("ticker_symbol",""),
            "sym": sym, "cp": cp, "strike": opt["strike"], "exp": opt["exp"],
            "dte": dte, "delta": delta, "vol_oi": vol_oi, "ask7d": ask7d,
            "premium": premium, "open_p": open_p, "close_p": close_p,
            "entry_stock": stk_px,
        })

print("Qualifying alerts: %d across %d dates" % (len(all_records), len(set(r["date"] for r in all_records))))

# ── Fetch today's stock prices for all tickers ────────────────────────────────
tickers = sorted(set(r["ticker"] for r in all_records))
print("Fetching stock prices for %d tickers..." % len(tickers))

try:
    with open(STK_CACHE) as f:
        stk_prices = json.load(f)
except:
    stk_prices = {}

new_fetches = 0
for t in tickers:
    if t in stk_prices and TODAY in stk_prices[t]:
        continue  # already cached
    result = subprocess.run(
        ["curl", "-s",
         "https://api.unusualwhales.com/api/stock/%s/ohlc/1d?limit=5" % t,
         "-H", "Authorization: Bearer " + API_KEY,
         "-H", "UW-CLIENT-API-ID: " + CLIENT_ID],
        capture_output=True, text=True, timeout=15
    )
    try:
        d = json.loads(result.stdout)
        rows = [c for c in d.get("data", []) if c.get("market_time") == "r"]
        stk_prices[t] = {c["date"]: float(c.get("close") or 0) for c in rows}
        new_fetches += 1
    except:
        stk_prices[t] = {}

if new_fetches:
    with open(STK_CACHE, "w") as f:
        json.dump(stk_prices, f)
    print("Fetched %d new price series." % new_fetches)

# ── Resolve exit price for each alert ─────────────────────────────────────────
def get_latest_price(ticker, after_date):
    prices = stk_prices.get(ticker, {})
    candidates = {d: p for d, p in prices.items() if d >= after_date and p > 0}
    if not candidates: return 0, ""
    latest = sorted(candidates.keys())[-1]
    return candidates[latest], latest

resolved = []
for r in all_records:
    exit_stock, exit_date = get_latest_price(r["ticker"], r["date"])
    if not exit_stock: continue
    stk_chg = (exit_stock - r["entry_stock"]) / r["entry_stock"] * 100
    direction_win = stk_chg > 0 if r["cp"] == "C" else stk_chg < 0
    # Use open price as entry (more realistic — at-open entry)
    entry_opt = r["open_p"] if r["open_p"] else r["close_p"]
    exit_opt = max(0.01, entry_opt + r["delta"] * (exit_stock - r["entry_stock"]))
    opt_pnl_pct = (exit_opt - entry_opt) / entry_opt * 100
    resolved.append({**r,
        "exit_stock": exit_stock, "exit_date": exit_date,
        "stk_chg": stk_chg, "direction_win": direction_win,
        "entry_opt": entry_opt, "exit_opt": exit_opt, "opt_pnl_pct": opt_pnl_pct,
    })

print("Resolved: %d alerts with exit prices" % len(resolved))

# ── $1000 Simulation ──────────────────────────────────────────────────────────
by_date = defaultdict(list)
for r in resolved: by_date[r["date"]].append(r)

cash = args.capital
all_trades = []
daily_log  = []

for d in sorted(by_date.keys()):
    day = sorted(by_date[d], key=lambda x: x["delta"], reverse=True)[:5]
    per = min(args.per_trade, cash / len(day))
    cost = pnl = 0
    for r in day:
        if cash < per: break
        entry = r["entry_opt"]
        contracts = per / (entry * 100)
        exit_p = r["exit_opt"]
        stopped = False
        if args.stop_loss and exit_p < entry * (1 - args.stop_loss):
            exit_p = entry * (1 - args.stop_loss)
            stopped = True
        ev  = contracts * exit_p * 100
        p   = ev - per
        cash -= per; cost += per; pnl += p
        all_trades.append({**r, "invested": per, "pnl": p, "ev": ev,
                           "stopped": stopped, "opt_pct": (exit_p-entry)/entry*100})
    cash += cost + pnl
    daily_log.append({"date": d, "n": len(day), "invested": cost, "pnl": pnl, "balance": cash})

# ── Print Results ──────────────────────────────────────────────────────────────
print()
print("=" * 65)
print("BACKTEST RESULTS")
print("=" * 65)
wins = sum(1 for t in all_trades if t["direction_win"])
print("Total trades: %d  |  Wins: %d  |  Win rate: %.1f%%" % (
    len(all_trades), wins, wins/len(all_trades)*100 if all_trades else 0))
print("Starting capital: $%.2f" % args.capital)
print("Final balance:    $%.2f" % cash)
print("Total P&L:        $%+.2f  (%+.1f%%)" % (cash-args.capital, (cash-args.capital)/args.capital*100))
print()

print("%-12s  %4s  %6s  %9s" % ("Date", "N", "P&L", "Balance"))
print("-" * 40)
for row in daily_log:
    print("%-12s  %4d  %+7.2f  $%9.2f" % (row["date"], row["n"], row["pnl"], row["balance"]))

print()
print("%-12s %-6s %-26s %7s %7s %8s %8s  %s" % (
    "Date", "Ticker", "Symbol", "Entry", "Exit", "Stock%", "Opt%", "Result"))
print("-" * 90)
for t in all_trades:
    stop_tag = "[STOP]" if t["stopped"] else ""
    print("%-12s %-6s %-26s %7.3f %7.3f %+7.1f%% %+7.1f%%  %-4s %s" % (
        t["date"], t["ticker"], t["sym"],
        t["entry_opt"], t.get("exit_opt", 0),
        t["stk_chg"], t["opt_pct"],
        "WIN" if t["direction_win"] else "LOSS", stop_tag))
