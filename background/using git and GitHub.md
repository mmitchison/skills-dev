---
title: Using git and GitHub
tags: [guide, version-control]
sources: ["setup of this project, 2026-12-28 to 2026-12-29", "GitHub Docs (linked below)", "git reference pages (linked below)", "Claude Code docs (linked below)"]
created: 2026-12-29
updated: 2026-12-29
---

# Using git and GitHub

How this project is kept under version control, following the steps taken to set it up. Git keeps a history of snapshots (commits) of the project folder; GitHub keeps a private copy online. Each step cites the official documentation that covers it, read in full on 2026-12-29. Points marked *(background)* come from Claude's background knowledge; the cited pages do not state them.

## Setting up, once

**1. Create the repository** at the project root, so that one history covers the wiki, the notebook, `CLAUDE.md` and `source/`:

```sh
git init -b main
```

`-b main` names the first branch `main`; it needs Git 2.28 or later ([GitHub: adding locally hosted code](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)). Claude's sandbox does not allow creating `.git`, so MTM ran this with `!`.

**2. Ignore files that should not be tracked**, by listing them in a `.gitignore` file in the root folder ([GitHub: ignoring files](https://docs.github.com/en/get-started/getting-started-with-git/ignoring-files)). This project ignores `.DS_Store` (macOS folder metadata), `.claude/` folders (Claude Code's local state), `ClassicalTE/.obsidian/workspace*.json` (open tabs, which change on every click) and `ClassicalTE/.trash/`.

**3. Set a name and email for commits** ([GitHub: setting your username](https://docs.github.com/en/get-started/git-basics/setting-your-username-in-git); [GitHub: setting your commit email address](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address)):

```sh
git config --global user.name "Mark Mitchison"
git config --global user.email "ID+USERNAME@users.noreply.github.com"
```

GitHub uses the email in the local git configuration to link commits pushed from the command line to the account (GitHub, commit email page). The noreply address keeps a personal email out of the history; for accounts created after 18 July 2017 it has the form `ID+USERNAME@users.noreply.github.com` ([GitHub: email addresses reference](https://docs.github.com/en/account-and-profile/reference/email-addresses-reference)). It is shown on GitHub under Settings → Emails.

The name needs quotation marks, as in GitHub's own example. Without them, git stored only "Mark": a further argument after the value is read as a pattern, and only existing values that match it are replaced ([git config](https://git-scm.com/docs/git-config)).

**4. Let Claude stage and commit.** Sandboxed writes to `.git/hooks` and `.git/config` can fail, because files planted there could make git run programs outside the sandbox the next time anyone runs git ([Claude Code: sandbox reference](https://code.claude.com/docs/en/sandbox-reference.md)). In this project the sandbox refused all writes inside `.git`. MTM added this to the Claude Code settings ([Claude Code: sandbox setup](https://code.claude.com/docs/en/sandbox-setup.md)):

```json
{ "sandbox": { "excludedCommands": ["git add *", "git commit *"] } }
```

An excluded command runs without sandbox limits but still goes through the permission rules and mode, and a matching command chained after another with `&&` can stay sandboxed (same page). So Claude runs them on their own, as `git -C <project root> add …`.

**5. Make the first commit** (GitHub, adding locally hosted code):

```sh
git add .
git status
git commit -m "Initial snapshot of wiki and notebook"
```

## Linking to GitHub

**6. Create an empty private repository** on github.com ([GitHub: creating a new repository](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository)). To avoid errors, do not start it with a README, licence or `.gitignore` (GitHub, adding locally hosted code).

**7. Connect it** (same page):

```sh
git remote add origin https://github.com/mmitchison/classicalTE.git
git remote -v
```

**8. Make a token.** Password authentication for git has been removed; a personal access token is entered in place of the password for git over HTTPS ([GitHub: managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens); [GitHub: updating credentials from the macOS Keychain](https://docs.github.com/en/get-started/git-basics/updating-credentials-from-the-macos-keychain)). Fine-grained tokens are made under Settings → Developer settings → Personal access tokens → Fine-grained tokens, with a name, an expiry, a resource owner, the repositories they may reach and their permissions. For pushing, choose "Only select repositories" and give the **Contents** permission read and write access (GitHub, managing tokens). Copy the token when it is shown, since GitHub does not show it again *(background)*. Never paste it into a page or a commit.

**9. Push for the first time from Terminal:**

```sh
git -C /Users/k2583182/Claude/ClassicalTE push -u origin main
```

Give the GitHub username, and paste the token as the password. Unless a helper program is set, git asks for these on the terminal ([gitcredentials](https://git-scm.com/docs/gitcredentials)). Run from this prompt with `!`, the push failed with "could not read Username … Device not configured", because `!` gives git no terminal to ask on *(background)*.

macOS has a credential helper built in, osxkeychain, which keeps the token in the Keychain as an "Internet password" for github.com; it can be changed or deleted in Keychain Access (GitHub, updating credentials from the macOS Keychain). Later pushes then work from `!` as well.

`-u` records `origin/main` as the branch that `main` tracks, which commands run without arguments then use ([git push](https://git-scm.com/docs/git-push)). After it, `git push` alone is enough. "Everything up-to-date" means GitHub already has every commit *(background)*.

## Day to day

| step | who | command |
|---|---|---|
| see what changed | either | `git status`, `git diff` |
| commit | Claude, when MTM asks | `git add .` then `git commit -m "…"` |
| push | MTM | `! git -C /Users/k2583182/Claude/ClassicalTE push` |

These roles are set in `CLAUDE.md` under "Version control". Claude suggests a commit message at the end of each pass of work.

## Looking back

```sh
git log --oneline                          # list of commits
git log --oneline -- "ClassicalTE/notebook" # commits that touched the notebook
git show <commit> -- "path/to/page.md"     # what one commit changed in a page
git restore --source <commit> "path/to/page.md"   # bring back an old version
```

`git log` followed by a path shows only the commits that explain how files at that path came to be ([git log](https://git-scm.com/docs/git-log)). `git restore --source` restores a file from a different commit ([git restore](https://git-scm.com/docs/git-restore)). Limiting `git show` to one path is *(background)*: the [git show](https://git-scm.com/docs/git-show) page does not list it. A deleted page can be brought back with `git restore` in the same way, from a commit made before it was deleted.
