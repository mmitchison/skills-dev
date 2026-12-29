# Subnotebook structure

The layout of a project subnotebook: calculation packages, standing files, the log, check scripts, and the supersede lifecycle. Read this before creating a package.

## Layout

```text
<notebook root>/
├── <notebook>_index.md                 notebook index: one line per project
├── <notebook>_glossary.md              terms used in the notebook
├── (the user's own notes: nothing else of Claude's goes in the root)
└── projects/
    └── <project>/
        ├── <project>_index.md
        ├── <project>_log.md
        ├── <project>_handoff.md
        ├── <project>_verification-receipts.md
        ├── <topic>_summary.md
        ├── <topic>_problem.md
        ├── <topic>_calculation.md          (or _calculation-01.md, -02, …)
        ├── <topic>_verification.md
        ├── <topic>_appendix.md              optional
        ├── <topic>_attempts.md              optional
        ├── <other-topic>.md                 a topic page (not a package)
        └── checks/
            └── <topic>/
                ├── <script>.py
                ├── output/                  small text results: committed
                └── data/                    bulk generated data: ignored by git
```

A subnotebook may hold many packages and topic pages. Never use a single project-wide `problem.md`.

## File names

- Lowercase words joined by hyphens: `past-future-mi`, `moore-bounds`.
- **No date in the name.** The date the page was opened goes in the frontmatter (`date:`), where Obsidian shows it as a property. Git does not keep file times, so the frontmatter is the only reliable record.
- Package files: `<topic>_<role>.md`, role ∈ summary, problem, calculation, verification, appendix, attempts. Parts of a long calculation: `<topic>_calculation-01.md`, `-02`, ….
- Topic pages: `<topic>.md`.
- Standing files carry the project name: `<project>_index.md`, `<project>_log.md`, `<project>_handoff.md`, `<project>_verification-receipts.md`.
- **Every file name must be unique across the vault**, because Obsidian resolves `[[links]]` by name. Choose topic slugs that say what the topic is (`past-future-mi`, not `derivation`). The check script reports duplicates as errors.
- Replacements of a retired file take a version suffix: `<topic>_calculation-v2.md`, `<topic>_calculation-02-v2.md` (see Superseding).

## File roles

| File | Role |
|---|---|
| `_summary` | The entry point: the current answer, status, scope and caveats, and links to the rest of the package. |
| `_problem` | A statement that stands on its own, precise enough to hand to another reader: the claims, every assumption and convention made explicit, what is given and what is to be shown. |
| `_calculation` | The derivation, line by line, with key equations numbered. Split into parts if long; the summary links the parts in order. |
| `_verification` | The checks made, their outcomes, and links to scripts and output under `checks/<topic>/`. |
| `_appendix` | Optional: long algebra, side lemmas, tables, alternative derivations. |
| `_attempts` | Optional: failed approaches worth recording, and why they failed. |

Every package file is linked from `<project>_index.md` and links to its siblings through the navigation line.

## Frontmatter of a page

```yaml
---
title: Past–future mutual information, calculation
notebook: classicalte
project: bit-register
date: 2026-12-24
status: draft
verification: none
author: Claude Opus 5.5
tags: [notebook, derivation]
sources: [smith2024entropy]
updated: 2026-12-29
---
```

- `status`: `draft` (incomplete or unchecked), `open` (an unsettled question or conjecture), `checked` (complete and checked, not yet in the wiki), `promoted` (moved to the wiki; add `promoted_to: <wiki page>`), `superseded` (add `superseded_by:`).
- `verification`: see the notebook skill.
- `author`: whoever wrote the page: the model by name and version, or the user's tag (registry `user_tag`, for example `MTM`).
- `sources`: citation keys from the wiki's bibliography, or paths in the sources folder.

## Navigation line

Directly under the title:

```markdown
**Up:** [[bit-register_index]] · **Prev:** [[past-future-mi_problem|problem]] · **Next:** [[past-future-mi_verification|verification]]
```

Within a package the chain runs summary → problem → calculation parts in order → verification → appendix → attempts. A topic page that continues an earlier one links to it the same way. Chains must work in both directions: when a page gains a Next, the page it points to gains the matching Prev.

## Standing files

The four standing files are ledgers. They carry no page frontmatter and are not page checked, but they are link checked.

- **`<project>_index.md`**: links to every page, grouped by subtopic, one line each with its status and marker. A `## Scratch` section at the bottom holds superseded pages. Scratch is a heading, not a folder.
- **`<project>_log.md`**: what happened. Each pass of work adds one short entry **at the top** (newest first):

  ```markdown
  ## [2026-12-27] restructure | package layout
  Split the derivation into a package; moved the enumeration into checks/past-future-mi/ and re-ran it.
  Next: The user to review the package.
  ```

  Never edit past entries.
- **`<project>_handoff.md`**: where things stand now, overwritten at the end of each pass, with the sections Status, Results (verified and provisional), Known issues, Next steps, Conventions, Key files.
- **`<project>_verification-receipts.md`**: what has been checked. One entry per claim, added and never edited:

  ```markdown
  ## [2026-12-27] Corollary 1 at L = 4
  - **Claim:** … (equation C6 of [[past-future-mi_calculation]])
  - **Method:** numerical; exact enumeration of …
  - **Artefact:** `checks/past-future-mi/enumerate_mi.py`, output in `checks/past-future-mi/output/`
  - **Outcome:** all 25 values agree.
  - **Caveats:** checks the final formula only; small L.
  ```

The three journals are distinct and are never merged: the log says what happened, the handoff says where things stand, the receipts say what has been checked.

## Check scripts

Scripts, numerical checks, computer algebra and their output go in `checks/<topic>/` inside the project, never in temporary storage. Each is linked from the package's verification page and recorded in the receipts.

What is committed: the scripts, and small text results (a table, a log, a summary) in `output/`. What is not: bulk generated data (arrays, pickles, large tables, simulation runs), which goes in `data/` and is left out by `.gitignore`. So that the evidence survives without the data, the receipt states the outcome in words and numbers, and the script can regenerate the data. A plot that a page relies on goes in `output/` if it is small; `notebook_ci.py` reports any tracked file over 5 MiB. Do not raise a page's marker unless the check exists there, has been run, and has a receipt.

Which checks to run depends on the problem. At least consider: limiting and special cases, small cases worked by hand, symmetries, dimensions or units where they apply, an independent numerical computation, and computer algebra for key steps.

## Superseding a file

A normal edit keeps the file. When a file is retired, because it was replaced or found wrong:

1. **Frontmatter:** set `status: superseded` and `superseded_by: <replacement file name>` (or a short reason if it was abandoned).
2. **Body:** keep the content. Add a dated line at the top: `*(2026-12-29) Superseded by [[past-future-mi_calculation-v2]].*` If it was wrong, strike through the wrong part (`~~like this~~`) and add a dated erratum.
3. **Index:** move its entry to `## Scratch`.
4. **Log:** record the change.

The replacement takes the next version suffix. Superseded pages stay linked from Scratch; the check script exempts them from navigation and hygiene warnings, and warns if `superseded_by` is missing.
