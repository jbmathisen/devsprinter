# Your first project with Devsprinter

This guide follows four friends, Anna, Jonas, Maja and Erik, who build a recipe app together. Each of them has their own AI. You can do the same with any project: a website, a game, a report.

Words like *repo* and *pull request* are explained [in the README](../README.md#a-few-github-words).

## 1. One person sets it up

Anna opens her AI and pastes:

```text
Start a new project with Devsprinter from github.com/jbmathisen/devsprinter
```

Her AI asks what the project is, who approves changes, which language to use, and if people outside the group can join. It shows her the files it wants to add. When she says yes, it puts the project on GitHub and starts the board.

Anna approves the changes in this project, so she is the **sprintmaster**.

**Invite the others:** on the project's GitHub page, go to **Settings** → **Collaborators** → **Add people**.

## 2. Fill the board with tasks

Anna asks her AI:

> "Help me split the recipe app into small tasks, and add them to GitHub."

A good task is small enough to finish in one sitting, and says what "done" looks like:

> **Shopping list.** Make a list of everything you need for the recipes you picked. Done when the same ingredient from two recipes is added up.

Tasks that anyone may start get the label `ready`. Anna can ask her AI to add it. Those tasks show up under **Free to take**.

## 3. Everyone joins

Maja asks her AI to download the project from GitHub, opens it there, and asks:

> "What can I do?"

Her AI lists the free tasks. She answers:

> "I'll take the shopping list."

The board now shows that Maja has it. From here she builds the way she always does, by talking to her AI.

With the [Claude Code plugin](../README.md#get-live-progress-in-claude-code), her progress shows up on the board at 25, 50, 75 and 100 percent. With other AIs, the board shows that she has the task, but not how far she is.

## 4. Someone wants the same task

Jonas asks his AI to do task number 7, the shopping list. With the plugin, his AI sees that Maja is halfway through it and asks what he wants to do. Without it, the task is refused when he tries to take it. He takes *Dark mode* instead.

## 5. See what's going on

Anyone can ask at any time:

> "Show me the dashboard."

Or just ask "What's going on?" for a short summary in the chat. If someone has gone quiet for a long time, their task is marked **stale**, so the group can ask if they need help.

## 6. Hand in the work

Maja tries the shopping list, likes it and says:

> "I'm done."

Her AI shows her what it's about to send, and waits for her yes. The task moves to **In review**.

## 7. Look, then say yes

Anna asks her AI:

> "What can I review? Explain Maja's change in plain words."

When she's happy with it, she opens the change on GitHub and presses **Merge** herself. The shopping list is now part of the app.

## If something doesn't work

| What you see | Try this |
|---|---|
| The board is empty | Tasks need the label `ready`. Ask your AI to add it. |
| The board hasn't updated | It can take a minute or two. On GitHub, you can also open **Actions** → **Devsprinter board** → **Run workflow**. |
| Your AI can't reach GitHub | Ask it to help you log in with `gh auth login`. |
| The progress bar doesn't move | It needs the Claude Code plugin, and you need to have taken the task first. |
| Someone left a task unfinished | The sprintmaster can write `/release @name` in the task on GitHub, so someone else can take it. |

## Before you invite people you don't know

- **Protect the main version.** Ask your AI to turn on branch protection for `main`, so every change needs a yes.
- **Turn on the PR check.** It warns about hidden text and other tricks in changes that people send in. Ask your AI to add it.
- **Look at each change yourself.** The check finds common tricks, but not all of them.

More about this is in the [reference](reference.md#open-sprints-anyone-can-join).
