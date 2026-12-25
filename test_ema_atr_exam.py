import unittest
from ema_atr_exam import evaluate
class ExamTest(unittest.TestCase):
    def rows(self):
        return [[i*60,100,100,100,100] for i in range(320)]
    def test_flat_abstains(self):
        r=evaluate(self.rows())
        self.assertEqual(r["executions"],0)
        self.assertEqual(r["net_return"],0)
        self.assertLess(r["buy_hold_return"],0)
    def test_gap_rejected(self):
        rows=self.rows();del rows[50]
        with self.assertRaises(ValueError):evaluate(rows)
    def test_invalid_cost(self):
        with self.assertRaises(ValueError):evaluate(self.rows(),-1)
