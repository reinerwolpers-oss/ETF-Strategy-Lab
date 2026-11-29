import unittest
from scripts import notify_forward_51 as n

class ForwardNotificationTests(unittest.TestCase):
    def state(self):
        return {"mode":"PAPER_ONLY","variant":n.VARIANT,
                "last_processed_market_day":"2026-11-30",
                "trades":[{"date":"2026-11-30","ticker":"QQQ","side":"BUY",
                           "qty":0.1,"price_usd":100,"reason":"test",
                           "execution":"SYNTHETIC_DAILY_CLOSE_NO_BROKER"}],
                "cooldown_events":[]}

    def test_virtual_trade(self):
        q=n.pending(self.state(),{"schema":1,"sent":[]})
        self.assertEqual(len(q),1)
        self.assertIn("Virtueller Kauf",next(iter(q.values()))[0])

    def test_no_duplicate(self):
        s=self.state()
        self.assertFalse(n.pending(s,{"schema":1,"sent":list(n.events(s))}))

    def test_risk(self):
        s=self.state()
        s["cooldown_events"]=[{"date":"2026-11-30","event":"PAUSE_ENTRIES"}]
        self.assertIn("high",[v[2] for v in n.events(s).values()])

    def test_wrong_mode(self):
        s=self.state()
        s["mode"]="LIVE"
        with self.assertRaises(ValueError): n.events(s)

    def test_backfill_rejected(self):
        s=self.state()
        s["trades"][0]["date"]="2026-11-23"
        with self.assertRaises(ValueError): n.events(s)

    def test_invalid_ledger(self):
        with self.assertRaises(ValueError): n.pending(self.state(),{"schema":2,"sent":[]})

    def test_empty(self):
        s=self.state()
        s["trades"]=[]
        self.assertFalse(n.events(s))
