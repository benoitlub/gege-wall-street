"""Structural fixtures only. Market observations are kept separate."""
import math
import copy
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import academy_wide as w
import wall_feuch_academy as a


def fixture():
    start=w.START
    hours=288
    series={}
    for j,symbol in enumerate(w.SYMBOLS[:16]):
        rows={}
        for i in range(hours):
            t=start+3600*i
            o=100+j+i*.02+math.sin(i/2)
            c=o*(1+.002*math.sin(i+j/10))
            rows[t]=(t,o,max(o,c)*1.002,min(o,c)*.998,c,10+i%6)
        series[symbol]=rows
    source={s:{"first":start,"last_close":start+hours*3600} for s in series}
    return series,source,start+hours*3600


class WideTests(unittest.TestCase):
    def test_cohorts_partition_and_maximum(self):
        series,_,_=fixture()
        histories={s:list(rows.values())[:24] for s,rows in series.items()}
        groups=w.cohorts(histories)
        ids=[s for g in groups for s in g]
        self.assertEqual(len(ids),len(set(ids)))
        self.assertTrue(all(3<=len(g)<=8 for g in groups))
        for g in groups:
            values=[a.volatility(histories[s]) for s in g]
            self.assertLessEqual(max(values),4*min(values))

    def test_future_perturbation_and_disjoint_cohorts(self):
        series,source,end=fixture()
        with patch.object(w,"END",end):
            blind,key=w.wide_prepare(series,source,[],seed=7)
            future={t for v in key["answers"].values() for t in range(v["origin"],v["target"],3600)}
            altered={s:{t:(r[0],*(v*1.5 for v in r[1:5]),r[5]) if t in future else r
                        for t,r in rows.items()} for s,rows in series.items()}
            changed,changed_key=w.wide_prepare(altered,source,[],seed=7)
            self.assertEqual(blind["exams"],changed["exams"])
            self.assertTrue(all(v["truth"]!=changed_key["answers"][eid]["truth"] for eid,v in key["answers"].items()))
            seen={}
            for v in key["answers"].values():
                used={r["pair"] for r in v["truth"].values()}
                self.assertFalse(seen.setdefault(v["origin"],set())&used)
                seen[v["origin"]].update(used)
            report,memory=w.grade(blind,key,a.lock(blind))
            self.assertFalse(report["qualification_eligible"])
            self.assertFalse(memory["lessons"])

    def test_missing_target_drops_entire_cohort(self):
        series,source,end=fixture()
        with patch.object(w,"END",end):
            _,key=w.wide_prepare(series,source,[],seed=7)
            first=min(v["origin"] for v in key["answers"].values())
            target=next(v for v in key["answers"].values() if v["origin"]==first)
            removed=next(iter(target["truth"].values()))["pair"]
            del series[removed][first]
            _,new=w.wide_prepare(series,source,[],seed=7)
            self.assertEqual(new["missing_target_cohorts"]["discovery"],1)
            expected={v["pair"] for v in target["truth"].values()}
            new_used={r["pair"] for v in new["answers"].values() if v["origin"]==first for r in v["truth"].values()}
            self.assertFalse(expected&new_used)

    def test_replay_manifest_is_not_mutated(self):
        from test_academy_archive import archive_fixture
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)
            raw,check=archive_fixture(symbol="BTCEUR",month="2026-01")
            name="BTCEUR-1h-2026-01.zip"
            (p/name).write_bytes(raw)
            (p/(name+".CHECKSUM")).write_bytes(check)
            with patch.multiple(w,SYMBOLS=("BTCEUR",),MONTHS=("2026-01",)):
                _,source,_=w.load(directory)
                before=copy.deepcopy(source)
                _,replayed,_=w.load(directory,expected=source)
                self.assertEqual(source,before)
                self.assertEqual(replayed,before)
                self.assertEqual(len(replayed["BTCEUR"]["files"]),1)

    def test_aggregate_comparison(self):
        self.assertTrue(w.same_aggregate({"p":.1+.2,"n":3},{"p":.3,"n":3}))
        self.assertFalse(w.same_aggregate({"p":.3,"n":3},{"p":.3,"n":4}))
        self.assertFalse(w.same_aggregate({"p":.3},{"p":.3001}))

    def test_manifest_has_fixed_universe_and_disjoint_period(self):
        self.assertEqual(len(w.SYMBOLS),36)
        self.assertLessEqual(w.END,min(s["first"] for s in a.read(w.archive.ARCHIVE_REPORT)["source"].values()))
        self.assertEqual(w.MONTHS[0],"2025-01")
        self.assertEqual(w.MONTHS[-1],"2025-12")


if __name__=="__main__":
    unittest.main()
