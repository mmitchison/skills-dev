#!/usr/bin/env python3
"""Wiki CI: structural checks for a wiki in the format of references/verified-wiki.md.

Run before committing wiki changes. It reads files only: it writes nothing and
makes no network calls. Its one outside call is `git check-ignore`, which only reads.

Format checked:
- <wiki>_index.md -> <section>_map.md -> page -> subpage (at most two levels
  below a map); every page and map has a **Parent:** link
- standing pages: <wiki>_log.md, <wiki>_glossary.md, <wiki>_conventions.md
- page frontmatter: date, verification: [Pub|<user tag>|CAS|numerical|Agent], sources;
  the user tag is the registry's "user_tag" (for example MTM)
- CAS and numerical labels need a linked script under a verification/ folder
- pages stay under about 100 lines; glossary entries stay short
- maths uses no macros that Obsidian cannot render
- a public wiki holds nothing private: every link resolves inside the wiki, and no
  tracked file mentions private paths, /Users/ or holds an MTM: line. A wiki is
  public if the registry says so or if a file named PUBLIC is at its top
- in the vault, a wiki links only to its own pages: a link to a notebook or another
  wiki is an error
- a project's wiki stands alone, because it can be shared as its own repository: its
  images are in its own attachments/, its library.bib holds every key its pages list,
  and each `> Source:` line names the paper as well as the file
- fetched sources match the checksums in their source.json (a changed file is an
  error; this reads files only and downloads nothing)
- files git would track: over 5 MiB reported, over 25 MiB an error; generated
  data in verification/ and images outside the attachment folder reported
  (rules in ../../notebook/scripts/file_hygiene.py, shared with the notebook skill)

Exit codes: 0 = clean or warnings only, 1 = errors, 2 = bad arguments.

Usage:
    wiki_ci.py [--registry PATH] [--wiki NAME] [--json]     # default: every wiki
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

# The file rules are shared with the notebook skill, installed beside this one.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "notebook" / "scripts"))
import file_hygiene  # noqa: E402
import agents_registry  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arxiv_fetch  # noqa: E402


# [[target]], [[target#heading]], [[target|text]], and the table form [[target\|text]]
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+?)\\?(?:#([^\]|]*?))?\\?(?:\|[^\]]*)?\]\]")
MDLINK_RE = re.compile(r"\]\(([^)\s]+)\)")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
CODE_FENCE_RE = re.compile(r"^\s*```.*?^\s*```\s*$", re.DOTALL | re.MULTILINE)
MATH_RE = re.compile(r"\$\$.*?\$\$|\$[^$\n]+\$", re.DOTALL)
PARENT_RE = re.compile(r"\*\*Parent:?\*\*:?\s*\[\[([^\]|#]+?)\\?(?:#[^\]|]*)?\\?(?:\|[^\]]*)?\]\]", re.I)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$", re.MULTILINE)
MTM_LINE_RE = re.compile(r"^\s*(?:>\s*)*MTM:", re.MULTILINE)

LINE_LIMIT = 100              # lines of body per page
GLOSSARY_ENTRY_WORDS = 150    # about one paragraph
SUBPAGE_LIMIT = 10            # a page with more subpages should become a map
MAX_DEPTH = 2                 # page and subpage below a map

DEFAULT_USER_TAG = "User"     # used when the registry gives no "user_tag"
BASE_LABELS = {"Pub", "CAS", "numerical", "Agent"}
# Text that must never appear in a public wiki. Folder names match only as a whole
# path segment, so "resources/" and "open-source/" do not count.
PRIVATE_PATH_RE = re.compile(r"(?<![\w.~-])(?:\.\./)*(?:source|sources|research|notebook|private|agents)/")
URL_RE = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s)>\]]+", re.I)
PRIVATE_TEXT = ["/Users/", "/home/", "~/agents", "_handoff", "_verification-receipts"]
PUBLIC_MARKER_FILE = "PUBLIC"
SCRIPT_LABELS = {"CAS", "numerical"}
VALID_STATUS = {"superseded"}
STANDING_TYPES = {"index", "log", "glossary", "conventions"}

# Macros that MathJax in Obsidian does not render. Extended at run time with
# every \newcommand, \def and \DeclareMathOperator found in the sources folder.
STATIC_MACROS = {"slashed", "tocheck", "mathbbm", "mathbbmss", "bm", "qty", "dd", "pdv", "eval"}
MACRO_DEF_RES = [
    re.compile(r"\\(?:re)?newcommand\*?\s*\{?\s*\\([A-Za-z]+)"),
    re.compile(r"\\providecommand\*?\s*\{?\s*\\([A-Za-z]+)"),
    re.compile(r"\\def\s*\\([A-Za-z]+)"),
    re.compile(r"\\DeclareMathOperator\*?\s*\{\s*\\([A-Za-z]+)"),
]
# Defined by papers often, but rendered by MathJax anyway (do not warn).
MATHJAX_KNOWN = {
    "vec", "hat", "bar", "tilde", "dot", "ddot", "mathbf", "mathrm", "mathcal", "mathbb",
    "mathsf", "mathit", "operatorname", "text", "frac", "left", "right", "ket", "bra",
    "braket", "cancel", "boldsymbol", "det", "exp", "log", "ln", "sin", "cos",
    "epsilon", "phi", "varphi",
}

BIB_KEY_RE = re.compile(r"^\s*@\w+\s*\{\s*([^,\s]+)\s*,", re.MULTILINE)
SOURCE_LINE_RE = re.compile(r"^\s*>\s*Source:(.*)$", re.MULTILINE)
# What names a paper: an arXiv identifier, a DOI or a citation key
CITATION_RE = re.compile(r"arxiv:|\bdoi\b|\b10\.\d{4,}/|\b[a-z]+\d{4}[a-z]+", re.I)

SKIP_DIRS = {".git", ".obsidian", ".trash", "__pycache__"}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def parse_frontmatter(text: str) -> dict | None:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    fm: dict[str, str] = {}
    key = None
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        if line.startswith((" ", "\t", "-")) and key:
            # YAML list in block style: "  - item"
            item = line.strip().lstrip("-").strip().strip('"').strip("'")
            fm[key] = (fm[key] + ", " + item).strip(", ") if fm.get(key) else item
            continue
        if ":" in line:
            k, _, v = line.partition(":")
            key = k.strip()
            fm[key] = v.strip().strip('"').strip("'")
    return fm


def strip_frontmatter(text: str) -> str:
    return FRONTMATTER_RE.sub("", text, count=1)


def strip_code(text: str) -> str:
    """Frontmatter, fenced code and inline code are not link or maths territory."""
    text = CODE_FENCE_RE.sub("", strip_frontmatter(text))
    return re.sub(r"`[^`\n]*`", "", text)


def parse_list(raw: str | None) -> list[str] | None:
    """'[Pub, CAS]', 'Pub' or 'Pub, CAS' -> ['Pub', 'CAS']"""
    if raw is None:
        return None
    return [x.strip().strip('"').strip("'") for x in raw.strip("[]").split(",") if x.strip()]


def links_in(text: str) -> list[tuple[str, str | None]]:
    """(target, heading) for every wikilink, outside code."""
    out = []
    for target, heading in WIKILINK_RE.findall(strip_code(text)):
        out.append((target.strip().rstrip("\\"), (heading or "").strip().rstrip("\\") or None))
    return out


def headings_in(text: str) -> set[str]:
    return {h.strip().lower() for _, h in HEADING_RE.findall(strip_code(text))}


def walk(root: Path, skip_rel: frozenset[str] | set[str] = frozenset()):
    """Files under root, skipping noise folders and the given folders (relative to root)."""
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        rel = Path(dirpath).relative_to(root)
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and (rel / d).as_posix() not in skip_rel]
        for f in filenames:
            yield Path(dirpath) / f


def custom_macros(sources: Path | None, limit_files: int = 2000) -> set[str]:
    found: set[str] = set()
    if not sources or not sources.exists():
        return found
    n = 0
    for dirpath, _, filenames in os.walk(sources, followlinks=False):
        for f in filenames:
            if not f.endswith((".tex", ".sty")):
                continue
            n += 1
            if n > limit_files:
                return found
            try:
                text = (Path(dirpath) / f).read_text(errors="replace")
            except OSError:
                continue
            for rx in MACRO_DEF_RES:
                found.update(rx.findall(text))
    return found - MATHJAX_KNOWN


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------

def check_wiki(entry: dict, errors: list, warnings: list, infos: list) -> dict:
    name = entry["name"]
    root = Path(entry["path"]).expanduser()
    tier = entry.get("tier", "private")
    valid_labels = BASE_LABELS | {entry.get("user_tag", DEFAULT_USER_TAG)}
    tag = f"[{name}]"
    if not root.exists():
        errors.append(f"{tag} registered path does not exist: {root}")
        return {}

    if (root / PUBLIC_MARKER_FILE).exists() and tier != "public":
        infos.append(f"{tag} {PUBLIC_MARKER_FILE} file found: checked as a public wiki "
                     f"although the registry says tier {tier!r}")
        tier = "public"
    public = tier == "public"
    exclude = {e.strip("/") for e in entry.get("exclude", [])}
    index_name = f"{name}_index.md".lower()

    wiki_files = [p for p in walk(root, exclude) if p.is_file()]
    md = {p: p.read_text(errors="replace") for p in wiki_files if p.suffix == ".md"}
    standalone = bool(entry.get("standalone")) or public
    # everything in the vault, for name clashes and for links out of the wiki
    vault = Path(entry["vault"]) if entry.get("vault") else root
    vault_files = [p for p in walk(vault) if p.is_file()]
    vault_md = [p for p in vault_files if p.suffix == ".md"]
    excluded_stems = {p.stem.lower(): p for p in vault_md if p not in md}
    outside_files = {p.name.lower(): p for p in vault_files if p.suffix != ".md" and p not in set(wiki_files)}

    index, maps, standing, pages = {}, {}, {}, {}
    for p, text in md.items():
        fm = parse_frontmatter(text)
        e = {"text": text, "fm": fm}
        lname = p.name.lower()
        ftype = (fm or {}).get("type")
        if lname == index_name or ftype == "index":
            index[p] = e
        elif lname.endswith("_map.md") or ftype == "map":
            maps[p] = e
        elif ftype in STANDING_TYPES or lname in {f"{name}_log.md", f"{name}_glossary.md",
                                                  f"{name}_conventions.md", "readme.md", "log.md"}:
            standing[p] = e
        else:
            pages[p] = e

    if not index:
        errors.append(f"{tag} no index file ({index_name}) found")

    def rel(p: Path) -> str:
        return str(p.relative_to(root))

    resolve = {p.stem.lower(): p for p in md}
    all_names = {p.name.lower() for p in wiki_files}
    every = {**index, **maps, **standing, **pages}

    # 1. Name clashes anywhere in the vault: Obsidian resolves links by name.
    seen: dict[str, Path] = {}
    for p in vault_md:
        s = p.stem.lower()
        if s == "readme":   # one per repository, and never linked by name
            continue
        if s in seen:
            if seen[s] in md or p in md:   # a clash elsewhere is reported where it is
                errors.append(f"{tag} file name used twice (Obsidian links become ambiguous): "
                              f"{seen[s].relative_to(vault)} and {p.relative_to(vault)}")
        else:
            seen[s] = p

    # 2. Links: existence, headings, and links out of the wiki.
    linked: set[str] = set()
    for p, e in every.items():
        nav = p in index or p in maps
        for target, heading in links_in(e["text"]):
            tpath = Path(target)
            stem = tpath.stem.lower() if tpath.suffix == ".md" or not tpath.suffix else None
            if stem is None:  # a link to a non-markdown file
                other = outside_files.get(tpath.name.lower())
                if tpath.name.lower() in all_names:
                    pass
                elif other is not None:
                    if standalone:
                        errors.append(f"{tag} file outside the wiki, so readers of its repository cannot "
                                      f"see it; move it to the wiki's attachments/ "
                                      f"({other.relative_to(vault)}): [[{target}]] in {rel(p)}")
                else:
                    (errors if public else warnings).append(f"{tag} broken link [[{target}]] in {rel(p)}")
                continue
            linked.add(stem)
            if stem in resolve:
                if heading and heading.lower() not in headings_in(md[resolve[stem]]):
                    warnings.append(f"{tag} link to missing heading [[{target}#{heading}]] in {rel(p)}")
            elif stem in excluded_stems:
                errors.append(f"{tag} wiki page links outside the wiki "
                              f"({excluded_stems[stem].relative_to(vault)}): [[{target}]] in {rel(p)}")
            else:
                (errors if nav or public else warnings).append(
                    f"{tag} broken link [[{target}]] in {'index/map' if nav else 'page'} {rel(p)}")

    # 3. Orphans and map reachability.
    for p in pages:
        if p.stem.lower() not in linked:
            warnings.append(f"{tag} orphan page (nothing links to it): {rel(p)}")
    nav_links = {t.lower() for e in {**index, **maps}.values() for t, _ in links_in(e["text"])}
    for p in maps:
        if p.stem.lower() not in nav_links:
            errors.append(f"{tag} map not linked from the index or another map: {rel(p)}")

    # 4. Parent links, depth below a map, and pages with many subpages.
    parent_of: dict[Path, Path | None] = {}
    for p, e in {**maps, **pages}.items():
        m = PARENT_RE.search(strip_code(e["text"]))
        if not m:
            warnings.append(f"{tag} missing **Parent:** link: {rel(p)}")
            parent_of[p] = None
            continue
        parent_of[p] = resolve.get(Path(m.group(1).strip()).stem.lower())
    children: dict[Path, int] = {}
    for p in pages:
        depth, cur, steps = 0, p, 0
        reached = False
        while cur is not None and steps < 50:
            steps += 1
            if cur in maps or cur in index:
                reached = True
                break
            depth += 1
            cur = parent_of.get(cur)
        if not reached and parent_of.get(p) is not None:
            warnings.append(f"{tag} parent chain does not reach a map: {rel(p)}")
        elif reached and depth > MAX_DEPTH:
            warnings.append(f"{tag} page is {depth} levels below its map (at most {MAX_DEPTH}): {rel(p)}")
        par = parent_of.get(p)
        if par in pages:
            children[par] = children.get(par, 0) + 1
    for par, n in children.items():
        if n > SUBPAGE_LIMIT:
            infos.append(f"{tag} {rel(par)} has {n} subpages; consider making it a map")

    # 5. Page frontmatter, labels, evidence and length.
    for p, e in pages.items():
        fm = e["fm"]
        if fm is None:
            warnings.append(f"{tag} no frontmatter (page not yet migrated): {rel(p)}")
            continue
        status = fm.get("status")
        if status is not None and status not in VALID_STATUS:
            errors.append(f"{tag} invalid status {status!r} (a wiki page is either in use, "
                          f"with no status, or 'superseded'): {rel(p)}")
        if status == "superseded":
            if not fm.get("superseded_by"):
                warnings.append(f"{tag} superseded page has no 'superseded_by:': {rel(p)}")
            continue
        if not fm.get("date"):
            warnings.append(f"{tag} missing 'date:': {rel(p)}")
        labels = parse_list(fm.get("verification"))
        if labels is None:
            warnings.append(f"{tag} missing 'verification:' label: {rel(p)}")
        else:
            bad = [x for x in labels if x not in valid_labels]
            if bad or not labels:
                errors.append(f"{tag} invalid verification label(s) {bad or '[]'} "
                              f"(valid: {sorted(valid_labels)}): {rel(p)}")
            if "Pub" in labels and not parse_list(fm.get("sources")):
                warnings.append(f"{tag} label Pub but no 'sources:' listed: {rel(p)}")
            if SCRIPT_LABELS & set(labels):
                body = strip_frontmatter(e["text"])
                refs = re.findall(r"verification/[\w./-]+", body)
                if not any((p.parent / r).exists() or (root / r).exists() for r in refs):
                    errors.append(f"{tag} label {sorted(SCRIPT_LABELS & set(labels))} but no existing "
                                  f"script under verification/ is linked: {rel(p)}")
        lines = len(strip_frontmatter(e["text"]).strip().splitlines())
        if lines > LINE_LIMIT:
            warnings.append(f"{tag} page is {lines} lines (limit about {LINE_LIMIT}); "
                            f"consider subpages: {rel(p)}")

    # 6. Maths that will not render.
    macros = STATIC_MACROS | custom_macros(Path(entry["sources"]).expanduser() if entry.get("sources") else None)
    macro_re = re.compile(r"\\(" + "|".join(sorted(map(re.escape, macros), key=len, reverse=True))
                          + r")(?![A-Za-z])") if macros else None
    for p, e in {**maps, **pages, **standing}.items():
        if re.search(r"```\s*(latex|math)\b", e["text"]):
            warnings.append(f"{tag} ```latex or ```math fence (Obsidian does not render it): {rel(p)}")
        if macro_re:
            maths = " ".join(MATH_RE.findall(strip_code(e["text"])))
            hits = sorted({"\\" + m for m in macro_re.findall(maths)})
            if hits:
                warnings.append(f"{tag} macro(s) Obsidian may not render {hits}: {rel(p)}")

    # 7. Glossary: alphabetical, entries short.
    for p, e in standing.items():
        if not (p.name.lower().endswith("_glossary.md") or (e["fm"] or {}).get("type") == "glossary"):
            continue
        body = strip_frontmatter(e["text"])
        parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.MULTILINE)
        terms = parts[1::2]
        texts = parts[2::2]
        if [t.casefold() for t in terms] != sorted(t.casefold() for t in terms):
            warnings.append(f"{tag} glossary headings are not in alphabetical order: {rel(p)}")
        for t, txt in zip(terms, texts):
            n = len(txt.split())
            if n > GLOSSARY_ENTRY_WORDS:
                warnings.append(f"{tag} glossary entry '{t}' is {n} words; "
                                f"more than a paragraph belongs on a page: {rel(p)}")

    # 8. Comments from the user (lines that start `MTM:`) waiting to be acted on.
    for p, e in {**maps, **pages}.items():
        n = len(MTM_LINE_RE.findall(strip_code(e["text"])))
        if n:
            infos.append(f"{tag} {n} MTM comment(s) waiting: {rel(p)}")

    # 9. Public tier: nothing private.
    if standalone:
        check_links_inside(root, tag, md, errors)
    if public:
        check_public(root, tag, md, exclude, errors)
        if entry.get("sources"):
            warnings.append(f"{tag} public wiki has a sources folder; it should link to papers, not hold them")

    # A project's wiki must make sense to a reader who has nothing else.
    if entry.get("standalone"):
        check_standalone(root, tag, pages, errors, warnings)

    # 10. Tally.
    tally: dict[str, int] = {}
    for e in pages.values():
        for lab in parse_list((e["fm"] or {}).get("verification")) or ["(unlabelled)"]:
            tally[lab] = tally.get(lab, 0) + 1
    for lab in sorted(tally):
        infos.append(f"{tag} verification={lab}: {tally[lab]} page(s)")

    # 11. Files git would track: size, generated data, attachments.
    file_hygiene.check_tree(root, tag, errors, warnings, infos, skip_rel=exclude)

    # 12. Fetched sources are unchanged.
    #     The sources are shared, so a project's wiki leaves this to the general wiki.
    if (entry.get("sources") and not entry.get("standalone")
            and Path(entry["sources"]).expanduser().is_dir()):
        check_sources(Path(entry["sources"]).expanduser(), tag, errors, warnings, infos)

    return {"index": len(index), "maps": len(maps), "pages": len(pages), "standing": len(standing)}


def check_standalone(root: Path, tag: str, pages: dict, errors: list, warnings: list) -> None:
    """A project's wiki: its own repository, bibliography and citations."""
    if not (root / ".git").exists():
        warnings.append(f"{tag} not a git repository; the vault's repository ignores project wikis, "
                        f"so nothing keeps its history")
    bib = root / "library.bib"
    keys = set(BIB_KEY_RE.findall(bib.read_text(errors="replace"))) if bib.is_file() else set()
    for p, e in pages.items():
        fm = e["fm"] or {}
        if fm.get("status") == "superseded":
            continue
        missing = [k for k in parse_list(fm.get("sources")) or [] if k not in keys]
        if missing:
            errors.append(f"{tag} source(s) not in the wiki's own library.bib {missing}: {p.relative_to(root)}")
        for line in SOURCE_LINE_RE.findall(strip_frontmatter(e["text"])):
            if not CITATION_RE.search(re.sub(r"`[^`]*`", "", line)):
                warnings.append(f"{tag} a `> Source:` line gives only a file, which readers do not have; "
                                f"add the citation: {p.relative_to(root)}")
                break


def check_sources(sources: Path, tag: str, errors: list, warnings: list, infos: list) -> None:
    """Compare each folder with a source.json against its recorded checksums."""
    try:
        folders = arxiv_fetch.source_folders(sources, None)
    except arxiv_fetch.Abort:
        return
    for folder in folders:
        name = folder.relative_to(sources).as_posix()
        summary, problems, missing = arxiv_fetch.verify_one(folder)
        for pr in problems:
            errors.append(f"{tag} source {name}: {pr}")
        if summary == "no checksums recorded":
            warnings.append(f"{tag} source {name} has no checksums; ask the user whether to run "
                            f"`arxiv_fetch.py verify <sources> --only {folder.name} --record`")
        if missing:
            infos.append(f"{tag} source {name}: {len(missing)} file(s) missing; "
                         f"`arxiv_fetch.py restore` can download them")


def check_links_inside(root: Path, tag: str, md: dict, errors: list) -> None:
    """Every markdown link leads to a file inside the wiki."""
    top = root.resolve()
    for p, text in md.items():
        body = strip_frontmatter(text)
        for target in MDLINK_RE.findall(body):
            t = target.split("#", 1)[0].split("?", 1)[0]
            if not t or re.match(r"^[a-z][a-z0-9+.-]*:", t, re.I):   # web links, mailto: and the like
                continue
            dest = (p.parent / urllib.parse.unquote(t)).resolve()
            if t.startswith(("/", "~")) or (dest != top and top not in dest.parents):
                errors.append(f"{tag} wiki links outside itself ({target}): {p.relative_to(root)}")
            elif not dest.exists():
                errors.append(f"{tag} broken link ({target}): {p.relative_to(root)}")


def check_public(root: Path, tag: str, md: dict, exclude: set, errors: list) -> None:
    """A public wiki: no file it tracks holds private text.

    This catches paths and markers, not private ideas written out in words; the
    user reading each page before it is published is still the main control.
    """
    files = [f for f in walk(root, exclude) if f.is_file() and f.name != ".DS_Store"]
    rels = [f.relative_to(root).as_posix() for f in files]
    ignored = file_hygiene.git_ignored(root, rels) or set()
    for f, r in zip(files, rels):
        if r in ignored:
            continue
        try:
            raw = f.read_bytes()
        except OSError:
            continue
        if b"\0" in raw[:8192]:
            continue   # binary; its size is checked elsewhere
        text = raw.decode("utf-8", "replace")
        local = URL_RE.sub(" ", text)   # web addresses may contain these folder names
        found = sorted({m.group(0) for m in PRIVATE_PATH_RE.finditer(local)}
                       | {x for x in PRIVATE_TEXT if x in local})
        if found:
            errors.append(f"{tag} public wiki mentions private material {found}: {r}")
        if MTM_LINE_RE.search(text):
            errors.append(f"{tag} public wiki holds an MTM: line, which is private: {r}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Structural checks for a wiki.")
    ap.add_argument("--registry", help="registry.json (default: $AGENTS_REGISTRY, else ~/agents/registry.json)")
    ap.add_argument("--wiki", help="check only this wiki (default: all); a project's wiki is <project>-wiki")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        reg, reg_path = agents_registry.load(args.registry)
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    wikis = reg.get("wikis", [])
    if args.wiki:
        wikis = [w for w in wikis if w["name"] == args.wiki]
    if not wikis:
        print(f"no wiki named {args.wiki!r} in {reg_path}", file=sys.stderr)
        return 2

    errors: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []
    user_tag = reg.get("user_tag", DEFAULT_USER_TAG)
    stats = {w["name"]: check_wiki({"user_tag": user_tag, **w}, errors, warnings, infos) for w in wikis}

    if args.json:
        print(json.dumps({"registry": str(reg_path), "errors": errors, "warnings": warnings,
                          "info": infos, "stats": stats}, indent=2))
    else:
        print(f"registry: {reg_path}")
        for x in errors:
            print(f"ERROR   {x}")
        for x in warnings:
            print(f"WARN    {x}")
        for x in infos:
            print(f"INFO    {x}")
        print(f"\n{len(errors)} error(s), {len(warnings)} warning(s). "
              f"Pages: {sum(s.get('pages', 0) for s in stats.values())}, "
              f"maps: {sum(s.get('maps', 0) for s in stats.values())}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
