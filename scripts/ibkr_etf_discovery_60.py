#!/usr/bin/env python3
"""Local read-only contract discovery. No quotes, balances, or orders."""
import json
import pathlib
import re
import threading

HOST = "127.0.0.1"
PORT = 7497
CLIENT_ID = 86
ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/etf-research-60.json"

def load_config(path=CONFIG):
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if (cfg.get("schema") != 1 or cfg.get("mode") != "LOCAL_PAPER_READ_ONLY"
        or cfg.get("broker_orders_enabled") is not False or cfg.get("live_orders") is not False
        or cfg.get("research_budget_eur") != 500):
        raise ValueError("Unsafe research configuration")
    isins = [x["isin"] for x in cfg["candidates"]]
    if not isins or len(isins) != len(set(isins)) or any(not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", x) for x in isins):
        raise ValueError("Invalid candidate universe")
    return cfg

def paper_account_only(accounts):
    return len(accounts) == 1 and bool(re.fullmatch(r"DU[A-Z0-9]+", accounts[0]))

def verified_contracts(rows, isin):
    return [r for r in rows if r.get("isin") == isin and r.get("currency") == "EUR"
            and r.get("sec_type") == "STK" and isinstance(r.get("con_id"), int)
            and r["con_id"] > 0]

def probe(cfg):
    from ibapi.client import EClient
    from ibapi.wrapper import EWrapper
    from ibapi.contract import Contract

    class Reader(EWrapper, EClient):
        def __init__(self):
            EClient.__init__(self, self)
            self.ready = threading.Event()
            self.account_ready = threading.Event()
            self.accounts = []
            self.finished = {}
            self.rows = {}
            self.errors = {}

        def nextValidId(self, orderId):
            self.ready.set()

        def managedAccounts(self, accountsList):
            self.accounts = [x.strip() for x in accountsList.split(",") if x.strip()]
            self.account_ready.set()

        def contractDetails(self, reqId, details):
            if reqId not in self.rows:
                return
            c = details.contract
            ids = {x.tag: x.value for x in (details.secIdList or [])}
            self.rows[reqId].append({
                "isin": ids.get("ISIN"), "con_id": c.conId, "symbol": c.symbol,
                "local_symbol": c.localSymbol, "currency": c.currency,
                "sec_type": c.secType, "exchange": c.exchange,
                "primary_exchange": c.primaryExchange,
                "valid_exchanges": details.validExchanges
            })

        def contractDetailsEnd(self, reqId):
            if reqId in self.finished:
                self.finished[reqId].set()

        def error(self, reqId, errorCode, errorString, *args):
            if reqId in self.errors and errorCode not in (2104, 2106, 2158):
                self.errors[reqId].append(int(errorCode))
                if errorCode == 200:
                    self.finished[reqId].set()

    app = Reader()
    try:
        app.connect(HOST, PORT, clientId=CLIENT_ID)
        if not app.isConnected():
            raise RuntimeError("Connection unavailable")
        threading.Thread(target=app.run, daemon=True).start()
        if not app.ready.wait(12):
            raise RuntimeError("Handshake timeout")
        app.reqManagedAccts()
        if not app.account_ready.wait(12) or not paper_account_only(app.accounts):
            raise RuntimeError("Paper account not verified")
        print("PAPER-KONTO BESTAETIGT, KONTONUMMER VERBORGEN")
        for req_id, candidate in enumerate(cfg["candidates"], 8601):
            if not app.isConnected() or not paper_account_only(app.accounts):
                raise RuntimeError("Paper session no longer verified")
            isin = candidate["isin"]
            app.rows[req_id] = []
            app.errors[req_id] = []
            app.finished[req_id] = threading.Event()
            contract = Contract()
            contract.secType = "STK"
            contract.exchange = "SMART"
            contract.currency = "EUR"
            contract.secIdType = "ISIN"
            contract.secId = isin
            app.reqContractDetails(req_id, contract)
            complete = app.finished[req_id].wait(15)
            matches = verified_contracts(app.rows[req_id], isin) if complete and not app.errors[req_id] else []
            print(json.dumps({"isin": isin, "status": "CONTRACT_FOUND" if matches else "NOT_VERIFIED",
                              "complete": complete, "errors": app.errors[req_id], "contracts": matches},
                             ensure_ascii=True))
        print("NUR LESEN: Keine Orders, keine Konto- oder Kursabfrage, kein Upload.")
    finally:
        app.disconnect()

def main():
    try:
        probe(load_config())
        return 0
    except Exception as exc:
        print("ETF CHECK FEHLER:", type(exc).__name__)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
