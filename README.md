# Research wiki and notebook skills (MTM)

Two Claude Code skills for keeping research knowledge in plain markdown, read in Obsidian and maintained by Claude:

- **wiki**: the verified source of truth. Settled, cited results only, in two tiers: a private wiki (verified results, unpublished) and a public wiki (curated, publishable). Checked by `wiki/scripts/wiki_ci.py`. References come from Crossref and arXiv, never from memory (`wiki/scripts/bib_add.py`); LaTeX sources come from arXiv (`wiki/scripts/arxiv_fetch.py`).
- **notebook**: the working record. Calculations in progress, checks, ideas, open questions and dead ends, with verification markers. Checked by `notebook/scripts/notebook_ci.py`. Results move to the wiki once verified and approved.

Adapted by MTM, with Claude, from [lejono/wiki-notebook-skills](https://github.com/lejono/wiki-notebook-skills). The main changes:

- the skills refer to the owner as "the user"; the user's comments in pages are lines that start `MTM:`, which only the user writes, and the user is tagged by the registry's `user_tag` (`MTM`), as the label of a check made by hand, as a wiki's maintainer and as a page's author;
- version control is git, not jj; the user commits and pushes, and Claude prepares each commit (checks, file list, message) but never runs `git add` or `git commit`, which would have to run outside the sandbox;
- the wiki holds settled knowledge only, and its structure is pages, subpages and a glossary;
- sources are LaTeX files fetched from arXiv where possible, with PDFs kept for papers that have no source;
- notebook file names carry no date (the date is in the frontmatter), and standing files carry the project name;
- shared rules on writing style, and markers for numerical checks and checks by hand.

## Contents

```text
README.md
CLAUDE-template.md                       ground rules for a project that uses the skills
wiki/
├── SKILL.md
├── references/
│   ├── verified-wiki.md                 page format, labels, tiers, glossary
│   └── sources.md                       LaTeX sources, arXiv, PDFs, licences
└── scripts/
    ├── wiki_ci.py                       structural checks
    ├── bib_add.py                       BibTeX from Crossref and arXiv
    └── arxiv_fetch.py                   search arXiv, download, restore and verify LaTeX sources
notebook/
├── SKILL.md
├── references/
│   ├── subnotebook-structure.md         packages, standing files, superseding
│   ├── obsidian-latex.md                equations (shared with the wiki)
│   └── writing-style.md                 style rules (shared with the wiki)
└── scripts/
    ├── notebook_ci.py                   structural checks
    ├── agents_registry.py               finds and reads registry.json (shared with the wiki)
    ├── file_hygiene.py                  rules on file size and placement (shared with the wiki)
    └── check_staged.py                  checks what is staged, before each commit
templates/
├── gitignore-research                   for the vault: wiki and notebook
├── gitignore-sources                    for the sources: keeps only source.json for arXiv papers
├── gitignore-paper                      for a LaTeX paper
└── gitignore-code                       for a coding project
tests/                                   unit tests for the scripts
```

The wiki skill reads the shared references in `../notebook/references/`, so install both skills side by side.

## Installing

This folder is the copy for editing, and must be a git repository. The skills Claude uses are a separate copy in `~/.claude/skills/`, which agents can read but not change. The user installs or updates them from what is committed here, after reviewing it:

```sh
S=~/agents/skills-dev
git -C $S status                                 # must show nothing: no changes, no new files
git -C $S diff installed..HEAD                   # what changed since the last install
                                                 # (the first time: git -C $S show --stat HEAD)
rm -rf ~/.claude/skills/wiki ~/.claude/skills/notebook
git -C $S archive HEAD wiki notebook | tar -x -C ~/.claude/skills/
git -C $S tag -f installed                       # marks what was installed
```

`git archive` exports only committed files. Copying the folder with `cp -R` would also install files that `git diff` does not show: new files that are not yet committed, and ignored ones such as compiled Python in `__pycache__/`. Either could replace a module the scripts import, and the scripts run in every check. Removing the old copies first means a file deleted here is deleted there too. Install rather than link: a link would make the installed skills the files here, which agents can edit.

The skills hold no list of wikis or notebooks: that is `registry.json` at the top of the agents folder, outside the skills, so a new project can be registered without reinstalling them. The scripts find it from `--registry`, the `AGENTS_REGISTRY` environment variable, or `~/agents/registry.json`, and print the path of the one they used. They do not search upwards from the current folder, so a `registry.json` in a subfolder (in a cloned repository, say) is never used by accident.

## Setting up a repository

1. **Ignore file.** Copy the matching template to the repository's root as `.gitignore`: `gitignore-research` for the vault, `gitignore-sources`, `gitignore-paper` or `gitignore-code`. They keep out what must never be published or does not belong in history:
   - `gitignore-sources` keeps only each `arxiv/<key>/source.json`. The downloaded LaTeX can be fetched again (`arxiv_fetch.py restore`), and arXiv's terms do not allow serving it from elsewhere. `private/` is never committed, so it is never pushed.
   - `gitignore-research` keeps out Claude Code's local state at the top of the vault, Obsidian's workspace files, plugin settings (which can hold tokens) and the trash, and generated data in `checks/<topic>/data/` and `verification/<topic>/data/`. A `.claude/` folder below the top is left visible on purpose, so that one planted there shows in `git status`.
   - `gitignore-paper` and `gitignore-code` keep out build files, and the data and results folders.

   Check what will be committed with `git status` before each commit, and name files in `git add` rather than using `-A` or `.`, except for the first import into a new repository.
2. **Obsidian attachments.** In Obsidian, Settings → Files and links → Default location for new attachments → "In the folder specified below", and name it `attachments`. Pasted images then land in one place, which the checkers expect.
3. **Backups.** Git is not a backup, and the ignored files are in no repository: downloaded sources, generated data, code data, and `sources/private/`, which is never pushed. Keep Time Machine or another backup running on the whole folder. For `sources/private/` that backup is the only copy besides the original.
4. **A public wiki** is its own repository and vault. Put a file named `PUBLIC` at its top: the wiki checker then applies the public rules whatever the registry says. Make the repository with fresh history (never by copying a private repository's `.git`), and read the complete `git diff` of what will be published before the first push. The checker catches paths, links and `MTM:` lines, not private ideas in plain words, so reading each promoted page is still the main control.

## Requirements

Python 3.9 or later, standard library only. Network access, for `bib_add.py` and `arxiv_fetch.py`, to `api.crossref.org`, `export.arxiv.org`, `oaipmh.arxiv.org` and `arxiv.org` (and `inspirehep.net` if `--inspire` is used).

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The tests make no network calls.
