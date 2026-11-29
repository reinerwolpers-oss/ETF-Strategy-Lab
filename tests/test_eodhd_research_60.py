import pathlib
import tempfile
import unittest
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import eodhd_research_60 as r
import eodhd_dashboard_60 as d
import eodhd_import_60 as i

class ResearchTests(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(r.scenario(700,800,False)["status"],"UNAFFORDABLE")
        self.assertGreater(r.scenario(700,800,True)["quantity"],0)
        self.assertLess(r.scenario(100,100,False)["end_eur"],500)
    def test_drawdown(self):
        x=r.analyze([("2026-01-02",100,100,100),("2026-01-05",80,80,80)])
        self.assertAlmostEqual(x["adjusted_max_drawdown_pct"],-20)
    def test_bad_rows(self):
        with self.assertRaises(ValueError): r.analyze([("2026-01-02",100,100,100)])
    def test_report_and_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"test.sqlite3"
            db=i.open_db(p)
            rows=[("2026-01-02",100,102,99,101,101,100),("2026-01-05",101,103,100,102,102,100)]
            i.publish(db,{s:rows for s in i.SYMBOLS})
            db.close()
            result=r.report(p)
            self.assertFalse(result["orders_enabled"])
            self.assertFalse(result["seasonal_edge_verified"])
            self.assertIn("KEINE ORDERS",d.render(result))
            self.assertIn("SXRV.XETRA",d.render(result))
    def test_escape(self):
        x={"instruments":{"<script>":{"sessions":2,"end":"x","adjusted_return_pct":0,"adjusted_max_drawdown_pct":0,"whole_shares":{"end_eur":500},"hypothetical_fractional":{"end_eur":500}}}}
        self.assertNotIn("<script>",d.render(x))
