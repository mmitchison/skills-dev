#!/usr/bin/env python3
"""Check what is staged for the next commit: size, and data or images in the wrong place.

    check_staged.py --repo <repo> [--kind vault]   # Claude runs this after `git add`, before committing
    check_staged.py --hook [--kind code]           # as a pre-commit hook (see templates/pre-commit)

Lists the staged files with their sizes and applies the rules in file_hygiene.py,
to each file and to the commit as a whole. Exit code 1 if any staged file is over
the size limit (default 25 MiB) or the commit adds more than 100 MiB in all, so
the commit should not go ahead; warnings alone give exit code 0.

--kind says what the repository holds: vault (a wiki and notebook in Obsidian,
the default), sources, paper or code. Only a vault is told to keep images in
its attachment folder.

A nested repository staged as one entry (a gitlink) is reported, not checked:
its files belong to that repository.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import file_hygiene as fh  # noqa: E402

GITLINK_MODE = "160000"


def git(repo: str, *args: str, stdin: str | None = None) -> str:
    r = subprocess.run(["git", "-C", repo, *args], input=stdin, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def staged(repo: str) -> tuple[list[tuple[str, int]], list[str]]:
    """(path, size in bytes) for each file added or changed in the index, and the gitlinks."""
    names = [n for n in git(repo, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR").split("\0") if n]
    if not names:
        return [], []
    # mode of each staged entry; gitlinks (nested repositories) have no blob to size
    modes = {}
    for rec in git(repo, "ls-files", "-s", "-z", "--", *names).split("\0"):
        if rec:
            meta, _, path = rec.partition("\t")
            modes[path] = meta.split()[0]
    links = [n for n in names if modes.get(n) == GITLINK_MODE]
    blobs = [n for n in names if modes.get(n) != GITLINK_MODE]
    if not blobs:
        return [], links
    out = git(repo, "cat-file", "--batch-check=%(objectsize)", stdin="".join(f":{n}\n" for n in blobs))
    sizes = [int(x) for x in out.split()]
    return list(zip(blobs, sizes)), links


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check staged files before a commit.")
    ap.add_argument("--repo", default=".", help="the repository (default: the current folder)")
    ap.add_argument("--hook", action="store_true", help="quiet unless there is a problem")
    ap.add_argument("--kind", default="vault", choices=sorted(fh.KINDS),
                    help="what the repository holds (default: vault)")
    ap.add_argument("--max-mib", type=float, help=f"size limit per file (default {fh.BLOCK_BYTES // fh.MiB})")
    ap.add_argument("--commit-max-mib", type=float,
                    help=f"size limit for the commit in all (default {fh.COMMIT_BLOCK_BYTES // fh.MiB})")
    ap.add_argument("--attachments", default="attachments", help="the vault's attachment folder")
    args = ap.parse_args(argv)
    if args.max_mib:
        fh.BLOCK_BYTES = int(args.max_mib * fh.MiB)
    if args.commit_max_mib:
        fh.COMMIT_BLOCK_BYTES = int(args.commit_max_mib * fh.MiB)
        fh.COMMIT_WARN_BYTES = min(fh.COMMIT_WARN_BYTES, fh.COMMIT_BLOCK_BYTES)

    files, links = staged(args.repo)
    errors, warnings = [], []
    for name, size in files:
        for level, msg in fh.assess(PurePosixPath(name), size, args.attachments, args.kind):
            (errors if level == "error" else warnings).append(msg)
    for level, msg in fh.assess_commit(files):
        (errors if level == "error" else warnings).append(msg)
    for name in links:
        warnings.append(f"a nested repository is staged as a link to one of its commits; "
                        f"if that was not meant, unstage it and add it to .gitignore: {name}")

    if not args.hook:
        total = sum(s for _, s in files)
        print(f"{len(files)} file(s) staged, {fh.mib(total)} in all")
        for name, size in sorted(files, key=lambda x: -x[1])[:10]:
            print(f"  {size / 1024:9.1f} KiB  {name}")
    for m in errors:
        print(f"ERROR   {m}", file=sys.stderr)
    for m in warnings:
        print(f"WARN    {m}", file=sys.stderr)
    if errors and args.hook:
        print("commit refused by the pre-commit hook; unstage the file with "
              "`git restore --staged <file>`", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
