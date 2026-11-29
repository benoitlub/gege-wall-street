import unittest
from net_gain import lesson
class NetGainTest(unittest.TestCase):
    def test_gate(self):
        r=lesson({"assets":{"XBTEUR":{"spot":{"momentum":{"net_return":.005,"executions":20,"max_drawdown":.02},"breakout":{"net_return":.1,"executions":2,"max_drawdown":.01}}}}})
        self.assertTrue(r["rows"][0]["research_candidate"])
        self.assertAlmostEqual(r["rows"][0]["net_eur"],.1)
        self.assertFalse(r["rows"][1]["research_candidate"])
        self.assertGreater(r["assumed_roundtrip_break_even_pct"],.6)
    def test_empty(self):
        self.assertEqual(lesson({})["status"],"no_credible_candidate")
