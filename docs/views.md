# Views for leads and repo owners

The base is always the **Sprint board**, the pinned issue that the GitHub Action keeps current. On top of it are four views. The interactive dashboard needs no setup; the other three can be turned on one at a time. They all read the same state and events, so they never disagree.

| View | Suits someone who wants to … | Needs |
|---|---|---|
| **Interactive dashboard** | see everything and press Start on a free task | `/devsprinter:dashboard` (local, nothing to set up) |
| **1. Feed to Discord/Slack** | get a line when something happens, and scroll back | a webhook in a channel |
| **2. GitHub Projects** | have a table or kanban in GitHub, filtered by person and label | a Projects board and a token |
| **3. Static dashboard** | have a live page on a screen or a phone | GitHub Pages (or a local file) |

Events (each board run compares the state with the previous run):

| Type | Means | In the feed by default |
|---|---|---|
| `claimed` | someone took an issue (claim or assignee) | yes |
| `started` | the first plan signal after the claim | no |
| `milestone` | the plan crossed 25, 50 or 75 % | yes |
| `replanned` | the agent replanned (plan v2 …) | no |
| `done` | all steps done | yes |
| `stale` | no activity for the team's stale time (default 4 h) | yes |
| `back` | active again after stale | no |
| `released` | the claim was released | yes |
| `closed` | the issue was closed | yes |

The feed only sends the issue number, the issue title, the account, the milestone and the plan (e.g. `v1 · 4/8`). The agent's step titles ("Now: …") never go to Discord or Slack. They are only visible in GitHub (board, Projects and dashboards).

---

## Interactive dashboard

Run `/devsprinter:dashboard` in a Claude Code session in the repo (or `python devsprinter/serve.py` in a clone). Open the link it prints: it contains a secret token.

- **My work:** your claimed tasks with their milestone, and **Release**.
- **Team:** everyone else's tasks.
- **Free:** open issues nobody has. Issues with the label `ready` get a **Start** button.

**Start** checks GitHub that the issue is still free, creates a git worktree `<clone>-worktrees/<n>-<slug>` on branch `<n>-<slug>`, claims the issue there and opens a terminal with Claude Code, told to work on that issue. Your progress then appears on the board at each milestone.

Options: `--ready-label <label>` (or `""` to allow any free issue, fine for private repos), `--launch none` (only show the command, e.g. if you use the Claude desktop app), `--worktrees <folder>`, `--port <n>`.

## View 1: feed to Discord or Slack

**Discord**
1. Open the channel. Click the cog (Edit channel), then **Integrations** → **Webhooks** → **New webhook**.
2. Name it Devsprinter and click **Copy webhook URL**.
3. In the repo on GitHub: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
   - Name: `DEVSPRINTER_DISCORD_WEBHOOK`
   - Secret: paste the URL.

**Slack**
1. Go to <https://api.slack.com/apps>, click **Create New App** → **From scratch**, and pick the workspace.
2. Choose **Incoming Webhooks**, turn it on and click **Add New Webhook to Workspace**. Pick a channel.
3. Copy the URL and add it as the secret `DEVSPRINTER_SLACK_WEBHOOK` in the same way.

Both can be on at once. Never paste a webhook URL into a chat, a file or an issue: whoever has it can post in the channel.

**Optional:** for other event types, create a *variable* (the **Variables** tab, not Secrets) `DEVSPRINTER_FEED_EVENTS`, e.g. `claimed,started,milestone,done,stale,released,closed,replanned`.

**Test:** **Actions** → **Devsprinter board** → **Run workflow**. The first run only saves the state. Events come from the next change, e.g. when someone claims a task.

## View 2: GitHub Projects

1. Create a project: your profile (or the organisation) → **Projects** → **New project** → **Table**. The number in the address (`…/projects/3`) is the project number.
2. Create a token: **Settings** (your account) → **Developer settings** → **Personal access tokens** → **Tokens (classic)** → **Generate new token (classic)**. Tick `repo` and `project`. Copy the token.
   - Fine-grained tokens work for organisation projects, but not for projects owned by a personal account.
3. In the repo: **Settings** → **Secrets and variables** → **Actions**:
   - Secret `DEVSPRINTER_PROJECT_TOKEN` = the token.
   - Variable `DEVSPRINTER_PROJECT` = `owner/number`, e.g. `octocat/3`.
4. Run the Action. The fields **Devsprinter**, **Who**, **Plan**, **Now** and **Last active** are created the first time, and all open issues are added.
5. Tip: choose the **Board** layout and group by the **Devsprinter** field to get a kanban with active, quiet, assigned, stale, done and free.

Locally (without the Action): run `gh auth refresh -s project` once, then
`python devsprinter/board.py --repo owner/repo --dry-run --state-out state.json` and
`python devsprinter/projects.py state.json --project owner/number --dry-run` (drop `--dry-run` to write).

## View 3: static dashboard

One HTML file without external dependencies: a card per task with plan and milestone bar, the free tasks and the last 50 events. It reloads itself every minute and works in dark mode and on phones.

**Locally:** `/devsprinter:board --html`, or
`python devsprinter/board.py --repo owner/repo --dry-run --html dashboard.html`.

**Live on GitHub Pages:**
1. In the repo: **Settings** → **Pages** → under *Build and deployment*, choose **Source: GitHub Actions**.
2. **Settings** → **Secrets and variables** → **Actions** → **Variables** → variable `DEVSPRINTER_PAGES` = `true`.
3. Run the Action. The address shows in the run and under **Settings** → **Pages**.

Note:
- Pages for **private** repos needs GitHub Pro, Team or Enterprise.
- A Pages site is **public** even when the repo is private (except on Enterprise). Only turn it on if issue titles, accounts and step titles may be seen by anyone with the address.
- The page updates when the Action runs (on changes and hourly), not in real time. For a live view, use the interactive dashboard.

---

## Secrets and variables

| Name | Type | View | Example |
|---|---|---|---|
| `DEVSPRINTER_DISCORD_WEBHOOK` | secret | 1 | `https://discord.com/api/webhooks/…` |
| `DEVSPRINTER_SLACK_WEBHOOK` | secret | 1 | `https://hooks.slack.com/services/…` |
| `DEVSPRINTER_FEED_EVENTS` | variable | 1 | `claimed,milestone,done,stale,released,closed` |
| `DEVSPRINTER_PROJECT_TOKEN` | secret | 2 | classic PAT with `repo` and `project` |
| `DEVSPRINTER_PROJECT` | variable | 2 | `octocat/3` |
| `DEVSPRINTER_PAGES` | variable | 3 | `true` |

None of them is needed for the board itself. A view whose settings are missing is skipped without error.
