---
name: notebook
description: "The user's research notebook: the working record of derivations in progress, numerical and symbolic checks, ideas, open questions and dead ends. Use it during any substantive research session to record finished derivations, checks that have been run and dead ends worth keeping, and when the user asks to 'note this down', 'add to the notebook', 'notebook this', 'prepare a commit', 'where did we discuss X' or 'what did we conclude about Y'. Distinct from the wiki skill: the wiki holds verified, settled results; the notebook holds everything that is not yet settled. Verified results move to the wiki with /wiki ingest, after the user approves."
---

# Notebook skill

The notebook is the user's lab book. It records derivations, checks, hunches and dead ends. It should be accurate and current, but it is **not a source of truth**: pages may contain mistakes, and nothing in it counts as established until it is in the wiki. Every page says how far it has got (`status`) and how it has been checked (`verification`).

|  | Notebook (this skill) | Wiki (`wiki` skill) |
|---|---|---|
| Content | derivations in progress, checks, ideas, open questions, dead ends | settled results with precise citations |
| Reliability | may contain errors; marked by status and verification | source of truth |
| Who decides what goes in | Claude, within the rules below | The user approves every new page |
| Example | "We tried X; it failed because Y" | "Corollary 1 gives I(T) = …, (smith2024entropy, eq. 12)" |

Read `references/writing-style.md` and `references/obsidian-latex.md` before writing pages. Read `references/subnotebook-structure.md` before creating a package.

## Registry

Read the registry, `registry.json` at the top of the agents folder, shared with the wiki skill. The scripts find it from `--registry`, then the `AGENTS_REGISTRY` environment variable, then `~/agents/registry.json`, and print the path of the one they used; check that it is the expected one. Relative paths in it are read from its own folder. Its top-level fields are `user_tag` (the tag that stands for the user, for example `MTM`), `repos` (the git repositories, checked for nested repositories that are not ignored), `wikis` (see the wiki skill) and `notebooks`, one entry per notebook, with:

- `name`: short identifier, used to choose the notebook (`--notebook <name>`) and as the prefix of its index and glossary (`<name>_index.md`, `<name>_glossary.md`);
- `path`: the notebook's root folder;
- `topics`: keywords, for matching a conversation to a notebook;
- `link_roots` (optional): folders outside the notebook, such as the wiki in the same vault, that pages may link into.

Resolve the target from an explicit mention, then the current working directory, then the topic of the conversation; ask if it is still unclear.

**Placement:** never create pages in a notebook's root folder, which is kept for the user's own notes. Claude's pages go in `<notebook>/projects/<project>/`. If the project is new, create the folder with its four standing files and link its index from the notebook index.

## Permissions

- Claude may create, edit, restructure and delete notebook pages without asking. Update the indexes and the project log after each change, and mention notable changes in conversation.
- Web searches and background knowledge are used only with the user's agreement, and anything from outside the sources folder says where it came from.
- Notebook pages may link to the wiki. Wiki pages never link to the notebook.

## When to write pages

Claude writes a page without being asked only for:

- a derivation that is finished, even if not yet checked;
- a check that has actually been run, with its outcome;
- a dead end worth recording, with the reason it failed.

Mention each such page in one line in the conversation when it is written. Do not write pages for passing remarks or for ideas still under discussion; write those only when the user asks.

## Lines that start `MTM:`

- **Only the user writes them.** Claude never writes, edits, moves or deletes a line that starts `MTM:` in the notebook.
- They are a permanent record of the user's remarks. Claude answers one below it, in ordinary text or a callout, and leaves the line where it is.
- When Claude needs to record something the user said, it does so in ordinary text with the date: "Requested by the user on 2026-12-24: …".

## Claims and their status

- Mark every claim that does not come from a source as Claude's own: a `> [!question]` or `> [!todo]` callout, or the words "my derivation" or "conjecture".
- Claims from sources are cited precisely: citation key or file, with section, equation, theorem, page, or line numbers.
- **Never erase a mistake.** Strike through the wrong part (`~~like this~~`) and add a dated line below it: `*Erratum (2026-12-29): …*`.

## Verification markers

Every page has `verification:` in its frontmatter:

- `none`: not checked (the default). Treat its claims as provisional.
- `numerical`: the result has been checked by a script that computes or simulates it, linked from the page and kept in `checks/<topic>/`.
- `CAS`: key steps checked by computer algebra (for example SymPy), with the script linked.
- the user's tag (`user_tag` in the registry, for example `MTM`): checked by hand by the user. Only the user sets this marker, or Claude at the user's explicit instruction.

Raise a marker only when the check exists on disk, has been run, and has an entry in `<project>_verification-receipts.md`; never because something looks right. A marker records how a page was checked; `author:` records who wrote it and says nothing about correctness.

## Page format

One topic per page. Pages have no length limit. A page must **stand on its own**: a reader who opens it cold can follow it without opening another page first, so restate the setup and define every symbol. When a page grows past what can be read in one sitting, split it into a lead page that states the result and linked pages for each significant step. Never compress a derivation to save space.

```markdown
---
title: Moore bounds and the bit register
notebook: classicalte
project: bit-register
date: 2026-12-24
status: draft
verification: none
author: Claude Opus 5.5
tags: [notebook, automata]
sources: [moore1956gedanken]
updated: 2026-12-29
---

# Moore bounds and the bit register

**Up:** [[bit-register_index]] · **Prev:** _(none)_ · **Next:** _(none yet)_

Two or three sentences of context. Then the content. First use of a technical term: bold it, define it in one clause, and link it: the **cyclic index** ([[classicalte_glossary#Cyclic index|glossary]]), the number of readouts after which nothing new is learnt.
```

File names, the package layout, the navigation line and the standing files are set out in `references/subnotebook-structure.md`.

## Glossary

Each notebook has `<notebook>_glossary.md` at its root, with alphabetical `## Term` headings.

- An entry is one paragraph at most: a definition, its source, and a link to the wiki page or notebook page that explains more. Anything longer becomes a page.
- When a page introduces a term not in the glossary, add the entry, and on the page bold the term, define it in one clause, and link the glossary heading.
- If the wiki's glossary defines the term, the notebook entry links to it rather than defining it again.
- Do not coin a term when a standard one exists. If a term is ours, the entry says so.

## Indexes

- **Notebook index** (`<notebook>_index.md`): one line per project, linking to its index.
- **Project index** (`<project>_index.md`): every page, grouped by subtopic, one line each: link, status, marker and a hook. When a subtopic passes about ten pages, give it its own `<subtopic>_index.md`, linked from the project index.

Every new page gets an index entry when it is created. Every index links up to its parent.

## Moving results to the wiki

When a result is checked and matters for the long term, propose it to the user for the wiki. Only settled, cited material goes in, and only with the user's approval (see the wiki skill). Once it is in, set the notebook page's `status: promoted` and `promoted_to:`, and link the wiki page from it.

## Committing

The notebook is in a git repository (the registry's `repos`). **The user commits; Claude never runs `git add` or `git commit`.** Those commands would have to run outside the sandbox, and git can run commands named in a repository's configuration, so they are a way out of it. Claude prepares the commit and hands the user the commands:

1. **Run the checks:** `python3 <skill-dir>/scripts/notebook_ci.py --notebook <name>`. They report broken links and heading links, orphan pages, pages missing from the index, broken Prev/Next chains, file names that clash across the vault, frontmatter problems, markers without check scripts, glossary links, nested repositories that are not ignored, and files git would track that are too large (over 5 MiB reported, over 25 MiB an error) or in the wrong place.
2. **Fix errors** (exit code 1). Report warnings to the user; they do not block.
3. **Look at what changed** with `git -C <repo> status` and `git -C <repo> diff`, which only read.
4. **Give the user one block to run**, with the files named (never `git add -A` or `git add .`), the staged check, and a suggested message:

   ```sh
   git -C <repo> add <file> <file> …
   python3 ~/.claude/skills/notebook/scripts/check_staged.py --repo <repo>
   git -C <repo> commit -m "notebook: <summary of the pass>"
   ```

   Say that the user can run each line in the conversation by typing `!` before it, and should stop before the commit if `check_staged.py` reports an error or anything unexpected (`git -C <repo> restore --staged <file>` unstages a file).
5. **Afterwards**, if the user asks, confirm with `git -C <repo> log -1 --stat`, which only reads, and report what was committed.

**Keeping the repository small.** Git keeps every committed version of every file, and removing a file from history means rewriting it, which we never do. So generated data is kept out from the start: a check's bulk output goes in `checks/<topic>/data/`, which `.gitignore` leaves out (see `templates/gitignore-research` in the skills repository), and the receipt records the outcome in words and numbers, so the evidence survives without the data. Scripts and small text results in `checks/<topic>/output/` are committed. Images go in the vault's attachment folder.

At the end of each pass of work, prepare the commit as above and wait. **Never push**: the user runs `git push`. Never rewrite history or change git configuration. Commands that only read (`git status`, `git log`, `git diff`, `git show`) may be used freely.

## Recall

For "where did we discuss X" or "what did we conclude about Y": start from the notebook index, follow the project index and the Prev/Next chains, and fall back to `grep -ril` over the notebook folder. Quote what the page says, with its status and marker: unchecked material is "we thought", not "we showed".
