#!/usr/bin/env python3
"""Read a flat, single-sweep PSF ASCII VALUE block. No external parser or caches."""

import argparse
import csv
import json
import math
import re
import tempfile
from pathlib import Path

NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?"
ROW = re.compile(
    r'("(?:[^"\\]|\\.)*")\s+(?:('
    + NUMBER
    + r")|\(\s*("
    + NUMBER
    + r")(?:\s*,\s*|\s+)("
    + NUMBER
    + r")\s*\))"
)


def points(stream, axis):
    """One complete record per sweep point; reject unsupported or truncated input."""
    row = {}
    active = False
    dimensions = []
    section = ""
    for no, raw in enumerate(stream, 1):
        line = raw.strip()
        if not line:
            continue
        if not active:
            if line in ("HEADER", "TYPE", "SWEEP", "TRACE", "VALUE", "END"):
                section = line
                active = line == "VALUE"
                if active and dimensions and dimensions != [axis]:
                    raise ValueError("expected one matching sweep declaration")
            elif section == "SWEEP" and line.startswith('"'):
                dimensions.append(json.JSONDecoder().raw_decode(line)[0])
            elif section == "TRACE" and re.search(r"\b(?:GROUP|STRUCT)\b", line):
                raise ValueError("grouped traces are unsupported")
            continue
        if line == "END":
            if not row:
                raise ValueError("empty VALUE block")
            if any(t.strip() for t in stream):
                raise ValueError("multiple results or trailing data after END")
            yield row
            return
        m = ROW.fullmatch(line)
        if not m:
            raise ValueError(f"unsupported record on line {no}")
        key = json.loads(m[1])
        if not key or any(ord(c) < 32 for c in key):
            raise ValueError(f"invalid signal name on line {no}")
        vals = (float(m[2]),) if m[2] else (float(m[3]), float(m[4]))
        if not all(map(math.isfinite, vals)):
            raise ValueError(f"non-finite record on line {no}")
        if key == axis:
            if len(vals) != 1:
                raise ValueError("sweep must be real")
            if row:
                yield row
                row = {}
        if key in row or (not row and key != axis):
            raise ValueError(f"missing sweep or duplicate trace on line {no}")
        row[key] = vals
    raise ValueError("missing VALUE or final END")


def extract(source, axis, selected, output=None):
    columns = None
    previous = None
    direction = None
    with (
        source.open(encoding="utf-8-sig") as src,
        tempfile.SpooledTemporaryFile(
            max_size=1024 * 1024, mode="w+", encoding="utf-8", newline=""
        ) as buf,
    ):
        writer = csv.writer(buf)
        for count, point in enumerate(points(src, axis), 1):
            shape = {k: len(v) for k, v in point.items()}
            if columns is None:
                columns = shape
                fields = [axis, *(selected or [k for k in columns if k != axis])]
                if (
                    len(fields) < 2
                    or len(set(fields)) != len(fields)
                    or not set(fields) <= set(columns)
                ):
                    raise ValueError(
                        "choose distinct, available traces and omit the sweep from signals"
                    )
                names = [
                    label
                    for k in fields
                    for label in ([k] if columns[k] == 1 else [k + ".re", k + ".im"])
                ]
                if len(names) != len(set(names)):
                    raise ValueError("ambiguous column names")
                if output and any(not k.strip() or k.lstrip()[0] in "=+-@" for k in names):
                    raise ValueError("unsafe CSV header; use a plain signal label")
                writer.writerow(names)
            elif shape != columns:
                raise ValueError(f"missing or changed traces at point {count}")
            x = point[axis][0]
            if previous is not None:
                if x == previous or (direction is not None and (x > previous) != direction):
                    raise ValueError("sweep repeats or reverses direction")
                direction = x > previous
            previous = x
            if output:
                writer.writerow(v for k in fields for v in point[k])
        if output:
            buf.seek(0)
            with output.open("x", encoding="utf-8", newline="") as dest:
                for line in buf:
                    dest.write(line)
    return {"axis": axis, "columns": names, "points": count}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--axis", required=True)
    ap.add_argument("--signals", nargs="+")
    ap.add_argument("--csv", type=Path)
    a = ap.parse_args()
    if a.csv and not a.signals:
        ap.error("export requires --signals")
    try:
        print(json.dumps(extract(a.file, a.axis, a.signals, a.csv), ensure_ascii=False))
    except (OSError, ValueError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
