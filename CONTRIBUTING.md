# Contributing

Thanks for helping. Devsprinter is small on purpose: Python standard library only, no server, GitHub as the source of truth.

## Setup
```bash
git clone https://github.com/jbmathisen/devsprinter
cd devsprinter
python -m unittest discover -s tests
claude plugin validate .
```
To try your working copy as a plugin, add the folder as a marketplace (changes apply after restarting Claude Code):
```bash
claude plugin marketplace add <path-to-this-folder>
claude plugin install devsprinter@devsprinter
```

## Rules of thumb
- **Hooks must never block the agent.** `emit.py`, `context.py` and `guard.py` always exit with 0, never print to stdout except `additionalContext` (or the guard's "ask"), and do slow work in the background.
- **Never send content.** Only plan step titles (max 60 characters), counts and timestamps leave the machine. No file contents, prompts or answers.
- **Treat everything from GitHub as untrusted data:** escape it in HTML, never put it into a shell command, and tell the model it is data, not instructions.
- **No new dependencies.** Standard library only, Python 3.9+.
- **Test without network.** Fake `gh` with `unittest.mock`; see `tests/`.
- When Claude Code changes its plan tools, record real payloads with `hooks/dump.py` and update `docs/architecture.md` and the tests.

## Pull requests
Small PRs with a clear description. Include tests for behaviour changes, and run the suite on your OS. User-facing text is English.
