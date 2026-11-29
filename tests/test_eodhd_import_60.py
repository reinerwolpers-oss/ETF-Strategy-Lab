import datetime as dt
import sqlite3
import unittest
from scripts import eodhd_import_60 as m

class ImportTests(unittest.TestCase):
    def setUp(self):
        self.day=dt.date(2026,11,27)
        self.row=dict(date=str(self.day),open=100,high=103,low=99,close=102,adjusted_close=102,volume=100)
        self.db=m.open_db(":memory:")
    def tearDown(self):
        self.db.close()
    def validate(self,rows):
        return m.validate_rows(rows,self.day,self.day,{self.day})
    def test_valid(self):
        self.assertEqual(self.validate([self.row])[0][4],102)
    def test_duplicates_and_empty(self):
        for rows in ([],[self.row,self.row]):
            with self.assertRaises(ValueError): self.validate(rows)
    def test_missing_session(self):
        with self.assertRaises(ValueError):
            m.validate_rows([self.row],self.day-dt.timedelta(days=1),self.day,{self.day,self.day-dt.timedelta(days=1)})
    def test_invalid_values(self):
        for k,v in (("high",98),("low",105),("volume",-1),("close",float("nan")),("open",True),("adjusted_close",0)):
            with self.assertRaises(ValueError): self.validate([dict(self.row,**{k:v})])
    def test_limit(self):
        now=dt.datetime(2026,11,29,23,59,tzinfo=dt.timezone.utc)
        for _ in range(8): m.reserve(self.db,now)
        with self.assertRaises(RuntimeError): m.reserve(self.db,now+dt.timedelta(minutes=2))
        m.reserve(self.db,now+dt.timedelta(days=1,minutes=1))
    def test_atomic(self):
        rows=self.validate([self.row])
        with self.assertRaises(ValueError): m.publish(self.db,{m.SYMBOLS[0]:rows})
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM bars").fetchone()[0],0)
        batch={s:rows for s in m.SYMBOLS}
        m.publish(self.db,batch)
        m.publish(self.db,batch)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM bars").fetchone()[0],4)
        bad=dict(batch)
        bad[m.SYMBOLS[-1]]=[("bad",)]
        with self.assertRaises(sqlite3.Error): m.publish(self.db,bad)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM bars").fetchone()[0],4)
    def test_calendar(self):
        self.assertEqual(m.sessions(dt.date(2026,11,23),dt.date(2026,11,29)),{dt.date(2026,11,d) for d in range(23,28)})
    def test_redirect(self):
        self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,"",{},"https://example.com"))
