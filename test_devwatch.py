import copy
import unittest
from devwatch import compare


def samples():
    first = {
        "mint": "SOL_TOKEN", "creator_wallet": "creator-wallet", "observed_at": 100,
        "supply_raw": "100000", "creator_balance_raw": "1000", "pool_liquidity_usd": "100000",
        "top_holders_raw": {f"wallet-{i}": "100" for i in range(10)},
        "verified": {"creator_ownership": True, "holder_ownership": True, "pool_liquidity": True},
    }
    last = copy.deepcopy(first)
    last["observed_at"] = 120
    return first, last


class DevWatchTests(unittest.TestCase):
    def test_unchanged_is_clear(self):
        a, b = samples()
        self.assertEqual(compare(a, b, now=121)["status"], "clear")

    def test_warns_on_creator_holder_and_liquidity_changes(self):
        a, b = samples()
        b["creator_balance_raw"] = "790"
        b["pool_liquidity_usd"] = "69000"
        for i in range(3):
            b["top_holders_raw"][f"wallet-{i}"] = "0"
        out = compare(a, b, now=120)
        self.assertEqual(out["status"], "warning")
        self.assertEqual({e["type"] for e in out["alerts"]}, {
            "creator_balance_drop", "baseline_holders_balance_drop",
            "baseline_holders_emptied", "pool_liquidity_drop"})
        self.assertTrue(out["paper_exit_suggested"])

    def test_dev_rule_not_armed_with_small_creator_share(self):
        a, b = samples()
        a["creator_balance_raw"] = "100"
        b["creator_balance_raw"] = "0"
        self.assertEqual(compare(a, b)["status"], "clear")

    def test_missing_ownership_is_unverified(self):
        a, b = samples()
        b["verified"]["creator_ownership"] = False
        self.assertEqual(compare(a, b)["status"], "unverified")

    def test_missing_holder_never_assumed_zero(self):
        a, b = samples()
        del b["top_holders_raw"]["wallet-0"]
        out = compare(a, b)
        self.assertEqual(out["status"], "unverified")
        self.assertFalse(out["paper_exit_suggested"])

    def test_no_nan_or_infinite_balances(self):
        for invalid in ("NaN", "Infinity", -2, None, True):
            a, b = samples()
            b["creator_balance_raw"] = invalid
            self.assertEqual(compare(a, b)["status"], "unverified")

    def test_rejects_stale_inconsistent_or_future_observations(self):
        a, b = samples()
        self.assertEqual(compare(a, b, now=300)["status"], "unverified")
        b["observed_at"] = 100
        self.assertEqual(compare(a, b)["status"], "unverified")
        a, b = samples()
        b["mint"] = "OTHER_TOKEN"
        self.assertEqual(compare(a, b)["status"], "unverified")
        a, b = samples()
        b["supply_raw"] = "200000"
        self.assertEqual(compare(a, b)["status"], "unverified")

    def test_no_execution_or_sell_claim(self):
        a, b = samples()
        b["creator_balance_raw"] = "100"
        out = compare(a, b)
        self.assertTrue(out["paper_exit_suggested"])
        self.assertIn("NOT a proven sale", out["alerts"][0]["meaning"])
        self.assertNotIn("order", out)


if __name__ == "__main__":
    unittest.main()
