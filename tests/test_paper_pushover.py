"""Offline Pushover checks; never contact the network."""
import io
import json
import os
import unittest
from unittest.mock import patch, MagicMock
from scripts import notify_pushover as p

class PushoverTests(unittest.TestCase):
    def test_missing_keys(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                p.credentials()

    def test_valid_keys(self):
        with patch.dict(os.environ, {"ETF_PUSHOVER_USER":"u"*30,"ETF_PUSHOVER_TOKEN":"t"*30}, clear=True):
            self.assertEqual(p.credentials(), ("u"*30,"t"*30))

    def response(self, status):
        response = MagicMock()
        response.status = 200
        response.read.return_value = json.dumps({"status":status})
        return response

    def test_accepted_and_priority(self):
        with patch.object(p.urllib.request, "build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value = self.response(1)
            p.send(("u"*30,"t"*30), "Test", "Virtual only", "high")
            request = opener.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://api.pushover.net/1/messages.json")
            self.assertIn(b"priority=1",request.data)

    def test_rejected_response(self):
        with patch.object(p.urllib.request,"build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value = self.response(0)
            with self.assertRaises(RuntimeError):
                p.send(("u"*30,"t"*30),"Test","Virtual only","default")

    def test_redirect_denied(self):
        self.assertIsNone(p.NoRedirect().redirect_request(None,None,302,"",{},"https://example.com"))

    def test_live_mode_rejected(self):
        with patch.object(p.events.PORTFOLIO.__class__, "read_text", return_value='{"mode":"LIVE"}'), patch.object(p,"send") as sender, patch("sys.argv",["notify_pushover","--mode","events"]):
            self.assertEqual(p.main(),1)
            sender.assert_not_called()

    def test_empty_outbox_no_network(self):
        with patch.object(p.events.PORTFOLIO.__class__, "read_text", return_value='{"mode":"PAPER_ONLY"}'), patch.object(p,"send") as sender, patch("sys.argv",["notify_pushover","--mode","events"]):
            self.assertEqual(p.main(),0)
            sender.assert_not_called()
