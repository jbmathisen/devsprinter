# Test checklist

The unit tests fake GitHub and never start Claude Code. This list covers what only a real run can show. Use your own test repo, never someone else's without the owner's yes.

Tick each item and note the operating system you ran it on.

## 1. Install (each new machine)
- [ ] `python3 --version` or `python --version` says **3.9 or newer**. The `python3` that ships with macOS is new enough.
- [ ] `gh auth status` shows you are logged in.
- [ ] `claude plugin marketplace add jbmathisen/devsprinter`
- [ ] `claude plugin install devsprinter@devsprinter`, then restart Claude Code.
- [ ] In a clone of the test repo, start a session and make a short plan. `~/.devsprinter/events.jsonl` now exists.
- [ ] If you use the Claude desktop app on a Mac, repeat the check there. Apps opened from the Dock can have a shorter PATH than your terminal, so they may not find Homebrew's Python.

## 2. Basic flow
- [ ] `/devsprinter:claim N` on a free issue makes you the assignee.
- [ ] Ask Claude for a plan with eight steps and let it tick them off. The issue comment changes at 25 % and 50 %, not on every step.
- [ ] `/devsprinter:claim --release` removes the assignee and the comment.

## 3. Dashboard
- [ ] `/devsprinter:dashboard` gives a link that opens the board.
- [ ] Press **Start** on an issue labelled `ready`. A terminal opens with Claude Code in a new worktree. On macOS, allow Terminal control the first time.
- [ ] The task appears under *My work* with its milestone bar and time.
- [ ] **Release** frees the task and keeps the worktree.

## 4. Setup page
- [ ] The health check matches reality.
- [ ] **Create label** creates the `ready` label.
- [ ] **Save my settings** survives a page reload.
- [ ] **Save to repo** commits `.github/devsprinter.json`, and the board footer shows the new times.

## 5. Two people (two GitHub accounts)
- [ ] Person A claims an issue. Person B says "fix #N" in a session: B's agent says who has it and how far they are, and asks before starting.
- [ ] `/devsprinter:claim N` as B is refused.
- [ ] Both see the same state on the dashboard.

## 6. Time and stale
- [ ] A task that runs for over an hour stays **active**.
- [ ] With the *Short tasks* preset, close a session mid-task: it turns quiet after 10 minutes and stale after 1 hour.
- [ ] A finished task shows "Done in …", and Setup reports its duration.

## 7. Board and views
- [ ] The board workflow creates and pins the *Sprint board* issue, and updates it when someone claims or finishes a task.
- [ ] Optional: a real Discord or Slack webhook, stored as a repo secret, receives claimed, milestone and done events.

## 8. The project leader's safety
- [ ] In a Devsprinter repo, ask Claude to run `gh pr merge N` on a test PR. Claude Code asks you first, with the guard's reason, in every permission mode you use. Answer no.
- [ ] A PR from a fork (second account) with hidden text or a workflow change gets, after a comment or **Run workflow**, a red `Devsprinter PR check` and a comment that names the commit. A new push has no status until the next run.
- [ ] `deliver N --pr` with a change in `.github/` is refused and pushes nothing.
- [ ] `main` is protected: a pull request and one approval are required, also for administrators.

## 9. Fresh eyes
- [ ] Someone who has not seen the project installs it by following only the README.
