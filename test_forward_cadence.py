import unittest

from forward_cadence import FALLBACK_AFTER, fallback_due


class ForwardCadenceTest(unittest.TestCase):
    now = 1_800_000_000

    def report(self, age, status="ok"):
        return {
            "mode": "paper_only",
            "observed_at": self.now - 86400,
            "collection": {"attempted_at": self.now - age, "status": status},
        }

    def test_exact_threshold(self):
        self.assertFalse(fallback_due(self.report(FALLBACK_AFTER - 1), self.now))
        self.assertTrue(fallback_due(self.report(FALLBACK_AFTER), self.now))

    def test_recent_failed_attempt_also_limits_retries(self):
        self.assertFalse(fallback_due(self.report(300, "failed"), self.now))
        self.assertTrue(fallback_due(self.report(5400, "failed"), self.now))

    def test_legacy_observation_timestamp(self):
        self.assertTrue(fallback_due({
            "mode": "paper_only", "observed_at": self.now - 3600,
        }, self.now))

    def test_reject_unsafe_modes_and_invalid_metadata(self):
        for report in (
            [],
            {"mode": "live", "observed_at": self.now - 9000},
            {"mode": "paper_only", "collection": {}},
            {"mode": "paper_only", "collection": "invalid"},
            {"mode": "paper_only", "collection": {"attempted_at": True}},
            self.report(-10),
        ):
            with self.subTest(report=report), self.assertRaises(ValueError):
                fallback_due(report, self.now)
