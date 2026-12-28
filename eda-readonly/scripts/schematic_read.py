#!/usr/bin/env python3
"""Export saved OA schematic hierarchy to JSON; never save/open for edit."""

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lib", required=True)
    ap.add_argument("--cell", required=True)
    ap.add_argument("--project", type=Path, required=True, help="OA project working directory")
    ap.add_argument(
        "--oa-package-dir",
        type=Path,
        required=True,
        help="Directory containing the OA Tcl package index",
    )
    ap.add_argument("--tclsh", default="tclsh", help="Configured executable or command name")
    ap.add_argument(
        "--runtime-lib-dir",
        type=Path,
        action="append",
        default=[],
        help="Optional shared-library directory; repeatable",
    )
    ap.add_argument(
        "--stop-lib",
        action="append",
        default=[],
        help="Do not descend into this library; repeatable",
    )
    ap.add_argument(
        "--protected-root",
        type=Path,
        action="append",
        required=True,
        help="Design/PDK root to protect; repeat for all roots",
    )
    ap.add_argument(
        "--out-dir", type=Path, required=True, help="A new directory outside design libraries"
    )
    args = ap.parse_args()
    project = args.project.resolve()
    package = args.oa_package_dir.resolve()
    out = args.out_dir.resolve()
    if args.out_dir.is_symlink():
        ap.error("use a new output without a symbolic link")
    if not project.is_dir():
        ap.error("project directory does not exist")
    if not (package / "pkgIndex.tcl").is_file():
        ap.error("OA package directory must contain pkgIndex.tcl")
    for path in [project, package, *args.protected_root]:
        protected = path.resolve()
        if not protected.is_dir():
            ap.error("protected directory does not exist")
        if out == protected or protected in out.parents:
            ap.error("output must be outside the project, design, PDK and tool trees")
    executable = shutil.which(args.tclsh)
    if not executable:
        ap.error("configured Tcl executable was not found")
    paths = [str(path.resolve()) for path in args.runtime_lib_dir if path.is_dir()]
    if len(paths) != len(args.runtime_lib_dir):
        ap.error("runtime library directory does not exist")
    try:
        import tkinter

        tcl = tkinter.Tcl()
    except (ImportError, RuntimeError) as exc:
        ap.error(f"Python Tk/Tcl support is required: {exc}")
    except tkinter.TclError as exc:
        ap.error(f"Python could not initialize Tcl: {exc}")
    # Serialize stop libraries as a Tcl list, without treating them as code.
    stop_list = tcl.call("format", "%s", tcl.call("list", *args.stop_lib)) if args.stop_lib else ""
    env = os.environ.copy()
    env.update(
        EDA_DUMP_LIB=args.lib,
        EDA_DUMP_CELL=args.cell,
        EDA_DUMP_RAW=str(out / "facts.tcllist"),
        EDA_OA_PACKAGE_DIR=str(package),
        EDA_OA_STOP_LIBS=str(stop_list),
    )
    if paths:
        env["LD_LIBRARY_PATH"] = os.pathsep.join(
            [*paths, *filter(None, [env.get("LD_LIBRARY_PATH")])]
        )
    script = Path(__file__).resolve().with_name("oa_dump.tcl")
    try:
        out.mkdir(parents=True, exist_ok=False)
        with (out / "read.log").open("xb") as log:
            result = subprocess.run(
                [str(Path(executable).resolve()), str(script)],
                check=False,
                cwd=project,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=120,
            )
    except FileExistsError:
        ap.error("output directory must be new")
    except (OSError, subprocess.TimeoutExpired) as exc:
        ap.error(f"OA read could not complete: {exc}")
    if result.returncode or not (out / "facts.tcllist").is_file():
        ap.error("OA read failed; inspect read.log in the output directory")
    data = {
        "root": [args.lib, args.cell, "schematic"],
        "source": "saved OA schematic; recursive masters; read mode r",
        "stopped_libraries": args.stop_lib,
        "cells": {},
        "leaves_without_schematic": [],
    }
    cell = inst = None
    if not (out / "facts.tcllist").stat().st_size:
        ap.error("empty OA export")
    record = ""
    for line in (out / "facts.tcllist").read_text(encoding="utf-8").splitlines(keepends=True):
        record += line
        if not int(tcl.call("info", "complete", record)):
            continue
        fields = tcl.splitlist(record)
        record = ""
        if not fields:
            continue
        kind = fields[0]
        if kind == "CELL":
            key = fields[1] + "/" + fields[2]
            cell = {
                "lib": fields[1],
                "cell": fields[2],
                "view": fields[3],
                "dbu_per_user_unit": int(fields[4]),
                "ports": {},
                "instances": [],
            }
            data["cells"][key] = cell
        elif kind == "PORT":
            cell["ports"][fields[1]] = fields[2]
        elif kind == "INST":
            inst = {
                "name": fields[1],
                "lib": fields[2],
                "cell": fields[3],
                "view": fields[4],
                "xy_user_units": [float(fields[5]), float(fields[6])],
                "pins": {},
                "props": {},
            }
            cell["instances"].append(inst)
        elif kind == "PIN":
            inst["pins"][fields[1]] = fields[2]
        elif kind == "PROP":
            inst["props"][fields[1]] = fields[2]
        elif kind == "LEAF":
            data["leaves_without_schematic"].append(list(fields[1:]))
        elif kind == "ENDCELL":
            cell = inst = None
        else:
            raise ValueError("unknown OA record")
    if cell is not None:
        raise ValueError("truncated OA cell")
    if record:
        raise ValueError("incomplete Tcl record")
    key = args.lib + "/" + args.cell
    if key not in data["cells"]:
        raise RuntimeError("requested schematic was not found")
    with (out / "schematic.json").open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "root": key,
                "schematic_cells": len(data["cells"]),
                "root_instances": len(data["cells"][key]["instances"]),
                "output": str(out / "schematic.json"),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
