import unittest,random
from evolution import evolve,mutate,SPACE,target
class EvolutionTests(unittest.TestCase):
    def test_mutation(self):
        self.assertIn(mutate(SPACE[0],random.Random(1)),SPACE)
    def test_flat(self):
        r=evolve([100.]*400)
        self.assertFalse(r["candidate"])
        self.assertEqual(r["decision"],"cash")
        self.assertEqual(r["split"],[240,320,400])
    def test_direction(self):
        self.assertEqual(target([100.]*70,("trend",20,.01,"both","all")),0)
