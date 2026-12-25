import unittest
from regime_exam import classify,evaluate
class RegimeTest(unittest.TestCase):
    def test_regimes(self):
        self.assertEqual(classify([100]*61),"range")
        self.assertEqual(classify([100+i*.01 for i in range(61)]),"up")
        self.assertEqual(classify([100-i*.01 for i in range(61)]),"down")
        self.assertEqual(classify([100,103]*30+[100]),"volatile")
    def test_origin_only(self):
        rows=[[i*60,100,100,100,100] for i in range(61)]+[[61*60,200,200,200,200]]
        state={"rounds":{"3660":{"status":"resolved","origin":3660,"spot":100,"actual_up":1,"forecasts":{"coinflip":.5}}}}
        r=evaluate(state,rows)
        self.assertEqual(r["groups"]["range"]["models"]["coinflip"]["brier"],.25)
        self.assertFalse(r["automatic_promotion"])
        self.assertEqual(evaluate(state,rows[1:])["missing_history"],1)
