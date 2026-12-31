# Moving to the new layout

Drafts and steps for the change agreed on 2026-12-31 (reasons in `../worklog.md`). Delete this folder once it is done.

## Before the move (user)

1. Review, commit and install the skills (`../README.md`, Installing).
2. Commit the pending changes in `research/`, so that the move is a commit of its own and can be undone.

Until the move is finished, the new checkers report the old layout as problems. That is expected.

## Files only the user can change

- `CLAUDE-new.md` replaces `~/agents/CLAUDE.md`.
- `registry-new.json` replaces `~/agents/registry.json`.
- Permission rules, to merge into the settings file that holds the present ones:

  ```json
  "permissions": {
    "allow": ["Edit(~/agents/research/*/notebook/**)"],
    "ask": ["Edit(~/agents/research/wiki/**)", "Edit(~/agents/research/*/wiki/**)", "Edit(~/agents/papers/**)"]
  }
  ```

  Keep the present deny rules. Three cautions. These rules have not been tried: test each with a small edit. They may not cover changes made by shell commands, so the table in `CLAUDE.md` remains the main rule. And do not add a deny rule for `sources/arxiv/`: it could also stop `arxiv_fetch.py` from saving a source there, and those files are already read-only and checked against checksums.

Replace the first two at the same time as the move, not before.

## The move (Claude, after the user's approval)

| now, in `research/` | new |
|---|---|
| `wiki_index.md`, `wiki_log.md`, `wiki_glossary.md`, `wiki_conventions.md`, `stochastic-processes/` | `wiki/` |
| `library.bib`, `attachments/`, `.obsidian/` | unchanged |
| `notebook/projects/bit-register/` | `bit-register/notebook/` |
| `notebook/notebook_glossary.md` | `bit-register/notebook/bit-register_glossary.md` |
| `notebook/notebook_index.md` | `research_index.md`, rewritten |
| `notebook/Untitled.md` | the user decides |

Then, in `bit-register/notebook/`:

- the notebook becomes flat: every page in `linear-model/` and `nonlinear-model/` moves up to `bit-register/notebook/`, and `linear-model_index.md` and `nonlinear-model_index.md` keep the grouping. `checks/` and `legacy-wiki/` stay as they are;
- `theorem-1-proof.md` becomes `theorem-1_calculation.md` and `theorem-1-proof-review.md` becomes `theorem-1_verification.md`; the package needs a problem page and a summary;
- links, written-out paths and the Prev/Next chains are updated, and both checkers are run. Past entries in the log and the receipts are never edited, so each file gets one new dated entry that maps the old paths to the new ones; only links in them that would break (`[[notebook_index]]`) are changed.

Outside the vault: `papers/permutation-registers/` moves to `papers/bit-register/permutation-registers/`. It is not a git repository yet, although the handoff says so: the user runs `git init` there. The `README.md` files in `papers/`, `code/` and `public/` are updated.

`research/.gitignore` is replaced by `../templates/gitignore-research`.
