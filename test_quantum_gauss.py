import unittest
from quantum_gauss import probability,evaluate
class QuantumTests(unittest.TestCase):
    def test_one_step(self):
        self.assertAlmostEqual(probability(100,100,1.01,.99,.6,1),.6)
    def test_three_steps(self):
        self.assertAlmostEqual(probability(100,100,1.01,.99,.5,3),.5)
    def test_flat(self):
        self.assertEqual(probability(100,100,1,1,.5,5),0)
    def test_evaluate(self):
        self.assertEqual(evaluate([100+i*.01 for i in range(150)],60,5)["predictions"],17)
