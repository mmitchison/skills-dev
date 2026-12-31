# <Project>: ground rules

A template for the `CLAUDE.md` of a project that uses the `wiki` and `notebook` skills. The skills hold the general rules; this file holds only what is particular to the project. Replace everything in angle brackets.

## The skills

This project uses the `wiki` and `notebook` skills (installed from `wiki-notebook-skills-MTM`). Follow them for everything they cover: what belongs in the wiki and the notebook, page formats, verification, glossaries, sources, equations, writing style, `MTM:` lines and committing. Where this file and a skill disagree, this file wins for this project.

## Layout

- `<vault>/`: the Obsidian vault, a private repository.
  - `<vault>_index.md`, `library.bib` and `attachments/`;
  - `physics-wiki/`: the general wiki;
  - `<project>/notebook/`: a project's notebook;
  - `<project>/wiki/`: a project's wiki, a repository of its own that can be shared with its collaborators.
- `sources/`: original documents, shared by all projects, in folders named after their citation keys: `arxiv/<key>/` (LaTeX, with `source.json`) and `private/<key>/` (never pushed: git ignores them, and only backups hold them).
- `papers/<project>/<paper>/`, `code/<project>/<name>/` and `public/<project>/`: one repository each, outside the vault.

`registry.json`, at the top of the folder, names the vault, the sources and the general wiki. Projects are found from the vault's folders.

## Permissions

This table is the only statement of what an AI agent may change. It wins over the skills.

| Level | Applies to |
|---|---|
| Free: create, edit, restructure; never delete, but supersede | `<vault>/<project>/notebook/`, `<vault>/<vault>_index.md` |
| Ask first | `<vault>/wiki/`, `<vault>/<project>/wiki/` (`MTM:` comments are requests), `library.bib` |
| Only when asked | `papers/`, `code/`, adding a source |
| Never | changing anything already in `sources/`; `public/` outside a promotion session; the user's own notes; `<vault>/.obsidian/`; this file; `registry.json` |

- Write notebook pages unprompted only for finished derivations, checks that have been run and dead ends worth recording, mentioning each in one line.
- Web searches and background knowledge only with the user's agreement, marked as such.

## Version control

Each repository is pushed by the user, to private GitHub repositories.

- The user commits. Never run `git add` or `git commit`: at the end of each pass of work, run the skills' check scripts and give the user the commands to run, with the files named and a suggested message (see the notebook skill's "Committing").
- Never push, never rewrite history, and never change git configuration.
- Commands that only read (`git status`, `git log`, `git diff`, `git show`) may be used freely. Restoring an old version of a file changes files, so ask first.

## Project specifics

<Field, topics, conventions particular to the project, and anything else the skills do not cover.>
