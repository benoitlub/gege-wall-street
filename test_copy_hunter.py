import unittest
from copy_hunter import replay,gate
class CopyHunterTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(replay([],[],45)["cash_eur"],"20")
    def test_missing_quote(self):
        r=replay([{"id":"a","time":100,"contract":"x"}],[],45)
        self.assertEqual(r["events"][0]["reason"],"missing_timely_quote")
    def test_unverified_leader(self):
        self.assertEqual(gate({"time":100},{}),"leader_signal_unverified")
    def test_guardian(self):
        self.assertEqual(gate({"time":100,"leader_verified":True,"leader_asof":99,"buy_usd":100},{}),"guardian_rejected")
