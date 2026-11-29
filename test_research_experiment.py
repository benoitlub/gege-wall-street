import unittest
from research_experiment import evaluate, filtered

class ResearchExperimentTest(unittest.TestCase):
    def test_filter(self):
        self.assertTrue(filtered(lambda h: True)([100.0]*21))
        self.assertFalse(filtered(lambda h: True)([100.0,120.0]*11))
    def test_flat_market(self):
        r=evaluate([100.0]*200, 30, "momentum")
        self.assertEqual(r["results"]["cash"]["net_return"],0)
        self.assertFalse(r["validated"])
        self.assertEqual(r["decision"],"reject_or_insufficient_trades")
