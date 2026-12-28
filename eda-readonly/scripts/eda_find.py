#!/usr/bin/env python3
"""Return relative candidate paths, without inspecting file contents."""

import argparse
import json
import os
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True, help="A specific work or result directory")
    ap.add_argument("--cell", required=True, help="Case-insensitive substring of a relative path")
    ap.add_argument("--lib", default="")
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args()
    root = args.root.resolve()
    if not root.is_dir() or root.parent == root or not args.cell.strip() or args.limit < 1:
        ap.error("choose a specific directory, a cell and a positive limit")
    suffixes = (".oa", ".scs", ".state", ".netlist", ".log", ".report", ".csv", ".png")
    query = (args.cell.casefold(), args.lib.casefold())
    found = []
    total = errors = 0

    def inaccessible(_):
        nonlocal errors
        errors += 1

    for parent, folders, files in os.walk(root, onerror=inaccessible, followlinks=False):
        folders[:] = sorted(
            n
            for n in folders
            if not n.startswith((".", "__"))
            and not (Path(parent) / n).is_symlink()
            and not getattr(Path(parent) / n, "is_junction", lambda: False)()
        )
        for name in sorted(files):
            p = Path(parent) / name
            if p.is_symlink() or not p.resolve().is_relative_to(root):
                continue
            rel = p.relative_to(root).as_posix()
            if (name.lower().endswith(suffixes) or name in {"README.md", "schematic.json"}) and all(
                term in rel.casefold() for term in query
            ):
                total += 1
                if len(found) < args.limit:
                    found.append(rel)
    print(
        json.dumps(
            {"candidates": found, "total": total, "unreadable_dirs": errors},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
