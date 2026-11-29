#!/usr/bin/env python3
"""Local ETF research alarms only; no orders."""
import argparse
import fcntl
import json
import os
import pathlib
import sys
import time

ROOT=pathlib.Path.home()/".local/share/etf-saison-bot-60"
UNITS={"etf60-research-import.service","etf60-research-dashboard.service"}

def notify(unit,sender,root=ROOT,now=None):
    if unit not in UNITS:
        raise ValueError("Unknown unit")
    now=time.time() if now is None else now
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (root/"alarm.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        path=root/"alarm-state.json"
        state=json.loads(path.read_text()) if path.exists() else {}
        if unit in state and now-state[unit]<3600:
            return "SUPPRESSED"
        if not sender("ETF Saison Bot 6.0", "Forschungsdienst fehlgeschlagen: "+unit+". Keine Handelsorders.", 0):
            raise RuntimeError("PUSH_FAILED")
        state[unit]=now
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state),encoding="utf-8")
        os.replace(tmp,path)
        return "SENT"

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument("unit",choices=sorted(UNITS|{"test"}))
    args=parser.parse_args()
    sys.path.insert(0,str(pathlib.Path.home()/"ai-trading-bot/v25"))
    try:
        from systemalarm_job_v25 import sender
        if args.unit=="test":
            if not sender("ETF Saison Bot 6.0","TEST: Fehleralarm eingerichtet. Kein echter Fehler. Keine Orders.",0):
                raise RuntimeError("PUSH_FAILED")
            print("PUSH TEST OK")
        else:
            print(notify(args.unit,sender))
        return 0
    except Exception as exc:
        print("ALARM FAILED",type(exc).__name__)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
