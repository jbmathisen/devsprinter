# Demo script (about 10 minutes)

**The message in one sentence:** your agent's own plan becomes the team's sprint board. Nobody reports anything, two agents do not start the same task without knowing about each other, and starting work is one click.

Run it against a test repo of your own, never against a team's real repo without its owner's yes.

## Preparation (15 minutes before)
1. A test repo with a few issues. Label two or three of them `ready`. Turn on the board workflow (see [Set up by hand](reference.md#set-up-by-hand)).
2. Two folders, one per "worker", both cloned from the test repo:
   ```bash
   git clone https://github.com/<you>/<test-repo> demo-a
   git clone https://github.com/<you>/<test-repo> demo-b
   ```
3. Install the plugin once on the computer, and restart Claude Code:
   ```bash
   claude plugin marketplace add jbmathisen/devsprinter
   claude plugin install devsprinter@devsprinter
   ```
4. Make sure no old claims remain: every demo issue should have no assignee, and the Sprint board should show them as free (**Actions** → **Devsprinter board** → **Run workflow** if it has not caught up).
5. Open the Sprint board issue in the browser, plus the **Actions** tab.
6. Open a Claude Code session in `demo-b`.

## The demo
| # | You do | The audience sees | Say |
|---|---|---|---|
| 1 | In `demo-a`: `/devsprinter:dashboard`, open the link | My work is empty, the ready issues have Start | "This is the board. Nobody filled it in, and nobody will." |
| 2 | Press **Start** on issue A | The issue is claimed, a worktree is made, a terminal with Claude opens on the task | "Taking a task is a deliberate click. Everything after this is automatic." |
| 3 | In that terminal: let Claude plan and work ("make a plan with eight steps and tick them off") | After a short while the comment on the issue reads `25 %`, then `50 %` | "This is the agent's own task list. A hook sends it, but only at milestones. No noise per step." |
| 4 | In `demo-b`: "Can you fix #A?" (while A is still working) | B answers that #A is taken, by whom and how far, and asks what you want | **The key point:** "B knew before it started. That is the duplicate work we avoid." |
| 5 | In `demo-b`: `/devsprinter:claim A` | Refused | "Even a direct attempt is stopped, unless you explicitly use `--force`." |
| 6 | Refresh the dashboard (or wait 30 s) | A appears under My work with its milestone bar; events show "reached 25 %" | |
| 7 | Show the Sprint board issue | The same state, kept by a GitHub Action | "The board updates itself. Optional: the same events go to Discord or Slack." |
| 8 | Press **Release** on A | A is free again; the worktree with the work is kept | "Old claims turn stale after the team's stale time (Setup), so the board does not lie tomorrow." |

When both sessions run under the same GitHub account, B says "another session of yours". With two people it says "@erik" instead.

## If something goes wrong
- **A finishes too fast:** ask for a longer plan ("eight steps") so it is still working when B asks.
- **The comment is slow:** a 30 s debounce is deliberate, and only milestones are sent. Show `~/.devsprinter/events.jsonl` meanwhile.
- **The board does not update:** **Actions** → **Run workflow**. Or show `/devsprinter:board`, which reads directly.
- **Start shows a command instead of opening a terminal:** `claude` was not found on PATH, or `--launch none` was used. Run the command shown.
- **B says nothing about A:** check that the plugin is active in B (`claude plugin list`) and that A's comment is on the issue.

## Questions to ask the team afterwards
- What do your orchestrators run on (Claude Code CLI, Agent SDK, something else)? That decides how much of the work the board covers.
- Are comments on issues and a pinned board issue fine in your repo, as opt-in?
- Would anyone pilot it for a week? Measures: the share of PRs with a claim before the first commit (goal ≥ 80 %), and the number of collisions before and after.
