#!/usr/bin/env python3
"""Read-only descriptive research, not a trading signal or seasonal validation."""
import datetime as dt
import json
import math
import pathlib
import sqlite3

ROOT=pathlib.Path.home()/".local/share/etf-saison-bot-60"
SYMBOLS=("SXRV.XETRA","VVSM.XETRA","VWCE.XETRA","SXR8.XETRA")
BUDGET=500.0
FEE=1.0 # scenario assumption, not a broker quote
SPREAD=0.001 # per-side scenario assumption

def scenario(first,last,fractional):
    buy=first*(1+SPREAD)
    sell=last*(1-SPREAD)
    raw=(BUDGET-FEE)/buy
    qty=math.floor(raw*1000)/1000 if fractional else math.floor(raw)
    if qty<=0:
        return {"status":"UNAFFORDABLE","quantity":0,"end_eur":BUDGET}
    cash=BUDGET-qty*buy-FEE
    end=cash+qty*sell-FEE
    return {"status":"ILLUSTRATIVE","quantity":qty,"end_eur":round(end,2),
            "return_pct":round((end/BUDGET-1)*100,4)}

def analyze(rows):
    if len(rows)<2:
        raise ValueError("INSUFFICIENT_DATA")
    dates=[dt.date.fromisoformat(r[0]) for r in rows]
    if dates!=sorted(set(dates)):
        raise ValueError("INVALID_DATES")
    if any(not all(math.isfinite(x) and x>0 for x in r[1:]) for r in rows):
        raise ValueError("INVALID_PRICES")
    peak=0
    dd=0
    for _,_,_,adj in rows:
        peak=max(peak,adj)
        dd=min(dd,adj/peak-1)
    first,last=rows[0],rows[-1]
    return {"start":first[0],"end":last[0],"sessions":len(rows),
            "adjusted_return_pct":round((last[3]/first[3]-1)*100,4),
            "adjusted_max_drawdown_pct":round(dd*100,4),
            "whole_shares":scenario(first[1],last[2],False),
            "hypothetical_fractional":scenario(first[1],last[2],True)}

def report(path):
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":
            raise ValueError("DATABASE_INTEGRITY")
        result={}
        common=None
        for symbol in SYMBOLS:
            rows=db.execute("SELECT day,open,close,adjusted_close FROM bars WHERE symbol=? ORDER BY day",(symbol,)).fetchall()
            dates=[r[0] for r in rows]
            if common is not None and dates!=common:
                raise ValueError("SESSION_MISMATCH")
            common=dates
            result[symbol]=analyze(rows)
        return {"mode":"DESCRIPTIVE_RESEARCH_ONLY","budget_eur":BUDGET,
                "fee_eur_per_side_assumed":FEE,"spread_per_side_assumed":SPREAD,
                "seasonal_edge_verified":False,"orders_enabled":False,
                "note":"Illustrative raw-price scenarios omit distributions and corporate actions; no trading permission verified.",
                "instruments":result}

def main():
    try:
        print(json.dumps(report(ROOT/"courses.sqlite3"),indent=2))
    except Exception as e:
        print("RESEARCH BLOCKED",type(e).__name__)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
