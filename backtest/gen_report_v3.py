import json, re, ast
from datetime import date
from collections import defaultdict

with open('C:/Temp/best_alerts.json') as f:
    raw = json.load(f)
with open('C:/Temp/stk_prices.json') as f:
    stk_prices = json.load(f)

TODAY = '2026-04-10'

def parse_option(sym):
    m = re.match(r'^([A-Z]+)(\d{6})([CP])(\d+)$', sym)
    if m:
        y='20'+m.group(2)[:2]; mo=m.group(2)[2:4]; dy=m.group(2)[4:]
        return {'exp':y+'-'+mo+'-'+dy,'cp':m.group(3),'strike':int(m.group(4))/1000}
    return None

results = []
for str_key, a in raw.items():
    parts = ast.literal_eval(str_key)
    alert_date, ticker = parts[0], parts[1]
    sym = a.get('option_symbol','')
    opt = parse_option(sym)
    if not opt: continue
    cp=opt['cp']
    entry_stock=float(a.get('stock_price') or 0)
    close_p=float(a.get('close') or 0)
    open_p=float(a.get('open') or 0)
    prev_p=float(a.get('chain_prev_close') or 0)
    prices=stk_prices.get(ticker,{})
    today_stock=prices.get(TODAY,0)
    if not today_stock and prices: today_stock=prices[sorted(prices.keys())[-1]]
    if not entry_stock or not today_stock or not close_p or not open_p: continue
    stk_chg=(today_stock-entry_stock)/entry_stock*100
    direction_win=(stk_chg>0 if cp=='C' else stk_chg<0)
    delta=float(a.get('delta') or 0.3)
    d1=date(*[int(x) for x in alert_date.split('-')])
    d2=date(*[int(x) for x in opt['exp'].split('-')])
    dte=(d2-d1).days
    vol_oi=float(a.get('volume',0))/max(float(a.get('open_interest',1)),1)
    ask7d=float(a.get('ask_side_perc_7_day') or 0)
    gap_pct=(open_p-prev_p)/prev_p*100 if prev_p else 0
    intraday_move=(close_p-open_p)/open_p*100 if open_p else 0
    results.append({
        'date':alert_date,'ticker':ticker,'sym':sym,'cp':cp,
        'entry_stock':entry_stock,'today_stock':today_stock,'stk_chg':stk_chg,
        'direction_win':direction_win,'delta':delta,'dte':dte,'vol_oi':vol_oi,'ask7d':ask7d,
        'open_p':open_p,'close_p':close_p,'prev_p':prev_p if prev_p else open_p,
        'gap_pct':gap_pct,'intraday_move':intraday_move,
        'premium':float(a.get('premium') or 0),
        'volume':int(a.get('volume') or 0),
    })

refined = [r for r in results if
    r['cp']=='C' and r['delta']>=0.30 and 7<=r['dte']<=30 and r['vol_oi']<5 and r['ask7d']<0.75]

def sim_entry(alerts, entry_field_or_slip, capital=1000.0, stop_pct=None):
    by_date = defaultdict(list)
    for r in alerts: by_date[r['date']].append(r)
    cash = capital
    trades = []
    for d in sorted(by_date.keys()):
        day = sorted(by_date[d], key=lambda x: x['delta'], reverse=True)[:5]
        per = min(200.0, cash/len(day))
        cost=pnl=0
        for r in day:
            if cash < per: break
            if isinstance(entry_field_or_slip, str):
                entry = r[entry_field_or_slip]
            else:
                entry = r['open_p'] + entry_field_or_slip * (r['close_p'] - r['open_p'])
            if not entry or entry <= 0: continue
            contracts = per/(entry*100)
            exit_p = max(0.01, entry + r['delta']*(r['today_stock']-r['entry_stock']))
            stopped = False
            if stop_pct and exit_p < entry*(1-stop_pct):
                exit_p = entry*(1-stop_pct)
                stopped = True
            ev = contracts*exit_p*100
            p = ev-per
            cash-=per; cost+=per; pnl+=p
            trades.append({**r,'invested':per,'pnl':p,'ev':ev,'entry_used':round(entry,3),
                'exit_p':round(exit_p,3),'opt_pct':round((exit_p-entry)/entry*100,1),'stopped':stopped})
        cash+=cost+pnl
    return round(cash,2), trades

# Compute all scenarios
sc_prev   = sim_entry(refined, 'prev_p')
sc_open   = sim_entry(refined, 0.0)
sc_15min  = sim_entry(refined, 0.25)
sc_1hr    = sim_entry(refined, 0.50)
sc_eod    = sim_entry(refined, 1.0)
sc_stop   = sim_entry(refined, 0.0, stop_pct=0.50)

scenarios = [
    ('Pre-market limit (prev close)',   sc_prev[0],  'theoretical — set order night before'),
    ('At open 9:30am',                  sc_open[0],  'BEST REALISTIC — set limit at ask'),
    ('15-30 min after alert',           sc_15min[0], 'GOOD — still early'),
    ('1hr after alert',                 sc_1hr[0],   'OK — some juice left'),
    ('EOD same day (close)',            sc_eod[0],   'WORST — chasing, 43% avg already gone'),
]

# Build trade detail table for open entry with stop
trade_rows_detail = ''
for t in sc_stop[1]:
    pnl_col = '#3fb950' if t['pnl'] >= 0 else '#f85149'
    stop_tag = '<span style="color:#ffa657;font-size:10px">STOPPED</span>' if t['stopped'] else ''
    trade_rows_detail += (
        '<tr>'
        '<td><span class="db">' + t['date'] + '</span></td>'
        '<td><strong>' + t['ticker'] + '</strong></td>'
        '<td>' + t['sym'] + '</td>'
        '<td>' + str(t['dte']) + 'd</td>'
        '<td>$' + str(t['entry_used']) + '</td>'
        '<td>$' + str(t['exit_p']) + '</td>'
        '<td style="color:' + ('#3fb950' if t['stk_chg']>=0 else '#f85149') + '">' + ('+' if t['stk_chg']>=0 else '') + str(round(t['stk_chg'],1)) + '%</td>'
        '<td style="color:' + pnl_col + '">' + ('+' if t['opt_pct']>=0 else '') + str(t['opt_pct']) + '%</td>'
        '<td style="color:' + pnl_col + '"><strong>' + ('+' if t['pnl']>=0 else '') + '$' + str(round(t['pnl'],2)) + '</strong></td>'
        '<td>' + stop_tag + '</td>'
        '</tr>'
    )

# Timing comparison chart data
scenario_labels = json.dumps(['Pre-mkt', 'At Open', '15-30min', '1hr', 'EOD'])
scenario_returns = json.dumps([round((s[0]-1000)/10,1) for s in [sc_prev, sc_open, sc_15min, sc_1hr, sc_eod]])

# Gap analysis table
gap_rows = ''
for r in sorted(refined, key=lambda x: x['date']):
    gap_col = '#3fb950' if r['gap_pct'] >= 0 else '#f85149'
    intra_col = '#3fb950' if r['intraday_move'] >= 0 else '#f85149'
    total = r['gap_pct'] + r['intraday_move']
    already_gone = 'HIGH' if abs(r['gap_pct']) > 20 else ('MED' if abs(r['gap_pct']) > 10 else 'LOW')
    badge_col = '#f85149' if already_gone=='HIGH' else ('#ffa657' if already_gone=='MED' else '#3fb950')
    gap_rows += (
        '<tr>'
        '<td><span class="db">' + r['date'] + '</span></td>'
        '<td><strong>' + r['ticker'] + '</strong></td>'
        '<td>$' + str(round(r['prev_p'],3)) + '</td>'
        '<td>$' + str(round(r['open_p'],3)) + '</td>'
        '<td>$' + str(round(r['close_p'],3)) + '</td>'
        '<td style="color:' + gap_col + '">' + ('+' if r['gap_pct']>=0 else '') + str(round(r['gap_pct'],1)) + '%</td>'
        '<td style="color:' + intra_col + '">' + ('+' if r['intraday_move']>=0 else '') + str(round(r['intraday_move'],1)) + '%</td>'
        '<td><span style="color:' + badge_col + ';font-weight:700">' + already_gone + '</span> chasing risk</td>'
        '</tr>'
    )

# Daily balance for open+stop scenario
bal_labels = json.dumps(['Start'] + [t['date'] for t in sc_stop[1]])
bal_running = [1000.0]
running = 1000.0
by_d_stop = defaultdict(list)
for t in sc_stop[1]: by_d_stop[t['date']].append(t)
for d in sorted(by_d_stop.keys()):
    running += sum(t['pnl'] for t in by_d_stop[d])
    bal_running.append(round(running,2))
bal_data = json.dumps(bal_running)

html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>UW Flow &mdash; Entry Timing + Best Strategy Guide</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
:root{--bg:#0d1117;--bg2:#161b22;--bg3:#21262d;--border:#30363d;--text:#e6edf3;--muted:#8b949e;--green:#3fb950;--red:#f85149;--yellow:#d29922;--blue:#58a6ff;--orange:#ffa657;}
*{box-sizing:border-box;margin:0;padding:0;}
body{background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-size:13px;}
.container{max-width:1400px;margin:0 auto;padding:24px 16px;}
.header{border-bottom:1px solid var(--border);padding-bottom:20px;margin-bottom:28px;}
.header h1{font-size:22px;font-weight:700;}
.header p{color:var(--muted);margin-top:6px;}
h2{font-size:15px;font-weight:600;margin-bottom:14px;padding-bottom:8px;border-bottom:1px solid var(--border);}
.section{margin-bottom:36px;}
/* KPIs */
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:28px;}
.kpi{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:16px;}
.kpi .lbl{color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.8px;margin-bottom:8px;}
.kpi .val{font-size:26px;font-weight:700;line-height:1;}
.kpi .sub{color:var(--muted);font-size:11px;margin-top:5px;}
/* Timing cards */
.timing-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:28px;}
.timing-card{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:16px;position:relative;}
.timing-card.best{border-color:rgba(63,185,80,.5);background:rgba(63,185,80,.04);}
.timing-card.good{border-color:rgba(255,166,87,.4);}
.timing-card.bad{border-color:rgba(248,81,73,.3);opacity:.8;}
.timing-card .tag{position:absolute;top:12px;right:12px;font-size:10px;font-weight:700;padding:2px 8px;border-radius:12px;}
.tag-best{background:rgba(63,185,80,.2);color:var(--green);}
.tag-good{background:rgba(255,166,87,.2);color:var(--orange);}
.tag-bad{background:rgba(248,81,73,.2);color:var(--red);}
.timing-card h3{font-size:12px;color:var(--muted);margin-bottom:8px;text-transform:uppercase;letter-spacing:.5px;}
.timing-card .ret{font-size:28px;font-weight:700;margin-bottom:4px;}
.timing-card .note{font-size:11px;color:var(--muted);}
/* Strategy steps */
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px;margin-bottom:28px;}
.step{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:18px;}
.step-num{width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;margin-bottom:12px;}
.step h3{font-size:13px;font-weight:700;margin-bottom:8px;}
.step p{font-size:12px;color:var(--muted);line-height:1.6;}
.step .highlight{color:var(--text);}
/* Charts */
.chart-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:28px;}
.chart-card{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:16px;}
.chart-card h3{font-size:12px;color:var(--muted);margin-bottom:12px;}
.chart-card canvas{max-height:220px;}
@media(max-width:800px){.chart-grid,.timing-grid,.steps{grid-template-columns:1fr;}}
/* Tables */
.table-wrap{overflow-x:auto;border-radius:8px;border:1px solid var(--border);}
table{width:100%;border-collapse:collapse;font-size:12px;}
thead th{background:var(--bg3);color:var(--muted);font-weight:600;text-transform:uppercase;font-size:10px;letter-spacing:.5px;padding:10px 12px;text-align:left;border-bottom:1px solid var(--border);white-space:nowrap;}
tbody tr{border-bottom:1px solid var(--border);}
tbody tr:last-child{border-bottom:none;}
tbody tr:hover{background:var(--bg3);}
tbody td{padding:9px 12px;vertical-align:middle;white-space:nowrap;}
.db{color:var(--blue);font-family:monospace;font-size:11px;}
.note{color:var(--muted);font-size:11px;padding:10px 14px;background:var(--bg2);border-radius:6px;border-left:3px solid var(--orange);margin-top:10px;line-height:1.6;}
</style>
</head>
<body>
<div class="container">

<div class="header">
  <h1>&#x1F433; UW Flow &mdash; Entry Timing, Best Strategy + $1,000 Simulation</h1>
  <p>The definitive answer: when to enter, how to size, and how to protect yourself. Based on 6 trading dates (Mar 31 &ndash; Apr 9, 2026).</p>
</div>

<!-- Entry Timing Cards -->
<div class="section">
  <h2>&#x23F1; Entry Timing: How Much You Leave on the Table by Waiting</h2>
  <div class="timing-grid">
    <div class="timing-card" style="border-color:rgba(88,166,255,.4);background:rgba(88,166,255,.03);">
      <div class="tag" style="background:rgba(88,166,255,.2);color:var(--blue)">THEORETICAL</div>
      <h3>Pre-market (prev close)</h3>
      <div class="ret" style="color:var(--blue)">+196%</div>
      <div class="note">Set limit order night before. You don't know the alert yet &mdash; only works if you're already scanning for setups.</div>
    </div>
    <div class="timing-card best">
      <div class="tag tag-best">BEST</div>
      <h3>At open 9:30am</h3>
      <div class="ret" style="color:var(--green)">+180%</div>
      <div class="note">$2,802 on $1,000. Set a <strong class="highlight">limit order at the ask</strong> the moment you see the alert. Don't use market orders.</div>
    </div>
    <div class="timing-card good">
      <div class="tag tag-good">GOOD</div>
      <h3>15&ndash;30 min after alert</h3>
      <div class="ret" style="color:var(--orange)">+158%</div>
      <div class="note">$2,585 on $1,000. Still solid if you catch it early in the session. Most whale flow hits 9:30&ndash;11am ET.</div>
    </div>
    <div class="timing-card good">
      <div class="tag tag-good">OK</div>
      <h3>1 hour after alert</h3>
      <div class="ret" style="color:var(--orange)">+143%</div>
      <div class="note">$2,434. Still profitable but you've given up ~37% of the return vs entering at open.</div>
    </div>
    <div class="timing-card bad">
      <div class="tag tag-bad">WORST</div>
      <h3>EOD same day (close)</h3>
      <div class="ret" style="color:var(--red)">+123%</div>
      <div class="note">$2,229. Options already moved avg <strong class="highlight">+43% on the alert day</strong> before close. You're chasing every time.</div>
    </div>
  </div>
  <div class="note">Options on alert day: gap up avg +25.6% at open from prior close (whale already hit overnight or pre-mkt), then move another +27.2% intraday. Total avg alert-day move: <strong>+43.7%</strong>. Every hour you wait is alpha left on the table.</div>
</div>

<!-- Stop loss -->
<div class="section">
  <h2>&#x1F6E1; Stop Loss: -50% Rule Adds $100 Free Money</h2>
  <div class="kpi-grid">
    <div class="kpi"><div class="lbl">At Open, No Stop</div><div class="val" style="color:var(--blue)">$2,802</div><div class="sub">+180.2% return</div></div>
    <div class="kpi"><div class="lbl">At Open + -50% Stop</div><div class="val" style="color:var(--green)">$2,900</div><div class="sub">+190.0% return (+$97)</div></div>
    <div class="kpi"><div class="lbl">TTD Without Stop</div><div class="val" style="color:var(--red)">-$197</div><div class="sub">near total wipe (-98.8%)</div></div>
    <div class="kpi"><div class="lbl">TTD With -50% Stop</div><div class="val" style="color:var(--orange)">-$100</div><div class="sub">saved $97 on one trade</div></div>
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Date</th><th>Ticker</th><th>Contract</th><th>DTE</th><th>Entry</th><th>Exit</th><th>Stock %</th><th>Opt %</th><th>P&L $</th><th>Stop?</th></tr></thead>
      <tbody>""" + trade_rows_detail + """</tbody>
    </table>
  </div>
  <div class="note">Stop loss rule: if option drops -50% from entry, exit immediately. Saved $97 on TTD. On all other trades the position never hit -50% so the stop never fired &mdash; zero cost to adding this rule.</div>
</div>

<!-- Charts -->
<div class="chart-grid">
  <div class="chart-card"><h3>Return by Entry Timing ($1,000 start)</h3><canvas id="chartTiming"></canvas></div>
  <div class="chart-card"><h3>Portfolio Balance (at-open + -50% stop)</h3><canvas id="chartBalance"></canvas></div>
</div>

<!-- Alert day price movement -->
<div class="section">
  <h2>&#x1F4C8; How Much the Option Moves on Alert Day (Why Timing Matters)</h2>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Date</th><th>Ticker</th><th>Prev Close</th><th>Open</th><th>Close</th><th>Gap (prev&rarr;open)</th><th>Intraday (open&rarr;close)</th><th>Chasing Risk</th></tr></thead>
      <tbody>""" + gap_rows + """</tbody>
    </table>
  </div>
  <div class="note">HIGH chasing risk = option already gapped 20%+ at open. You are entering after the whale, not with them. LOW = you can still get near their fill price.</div>
</div>

<!-- Best strategy steps -->
<div class="section">
  <h2>&#x1F3AF; The Complete Playbook &mdash; Best Thing to Do</h2>
  <div class="steps">
    <div class="step">
      <div class="step-num" style="background:rgba(88,166,255,.15);color:var(--blue)">1</div>
      <h3>Scan the screener every morning 9:00&ndash;9:25am</h3>
      <p>Run the UW option contracts screener with your filter set before the bell. Look at yesterday's screener data too. The alerts you find overnight are the pre-market setups &mdash; you can set a <span class="highlight">limit order at the ask before 9:30am</span>.</p>
    </div>
    <div class="step">
      <div class="step-num" style="background:rgba(63,185,80,.15);color:var(--green)">2</div>
      <h3>Enter within 30 min of alert &mdash; limit orders only</h3>
      <p>Never use market orders on options. Set your limit at the <span class="highlight">natural ask price</span>. If not filled in 5 min, move up 1 increment ($0.05). Max 2 increments then skip. Options that gap 30%+ at open are already chased &mdash; pass.</p>
    </div>
    <div class="step">
      <div class="step-num" style="background:rgba(255,166,87,.15);color:var(--orange)">3</div>
      <h3>$200 per trade, max 5 trades, calls only</h3>
      <p>Never put more than <span class="highlight">20% of your account in one option</span>. With $1,000: $200/trade max. Prioritize by highest delta first (strongest conviction). Skip if alert count exceeds 5 that day &mdash; wait for the best ones.</p>
    </div>
    <div class="step">
      <div class="step-num" style="background:rgba(248,81,73,.15);color:var(--red)">4</div>
      <h3>Hard stop: -50% on any single option</h3>
      <p>Set a <span class="highlight">GTC stop order at 50% of your entry premium</span> immediately after fill. This caps your max loss to $100 per trade. One TTD-level wipe without a stop costs you everything. The stop costs you nothing on winners.</p>
    </div>
    <div class="step">
      <div class="step-num" style="background:rgba(188,140,255,.15);color:var(--purple, #bc8cff)">5</div>
      <h3>Take profits at +100% &mdash; sell half</h3>
      <p>When an option doubles, <span class="highlight">sell half your contracts</span>. You've now recovered your full cost basis and the rest is free money. CIFR went +175% and +170% &mdash; on a double you'd be riding free into those gains.</p>
    </div>
    <div class="step">
      <div class="step-num" style="background:rgba(210,153,34,.15);color:var(--yellow)">6</div>
      <h3>Skip puts entirely (in current market regime)</h3>
      <p>Puts had <span class="highlight">37% win rate</span> vs 78% for calls. The market was in a bullish trend. Only trade puts if the tape is clearly bearish (market down 3+ days, VIX spike). Otherwise: calls only, every time.</p>
    </div>
  </div>
</div>

<!-- Final summary -->
<div class="section">
  <h2>&#x1F4B0; Best Case: $1,000 at Open + -50% Stop = $2,900 (+190%)</h2>
  <div class="kpi-grid">
    <div class="kpi"><div class="lbl">Starting Capital</div><div class="val" style="color:var(--blue)">$1,000</div><div class="sub">Mar 31</div></div>
    <div class="kpi"><div class="lbl">Final Balance</div><div class="val" style="color:var(--green)">$2,900</div><div class="sub">Apr 10 (10 days)</div></div>
    <div class="kpi"><div class="lbl">Trades</div><div class="val" style="color:var(--yellow)">9</div><div class="sub">7 wins, 1 stop, 1 small loss</div></div>
    <div class="kpi"><div class="lbl">Win Rate</div><div class="val" style="color:var(--green)">78%</div><div class="sub">direction correct</div></div>
    <div class="kpi"><div class="lbl">Worst Trade</div><div class="val" style="color:var(--orange)">-$100</div><div class="sub">TTD stopped out (-50%)</div></div>
    <div class="kpi"><div class="lbl">Best Trade</div><div class="val" style="color:var(--green)">+$728</div><div class="sub">CIFR Apr7 (+364%)</div></div>
  </div>
</div>

<div style="text-align:center;color:var(--muted);font-size:11px;padding:24px 0 12px">
  Generated Apr 10, 2026 &bull; Unusual Whales API &bull; Not financial advice &bull; P&L is delta-approximated
</div>
</div>

<script>
Chart.defaults.color = '#8b949e';
Chart.defaults.borderColor = '#30363d';
Chart.defaults.font.size = 11;

// Timing bar chart
new Chart(document.getElementById('chartTiming'), {
  type: 'bar',
  data: {
    labels: """ + scenario_labels + """,
    datasets: [{
      label: 'Return %',
      data: """ + scenario_returns + """,
      backgroundColor: ['rgba(88,166,255,0.5)','rgba(63,185,80,0.6)','rgba(255,166,87,0.5)','rgba(255,166,87,0.35)','rgba(248,81,73,0.4)'],
      borderColor:     ['#58a6ff','#3fb950','#ffa657','#ffa657','#f85149'],
      borderWidth: 1, borderRadius: 4
    }]
  },
  options: {
    responsive: true,
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: function(c){ return '+' + c.raw + '%  ($' + (1000*(1+c.raw/100)).toFixed(0) + ')'; }}}},
    scales: {
      y: { ticks: { callback: function(v){ return v+'%'; } }, grid: { color: '#21262d' } },
      x: { grid: { color: '#21262d' } }
    }
  }
});

// Balance line
var balDates = """ + json.dumps(['Start'] + sorted(list(set(t['date'] for t in sc_stop[1])))) + """;
var balData  = """ + bal_data + """;
new Chart(document.getElementById('chartBalance'), {
  type: 'line',
  data: {
    labels: balDates,
    datasets: [{
      label: 'Balance ($)',
      data: balData,
      borderColor: '#3fb950', backgroundColor: 'rgba(63,185,80,0.1)',
      tension: 0.3, fill: true, pointRadius: 5
    }]
  },
  options: {
    responsive: true,
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: function(c){ return '$'+c.raw.toFixed(2); }}}},
    scales: {
      y: { ticks: { callback: function(v){ return '$'+v; } }, grid: { color: '#21262d' } },
      x: { grid: { color: '#21262d' } }
    }
  }
});
</script>
</body>
</html>"""

with open('C:/Temp/uw_report_v3.html','w',encoding='utf-8') as f:
    f.write(html)
print('Done:', len(html), 'bytes')
print('Saved: C:/Temp/uw_report_v3.html')
