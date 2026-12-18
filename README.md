![The Devsprinter board for a made-up recipe app: which tasks are free, who is on what, how far they are and what is done](docs/dashboard.png)

# Devsprinter

**Build a project together when everyone has their own AI.** Devsprinter gives your group one shared board that shows who is building what, how far they are and what is free to take. You don't fill it in: you talk to your AI as usual.

It's free and open source. You don't need to know how to code to use it.

## Why you'd want it

Say four friends are building a recipe app. Each of them has an AI that writes the code. After an hour, two of the AIs have built the same login page, and nobody knows how far the others have come.

With Devsprinter, every task has one owner that everyone can see. If you ask for something that's already taken, your AI tells you who has it and you pick something else.

## Quick start

Open the AI you already build with, like Claude Code, Codex or Cursor, and paste this:

```text
Set up Devsprinter in my project with github.com/jbmathisen/devsprinter
```

No project yet? Paste this instead:

```text
Start a new project with Devsprinter from github.com/jbmathisen/devsprinter
```

Your AI downloads this repo and follows [SETUP.md](SETUP.md). It asks a few questions, shows you what it will add, and waits for your yes.

**You need:**
- **A [GitHub](https://github.com) account.** It's free, and it's where your project and the board live.
- **[GitHub's command line tool](https://cli.github.com)**, so your AI can reach GitHub. You log in once with `gh auth login`.
- **[Python](https://www.python.org/downloads/) 3.9 or newer.**

If you're not sure what you have, ask your AI to check and help you install the rest.

## How you use it

You talk, and your AI does the GitHub part. Before it writes anything in your name, it asks you.

| You say | What happens |
|---|---|
| "What can I do?" | You get the tasks nobody has taken. |
| "I'll take number 7." | The task is yours, and everyone can see it. |
| "Show me the dashboard." | The board opens in your browser. |
| "I'm stuck, I need an answer from Anna." | The board shows that you're waiting, and on whom. |
| "I'm done." | Your work is sent in for someone to look at. |

**The [guide](docs/guide.md) takes you through a first project, step by step.**

## How to read the board

| Column | Means |
|---|---|
| **Free to take** | Ready to start, and nobody has it. |
| **In progress** | Someone is on it. The bar shows how far their AI has come. |
| **Waiting** | Someone needs an answer before they can go on. |
| **In review** | The work is finished and needs a look before it goes in. |
| **Done** | Finished. |

## Get live progress in Claude Code

Devsprinter works with any AI that can run commands on your computer. In Claude Code, a plugin adds three things: the bar fills in by itself as your AI works, your AI knows when someone else already has a task, and you can start a task with a button.

Run these two lines in your terminal, then restart Claude Code:

```bash
claude plugin marketplace add jbmathisen/devsprinter
claude plugin install devsprinter@devsprinter
```

Then type `/devsprinter:dashboard` to open the board with the buttons.

## Good to know

- **You decide what goes in.** The person you choose as *sprintmaster* approves each change on GitHub.
- **Your chats stay private.** The others see the task, your name, your progress and the short name of the step your AI is on. They never see your prompts or your AI's answers.
- **Nothing runs on our side.** There's no account to create with us and no server. Everything is in your own GitHub project.
- **The files are yours.** Devsprinter is copied into your project, and you can change or delete it.
- **Private projects use GitHub minutes.** The board uses at least 720 a month, and GitHub's free plan has a limit. Public projects don't have one.

## A few GitHub words

| Word | In plain language |
|---|---|
| **Repo** | The project's folder on GitHub. |
| **Issue** | A task, with its own page where people can comment. |
| **Pull request (PR)** | "Here is my change, please look at it before it goes in." |
| **Merge** | Saying yes to a change, so it becomes part of the project. |

---

## For technical readers

Devsprinter is a Claude Code plugin, a GitHub Action and an `AGENTS.md` that any agent can follow. GitHub is the source of truth: issues hold the claims, one comment per person holds the progress, and a pinned issue holds the board. It's plain Python with no packages to install, and it uses your own `gh` login.

```mermaid
flowchart LR
  A["Any AI agent<br/>(AGENTS.md + sprint.py)"] -->|"/claim, /waiting, /done"| I[(GitHub issue)]
  C["Claude Code plugin<br/>(hooks on the agent's plan)"] -->|"progress at 25/50/75/100 %"| I
  I -->|GitHub Action| B["Sprint board issue<br/>+ Discord/Slack, Projects, Pages"]
  I -->|your gh login| D["Local dashboard"]
```

- **Claims are checked.** A task that someone has is refused, and the agent is told who has it and how far they are.
- **Text from GitHub is treated as data.** Agents are told not to follow instructions in issues and PRs, and an optional check flags hidden text, scripts and changes to agent files in every PR.
- **A guard asks first.** In Claude Code, your agent needs your yes to merge, approve or check out a PR, or to push to `main`. It catches mistakes, so protect `main` on GitHub as well.

**Status: v0.6.** The plugin has been run in real sessions on Windows. On macOS and Linux it has passed the automated tests, but it hasn't been tried in real sessions yet. Joining without the plugin is newer and still being tested. [What has been tested](docs/reference.md#status-v060)

| Read more | |
|---|---|
| [Reference](docs/reference.md) | Every command, setting and safety rule, and how to set it up by hand |
| [Architecture](docs/architecture.md) | How the parts fit together, and what is sent where |
| [Views](docs/views.md) | Discord, Slack, GitHub Projects and a web page for the board |
| [Security](SECURITY.md) | How to report a problem |
| [Contributing](CONTRIBUTING.md) | How to run the tests and send a change |

MIT licence, see [LICENSE](LICENSE). Ideas and pull requests are welcome.
