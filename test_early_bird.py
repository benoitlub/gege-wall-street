import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import early_bird

class EarlyBirdTests(unittest.TestCase):
    def run_cohort(self, detected):
        with tempfile.TemporaryDirectory() as tmp:
            previous=os.getcwd()
            try:
                os.chdir(tmp)
                Path("docs").mkdir()
                tokens={f"old{i}":{"detected":detected,"samples":[{"time":100000}]} for i in range(1000)}
                p=Path("docs/early_bird.json")
                p.write_text(json.dumps({"tokens":tokens}))
                with patch("early_bird.time.time",return_value=100000), patch("early_bird.get",side_effect=[[{"chainId":"solana","tokenAddress":"new"}],[]] if detected==0 else [[{"chainId":"solana","tokenAddress":"new"}]]):
                    early_bird.main()
                return json.loads(p.read_text())["tokens"]
            finally:
                os.chdir(previous)

    def test_expired_slot_reused(self):
        tokens=self.run_cohort(0)
        self.assertEqual(len(tokens),1000)
        self.assertIn("new",tokens)
        self.assertNotIn("old0",tokens)

    def test_active_cohort_preserved(self):
        tokens=self.run_cohort(99999)
        self.assertEqual(len(tokens),1000)
        self.assertNotIn("new",tokens)

if __name__=="__main__":
    unittest.main()
