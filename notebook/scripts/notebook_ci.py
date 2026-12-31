#!/usr/bin/env python3
"""Notebook CI: structural checks for the notebook (references/subnotebook-structure.md).

Run before committing notebook changes. It reads files only. Its one outside
call is `git check-ignore`, which only reads, to see whether nested
repositories and generated data are ignored.

It also applies the file rules in file_hygiene.py to every file git would
track: files over 5 MiB are reported and over 25 MiB are errors, and generated
data in checks/ or images outside the attachment folder are reported.

With a "vault" in the registry it checks the notebook of every project, and the vault's
own index (<vault>_index.md): that it links every project, and that each project's index
gives the paths of its papers, code and public wiki.

Checked pages are markdown files whose frontmatter has a `project:` or `notebook:` key.
Indexes (*_index.md), glossaries (*_glossary.md) and the project ledgers
(*_log.md, *_handoff.md, *_verification-receipts.md) are link checked.

Exit codes: 0 = clean or warnings only, 1 = errors, 2 = bad arguments.

Usage:
    notebook_ci.py [--registry PATH] [--notebook NAME] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import file_hygiene  # noqa: E402
import agents_registry  # noqa: E402


WIKILINK_RE = re.compile(r"\[\[([^\]|#]+?)\\?(?:#([^\]|]*?))?\\?(?:\|[^\]]*)?\]\]")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
CODE_FENCE_RE = re.compile(r"^\s*```.*?^\s*```\s*$", re.DOTALL | re.MULTILINE)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$", re.MULTILINE)
NAV_RE = {k: re.compile(r"\*\*" + k + r":?\*\*:?\s*(\[\[[^\]]+\]\]|_\(.*?\)_|\S+)", re.I)
          for k in ("Up", "Prev", "Next")}
DATED_NAME_RE = re.compile(r"_\d{4}-\d{2}-\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MTM_LINE_RE = re.compile(r"^\s*(?:>\s*)*MTM:", re.MULTILINE)

# The roles of the files in a calculation package, in reading order.
ROLES = ("summary", "problem", "calculation", "verification", "appendix", "attempts")
STANDING_SUFFIXES = ("_index", "_glossary", "_log", "_handoff", "_verification-receipts")
ROLE_RE = re.compile(r"^(?P<topic>[a-z0-9-]+)_(?P<role>[a-z]+)(?:-(?P<part>\d{2}))?(?:-v(?P<v>\d+))?$")
VALID_STATUS = {"draft", "open", "checked", "promoted", "superseded"}
DEFAULT_USER_TAG = "User"  # used when the registry gives no "user_tag"
BASE_MARKERS = {"none", "numerical", "CAS"}
SCRIPT_MARKERS = {"numerical", "CAS"}
LEDGER_SUFFIXES = ("_log", "_handoff", "_verification-receipts")
SPLIT_HINT = 1500  # words; a hint to split, not a limit

SKIP_DIRS = {".git", ".obsidian", ".trash", "__pycache__", "output"}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def parse_frontmatter(text: str) -> dict:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}
    fm: dict[str, str] = {}
    key = None
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        if line.startswith((" ", "\t", "-")) and key:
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
    text = CODE_FENCE_RE.sub("", strip_frontmatter(text))
    return re.sub(r"`[^`\n]*`", "", text)


def links_in(text: str) -> list[tuple[str, str | None]]:
    out = []
    for target, heading in WIKILINK_RE.findall(strip_code(text)):
        out.append((target.strip().rstrip("\\"), (heading or "").strip().rstrip("\\") or None))
    return out


def headings_in(text: str) -> set[str]:
    return {h.strip().lower() for _, h in HEADING_RE.findall(strip_code(text))}


def walk(root: Path, skip_rel: frozenset[str] | set[str] = frozenset()):
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        rel = Path(dirpath).relative_to(root)
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and (rel / d).as_posix() not in skip_rel]
        for f in filenames:
            yield Path(dirpath) / f


def nav_target(text: str, key: str) -> str | None:
    """The stem a **Prev:** or **Next:** link points at, or None."""
    m = NAV_RE[key].search(strip_code(text))
    if not m:
        return None
    lm = WIKILINK_RE.match(m.group(1))
    return Path(lm.group(1).strip().rstrip("\\")).stem.lower() if lm else ""


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------

def check_notebook(nb: dict, errors: list, warnings: list, infos: list) -> dict:
    name = nb["name"]
    tag = f"[{name}]"
    root = Path(nb["path"]).expanduser()
    valid_markers = BASE_MARKERS | {nb.get("user_tag", DEFAULT_USER_TAG)}
    if not root.exists():
        errors.append(f"{tag} registered path does not exist: {root}")
        return {}

    def rel(p: Path) -> str:
        return str(p.relative_to(root))

    files = [p for p in walk(root) if p.is_file()]
    md = {p: p.read_text(errors="replace") for p in files if p.suffix == ".md"}

    pages, indexes, glossaries, ledgers, others = {}, {}, {}, {}, {}
    for p, text in md.items():
        fm = parse_frontmatter(text)
        e = {"text": text, "fm": fm}
        stem = p.stem.lower()
        if stem.endswith("_index") or stem == "index":
            indexes[p] = e
        elif stem.endswith("_glossary") or stem.startswith("glossary"):
            glossaries[p] = e
        elif stem.endswith(LEDGER_SUFFIXES):
            ledgers[p] = e
        elif "project" in fm or "notebook" in fm:
            pages[p] = e
        else:
            others[p] = e  # the user's own notes and legacy files: not checked

    # Link resolution covers the notebook and the folders it may link into.
    resolve: dict[str, Path] = {p.stem.lower(): p for p in md}
    resolve_text: dict[Path, str] = dict(md)
    all_names = {p.name.lower() for p in files}
    for lr in nb.get("link_roots", []):
        lr = Path(lr).expanduser()
        if not lr.exists():
            continue
        for p in walk(lr):
            if p.is_file():
                all_names.add(p.name.lower())
                if p.suffix == ".md":
                    resolve.setdefault(p.stem.lower(), p)

    def text_of(p: Path) -> str:
        if p not in resolve_text:
            try:
                resolve_text[p] = p.read_text(errors="replace")
            except OSError:
                resolve_text[p] = ""
        return resolve_text[p]

    checked = {**pages, **indexes, **glossaries, **ledgers}

    # 1. Name clashes: across the notebook and every link root (one vault).
    seen: dict[str, Path] = {}
    vault_md = list(md)
    for lr in nb.get("link_roots", []):
        lr = Path(lr).expanduser()
        if lr.exists():
            vault_md += [p for p in walk(lr) if p.suffix == ".md" and p not in md]
    for p in vault_md:
        s = p.stem.lower()
        if s == "readme":   # one per repository, and never linked by name
            continue
        if s in seen and seen[s] != p:
            if seen[s] in md or p in md:   # a clash elsewhere is reported where it is
                errors.append(f"{tag} file name used twice (Obsidian links become ambiguous): {seen[s]} and {p}")
        else:
            seen[s] = p

    # 2. Links and heading links.
    linked: set[str] = set()
    for p, e in checked.items():
        for target, heading in links_in(e["text"]):
            tpath = Path(target)
            if tpath.suffix and tpath.suffix != ".md":
                if tpath.name.lower() not in all_names:
                    warnings.append(f"{tag} broken link [[{target}]] in {rel(p)}")
                continue
            stem = tpath.stem.lower()
            linked.add(stem)
            if stem not in resolve:
                (errors if p in indexes else warnings).append(
                    f"{tag} broken link [[{target}]] in {'index' if p in indexes else 'page'} {rel(p)}")
            elif heading and heading.lower() not in headings_in(text_of(resolve[stem])):
                warnings.append(f"{tag} link to missing heading [[{target}#{heading}]] in {rel(p)}")

    # 3. Orphans and index coverage.
    index_links = {t.lower() for e in indexes.values() for t, _ in links_in(e["text"])}
    for p, e in pages.items():
        if p.parent != root:
            warnings.append(f"{tag} page in a subfolder; keep every page directly in the notebook "
                            f"and group pages in the index: {rel(p)}")
        if p.stem.lower() not in linked:
            warnings.append(f"{tag} orphan page (nothing links to it): {rel(p)}")
        elif p.stem.lower() not in index_links and e["fm"].get("status") != "superseded":
            warnings.append(f"{tag} page not listed in any index: {rel(p)}")

    # 4. Standing files.
    for suffix in STANDING_SUFFIXES:
        if not (root / f"{name}{suffix}.md").exists():
            warnings.append(f"{tag} no {name}{suffix}.md")

    # 5. Navigation: Up present; Prev and Next reciprocal.
    stem_to_page = {p.stem.lower(): p for p in pages}
    for p, e in pages.items():
        fm = e["fm"]
        if fm.get("status") == "superseded":
            continue
        if nav_target(e["text"], "Up") is None:
            warnings.append(f"{tag} no **Up:** link: {rel(p)}")
        for key, back in (("Next", "Prev"), ("Prev", "Next")):
            t = nav_target(e["text"], key)
            if t and t in stem_to_page:
                if nav_target(pages[stem_to_page[t]]["text"], back) != p.stem.lower():
                    warnings.append(f"{tag} {rel(p)} has **{key}:** [[{t}]], "
                                    f"but that page's **{back}:** does not point back")

    # 6. File names.
    for p in pages:
        stem = p.stem
        if DATED_NAME_RE.search(stem):
            infos.append(f"{tag} file name carries a date (old convention): {rel(p)}")
            continue
        m = ROLE_RE.match(stem)
        if m and m.group("role") in ROLES:
            if not SLUG_RE.match(m.group("topic")):
                warnings.append(f"{tag} topic slug should be lowercase words joined by hyphens: {rel(p)}")
        elif "_" in stem:
            warnings.append(f"{tag} unrecognised package role in file name "
                            f"(roles: {', '.join(ROLES)}): {rel(p)}")
        elif not SLUG_RE.match(stem):
            warnings.append(f"{tag} file name should be lowercase words joined by hyphens: {rel(p)}")

    check_packages(pages, tag, warnings)

    # 7. Frontmatter and evidence for markers.
    for p, e in pages.items():
        fm = e["fm"]
        status = fm.get("status")
        if status is None:
            warnings.append(f"{tag} missing 'status:': {rel(p)}")
        elif status not in VALID_STATUS:
            errors.append(f"{tag} invalid status {status!r} (valid: {sorted(VALID_STATUS)}): {rel(p)}")
        if status == "superseded":
            if not fm.get("superseded_by"):
                warnings.append(f"{tag} superseded page has no 'superseded_by:': {rel(p)}")
            continue
        if status == "promoted" and not fm.get("promoted_to"):
            warnings.append(f"{tag} promoted page has no 'promoted_to:': {rel(p)}")
        for field in ("date", "author"):
            if not fm.get(field):
                warnings.append(f"{tag} missing '{field}:': {rel(p)}")
        marker = fm.get("verification")
        if marker is None:
            warnings.append(f"{tag} missing 'verification:': {rel(p)}")
        elif marker not in valid_markers:
            errors.append(f"{tag} invalid verification marker {marker!r} "
                          f"(valid: {sorted(valid_markers)}): {rel(p)}")
        elif marker in SCRIPT_MARKERS:
            refs = re.findall(r"checks/[\w./-]+", strip_frontmatter(e["text"]))
            if not any((p.parent / r).exists() or (root / r).exists() for r in refs):
                errors.append(f"{tag} marker {marker!r} but no existing file under checks/ is linked: {rel(p)}")
        words = len(strip_frontmatter(e["text"]).split())
        if words > SPLIT_HINT:
            infos.append(f"{tag} page is {words} words; consider a lead page with linked step pages: {rel(p)}")

    # 8. Glossaries: alphabetical headings.
    for p, e in glossaries.items():
        terms = re.findall(r"^##\s+(.+?)\s*$", strip_frontmatter(e["text"]), re.MULTILINE)
        if [t.casefold() for t in terms] != sorted(t.casefold() for t in terms):
            warnings.append(f"{tag} glossary headings are not in alphabetical order: {rel(p)}")

    # 9. Tallies.
    tally: dict[str, int] = {}
    for e in pages.values():
        m = e["fm"].get("verification", "none") or "none"
        tally[m] = tally.get(m, 0) + 1
    for m in sorted(tally):
        infos.append(f"{tag} verification={m}: {tally[m]} page(s)")
    n_mtm = sum(len(MTM_LINE_RE.findall(strip_code(e["text"]))) for e in pages.values())
    if n_mtm:
        infos.append(f"{tag} {n_mtm} MTM line(s) in pages")

    # 10. Files git would track: size, generated data, attachments.
    file_hygiene.check_tree(root, tag, errors, warnings, infos)

    return {"pages": len(pages), "indexes": len(indexes), "glossaries": len(glossaries),
            "ledgers": len(ledgers), "unchecked": len(others)}


def check_packages(pages: dict, tag: str, warnings: list) -> None:
    """A calculation package: the files `<topic>_<role>.md`."""
    packages: dict[str, dict[str, list]] = {}
    for p, e in pages.items():
        m = ROLE_RE.match(p.stem)
        if not m or m.group("role") not in ROLES:
            continue
        topic = m.group("topic")
        if e["fm"].get("status") != "superseded":
            packages.setdefault(topic, {}).setdefault(m.group("role"), []).append(e["fm"])
    for topic, roles in sorted(packages.items()):
        if "problem" not in roles:
            warnings.append(f"{tag} package {topic} has no {topic}_problem.md")
        if "calculation" in roles and "summary" not in roles:
            warnings.append(f"{tag} package {topic} has a calculation but no {topic}_summary.md")
        fms = [fm for group in roles.values() for fm in group]
        checked = any(fm.get("status") in ("checked", "promoted")
                      or fm.get("verification", "none") != "none" for fm in fms)
        if checked and "verification" not in roles:
            warnings.append(f"{tag} package {topic} is marked as checked but has no {topic}_verification.md")


def check_vault(vault: Path, base: Path, projects: list[str], errors: list, warnings: list) -> None:
    """The vault's index links every project; each project's index gives its other folders."""
    tag = f"[{vault.name}]"
    index = vault / f"{vault.name}_index.md"
    links: set[str] = set()
    if index.is_file():
        names = {p.stem.lower() for p in walk(vault) if p.suffix == ".md"}
        links = {Path(t).stem.lower() if t.endswith(".md") else Path(t).name.lower()
                 for t, _ in links_in(index.read_text(errors="replace"))}
        for t in sorted(links - names):
            errors.append(f"{tag} broken link [[{t}]] in {index.name}")
    else:
        warnings.append(f"{tag} no {index.name} at the top of the vault")
    for proj in projects:
        if not SLUG_RE.match(proj):
            warnings.append(f"{tag} project name should be lowercase words joined by hyphens: {proj}")
        if index.is_file() and f"{proj}_index".lower() not in links:
            warnings.append(f"{tag} project {proj} is not linked from {index.name}")
        pindex = vault / proj / "notebook" / f"{proj}_index.md"
        text = pindex.read_text(errors="replace") if pindex.is_file() else ""
        folders = [d for kind in ("papers", "code") if (base / kind / proj).is_dir()
                   for d in sorted((base / kind / proj).iterdir())
                   if d.is_dir() and not d.name.startswith(".")]
        if (base / "public" / proj).is_dir():
            folders.append(base / "public" / proj)
        for d in folders:
            path = d.relative_to(base).as_posix()
            if not re.search(re.escape(path) + r"(?![\w-])", text):
                warnings.append(f"{tag} {proj}_index.md does not give the path {path}/")
    for kind in ("papers", "code"):
        if (base / kind).is_dir():
            for d in sorted((base / kind).iterdir()):
                if d.is_dir() and not d.name.startswith(".") and d.name not in projects:
                    warnings.append(f"{tag} {kind}/{d.name}/ does not have the name of a project")


def check_nested_repos(repo_root: str, errors: list, infos: list) -> None:
    """A git repository nested inside a registered repository must be ignored by it."""
    root = Path(repo_root).expanduser()
    if not (root / ".git").exists():
        infos.append(f"repository {root} has no .git; nested repository check skipped")
        return
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        here = Path(dirpath)
        # a .git folder, or a .git file as in a worktree or submodule
        if here != root and (".git" in dirnames or ".git" in filenames):
            rel = here.relative_to(root).as_posix()
            res = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", rel + "/"],
                                 capture_output=True)
            if res.returncode == 1:
                errors.append(f"nested repository not ignored by {root} (its files would be "
                              f"tracked twice): {here}")
            elif res.returncode not in (0, 1):
                infos.append(f"could not check whether {here} is ignored: "
                             f"{res.stderr.decode(errors='replace').strip()}")
        dirnames[:] = [d for d in dirnames if d != ".git" and d not in SKIP_DIRS]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Structural checks for the notebook.")
    ap.add_argument("--registry", help="registry.json (default: $AGENTS_REGISTRY, else ~/agents/registry.json)")
    ap.add_argument("--notebook", help="check only this notebook (a project's name)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        reg, reg_path = agents_registry.load(args.registry)
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    notebooks = reg.get("notebooks", [])
    if args.notebook:
        notebooks = [n for n in notebooks if n["name"] == args.notebook]
        if not notebooks:
            print(f"no notebook named {args.notebook!r} in {reg_path}", file=sys.stderr)
            return 2

    errors: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []
    user_tag = reg.get("user_tag", DEFAULT_USER_TAG)
    stats = {nb["name"]: check_notebook({"user_tag": user_tag, **nb}, errors, warnings, infos)
             for nb in notebooks}
    if reg.get("vault") and not args.notebook:
        check_vault(Path(reg["vault"]), reg_path.resolve().parent, reg.get("projects", []), errors, warnings)
    for repo in reg.get("repos", []):
        check_nested_repos(repo, errors, infos)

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
              f"Pages checked: {sum(s.get('pages', 0) for s in stats.values())}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
