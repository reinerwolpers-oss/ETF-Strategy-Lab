#!/usr/bin/env python3
"""Read committed forward observations and notify separately from trading."""
import argparse
import hashlib
import json
from pathlib import Path
import os

try:
    from .notify_pushover import credentials, send
except ImportError:
    from notify_pushover import credentials, send

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data/forward-cooldown-51.json"
LEDGER = ROOT / "data/forward-51-notifications.json"
VARIANT = "FROZEN_30_SESSION_COOLDOWN"
START = "2026-11-30"

def events(state):
    if state.get("mode") != "PAPER_ONLY" or state.get("variant") != VARIANT:
        raise ValueError("Invalid forward state")
    last = state.get("last_processed_market_day")
    result = {}
    for kind, rows in (("trade", state["trades"]), ("risk", state["cooldown_events"])):
        for row in rows:
            day = row["date"]
            if not last or not START <= day <= last:
                raise ValueError("Invalid event date")
            if kind == "trade":
                side = row["side"]
                if side not in ("BUY", "SELL") or row["ticker"] not in ("QQQ", "SMH") or row["execution"] != "SYNTHETIC_DAILY_CLOSE_NO_BROKER":
                    raise ValueError("Invalid virtual trade")
                verb = "Kauf" if side == "BUY" else "Verkauf"
                title = f"ETF 5.1 - Virtueller {verb}: {row['ticker']}"
                body = f"{day}: {row['qty']} Anteile zu {row['price_usd']} USD. {row['reason']}. Keine Brokerorder."
                priority = "default"
            else:
                event = row["event"]
                if event == "PAUSE_ENTRIES":
                    title = "ETF 5.1 - Kaufpause"
                    body = f"{day}: 30 Boersensitzungen Kaufpause. Nur Forschung."
                    priority = "high"
                elif event == "RESUME_ENTRIES":
                    title = "ETF 5.1 - Kaufpause beendet"
                    body = f"{day}: Kaufpause beendet. Nur Forschung."
                    priority = "default"
                else:
                    raise ValueError("Unknown risk event")
            key = hashlib.sha256(json.dumps([kind,row],sort_keys=True).encode()).hexdigest()
            result[key] = (title, body, priority)
    return result

def pending(state, ledger):
    if ledger.get("schema") != 1 or not isinstance(ledger.get("sent"),list):
        raise ValueError("Invalid notification ledger")
    return {k:v for k,v in events(state).items() if k not in ledger["sent"]}

def save(ledger):
    temp = LEDGER.with_suffix(".tmp")
    temp.write_text(json.dumps(ledger,indent=2)+"\n",encoding="utf-8")
    os.replace(temp,LEDGER)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("events","error"),required=True)
    args = parser.parse_args()
    try:
        if args.mode == "error":
            send(credentials(),"ETF 5.1 - Systemfehler","Vorwaertsvalidierung: GitHub-Workflow fehlgeschlagen. Keine echten Orders.","high")
            return 0
        if not STATE.exists():
            print("No committed forward observations")
            return 0
        state = json.loads(STATE.read_text(encoding="utf-8"))
        ledger = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {"schema":1,"sent":[]}
        queue = pending(state,ledger)
        if not queue:
            print("No new forward events")
            return 0
        keys = credentials()
        for key,(title,body,priority) in queue.items():
            send(keys,title,body,priority)
            ledger["sent"].append(key)
            save(ledger)
        return 0
    except Exception as exc:
        print("Forward notification failure:",type(exc).__name__)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
