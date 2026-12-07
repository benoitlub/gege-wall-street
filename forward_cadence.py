"""Decide whether a prospective, paper-only collection attempt is due."""
import json
from pathlib import Path
import sys
import time

TARGET_INTERVAL = 30 * 60
# Avoid missing a full pulse because of a few seconds of queue jitter.
EARLY_TOLERANCE = 60
ATTEMPT_AFTER = TARGET_INTERVAL - EARLY_TOLERANCE


def collection_due(report, now):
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
    return now - last_attempt >= ATTEMPT_AFTER


def main(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    due = collection_due(report, int(time.time()))
    if not due:
        print("A recent Forward attempt already covers this pulse; no new observation.", file=sys.stderr)
    print(str(due).lower())


if __name__ == "__main__":
    main(sys.argv[1])
