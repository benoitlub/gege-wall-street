import io
import json
import os
import runpy
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import forward
import swarm
from collection import PAIRS, closed_candles
from paper_ledger import Ledger
from treasury import Treasury

NOW = 3600 * 200
SOURCE = Path(__file__).parent.resolve()


def rows(close=NOW, price=100):
    return [[start, 0, 0, 0, price] for start in range(close - 100 * 3600, close, 3600)]


class CollectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)
        Path("docs").mkdir()

    @staticmethod
    def read(module):
        return json.loads(Path(f"docs/{module.__name__}.json").read_text())

    def collect(self, module, now, available=PAIRS, cli=False):
        def candles(pair):
            if pair not in available:
                raise OSError("market unavailable")
            history = rows(now // 3600 * 3600)
            for row in history[-5:]:
                row[4] = 102
            return history

        def ticker(*args, **kwargs):
            return io.StringIO('{"result":{"pair":{"a":["100"],"b":["100"]}}}')

        with patch("time.time", return_value=now), patch("historical_lab.candles", candles), \
                patch.object(module, "candles", candles), patch("forward.adaptive", return_value=1), \
                patch("urllib.request.urlopen", side_effect=ticker):
            if cli:
                with self.assertRaises(SystemExit) as result:
                    runpy.run_path(str(SOURCE / f"{module.__name__}.py"), run_name="__main__")
                return result.exception.code
            return module.main()

    def test_bad_candles(self):
        duplicate = rows()
        duplicate[-1][0] = duplicate[-2][0]
        for candles in (duplicate, rows(NOW + 3600), rows(NOW - 14400), rows(price=float("nan")), rows(price=float("inf"))):
            with self.subTest(last=candles[-1]), self.assertRaises(ValueError):
                closed_candles(candles, NOW, 100)

    def test_forward_open_partial_gap_failed_cli_recovery_and_retry(self):
        self.assertTrue(self.collect(forward, NOW))
        first = self.read(forward)
        self.assertEqual(first["desk_audit"][-1]["decision"], "approved")
        pair = first["position"]["pair"]
        other_assets = tuple(p for p in PAIRS if p != pair)
        self.assertTrue(self.collect(forward, NOW + 1800, other_assets))
        partial = self.read(forward)
        self.assertEqual(partial["collection"]["status"], "partial")
        self.assertEqual(partial["collection"]["assets"][pair]["age_seconds"], 1800)
        self.assertEqual(partial["events"], first["events"])
        self.assertEqual(self.collect(forward, NOW + 3600, (), cli=True), 1)
        failed = self.read(forward)
        self.assertEqual(failed["collection"]["status"], "failed")
        self.assertEqual(failed["collection"]["attempted_at"], NOW + 3600)
        self.assertEqual(failed["collection"]["last_success_at"], NOW + 1800)
        self.assertEqual(failed["collection"]["last_valid"], partial["collection"]["last_valid"])
        self.assertEqual(failed["observed_at"], partial["observed_at"])
        self.assertTrue(self.collect(forward, NOW + 5400))
        recovered = self.read(forward)
        event = recovered["events"][-1]
        self.assertEqual(event["held_seconds"], 5400)
        self.assertEqual(event["collection_gap"]["attempts"], 2)
        self.assertEqual(event["net"], "-0.00239282")
        self.assertTrue(self.collect(forward, NOW + 5400))
        self.assertEqual(self.read(forward)["events"], recovered["events"])

    def test_forward_partial_quotes_never_open_a_position(self):
        self.assertTrue(self.collect(forward, NOW, PAIRS[:1]))
        state = self.read(forward)
        self.assertIsNone(state["position"])
        self.assertEqual(state["events"][-1]["action"], "cash")
        self.assertEqual(state["desk_audit"][-1]["decision"], "reject")

    def test_swarm_duplicate_partial_failed_cli_and_recovery(self):
        self.assertTrue(self.collect(swarm, NOW))
        original = self.read(swarm)
        self.assertTrue(self.collect(swarm, NOW + 1800))
        unchanged = self.read(swarm)
        self.assertEqual(unchanged["collection"]["status"], "unchanged")
        self.assertEqual(original["strategies"], unchanged["strategies"])
        self.assertTrue(self.collect(swarm, NOW + 3600, PAIRS[:1]))
        partial = self.read(swarm)
        self.assertEqual(partial["collection"]["status"], "partial")
        self.assertEqual(self.collect(swarm, NOW + 7200, (), cli=True), 1)
        failed = self.read(swarm)
        self.assertEqual(failed["collection"]["status"], "failed")
        self.assertEqual(failed["collection"]["last_valid"], partial["collection"]["last_valid"])
        self.assertEqual(failed["strategies"], partial["strategies"])
        self.assertTrue(self.collect(swarm, NOW + 10800))
        recovered = self.read(swarm)
        self.assertEqual(recovered["collection"]["status"], "ok")
        self.assertEqual(recovered["collection"]["assets"][PAIRS[1]]["missing_cycles"], 2)
        self.assertFalse(self.collect(swarm, NOW + 7200))
        self.assertEqual(self.read(swarm)["strategies"], recovered["strategies"])

    def test_legacy_forward_history_preserved_on_unavailable_market(self):
        path = Path("docs/forward.json")
        treasury = Treasury().snapshot()
        treasury.pop("accounting_version")
        treasury.update(capital="19.99", deficit="0.01")
        legacy = {
            "mode": "paper_only",
            "treasury": treasury,
            "last": NOW,
            "observed_at": NOW,
            "position": {"pair": "SOLEUR", "price": 100, "budget": 0.39, "opened": NOW},
            "events": [{"action": "close", "net": "-0.01", "timestamp": NOW - 3600}],
            "observations": {"SOLEUR": {"bid": 100, "ask": 100, "signal": 1}},
        }
        path.write_text(json.dumps(legacy))
        self.assertFalse(self.collect(forward, NOW + 1800, ()))
        report = self.read(forward)
        for key in ("treasury", "events", "position", "observations", "observed_at"):
            self.assertEqual(report[key], legacy[key])
        self.assertIsNone(report["collection"]["last_success_at"])


class AccountingTests(unittest.TestCase):
    def test_micro_gain_loss_and_reconciliation(self):
        state = {"treasury": Treasury().snapshot(), "events": []}
        forward.step(state, NOW, 100, 1)
        forward.step(state, NOW + 1800, 101, 0)
        self.assertEqual(state["events"][-1]["net"], "0.00158325")
        t = Treasury()
        flows = [Decimal("0.00158325"), Decimal("-0.00239282"), Decimal("0.00345678")]
        for amount in flows:
            t.settle(amount)
        self.assertEqual(t.deficit, 0)
        self.assertEqual(t.reserve, Decimal("0.00026599"))
        self.assertEqual(t.payable, Decimal("0.00066180"))
        self.assertEqual(t.capital + t.reserve + t.payable + t.paid, Decimal(20) + sum(flows))
        t.paper_payout()
        self.assertEqual(t.capital + t.reserve + t.payable + t.paid, Decimal(20) + sum(flows))

    def test_legacy_ledger_allocations_and_idempotence(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ledger.json"
            legacy = {"kind": "settlement", "net": "0.03"}
            path.write_text(json.dumps({"mode": "paper_only", "events": {"old": legacy}}))
            ledger = Ledger(path)
            self.assertEqual(ledger.treasury.capital, Decimal("20.03"))
            self.assertEqual(ledger.treasury.reserve, 0)
            self.assertFalse(ledger.settle("old", "0.039"))
            self.assertTrue(ledger.settle("new", "0.003"))
            replayed = Ledger(path)
            self.assertEqual(replayed.events["old"], legacy)
            self.assertEqual(replayed.treasury.snapshot(), ledger.treasury.snapshot())
            self.assertEqual(replayed.treasury.reserve, Decimal("0.00075"))
            self.assertFalse(replayed.settle("new", "0.003"))
