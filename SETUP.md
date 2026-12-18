# Set up Devsprinter in a project

For people: clone this repo, open it with your AI, and say **"set up Devsprinter in my project"** or **"start a new project with Devsprinter"**. To update later, pull this repo and say **"update Devsprinter in my project"**.

The project is yours. The files are copied into your own repo, nothing is sent to us, and you can change anything. The project needs to be on GitHub (private is fine), because that is where the tasks and the board live.

---

## For the AI
Talk to your person in their language, in a few plain words. Ask only what you can't find out yourself. `python` may be called `python3`.

1. **Find the project.** Ask which folder. For a new project, make a new folder next to this one and run `git init -b main` in it. Never set up a project inside this repo.
2. **Ask these, in one go:** What is the project, in one sentence? Who approves changes (GitHub login)? Which language are its texts in? Can people outside the team join?
3. **Show what will be added:** `python add_to_project.py <folder> --sprintmaster <login>`. Add `--pr-check` if outsiders can join. This only shows the files. After their yes, make a branch if the project already has commits, and run it again with `--write`. If the script can't run, stop and say why: don't copy or write the files by hand.
4. **Fill in the three lines marked FILL IN** in the project's `AGENTS.md`. If only the team may join, change the line "Anyone may join" to say so, and set `"who_can_claim": "collaborators"` in `.github/devsprinter.json`. If the project already had an `AGENTS.md`, it is unchanged: suggest adding the parts of `docs/AGENTS.template.md` it lacks. The same goes for a `CLAUDE.md` that doesn't point to it.
5. **Hand it over.** Show your person the result, and ask before each of these: commit, create the GitHub repo if there is none (private unless they say otherwise), push, and open a PR if it is an existing project. They merge it themselves.
6. **When it is on the default branch,** and after a yes: make the label with `gh label create ready`, and start the board with `gh workflow run devsprinter-board.yml`. Give them the link to the *Sprint board* issue.
7. **Say what else they can do,** and leave it off unless they want it: the Claude Code plugin (*Get live progress in Claude Code* in `README.md`), a Discord or Slack feed and GitHub Projects (`docs/views.md`), and rules that protect `main` on GitHub. Recommend the last one if outsiders can join.

**Updating:** steps 3 and 5 are enough. The script replaces Devsprinter's own files and keeps the project's settings, `AGENTS.md` and `CLAUDE.md`. If the project has changed Devsprinter's files itself, the update replaces those changes: look at the diff and tell your person before they commit it.

**Private repos:** GitHub's free plan has a monthly limit on Action minutes there. The board's hourly run uses at least 720 a month, and the PR check as much again. Leave the PR check out when nobody outside the team can open PRs.
