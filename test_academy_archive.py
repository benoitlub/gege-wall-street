"""Structural tests; no fabricated market results or network calls in CI."""
import hashlib
import io
import unittest
import zipfile

import academy_archive as ar
import wall_feuch_academy as a


def archive_fixture(symbol="BTCEUR", month="2026-01", unit=1_000_000, transform=None):
    """Synthetic parser fixture only, never included in the observed report."""
    first,last=ar.bounds(month)
    records=[]
    for t in range(first,last,3600):
        records.append([t*unit,100,102,99,101,10,(t+3600)*unit-1,1000,20,5,500,0])
    if transform:
        transform(records)
    name=ar.filename(symbol,month)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as z:
        z.writestr(name[:-4]+".csv","\n".join(",".join(map(str,r)) for r in records))
    data=buf.getvalue()
    return data,(hashlib.sha256(data).hexdigest()+"  "+name).encode()


class ArchiveTests(unittest.TestCase):
    def test_microsecond_and_millisecond_months(self):
        for unit in (1000,1_000_000):
            raw,check=archive_fixture(unit=unit)
            rows,meta=ar.parse_month(raw,check,"BTCEUR","2026-01")
            self.assertEqual(len(rows),744)
            self.assertEqual(rows[0][0],ar.bounds("2026-01")[0])
            self.assertEqual(meta["sha256"],hashlib.sha256(raw).hexdigest())

    def test_checksum_and_identity_fail_closed(self):
        raw,check=archive_fixture()
        for data,checksum in ((raw+b"x",check),(raw,check.replace(b"BTCEUR",b"ETHEUR"))):
            with self.assertRaises(ValueError):
                ar.parse_month(data,checksum,"BTCEUR","2026-01")

    def test_holes_duplicates_and_future(self):
        for transform in (lambda r:r.pop(),lambda r:r.__setitem__(1,r[0]),
                          lambda r:r[0].__setitem__(6,r[0][6]+1),
                          lambda r:r[0].__setitem__(4,-1),
                          lambda r:r[0].__setitem__(9,11)):
            raw,check=archive_fixture(transform=transform)
            with self.assertRaises(ValueError):
                ar.parse_month(raw,check,"BTCEUR","2026-01")

    def test_archive_structure(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z: z.writestr("../bad.csv","bad")
        raw=buf.getvalue()
        checksum=(hashlib.sha256(raw).hexdigest()+"  BTCEUR-1h-2026-01.zip").encode()
        with self.assertRaises(ValueError): ar.parse_month(raw,checksum,"BTCEUR","2026-01")

    def test_overlap_conservative(self):
        source={"x":{"first":0,"last_close":100}}
        ar.reject_overlap(source,[{"source":{"x":{"first":100,"last_close":200}}}])
        with self.assertRaises(ValueError):
            ar.reject_overlap(source,[{"source":{"x":{"first":99,"last_close":200}}}])

    def test_archived_report_manifest_and_guard(self):
        report=a.read(ar.ARCHIVE_REPORT)
        self.assertFalse(report["qualification_eligible"])
        self.assertEqual(set(report["source"]),set(a.PAIRS))
        ar.reject_overlap(report["source"],[a.read(ar.FIRST_REPORT)])
        for p,s in report["source"].items():
            self.assertEqual(len(s["files"]),10)
            self.assertEqual(sum(f["candles"] for f in s["files"]),7296)
            self.assertEqual(s["symbol"],ar.SYMBOLS[p])
            for month,f in zip(ar.MONTHS,s["files"]):
                self.assertEqual(f["url"],ar.url_for(s["symbol"],month))
                self.assertEqual((f["first"],f["last_close"]),ar.bounds(month))
                self.assertRegex(f["sha256"],r"^[a-f0-9]{64}$")
        with self.assertRaises(ValueError):
            ar.reject_overlap(report["source"],[report])
        self.assertEqual(len(report["candidate_counts"]),150)
        for flag in ("real_orders","paper_orders","automatic_promotion"):
            self.assertFalse(report[flag])
        memory=a.read(ar.ARCHIVE_REPORT.with_name("binance-archive-memory.json"))
        self.assertEqual(memory["lessons"],[])
        self.assertFalse(memory["qualification_eligible"])

    def test_purpose_blocks_shared_qualification(self):
        # Exercise the actual grade guard with a structurally valid synthetic exam.
        from test_wall_feuch_academy import fixture
        raw,asof=fixture()
        series={p:a.validate_rows(raw[p],asof) for p in a.PAIRS}
        source={p:{"first":rows[0][0],"last_close":rows[-1][0]+3600} for p,rows in series.items()}
        blind,key=a.prepare_series(series,source,asof,seed=5,purpose="older_retrospective_audit")
        report,memory=a.grade(blind,key,a.lock(blind))
        self.assertFalse(report["qualification_eligible"])
        self.assertEqual(memory["lessons"],[])
        self.assertFalse(memory["qualification_eligible"])
        updated,second=ar.historical_grade(blind,key,a.lock(blind))
        self.assertFalse(updated["qualification_eligible"])
        self.assertEqual(second["lessons"],[])

    def test_real_archive_audit_summary(self):
        audit=a.read(ar.ARCHIVE_REPORT.with_name("binance-archive-audit.json"))
        self.assertEqual(audit["verified_provider_checksums"],60)
        self.assertEqual(audit["future_perturbation_exams"],150)
        self.assertTrue(audit["all_visible_exams_unchanged"])
        self.assertTrue(audit["all_targets_changed"])


if __name__=="__main__":
    unittest.main()
