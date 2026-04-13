import json

with open('C:/Temp/report_data.json') as f:
    d = json.load(f)

results = d['all_results']
date_rows = d['date_rows']
exp_rows = d['exp_rows']
top20 = d['top20']
bot10 = d['bot10']


def pct_class(v):
    if v > 20: return 'win-big'
    if v > 0:  return 'win'
    if v > -20: return 'loss'
    return 'loss-big'

def stk_class(v):
    if v > 5: return 'win-big'
    if v > 0: return 'win'
    if v > -5: return 'loss'
    return 'loss-big'

def arrow(v):
    return ('&#9650;' if v >= 0 else '&#9660;')

# Date rows HTML
date_html = ''
for r in date_rows:
    wp = r['win_pct']
    wc = 'win-big' if wp >= 55 else ('win' if wp >= 50 else ('loss' if wp >= 40 else 'loss-big'))
    date_html += (
        '<tr>'
        '<td><span class="date-badge">' + r['date'] + '</span></td>'
        '<td>' + str(r['total']) + '</td>'
        '<td>' + str(r['wins']) + '</td>'
        '<td><span class="badge ' + wc + '">' + str(r['win_pct']) + '%</span></td>'
        '<td class="' + stk_class(r['avg_stk']) + '">' + arrow(r['avg_stk']) + ' ' + ('+' if r['avg_stk'] >= 0 else '') + str(r['avg_stk']) + '%</td>'
        '<td class="' + pct_class(r['avg_opt']) + '">' + ('+' if r['avg_opt'] >= 0 else '') + str(r['avg_opt']) + '%</td>'
        '</tr>'
    )

# Exp rows HTML
exp_html = ''
for r in exp_rows:
    wp = r['win_pct']
    wc = 'win-big' if wp >= 55 else ('win' if wp >= 50 else ('loss' if wp >= 40 else 'loss-big'))
    exp_html += (
        '<tr>'
        '<td>' + r['bucket'] + '</td>'
        '<td>' + str(r['total']) + '</td>'
        '<td>' + str(r['wins']) + '</td>'
        '<td><span class="badge ' + wc + '">' + str(r['win_pct']) + '%</span></td>'
        '<td class="' + pct_class(r['avg_opt']) + '">' + ('+' if r['avg_opt'] >= 0 else '') + str(r['avg_opt']) + '%</td>'
        '</tr>'
    )

def opt_row(r, rank=None):
    prefix = '<td class="rank">#' + str(rank) + '</td>' if rank is not None else ''
    cp_badge = '<span class="contract-badge ' + ('call-badge' if r['cp'] == 'C' else 'put-badge') + '">' + r['cp'] + '</span>'
    return (
        '<tr>'
        + prefix +
        '<td><span class="date-badge">' + r['date'] + '</span></td>'
        '<td><strong>' + r['ticker'] + '</strong></td>'
        '<td>' + cp_badge + ' ' + r['sym'] + '</td>'
        '<td>$' + str(r['strike']) + '</td>'
        '<td>' + r['exp'] + '</td>'
        '<td>$' + str(r['entry_stock']) + '</td>'
        '<td class="' + stk_class(r['stk_chg']) + '">' + ('+' if r['stk_chg'] >= 0 else '') + str(r['stk_chg']) + '%</td>'
        '<td>$' + str(r['entry_opt']) + '</td>'
        '<td>$' + str(r['exit_opt_est']) + '</td>'
        '<td class="' + pct_class(r['opt_pnl_pct']) + '"><strong>' + ('+' if r['opt_pnl_pct'] >= 0 else '') + str(r['opt_pnl_pct']) + '%</strong></td>'
        '<td>$' + '%.2f' % (r['premium'] / 1e6) + 'M</td>'
        '<td>' + '{:,}'.format(r['volume']) + '</td>'
        '<td>' + str(r['ask_side_perc_7_day']) + '%</td>'
        '</tr>'
    )

top20_html = ''.join(opt_row(r, i + 1) for i, r in enumerate(top20))
bot10_html = ''.join(opt_row(r, i + 1) for i, r in enumerate(bot10))

# All alerts table
all_html = ''
for r in sorted(results, key=lambda x: (x['date'], x['ticker'])):
    cp_badge = '<span class="contract-badge ' + ('call-badge' if r['cp'] == 'C' else 'put-badge') + '">' + r['cp'] + '</span>'
    win_cls = 'win-row' if r['direction_win'] else 'loss-row'
    all_html += (
        '<tr class="' + win_cls + '">'
        '<td><span class="date-badge">' + r['date'] + '</span></td>'
        '<td><strong>' + r['ticker'] + '</strong></td>'
        '<td>' + cp_badge + '</td>'
        '<td>' + r['sym'] + '</td>'
        '<td>$' + str(r['strike']) + '</td>'
        '<td>' + r['exp'] + '</td>'
        '<td>' + r['exp_bucket'] + '</td>'
        '<td>$' + str(r['entry_stock']) + '</td>'
        '<td>$' + str(r['today_stock']) + '</td>'
        '<td class="' + stk_class(r['stk_chg']) + '">' + ('+' if r['stk_chg'] >= 0 else '') + str(r['stk_chg']) + '%</td>'
        '<td>$' + str(r['entry_opt']) + '</td>'
        '<td>$' + str(r['exit_opt_est']) + '</td>'
        '<td class="' + pct_class(r['opt_pnl_pct']) + '">' + ('+' if r['opt_pnl_pct'] >= 0 else '') + str(r['opt_pnl_pct']) + '%</td>'
        '<td>' + ('WIN' if r['direction_win'] else 'LOSS') + '</td>'
        '<td>' + (r['sector'] or '') + '</td>'
        '<td>$' + '%.2f' % (r['premium'] / 1e6) + 'M</td>'
        '<td>' + '{:,}'.format(r['volume']) + '</td>'
        '<td>' + str(r['delta']) + '</td>'
        '<td>' + str(r['ask_side_perc_7_day']) + '%</td>'
        '</tr>'
    )

# Chart data
chart_dates  = json.dumps([r['date'] for r in date_rows])
chart_wins   = json.dumps([r['win_pct'] for r in date_rows])
chart_opt    = json.dumps([r['avg_opt'] for r in date_rows])
chart_totals = json.dumps([r['total'] for r in date_rows])
scatter_data = json.dumps([{
    'x': r['stk_chg'], 'y': r['opt_pnl_pct'],
    'ticker': r['ticker'], 'cp': r['cp'], 'date': r['date']
} for r in results])
exp_labels = json.dumps([r['bucket'] for r in exp_rows])
exp_wins_j = json.dumps([r['win_pct'] for r in exp_rows])
exp_opts_j = json.dumps([r['avg_opt'] for r in exp_rows])

calls_total = d['calls_total']
calls_wins  = d['calls_wins']
calls_avg   = d['calls_avg_opt']
puts_total  = d['puts_total']
puts_wins   = d['puts_wins']
puts_avg    = d['puts_avg_opt']
total       = d['total']
total_wins  = d['total_wins']
overall_wp  = d['overall_win_pct']
overall_avg = d['overall_avg_opt']
calls_wp    = round(calls_wins / calls_total * 100, 1)
puts_wp     = round(puts_wins  / puts_total  * 100, 1)

html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>UW Options Flow Backtest &mdash; Mar 31&ndash;Apr 10 2026</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
:root{--bg:#0d1117;--bg2:#161b22;--bg3:#21262d;--bg4:#30363d;--border:#30363d;--text:#e6edf3;--muted:#8b949e;--green:#3fb950;--red:#f85149;--yellow:#d29922;--blue:#58a6ff;--purple:#bc8cff;--orange:#ffa657;--green-dim:#1a3b24;--red-dim:#3b1a1a;}
*{box-sizing:border-box;margin:0;padding:0;}
body{background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,monospace;font-size:13px;}
.container{max-width:1600px;margin:0 auto;padding:24px 16px;}
.header{border-bottom:1px solid var(--border);padding-bottom:20px;margin-bottom:28px;}
.header h1{font-size:24px;font-weight:700;}
.header p{color:var(--muted);margin-top:6px;font-size:13px;}
.section{margin-bottom:36px;}
.section-title{font-size:16px;font-weight:600;margin-bottom:14px;padding-bottom:8px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:8px;}
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:28px;}
.kpi{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:16px 18px;}
.kpi .label{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.8px;margin-bottom:8px;}
.kpi .value{font-size:28px;font-weight:700;line-height:1;}
.kpi .sub{color:var(--muted);font-size:11px;margin-top:6px;}
.kpi.green .value{color:var(--green);}
.kpi.red .value{color:var(--red);}
.kpi.blue .value{color:var(--blue);}
.kpi.yellow .value{color:var(--yellow);}
.table-wrap{overflow-x:auto;border-radius:8px;border:1px solid var(--border);}
table{width:100%;border-collapse:collapse;font-size:12px;}
thead th{background:var(--bg3);color:var(--muted);font-weight:600;text-transform:uppercase;letter-spacing:.6px;font-size:10px;padding:10px 12px;text-align:left;border-bottom:1px solid var(--border);white-space:nowrap;cursor:pointer;user-select:none;}
thead th:hover{color:var(--text);}
tbody tr{border-bottom:1px solid var(--border);transition:background .1s;}
tbody tr:last-child{border-bottom:none;}
tbody tr:hover{background:var(--bg3);}
tbody td{padding:9px 12px;vertical-align:middle;white-space:nowrap;}
.win-row{background:rgba(63,185,80,0.04);}
.loss-row{background:rgba(248,81,73,0.04);}
.badge{display:inline-block;padding:2px 8px;border-radius:12px;font-size:11px;font-weight:600;}
.win-big{color:var(--green);background:var(--green-dim);}
.win{color:#57ab5a;}
.loss{color:#e87d79;}
.loss-big{color:var(--red);background:var(--red-dim);}
.date-badge{color:var(--blue);font-family:monospace;font-size:11px;}
.contract-badge{display:inline-block;padding:1px 6px;border-radius:4px;font-size:10px;font-weight:700;}
.call-badge{background:rgba(63,185,80,0.15);color:var(--green);}
.put-badge{background:rgba(248,81,73,0.15);color:var(--red);}
.rank{color:var(--muted);font-weight:700;}
.filter-bar{display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap;align-items:center;}
.filter-bar input,.filter-bar select{background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 12px;font-size:12px;outline:none;}
.filter-bar input:focus,.filter-bar select:focus{border-color:var(--blue);}
.chart-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:28px;}
.chart-card{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:16px;}
.chart-card h3{font-size:13px;color:var(--muted);margin-bottom:14px;}
.chart-card canvas{max-height:240px;}
@media(max-width:800px){.chart-grid{grid-template-columns:1fr;}}
.split{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:28px;}
.split-card{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:20px;}
.split-card h3{font-size:15px;font-weight:700;margin-bottom:16px;}
.split-card.calls h3{color:var(--green);}
.split-card.puts h3{color:var(--red);}
.stat-row{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--border);}
.stat-row:last-child{border-bottom:none;}
.stat-row .sk{color:var(--muted);}
.stat-row .sv{font-weight:600;}
@media(max-width:600px){.split{grid-template-columns:1fr;}}
.filter-chip{background:var(--bg3);border:1px solid var(--border);border-radius:20px;padding:4px 12px;font-size:11px;color:var(--muted);display:inline-block;margin:3px;}
.filter-chip strong{color:var(--text);}
.chips{margin-top:12px;}
</style>
</head>
<body>
<div class="container">

<div class="header">
  <h1>&#x1F433; Unusual Whales &mdash; Options Flow Backtest</h1>
  <p>Period: <strong>Mar 31 &ndash; Apr 9, 2026</strong> &nbsp;&bull;&nbsp; Evaluated: <strong>Apr 10, 2026</strong> &nbsp;&bull;&nbsp; 156 alerts across 6 trading dates</p>
  <div class="chips">
    <span class="filter-chip"><strong>OTM only</strong></span>
    <span class="filter-chip"><strong>Vol &gt; OI</strong></span>
    <span class="filter-chip"><strong>No multi-leg</strong></span>
    <span class="filter-chip"><strong>Max OI: 5,000</strong></span>
    <span class="filter-chip"><strong>Max DTE: 180</strong></span>
    <span class="filter-chip"><strong>Ask-side only</strong></span>
    <span class="filter-chip"><strong>Min premium: $10k</strong></span>
    <span class="filter-chip"><strong>Min volume: 500</strong></span>
    <span class="filter-chip"><strong>Stock &le; $25</strong></span>
    <span class="filter-chip"><strong>Common Stock + ADR</strong></span>
    <span class="filter-chip"><strong>Min ask% 7d: 70%</strong></span>
  </div>
</div>
""" + \
"""
<div class="kpi-grid">
  <div class="kpi blue"><div class="label">Total Alerts</div><div class="value">""" + str(total) + """</div><div class="sub">across 6 trading dates</div></div>
  <div class="kpi """ + ('green' if overall_wp >= 50 else 'red') + """"><div class="label">Direction Accuracy</div><div class="value">""" + str(overall_wp) + """%</div><div class="sub">""" + str(total_wins) + ' / ' + str(total) + """ correct</div></div>
  <div class="kpi """ + ('green' if overall_avg > 0 else 'red') + """"><div class="label">Avg Est. Option P&L</div><div class="value">""" + ('+' if overall_avg >= 0 else '') + str(overall_avg) + """%</div><div class="sub">delta-approximated</div></div>
  <div class="kpi green"><div class="label">Best Single Trade</div><div class="value">+250%</div><div class="sub">RIOT Apr24C (Mar 31)</div></div>
  <div class="kpi yellow"><div class="label">Call Win Rate</div><div class="value">""" + str(calls_wp) + """%</div><div class="sub">""" + str(calls_wins) + '/' + str(calls_total) + """ calls correct</div></div>
  <div class="kpi red"><div class="label">Put Win Rate</div><div class="value">""" + str(puts_wp) + """%</div><div class="sub">""" + str(puts_wins) + '/' + str(puts_total) + """ puts correct</div></div>
</div>

<div class="chart-grid">
  <div class="chart-card"><h3>Win Rate &amp; Alert Count by Date</h3><canvas id="chartDate"></canvas></div>
  <div class="chart-card"><h3>Avg Option P&L by Date</h3><canvas id="chartOpt"></canvas></div>
  <div class="chart-card"><h3>Stock % vs Option P&L (scatter)</h3><canvas id="chartScatter"></canvas></div>
  <div class="chart-card"><h3>Win Rate &amp; Avg Opt P&L by Expiry</h3><canvas id="chartExp"></canvas></div>
</div>

<div class="section">
  <div class="section-title">&#x1F4CA; Calls vs Puts</div>
  <div class="split">
    <div class="split-card calls">
      <h3>&#x25B2; CALLS &mdash; """ + str(calls_total) + """ alerts</h3>
      <div class="stat-row"><span class="sk">Direction Wins</span><span class="sv" style="color:var(--green)">""" + str(calls_wins) + ' / ' + str(calls_total) + ' (' + str(calls_wp) + """%)' style= </span></div>
      <div class="stat-row"><span class="sk">Avg Est. Option P&L</span><span class="sv" style="color:var(--green)">""" + ('+' if calls_avg >= 0 else '') + str(calls_avg) + """%</span></div>
      <div class="stat-row"><span class="sk">Tape context</span><span class="sv" style="color:var(--muted)">Bullish Mar 31&ndash;Apr 2 boosted calls</span></div>
    </div>
    <div class="split-card puts">
      <h3>&#x25BC; PUTS &mdash; """ + str(puts_total) + """ alerts</h3>
      <div class="stat-row"><span class="sk">Direction Wins</span><span class="sv" style="color:var(--red)">""" + str(puts_wins) + ' / ' + str(puts_total) + ' (' + str(puts_wp) + """%)' style= </span></div>
      <div class="stat-row"><span class="sk">Avg Est. Option P&L</span><span class="sv" style="color:var(--red)">""" + ('+' if puts_avg >= 0 else '') + str(puts_avg) + """%</span></div>
      <div class="stat-row"><span class="sk">Tape context</span><span class="sv" style="color:var(--muted)">Market kept ripping, put flow was mostly noise</span></div>
    </div>
  </div>
</div>

<div class="section">
  <div class="section-title">&#x1F4C5; Performance by Date</div>
  <div class="table-wrap"><table>
    <thead><tr><th>Date</th><th>Alerts</th><th>Wins</th><th>Win %</th><th>Avg Stock %</th><th>Avg Opt P&L</th></tr></thead>
    <tbody>""" + date_html + """</tbody>
  </table></div>
</div>

<div class="section">
  <div class="section-title">&#x23F0; Performance by Expiry Bucket</div>
  <div class="table-wrap"><table>
    <thead><tr><th>Expiry Bucket</th><th>Alerts</th><th>Wins</th><th>Win %</th><th>Avg Opt P&L</th></tr></thead>
    <tbody>""" + exp_html + """</tbody>
  </table></div>
</div>

<div class="section">
  <div class="section-title">&#x1F3C6; Top 20 Winners</div>
  <div class="table-wrap"><table>
    <thead><tr><th>#</th><th>Date</th><th>Ticker</th><th>Contract</th><th>Strike</th><th>Exp</th><th>Entry Stk</th><th>Stk %</th><th>Entry Opt</th><th>Exit Est</th><th>Opt P&L</th><th>Premium</th><th>Volume</th><th>Ask% 7d</th></tr></thead>
    <tbody>""" + top20_html + """</tbody>
  </table></div>
</div>

<div class="section">
  <div class="section-title">&#x1F4C9; Bottom 10 Losers</div>
  <div class="table-wrap"><table>
    <thead><tr><th>#</th><th>Date</th><th>Ticker</th><th>Contract</th><th>Strike</th><th>Exp</th><th>Entry Stk</th><th>Stk %</th><th>Entry Opt</th><th>Exit Est</th><th>Opt P&L</th><th>Premium</th><th>Volume</th><th>Ask% 7d</th></tr></thead>
    <tbody>""" + bot10_html + """</tbody>
  </table></div>
</div>

<div class="section">
  <div class="section-title">&#x1F50D; All 156 Alerts &mdash; Filterable &amp; Sortable</div>
  <div class="filter-bar">
    <input type="text" id="searchBox" placeholder="Search ticker or symbol..." style="min-width:200px">
    <select id="filterCP"><option value="">All C/P</option><option value="C">Calls</option><option value="P">Puts</option></select>
    <select id="filterDate"><option value="">All dates</option>
      <option>2026-03-31</option><option>2026-04-01</option><option>2026-04-02</option>
      <option>2026-04-07</option><option>2026-04-08</option><option>2026-04-09</option>
    </select>
    <select id="filterResult"><option value="">All results</option><option value="WIN">WIN only</option><option value="LOSS">LOSS only</option></select>
    <select id="filterExp"><option value="">All expiries</option><option>Expired</option><option>Apr 17</option><option>Apr 18-30</option><option>May+</option></select>
    <label id="rowCount" style="margin-left:auto;color:var(--muted);font-size:11px;"></label>
  </div>
  <div class="table-wrap"><table id="allTable">
    <thead><tr>
      <th>Date</th><th>Ticker</th><th>C/P</th><th>Symbol</th>
      <th>Strike</th><th>Exp</th><th>Exp Bucket</th>
      <th>Entry Stk</th><th>Today Stk</th><th>Stk %</th>
      <th>Entry Opt</th><th>Exit Est</th><th>Opt P&L</th>
      <th>Result</th><th>Sector</th><th>Premium</th><th>Volume</th><th>Delta</th><th>Ask% 7d</th>
    </tr></thead>
    <tbody id="allTableBody">""" + all_html + """</tbody>
  </table></div>
</div>

<div style="text-align:center;color:var(--muted);font-size:11px;padding:32px 0 16px;">
  Generated Apr 10, 2026 &bull; Unusual Whales API &bull;
  Option P&L is delta-approximated (entry close + &delta; &times; stock move). Not actual fills.
</div>

</div>

<script>
Chart.defaults.color = '#8b949e';
Chart.defaults.borderColor = '#30363d';
Chart.defaults.font.family = 'system-ui, sans-serif';
Chart.defaults.font.size = 11;

// 1. Win rate + count by date
(function() {
  var dates  = """ + chart_dates + """;
  var wins   = """ + chart_wins + """;
  var totals = """ + chart_totals + """;
  new Chart(document.getElementById('chartDate'), {
    data: {
      labels: dates,
      datasets: [
        { type: 'bar', label: 'Win Rate %', data: wins, yAxisID: 'y',
          backgroundColor: wins.map(function(v){ return v>=50 ? 'rgba(63,185,80,0.55)' : 'rgba(248,81,73,0.45)'; }),
          borderColor: wins.map(function(v){ return v>=50 ? '#3fb950' : '#f85149'; }),
          borderWidth: 1, borderRadius: 4 },
        { type: 'line', label: 'Alert Count', data: totals, yAxisID: 'y2',
          borderColor: '#58a6ff', backgroundColor: 'rgba(88,166,255,0.12)',
          tension: 0.3, fill: true, pointRadius: 4 }
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: true,
      plugins: { legend: { position: 'top', labels: { boxWidth: 12 } } },
      scales: {
        y:  { min: 0, max: 100, ticks: { callback: function(v){ return v+'%'; } }, grid: { color: '#21262d' } },
        y2: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Count' } },
        x:  { grid: { color: '#21262d' } }
      }
    }
  });
})();

// 2. Avg opt P&L bar
(function() {
  var dates = """ + chart_dates + """;
  var opts  = """ + chart_opt + """;
  new Chart(document.getElementById('chartOpt'), {
    type: 'bar',
    data: {
      labels: dates,
      datasets: [{ label: 'Avg Opt P&L %', data: opts,
        backgroundColor: opts.map(function(v){ return v>0 ? 'rgba(63,185,80,0.5)' : 'rgba(248,81,73,0.45)'; }),
        borderColor: opts.map(function(v){ return v>0 ? '#3fb950' : '#f85149'; }),
        borderWidth: 1, borderRadius: 4 }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: { ticks: { callback: function(v){ return v+'%'; } }, grid: { color: '#21262d' } },
        x: { grid: { color: '#21262d' } }
      }
    }
  });
})();

// 3. Scatter
(function() {
  var raw   = """ + scatter_data + """;
  var calls = raw.filter(function(r){ return r.cp === 'C'; });
  var puts  = raw.filter(function(r){ return r.cp === 'P'; });
  new Chart(document.getElementById('chartScatter'), {
    type: 'scatter',
    data: {
      datasets: [
        { label: 'Calls', data: calls.map(function(r){ return {x:r.x, y:r.y}; }),
          backgroundColor: 'rgba(63,185,80,0.6)', pointRadius: 4, pointHoverRadius: 6 },
        { label: 'Puts',  data: puts.map(function(r){ return {x:r.x, y:r.y}; }),
          backgroundColor: 'rgba(248,81,73,0.6)', pointRadius: 4, pointHoverRadius: 6 }
      ]
    },
    options: {
      responsive: true,
      plugins: {
        legend: { position: 'top', labels: { boxWidth: 12 } },
        tooltip: { callbacks: { label: function(ctx) {
          var list = ctx.datasetIndex === 0 ? calls : puts;
          var r = list[ctx.dataIndex];
          return (r ? r.ticker + ' ' + r.date : '') + ' | stk:' + ctx.raw.x.toFixed(1) + '% opt:' + ctx.raw.y.toFixed(1) + '%';
        }}}
      },
      scales: {
        x: { title: { display: true, text: 'Stock % Change' }, grid: { color: '#21262d' }, ticks: { callback: function(v){ return v+'%'; } } },
        y: { title: { display: true, text: 'Est. Option P&L %' }, grid: { color: '#21262d' }, ticks: { callback: function(v){ return v+'%'; } } }
      }
    }
  });
})();

// 4. Expiry bucket
(function() {
  var labels = """ + exp_labels + """;
  var wins   = """ + exp_wins_j + """;
  var opts   = """ + exp_opts_j + """;
  new Chart(document.getElementById('chartExp'), {
    data: {
      labels: labels,
      datasets: [
        { type: 'bar', label: 'Win %', data: wins, yAxisID: 'y',
          backgroundColor: 'rgba(88,166,255,0.5)', borderColor: '#58a6ff', borderWidth: 1, borderRadius: 4 },
        { type: 'line', label: 'Avg Opt P&L %', data: opts, yAxisID: 'y2',
          borderColor: '#ffa657', backgroundColor: 'rgba(255,166,87,0.1)',
          tension: 0.3, pointRadius: 5, fill: true }
      ]
    },
    options: {
      responsive: true,
      plugins: { legend: { position: 'top', labels: { boxWidth: 12 } } },
      scales: {
        y:  { min: 0, max: 100, ticks: { callback: function(v){ return v+'%'; } }, grid: { color: '#21262d' } },
        y2: { position: 'right', grid: { drawOnChartArea: false }, ticks: { callback: function(v){ return v+'%'; } } },
        x:  { grid: { color: '#21262d' } }
      }
    }
  });
})();

// Filter + search
var allRows = Array.from(document.querySelectorAll('#allTableBody tr'));
function applyFilters() {
  var q   = document.getElementById('searchBox').value.toLowerCase();
  var cp  = document.getElementById('filterCP').value;
  var dt  = document.getElementById('filterDate').value;
  var res = document.getElementById('filterResult').value;
  var exp = document.getElementById('filterExp').value;
  var count = 0;
  allRows.forEach(function(row) {
    var cells = Array.from(row.cells).map(function(c){ return c.textContent.trim(); });
    var show = (
      (!q   || cells.some(function(c){ return c.toLowerCase().indexOf(q) >= 0; })) &&
      (!cp  || cells[2].indexOf(cp) >= 0) &&
      (!dt  || cells[0] === dt) &&
      (!res || cells[13] === res) &&
      (!exp || cells[6] === exp)
    );
    row.style.display = show ? '' : 'none';
    if (show) count++;
  });
  document.getElementById('rowCount').textContent = count + ' rows shown';
}
['searchBox','filterCP','filterDate','filterResult','filterExp'].forEach(function(id) {
  document.getElementById(id).addEventListener('input', applyFilters);
});
applyFilters();

// Sortable columns
document.querySelectorAll('#allTable thead th').forEach(function(th, i) {
  var asc = true;
  th.addEventListener('click', function() {
    var rows = Array.from(document.querySelectorAll('#allTableBody tr'));
    rows.sort(function(a, b) {
      var av = (a.cells[i] ? a.cells[i].textContent.trim() : '');
      var bv = (b.cells[i] ? b.cells[i].textContent.trim() : '');
      var an = parseFloat(av.replace(/[^\\-\\d.]/g, ''));
      var bn = parseFloat(bv.replace(/[^\\-\\d.]/g, ''));
      if (!isNaN(an) && !isNaN(bn)) return asc ? an - bn : bn - an;
      return asc ? av.localeCompare(bv) : bv.localeCompare(av);
    });
    rows.forEach(function(r){ document.getElementById('allTableBody').appendChild(r); });
    asc = !asc;
    applyFilters();
  });
});
</script>
</body>
</html>"""

with open('C:/Temp/uw_backtest_report.html', 'w', encoding='utf-8') as f:
    f.write(html)

print('Done. Size:', len(html), 'bytes')
print('Saved to: C:/Temp/uw_backtest_report.html')
