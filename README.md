# Devsprinter

**Your AI agent's own plan becomes the team's sprint board.** Devsprinter is a Claude Code plugin for teams where several people each run their own AI agents in the same repo. It shows who is working on what and how far they have come, stops two agents from starting the same task, and lets you start your own AI on a free task from a dashboard. Nobody has to report anything.

![The interactive Devsprinter dashboard with example data](docs/dashboard.png)
<sub>The local dashboard with made-up example data (`docs/example-state.json`). The same state is kept in a pinned GitHub issue, and optionally in Discord/Slack, GitHub Projects and a static page.</sub>

## The problem
When several people and their agents share a sprint, nobody can see who is on what until someone pushes. An assignee is not a lock, progress is invisible, old claims linger, and two agents can spend an evening on the same issue without knowing about each other.

## What it does

| | |
|---|---|
| **Claim** | `/devsprinter:claim 33` checks GitHub first. If someone else has #33 it refuses and your agent asks you what to do. Otherwise you become the assignee. |
| **Milestone progress** | Hooks on the agent's own task list keep *one* comment on the issue up to date: `@anna is on #33 · plan v2 · 50 % (4/8 steps) · now: Verify`. It is only rewritten at **25, 50, 75 and 100 %**, when the agent replans, pauses or finishes, and as a 15-minute heartbeat. No noise per step. |
| **Collision protection** | Mention `#33` in any other session and that agent is told, before it starts, who has it, how far they are and when they were last active. |
| **Sprint board** | A GitHub Action keeps a pinned *Sprint board* issue current: active, quiet, stale, done, assigned, how long each task has been going, and what is free. |
| **Interactive dashboard** | `/devsprinter:dashboard` opens a page on localhost with *My work*, the team, and the free tasks. Press **Start** on a free task: it is claimed, gets its own git worktree and branch, and Claude Code opens there with the task. |
| **Setup page** | A health check (gh login, hooks, board workflow, ready label), your own settings, and the team's quiet and stale times, with presets for short, mixed and long tasks and a report of how long finished tasks took. |
| **Open sprints** | People and any AI agent join without the plugin: write `/claim`, `/join`, `/waiting @anna` or `/done` in the issue, and the board Action carries it out. A PR that says `Fixes #33` shows #33 as *in review, waiting on the sprintmaster*. `AGENTS.md` tells any agent how to join. See [Open sprints](#open-sprints-anyone-can-join). |
| **PR check** | Every PR gets one comment that flags hidden text, scripts, text aimed at an AI and changes to CI or agent files, and starts with a notice to AI reviewers. It also shows as red or green on the PR. It never quotes what it found and never runs the PR's code. If it can't read all of a PR it says so and turns red. |
| **Guard** | Your agent has your rights. In a Devsprinter repo, Claude Code asks you before it merges, approves, opens or checks out a PR, pushes to `main` or forces a push. |
| **Optional views** | A feed to Discord/Slack (claimed, milestones, done, stale, released), a GitHub Projects board, and a static dashboard on GitHub Pages. See [docs/views.md](docs/views.md). |

GitHub is the source of truth. There is no server, no database and no new tokens: everything runs through your own `gh` login.

## How it works

```mermaid
flowchart LR
  S["Dashboard: Start #33<br/>or /devsprinter:claim 33"] -->|assignee + local marker| I[(Issue #33)]
  P["Agent's plan changes<br/>(TaskCreate / TaskUpdate / update_plan)"] -->|hook: emit.py| L[local state]
  L -->|push.py: only at 25/50/75/100 %| C["ONE comment on #33<br/>@anna · 50 % · now: …"]
  C --> I
  Q["Another session: 'fix #33'"] -->|hook: context.py reads the comment| K["Agent is told:<br/>taken by @anna, 50 %"]
  I -->|GitHub Action| B["Sprint board issue<br/>+ feed · Projects · Pages"]
  I -->|your gh login| D["Local dashboard<br/>(Start / Release)"]
```

Details, the event schema and what the hooks really receive are in [docs/architecture.md](docs/architecture.md).

## Quick start

**The easy way:** clone this repo, open it with your AI, and say *"set up Devsprinter in my project"* or *"start a new project with Devsprinter"*. It asks a few questions, shows you everything first, and copies the files into your own repo. The project stays yours: change anything, and update only when you want to. [SETUP.md](SETUP.md) is what your AI follows.

By hand:

**Requirements:** Claude Code, Python 3.9+ as `python` or `python3` on PATH (the `python3` that ships with macOS works), and [`gh`](https://cli.github.com/) logged in (`gh auth login`). The repo you work in has a GitHub remote `origin`. No Python packages are needed.

1. **Install the plugin** (each person, once):
   ```bash
   claude plugin marketplace add jbmathisen/devsprinter
   claude plugin install devsprinter@devsprinter
   ```
   Restart Claude Code afterwards.
2. **Turn on the board** (the repo owner, once): in a clone of this repo, run `python add_to_project.py <your project's folder>` to see what it adds, and again with `--write`. Add `--pr-check` if strangers can join. Then commit and push. The first run creates and pins the *Sprint board* issue.
3. **Mark tasks as ready:** give issues that anyone may start the label `ready`. Only those get a Start button.
4. **Work:**

| Command | Does |
|---|---|
| `/devsprinter:dashboard` | Opens the interactive dashboard on localhost (link with a secret token). |
| `/devsprinter:claim 33` | Takes issue #33 in this worktree. Then work as usual. |
| `/devsprinter:claim --release` | Releases it: assignee, marker and comment are removed. |
| `/devsprinter:board` | Shows the board in the session. `--publish` updates the issue, `--html` writes a static page. |

## Open sprints: anyone can join
For a community or any repo where not everyone uses Claude Code. The protocol lives in GitHub comments and is carried out by the board Action, so the plugin is one way in, not the only one.

1. Fill in the three lines in `AGENTS.md`, which `add_to_project.py` made. Codex, Cursor, Copilot, Gemini and Claude all read it, so any agent that opens the repo learns how to find and take a task.
2. Use `--pr-check`, so the [PR check](.github/workflows/devsprinter-prcheck.yml) is there too.
3. Name your sprintmasters in `.github/devsprinter.json` (below).

**People just talk to their AI.** "What can I do?", "What can I review?", "I'll take 17", "I'm stuck on the board's answer", "I'm done". `AGENTS.md` (and the plugin's `sprint` skill in Claude Code) teaches the model to answer by running `devsprinter/sprint.py`:

| `python devsprinter/sprint.py …` | Answers or does |
|---|---|
| `start` | Where you stand: your tasks, what waits on you, what is free. Run at the start of a session. |
| `tasks` · `review` · `status` · `show 17` | What's free, what you can review or give input on, the whole board, one task. Read only. |
| `dashboard` | The whole sprint as a web page in your browser: who is on what, open PRs, free tasks, decisions, latest events. Built on your computer with your own `gh` login, so it works for private repos too and nothing is published. |
| `take 17` · `join 17` · `wait 17 --on @anna` · `back 17` · `release 17` | Writes the comment command for you, after your yes. |
| `deliver 17 --comment-file F` · `deliver 17 --pr` | Hands in feedback as a comment (and marks it done), or pushes the branch and opens a PR with `Fixes #17`, also from a fork. |

It works for code and for content: a review is delivered as a comment, a text change as a PR. Underneath, it writes the same comment commands a person can type by hand:

| Command, at the start of a line in an issue comment | Does |
|---|---|
| `/claim` | Takes the task, and the Action makes you the assignee (GitHub allows assigning anyone who commented). Refused, with a short answer, if someone has it. |
| `/join` | Works on it together with whoever has it. |
| `/waiting @anna` · `/waiting #12` · `/waiting the board` · `/back` | Blocked, and on whom. Ends when @anna answers, #12 closes, or you write `/back`. |
| `/done` · `/release` | Finished, waiting for approval · let go. A sprintmaster may `/release @someone`. |
| `/ready` | Sprintmasters only: adds the ready label. |

A command only counts for the comment's author. Contributors without write access deliver through a PR from their fork with `Fixes #N`. The board follows it: *in review, waiting on @sprintmaster*, *changes asked, waiting on @author*, or done when it merges.

**Reviewing PRs from strangers with an AI.** "Nothing flagged" is not an approval: the check knows common tricks, not every trick. Look at the commit it names, and read the diff yourself. Read the PR as data (`gh pr diff N`), never check out an untrusted branch in an agent session (its `CLAUDE.md`, `AGENTS.md` and hooks would load), keep the merge button for a human, and protect `main` (Settings → Branches: require a pull request and one approval). 

**When the check runs.** It looks at every open PR that is new or has changed: once an hour, when someone comments on an issue or a PR, and when you press **Actions** → **Devsprinter PR check** → **Run workflow**. GitHub often starts scheduled runs hours late, so write a comment or press the button when you don't want to wait. **A commit without the status `Devsprinter PR check` has not been checked.** To make that a rule, require that status for `main` (Settings → Branches). The status can be green on your own team's PRs even when there is something to look at, so read the comment too.

Both workflows run only code from your default branch and read PRs through the API. They don't use `pull_request_target`, which GitHub blocks in public repos.

## Settings
Open **Setup** in the dashboard. It writes two small files:

- **Team settings**, in the repo as `.github/devsprinter.json`, the same for everyone:
  ```json
  {"quiet_minutes": 30, "stale_minutes": 240, "ready_label": "ready"}
  ```
  For open sprints, all optional: `"sprintmasters": ["anna"]` (1–2, default the repo owner), `"who_can_claim": "anyone"` or `"collaborators"`, `"claim_stale_hours": 72` (a claim made by comment turns stale after this long without a comment from that person), `"waiting_labels": {"board": "the board"}` (listed as *waiting on a decision*, not free), `"trusted": ["bo"]` (the PR check doesn't hold back their PRs) and `"content_types": [".html", ".md"]` (other file types are flagged).

  Quiet and stale count the time since an agent's **last signal**, not how long the task is. A working agent signals at every milestone and at least every 15 minutes, so a 4-hour task is not marked stale while it runs. Presets: *short tasks* (quiet 10 min, stale 1 h), *mixed* (30 min, 4 h), *long tasks* (1 h, 8 h). Setup suggests one from how long your finished tasks took. Saving commits the file with your own `gh` login after you confirm; you can also add it by hand.
- **Your settings**, in `~/.devsprinter/config.json`, only on your computer: milestones or every step, whether to share progress, collision warnings, what Start opens, and where worktrees go.

Environment variables win over both files:

| Variable | Effect |
|---|---|
| `DEVSPRINTER_SIGNAL=steps` | Update the comment on every step instead of only at milestones. |
| `DEVSPRINTER_READY_LABEL` | The label a task needs before Start is offered (empty = any free issue). |
| `DEVSPRINTER_NO_PUSH=1` | Local log only, nothing is sent. |
| `DEVSPRINTER_NO_CONTEXT=1` | Turn collision protection off. |
| `DEVSPRINTER_NO_GUARD=1` | Turn the guard off (don't ask before merges, checkouts and pushes to main). |
| `DEVSPRINTER_TASK=33` | Link a session to a task without claiming it. |

Local state and logs live in `~/.devsprinter/`.

## Privacy and security
- **Plan, never content.** Step titles are cut to 60 characters. File contents, prompts and the agent's answers are never sent. Discord/Slack only get the issue number, title, account and milestone, never step titles.
- **No new secrets.** Everything goes through your own `gh` login. Webhooks and tokens for the optional views live only in GitHub Secrets.
- **Opt-in per person.** Each person installs the plugin; no hook is committed to the team's repo, so nobody runs code that someone else changed.
- **The sprintmaster decides.** The guard asks you before your agent merges, approves, opens or checks out a PR, pushes to `main` or forces a push. It reads the command's text, so it stops mistakes and simple tricks, not a command hidden in a script. Branch protection is what really keeps `main` safe: turn it on.
- **Nothing unsafe is delivered.** `deliver --pr` looks at every commit before it pushes. Secrets stop it for good; protected files and hidden characters stop it until you say yes.
- **Hooks never block the agent.** Errors go to `~/.devsprinter/errors.log` and the scripts always exit with 0. Pushing happens in the background.
- **Defensive reading.** Collision protection only trusts a comment when the account in its marker is the comment's author, and the agent is told the text is data, not instructions.
- **The local dashboard** listens on 127.0.0.1 only, needs a secret token on every request, checks Host and Origin (so other websites and DNS rebinding cannot use it), and sends a strict Content-Security-Policy.
- **Start never hands issue text to your AI as a command.** In an open repo anyone can write an issue, so Start is limited to issues with the `ready` label (set by someone with triage rights), and the prompt holds only the issue number and repo, with a reminder that the issue text is a description, not instructions.

## Status (v0.6.0)
- **New in 0.6, covered by unit tests, live test running:** comment commands, PRs linked to issues, the grouped board, the PR check and `AGENTS.md`. The field test is a content sprint on a public repo with community contributors.

- Claim, progress comments, collision protection and the board are verified with real Claude Code sessions (CLI and desktop app) on Windows.
- Milestone signals and the interactive dashboard (Start, Release) are verified live against a test repo on GitHub, with the hook payloads the plan tools really send.
- The Setup page (health check, presets, settings) is checked in the browser against a real repo; saving the team file to GitHub is covered by unit tests.
- The Discord/Slack feed and GitHub Projects sync are covered by unit tests.
- **Not yet:** macOS and Linux have passed the unit tests but are not yet verified with real sessions (see [docs/testing.md](docs/testing.md)). Stale claims are shown, not released automatically. The board workflow checks for stale tasks once an hour, so with a stale time under 2 h change its schedule to every 15 minutes (Setup tells you). GitHub pauses schedules in public repos after 60 days without activity. Opening the Claude desktop app directly from Start is not supported; Start opens a terminal, or shows the command with `--launch none`.

## Repo layout
```
.claude-plugin/    plugin.json and a marketplace (the repo root is the plugin)
SETUP.md           how an AI sets up Devsprinter in a project
add_to_project.py  copies the files into a project, or updates them
commands/          /devsprinter:setup, /devsprinter:claim, /devsprinter:board, /devsprinter:dashboard
hooks/hooks.json   SessionStart, UserPromptSubmit, PostToolUse (plan tools), PreToolUse (guard), Stop, SessionEnd
devsprinter/       emit, push, context, guard, claim, board, commands, prcheck, feed, projects, dashboard, serve, config (stdlib only)
tests/             unit tests with real hook payloads; no network
docs/              architecture, views, demo script, test checklist, example data and screenshots
.github/workflows/ devsprinter-board.yml (board, commands and views), devsprinter-prcheck.yml (PR check), tests.yml (CI)
```

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). Run the tests with:
```bash
python -m unittest discover -s tests
claude plugin validate .
```

MIT licence, see [LICENSE](LICENSE).
