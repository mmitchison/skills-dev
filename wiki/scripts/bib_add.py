#!/usr/bin/env python3
"""Add or refresh BibTeX entries in a wiki bibliography, from Crossref and arXiv.

    bib_add.py --bib library.bib add 2407.13820            # dry run: show the entry
    bib_add.py --bib library.bib add 2407.13820 --write    # append it
    bib_add.py --bib library.bib add 10.1007/BF01234567    # by DOI
    bib_add.py --bib library.bib add 2407.13820 --key foo2024bar
    bib_add.py --bib library.bib add 2407.13820 --inspire  # try INSPIRE-HEP first
    bib_add.py --bib library.bib refresh                   # dry run: preprints since published?
    bib_add.py --bib library.bib refresh --write

Sources:
- a DOI is looked up in Crossref, which returns BibTeX for the published version;
- an arXiv identifier is looked up in the arXiv API. If arXiv reports a DOI for
  the paper, the published version's BibTeX comes from Crossref and the arXiv
  fields (eprint, archivePrefix, primaryClass) are added to it; otherwise the
  entry is built from the arXiv record alone;
- with --inspire, INSPIRE-HEP is tried first (it suits high energy physics).

RULES (read before changing this file)
--------------------------------------
A fabricated or mistaken reference is worse than none. Therefore:

  1. No language model is involved: HTTP -> parse -> file. Every field written is
     passed through from what an API returned; nothing is inferred or completed.
     The only change made to values is collapsing runs of white space.
  2. Identity is verified: the record must carry the exact identifier asked for
     (the DOI, or the arXiv id), or the script aborts.
  3. Doubt aborts: zero or several hits, a network error or an unparseable reply
     give a non-zero exit and no write.
  4. `refresh` matches on identifier only, never on title or author, never
     renames a key, fills only fields that are empty or placeholders, and
     reports conflicts for a person to decide. `year` is reported, never rewritten.
  5. Nothing is written without --write.

The citation key is the only choice the script makes. It is printed for
confirmation and can be overridden with --key.

Contact address: Crossref asks automated clients for one. Pass --mailto or set
BIB_MAILTO to include one; by default none is sent.
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DEFAULT_BIB = "library.bib"
TIMEOUT = 30
ARXIV_DELAY = 3.0  # seconds between arXiv API calls, as arXiv asks
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"

STOPWORDS = {"a", "an", "the", "on", "is", "are", "of", "in", "for", "to", "and"}
REFRESHABLE = ("doi", "journal", "volume", "number", "pages")
PLACEHOLDER_RE = re.compile(r"^\s*(arxiv([ :]|$)|preprint\b|submitted\b|to appear\b)", re.I)
FIELD_ORDER = ["author", "title", "journal", "volume", "number", "pages", "year",
               "doi", "eprint", "archivePrefix", "primaryClass", "publisher", "note"]


class Abort(Exception):
    """Any condition under which writing a reference would be unsafe."""


# --------------------------------------------------------------------------
# network
# --------------------------------------------------------------------------

_last_arxiv_call = 0.0


def user_agent(mailto: str | None) -> str:
    ua = "bib_add.py (research wiki bibliography)"
    return f"{ua}; mailto:{mailto}" if mailto else ua


def _get(url: str, mailto: str | None = None, accept: str | None = None) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent(mailto)})
    if accept:
        req.add_header("Accept", accept)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise Abort(f"HTTP {e.code} from {url}")
    except Exception as e:  # noqa: BLE001 - the network layer fails in many ways
        raise Abort(f"network error for {url}: {e}")


def _get_arxiv(url: str, mailto: str | None = None) -> str:
    global _last_arxiv_call
    wait = ARXIV_DELAY - (time.monotonic() - _last_arxiv_call)
    if _last_arxiv_call and wait > 0:
        time.sleep(wait)
    try:
        return _get(url, mailto)
    finally:
        _last_arxiv_call = time.monotonic()


# --------------------------------------------------------------------------
# identifiers
# --------------------------------------------------------------------------

def normalise_arxiv(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^arxiv:", "", s, flags=re.I)
    s = re.sub(r"^https?://(export\.)?arxiv\.org/(abs|pdf)/", "", s, flags=re.I)
    s = re.sub(r"\.pdf$", "", s)
    s = re.sub(r"v\d+$", "", s)
    return s


def normalise_doi(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^doi:", "", s, flags=re.I)
    s = re.sub(r"^https?://(dx\.)?doi\.org/", "", s, flags=re.I)
    return s


def looks_like_doi(s: str) -> bool:
    return normalise_doi(s).startswith("10.")


# --------------------------------------------------------------------------
# sources
# --------------------------------------------------------------------------

def fetch_crossref(doi: str, mailto: str | None = None) -> tuple[str, str]:
    doi = normalise_doi(doi)
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}/transform/application/x-bibtex"
    body = _get(url, mailto, accept="application/x-bibtex").strip()
    if not body.startswith("@"):
        raise Abort(f"Crossref returned no BibTeX for {doi!r}")
    if len(re.findall(r"^\s*@\w+\s*\{", body, re.M)) != 1:
        raise Abort(f"Crossref returned more than one entry for {doi!r}; refusing to guess")
    return body, url


def fetch_inspire(ident: str, mailto: str | None = None) -> tuple[str, str]:
    if looks_like_doi(ident):
        url = f"https://inspirehep.net/api/doi/{normalise_doi(ident)}?format=bibtex"
    else:
        url = f"https://inspirehep.net/api/arxiv/{normalise_arxiv(ident)}?format=bibtex"
    body = _get(url, mailto).strip()
    n = len(re.findall(r"^@\w+\{", body, re.M))
    if n != 1:
        raise Abort(f"INSPIRE returned {n} entries for {ident!r}; refusing to guess")
    return body, url


def parse_arxiv_atom(xml_text: str) -> list[dict]:
    """Entries of an arXiv API reply as plain dicts."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise Abort(f"could not parse the arXiv reply: {e}")
    out = []
    for entry in root.findall(f"{ATOM}entry"):
        def text(tag: str) -> str:
            el = entry.find(tag)
            return " ".join((el.text or "").split()) if el is not None else ""
        abs_id = text(f"{ATOM}id")
        m = re.search(r"arxiv\.org/abs/(.+?)(v\d+)?$", abs_id)
        if not m:
            continue
        prim = entry.find(f"{ARXIV_NS}primary_category")
        out.append({
            "id": m.group(1),
            "version": (m.group(2) or "").lstrip("v"),
            "title": text(f"{ATOM}title"),
            "authors": [" ".join((a.findtext(f"{ATOM}name") or "").split())
                        for a in entry.findall(f"{ATOM}author")],
            "published": text(f"{ATOM}published"),
            "updated": text(f"{ATOM}updated"),
            "doi": text(f"{ARXIV_NS}doi"),
            "journal_ref": text(f"{ARXIV_NS}journal_ref"),
            "primary_class": prim.get("term", "") if prim is not None else "",
            "abstract": text(f"{ATOM}summary"),
        })
    return out


def fetch_arxiv_record(arxiv_id: str, mailto: str | None = None) -> tuple[dict, str]:
    ident = normalise_arxiv(arxiv_id)
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"id_list": ident})
    entries = parse_arxiv_atom(_get_arxiv(url, mailto))
    entries = [e for e in entries if e["id"].lower() == ident.lower()]
    if len(entries) != 1:
        raise Abort(f"arXiv returned {len(entries)} matching records for {ident!r}; refusing to guess")
    if not entries[0]["title"] or not entries[0]["authors"]:
        raise Abort(f"arXiv record for {ident!r} has no title or authors")
    return entries[0], url


def arxiv_fields(rec: dict) -> dict[str, str]:
    """BibTeX fields taken directly from an arXiv record."""
    f = {"eprint": rec["id"], "archivePrefix": "arXiv"}
    if rec.get("primary_class"):
        f["primaryClass"] = rec["primary_class"]
    return f


def entry_from_arxiv(rec: dict) -> tuple[str, str, dict[str, str]]:
    fields = {"author": " and ".join(rec["authors"]), "title": rec["title"],
              "year": rec["published"][:4]}
    fields.update(arxiv_fields(rec))
    return "misc", "", fields


# --------------------------------------------------------------------------
# BibTeX parsing and rendering
# --------------------------------------------------------------------------

def parse_entry(bib: str) -> tuple[str, str, dict[str, str]]:
    """Split one BibTeX entry into (type, key, {field: value})."""
    m = re.match(r"\s*@(\w+)\s*\{\s*([^,\s]+)\s*,(.*)\}\s*$", bib.strip(), re.S)
    if not m:
        raise Abort("could not parse BibTeX")
    etype, key, body = m.group(1), m.group(2).strip(), m.group(3)
    fields: dict[str, str] = {}
    i, n = 0, len(body)
    name_re = re.compile(r"([A-Za-z][\w-]*)\s*=\s*")
    while i < n:
        fm = name_re.search(body, i)
        if not fm:
            break
        name = fm.group(1)
        j = fm.end()
        if j >= n:
            break
        if body[j] == "{":
            depth, k = 0, j
            while k < n:
                if body[k] == "{":
                    depth += 1
                elif body[k] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            val, i = body[j + 1:k], k + 1
        elif body[j] == '"':
            k = body.find('"', j + 1)
            k = n if k < 0 else k
            val, i = body[j + 1:k], k + 1
        else:
            k = j
            while k < n and body[k] not in ",\n}":
                k += 1
            val, i = body[j:k].strip(), k
        canonical = {"archiveprefix": "archivePrefix", "primaryclass": "primaryClass"}.get(name.lower(), name.lower())
        fields[canonical] = " ".join(val.split())
    return etype, key, fields


def split_entries(text: str) -> list[tuple[int, int, str]]:
    """(start, end, entry text) for each entry, matching braces properly."""
    out = []
    for m in re.finditer(r"@\w+\s*\{", text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if text[line_start:m.start()].lstrip().startswith("%"):
            continue  # the @ is inside a comment line
        depth, k = 0, m.end() - 1
        while k < len(text):
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
                if depth == 0:
                    out.append((m.start(), k + 1, text[m.start():k + 1]))
                    break
            k += 1
    return out


def existing_entries(text: str) -> list[tuple[str, str, dict[str, str]]]:
    out = []
    for _, _, raw in split_entries(text):
        try:
            out.append(parse_entry(raw))
        except Abort:
            continue
    return out


def render(etype: str, key: str, fields: dict[str, str]) -> str:
    keys = [k for k in FIELD_ORDER if k in fields] + sorted(k for k in fields if k not in FIELD_ORDER)
    width = max(len(k) for k in keys)
    lines = [f"@{etype}{{{key},"] + [f"    {k.ljust(width)} = {{{fields[k]}}}," for k in keys]
    lines[-1] = lines[-1].rstrip(",")
    return "\n".join(lines + ["}"])


# --------------------------------------------------------------------------
# keys (Google Scholar style: NameYearFirstword)
# --------------------------------------------------------------------------

def _strip_latex(s: str) -> str:
    s = re.sub(r"\\[a-zA-Z]+\s*", "", s)
    return re.sub(r"[{}$\\]", "", s)


def _asciify(s: str) -> str:
    """Drop non-ASCII characters, as Google Scholar does (Mémoire -> mmoire)."""
    return s.encode("ascii", "ignore").decode("ascii")


def surname_of(author_field: str) -> str:
    first = re.split(r"\s+and\s+", author_field.strip())[0].strip()
    first = _asciify(_strip_latex(first))
    surname = first.split(",")[0] if "," in first else (first.split() or [""])[-1]
    return re.sub(r"[^A-Za-z]", "", surname).lower()


def firstword_of(title_field: str) -> str:
    for w in re.findall(r"[A-Za-z0-9']+(?:-[A-Za-z0-9']+)*", _asciify(_strip_latex(title_field))):
        clean = re.sub(r"[^A-Za-z0-9]", "", w).lower()
        if clean and clean not in STOPWORDS:
            return clean
    return ""


def make_key(fields: dict[str, str]) -> str:
    name = surname_of(fields.get("author", ""))
    year = re.sub(r"[^0-9]", "", fields.get("year", ""))[:4]
    word = firstword_of(fields.get("title", ""))
    if not (name and year and word):
        raise Abort(f"cannot build a key from author={fields.get('author')!r} "
                    f"year={fields.get('year')!r} title={fields.get('title')!r}; use --key")
    return f"{name}{year}{word}"


def dedupe_key(key: str, taken: set[str]) -> str:
    if key not in taken:
        return key
    for suffix in "abcdefghijklmnopqrstuvwxyz":
        if key + suffix not in taken:
            return key + suffix
    raise Abort(f"cannot disambiguate key {key!r}")


# --------------------------------------------------------------------------
# verification
# --------------------------------------------------------------------------

def verify_doi(want: str, fields: dict[str, str], source: str) -> None:
    w, g = normalise_doi(want).lower(), normalise_doi(fields.get("doi", "")).lower()
    if w != g:
        raise Abort(f"identity check failed: asked {source} for doi {w!r}, record carries {g!r}")


def verify_arxiv(want: str, fields: dict[str, str], source: str) -> None:
    w, g = normalise_arxiv(want).lower(), normalise_arxiv(fields.get("eprint", "")).lower()
    if w != g:
        raise Abort(f"identity check failed: asked {source} for arXiv {w!r}, record carries {g!r}")


# --------------------------------------------------------------------------
# lookup
# --------------------------------------------------------------------------

def lookup(ident: str, inspire: bool = False, mailto: str | None = None,
           log=lambda m: print(m, file=sys.stderr)) -> tuple[str, str, dict[str, str], str, str]:
    """(type, upstream key, fields, source name, url) for a DOI or an arXiv id."""
    if inspire:
        try:
            bib, url = fetch_inspire(ident, mailto)
            etype, ukey, fields = parse_entry(bib)
            (verify_doi if looks_like_doi(ident) else verify_arxiv)(ident, fields, "INSPIRE")
            return etype, ukey, fields, "INSPIRE", url
        except Abort as e:
            log(f"  INSPIRE: {e}; trying Crossref and arXiv")

    if looks_like_doi(ident):
        bib, url = fetch_crossref(ident, mailto)
        etype, ukey, fields = parse_entry(bib)
        verify_doi(ident, fields, "Crossref")
        return etype, ukey, fields, "Crossref", url

    rec, aurl = fetch_arxiv_record(ident, mailto)
    if rec.get("doi"):
        log(f"  arXiv reports DOI {rec['doi']}; taking the published version from Crossref")
        bib, curl = fetch_crossref(rec["doi"], mailto)
        etype, ukey, fields = parse_entry(bib)
        verify_doi(rec["doi"], fields, "Crossref")
        for k, v in arxiv_fields(rec).items():
            fields.setdefault(k, v)
        verify_arxiv(ident, fields, "arXiv")
        return etype, ukey, fields, "Crossref and arXiv", f"{curl} ; {aurl}"
    etype, ukey, fields = entry_from_arxiv(rec)
    verify_arxiv(ident, fields, "arXiv")
    return etype, ukey, fields, "arXiv", aurl


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------

def read_bib(path: str) -> str:
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


def cmd_add(args) -> int:
    etype, upstream_key, fields, source, url = lookup(args.identifier, args.inspire, args.mailto)
    text = read_bib(args.bib)
    entries = existing_entries(text)
    taken = {k for _, k, _ in entries}

    for _, k, f in entries:
        if fields.get("eprint") and f.get("eprint") and \
                normalise_arxiv(f["eprint"]).lower() == normalise_arxiv(fields["eprint"]).lower():
            print(f"already present as {k!r} (same eprint). Use `refresh` to update it.", file=sys.stderr)
            return 2
        if fields.get("doi") and f.get("doi") and \
                normalise_doi(f["doi"]).lower() == normalise_doi(fields["doi"]).lower():
            print(f"already present as {k!r} (same doi).", file=sys.stderr)
            return 2

    if args.key and args.key in taken:
        raise Abort(f"--key {args.key!r} is already used in {args.bib}")
    key = args.key or dedupe_key(make_key(fields), taken)

    today = datetime.date.today().isoformat()
    block = (f"\n% Retrieved from {source} {today}: {url}\n"
             + (f"% upstream key {upstream_key}\n" if upstream_key else "")
             + render(etype, key, fields) + "\n")
    print(block)
    if not args.write:
        print(f"[dry run] would append {key!r} to {args.bib}; re-run with --write", file=sys.stderr)
        return 0
    with open(args.bib, "a", encoding="utf-8") as f:
        f.write(block)
    print(f"appended {key!r} to {args.bib}", file=sys.stderr)
    return 0


def plan_refresh(fields: dict[str, str], new: dict[str, str]) -> tuple[dict[str, str], list]:
    """Fields to fill, and conflicts to report, when `new` is the published record."""
    adds, conflicts = {}, []
    for fld in REFRESHABLE:
        got = new.get(fld)
        if not got:
            continue
        have = fields.get(fld)
        if not have or PLACEHOLDER_RE.match(have):
            adds[fld] = got
        elif " ".join(have.split()).lower() != " ".join(got.split()).lower():
            conflicts.append((fld, have, got))
    gy, hy = new.get("year"), fields.get("year")
    if gy and hy and gy.strip() != hy.strip():
        conflicts.append(("year", hy, gy))
    elif gy and not hy:
        adds["year"] = gy
    return adds, conflicts


def cmd_refresh(args) -> int:
    text = read_bib(args.bib)
    spans = split_entries(text)
    parsed = []
    for start, end, raw in spans:
        try:
            parsed.append((start, end, *parse_entry(raw)))
        except Abort:
            continue
    candidates = [c for c in parsed if c[4].get("eprint") and not (c[4].get("volume") and c[4].get("doi"))]
    if args.only:
        candidates = [c for c in candidates if c[3] == args.only]
        if not candidates:
            raise Abort(f"{args.only!r} is not an entry with an eprint and missing journal data")
    print(f"{len(candidates)} entr{'y' if len(candidates) == 1 else 'ies'} with an arXiv eprint "
          f"and missing journal data\n", file=sys.stderr)

    replacements = []
    n_fill = n_conf = 0
    for start, end, etype, key, fields in candidates:
        try:
            rec, _ = fetch_arxiv_record(fields["eprint"], args.mailto)
        except Abort as e:
            print(f"  {key:34s} skipped ({e})", file=sys.stderr)
            continue
        if not rec.get("doi"):
            print(f"  {key:34s} no DOI on arXiv yet (still unpublished, or not reported)", file=sys.stderr)
            continue
        try:
            bib, url = fetch_crossref(rec["doi"], args.mailto)
            _, _, new = parse_entry(bib)
            verify_doi(rec["doi"], new, "Crossref")
        except Abort as e:
            print(f"  {key:34s} skipped ({e})", file=sys.stderr)
            continue
        adds, conflicts = plan_refresh(fields, new)
        if conflicts:
            n_conf += 1
            print(f"  {key:34s} CONFLICT; these fields left alone:", file=sys.stderr)
            for fld, have, got in conflicts:
                print(f"      {fld}: local {have!r} vs Crossref {got!r}", file=sys.stderr)
        if not adds:
            continue
        n_fill += 1
        print(f"  {key:34s} fills " + ", ".join(f"{k}={v}" for k, v in adds.items()), file=sys.stderr)
        merged = dict(fields)
        merged.update(adds)
        today = datetime.date.today().isoformat()
        block = f"% Journal data added from Crossref {today}: {url}\n" + render(etype, key, merged)
        replacements.append((start, end, block))

    print(f"\n{n_fill} to fill, {n_conf} with conflicts", file=sys.stderr)
    if not args.write:
        print("[dry run] nothing written; re-run with --write", file=sys.stderr)
        return 0
    if replacements:
        updated = text
        for start, end, block in sorted(replacements, reverse=True):
            updated = updated[:start] + block + updated[end:]
        with open(args.bib, "w", encoding="utf-8") as f:
            f.write(updated)
        print(f"wrote {len(replacements)} update(s) to {args.bib}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Add or refresh BibTeX entries from Crossref and arXiv. "
                                            "Every field is passed through from an API.")
    p.add_argument("--bib", default=DEFAULT_BIB, help=f"bibliography file (default: {DEFAULT_BIB})")
    p.add_argument("--mailto", default=os.environ.get("BIB_MAILTO"),
                   help="contact address sent to the services (default: $BIB_MAILTO, else none)")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="add one paper by arXiv id or DOI")
    a.add_argument("identifier")
    a.add_argument("--key", help="override the generated NameYearFirstword key")
    a.add_argument("--inspire", action="store_true", help="try INSPIRE-HEP first")
    a.add_argument("--write", action="store_true", help="append (default: dry run)")
    a.set_defaults(func=cmd_add)

    r = sub.add_parser("refresh", help="fill in journal data for preprints since published")
    r.add_argument("--only", help="restrict to one key")
    r.add_argument("--write", action="store_true", help="apply (default: dry run)")
    r.set_defaults(func=cmd_refresh)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except Abort as e:
        print(f"ABORT: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
