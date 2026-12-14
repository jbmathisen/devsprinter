"""Copy Devsprinter into a project, or update the copy that is there.

    python add_to_project.py ../my-project            show what would change
    python add_to_project.py ../my-project --write    do it
    ... --write --pr-check --sprintmaster anna        with the PR check, and who approves work

The project must be a git repo on this computer. Devsprinter's own files are replaced by this
version. The project's settings, AGENTS.md and CLAUDE.md are made when missing and never changed.
Nothing is committed or sent. SETUP.md has the whole setup, written for an AI to follow.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "devsprinter"))
import config  # noqa: E402

BOARD = ".github/workflows/devsprinter-board.yml"
PR_CHECK = ".github/workflows/devsprinter-prcheck.yml"


def lf(data: bytes) -> bytes:
    """Line endings as git stores them, so an update on Windows doesn't change every line."""
    return data.replace(b"\r\n", b"\n")


def plan(target: Path, pr_check: bool, masters: list[str]) -> dict[str, bytes]:
    """{path in the project: new content} for every file that is missing or different."""
    ours = [f"devsprinter/{p.name}" for p in sorted((HERE / "devsprinter").glob("*.py"))] + [BOARD]
    if pr_check or (target / PR_CHECK).exists():
        ours.append(PR_CHECK)
    files = {name: lf((HERE / name).read_bytes()) for name in ours}
    agents = lf((HERE / "docs" / "AGENTS.template.md").read_bytes()).decode("utf-8")
    once = {config.TEAM_FILE: config.team_text(config.clean_team({"sprintmasters": masters})),
            "AGENTS.md": re.sub(r"<!-- Devsprinter template.*?-->\n\n", "", agents, flags=re.S),
            "CLAUDE.md": "Read AGENTS.md first.\n"}
    files.update({name: text.encode("utf-8") for name, text in once.items() if not (target / name).exists()})
    ignore = target / ".gitignore"
    old = ignore.read_bytes() if ignore.exists() else b""
    if b"__pycache__" not in old:
        files[".gitignore"] = old + (b"" if not old or old.endswith(b"\n") else b"\n") + b"__pycache__/\n"
    return {name: data for name, data in files.items()
            if not (target / name).exists() or lf((target / name).read_bytes()) != lf(data)}


def git(target: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(target), *args], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.decode("utf-8", errors="replace").strip() if out.returncode == 0 else None


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("project", type=Path, help="the project's folder")
    ap.add_argument("--write", action="store_true", help="write the files (without it: only show them)")
    ap.add_argument("--pr-check", action="store_true", help="also the PR check, for projects strangers can join")
    ap.add_argument("--sprintmaster", action="append", default=[], metavar="LOGIN",
                    help="who approves work, at most two (default: the repo owner)")
    args = ap.parse_args()
    top = git(args.project, "rev-parse", "--show-toplevel")
    if not top:
        print(f"{args.project} is not a git repo. Run `git init` in it first.", file=sys.stderr)
        return 1
    target = Path(top).resolve()
    if target == HERE:
        print("That is Devsprinter itself. Give the folder of your own project.", file=sys.stderr)
        return 1
    files = plan(target, args.pr_check, args.sprintmaster)
    if not files:
        print(f"{target} already has this version.")
        return 0
    unsaved = git(target, "status", "--porcelain", "--", *files)
    if unsaved is None or unsaved:
        print("Nothing was written. These files have changes that are not committed, commit them first:\n"
              f"{unsaved or '(git did not answer)'}", file=sys.stderr)
        return 1
    for name, data in files.items():
        path = target / name
        print(f"{'change' if path.exists() else 'new   '}  {name}")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    print(f"\n{len(files)} files written in {target}. Nothing is committed." if args.write else
          f"\n{len(files)} files for {target}. Nothing is written yet: add --write.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
