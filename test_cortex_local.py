import unittest
from cortex_local import propose

class LocalCortexTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(propose({})["status"], "insufficient_data")
    def test_candidate(self):
        report = {"timestamp":"2026-11-29", "assets":{"XBTEUR":{"spot":{
            "cash":{"net_return":0}, "buy_hold":{"net_return":.01},
            "momentum":{"net_return":-.02,"max_drawdown":.03,"executions":12}}}}}
        result = propose(report)
        self.assertEqual(result["source"], "local_rules_not_ai")
        self.assertEqual(result["status"], "proposed")
        self.assertFalse(result["hypotheses"][0]["validated"])
        self.assertFalse(result["hypotheses"][0]["implemented"])
    def test_error(self):
        self.assertEqual(propose({"assets":{"BTC":{"error":"Timeout"}}})["hypotheses"], [])
