# <Project>: ground rules

A template for the `CLAUDE.md` of a project that uses the `wiki` and `notebook` skills. The skills hold the general rules; this file holds only what is particular to the project. Replace everything in angle brackets.

## The skills

This project uses the `wiki` and `notebook` skills (installed from `wiki-notebook-skills-MTM`). Follow them for everything they cover: what belongs in the wiki and the notebook, page formats, verification, glossaries, sources, equations, writing style, `MTM:` lines and committing. Where this file and a skill disagree, this file wins for this project.

## Layout

- `sources/`: original documents, in folders named after their citation keys: `arxiv/<key>/` (LaTeX, with `source.json`) and `private/<key>/` (sources that cannot be downloaded again, which are never pushed: git ignores them, and only backups hold them). Add sources only when the user asks. Never edit, move, rename or delete anything here.
- `<vault>/`: the Obsidian vault.
  - the private wiki: `<wiki>_index.md`, `<wiki>_log.md`, `<wiki>_glossary.md`, `<wiki>_conventions.md`, `library.bib`, and one folder per section with its map;
  - `notebook/`: the notebook, with `projects/<project>/` for Claude's pages. The rest of the notebook root is for the user's own notes.
- Leave `<vault>/.obsidian/` and the user's own notes alone unless asked.

`registry.json`, at the top of the folder, must list the wikis and notebooks.

## Working with the user

- Wiki: ask before writing any new page; say what will change before substantial edits; never delete or restructure without asking.
- Notebook: Claude may create, edit, restructure and delete pages, and writes pages unprompted only for finished derivations, checks that have been run and dead ends worth recording, mentioning each in one line.
- Web searches and background knowledge only with the user's agreement, marked as such.

## Version control

The project is a git repository, pushed by the user to a private GitHub repository.

- Claude commits only when the user asks, after running the skills' check scripts, and suggests a commit message at the end of each pass of work.
- Claude never pushes, never rewrites history, and never changes git configuration.
- Run `git -C <project root> add …` and `git -C <project root> commit …` as separate commands, not chained after `cd … &&`.
- Commands that only read (`git status`, `git log`, `git diff`, `git show`) may be used freely. Restoring an old version of a file changes files, so ask first.

## Project specifics

<Field, topics, conventions particular to the project, and anything else the skills do not cover.>
