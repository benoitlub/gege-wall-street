import json,tempfile,unittest
from pathlib import Path
from quantum_gauss import estimate,probability
from prospective_learning import advance,new_state,summary,weights,load_state
from learning_report import build
from twelve_geges import report,remember

def candles(end,prices=None,n=300):
    prices=prices or [100.+i*.03 for i in range(n)]
    return [[end-60*(len(prices)-i),0,0,0,p] for i,p in enumerate(prices)]

class LearningTests(unittest.TestCase):
    def test_freeze_score_once_and_future_only(self):
        end=18000
        s=new_state()
        advance(s,candles(end),end+5,estimate,probability)
        first=dict(s["rounds"][str(end)]["forecasts"])
        self.assertEqual(summary(s)["resolved_rounds"],0)
        advance(s,candles(end),end+20,estimate,probability)
        self.assertEqual(s["rounds"][str(end)]["forecasts"],first)
        self.assertEqual(len(s["rounds"]),1)
        advance(s,candles(end+300),end+305,estimate,probability)
        r=s["rounds"][str(end)]
        self.assertEqual(r["status"],"resolved")
        self.assertEqual(r["issued_at"],end+5)
        self.assertEqual(r["actual_up"],0) # fixture's trailing price repeats exactly
        self.assertAlmostEqual(s["scores"]["ensemble"]["brier_sum"],first["ensemble"]**2)
        adv=dict(weights(s))
        self.assertNotEqual(adv,{m:.25 for m in adv})
        self.assertGreater(adv["coinflip"],adv["60"])
        advance(s,candles(end+300),end+310,estimate,probability)
        self.assertEqual(summary(s)["resolved_rounds"],1)
        self.assertEqual(len(s["rounds"]),2)
        self.assertEqual(s["rounds"][str(end+300)]["weights"],adv)
        self.assertFalse(summary(s)["paper_orders"])
    def test_future_and_stale_refused(self):
        s=new_state()
        with self.assertRaises(ValueError): advance(s,candles(18000),17999,estimate,probability)
        advance(s,candles(18000),18100,estimate,probability)
        self.assertEqual(s["rounds"],{})
    def test_missing_exact_target_expires_not_fabricated(self):
        s=new_state();advance(s,candles(18000),18001,estimate,probability)
        advance(s,candles(40000),40001,estimate,probability)
        self.assertEqual(s["rounds"]["18000"]["status"],"expired")
        self.assertEqual(summary(s)["expired_rounds"],1)
        self.assertEqual(summary(s)["resolved_rounds"],0)
    def test_available_agent_is_not_predictive_skill(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"swarm.json").write_text(json.dumps({"updated":100,"strategies":{"one":{"equity":20.1,"closed":51,"drawdown":.02}}}))
            (root/"quantum_gauss.json").write_text(json.dumps({"updated":100,"status":"completed","models":{"60":{"brier":.01}}}))
            r=report(100,root);m=remember(r,{})
            self.assertEqual(r["agents"]["Gauss"]["status"],"observed")
            self.assertEqual(m["agents"]["Gauss"]["predictive_skill"],"not_evaluated")
            l=build(root,100)
            self.assertEqual(l["roles"]["Comptable"]["positive_trials"],1)
            self.assertEqual(len(l["roles"]["Comptable"]["review_candidates"]),1)
            self.assertFalse(l["automatic_promotion"])
            (root/"gauss_prospective.json").write_text(json.dumps({"mode":"bad"}))
            with self.assertRaises(ValueError):load_state(root/"gauss_prospective.json")
    def test_ledger_consumed_in_memory(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);s=new_state()
            advance(s,candles(18000),18001,estimate,probability)
            (root/"gauss_prospective.json").write_text(json.dumps(s))
            m=remember(report(18001,root),{})
            self.assertEqual(m["agents"]["Gauss"]["predictive_skill"],"collecting")
            self.assertEqual(m["agents"]["Gauss"]["learning"]["pending_rounds"],1)
            self.assertEqual(m["agents"]["Gauss"]["learning"]["resolved_rounds"],0)
