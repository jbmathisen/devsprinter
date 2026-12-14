---
description: Set up Devsprinter in a project, or update the copy that is there.
argument-hint: "[project folder]"
allowed-tools: Bash(python:*), Bash(python3:*), Bash(git status:*), Bash(git remote:*)
---

The user wants to set up or update Devsprinter in a project: `$ARGUMENTS` (empty: the repo you are in).

Read `${CLAUDE_PLUGIN_ROOT}/SETUP.md` and follow the part "For the AI". The script is `python "${CLAUDE_PLUGIN_ROOT}/add_to_project.py" <folder>` (if `python` is not found, use `python3` instead). Don't write, commit or push anything before the user has said yes to it.
