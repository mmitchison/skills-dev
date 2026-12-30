---
name: wiki
description: "Maintain and query the user's research wikis: Obsidian markdown knowledge bases of settled, cited results, in a private tier (verified, unpublished) and a public tier (curated, publishable). Use it when the user says /wiki, asks to ingest a result or a source into the wiki, queries what the wiki says, asks to lint or check a wiki, or leaves an 'MTM:' comment in a wiki page; and, sparingly, when a registered wiki's topic comes up and information not in context is needed. Unverified work belongs in the notebook skill, not here."
---

# Wiki skill

A wiki is a compounding knowledge base in the pattern of Karpathy's LLM Wiki: Obsidian markdown pages with links, maps, a glossary and a log. The user chooses the sources and decides what is worth recording; Claude does the bookkeeping: structure, links, indexes and checks.

Read `references/verified-wiki.md` before writing pages, `references/sources.md` before adding a source, and the shared `../notebook/references/writing-style.md` and `../notebook/references/obsidian-latex.md`.

## Core Philosophy

The tedious part of maintaining a knowledge base is the bookkeeping — cross-referencing, consistency, index updates. This skill handles that. The user curates sources and decides what's worth recording; the skill handles structure, linking, and maintenance.

Wikis compound over time. Each ingest strengthens the existing synthesis rather than starting fresh.
## What belongs in a wiki

A wiki holds **settled knowledge only**.

- A claim goes in only if a source establishes it: a proof, a derivation, or a cited result. Every claim cites where it comes from, as precisely as possible.
- A result that a source supports only with numerical evidence is stated as exactly that ("observed in simulations of …"), never as a general fact.
- Conjectures, open questions and Claude's own ideas stay out. They go in the notebook, or are raised in conversation.
- If two sources disagree, record the disagreement on the page; do not pick a side.
- Web searches and background knowledge are used only with the user's agreement, and anything from outside the sources says where it came from.

Unverified results from a session are written as notebook pages and move here only when verified and approved.

## Tiers

```text
notebook          working record, may contain errors
    │  verified and approved by the user
    ▼
private wiki      verified results, unpublished; holds or links the sources
    │  curated for publication, licences checked, approved by the user
    ▼
public wiki       publishable; links to papers, never copies them
```

Most work uses the private tier only. Promotion to the public tier is a separate step, always with the user's approval: rewrite the page so that it relies only on published sources, remove every link into the private wiki, the notebook and the sources folder, and check that nothing copied (figures, long quotations, LaTeX source) breaks a licence. The check script flags private material in a public wiki (see the public tier in `references/verified-wiki.md`), but it cannot catch private ideas written out in words, so the user reads every promoted page.

## Registry

Read the registry, `registry.json` at the top of the agents folder, to find the wikis. It is shared with the notebook skill, which says how the scripts find it; relative paths in it are read from its own folder. Its `wikis` list has one entry per wiki, with:

- `name`: short identifier, used to choose the wiki (`--wiki <name>`) and as the prefix of its standing pages (`<name>_index.md`, `<name>_log.md`, and so on);
- `tier`: `private` or `public`;
- `maintainer`: who writes the pages. The user's tag (`user_tag`, below; for example `MTM`): the user writes them, and Claude reads, checks and proposes changes but edits only when asked. An agent's name (such as `claude`): that agent writes them, within the rules below. `hybrid`: both do. Whoever maintains a wiki, a new page still needs the user's approval;
- `path`: the wiki's root folder, which also holds `library.bib` and `attachments/`;
- `topics`: keywords, for matching a conversation to a wiki;
- `sources` (optional): the folder holding the source files; left out for a public wiki, which links to papers and holds none;
- `exclude` (optional): folders inside `path` that are not wiki, such as a notebook in the same vault.

The registry's top-level field `user_tag` is the tag that stands for the user (for example `MTM`), used as the user's verification label, as `maintainer` when the user maintains a wiki, and as `author` of the user's own pages.

Resolve the target from an explicit argument, then the working directory, then the topic; ask if still unclear. To add a wiki, add an entry; no code changes are needed.

## Working with the user

- **Ask before writing any new page.** Give its title, section, parent and a short description, and wait for approval.
- Before substantial changes to an existing page, say what will change.
- Never delete or restructure pages without asking.
- After each change, update the maps and the index, and add an entry to the log.

### `MTM:` comments

The user may leave a comment in a wiki page as a line that starts `MTM:` (for example `MTM: this belongs under Automata`). It is a request:

1. Make the change it asks for, following the rules above (ask first if it means a new page or a restructure).
2. Move the comment, word for word, to the wiki log as a quotation, with the date and what was changed:

   ```markdown
   ## [2026-12-30] edit | bit register model
   > MTM: this belongs under Automata
   Moved [[bit register model]] from the Linear algebra map to the Automata map.
   ```

3. Never write a new line that starts `MTM:`. The check script lists comments still waiting in pages.

## Operations

### Ingest (`/wiki ingest`)

- `/wiki ingest this`: propose wiki pages from the current conversation or a checked notebook package.
- `/wiki ingest <path or identifier>`: read a source (a file, an arXiv id or a DOI) and propose pages.

Steps:

1. Identify the target wiki and read its index and the relevant maps, to avoid duplicates.
2. **Get the source** (see `references/sources.md`): fetch the LaTeX source from arXiv where one exists, add the reference with `bib_add.py`, and keep the PDF only when there is no source.
3. **Draft** pages or changes: one topic per page, under about 100 lines, with a parent, glossary entries for new terms, and precise citations.
4. **Show the proposal** to the user: new pages with their titles and parents, glossary entries, changes to existing pages, map and index entries.
5. **On approval, write.** Copy equations from the LaTeX source with `sed -n`; never retype them.
6. Update the maps, the index and the glossary, and add an entry to the log.

### Query (`/wiki query "…"`)

Read the index, then the relevant maps, then only the pages needed. Answer from what they say, with their citations. If the answer produced something new and settled, offer to add it.

Consult a wiki without being asked only when information not in context is needed, and say so ("Checking the private wiki for …"). On first contact with a wiki's topic in a session, read only its index.

### Lint (`/wiki lint`)

Run `python3 <skill-dir>/scripts/wiki_ci.py --wiki <name>`, then read the pages it flags. Besides its structural checks, look for contradictions: the same claim stated differently in two places. Flag them for the user; do not fix them silently. Report the findings, propose fixes, and apply them on approval, with a log entry.

When a linked file has moved, find its current home by name before relinking; never point a link at a backup or an old copy.

## References (`scripts/bib_add.py`)

**Never write a BibTeX entry by hand or from memory.** Fetch it:

```sh
python3 <skill-dir>/scripts/bib_add.py --bib <wiki bib> add 2407.13820          # dry run
python3 <skill-dir>/scripts/bib_add.py --bib <wiki bib> add 2407.13820 --write  # append
python3 <skill-dir>/scripts/bib_add.py --bib <wiki bib> add 10.1007/BF01234567 --write
python3 <skill-dir>/scripts/bib_add.py --bib <wiki bib> refresh                  # preprints since published?
```

Every field is passed through from Crossref or the arXiv API, the returned record must carry the identifier asked for, and any doubt aborts the write. Keys have the form NameYearFirstword (`moore1956gedanken`). See `references/sources.md` for what the script contacts.

Pages cite references by key with a precise location: `(moore1956gedanken, Theorem 6, p. 145)`, and list the keys in the frontmatter's `sources:`. The conventions page records the notation the wiki keeps to; where a page quotes a source whose notation differs, the page itself says how it maps onto ours (see `references/verified-wiki.md`, Conventions).

## Errors and corrections

Never erase a mistake. Strike through the wrong part (`~~like this~~`) and add a dated erratum below it: `*Erratum (2026-12-30): the sign of eq. (3) was wrong; corrected from (smith2024entropy, eq. 12).*` A page replaced as a whole is superseded (see `references/verified-wiki.md`), never renamed. Routine link fixes and index updates need no erratum.

## Log

Each wiki has `<wiki>_log.md`, added to at the end and never edited:

```markdown
## [2026-12-30] ingest | smith2024entropy
Added [[past–future mutual information]] under the Information theory map; glossary entries for cyclic index and excess entropy.
```

## Committing

The user commits; Claude never runs `git add` or `git commit` (the notebook skill's "Committing" says why). Run `wiki_ci.py` first and fix its errors, look at `git -C <repo> status` and `git -C <repo> diff`, then give the user one block to run: `git -C <repo> add <files>` (named files, never `-A` or `.`); `python3 ~/.claude/skills/notebook/scripts/check_staged.py --repo <repo>`, after which the user stops if it reports an error or anything unexpected; and `git -C <repo> commit -m "wiki: <summary>"`. Generated data from verification scripts goes in `verification/<topic>/data/`, which git ignores; scripts and small text results are committed (the same rules as the notebook skill's "Keeping the repository small"). Prepare the commit at the end of each pass and wait. **Never push**; the user runs `git push`. Never rewrite history or change git configuration.
