import unittest

from forward_cadence import ATTEMPT_AFTER, TARGET_INTERVAL, collection_due


class ForwardCadenceTest(unittest.TestCase):
    now = 1_800_000_000

    def report(self, age, status="ok"):
        return {
            "mode": "paper_only",
            "observed_at": self.now - 86400,
            "collection": {"attempted_at": self.now - age, "status": status},
        }

    def test_exact_threshold(self):
        self.assertFalse(collection_due(self.report(ATTEMPT_AFTER - 1), self.now))
        self.assertTrue(collection_due(self.report(ATTEMPT_AFTER), self.now))

    def test_next_pulse_recovers_a_missed_check_without_duplicate_attempts(self):
        # If the ~30-minute pulse never runs, the ~40-minute pulse is already due.
        self.assertFalse(collection_due(self.report(TARGET_INTERVAL - 600), self.now))
        self.assertTrue(collection_due(self.report(TARGET_INTERVAL - 20), self.now))
        self.assertTrue(collection_due(self.report(TARGET_INTERVAL + 600), self.now))
        self.assertFalse(collection_due(self.report(0), self.now))

    def test_recent_failed_attempt_also_limits_retries(self):
        self.assertFalse(collection_due(self.report(300, "failed"), self.now))
        self.assertTrue(collection_due(self.report(5400, "failed"), self.now))

    def test_legacy_observation_timestamp(self):
        self.assertTrue(collection_due({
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
                collection_due(report, self.now)
