#!/usr/bin/env python3
"""Read-only local research dashboard; private loopback binding."""
import html
import datetime as dt
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit
from eodhd_research_60 import report, ROOT

def render(r):
    cells=[]
    for symbol,x in r["instruments"].items():
        cells.append("<tr>"+"".join("<td>"+html.escape(str(v))+"</td>" for v in (
            symbol,x["sessions"],x["end"],x["adjusted_return_pct"],
            x["adjusted_max_drawdown_pct"],x["whole_shares"]["end_eur"],
            x["hypothetical_fractional"]["end_eur"]))+"</tr>")
    return """<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="60"><title>ETF Saison 6.0</title><style>body{font:16px system-ui;background:#101b28;color:#e8eef5;max-width:1000px;margin:32px auto;padding:16px}table{border-collapse:collapse;width:100%}td,th{padding:12px;border-bottom:1px solid #425266;text-align:left}section{overflow-x:auto}small{color:#bdcddd}</style><h1>ETF Saison 6.0</h1><p>FORSCHUNG · KEINE ORDERS · 500 EUR Szenariokapital</p><p>Historische Auswertung, keine Handelsfreigabe. Datenstand je ETF siehe Tabelle.</p><section><table><thead><tr><th>ETF</th><th>Tage</th><th>Stand</th><th>Rendite % (adjustiert)</th><th>Drawdown %</th><th>Endwert ganze Anteile EUR</th><th>Endwert hypothetische Bruchstücke EUR</th></tr></thead><tbody>"""+ "".join(cells)+"""</tbody></table></section><p><small>Kostenannahme: 1 EUR je Seite, 0,1 % Preisabweichung je Seite. Raw-Preis-Szenarien ohne Ausschüttungen und Kapitalmaßnahmen. Keine bestätigte Bruchstückberechtigung. Saisonaler Vorteil nicht validiert.</small></p></html>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path!="/":
            self.send_error(404)
            return
        try:
            body=render(report(ROOT/"courses.sqlite3")).encode("utf-8")
            code=200
        except Exception:
            body=b"Research data unavailable; no trading."
            code=503
        self.send_response(code)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args):
        pass

if __name__=="__main__":
    HTTPServer(("127.0.0.1",8783),Handler).serve_forever()
