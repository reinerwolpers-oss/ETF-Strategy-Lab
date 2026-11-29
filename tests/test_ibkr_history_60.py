import ast
import datetime as dt
import pathlib
import sys
import unittest
from types import SimpleNamespace
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import ibkr_etf_history_60 as h

class HistoryTests(unittest.TestCase):
    def bar(self, **kw):
        fields=dict(date="20261127",open=100,high=103,low=99,close=102,volume=1000)
        fields.update(kw)
        return SimpleNamespace(**fields)
    def test_universe(self):
        cfg=h.load_config()
        h.validate_universe(cfg)
        cfg["candidates"][0]["con_id"]=1
        with self.assertRaises(ValueError): h.validate_universe(cfg)
    def test_valid(self):
        self.assertEqual(h.parse_bar(self.bar(),dt.date(2026,11,29))["close"],102)
    def test_invalid_values(self):
        for kw in (dict(high=98),dict(low=104),dict(volume=-1),dict(close=float("nan")),dict(open=0)):
            with self.assertRaises(ValueError): h.parse_bar(self.bar(**kw),dt.date(2026,11,29))
    def test_date(self):
        for day in ("20261128","20261130","20261131"):
            with self.assertRaises(ValueError): h.parse_bar(self.bar(date=day),dt.date(2026,11,30))
    def test_summary(self):
        row=h.parse_bar(self.bar(),dt.date(2026,11,29))
        self.assertEqual(h.summarize([row],True,[])["status"],"PRELIMINARY")
        self.assertFalse(h.summarize([row],True,[])["session_coverage_verified"])
        for rows,complete,errors in (([row,row],True,[]),([],True,[]),([row],False,[]),([row],True,[162])):
            self.assertEqual(h.summarize(rows,complete,errors)["status"],"NOT_VERIFIED")
    def test_error_callback_versions(self):
        for args in ((162,"message"),(162,"message",""),(1795915809991,162,"message",""),(1795915809991,162,"message")):
            self.assertEqual(h.error_code(args),162)
        self.assertEqual(h.error_code((1795915809991,2104,"info","")),2104)
        self.assertEqual(h.error_code(()),"UNKNOWN_CALLBACK")
    def test_read_only(self):
        tree=ast.parse(pathlib.Path(h.__file__).read_text())
        methods={n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)}
        self.assertFalse(methods & {"placeOrder","cancelOrder","reqAccountSummary","reqPositions","reqMktData"})
        self.assertEqual((h.HOST,h.PORT),("127.0.0.1",7497))
