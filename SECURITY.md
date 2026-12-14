# Security

## Report a problem
Please don't open a public issue. Use **Security** → **Report a vulnerability** in this repo, and say what an attacker could do and how to repeat it. Never include real tokens.

Only the latest version gets fixes.

## What Devsprinter protects against, and what it doesn't
In an open sprint, strangers write issues, comments and PRs, and your AI agent reads them with your rights. Devsprinter labels that text as data, checks PRs for common tricks, asks you before your agent merges or checks anything out, and looks at what `deliver` sends.

These are layers, not guarantees. The PR check can miss a trick it doesn't know, and the guard reads only the text of a command. So:

- Protect `main`: require a pull request and one approval, also for administrators. You can also require the status `Devsprinter PR check`.
- A commit without that status has not been checked. The check runs about once an hour and when someone comments, not the moment a PR opens.
- Under **Settings** → **Actions**, require approval for all outside contributors' workflow runs.
- Merge yourself, on GitHub, after reading the diff.
- Never check out a stranger's branch in an agent session.
