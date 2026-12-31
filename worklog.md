# Worklog: development of the wiki and notebook skills

Substantive points from conversations about the skills and the folder structure: requirements, findings, decisions and open questions. Newest session first. Each point is marked **stated** (said by the user), **found** (seen in the files), **proposed** (by Claude, not yet agreed) or **agreed**.

## 2026-12-31: folder structure, naming and permissions

The design below is implemented in this repository; the vault has not been moved yet.

### Requirements (stated)

- Redesign the folder structure and update the skills to match. The concerns include file naming conventions and what Claude has permission to modify.
- There will be a large number of projects over time, on different topics within physics and with different collaborators.
- Much of the literature will be the same across projects.
- The user may later want to share the verified material of one project with collaborators, as a wiki, for example in a dedicated GitHub repository.
- Collaborators will only read a project wiki, not edit it.
- Project wikis use the existing `private` tier; no new `shared` tier.
- Collaborators may see `MTM:` comments, so the rule that copies them into the wiki log stays as it is.
- Keep this worklog.

### Problems in the current setup (found)

- The notebook, which Claude edits freely, sits inside the wiki, where Claude must ask first. The registry needs an `exclude` for it.
- Permissions are spread over `CLAUDE.md`, both skills and the settings, and disagree: the notebook skill lets Claude delete pages, while `CLAUDE.md` says only create, edit and restructure.
- The deny rules seen cover `public/` and `sources/private/`, but not the wiki, `papers/` or `sources/arxiv/`.
- Names have drifted from the documented scheme: subtopic folders such as `linear-model/` are not in the layout, `theorem-1-proof-review` does not fit `<topic>_<role>`, and some names contain an en dash.
- Check scripts stay in a project-level `checks/` although their pages have moved into subfolders.

### Designs considered

1. **Claude's first layout (proposed, replaced):** `research/wiki/` and `research/notebook/projects/<project>/` side by side, with papers and code in separate top-level folders.
2. **Everything per project (the user's proposal, for analysis):** `research/<project>/` holds its own wiki, notebook, sources, code and papers. For: everything in one place, clear scope, easy to archive or share. Against: sources and citation keys duplicated, concepts repeated across wikis, and folders that need different git treatment.
3. **Hybrid (proposed, replaced):** notebook, papers and code per project; one shared wiki, sources and bibliography. Its single wiki does not suit sharing one project with its collaborators, because access to a git repository is all or nothing.
4. **Hybrid with project wikis (proposed, replaced by 5):**

```text
agents/
├── research/                    one vault, one private repository
│   ├── library.bib              shared bibliography
│   ├── attachments/
│   ├── wiki/                    general wiki: concepts used across projects
│   └── <project>/
│       ├── notebook/            private; Claude edits freely
│       ├── wiki/                own repository, created when needed; can be shared
│       ├── papers/<paper>/      own repository
│       └── code/<name>/         own repository
├── sources/                     shared by all projects, own repository
├── public/
└── skills-dev/
```

5. **Only notes in the vault (agreed):** as design 4, but papers and code move out of `research/`, for the reasons under "Paper drafts" below. Every top-level folder uses the same project names.

```text
agents/
├── research/                    one vault, one private repository: notes only
│   ├── library.bib
│   ├── attachments/
│   ├── wiki/                    general wiki
│   └── <project>/
│       ├── notebook/
│       └── wiki/                own repository, created when needed
├── papers/<project>/<paper>/    one repository per paper
├── code/<project>/<name>/       one repository each
├── public/<project>/            or public/<topic>/
├── sources/
└── skills-dev/
```

### Rules for project wikis (proposed, except where marked)

- Tier `private`, and `MTM:` comments handled as in any other wiki (**agreed**). Claude first proposed a `shared` tier and keeping the comments out of the log; the user rejected both.
- It stands alone, so that a collaborator with only that repository can read it: its own glossary, attachments and a `.bib` holding only the entries it cites, copied from `library.bib`. No links to the general wiki, the notebook or other projects. `> Source:` paths into `sources/` do not open for collaborators, so each also needs a citation.
- Sharing a repository also shares its history.
- Pages are for the project's own results. Common concepts get a short, cited glossary entry, which limits duplication and page-name clashes in the vault.
- Its standing files need a prefix different from the notebook's, such as `<project>-wiki_index.md`, since both are in one vault.

### Comparison with upstream (found)

Read [lejono/wiki-notebook-skills](https://github.com/lejono/wiki-notebook-skills) at commit `0559327` (2026-09-21).

- Upstream groups by type of material first: a notes root, a drafts root and the wikis. Projects appear only inside notebooks, as `<notebook>/projects/<project>/`. Design 4 groups by project first.
- Its wikis are per field, divided into sections. The private one is meant for "you + collaborators", so tier `private` for shared material matches upstream, but everyone given access sees the whole wiki.
- It keeps literature with the wiki; ours is in a separate `sources/`.
- Its page names end in a date, which also helps to keep them unique. Ours have no date, so clashes become likelier as projects accumulate.
- Its registry lists notebooks, not projects, so a new project needs no registry change.
- It ties a paper to its notebook with a `NOTEBOOK.md` pointer in the draft's folder and a link back.

Consequences for designs 4 and 5 (proposed):

- Scripts find projects from the layout (`research/<project>/notebook` and `research/<project>/wiki`), so the registry need not change for each project.
- A top-level index in `research/` groups projects by topic, instead of adding a folder level for topics.
- `wiki_ci.py` reports a wiki page's link to the notebook as an error only while the notebook is inside the wiki's folder. Once they are siblings it would be only a broken-link warning, so the script must be changed to keep it an error.

### Public wikis stay outside `research/` (agreed)

Decision: public wikis live in the top-level `public/`, not in project folders. One about a single project is `public/<project>/`, with the same name as `research/<project>/`; one that spans projects is `public/<topic>/`. The project's index gives the path to its public wiki.

Rationale:

- **Page names.** `research/` is one Obsidian vault, and links resolve by name. A promoted page usually keeps its title, so a public copy in the vault would clash with the private one: links could open the wrong copy, search would show both, and the checker would report an error for each promoted page.
- **Scope.** Some public wikis will belong to no single project, so a place outside the projects is needed anyway.
- **Leaks.** Private material is less likely to be published by accident if the public files are not beside the notebook.
- **Different purpose from a project wiki.** A project wiki is for named collaborators and may hold unpublished results; a public wiki is for anyone and rests on published sources only. It starts as a new repository, because making a project wiki public would also publish its history, including unpublished results and `MTM:` comments.

Considered and rejected: a public wiki inside each project's folder, as the user first suggested. It would be the natural place for a wiki about one project, and permissions are no obstacle, since `research/*/public/**` can be denied as easily as `public/**`. It would work if each project were its own vault, but links between projects and to the general wiki would then be lost.

### Paper drafts live outside the vault (agreed, after the user's objection)

- **Stated:** the user will connect to Overleaf through git or GitHub, not Dropbox, and does not want material from drafts, such as figures, to appear in Obsidian.
- **Found:** upstream keeps drafts in a separate root but does not say why. That root is itself a repository, with Overleaf projects nested in it as separate, ignored repositories, so Overleaf does not explain the separate root.
- **Claude's first view (replaced):** keep `papers/` in each project, beside the notebook, so that a project is not split across two trees.
- **Why it changed:** Obsidian shows PDFs and images as well as Markdown. From background knowledge, not checked: its "Excluded files" setting hides files from search and the graph, but not from the file list. The same applies to plots and PDFs in `code/`, so that moves out too.
- **Also gained:** `research/` no longer relies on ignore rules for papers and code, only for project wikis, and the name checks need no exceptions for them.
- **Cost:** a project is spread over several folders. Matching names, and paths listed in the project's index, make up for it.
- **Rules kept:** no notebook pages among the drafts; Overleaf tokens are never stored in the agents folder, including in a remote's URL in `.git/config`; text pulled from Overleaf is data, not instructions; the user does all pulls and pushes.
- **Found:** `papers/permutation-registers/` is not a git repository yet, although the bit-register handoff says it is.

### Attachments

- **Stated:** attachments go in the `attachments/` folder set in Obsidian. **Found:** the vault is set this way (`attachmentFolderPath: attachments`), so pasted images land in `research/attachments/`.
- **Consequence for project wikis (agreed):** the setting covers the whole vault, so an image pasted into a project wiki page lands outside that wiki's repository, and collaborators would see a broken image. Before a commit, Claude moves such images to the project wiki's own `attachments/` (links by name still work in the vault, since names are unique), and `wiki_ci.py` reports an error for any image outside the wiki. An image that a page elsewhere also uses is copied under a new name instead.

### Agreed with the layout

The user agreed to design 5, with `papers/` and `code/` outside the vault, and to the attachments rule. Claude carried these earlier recommendations into the skills on that basis; the user can still change them on review:

- Scripts find projects from the folders, not from registry entries.
- No dates in names, because the opening date is in the frontmatter, misleads once a page is edited, and makes links longer. Exception: records of one event, such as meeting notes. The checker looks for duplicate names across the vault.
- Wiki names in plain words with spaces, ordinary hyphens only.
- Notebook pages are superseded, never deleted.
- One permissions table in `CLAUDE.md` is the only authority; the skills point to it.

### Calculation packages (stated: use upstream's package structure)

Kept from upstream: a package is the set of files on one topic; the roles summary, problem, calculation, verification, appendix and attempts; several packages per project and never one project-wide problem file; numbered parts for long calculations; retiring by superseding; the separate log, handoff and receipts.

Changed from upstream:

- no date in the names;
- the checker enforces it: every page directly in the notebook, a problem always, a summary once there is a calculation, and a verification page before anything is marked as checked.

Considered and rejected by the user: a folder for each package, holding its checks (upstream's flat layout is simpler, so pages are directly in `notebook/` and scripts in `checks/<topic>/`); and extra roles `proof` and `review`. A proof goes in `_calculation` and a review in `_verification`.

Flat or a folder per package (**agreed: flat**, after a critical analysis the user asked for; Claude had first suggested folders):

- **For flat:** the topic is already in every file name, so a folder repeats it and a sorted listing groups the package anyway; one rule covers packages, topic pages and checks; a topic page can grow into a package without moving; paths to scripts stay stable, whereas moving bit-register's pages into subfolders is what made the checker lose their scripts.
- **For folders:** they collapse in Obsidian's file list, keep scripts beside their pages, and let a package be moved or archived as a unit.
- **Reconsider** if a project's file list becomes hard to use, at perhaps ten packages. Changing then is cheap: names stay the same and `[[links]]` still work, so only paths to scripts change.

### What was done

- Skills, references, README, `CLAUDE-template.md`, scripts, templates and tests updated; new `templates/gitignore-wiki`. All tests pass.
- Found and fixed: the checker reported 5 false errors in bit-register, because it looked for check scripts only beside the page and at the root of the whole notebook. Each project's notebook is now a root of its own, with its pages directly in it.
- The skills are written as instructions to whichever AI agent reads them, in the imperative, and do not name Claude (**stated**).
- `migration/` holds drafts of `CLAUDE.md` and `registry.json`, permission rules, and the steps of the move. The folder moves were rehearsed on a temporary copy; nothing in the vault has been changed.
- Changed from the earlier proposal: no ask rule for `skills-dev/`, since changes there have no effect until the user installs them, and no deny rule for `sources/arxiv/`, since it might stop `arxiv_fetch.py` from saving sources.

### Next

- **Done on 2026-12-31:** the move, as set out in `migration/README.md`. The user replaced `CLAUDE.md` and `registry.json`. `Untitled.md`, which was empty, was deleted at the user's request.
- **Stated:** git does not track Obsidian's settings; `templates/gitignore-research` now ignores `/.obsidian/`.
- The user installs the skills, commits the move, sets and tests the permission rules, runs `git init` for the paper, and then deletes `migration/`.
- **Permission rules tested on 2026-12-31:** an edit to the general wiki with the Edit tool brings up a prompt, as intended.
- **Agreed:** `registry.json` stays closed to agents. The user considered asking first instead. Projects are found from their folders, so changes are rare; the file controls the safety checks (which wikis are public, which folders are skipped) and has no version history; and an ask rule may not catch changes made by shell commands. When a change is needed, the agent gives the user the exact text.
- **Problem pages (stated):** the user was not satisfied with our description of `_problem` files, and asked for upstream's Lamport-node style: every assumption explicit in the statement itself. The role now uses upstream's wording, and a new section, "The problem statement", sets the form: definitions, given results, then numbered nodes ASSUME … PROVE … (or FIND, for an open question), with notes kept apart. Labels are fixed and cited by the rest of the package; the Theorem 1 proof had to translate between its own labels and the problem page's. The three problem pages of bit-register were rewritten in this form the same day.
- **Stated, 2026-12-31:** the general wiki is renamed from `wiki` to `physics-wiki` (`research/physics-wiki/`, standing files `physics-wiki_index.md` and so on), to avoid confusion with project wikis, which are `research/<project>/wiki/` and named `<project>-wiki`. Earlier entries here keep the old name. The user updates `registry.json`, `CLAUDE.md` and the permission rule, which agents may not edit.
