import copy
from decimal import Decimal
import unittest

from collection import PAIRS
from shadow_skeptic import inspect

STAMP = 1800000070
CLOSE = 1800000000


class ShadowSkepticTest(unittest.TestCase):
    def setUp(self):
        self.obs = {p: dict(bid=99.9, ask=100, score=.04, signal=1,
                            candle_at=CLOSE, data_at=STAMP-20) for p in PAIRS}
        self.diag = {p: {"status": "ok"} for p in PAIRS}
        self.audit = {"decision": "approved", "analysis": {"pair": "XBTEUR"},
                      "ticket": {"pair": "XBTEUR", "budget": .4}, "stages": []}

    def run_shadow(self, was_open=False):
        return inspect(stamp=STAMP, observations=self.obs, diagnostics=self.diag,
                       audit=self.audit, was_open=was_open, fee=Decimal(".003"))["entries"]

    def test_decisions_costs_and_read_only(self):
        saved = copy.deepcopy((self.obs, self.diag, self.audit))
        rows = self.run_shadow()
        self.assertEqual((self.obs, self.diag, self.audit), saved)
        self.assertEqual([rows[p]["verdict"] for p in PAIRS], ["PASS", "SKIP", "SKIP"])
        self.assertTrue(rows["XBTEUR"]["candle_closed_at"].endswith("+00:00"))
        cost = rows["XBTEUR"]["economics"]
        self.assertAlmostEqual(cost["immediate_net_pct"], -0.697607, places=5)
        self.assertLess(cost["hypothetical_adverse_net_pct"], -25)
        self.assertLess(Decimal(cost["immediate_net_eur"]), 0)
        self.assertIsNone(cost["reward_to_risk"])
        self.assertTrue(all(x["verdict"] == "SKIP" for x in self.run_shadow(was_open=True).values()))

    def test_time_and_failed_provider_wait(self):
        self.obs["XBTEUR"]["candle_at"] = CLOSE+3600
        self.assertEqual(self.run_shadow()["XBTEUR"]["reason"], "invalid_or_unclosed_candle_time")
        self.obs["XBTEUR"]["candle_at"] = CLOSE-14400
        self.assertEqual(self.run_shadow()["XBTEUR"]["reason"], "stale_closed_candle")
        self.obs["XBTEUR"].update(candle_at=CLOSE-3600,data_at=CLOSE-240)
        self.assertEqual(self.run_shadow()["XBTEUR"]["reason"], "stale_quote")
        self.obs["XBTEUR"].update(candle_at=CLOSE,data_at=STAMP-20)
        self.diag["SOLEUR"]["status"] = "error"
        self.assertEqual(self.run_shadow()["XBTEUR"]["verdict"], "WAIT")
        self.assertIsNone(self.run_shadow()["SOLEUR"].get("economics"))

    def test_existing_rejections_are_never_pass(self):
        self.obs["XBTEUR"]["signal"] = -1
        self.assertEqual(self.run_shadow()["XBTEUR"]["reason"], "no_positive_paper_entry_signal")
        self.obs["XBTEUR"].update(signal=1,bid=99)
        self.assertEqual(self.run_shadow()["XBTEUR"]["reason"], "spread_exceeds_existing_desk_limit")
        self.obs["XBTEUR"]["bid"] = 99.9
        self.audit.update(decision="reject", ticket={}, stages=[{"role":"Guardian","passed":False}])
        self.assertEqual(self.run_shadow()["XBTEUR"]["reason"], "existing_desk_guardian_block")
