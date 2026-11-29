#!/usr/bin/env python3
"""Local diagnostic import of one month of EUR Xetra daily TRADES bars.
No orders, account balances, uploads or modifications to existing strategies.
Output is preliminary until session coverage is independently checked.
"""
import datetime as dt
import json
import math
import os
import pathlib
import threading
from zoneinfo import ZoneInfo
from ibkr_etf_discovery_60 import load_config, paper_account_only, HOST, PORT

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "ibkr-history-probe-60.json"
CLIENT_ID = 87
INFO = {2104, 2106, 2158, 2107, 2108}
EXPECTED = {"IE00B53SZB19":81910701,"IE00BMC38736":458525706,
            "IE00BK5BQT80":375858281,"IE00B5BMR087":75776072}

def error_code(args):
    # Old: code, message[, reject JSON]; new: timestamp, code, message[, JSON].
    if len(args)>=3 and type(args[0]) is int and type(args[1]) is int and isinstance(args[2],str):
        return args[1]
    if len(args)>=2 and type(args[0]) is int and isinstance(args[1],str):
        return args[0]
    return "UNKNOWN_CALLBACK"

def validate_universe(cfg):
    actual = {x["isin"]:x.get("con_id") for x in cfg["candidates"]}
    if actual != EXPECTED or len(cfg["candidates"]) != 4:
        raise ValueError("Unexpected contract universe")
    for x in cfg["candidates"]:
        if (x.get("currency"),x.get("sec_type"),x.get("research_exchange")) != ("EUR","STK","IBIS2"):
            raise ValueError("Unexpected contract metadata")

def parse_bar(bar, today):
    day = dt.datetime.strptime(str(bar.date), "%Y%m%d").date()
    if day >= today or day.weekday() >= 5:
        raise ValueError("Unfinished or invalid session date")
    o,h,l,c,v = map(float,(bar.open,bar.high,bar.low,bar.close,bar.volume))
    if not all(math.isfinite(x) for x in (o,h,l,c,v)):
        raise ValueError("Nonfinite bar")
    if min(o,h,l,c)<=0 or v<0 or l>min(o,c) or h<max(o,c) or l>h:
        raise ValueError("Invalid OHLCV")
    return {"date":day.isoformat(),"open":o,"high":h,"low":l,"close":c,"volume":v}

def summarize(rows, complete, errors):
    dates = [r["date"] for r in rows]
    if not complete or errors or not rows or len(set(dates)) != len(dates):
        return {"status":"NOT_VERIFIED","count":len(rows),"errors":errors,"complete":complete}
    rows = sorted(rows,key=lambda x:x["date"])
    return {"status":"PRELIMINARY","count":len(rows),"first":rows[0]["date"],
            "last":rows[-1]["date"],"bars":rows,"session_coverage_verified":False}

def probe(cfg):
    from ibapi.client import EClient
    from ibapi.wrapper import EWrapper
    from ibapi.contract import Contract
    validate_universe(cfg)
    today = dt.datetime.now(ZoneInfo("Europe/Berlin")).date()
    class Reader(EWrapper,EClient):
        def __init__(self):
            EClient.__init__(self,self)
            self.ready=threading.Event()
            self.account_ready=threading.Event()
            self.accounts=[]
            self.done={}
            self.rows={}
            self.errors={}
            self.complete=set()
        def nextValidId(self,orderId):
            self.ready.set()
        def managedAccounts(self,accountsList):
            self.accounts=[x.strip() for x in accountsList.split(",") if x.strip()]
            self.account_ready.set()
        def historicalData(self,reqId,bar):
            if reqId in self.rows:
                try:
                    self.rows[reqId].append(parse_bar(bar,today))
                except (ValueError,TypeError,OverflowError):
                    self.errors[reqId].append("INVALID_BAR")
        def historicalDataEnd(self,reqId,start,end):
            if reqId in self.done:
                self.complete.add(reqId)
                self.done[reqId].set()
        def error(self,reqId,*args):
            code=error_code(args)
            if reqId in self.errors and code not in INFO:
                self.errors[reqId].append(code)
                self.done[reqId].set()
    app=Reader()
    results={}
    try:
        app.connect(HOST,PORT,clientId=CLIENT_ID)
        if not app.isConnected():
            raise RuntimeError("Connection unavailable")
        threading.Thread(target=app.run,daemon=True).start()
        if not app.ready.wait(12):
            raise RuntimeError("Handshake timeout")
        app.reqManagedAccts()
        if not app.account_ready.wait(12) or not paper_account_only(app.accounts):
            raise RuntimeError("Paper account not verified")
        print("PAPER-KONTO BESTAETIGT")
        for req,x in enumerate(cfg["candidates"],8701):
            if not app.isConnected() or not paper_account_only(app.accounts):
                raise RuntimeError("Paper session unavailable")
            app.done[req]=threading.Event()
            app.rows[req]=[]
            app.errors[req]=[]
            c=Contract()
            c.conId=x["con_id"]
            c.secType="STK"
            c.currency="EUR"
            c.exchange="IBIS2"
            app.reqHistoricalData(req,c,today.strftime("%Y%m%d")+" 00:00:00 Europe/Berlin",
                                  "1 M","1 day","TRADES",1,1,False,[])
            if not app.done[req].wait(30):
                app.errors[req].append("TIMEOUT")
            if req not in app.complete:
                app.cancelHistoricalData(req)
            result=summarize(app.rows[req],req in app.complete,app.errors[req])
            results[x["isin"]]=result
            print(x["symbol"],json.dumps({k:v for k,v in result.items() if k!="bars"}))
        return {"schema":1,"mode":"LOCAL_PAPER_READ_ONLY","currency":"EUR",
                "source":"IBKR Xetra TRADES RTH daily, 1 M",
                "checked_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
                "orders_enabled":False,"session_coverage_verified":False,"instruments":results}
    finally:
        app.disconnect()

def main():
    try:
        report=probe(load_config())
        OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        tmp=OUTPUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        os.replace(tmp,OUTPUT)
        print("Lokaler Diagnosebericht:",OUTPUT.name)
        print("NUR LESEN. Keine Orders. Kein Upload. Keine Backtest-Freigabe.")
        return 0 if all(r["status"]=="PRELIMINARY" for r in report["instruments"].values()) else 1
    except Exception as exc:
        print("HISTORY CHECK FEHLER:",type(exc).__name__)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
