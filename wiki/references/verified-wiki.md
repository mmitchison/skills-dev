# Wiki page format and structure

The format of both tiers. The check script `scripts/wiki_ci.py` enforces the structural parts.

## Structure

`<wiki>` is the wiki's name: `physics-wiki` for the general wiki, `<project>-wiki` for a project's.

```text
<wiki root>/
├── <wiki>_index.md            the index: links to every section map
├── <wiki>_log.md              the log (see SKILL.md)
├── <wiki>_glossary.md         every term, alphabetical
├── <wiki>_conventions.md      global notation and conventions
├── library.bib                the bibliography (bib_add.py only); the general wiki uses the vault's
├── attachments/               images; the general wiki uses the vault's
└── <section>/
    ├── <section>_map.md       the section map: links to its pages
    ├── <page>.md
    ├── <subpage>.md
    └── verification/          scripts behind CAS and numerical labels (private tier);
                               bulk output in verification/<topic>/data/, ignored by git
```

- **Index → section map → page → subpage.** Each section has a folder and a map. A page's parent is its map; a subpage's parent is a page.
- **At most two levels below a map**: page and subpage. A page with more than about ten subpages becomes a map of its own (a sub-map, linked from its section map).
- **Every page and map has a parent link** directly under its title: `**Parent:** [[automata_map]]`.
- There are no pages that only summarise a source. Sources are recorded in `library.bib` and their files in the registry's `sources` folder. A reading note on one paper is allowed when the paper needs discussing in its own right, or is quoted on many pages; it goes under a Literature section like any other page, and holds that paper's notation dictionary.
- File names are unique across the vault, including every project. Pages are named in plain words with spaces (`cyclic index.md`), with ordinary hyphens and no en dashes, so that they are easy to type; the title inside the page may use any characters. Maps and standing pages carry the section or wiki name (`automata_map.md`, `wiki_glossary.md`, `bit-register-wiki_glossary.md`). In a project's wiki, a map's name must also differ from the general wiki's maps.

## Frontmatter

```yaml
---
title: Cyclic index
section: linear-algebra
date: 2026-12-24
updated: 2026-12-30
verification: [Pub]
sources: [smith2024entropy]
author: Claude Opus 5.5
tags: [wiki, linear-algebra]
---
```

Maps use `type: map` and carry no verification label. The standing pages (index, log, glossary, conventions) carry `type: index`, `type: log`, `type: glossary` or `type: conventions`.

## Verification labels

`verification:` is a list of one or more of:

| label | meaning | evidence required |
|---|---|---|
| `Pub` | taken from a published or preprinted source | the source cited, by key and location, and listed in `sources:` |
| the user's tag, e.g. `MTM` (registry `user_tag`) | checked by hand by the user | set only at the user's explicit instruction |
| `CAS` | key steps checked by computer algebra | a script in the section's `verification/` folder, linked from the page |
| `numerical` | checked by a script that computes or simulates the result | a script in `verification/`, linked; a result supported only this way is stated as observed |
| `Agent` | reviewed adversarially by an agent, with no script | a note on the page saying what was reviewed and when |

There is no "unverified" label: unverified material belongs in the notebook. In the private tier, `Agent` on its own is the weakest label and is used sparingly. Raise a label only when its evidence exists.

`status:` is absent for a page in use. A retired page has `status: superseded` and `superseded_by: <page>`.

## Page body

```markdown
# Cyclic index

**Parent:** [[linear-algebra_map]]

Two or three sentences saying what the page establishes.

## …

Content, with each claim cited: (smith2024entropy, Lemma 1, p. 5). First use of a term: bold it, define it in one clause, and link its glossary entry: the **cyclic index** ([[bit-register-wiki_glossary#Cyclic index|glossary]]) …

$$ r_T = \min(T, d_c) \tag{1} $$
> Source: `sources/arxiv/smith2024entropy/main.tex` lines 180–181 (arXiv:2407.13820v2, Lemma 1)
```

Keep each page under about 100 lines. If a topic needs more, give the parts subpages.

## Glossary

`<wiki>_glossary.md` has one `## Term` heading per term, in alphabetical order.

- An entry is one paragraph at most: the definition, its source, and a link to the page that explains more. Anything longer becomes a page.
- Add an entry when a page first uses a term, in the same change.
- Links to entries use the heading: `[[bit-register-wiki_glossary#Cyclic index]]`. The check script verifies that each linked heading exists, so rename a heading only together with its links.
- Each wiki has its own glossary.

## Conventions

`<wiki>_conventions.md` records the global notation and conventions that pages keep to where they can: for example the base of logarithms, the symbol for definitions, how vectors and indices are written. It stays short, and holds no dictionary for individual sources. Notation is recorded at three levels:

- **global**, in the conventions page, chosen by the user;
- **project**, in the Conventions section of each notebook project's handoff, for notation shared by one project's pages;
- **local**, on the page itself. Equations quoted from a source keep the source's notation, copied exactly, so a page that quotes a source whose notation differs says how it maps onto ours, in a line next to the quote: `Notation: in (smith2024entropy) $\mathcal{O}_T$ is our $O_T$, and indices start at 1.` A source quoted on many pages gets a reading note that holds its dictionary, and the pages link to it.

Where a field's standard notation conflicts with the global conventions, a page may follow the field and says so in its notation line.

## Superseding a page

Do not rename or move a retired page. Set `status: superseded` and `superseded_by:`, add a dated line at its top pointing to the replacement, move its entry to a `## Superseded` section of its map, and record it in the log.

## The public tier

A public wiki follows the same format, with three differences:

- it cites published sources only, by key and DOI or arXiv link, and holds no copies of them;
- it never links into the private wiki, the notebook or the sources folder;
- a page arrives only by promotion from the private tier, approved by the user.

A file named `PUBLIC` at the top of the wiki marks it as public, so the public rules apply even if the registry entry is wrong. For a public wiki the check script reports as errors: any link that does not resolve inside the wiki (wikilinks and markdown links, including absolute paths); any `MTM:` line; and, in every file git would track, paths into `source/`, `sources/`, `research/`, `notebook/`, `private/` or `agents/`, home folder paths such as `/Users/`, and the names of the project ledgers. It cannot see private ideas written out in plain words, or anything already in the git history, so the user reads each page before it is published, and the public repository starts with fresh history.
