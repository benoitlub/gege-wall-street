import json,tempfile,unittest
from pathlib import Path
from twelve_geges import report,ROLES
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
