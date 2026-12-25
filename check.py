"""Asks the relay and kollabor.ai whether they work and keeps the list of outages in history.json.

While something is down it stays and asks every 30 seconds, so the end of an outage is exact.
"""

import json
import pathlib
import subprocess
import time
import urllib.request
from datetime import UTC, datetime
from http.client import HTTPException

ADDRESSES = {"relay": "https://kollabor.ai/relay/v1/phone/status", "site": "https://kollabor.ai/"}
HISTORY = pathlib.Path("history.json")
STAY = 5 * 3600  # seconds; GitHub ends a job after six hours


def works(what: str) -> bool:
    try:
        with urllib.request.urlopen(ADDRESSES[what], timeout=15) as answer:
            return what != "relay" or json.load(answer)["ready"] is True
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return False


def down() -> set[str]:
    """What does not answer two times in a row: a single missing answer is no outage."""
    missing = {what for what in ADDRESSES if not works(what)}
    if missing:
        time.sleep(20)
    return {what for what in missing if not works(what)}


def note(history: dict, missing: set[str], now: str) -> bool:
    """Opens and closes outages. Says whether anything changed."""
    running = {outage["what"]: outage for outage in history["outages"] if "to" not in outage}
    for what in missing - running.keys():
        history["outages"].insert(0, {"what": what, "from": now})
    for what in running.keys() - missing:
        running[what]["to"] = now
    return missing != running.keys()


def publish(message: str) -> None:
    git = ["git", "-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com"]
    subprocess.run([*git, "commit", "-q", "-m", message, "--", str(HISTORY)], check=True)
    subprocess.run([*git, "pull", "-q", "--rebase"], check=True)
    subprocess.run([*git, "push", "-q"], check=True)


def main() -> None:
    history = json.loads(HISTORY.read_text())
    end = time.monotonic() + STAY
    while True:
        missing, now = down(), datetime.now(UTC).isoformat(timespec="seconds")
        # GitHub stops the schedule of a repository after 60 quiet days, so it writes something at least once a week.
        quiet = (datetime.fromisoformat(now) - datetime.fromisoformat(history["written"])).days >= 7
        if note(history, missing, now) or quiet:
            history["written"] = now
            HISTORY.write_text(json.dumps(history, indent=1) + "\n")
            publish(f"Does not answer: {', '.join(sorted(missing))}" if missing else "Everything works")
        if not missing or time.monotonic() > end:
            return
        time.sleep(30)


if __name__ == "__main__":
    main()
