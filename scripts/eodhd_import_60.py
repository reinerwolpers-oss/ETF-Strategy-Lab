#!/usr/bin/env python3
"""Local EODHD research import. No broker, orders or uploads."""
import argparse
import datetime as dt
import fcntl
import json
import math
import os
import pathlib
import sqlite3
import urllib.parse
import urllib.request
import urllib.error
from zoneinfo import ZoneInfo

ROOT=pathlib.Path.home()/".local/share/etf-saison-bot-60"
KEY=pathlib.Path.home()/".config/etf-saison-bot/eodhd.key"
SYMBOLS=("SXRV.XETRA","VVSM.XETRA","VWCE.XETRA","SXR8.XETRA")
LIMIT=8

def validate_rows(data,start,end,expected):
    if not isinstance(data,list) or not data:
        raise ValueError("EMPTY_OR_INVALID_RESPONSE")
    rows={}
    for r in data:
        day=dt.date.fromisoformat(r["date"])
        if day<start or day>end or day in rows or day not in expected:
            raise ValueError("INVALID_OR_DUPLICATE_SESSION")
        values=[]
        for k in ("open","high","low","close","adjusted_close","volume"):
            x=r[k]
            if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x):
                raise ValueError("INVALID_NUMBER")
            values.append(x)
        o,h,l,c,a,v=values
        if min(o,h,l,c,a)<=0 or v<0 or l>min(o,c) or h<max(o,c) or l>h:
            raise ValueError("INVALID_OHLCV")
        rows[day]=(day.isoformat(),o,h,l,c,a,v)
    if set(rows)!=expected:
        raise ValueError("INCOMPLETE_SESSION_COVERAGE")
    return [rows[d] for d in sorted(rows)]

def reserve(db,now):
    day=now.astimezone(dt.timezone.utc).date().isoformat()
    with db:
        db.execute("BEGIN IMMEDIATE")
        count=db.execute("SELECT COUNT(*) FROM requests WHERE utc_day=? OR ts>?",(day,now.timestamp()-86400)).fetchone()[0]
        if count>=LIMIT:
            raise RuntimeError("LOCAL_REQUEST_LIMIT")
        db.execute("INSERT INTO requests VALUES (?,?)",(day,now.timestamp()))

def open_db(path):
    db=sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS requests(utc_day TEXT NOT NULL,ts REAL NOT NULL)")
    db.execute("""CREATE TABLE IF NOT EXISTS bars(
        symbol TEXT NOT NULL, day TEXT NOT NULL, open REAL NOT NULL,
        high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
        adjusted_close REAL NOT NULL, volume REAL NOT NULL,
        PRIMARY KEY(symbol,day))""")
    db.commit()
    return db

def publish(db,batch):
    if set(batch)!=set(SYMBOLS) or any(not v for v in batch.values()):
        raise ValueError("INCOMPLETE_BATCH")
    with db:
        for symbol,rows in batch.items():
            db.executemany("""INSERT INTO bars VALUES (?,?,?,?,?,?,?,?)
              ON CONFLICT(symbol,day) DO UPDATE SET open=excluded.open,
              high=excluded.high,low=excluded.low,close=excluded.close,
              adjusted_close=excluded.adjusted_close,volume=excluded.volume""",
              [(symbol,*r) for r in rows])

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def fetch(symbol,key,start,end):
    query=urllib.parse.urlencode({"api_token":key,"fmt":"json","from":start.isoformat(),"to":end.isoformat()})
    url="https://eodhd.com/api/eod/"+symbol+"?"+query
    opener=urllib.request.build_opener(NoRedirect())
    with opener.open(url,timeout=30) as r:
        return json.load(r)

def sessions(start,end):
    import exchange_calendars as xc
    cal=xc.get_calendar("XETR",start="2025-01-01",end="2030-12-31")
    return {s.date() for s in cal.sessions_in_range(start.isoformat(),end.isoformat())}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--days",type=int,default=350)
    args=parser.parse_args()
    if not 7<=args.days<=350:
        parser.error("days must be 7..350")
    os.umask(0o077)
    ROOT.mkdir(parents=True,exist_ok=True)
    ROOT.chmod(0o700)
    try:
        if KEY.stat().st_mode & 0o077:
            raise RuntimeError("UNSAFE_KEY_PERMISSIONS")
        key=KEY.read_text().strip()
        if not key:
            raise RuntimeError("EMPTY_KEY")
        end=dt.datetime.now(ZoneInfo("Europe/Berlin")).date()-dt.timedelta(days=1)
        start=end-dt.timedelta(days=args.days-1)
        expected=sessions(start,end)
        if not expected:
            raise RuntimeError("NO_EXPECTED_SESSIONS")
        with (ROOT/"import.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            db=open_db(ROOT/"courses.sqlite3")
            try:
                batch={}
                for symbol in SYMBOLS:
                    reserve(db,dt.datetime.now(dt.timezone.utc))
                    rows=validate_rows(fetch(symbol,key,start,end),start,end,expected)
                    batch[symbol]=rows
                    print(symbol,"VALIDATED",len(rows),rows[0][0],rows[-1][0],flush=True)
                publish(db,batch)
                print("ATOMIC IMPORT OK; preliminary research data only")
            finally:
                db.close()
        return 0
    except urllib.error.HTTPError as e:
        print("HTTP ERROR",e.code)
    except Exception as e:
        print("IMPORT BLOCKED",type(e).__name__)
        if isinstance(e,(ValueError,RuntimeError)) and str(e).isupper() and str(e).replace("_","").isalpha():
            print(str(e))
    return 1

if __name__=="__main__":
    raise SystemExit(main())
