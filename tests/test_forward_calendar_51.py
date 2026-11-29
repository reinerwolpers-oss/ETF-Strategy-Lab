import datetime as dt
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from forward_calendar_51 import session_ready, require_continuity

class CalendarTests(unittest.TestCase):
    def ready(self, stamp):
        return session_ready(dt.datetime.fromisoformat(stamp))
    def test_weekend(self):
        self.assertFalse(self.ready("2026-11-28T05:01:22+00:00"))
        self.assertFalse(self.ready("2026-11-29T23:50:00+00:00"))
    def test_thanksgiving(self):
        self.assertFalse(self.ready("2026-11-26T23:50:00+00:00"))
    def test_early_close(self):
        self.assertFalse(self.ready("2026-11-27T18:29:59+00:00"))
        self.assertTrue(self.ready("2026-11-27T18:30:00+00:00"))
    def test_normal_close(self):
        self.assertFalse(self.ready("2026-11-30T21:29:59+00:00"))
        self.assertTrue(self.ready("2026-11-30T21:30:00+00:00"))
    def test_utc_midnight(self):
        self.assertTrue(self.ready("2026-12-01T00:50:00+00:00"))
    def test_naive(self):
        with self.assertRaises(ValueError):
            session_ready(dt.datetime(2026,11,30,22))
    def test_continuity(self):
        cfg={"start_date":"2026-11-23"}
        require_continuity(cfg,{},dt.date(2026,11,23))
        require_continuity(cfg,{"last_processed_market_day":"2026-11-25"},dt.date(2026,11,27))
        with self.assertRaises(RuntimeError):
            require_continuity(cfg,{},dt.date(2026,11,30))
        with self.assertRaises(RuntimeError):
            require_continuity(cfg,{"last_processed_market_day":"2026-11-25"},dt.date(2026,11,30))
