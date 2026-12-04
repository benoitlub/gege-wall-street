import unittest
from desk import authorize,execute
from treasury import Treasury
class DeskTests(unittest.TestCase):
    def setUp(self):
        self.s={"treasury":Treasury().snapshot(),"events":[]}
        self.q={"BTC":{"score":.02,"signal":1,"bid":100,"ask":100.1}}
    def test_missing(self):
        self.assertEqual(authorize(self.s,self.q,("BTC","ETH"),100)["decision"],"reject")
    def test_spread(self):
        self.q["BTC"]["ask"]=105
        self.assertEqual(authorize(self.s,self.q,("BTC",),100)["decision"],"reject")
    def test_tamper(self):
        a=authorize(self.s,self.q,("BTC",),100)
        self.assertEqual(a["decision"],"approved")
        a["ticket"]["price"]=1
        self.assertFalse(execute(a,self.s,100,lambda *args:self.fail("executed")))
    def test_approved(self):
        a=authorize(self.s,self.q,("BTC",),100)
        self.assertTrue(execute(a,self.s,100,lambda *args:None))
