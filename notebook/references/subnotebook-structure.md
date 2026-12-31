# Subnotebook structure

The layout of a project's notebook: calculation packages, standing files, the log, check scripts, and how files are retired. Read this before creating a package.

## Layout

```text
research/                                    the vault
├── research_index.md                        one line per project, grouped by topic
└── <project>/
    ├── (the user's own notes: create nothing here)
    ├── wiki/                                the project's wiki, if it has one (wiki skill)
    └── notebook/
        ├── <project>_index.md               five standing files
        ├── <project>_glossary.md
        ├── <project>_log.md
        ├── <project>_handoff.md
        ├── <project>_verification-receipts.md
        ├── <topic>_summary.md              a calculation package: the files with one <topic>
        ├── <topic>_problem.md
        ├── <topic>_calculation.md          (or _calculation-01.md, -02, …)
        ├── <topic>_verification.md
        ├── <topic>_appendix.md             optional
        ├── <topic>_attempts.md             optional
        ├── <other-topic>.md                a topic page (not a package)
        ├── <subtopic>_index.md             optional, once a subtopic has about ten pages
        └── checks/
            └── <topic>/
                ├── <script>.py
                ├── output/                 small text results and plots: committed
                └── data/                   bulk generated data: ignored by git
```

**The notebook is flat:** every page is directly in `notebook/`, and only check scripts and their output are in a subfolder. Group pages by subtopic with headings in the project index, or with a `<subtopic>_index.md`, never with folders. The shared `<topic>` slug keeps the files of a package together in a listing.

Papers, code and public wikis are outside the vault, in `papers/<project>/<paper>/`, `code/<project>/<name>/` and `public/<project>/`, so that their figures and files do not appear in Obsidian. The project index gives their paths.

## Calculation packages

A **package** is the set of files on one calculation: they share one `<topic>` slug, and their check scripts are in `checks/<topic>/`. A notebook may hold many packages. Never use a single project-wide `problem.md`.

Make a package when a calculation needs a precise statement, a derivation and checks. A short idea, question or observation is a topic page instead; if it grows into a calculation, open a package and supersede or link the page.

A package grows in this order:

1. **Open it with `_problem`.** A package may consist of this file alone while nothing is derived yet.
2. **Derive** in `_calculation`, and add `_summary` at the same time, since it is the way in.
3. **Check**, and record the checks in `_verification`, with scripts in `checks/<topic>/` and an entry in the receipts. Mark no page of the package as checked before this file exists.
4. **Record** failed approaches, or move long algebra out, in the optional files.

`notebook_ci.py` checks that these files exist when they should.

### File roles

| File | Role |
|---|---|
| `_summary` | The entry point: the current answer, status, scope and caveats, and links to the rest of the package. |
| `_problem` | Self-contained problem statement: assumptions, conventions, given data, and what is to be shown. Lamport-node style: every assumption is explicit in the statement itself. See "The problem statement" below. |
| `_calculation` | The derivation, line by line, with key equations numbered. It proves the nodes of the problem page, citing its labels. A structured proof in Lamport's style goes here too: numbered steps, each a claim with its justification, split into substeps where needed. |
| `_verification` | The checks made, their outcomes, and links to the scripts and output in `checks/<topic>/`. An adversarial review goes here too: who or what reviewed it, when, what was examined and what was found. |
| `_appendix` | Optional: long algebra, side lemmas, tables, alternative derivations. |
| `_attempts` | Optional: failed approaches worth recording, and why they failed. |

Every package file is linked from an index and links to its siblings through the navigation line.

### The problem statement

Write each claim as a **Lamport node**: a numbered statement that lists everything it assumes and exactly what is to be proved, in the form ASSUME … PROVE … (after Lamport, "How to Write a 21st Century Proof"). The test is that someone given only this page, with none of its links, could prove the claim or refute it.

The page has these sections, in this order. Leave out one that would be empty.

1. **Definitions and conventions** (D1, D2, …): every symbol, with its type and range, and every choice that changes the result: signs, units, base of logarithms, Fourier convention, index origin, order of operations.
2. **Given** (G1, G2, …): data and known results that may be used without proof, each with its source.
3. **To show** (C1, C2, …): the nodes.
4. **Notes**, kept apart from the statement: motivation, where an assumption comes from, what is left out, and earlier wordings.

````markdown
## Definitions and conventions

- **D1.** $L \ge 1$ is an integer. States are columns in $\mathrm{GF}(2)^L$, with coordinates numbered from 0.
- **D2.** …

## Given

- **G1.** For a matrix $O$ over a field with $L$ columns, $\operatorname{rank} O + \dim \ker O = L$. Source: (…).

## To show

**C1.** (Mutual information of the two windows)

- **ASSUME:**
  1. $T \ge 1$ is an integer.
  2. $M$ is an invertible $L \times L$ matrix over $\mathrm{GF}(2)$.
  3. $z_{-T}$ is uniform on $\mathrm{GF}(2)^L$.
  4. $y_{-T}, \dots, y_{T-1}$ are uniform bits, and $z_{-T}, y_{-T}, \dots, y_{T-1}$ are mutually independent.
- **PROVE:** $I(\mathrm{Past}_T; \mathrm{Future}_T) = 2 r_T - r_{2T}$, with the windows of D5 and the rank $r_k$ of D4.
````

Rules for a node:

- **List every assumption in the node itself**, even if another node has the same one. To reuse a node's list, say so exactly: "ASSUME: C1.1 to C1.4, and …". Never write "under the usual assumptions", and never leave an assumption only in the text around the node, in Notes or behind a link.
- **Introduce every variable** with its type and range, and make the quantifiers explicit: for every $T \ge 1$, or for one fixed $T$?
- **State assumptions exactly.** "The inputs are independent" does not say of what, or whether jointly or in pairs.
- **One claim to a node.** Split a statement with several conclusions.
- **PROVE is a statement that is true or false.** If the answer is not known yet, write **FIND** instead of PROVE, and say exactly what counts as an answer: "FIND: a formula for $I(T)$ in terms of $M$ and $T$ alone, and prove it". When a candidate is found, add it as a new node with PROVE.
- **Keep derivation, results and status out.** They go in the calculation and the summary. Mark a consequence of the assumptions as such, or make it a node of its own; never list it as an assumption.
- **Mark assumptions that are your own**, rather than the user's or a source's, in Notes. Raise with the user any that change what is being claimed.

The other files of the package cite these labels (C1, C1.3, D4) and do not rename them. The calculation says where it uses each assumption, and reports one that is never used or one that is missing. If the statement has to change, keep the old wording in Notes with the date, and give a node whose meaning has changed a new number, so that earlier references stay true.

### Long calculations

Do not compress a calculation to make it shorter. Split it into numbered parts, `<topic>_calculation-01.md`, `-02`, …, one for each significant step. Each part stands on its own, and the summary links them in order.

## File names

- Lowercase words joined by hyphens: `past-future-mi`, `moore-bounds`.
- Package files: `<topic>_<role>.md`, with a role from the table above. Topic pages: `<topic>.md`. Standing files carry the project name.
- **No date in the name.** The date the page was opened is in the frontmatter (`date:`), and a date in the name would be misleading once the page is edited. The exception is a record of one event, such as a meeting: `supervision-meeting_2026-12-31.md`.
- **Every name must be unique across the vault**, not only in its project, because Obsidian resolves `[[links]]` by name. Choose slugs that say what the topic is (`past-future-mi`, not `derivation`). If a name is taken in another project, put the project's name in front: `bit-register-moore-bounds`. The check script reports duplicates as errors; only `README.md` is exempt.
- Replacements of a retired file take a version suffix: `<topic>_calculation-v2.md`, `<topic>_calculation-02-v2.md` (see Superseding).

## Frontmatter of a page

```yaml
---
title: Past–future mutual information, calculation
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

Within a package the chain runs summary → problem → calculation parts in order → verification → appendix → attempts, skipping files that do not exist. A topic page that continues an earlier one links to it the same way. Chains must work in both directions: when a page gains a Next, the page it points to gains the matching Prev.

## Standing files

The standing files carry no page frontmatter and are not page checked, but they are link checked. The glossary is described in `SKILL.md`; the other four are:

- **`<project>_index.md`**: links to every page, grouped by subtopic, one line each with its status and marker. It also gives the paths of the project's papers, code and public wiki, in inline code (`papers/bit-register/<paper>/`), and links the project's wiki if it has one. A `## Scratch` section at the bottom holds superseded pages. Scratch is a heading, not a folder.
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

Scripts, numerical checks, computer algebra and their output go in `checks/<topic>/`, never in temporary storage. Link each from the package's verification page (or the topic page), with its path from the notebook's root, such as `checks/past-future-mi/enumerate_mi.py`, and record it in the receipts.

What is committed: the scripts, and small text results (a table, a log, a summary) in `output/`. What is not: bulk generated data (arrays, pickles, large tables, simulation runs), which goes in `data/` and is left out by `.gitignore`. So that the evidence survives without the data, the receipt states the outcome in words and numbers, and the script can regenerate the data. A plot that a page relies on goes in `output/` if it is small; `notebook_ci.py` reports any tracked file over 5 MiB. Do not raise a page's marker unless the check exists there, has been run, and has a receipt.

Which checks to run depends on the problem. At least consider: limiting and special cases, small cases worked by hand, symmetries, dimensions or units where they apply, an independent numerical computation, and computer algebra for key steps.

## Superseding a file

A normal edit keeps the file. Never delete a notebook page: a wrong turn is worth keeping. To retire a file, because it was replaced or found wrong, leave it where it is, under its own name, and:

1. **Frontmatter:** set `status: superseded` and `superseded_by: <replacement file name>` (or a short reason if it was abandoned).
2. **Body:** keep the content. Add a dated line at the top: `*(2026-12-29) Superseded by [[past-future-mi_calculation-v2]].*` If it was wrong, strike through the wrong part (`~~like this~~`) and add a dated erratum.
3. **Index:** move its entry to `## Scratch`.
4. **Log:** record the change.

The replacement takes the next version suffix. Superseded pages stay linked from Scratch; the check script exempts them from navigation and hygiene warnings, and warns if `superseded_by` is missing.
