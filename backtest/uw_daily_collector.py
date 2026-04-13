"""
UW Daily Options Flow Collector
================================
Run this script every trading day at 4:15pm ET (after close).
It saves your filtered screener data to a rolling JSON database.
Over time this builds your own historical dataset for backtesting.

Setup (Windows Task Scheduler):
1. Open Task Scheduler -> Create Basic Task
2. Trigger: Daily at 4:15pm (Mon-Fri only)
3. Action: Start a program
   Program: python
   Arguments: C:/Temp/uw_daily_collector.py
4. Done. It will auto-collect every trading day.
"""

import subprocess, json, os
from datetime import date, datetime

API_KEY    = "27120b52-9e23-496b-9bec-86f0f76d1e23"
CLIENT_ID  = "100001"
DB_FILE    = "C:/Temp/uw_history.json"
LOG_FILE   = "C:/Temp/uw_collector.log"

TODAY = date.today().isoformat()

# Your filter set
FILTER = (
    "is_otm=true"
    "&vol_greater_oi=true"
    "&is_multi_leg=false"
    "&max_open_interest=5000"
    "&max_dte=180"
    "&is_bid_side=false"
    "&min_premium=10000"
    "&min_volume=500"
    "&max_price=25"
    "&issue_types[]=Common+Stock"
    "&issue_types[]=ADR"
    "&min_ask_perc=0.7"
    "&limit=200"
    "&date=" + TODAY
)

URL = "https://api.unusualwhales.com/api/screener/option-contracts?" + FILTER

def log(msg):
    line = datetime.now().strftime("%Y-%m-%d %H:%M:%S") + " | " + msg
    print(line)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")

def fetch():
    result = subprocess.run(
        ["curl", "-s", URL,
         "-H", "Authorization: Bearer " + API_KEY,
         "-H", "UW-CLIENT-API-ID: " + CLIENT_ID],
        capture_output=True, text=True, timeout=30
    )
    return json.loads(result.stdout)

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE) as f:
            return json.load(f)
    return {"dates": [], "data": {}, "meta": {"created": TODAY, "filter": FILTER}}

def save_db(db):
    with open(DB_FILE, "w") as f:
        json.dump(db, f)

def main():
    log("Starting collection for " + TODAY)

    # Skip weekends
    dow = date.today().weekday()
    if dow >= 5:
        log("Weekend - skipping")
        return

    # Fetch
    try:
        raw = fetch()
    except Exception as e:
        log("Fetch error: " + str(e))
        return

    records = raw.get("data", [])
    if not records:
        log("No data returned - market may be closed or holiday")
        return

    # Load existing db
    db = load_db()

    if TODAY in db["data"]:
        log("Already have data for " + TODAY + " - overwriting")
    else:
        db["dates"].append(TODAY)
        db["dates"] = sorted(set(db["dates"]))

    db["data"][TODAY] = records
    db["meta"]["last_updated"] = TODAY
    db["meta"]["total_dates"] = len(db["dates"])
    db["meta"]["total_records"] = sum(len(v) for v in db["data"].values())

    save_db(db)
    log("Saved %d records for %s. Total: %d dates, %d records" % (
        len(records), TODAY,
        db["meta"]["total_dates"],
        db["meta"]["total_records"]
    ))

if __name__ == "__main__":
    main()
