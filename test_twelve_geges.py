import json,tempfile,unittest
from pathlib import Path
from twelve_geges import report,ROLES,remember
class TwelveTest(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            r=report(100000,Path(d))
            self.assertEqual(len(r["agents"]),12)
            self.assertEqual(r["decision"],"abstain")
            self.assertFalse(r["real_orders"])
            self.assertFalse(r["paper_orders"])
            self.assertEqual(len(r["agents"]["Cerbère"]["blockers"]),10)
    def test_freshness_and_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for source,age in ROLES.values():
                (p/(source+".json")).write_text(json.dumps({"updated":100000}))
            (p/"forward.json").write_text(json.dumps({"updated":1}))
            r=report(100000,p)
            self.assertEqual(r["agents"]["Radar"]["status"],"stale")
            self.assertEqual(r["agents"]["Copy Hunter"]["status"],"blocked")
            self.assertEqual(r["agents"]["Sonar"]["status"],"blocked")
            self.assertEqual(r["agents"]["Early Bird"]["status"],"observed")
            self.assertEqual(r["agents"]["Cerbère"]["status"],"veto")
    def test_memory_bounded_and_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            m={}
            for t in range(200):
                r=report(t,Path(d))
                m=remember(r,m)
                m=remember(r,m)
            self.assertEqual(len(m["agents"]),12)
            for a in m["agents"].values():
                self.assertEqual(len(a["observations"]),168)
                self.assertEqual(a["observations"][-1]["at"],199)
                self.assertEqual(a["predictive_skill"],"not_evaluated")

    def test_gauss_memory_reports_scored_ledger_not_availability(self):
        from prospective_learning import new_state, summary

        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            state=new_state()
            (root/"gauss_prospective.json").write_text(json.dumps(state))
            # The empty but valid frozen ledger has no resolved forecasts.
            # Its status is collecting, not a claim of predictive skill.
            expected=summary(state)["models"]["ensemble"]["status"]
            self.assertEqual(expected,"collecting")
            r=report(100000,root)
            self.assertEqual(r["agents"]["Gauss"]["status"],"missing")
            m=remember(r,{})
            self.assertEqual(m["agents"]["Gauss"]["predictive_skill"],expected)
            self.assertEqual(m["agents"]["Gauss"]["learning"],r["agents"]["Gauss"]["learning"])
            self.assertEqual(m["agents"]["Gauss"]["availability_samples"],0)
            for role,agent in m["agents"].items():
                if role!="Gauss":
                    self.assertEqual(agent["predictive_skill"],"not_evaluated")
