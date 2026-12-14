# Architecture

Devsprinter adds *state and progress* on top of GitHub without replacing anything in it. Issues and assignees stay the source of truth for who owns what. Devsprinter adds one comment per person per issue, one pinned board issue, and some local files.

## Design principles
1. **GitHub is the source of truth.** No separate database that drifts away from the repo.
2. **The signal comes from the tool, not the agent's memory.** Hooks on the plan tool are deterministic; a rule like "remember to report" in CLAUDE.md gets forgotten.
3. **Claiming is deliberate, progress is automatic.** Taking a task is visible and binding, so a person does it (`/devsprinter:claim`, or Start in the dashboard). Everything after that is sent by hooks, and only for claimed sessions. Exploratory sessions leak nothing.
4. **Milestones, not noise.** Others need to know *roughly* where you are. The comment changes at 25/50/75/100 %, on replans, pauses and finishing, and as a 15-minute heartbeat.
5. **Honest progress.** If the agent replans (5 steps become 7), the percentage may go down; it is shown as "plan v2", not hidden.
6. **Zero friction.** Someone without the plugin notices nothing. Someone with it gets the signals without changing how they work.

## Components

| File | Runs | Does |
|---|---|---|
| `devsprinter/emit.py` | hook: SessionStart, PostToolUse (plan tools), Stop, SessionEnd | Turns hook JSON into events, keeps per-session state in `~/.devsprinter/<session>.json`, logs to `events.jsonl`, starts `push.py` in the background. ~75 ms, always exit 0. |
| `devsprinter/push.py` | background, from emit | Writes **one** sticky comment per actor on the issue (PATCH in place). Only for claimed tasks, only when the milestone signature changed (or heartbeat), at most once per 30 s. |
| `devsprinter/context.py` | hook: SessionStart, UserPromptSubmit | Collision protection: reads the issue's comments for `#33` mentioned in the prompt (max 3) and adds one line of `additionalContext` if someone else has it. Silent otherwise. 60 s cache. |
| `devsprinter/claim.py` | `/devsprinter:claim` | Fresh GitHub check, then assignee + local marker `<.git dir>/devsprinter-claim` (never committed, one per worktree). Exit 3 if taken. `--release` undoes all of it. |
| `devsprinter/board.py` | GitHub Action, or `/devsprinter:board` | One GraphQL call for all open issues; writes the pinned *Sprint board* issue; diffs against the previous snapshot (hidden in the issue) to produce events. |
| `devsprinter/prcheck.py` | GitHub Action | Reads every open PR that is new or has changed (`--open`) and answers with one comment and the commit status `Devsprinter PR check`. The status holds a fingerprint of what was checked (commit, texts, base branch, settings, the check itself), so an unchanged PR is skipped. At most 20 PRs per run. |
| `devsprinter/feed.py`, `projects.py`, `dashboard.py` | GitHub Action | The optional views: Discord/Slack, GitHub Projects, static page. |
| `devsprinter/serve.py` | `/devsprinter:dashboard` | The interactive dashboard on 127.0.0.1: Start (claim + worktree + open Claude) and Release. |

## Linking a session to a task
In order of priority: the claim marker in the worktree's git folder, env `DEVSPRINTER_TASK`, a `.devsprinter` file in the working folder (`task=33`), the branch name (`33-…` or `area/33-…`). Start in the dashboard creates branch `<n>-<slug>`, so even without the marker the hooks know the task.

Actor (your GitHub handle): env `DEVSPRINTER_ACTOR`, `git config github.user`, `gh config get user` (local, no network), `git config user.name`.

## What the hooks really receive
Verified against Claude Code 2.1.x on Windows, in both the CLI and the desktop app. Use `hooks/dump.py` to check again when Claude Code changes.

- All payloads have `session_id`, `cwd`, `transcript_path` and `hook_event_name`. `Stop` also has `last_assistant_message`, which is **never** forwarded.
- **CLI:** the plan is `TaskCreate` + `TaskUpdate`, one step at a time, never the whole list.
  - `TaskCreate`: `tool_input {"subject","description"}`; the id is only in `tool_response.task.id`.
  - `TaskUpdate`: `tool_input {"taskId","status"}` with `pending|in_progress|completed|deleted`.
- **Desktop app:** `mcp__ccd_turn__update_plan`, where `tool_input` is one of
  - `{"items":[{"content","status"}…]}`: the whole list (new plan or replan),
  - `{"advance":true}`: current step done, next in progress,
  - `{"done":[2],"start":4}`: 1-based indexes.
- Headless `claude -p` has no task list unless you pass `--tools "TaskCreate,TaskUpdate,…"`.
- `SessionEnd` only fires when the session is closed, so "last active" relies on `Stop` (heartbeat).
- `SessionStart` and `UserPromptSubmit` may print `{"hookSpecificOutput":{"hookEventName":…,"additionalContext":"…"}}`, and the text reaches the model. That is what collision protection uses.
- **No client sends the whole plan every time**, which is why emit keeps state per session.

## Event schema v1 (local log)
```json
{"v":1,"ts":"2026-11-17T09:10:00Z","actor":"anna","agent":"claude-code",
 "session":"<id>","repo":"owner/repo","task":"#33","feature":null,
 "type":"started|plan|step|heartbeat|paused|done",
 "plan_rev":2,"steps":[{"n":1,"title":"Read input","status":"done"}],
 "progress":{"done":4,"total":7},"milestone":50,"current":"Verify against test data"}
```
Step titles are cut to 60 characters. Never file contents, customer data or secrets.

## The comment on the issue
```
<!-- devsprinter actor=anna -->
<!-- devsprinter-data {"session":"…","plan_rev":2,"done":4,"total":7,"milestone":50,"current":"…","ts":"…","type":"step","since":"…"} -->
**@anna is on #33** · plan v2 · 50 % (4/7 steps) · now: *Verify against test data*
<details><summary>Plan</summary> … checklist … </details>
```
The data line is what other tools read. `<` and `>` in it are escaped, so a step title cannot end the HTML comment. Readers only trust it when the comment's author is the account in the marker.

## Settings
`config.py` reads two files. Team settings live in the repo as `.github/devsprinter.json` (`quiet_minutes`, `stale_minutes`, `ready_label`); the board workflow reads it from its checkout, the hooks from the local clone and the dashboard from GitHub. Personal settings live in `~/.devsprinter/config.json` (`signal`, `push`, `context`, `launch`, `worktrees`). Environment variables win over both. Every value is checked and clamped; a missing or broken file gives the defaults.

`since` in the data line is when this session began on the task. The board uses it for "going for 1 h 20 min" and, for done tasks, "done in 45 min"; `done` events keep `took_s`, which the Setup page turns into a report and a suggested preset.

## Board events
Each board run compares the open issues with the previous snapshot and produces: `claimed`, `started`, `milestone` (25/50/75 crossed within the same plan version), `replanned`, `done`, `stale` (no signal for the team's stale time, default 4 h), `back`, `released` (claim gone, issue open) and `closed`. The last 100 are kept in the board issue.

## Guard
`guard.py` is a PreToolUse hook on Bash, PowerShell and MCP tools that merge or open PRs. In a repo with Devsprinter's settings or workflows it answers `permissionDecision: "ask"` when a command would merge, approve, open or check out a PR, push to `main`/`master` or force a push. It never answers allow or deny. It matches the command's text, so a script or an alias gets past it: branch protection is the real lock.

## Handled commands
The board's saved state remembers command comments by id (`seen`, at most 300) and the time of the newest one (`newest`). When the list is full it is emptied and `floor` is set to that time: commands written up to then are never carried out again.

## Known limits
- On an issue with more than 50 comments, early `/claim` comments are no longer read, so anyone who writes that many can push a claim out of sight.
- Percentages from plans of different sizes are not comparable; the board shows the current step and last activity next to them.
- Work without an issue is local only.
- Claims are marked stale after the team's stale time but not released automatically. The board workflow runs on every change and once an hour, so a stale time under 2 h needs a shorter cron schedule; the local dashboard is always current.
- An orchestrator that does not run Claude Code hooks is invisible unless it calls `claim.py` itself.
