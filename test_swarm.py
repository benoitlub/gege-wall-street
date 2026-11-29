import unittest
from swarm import advance,signal,RULES
class SwarmTests(unittest.TestCase):
    def test_short_and_duplicate(self):
        s={}
        advance(s,3600,100,-1)
        advance(s,7200,90,0)
        self.assertGreater(s["equity"],20)
        self.assertEqual(s["closed"],1)
        advance(s,7200,90,0)
        self.assertEqual(s["closed"],1)
    def test_bounded_loss(self):
        s={}
        advance(s,3600,100,-1)
        advance(s,7200,1000,0)
        self.assertAlmostEqual(s["equity"],19.6)
    def test_rules(self):
        self.assertEqual(len(RULES),18)
        self.assertEqual(signal([100]*50,("trend",20,.01)),0)
