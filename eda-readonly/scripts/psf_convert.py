#!/usr/bin/env python3
"""Convert native PSF to a new, selected, flat PSF ASCII file using Cadence psf."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--signals", nargs="+", required=True)
    ap.add_argument("--psf-bin", default="psf", help="Cadence psf executable")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    exe = shutil.which(args.psf_bin)
    if not exe:
        ap.error("Cadence psf was not found; set --psf-bin")
    if not args.file.is_file():
        ap.error("input PSF file does not exist")
    if not args.out.parent.is_dir():
        ap.error("output parent directory does not exist")
    if args.out.exists() or args.out.is_symlink():
        ap.error("output must be new")
    wanted = set(args.signals)
    if len(wanted) != len(args.signals):
        ap.error("provide distinct signal names")
    found, sweeps = set(), set()
    name_pattern = re.compile(r'^("(?:[^"\\]|\\.)*")\s')
    # Native -t/-e selection was found to drop the sweep; convert fully first.
    with tempfile.TemporaryDirectory(prefix="psf_convert_", dir=str(args.out.parent)) as tmp:
        full = Path(tmp) / "full.ascii"
        subprocess.run(
            [exe, "-i", str(args.file.resolve()), "-o", str(full)],
            check=True,
            timeout=180,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        selected = Path(tmp) / "selected.ascii"
        section = None
        with full.open(encoding="utf-8") as src, selected.open("x", encoding="utf-8") as dest:
            for line in src:
                token = line.strip()
                if token in ("HEADER", "TYPE", "SWEEP", "TRACE", "VALUE", "END"):
                    section = token
                    dest.write(line)
                    continue
                match = name_pattern.match(line)
                name = json.loads(match.group(1)) if match else None
                if section == "SWEEP" and match and line[match.end() :].startswith('"sweep"'):
                    sweeps.add(name)
                if section == "TRACE":
                    if name not in wanted:
                        continue
                    if " GROUP " in line or "STRUCT" in line:
                        raise ValueError("grouped traces are not supported")
                    found.add(name)
                if section == "VALUE" and name not in wanted | sweeps:
                    if token and name is None:
                        raise ValueError("unsupported non-flat VALUE record")
                    continue
                dest.write(line)
        if found != wanted or len(sweeps) != 1:
            raise ValueError(
                "requires one sweep and all exact signal names: " + str((found, sweeps))
            )
        # Keep only selected traces and require a complete final record.
        if section != "END":
            raise ValueError("missing PSF END marker")
        with selected.open("rb") as src, args.out.open("xb") as dest:
            shutil.copyfileobj(src, dest)
    print(json.dumps({"signal_count": len(found), "sweep_count": len(sweeps)}))


if __name__ == "__main__":
    main()
