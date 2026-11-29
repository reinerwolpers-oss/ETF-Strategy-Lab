import ast
import json
import pathlib
import tempfile
import unittest
from scripts import ibkr_etf_discovery_60 as p

class DiscoveryTests(unittest.TestCase):
    def test_config(self):
        c=p.load_config()
        self.assertEqual(c["research_budget_eur"],500)
        self.assertEqual(len(c["candidates"]),4)
        self.assertFalse(c["broker_orders_enabled"])
        self.assertFalse(c["live_orders"])

    def test_unsafe_config(self):
        for key,value in (("live_orders",True),("broker_orders_enabled",True),("mode","LIVE"),("research_budget_eur",1000000)):
            c=p.load_config()
            c[key]=value
            with tempfile.TemporaryDirectory() as d:
                f=pathlib.Path(d)/"config.json"
                f.write_text(json.dumps(c))
                with self.assertRaises(ValueError): p.load_config(f)

    def test_account_gate(self):
        self.assertTrue(p.paper_account_only(["DU123456"]))
        self.assertTrue(p.paper_account_only(["DU12ABC34"]))
        for accounts in ([],["U123456"],["DU123456","U123456"],["DU"],["DU1","DU2"],["DU12 34"],["DU12/34"],["U12ABC34"]):
            self.assertFalse(p.paper_account_only(accounts))

    def test_contract_matching(self):
        isin="IE00B53SZB19"
        row={"isin":isin,"currency":"EUR","sec_type":"STK","con_id":123}
        self.assertEqual(p.verified_contracts([row],isin),[row])
        for key,value in (("isin",None),("currency","USD"),("sec_type","OPT"),("con_id",0)):
            self.assertFalse(p.verified_contracts([dict(row,**{key:value})],isin))

    def test_local_only(self):
        self.assertEqual((p.HOST,p.PORT),("127.0.0.1",7497))
        tree=ast.parse(pathlib.Path(p.__file__).read_text())
        methods={n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)}
        self.assertFalse(methods & {"placeOrder","cancelOrder","reqAccountSummary","reqPositions","reqMktData","reqHistoricalData","reqExecutions"})

if __name__=="__main__":
    unittest.main()
