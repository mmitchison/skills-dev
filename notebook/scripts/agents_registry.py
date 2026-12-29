"""Find and read the registry: one file, `registry.json`, at the top of the agents folder.

It lists the user's tag, the git repositories, the wikis and the notebooks:

    {
      "user_tag": "MTM",
      "repos": ["research", "sources"],
      "wikis": [{"name": "wiki", "tier": "private", ...}],
      "notebooks": [{"name": "notebook", "path": "research/notebook", ...}]
    }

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


def load(explicit: str | Path | None = None) -> tuple[dict, Path]:
    """The registry, with every path made absolute, and the file it came from."""
    path = find(explicit)
    if not path.is_file():
        raise FileNotFoundError(f"no registry at {path}; pass --registry or set AGENTS_REGISTRY")
    reg = json.loads(path.read_text())
    base = path.resolve().parent
    reg["repos"] = [_resolve(base, r) for r in reg.get("repos", [])]
    for w in reg.get("wikis", []):
        w["path"] = _resolve(base, w["path"])
        if w.get("sources"):
            w["sources"] = _resolve(base, w["sources"])
    for nb in reg.get("notebooks", []):
        nb["path"] = _resolve(base, nb["path"])
        nb["link_roots"] = [_resolve(base, r) for r in nb.get("link_roots", [])]
    return reg, path
