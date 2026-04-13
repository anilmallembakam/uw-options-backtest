"""
gen_report_v4.py — Fine-Tuned Backtest
========================================
Runs a grid search across all filter/simulation parameters to find
the combination that maximises $1,000 portfolio return.
Then generates a full HTML report showing:
  - Grid search results (top 20 combos)
  - Detailed simulation for the best combo
  - Comparison vs v2 baseline
"""

import json, re, ast, itertools
from datetime import date
from collections import defaultdict

# ── Load data ────────────────────────────────────────────────────────────────
with open('C:/Temp/best_alerts.json') as f:
    raw = json.load(f)
with open('C:/Temp/stk_prices.json') as f:
    stk_prices = json.load(f)

TODAY = '2026-04-10'

def parse_option(sym):
    m = re.match(r'^([A-Z]+)(\d{6})([CP])(\d+)$', sym)
    if m:
        y = '20'+m.group(2)[:2]; mo = m.group(2)[2:4]; dy = m.group(2)[4:]
        return {'exp': y+'-'+mo+'-'+dy, 'cp': m.group(3), 'strike': int(m.group(4))/1000}
    return None

# ── Build full results pool ───────────────────────────────────────────────────
results = []
for str_key, a in raw.items():
    parts = ast.literal_eval(str_key)
    alert_date, ticker = parts[0], parts[1]
    sym = a.get('option_symbol', '')
    opt = parse_option(sym)
    if not opt: continue
    cp = opt['cp']
    entry_stock = float(a.get('stock_price') or 0)
    open_p      = float(a.get('open') or 0)
    close_p     = float(a.get('close') or a.get('avg_price') or 0)
    entry_opt   = open_p  # enter at market open, same as v3
    prices      = stk_prices.get(ticker, {})
    today_stock = prices.get(TODAY, 0)
    if not today_stock and prices:
        today_stock = prices[sorted(prices.keys())[-1]]
    if not entry_stock or not today_stock or not entry_opt or not close_p: continue
    stk_chg       = (today_stock - entry_stock) / entry_stock * 100
    direction_win = (stk_chg > 0 if cp == 'C' else stk_chg < 0)
    delta  = float(a.get('delta') or 0.3)
    d1     = date(*[int(x) for x in alert_date.split('-')])
    d2     = date(*[int(x) for x in opt['exp'].split('-')])
    dte    = (d2 - d1).days
    vol_oi = float(a.get('volume', 0)) / max(float(a.get('open_interest', 1)), 1)
    ask7d  = float(a.get('ask_side_perc_7_day') or 0)
    premium = float(a.get('premium') or 0)
    results.append({
        'date': alert_date, 'ticker': ticker, 'sym': sym, 'cp': cp,
        'strike': opt['strike'], 'exp': opt['exp'],
        'entry_stock': entry_stock, 'today_stock': today_stock,
        'stk_chg': stk_chg, 'direction_win': direction_win,
        'delta': delta, 'dte': dte, 'vol_oi': vol_oi,
        'ask7d': ask7d, 'premium': premium,
        'entry_opt': entry_opt, 'open_p': open_p,
        'exit_opt_est': max(0.01, entry_opt + delta * (today_stock - entry_stock)),
        'opt_pnl_pct': (max(0.01, entry_opt + delta*(today_stock-entry_stock)) - entry_opt)/entry_opt*100,
    })

# ── Simulation engine ─────────────────────────────────────────────────────────
def simulate(alerts, capital=1000.0, per_trade=200.0, max_trades=5,
             stop_pct=None, tp_pct=None, sort_key='delta'):
    by_date = defaultdict(list)
    for r in alerts:
        by_date[r['date']].append(r)
    cash   = capital
    trades = []
    daily  = []
    for d in sorted(by_date.keys()):
        if sort_key == 'delta':
            day = sorted(by_date[d], key=lambda x: x['delta'],   reverse=True)[:max_trades]
        elif sort_key == 'premium':
            day = sorted(by_date[d], key=lambda x: x['premium'],  reverse=True)[:max_trades]
        elif sort_key == 'vol_oi':
            day = sorted(by_date[d], key=lambda x: x['vol_oi'])[:max_trades]  # lower = more unusual
        else:
            day = by_date[d][:max_trades]
        per   = min(per_trade, cash / max(len(day), 1))
        cost  = pnl = 0
        for r in day:
            if cash < per: break
            entry    = r['entry_opt']
            contracts = per / (entry * 100)
            exit_p   = r['exit_opt_est']
            stopped  = taken_profit = False
            if stop_pct and exit_p < entry * (1 - stop_pct):
                exit_p  = entry * (1 - stop_pct)
                stopped = True
            if tp_pct and exit_p > entry * (1 + tp_pct):
                # sell half at TP, let other half ride to exit
                half_ev  = (contracts / 2) * entry * (1 + tp_pct) * 100
                other_ev = (contracts / 2) * exit_p * 100
                ev       = half_ev + other_ev
                taken_profit = True
            else:
                ev = contracts * exit_p * 100
            p = ev - per
            cash -= per; cost += per; pnl += p
            trades.append({**r, 'invested': per, 'pnl': p, 'ev': ev,
                           'exit_p': exit_p, 'stopped': stopped, 'tp': taken_profit,
                           'opt_pct': round((exit_p - entry) / entry * 100, 1)})
        cash += cost + pnl
        daily.append({'date': d, 'n': len(day), 'invested': cost, 'pnl': pnl, 'balance': cash})
    return round(cash, 2), trades, daily

# ── Grid search ───────────────────────────────────────────────────────────────
print("Running grid search...")

# V2 baseline
baseline_alerts = [r for r in results if
    r['cp'] == 'C' and r['delta'] >= 0.30 and
    7 <= r['dte'] <= 30 and r['vol_oi'] < 5 and r['ask7d'] < 0.75]
baseline_bal, _, _ = simulate(baseline_alerts)
print(f"Baseline (v2): ${baseline_bal} | {len(baseline_alerts)} alerts")

grid = {
    'min_delta':  [0.30, 0.35, 0.40, 0.45],
    'min_dte':    [5, 7, 10],
    'max_dte':    [21, 25, 30],
    'max_vol_oi': [2.0, 3.0, 5.0],
    'max_ask7d':  [0.60, 0.65, 0.70, 0.75],
    'max_trades': [3, 5],
    'stop_pct':   [None, 0.40, 0.50],
    'sort_key':   ['delta', 'premium'],
}

combos   = list(itertools.product(*grid.values()))
keys     = list(grid.keys())
searched = 0
top      = []

for combo in combos:
    p = dict(zip(keys, combo))
    if p['min_dte'] >= p['max_dte']: continue
    alerts = [r for r in results if
        r['cp']     == 'C'            and
        r['delta']  >= p['min_delta'] and
        p['min_dte'] <= r['dte'] <= p['max_dte'] and
        r['vol_oi'] <  p['max_vol_oi'] and
        r['ask7d']  <  p['max_ask7d']]
    if len(alerts) < 3: continue  # need at least 3 trades to be meaningful
    bal, trd, _ = simulate(alerts, max_trades=p['max_trades'],
                           stop_pct=p['stop_pct'], sort_key=p['sort_key'])
    wins = sum(1 for t in trd if t['direction_win'])
    wr   = round(wins / len(trd) * 100, 1) if trd else 0
    top.append({'params': p, 'balance': bal, 'n_alerts': len(alerts),
                'n_trades': len(trd), 'win_rate': wr,
                'vs_baseline': round(bal - baseline_bal, 2)})
    searched += 1

top.sort(key=lambda x: x['balance'], reverse=True)
top20 = top[:20]
best  = top[0]

print(f"Searched {searched} combinations")
print(f"Best: ${best['balance']} | params: {best['params']}")

# ── Run full simulation with best params ──────────────────────────────────────
bp = best['params']
best_alerts = [r for r in results if
    r['cp']     == 'C'           and
    r['delta']  >= bp['min_delta'] and
    bp['min_dte'] <= r['dte'] <= bp['max_dte'] and
    r['vol_oi'] <  bp['max_vol_oi'] and
    r['ask7d']  <  bp['max_ask7d']]

best_bal, best_trades, best_daily = simulate(
    best_alerts, max_trades=bp['max_trades'],
    stop_pct=bp['stop_pct'], sort_key=bp['sort_key'])

wins     = sum(1 for t in best_trades if t['direction_win'])
win_rate = round(wins / len(best_trades) * 100, 1) if best_trades else 0
improvement = round((best_bal - baseline_bal) / baseline_bal * 100, 1)

# ── Build HTML (no f-strings to avoid CSS brace conflicts) ───────────────────
def pct_col(v):
    if v > 30:  return '#3fb950'
    if v > 0:   return '#57ab5a'
    if v > -30: return '#e87d79'
    return '#f85149'

def pm(v): return ('+' if v >= 0 else '') + str(round(v, 2))

# Grid search table rows
grid_rows = ''
for i, row in enumerate(top20):
    p   = row['params']
    bal = row['balance']
    col = '#3fb950' if bal >= baseline_bal else '#f85149'
    vs  = ('+' if row['vs_baseline'] >= 0 else '') + '$' + str(row['vs_baseline'])
    stop_str = str(int(p['stop_pct']*100))+'%' if p['stop_pct'] else 'None'
    grid_rows += (
        '<tr>'
        f'<td style="color:var(--muted)">#{i+1}</td>'
        f'<td style="color:{col};font-weight:700">${bal}</td>'
        f'<td style="color:{col}">{vs}</td>'
        f'<td>{row["win_rate"]}%</td>'
        f'<td>{row["n_trades"]}</td>'
        f'<td>≥{p["min_delta"]}</td>'
        f'<td>{p["min_dte"]}–{p["max_dte"]}d</td>'
        f'<td>&lt;{p["max_vol_oi"]}</td>'
        f'<td>&lt;{p["max_ask7d"]}</td>'
        f'<td>{p["max_trades"]}</td>'
        f'<td>{stop_str}</td>'
        f'<td>{p["sort_key"]}</td>'
        '</tr>'
    )

# Trade detail rows
trade_rows = ''
for t in best_trades:
    pc = '#3fb950' if t['pnl'] >= 0 else '#f85149'
    tags = ''
    if t.get('stopped'): tags += '<span style="color:#ffa657;font-size:10px"> STOP</span>'
    if t.get('tp'):      tags += '<span style="color:#58a6ff;font-size:10px"> TP</span>'
    trade_rows += (
        '<tr>'
        f'<td><span style="color:var(--blue);font-family:monospace;font-size:11px">{t["date"]}</span></td>'
        f'<td><strong>{t["ticker"]}</strong></td>'
        f'<td style="font-size:11px">{t["sym"]}</td>'
        f'<td>{t["dte"]}d</td>'
        f'<td>δ{round(t["delta"],2)}</td>'
        f'<td>${round(t["entry_opt"],3)}</td>'
        f'<td>${round(t["exit_p"],3)}</td>'
        f'<td style="color:{pct_col(t["stk_chg"])}">{("+" if t["stk_chg"]>=0 else "")}{round(t["stk_chg"],1)}%</td>'
        f'<td style="color:{pct_col(t["opt_pct"])}">{("+" if t["opt_pct"]>=0 else "")}{t["opt_pct"]}%</td>'
        f'<td style="color:{pc};font-weight:700">{("+" if t["pnl"]>=0 else "")}${round(t["pnl"],2)}{tags}</td>'
        '</tr>'
    )

# Daily log rows
daily_rows = ''
running = 1000.0
for row in best_daily:
    pc  = '#3fb950' if row['pnl'] >= 0 else '#f85149'
    chg = row['balance'] - running
    running = row['balance']
    daily_rows += (
        '<tr>'
        f'<td><span style="color:var(--blue);font-family:monospace;font-size:11px">{row["date"]}</span></td>'
        f'<td>{row["n"]}</td>'
        f'<td>${round(row["invested"],2)}</td>'
        f'<td style="color:{pc};font-weight:700">{("+" if row["pnl"]>=0 else "")}${round(row["pnl"],2)}</td>'
        f'<td><strong>${round(row["balance"],2)}</strong></td>'
        '</tr>'
    )

# Chart data
bal_labels = json.dumps(['Start'] + [r['date'] for r in best_daily])
bal_data   = json.dumps([1000.0] + [round(r['balance'],2) for r in best_daily])
pnl_labels = json.dumps([r['date'] for r in best_daily])
pnl_data   = json.dumps([round(r['pnl'],2) for r in best_daily])

top20_labels  = json.dumps([f"#{i+1}" for i in range(len(top20))])
top20_balance = json.dumps([r['balance'] for r in top20])
top20_wr      = json.dumps([r['win_rate'] for r in top20])

stop_str = str(int(bp['stop_pct']*100))+'%' if bp['stop_pct'] else 'None'

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>UW Flow v4 &mdash; Fine-Tuned Backtest</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
:root{{--bg:#0d1117;--bg2:#161b22;--bg3:#21262d;--border:#30363d;--text:#e6edf3;--muted:#8b949e;--green:#3fb950;--red:#f85149;--yellow:#d29922;--blue:#58a6ff;--orange:#ffa657;}}
*{{box-sizing:border-box;margin:0;padding:0;}}
body{{background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-size:13px;}}
.container{{max-width:1400px;margin:0 auto;padding:24px 16px;}}
.header{{border-bottom:1px solid var(--border);padding-bottom:20px;margin-bottom:28px;}}
.header h1{{font-size:22px;font-weight:700;}}
.header p{{color:var(--muted);margin-top:6px;}}
h2{{font-size:15px;font-weight:600;margin-bottom:14px;padding-bottom:8px;border-bottom:1px solid var(--border);}}
.section{{margin-bottom:36px;}}
.kpi-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:28px;}}
.kpi{{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:16px;}}
.kpi .lbl{{color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.8px;margin-bottom:8px;}}
.kpi .val{{font-size:26px;font-weight:700;line-height:1;}}
.kpi .sub{{color:var(--muted);font-size:11px;margin-top:5px;}}
.params-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin-bottom:24px;}}
.param{{background:var(--bg3);border:1px solid var(--orange);border-radius:8px;padding:14px;}}
.param .pk{{color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.6px;margin-bottom:6px;}}
.param .pv{{font-size:18px;font-weight:700;color:var(--orange);}}
.param .pd{{font-size:11px;color:var(--muted);margin-top:4px;}}
.vs-box{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:28px;}}
.vs-card{{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:20px;}}
.vs-card.winner{{border-color:rgba(63,185,80,.5);background:rgba(63,185,80,.03);}}
.vs-card h3{{font-size:12px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);margin-bottom:12px;}}
.vs-card .big{{font-size:36px;font-weight:700;}}
.stat{{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border);font-size:12px;}}
.stat:last-child{{border-bottom:none;}}
.stat .sk{{color:var(--muted);}}
.chart-grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:28px;}}
.chart-card{{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:16px;}}
.chart-card h3{{font-size:12px;color:var(--muted);margin-bottom:12px;}}
.chart-card canvas{{max-height:220px;}}
@media(max-width:800px){{.chart-grid,.vs-box,.params-grid{{grid-template-columns:1fr;}}}}
.table-wrap{{overflow-x:auto;border-radius:8px;border:1px solid var(--border);}}
table{{width:100%;border-collapse:collapse;font-size:12px;}}
thead th{{background:var(--bg3);color:var(--muted);font-weight:600;text-transform:uppercase;font-size:10px;letter-spacing:.5px;padding:10px 12px;text-align:left;border-bottom:1px solid var(--border);white-space:nowrap;}}
tbody tr{{border-bottom:1px solid var(--border);}}
tbody tr:last-child{{border-bottom:none;}}
tbody tr:hover{{background:var(--bg3);}}
tbody td{{padding:9px 12px;vertical-align:middle;white-space:nowrap;}}
.note{{color:var(--muted);font-size:11px;padding:10px 14px;background:var(--bg2);border-radius:6px;border-left:3px solid var(--orange);margin-top:10px;line-height:1.6;}}
</style>
</head>
<body>
<div class="container">

<div class="header">
  <h1>&#x1F9EC; UW Flow v4 &mdash; Fine-Tuned Backtest</h1>
  <p>Grid search across {searched:,} parameter combinations &bull; Best combo shown below &bull; Baseline (v2): ${baseline_bal} &rarr; Optimised: <strong style="color:var(--green)">${best_bal}</strong> ({("+" if improvement>=0 else "")}{improvement}% improvement)</p>
</div>

<!-- Best params -->
<div class="section">
  <h2>&#x2728; Optimal Parameters Found</h2>
  <div class="params-grid">
    <div class="param"><div class="pk">Min Delta</div><div class="pv">&ge;{bp["min_delta"]}</div><div class="pd">Higher delta = stronger conviction</div></div>
    <div class="param"><div class="pk">DTE Range</div><div class="pv">{bp["min_dte"]}–{bp["max_dte"]} days</div><div class="pd">Days to expiry sweet spot</div></div>
    <div class="param"><div class="pk">Max Vol/OI</div><div class="pv">&lt;{bp["max_vol_oi"]}</div><div class="pd">Lower = more unusual, less chased</div></div>
    <div class="param"><div class="pk">Max Ask% 7d</div><div class="pv">&lt;{bp["max_ask7d"]}</div><div class="pd">Not already overbought</div></div>
    <div class="param"><div class="pk">Max Trades/Day</div><div class="pv">{bp["max_trades"]}</div><div class="pd">Best alerts only</div></div>
    <div class="param"><div class="pk">Stop Loss</div><div class="pv">{stop_str}</div><div class="pd">Hard exit on losers</div></div>
    <div class="param"><div class="pk">Sort Priority</div><div class="pv">{bp["sort_key"].title()}</div><div class="pd">How to rank same-day alerts</div></div>
  </div>
</div>

<!-- vs baseline -->
<div class="section">
  <h2>&#x1F4CA; Optimised vs v2 Baseline</h2>
  <div class="vs-box">
    <div class="vs-card">
      <h3>v2 Baseline</h3>
      <div class="big" style="color:var(--muted)">${baseline_bal}</div>
      <div style="color:var(--muted);font-size:11px;margin-bottom:14px">+{round((baseline_bal-1000)/10,1)}% on $1,000</div>
      <div class="stat"><span class="sk">Filter</span><span>δ≥0.30, DTE 7-30, vol/OI&lt;5, ask7d&lt;0.75</span></div>
      <div class="stat"><span class="sk">Trades</span><span>9</span></div>
      <div class="stat"><span class="sk">Stop loss</span><span>None</span></div>
      <div class="stat"><span class="sk">Sort</span><span>Delta</span></div>
    </div>
    <div class="vs-card winner">
      <h3>v4 Optimised &#x2728;</h3>
      <div class="big" style="color:var(--green)">${best_bal}</div>
      <div style="color:var(--muted);font-size:11px;margin-bottom:14px">+{round((best_bal-1000)/10,1)}% on $1,000</div>
      <div class="stat"><span class="sk">Filter</span><span>δ≥{bp["min_delta"]}, DTE {bp["min_dte"]}-{bp["max_dte"]}, vol/OI&lt;{bp["max_vol_oi"]}, ask7d&lt;{bp["max_ask7d"]}</span></div>
      <div class="stat"><span class="sk">Trades</span><span>{len(best_trades)}</span></div>
      <div class="stat"><span class="sk">Stop loss</span><span>{stop_str}</span></div>
      <div class="stat"><span class="sk">Sort</span><span>{bp["sort_key"].title()}</span></div>
    </div>
  </div>
</div>

<!-- KPIs -->
<div class="kpi-grid">
  <div class="kpi"><div class="lbl">Starting Capital</div><div class="val" style="color:var(--blue)">$1,000</div><div class="sub">Mar 31, 2026</div></div>
  <div class="kpi"><div class="lbl">Final Balance</div><div class="val" style="color:var(--green)">${best_bal}</div><div class="sub">Apr 10, 2026</div></div>
  <div class="kpi"><div class="lbl">Total Return</div><div class="val" style="color:var(--green)">+{round((best_bal-1000)/10,1)}%</div><div class="sub">10 days</div></div>
  <div class="kpi"><div class="lbl">Win Rate</div><div class="val" style="color:var(--green)">{win_rate}%</div><div class="sub">{wins}/{len(best_trades)} trades</div></div>
  <div class="kpi"><div class="lbl">Improvement</div><div class="val" style="color:var(--orange)">{("+" if improvement>=0 else "")}{improvement}%</div><div class="sub">vs v2 baseline</div></div>
  <div class="kpi"><div class="lbl">Combos Tested</div><div class="val" style="color:var(--muted)">{searched:,}</div><div class="sub">grid search</div></div>
</div>

<!-- Charts -->
<div class="chart-grid">
  <div class="chart-card"><h3>Portfolio Balance — Optimised</h3><canvas id="chartBal"></canvas></div>
  <div class="chart-card"><h3>Daily P&amp;L — Optimised</h3><canvas id="chartPnl"></canvas></div>
  <div class="chart-card"><h3>Top 20 Combos — Final Balance</h3><canvas id="chartGrid"></canvas></div>
  <div class="chart-card"><h3>Top 20 Combos — Win Rate</h3><canvas id="chartWR"></canvas></div>
</div>

<!-- Grid search results -->
<div class="section">
  <h2>&#x1F50D; Top 20 Parameter Combinations ({searched:,} tested)</h2>
  <div class="table-wrap">
    <table>
      <thead><tr><th>#</th><th>Balance</th><th>vs Baseline</th><th>Win%</th><th>Trades</th><th>Delta</th><th>DTE</th><th>Vol/OI</th><th>Ask7d</th><th>MaxTrades</th><th>Stop</th><th>Sort</th></tr></thead>
      <tbody>{grid_rows}</tbody>
    </table>
  </div>
</div>

<!-- Trade detail -->
<div class="section">
  <h2>&#x1F9FE; Trade Detail — Best Combination</h2>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Date</th><th>Ticker</th><th>Contract</th><th>DTE</th><th>Delta</th><th>Entry</th><th>Exit</th><th>Stock%</th><th>Opt%</th><th>P&amp;L</th></tr></thead>
      <tbody>{trade_rows}</tbody>
    </table>
  </div>
</div>

<!-- Daily log -->
<div class="section">
  <h2>&#x1F4C5; Daily Log</h2>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Date</th><th>Trades</th><th>Invested</th><th>P&amp;L</th><th>Balance</th></tr></thead>
      <tbody>{daily_rows}</tbody>
    </table>
  </div>
  <div class="note">Entry price = close price on alert day (same as v2). P&amp;L = delta-approximated. Not actual fills. Grid searched {searched:,} combinations of delta, DTE, vol/OI, ask7d, max trades, stop loss, and sort priority.</div>
</div>

<div style="text-align:center;color:var(--muted);font-size:11px;padding:24px 0 12px">
  Generated Apr 10, 2026 &bull; Unusual Whales API &bull; Not financial advice
</div>
</div>

<script>
Chart.defaults.color='#8b949e';
Chart.defaults.borderColor='#30363d';
Chart.defaults.font.size=11;

new Chart(document.getElementById('chartBal'),{{
  type:'line',
  data:{{labels:{bal_labels},datasets:[{{label:'Balance',data:{bal_data},borderColor:'#3fb950',backgroundColor:'rgba(63,185,80,0.1)',tension:0.3,fill:true,pointRadius:5}}]}},
  options:{{responsive:true,plugins:{{legend:{{display:false}},tooltip:{{callbacks:{{label:function(c){{return'$'+c.raw.toFixed(2);}}}}}}}},scales:{{y:{{ticks:{{callback:function(v){{return'$'+v;}}}},grid:{{color:'#21262d'}}}},x:{{grid:{{color:'#21262d'}}}}}}}}
}});

var pnls={pnl_data};
new Chart(document.getElementById('chartPnl'),{{
  type:'bar',
  data:{{labels:{pnl_labels},datasets:[{{label:'P&L',data:pnls,backgroundColor:pnls.map(function(v){{return v>=0?'rgba(63,185,80,0.55)':'rgba(248,81,73,0.5)'}}),borderColor:pnls.map(function(v){{return v>=0?'#3fb950':'#f85149'}}),borderWidth:1,borderRadius:4}}]}},
  options:{{responsive:true,plugins:{{legend:{{display:false}},tooltip:{{callbacks:{{label:function(c){{return(c.raw>=0?'+':'')+'$'+c.raw.toFixed(2);}}}}}}}},scales:{{y:{{ticks:{{callback:function(v){{return'$'+v;}}}},grid:{{color:'#21262d'}}}},x:{{grid:{{color:'#21262d'}}}}}}}}
}});

var gb={top20_balance};
new Chart(document.getElementById('chartGrid'),{{
  type:'bar',
  data:{{labels:{top20_labels},datasets:[{{label:'Balance',data:gb,backgroundColor:gb.map(function(v){{return v>={baseline_bal}?'rgba(63,185,80,0.55)':'rgba(248,81,73,0.4)'}}),borderColor:gb.map(function(v){{return v>={baseline_bal}?'#3fb950':'#f85149'}}),borderWidth:1,borderRadius:3}}]}},
  options:{{responsive:true,plugins:{{legend:{{display:false}}}},scales:{{y:{{ticks:{{callback:function(v){{return'$'+v;}}}},grid:{{color:'#21262d'}}}},x:{{grid:{{color:'#21262d'}}}}}}}}
}});

new Chart(document.getElementById('chartWR'),{{
  type:'bar',
  data:{{labels:{top20_labels},datasets:[{{label:'Win%',data:{top20_wr},backgroundColor:'rgba(88,166,255,0.5)',borderColor:'#58a6ff',borderWidth:1,borderRadius:3}}]}},
  options:{{responsive:true,plugins:{{legend:{{display:false}}}},scales:{{y:{{min:0,max:100,ticks:{{callback:function(v){{return v+'%'}}}},grid:{{color:'#21262d'}}}},x:{{grid:{{color:'#21262d'}}}}}}}}
}});
</script>
</body>
</html>"""

with open('C:/Temp/uw_report_v4.html', 'w', encoding='utf-8') as f:
    f.write(html)

print(f"\n{'='*60}")
print(f"BEST COMBINATION")
print(f"{'='*60}")
print(f"Balance:   ${best_bal} (baseline: ${baseline_bal}, improvement: {('+' if improvement>=0 else '')}{improvement}%)")
print(f"Win rate:  {win_rate}% ({wins}/{len(best_trades)} trades)")
print(f"Params:    delta>={bp['min_delta']}, DTE {bp['min_dte']}-{bp['max_dte']}, vol/OI<{bp['max_vol_oi']}, ask7d<{bp['max_ask7d']}, max_trades={bp['max_trades']}, stop={stop_str}, sort={bp['sort_key']}")
print(f"\nSaved: C:/Temp/uw_report_v4.html")
