#!/usr/bin/env python3
"""Pushover transport for virtual ETF events. No broker access."""
import argparse
import json
import os
import re
import urllib.parse
import urllib.request

try:
    from . import notify_paper_events as events
except ImportError:
    import notify_paper_events as events

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def credentials():
    user = os.environ.get("ETF_PUSHOVER_USER", "").strip()
    token = os.environ.get("ETF_PUSHOVER_TOKEN", "").strip()
    if not all(re.fullmatch(r"[A-Za-z0-9]{30}", x) for x in (user, token)):
        raise ValueError("Missing or invalid Pushover credentials")
    return user, token

def send(keys, title, body, priority):
    user, token = keys
    payload = urllib.parse.urlencode({
        "user": user, "token": token, "title": title[:250],
        "message": body[:1024], "priority": 1 if priority == "high" else 0
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.pushover.net/1/messages.json", data=payload,
        method="POST")
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=20) as response:
        result = json.load(response)
        if response.status != 200 or result.get("status") != 1:
            raise RuntimeError("Pushover did not confirm acceptance")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("events", "test", "error"), required=True)
    args = parser.parse_args()
    try:
        if args.mode == "events":
            state = json.loads(events.PORTFOLIO.read_text(encoding="utf-8"))
            if state.get("mode") != "PAPER_ONLY":
                raise ValueError("Invalid portfolio mode")
            pending = [e for e in state.get("notification_outbox", [])
                       if e["id"] not in state.get("notification_sent_ids", [])]
            if not pending:
                print("No new virtual events")
                return 0
            count = events.dispatch(state, credentials(), send)
            print(f"Pushover accepted {count} virtual events")
        elif args.mode == "test":
            send(credentials(), "ETF Saison-Bot - TEST",
                 "Testnachricht. Keine Transaktion, keine Brokerorder.", "default")
        else:
            send(credentials(), "ETF Saison-Bot - Systemfehler",
                 "GitHub Actions meldet einen technischen Fehler. Bitte Workflow pruefen. Kein Echtgeldhandel.", "high")
        return 0
    except Exception as exc:
        # Never log HTTP bodies, headers, credentials or URLs.
        print("Pushover operation failed:", type(exc).__name__)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
