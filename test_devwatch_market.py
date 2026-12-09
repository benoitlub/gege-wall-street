import unittest
from devwatch_market import annotate

def report(stamp, pool="pool-a", liquidity=100000):
    return {"timestamp": stamp, "observations": [
        {"address": "mint-a", "pool_address": pool, "liquidity_usd": liquidity}]}

class MarketWatchTests(unittest.TestCase):
    def test_drop(self):
        old=report("2026-01-01T10:00:00Z")
        new=report("2026-01-01T10:30:00Z", liquidity=69000)
        result=annotate(new,old)["observations"][0]["devwatch"]
        self.assertEqual(result["alerts"][0]["decline_pct"],31)
        self.assertEqual(result["wallet_status"],"unverified")
        self.assertFalse(result["paper_exit_suggested"])

    def test_no_false_comparison(self):
        old=report("2026-01-01T10:00:00Z")
        for new in (report("2026-01-01T12:00:00Z"),
                    report("2026-01-01T10:30:00Z",pool="pool-b"),
                    report("2026-01-01T10:30:00Z",liquidity=None),
                    report("2026-01-01T10:30:00Z",liquidity="NaN")):
            result=annotate(new,old)["observations"][0]["devwatch"]
            self.assertEqual(result["status"],"unverified")
            self.assertEqual(result["alerts"],[])

    def test_first_observation(self):
        result=annotate(report("2026-01-01T10:00:00Z"),{})["observations"][0]["devwatch"]
        self.assertEqual(result["status"],"unverified")
