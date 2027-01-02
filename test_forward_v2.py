import copy
import math
import os
import unittest
from forward_v2 import *

def rows(n=720, start=0):
    return [(start+i*3600,100+i*.01,101+i*.01,99+i*.01,100+i*.01) for i in range(n)]

class V2Tests(unittest.TestCase):
    def test_fee_erosion(self):
        self.assertLess(net_ratio(100,100.5),0)
        self.assertGreater(net_ratio(100,102),0)
    def test_next_open_not_signal_close(self):
        x=[(i*3600,100,150,90,100+i) for i in range(22)]
        self.assertEqual(len(sample(x,"breakout")),1)
        self.assertAlmostEqual(sample(x,"breakout")[0],net_ratio(100,121))
    def test_future_changes_do_not_change_train_validation(self):
        x=rows()
        a=compare(x)
        changed=x[:480]+[(t,o*2,h*2,l*2,c*2) for t,o,h,l,c in x[480:]]
        b=compare(changed)
        for k in RULES:
            self.assertEqual(a[k]["training"],b[k]["training"])
            self.assertEqual(a[k]["validation"],b[k]["validation"])
            self.assertEqual(a[k]["passed_screen"],b[k]["passed_screen"])
    def test_no_sample_no_promotion(self):
        a=compare(rows())
        self.assertTrue(all(not x["automatic_promotion"] and not x["passed_screen"] for x in a.values()))
    def test_gap(self):
        with self.assertRaises(ValueError): validate_rows(rows(30)[:10]+rows(30)[11:])
    def test_risk_limits(self):
        self.assertEqual(guardian(20.,20.,.2,0.,.005),0)
        self.assertEqual(guardian(20.,20.,0.,1.,.005),0)
        self.assertLessEqual(guardian(20.,20.,.15,0.,.005),.05)
        self.assertLessEqual(guardian(20.,20.,0.,.99,.005),.01)
        self.assertLessEqual(guardian(100.,100.,0.,0.,.005),1.)
    def test_volatile_lowers_budget(self):
        self.assertLess(guardian(20.,20.,0.,0.,.05),guardian(20.,20.,0.,0.,.005))
    def test_invalid_risk(self):
        with self.assertRaises(ValueError): guardian(20.,20.,-1.,0.,.005)
    def test_freshness(self):
        q={"bid":99.9,"ask":100.,"data_at":36000,"candle_at":36000}
        self.assertEqual(freshness(36001,q,32400),"ok")
        self.assertNotEqual(freshness(36300,q,32400),"ok")
        self.assertNotEqual(freshness(35999,q,32400),"ok")
        self.assertNotEqual(freshness(36001,q,28800),"ok")
        self.assertNotEqual(freshness(36001,q,36000),"ok")
    def test_cost_filter(self):
        self.assertNotEqual(skepticism(.0005,{}),"research_candidate_only")
        self.assertNotEqual(skepticism(.002,{"passed_screen":True,"test_passed_screen":True}),"research_candidate_only")
    def test_research_never_executes(self):
        x=rows(120); t=x[-1][0]+3600
        q={"bid":100.,"ask":100.01,"data_at":t,"candle_at":t}
        account={"initial":20.,"equity":20.,"gross_losses_today":0.,"gross_losses_total":0.}
        before=copy.deepcopy(account)
        evidence={k:{"passed_screen":True,"test_passed_screen":True} for k in RULES}
        report=review_quote("XBTEUR",x,q,t,t-3600,evidence,account)
        self.assertEqual(report["decision"],"abstain")
        self.assertFalse(report["real_orders"])
        self.assertFalse(report["paper_orders"])
        self.assertEqual(account,before)
    def test_stale_data_veto(self):
        q={"bid":100.,"ask":100.01,"data_at":3600,"candle_at":3600}
        self.assertEqual(review_quote("XBTEUR",[],q,4000,0,{}, {})["reason"],"stale_quote_or_candle")
    def test_audit_no_live(self):
        with self.assertRaises(ValueError): audit({"mode":"live","treasury":{"real_money":True}})
    def test_archive_validation(self):
        path=os.environ.get("WALL_FEUCH_ARCHIVE")
        if not path: self.skipTest("external frozen Academy archive not supplied")
        self.assertEqual(len(parse_archive(path)["XBTEUR"]),720)

if __name__=="__main__": unittest.main()
