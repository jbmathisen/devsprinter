"""Debug tool: log each hook's stdin JSON as one line, to see what a hook really receives.

Writes to scratch/hook-dump.jsonl next to this repo (or $DEVSPRINTER_DUMP). Point a hook at it
in a test folder's .claude/settings.json when Claude Code changes its plan tools.
Does nothing else and always exits with 0, so the agent is never blocked.
"""
import datetime
import json
import os
import sys
from pathlib import Path

DEFAULT_DUMP = Path(__file__).resolve().parent.parent / "scratch" / "hook-dump.jsonl"


def main() -> None:
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    try:
        payload = json.loads(raw)
    except ValueError:
        payload = {"_unparsed": raw}
    record = {
        "_received": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "_argv": sys.argv[1:],
        "payload": payload,
    }
    dump = Path(os.environ.get("DEVSPRINTER_DUMP", DEFAULT_DUMP))
    dump.parent.mkdir(parents=True, exist_ok=True)
    with dump.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
