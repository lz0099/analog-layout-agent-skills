#!/usr/bin/env python3
"""Crop or tile a saved image without changing it or interacting with the GUI."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--crop", nargs=4, type=int, metavar=("X", "Y", "W", "H"))
    mode.add_argument("--tile", type=int, help="Tile size in original pixels")
    ap.add_argument("--overlap", type=int, default=64)
    ap.add_argument("--scale", type=int, choices=(1, 2, 3, 4), default=1)
    ap.add_argument("--out-dir", type=Path, required=True, help="New analysis directory")
    ap.add_argument(
        "--protected-root",
        type=Path,
        action="append",
        default=[],
        help="Directory where results must not be written; repeatable",
    )
    args = ap.parse_args()
    try:
        from PIL import Image
    except ImportError:
        ap.error("install Pillow in the analysis environment to enable image handling")
    if args.out_dir.is_symlink():
        ap.error("output must be a fresh directory")
    out = args.out_dir.resolve()
    for protected in args.protected_root:
        if not protected.is_dir():
            ap.error("protected root must be a directory")
        root = protected.resolve()
        if out == root or root in out.parents:
            ap.error("output must be outside design/PDK libraries")
    if out.exists():
        ap.error("output directory must be new")
    source = args.image.resolve()
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with Image.open(source) as raw:
        im = raw.convert("RGB")
        width, height = im.size
        if args.crop:
            x, y, w, h = args.crop
            if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
                ap.error("crop must lie inside the original image")
            boxes = [(x, y, x + w, y + h)]
        else:
            if args.tile <= 0 or not 0 <= args.overlap < args.tile:
                ap.error("require 0 <= overlap < tile size")
            step = args.tile - args.overlap
            if len(range(0, width, step)) * len(range(0, height, step)) > 100:
                ap.error("more than 100 tiles; select a larger tile or smaller region")
            boxes = [
                (x, y, min(x + args.tile, width), min(y + args.tile, height))
                for y in range(0, height, step)
                for x in range(0, width, step)
            ]
        out.mkdir(parents=True, exist_ok=False)
        entries = []
        for number, box in enumerate(boxes):
            tile = im.crop(box)
            if args.scale != 1:
                tile = tile.resize(
                    (tile.width * args.scale, tile.height * args.scale), Image.Resampling.NEAREST
                )
            name = f"focus_{number:03d}.png"
            with (out / name).open("xb") as stream:
                tile.save(stream, format="PNG")
            entries.append({"file": name, "source_box_xyxy": box, "size": tile.size})
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise RuntimeError(
            "source changed while reading; do not use these crops as a consistent snapshot"
        )
    report = {
        "source_sha256": digest,
        "original_size": [width, height],
        "scale": args.scale,
        "method": "crop; nearest-neighbor resize; no reconstruction",
        "images": entries,
    }
    with (out / "manifest.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps({"output": str(out), "images": len(entries), "source_unchanged": True}))


if __name__ == "__main__":
    main()
