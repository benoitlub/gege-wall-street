"""Offline regression: shared persistent paper-state writers must queue together."""
import re
import unittest
from pathlib import Path


class WorkflowSerializationTest(unittest.TestCase):
    workflows = (
        "concorde.yml",
        "forward.yml",
        "quantum-gauss.yml",
    )
    root = Path(__file__).resolve().parent / ".github" / "workflows"

    def test_paper_writers_share_branch_scoped_non_canceling_queue(self):
        for workflow in self.workflows:
            with self.subTest(workflow=workflow):
                text = (self.root / workflow).read_text()
                block = re.search(r"^concurrency:\n((?:  [^\n]*\n)+)", text, re.M)
                self.assertIsNotNone(block)
                self.assertIn("group: gege-paper-state-${{ github.ref }}", block[1])
                self.assertIn("queue: max", block[1])
                self.assertIn("cancel-in-progress: false", block[1])
                self.assertLess(block.start(), text.index("\njobs:\n"))

    def test_queued_writers_checkout_latest_branch_not_trigger_commit(self):
        for workflow in self.workflows:
            with self.subTest(workflow=workflow):
                text = (self.root / workflow).read_text()
                checkout = re.search(
                    r"^      - uses: actions/checkout@v4\n((?:        [^\n]*\n|          [^\n]*\n)+)",
                    text,
                    re.M,
                )
                self.assertIsNotNone(checkout)
                self.assertIn("github.ref", checkout[1])
                self.assertNotIn("github.sha", checkout[1])
                if workflow == "forward.yml":
                    self.assertIn("refs/heads/main", checkout[1])
                    self.assertLess(
                        checkout.start(),
                        text.index("name: Check the last paper collection attempt"),
                    )
                self.assertIn("git pull --rebase || exit 1", text)
                self.assertNotIn("git push --force", text)
