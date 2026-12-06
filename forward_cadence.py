"""Decide whether a live, paper-only collection fallback is due."""
import json
from pathlib import Path
import sys
import time

FALLBACK_AFTER = 45 * 60


def fallback_due(report, now):
    if not isinstance(report, dict) or report.get("mode") != "paper_only":
        raise ValueError("Forward paper-only report required")
    collection = report.get("collection")
    if collection is None:
        last_attempt = report.get("observed_at")
    elif isinstance(collection, dict):
        last_attempt = collection.get("attempted_at")
    else:
        raise ValueError("Invalid collection record")
    if type(last_attempt) is not int or not 0 < last_attempt <= now:
        raise ValueError("Invalid or future last collection timestamp")
    # Use attempts (even failed), rather than generating a retry storm after
    # a provider outage. This is a new observation, never replay of lost slots.
    return now - last_attempt >= FALLBACK_AFTER


def main(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    due = fallback_due(report, int(time.time()))
    if not due:
        print("Forward attempted a collection less than 45 minutes ago; no fallback.", file=sys.stderr)
    print(str(due).lower())


if __name__ == "__main__":
    main(sys.argv[1])
