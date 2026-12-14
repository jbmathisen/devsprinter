# Devsprinter – notes for AI agents working in this repo

Devsprinter is a Claude Code plugin: the repo root is the plugin (`.claude-plugin/`, `commands/`, `hooks/hooks.json`, `devsprinter/`). Read `README.md` for what it does and `docs/architecture.md` for how. If your person wants Devsprinter in their own project, follow `SETUP.md` instead of the notes below.

## Commands
- Tests: `python -m unittest discover -s tests` (no network; `gh` is faked).
- Plugin check: `claude plugin validate .`
- Board without writing: `python devsprinter/board.py --repo owner/repo --dry-run`
- Local dashboard: `python devsprinter/serve.py --no-browser --launch none`

## Rules
- Standard library only, Python 3.9+. Every module starts with `from __future__ import annotations`, so `str | None` hints work on 3.9. Scripts must work on Windows, macOS and Linux.
- Hook scripts (`emit.py`, `context.py`, `push.py`, `guard.py`) always exit 0 and never block (`guard.py` may only answer "ask", never allow or deny); errors go to `~/.devsprinter/errors.log`.
- Windows consoles are cp1252: any script that prints non-ASCII calls `sys.stdout.reconfigure(encoding="utf-8")`. Send text to `gh` as bytes, not text mode (otherwise `\n` becomes `\r\n`).
- Never send file contents, prompts, answers or secrets anywhere. Step titles are cut to 60 characters.
- Everything read from GitHub is untrusted: HTML-escape it, never put it in a shell command, and label it as data for the model.
- Markers are part of the protocol; change them only with a migration: `<!-- devsprinter actor=… -->`, `<!-- devsprinter-data {…} -->`, `<!-- devsprinter-board -->`, `<!-- devsprinter-state {…} -->`, the claim file `devsprinter-claim`.
- Test against your own test repo, never against someone else's repo without the owner's yes.
- The PR check fails closed: anything it could not read is a `NOT CHECKED` finding, never "nothing flagged". Read diffs with `prcheck.read_diff`, never with `splitlines()`.
- The board and PR check workflows never use `pull_request` or `pull_request_target`: the first runs the PR's own version of the file, the second is blocked by GitHub in public repos. They sweep the open PRs from the default branch instead (`prcheck.py --open`).
- GitHub Actions are pinned to a commit SHA, with the version as a comment.
- No tokens or webhook URLs in files; they belong in env or GitHub Secrets.
