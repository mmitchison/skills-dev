"""Rules on the files a repository tracks: their size, and where data and images belong.

Git keeps every committed version of every file for good, and removing one means
rewriting history, which we do not do. GitHub warns at 50 MiB, blocks files over
100 MiB, and recommends repositories stay under 1 GB. So large or generated
files are kept out of git from the start:

- generated data from a check goes in `checks/<topic>/data/` (or `verification/<topic>/data/`
  in a wiki), which .gitignore leaves out; scripts and small text results are kept;
- images and other attachments go in the vault's attachment folder;
- any tracked file over WARN_BYTES is reported, and any over BLOCK_BYTES is an error;
- a commit that adds more than COMMIT_WARN_BYTES in all is reported, and more than
  COMMIT_BLOCK_BYTES is an error, so that many files just under the limit are caught;
- large text output from a check (.json, .txt, .log, .ipynb) is reported, and so are
  many images from checks in one commit.

Used by notebook_ci.py, wiki_ci.py (which imports it from here) and check_staged.py.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path, PurePosixPath

MiB = 1024 * 1024
WARN_BYTES = 5 * MiB          # report
BLOCK_BYTES = 25 * MiB        # refuse (GitHub's own block is 100 MiB)
SMALL_DATA_BYTES = 100 * 1024  # a small table of results may stay in output/
COMMIT_WARN_BYTES = 20 * MiB   # one commit adding more than this in all is reported
COMMIT_BLOCK_BYTES = 100 * MiB  # and more than this is refused
COMMIT_IMAGE_WARN = 20         # more images than this from checks in one commit is reported

CHECK_DIRS = {"checks", "verification"}
DATA_DIR = "data"
# Data files: reported wherever they are, unless git ignores them.
DATA_SUFFIXES = {".npy", ".npz", ".h5", ".hdf5", ".hdf", ".pkl", ".pickle", ".parquet",
                 ".feather", ".mat", ".nc", ".fits", ".sqlite", ".db", ".csv", ".tsv",
                 ".dat", ".bin", ".zip", ".tar", ".gz", ".tgz", ".7z"}
BINARY_DATA_SUFFIXES = DATA_SUFFIXES - {".csv", ".tsv", ".dat"}
# Text that a check may write in bulk: reported only inside checks/ and only when large.
TEXT_OUTPUT_SUFFIXES = {".json", ".txt", ".log", ".ipynb"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".tif", ".tiff",
                  ".heic", ".bmp", ".pdf", ".mp4", ".mov"}
SKIP_DIRS = {".git", ".obsidian", ".trash", "__pycache__"}
# Kinds of repository. Only a vault has an attachment folder.
KINDS = {"vault", "sources", "paper", "code"}


def mib(n: int) -> str:
    return f"{n / MiB:.1f} MiB"


def assess(rel: PurePosixPath, size: int, attachments: str = "attachments",
           kind: str = "vault") -> list[tuple[str, str]]:
    """Problems with a file that git will track, as (level, message); level is 'error' or 'warn'."""
    out: list[tuple[str, str]] = []
    parts = rel.parts
    suffix = rel.suffix.lower()
    in_checks = any(p in CHECK_DIRS for p in parts[:-1])
    in_data = DATA_DIR in parts[:-1]
    in_attachments = attachments in parts[:-1]

    if size > BLOCK_BYTES:
        out.append(("error", f"{mib(size)}, over the {mib(BLOCK_BYTES)} limit; keep it out of git: {rel}"))
    elif size > WARN_BYTES:
        out.append(("warn", f"{mib(size)}; git keeps every committed version, "
                            f"so keep it out of git or make it smaller: {rel}"))

    if suffix in DATA_SUFFIXES:
        if in_checks and in_data:
            out.append(("warn", f"generated data in a data/ folder is not ignored by git; "
                                f"add the patterns in templates/gitignore-research: {rel}"))
        elif in_checks and (suffix in BINARY_DATA_SUFFIXES or size > SMALL_DATA_BYTES):
            out.append(("warn", f"generated data will be committed; move it to the check's "
                                f"data/ folder, which git ignores: {rel}"))
        elif not in_checks:
            out.append(("warn", f"data file will be committed: {rel}" if kind != "vault"
                        else f"data file outside checks/ or verification/: {rel}"))
    elif suffix in TEXT_OUTPUT_SUFFIXES:
        if in_checks and size > SMALL_DATA_BYTES:
            out.append(("warn", f"large text output ({size // 1024} KiB) will be committed; "
                                f"move it to the check's data/ folder: {rel}"))
    elif suffix in IMAGE_SUFFIXES and kind == "vault" and not (in_checks or in_attachments):
        out.append(("warn", f"image or attachment outside {attachments}/; set Obsidian's "
                            f"attachment folder to {attachments}/: {rel}"))
    return out


def assess_commit(files: list[tuple[str, int]]) -> list[tuple[str, str]]:
    """Problems with a commit as a whole: its total size, and many images from checks."""
    out: list[tuple[str, str]] = []
    total = sum(s for _, s in files)
    if total > COMMIT_BLOCK_BYTES:
        out.append(("error", f"the commit adds {mib(total)} in all, over the {mib(COMMIT_BLOCK_BYTES)} "
                             f"limit; split it, or keep the bulk out of git"))
    elif total > COMMIT_WARN_BYTES:
        out.append(("warn", f"the commit adds {mib(total)} in all; check that it should all be in git"))
    images = [n for n, _ in files
              if PurePosixPath(n).suffix.lower() in IMAGE_SUFFIXES
              and any(p in CHECK_DIRS for p in PurePosixPath(n).parts[:-1])]
    if len(images) > COMMIT_IMAGE_WARN:
        out.append(("warn", f"{len(images)} images from checks/ or verification/ in one commit; "
                            f"keep the few that pages link to and move the rest to data/"))
    return out


def repo_top(root: Path) -> Path | None:
    """The top folder of the repository that holds root, or None if there is none."""
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
    except (FileNotFoundError, OSError):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return Path(r.stdout.strip()).resolve()


def git_ignored(root: Path, rels: list[str]) -> set[str] | None:
    """Which of `rels` (relative to root) git ignores; None if root is not in a repository.

    If root is itself the top of a repository, that repository's rules apply. If
    root lies inside an enclosing repository that ignores it as a whole (as the
    project repository ignores a folder that is not yet a repository of its own),
    root counts as not being in a repository, so that its files are still checked.
    """
    if not rels:
        return set()
    top = repo_top(root)
    if top is None:
        return None
    try:
        if top != root.resolve():
            whole = subprocess.run(["git", "-C", str(top), "check-ignore", "-q",
                                    root.resolve().relative_to(top).as_posix() + "/"],
                                   capture_output=True, text=True)
            if whole.returncode == 0:
                return None
        r = subprocess.run(["git", "-C", str(root), "check-ignore", "--stdin", "-z"],
                           input="\0".join(rels) + "\0", capture_output=True, text=True)
    except (FileNotFoundError, OSError, ValueError):
        return None
    if r.returncode not in (0, 1):
        return None
    return {x for x in r.stdout.split("\0") if x}


def check_tree(root: Path, tag: str, errors: list, warnings: list, infos: list,
               skip_rel: set[str] | frozenset[str] = frozenset(),
               attachments: str = "attachments") -> None:
    """Apply `assess` to every file under root that git would track."""
    rels: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and (rel_dir / d).as_posix() not in skip_rel]
        rels += [(rel_dir / f).as_posix() for f in filenames if f != ".DS_Store"]
    ignored = git_ignored(root, rels)
    if ignored is None:
        infos.append(f"{tag} not in a git repository; file sizes checked without ignore rules")
        ignored = set()
    total = 0
    for r in rels:
        if r in ignored:
            continue
        size = (root / r).stat().st_size
        total += size
        for level, msg in assess(PurePosixPath(r), size, attachments):
            (errors if level == "error" else warnings).append(f"{tag} {msg}")
    infos.append(f"{tag} files git would track: {mib(total)} in all")
