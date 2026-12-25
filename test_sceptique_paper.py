import unittest
from sceptique_paper import initial, advance

def report(t, bid=100, ask=101, verdict="PASS", reason="", entry=True):
    return {"mode":"paper_only","treasury":{"real_money":False},"collection":{"status":"ok"},"observed_at":t,"observations":{"ETHEUR":{"bid":bid,"ask":ask,"score":.05,"data_at":t}},"events":[{"timestamp":t,"action":"open","pair":"ETHEUR"}] if entry else [],"shadow_skeptic":{"timestamp":t,"entries":{"ETHEUR":{"verdict":verdict,"reason":reason}}}}

class TestSceptique(unittest.TestCase):
    def test_hedge_and_duplicate(self):
        s=advance(initial(),report(1))
        self.assertGreater(s["position"]["short"],0)
        self.assertGreater(s["position"]["long"],0)
        self.assertLessEqual((s["position"]["long"]+s["position"]["short"])*1.003,20.000001)
        advance(s,report(1))
        self.assertEqual(len(s["events"]),1)
        advance(s,report(2,entry=False))
        self.assertLess(s["capital"],20)
        self.assertIsNone(s["position"])
    def test_inverse(self):
        s=advance(initial(),report(1,verdict="SKIP",reason="trend_score_below_existing_desk_minimum"))
        self.assertEqual(s["position"]["long"],0)
        advance(s,report(2,80,81,entry=False))
        self.assertGreater(s["capital"],20)
    def test_wait(self):
        self.assertIsNone(advance(initial(),report(1,verdict="WAIT"))["position"])
    def test_real_rejected(self):
        f=report(1)
        f["treasury"]["real_money"]=True
        with self.assertRaises(ValueError):
            advance(initial(),f)
if __name__=="__main__":
    unittest.main()
