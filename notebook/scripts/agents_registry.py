"""Find and read the registry: one file, `registry.json`, at the top of the agents folder.

It gives the user's tag, the git repositories, the Obsidian vault and the general wiki:

    {
      "user_tag": "MTM",
      "repos": ["research", "sources"],
      "vault": "research",
      "sources": "sources",
      "wikis": [{"name": "physics-wiki", "tier": "private", "path": "research/physics-wiki", ...}]
    }

Projects are found from the folders, not listed. A folder `<vault>/<project>/` that
holds `notebook/` or `wiki/` is a project:

- `<vault>/<project>/notebook/` is the notebook named `<project>`;
- `<vault>/<project>/wiki/` is the private wiki named `<project>-wiki`. It is marked
  `standalone`: it may be shared as a repository of its own, so it must make sense alone.

Wikis and notebooks elsewhere (a public wiki, say) are listed under "wikis" and "notebooks".

Paths may be absolute, start with ~, or be relative; relative paths are read
from the registry's own folder, so the agents folder can be moved without
editing the registry.

The registry is found in this order: the --registry argument; the environment
variable AGENTS_REGISTRY; ~/agents/registry.json. There is no search upwards
from the current folder, so a registry.json planted in a subfolder (in a
cloned repository under code/, say) is never picked up by accident. The
checkers print the path of the registry they used.

Used by wiki_ci.py and notebook_ci.py.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

FILE_NAME = "registry.json"
FALLBACK = Path("~/agents") / FILE_NAME
# Folders at the top of the vault that are never projects.
RESERVED = {"wiki", "notebook", "attachments"}


def find(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("AGENTS_REGISTRY")
    if env:
        return Path(env).expanduser()
    return FALLBACK.expanduser()


def _resolve(base: Path, p: str | None) -> str | None:
    if p is None:
        return None
    q = Path(p).expanduser()
    return str(q if q.is_absolute() else (base / q).resolve())


def find_projects(vault: Path) -> list[Path]:
    """The project folders of the vault: those that hold a notebook/ or a wiki/."""
    if not vault.is_dir():
        return []
    return [d for d in sorted(vault.iterdir())
            if d.is_dir() and not d.is_symlink() and not d.name.startswith(".")
            and d.name not in RESERVED
            and ((d / "notebook").is_dir() or (d / "wiki").is_dir())]


def _add_projects(reg: dict) -> None:
    """Add an entry for each project's notebook and wiki, unless one is already listed."""
    vault = Path(reg["vault"])
    listed = {e["path"] for e in reg["wikis"] + reg["notebooks"]}
    reg["projects"] = []
    for d in find_projects(vault):
        reg["projects"].append(d.name)
        nb, wiki = d / "notebook", d / "wiki"
        if nb.is_dir() and str(nb) not in listed:
            reg["notebooks"].append({"name": d.name, "path": str(nb), "project": d.name,
                                     "link_roots": [str(vault)]})
        if wiki.is_dir() and str(wiki) not in listed:
            entry = {"name": f"{d.name}-wiki", "path": str(wiki), "project": d.name,
                     "tier": "private", "maintainer": "hybrid", "standalone": True}
            if reg.get("sources"):
                entry["sources"] = reg["sources"]
            reg["wikis"].append(entry)


def load(explicit: str | Path | None = None) -> tuple[dict, Path]:
    """The registry, with every path made absolute, and the file it came from."""
    path = find(explicit)
    if not path.is_file():
        raise FileNotFoundError(f"no registry at {path}; pass --registry or set AGENTS_REGISTRY")
    reg = json.loads(path.read_text())
    base = path.resolve().parent
    reg["repos"] = [_resolve(base, r) for r in reg.get("repos", [])]
    reg.setdefault("wikis", [])
    reg.setdefault("notebooks", [])
    for key in ("vault", "sources"):
        if reg.get(key):
            reg[key] = _resolve(base, reg[key])
    for w in reg["wikis"]:
        w["path"] = _resolve(base, w["path"])
        if w.get("sources"):
            w["sources"] = _resolve(base, w["sources"])
    for nb in reg["notebooks"]:
        nb["path"] = _resolve(base, nb["path"])
        nb["link_roots"] = [_resolve(base, r) for r in nb.get("link_roots", [])]
    if reg.get("vault"):
        _add_projects(reg)
        for w in reg["wikis"]:   # so that links from a wiki to elsewhere in the vault are seen
            if Path(reg["vault"]) in Path(w["path"]).parents:
                w["vault"] = reg["vault"]
    return reg, path
