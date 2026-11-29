import tempfile
import pathlib
import unittest
from scripts import eodhd_alarm_60 as a

class AlarmTests(unittest.TestCase):
    def test_cooldown(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            calls=[]
            def sender(*args):
                calls.append(args)
                return True
            unit="etf60-research-import.service"
            self.assertEqual(a.notify(unit,sender,root,10000),"SENT")
            self.assertEqual(a.notify(unit,sender,root,10001),"SUPPRESSED")
            self.assertEqual(a.notify(unit,sender,root,13600),"SENT")
            self.assertEqual(len(calls),2)
    def test_failure_not_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            unit="etf60-research-import.service"
            with self.assertRaises(RuntimeError):
                a.notify(unit,lambda *x:False,root,10000)
            self.assertFalse((root/"alarm-state.json").exists())
            self.assertEqual(a.notify(unit,lambda *x:True,root,10001),"SENT")
    def test_unknown_unit(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                a.notify("other.service",lambda *x:True,pathlib.Path(d))
    def test_independent_units(self):
        with tempfile.TemporaryDirectory() as d:
            for unit in a.UNITS:
                self.assertEqual(a.notify(unit,lambda *x:True,pathlib.Path(d),10000),"SENT")
