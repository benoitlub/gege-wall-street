"""Structural fixtures only; never included in the observed market report."""
import copy
import gzip
import json
import math
import tempfile
import unittest
from pathlib import Path
import wall_feuch_academy as a


def fixture():
    # Deliberately artificial deterministic unit-test vectors, not market observations.
    n=216
    start=3600*100
    payloads={}
    for j,p in enumerate(a.PAIRS):
        rows=[]
        for i in range(n+1):
            o=100+j+i*.02+math.sin(i/2)
            c=o*(1+.002*math.sin(i))
            rows.append([start+3600*i,o,max(o,c)*1.002,min(o,c)*.998,c,c,10+i%6,3])
        payloads[p]={"error":[],"result":{p:rows,"last":0}}
    return payloads,start+n*3600


class AcademyTests(unittest.TestCase):
    def setUp(self):
        self.payload,self.asof=fixture()
        self.blind,self.key=a.prepare(self.payload,self.asof,seed=5)

    def test_future_changes_do_not_change_first_exam_features_or_cohort(self):
        altered=copy.deepcopy(self.payload)
        first=min(self.key["answers"].values(),key=lambda x:x["origin"])
        for p in a.PAIRS:
            for r in altered[p]["result"][p]:
                if first["origin"]<=r[0]<first["target"]:
                    for i in range(1,6):
                        r[i]*=1.5
        blind2,key2=a.prepare(altered,self.asof,seed=5)
        first_id=next(k for k,v in self.key["answers"].items() if v==first)
        find=lambda blind:next(e for e in blind["exams"] if e["id"]==first_id)
        self.assertEqual(find(self.blind),find(blind2))
        self.assertNotEqual(self.key["answers"][first_id]["truth"],key2["answers"][first_id]["truth"])

    def test_separate_intervals_and_embargo(self):
        blocks=self.key["blocks"]
        for x,y in zip(blocks,blocks[1:]):
            self.assertGreaterEqual(y["first"]-x["last_close"],a.LOOKBACK*a.STEP)
        ordered=sorted(self.key["answers"].values(),key=lambda x:x["origin"])
        for x,y in zip(ordered,ordered[1:]):
            self.assertGreaterEqual(y["origin"]-a.LOOKBACK*a.STEP,x["target"])

    def test_no_identity_or_label(self):
        for e in self.blind["exams"]:
            self.assertEqual(set(e),{"id","split","candidates"})
            for c in e["candidates"]:
                self.assertEqual(set(c),{"id","bars"})
                self.assertEqual(len(c["bars"]),24)
                self.assertEqual(c["bars"][0][0],1)
        self.assertFalse(any(p in str(self.blind) for p in a.PAIRS))

    def test_uncommitted_removed(self):
        p=a.PAIRS[0]
        self.assertEqual(len(a.validate_rows(self.payload[p],self.asof)),216)
        self.payload[p]["result"][p][-1][4]=float("nan")
        self.assertEqual(len(a.validate_rows(self.payload[p],self.asof)),216)

    def test_invalid_missing_future_or_duplicate(self):
        p=a.PAIRS[0]
        for kind in ("missing","duplicate","future","invalid"):
            d=copy.deepcopy(self.payload[p])
            rows=d["result"][p]
            if kind=="missing": del rows[5]
            elif kind=="duplicate": rows[5][0]=rows[4][0]
            elif kind=="future": rows[-2][0]=self.asof
            else: rows[5][4]=-1
            with self.assertRaises(ValueError): a.validate_rows(d,self.asof)

    def test_revealed_period_cutoff(self):
        with self.assertRaises(ValueError):
            a.prepare(self.payload,self.asof,not_before=self.key["blocks"][-1]["last_close"])

    def test_missing_market_aborts(self):
        del self.payload[a.PAIRS[0]]
        with self.assertRaises(ValueError): a.prepare(self.payload,self.asof)

    def test_lock_and_grade(self):
        locked=a.lock(self.blind)
        report,memory=a.grade(self.blind,self.key,locked)
        self.assertFalse(report["automatic_promotion"])
        self.assertEqual(memory["lessons"],[])
        for split in report["splits"].values():
            self.assertEqual(split["roles"]["liquidity"]["picks"],0)
            self.assertEqual(split["roles"]["liquidity"]["abstentions"],split["exams"])
        for name in ("real_orders","paper_orders","automatic_promotion"):
            self.assertFalse(report[name])

    def test_key_lock_or_blind_tampering(self):
        locked=a.lock(self.blind)
        for part in ("key","lock","blind"):
            b,k,l=copy.deepcopy((self.blind,self.key,locked))
            if part=="key": k["salt"]="tampered"
            elif part=="lock": l["body"]["locked_at"]=0
            else: b["exams"][0]["candidates"][0]["bars"][0][0]=99
            with self.assertRaises(ValueError): a.grade(b,k,l)

    def test_strict_blind_schema(self):
        self.blind["exams"][0]["winner"]="leak"
        with self.assertRaises(ValueError): a.lock(self.blind)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"locked.json"
            a.exclusive(p,a.lock(self.blind))
            with self.assertRaises(FileExistsError): a.exclusive(p,{})
            self.assertEqual(a.read(p)["body"]["blind_hash"],a.digest(self.blind))

    def test_archived_real_data_provenance_and_future_isolation(self):
        archive=Path(__file__).parent/"research/academy"
        with gzip.open(archive/"first-source.json.gz","rt") as file:
            raw=json.load(file)
        report=a.read(archive/"first-report.json")
        for pair,payload in raw.items():
            self.assertEqual(a.digest(payload),report["source"][pair]["sha256_canonical_json"])
        asof=max(s["last_close"] for s in report["source"].values())
        blind,key=a.prepare(raw,asof,seed=5)
        for eid,answer in key["answers"].items():
            altered=copy.deepcopy(raw)
            for payload in altered.values():
                series=next(v for k,v in payload["result"].items() if k!="last")
                for row in series:
                    if answer["origin"]<=int(row[0])<answer["target"]:
                        for i in range(1,6): row[i]=float(row[i])*1.5
            changed,changed_key=a.prepare(altered,asof,seed=5)
            get=lambda b:next(e for e in b["exams"] if e["id"]==eid)
            self.assertEqual(get(blind),get(changed))
            self.assertNotEqual(answer["truth"],changed_key["answers"][eid]["truth"])

    def test_chance_and_uncertainty(self):
        self.assertAlmostEqual(a.chance_tail([.1,.2],2),.02)
        self.assertAlmostEqual(a.chance_tail([.1,.2],1),.28)
        self.assertIsNone(a.wilson(0,0))
        self.assertGreater(a.wilson(1,1)[1],.99)


if __name__=="__main__":
    unittest.main()
