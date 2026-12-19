import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import swarm

from feuchroll import observe

H = 3600
P = [100.] * 20


class ContrePiedTests(unittest.TestCase):
    def test_both_see_breakout_only_control_enters_without_retest(self):
        a = observe({}, H, P + [102.])
        normal = a["portfolios"]["cassure_directe"]
        feuch = a["portfolios"]["contre_pied"]
        self.assertIsNone(normal["position"])
        self.assertIsNotNone(normal["queued"])
        self.assertIsNone(feuch["queued"])
        b = observe(a, 2 * H, P + [100.1])
        self.assertEqual(b["portfolios"]["cassure_directe"]["position"]["stamp"], 2 * H)
        retest = b["portfolios"]["contre_pied"]
        self.assertIsNone(retest["position"])
        self.assertEqual(retest["queued"]["signal_at"], 2 * H)
        c = observe(b, 3 * H, P + [101.])
        self.assertEqual(c["portfolios"]["contre_pied"]["position"]["stamp"], 3 * H)
        self.assertEqual(c["portfolios"]["contre_pied"]["position"]["budget"], 2.0)
        d = observe(c, 4 * H, P + [100.1])
        base = d["portfolios"]["cassure_directe"]
        self.assertEqual(base["closed"], 1)
        self.assertAlmostEqual(base["equity"], 20 + 2 * (.997 / 1.003 - 1))
        self.assertEqual(d["portfolios"]["contre_pied"]["closed"], 0)

    def test_gap_cancels_stale_orders_and_duplicates_are_idempotent(self):
        a = observe({}, H, P + [102.])
        self.assertIs(observe(a, H, P + [102.]), a)
        b = observe(a, 3 * H, P + [100.1])
        for portfolio in b["portfolios"].values():
            self.assertIsNone(portfolio["position"])
            self.assertIsNone(portfolio["queued"])
            self.assertIsNone(portfolio["pending"])

    def test_no_retest_means_no_trade(self):
        s = observe({}, H, P + [102.])
        for t in (2, 3, 4):
            s = observe(s, t * H, [102.] * 21)
        branch = s["portfolios"]["contre_pied"]
        self.assertIsNone(branch["pending"])
        self.assertIsNone(branch["position"])
        self.assertEqual(branch["closed"], 0)

    def test_swarm_main_writes_new_accounts_without_changing_existing_ones(self):
        now = 120 * H
        candles = [[(i + 20) * H, 0, 0, 0, 100. if i < 99 else 102.] for i in range(100)]
        original_advance = swarm.advance
        with TemporaryDirectory() as base:
            path = Path(base) / "swarm.json"
            with patch.object(swarm, "Path", return_value=path), patch.object(swarm, "candles", return_value=candles), patch("swarm.time.time", return_value=now), patch.object(swarm, "advance", wraps=original_advance) as calls:
                self.assertTrue(swarm.main())
                self.assertEqual(calls.call_count, 216)
                before = json.loads(path.read_text())
                self.assertTrue(swarm.main())
                self.assertEqual(calls.call_count, 216)
                after = json.loads(path.read_text())
        self.assertEqual(before["strategies"], after["strategies"])
        self.assertEqual(before["ranking"], after["ranking"])
        self.assertEqual(before["feuchroll"], after["feuchroll"])
        self.assertEqual(after["feuchroll"]["mode"], "paper_only")
        self.assertEqual(set(after["feuchroll"]["pairs"]), set(swarm.PAIRS))
        self.assertEqual(len(after["strategies"]), 216)


if __name__ == "__main__":
    unittest.main()
