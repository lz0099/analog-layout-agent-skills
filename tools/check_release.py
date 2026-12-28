#!/usr/bin/env python3
"""Offline structural checks. Inspect file contents, never execute the skills."""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {"fx", "fz", "eda-readonly", "eda-collab"}
ROOT_FILES = {
    ".gitignore",
    "LICENSE",
    "README.md",
    "README.en.md",
    "THIRD_PARTY.md",
    ".github/workflows/checks.yml",
    "tools/check_release.py",
    "tests/test_workflow.py",
}
BINARY_FILES = {"docs/demo-fx.gif", "docs/demo-fz.gif"}
RELEASE_FILES = (
    ROOT_FILES
    | {f"{skill}/SKILL.md" for skill in SKILLS}
    | {
        "fx/references/module_layout_checklists.md",
        "fz/references/example.md",
        "fz/references/measurements.md",
        "fz/references/tools.md",
        "fz/scripts/compare.py",
        "fz/scripts/pex.py",
        "fz/scripts/pn_extract.py",
        "docs/demo-fx.gif",
        "docs/demo-fz.gif",
        "eda-readonly/references/tools.md",
        "eda-readonly/scripts/eda_find.py",
        "eda-readonly/scripts/image_focus.py",
        "eda-readonly/scripts/oa_dump.tcl",
        "eda-readonly/scripts/psf_convert.py",
        "eda-readonly/scripts/psf_read.py",
        "eda-readonly/scripts/schematic_read.py",
    }
)
RISK = re.compile(
    r"(?i)(?:[a-z0-9_+.-]+@[a-z0-9.-]+\.[a-z]{2,}\b|(?:gh[pousr]_|github_pat_|sk-)[\w-]{18,}"
    r"|-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|(?<![a-z])(?:[A-Z]:[\\/]Users[\\/]|/(?:root|home|Users)/))"
)
FRONT = re.compile(r"\A---\nname: ([a-z0-9-]+)\ndescription: (.+?)\n---\n")
LINK = re.compile(r"\[[^\]\n]*\]\(([^)\n]+)\)")


def inspect(root):
    errors = []
    files = {}
    names = set()
    links = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        name = rel.as_posix()
        if rel.parts[0] == ".git":
            continue
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            errors.append(f"link in release: {name}")
            continue
        if path.is_dir():
            continue
        if name not in RELEASE_FILES:
            errors.append(f"unlisted release path: {name}")
            continue
        if name in BINARY_FILES:
            data = path.read_bytes()
            if not data.startswith((b"GIF87a", b"GIF89a")):
                errors.append(f"unexpected binary asset: {name}")
            if len(data) > 8 * 1024 * 1024:
                errors.append(f"binary asset too large: {name}")
            files[name] = ""
            continue
        content = path.read_text(encoding="utf-8")
        files[name] = content
        if RISK.search(content) or "\x00" in content:
            errors.append(f"review possible private material: {name}")
        if path.suffix == ".py":
            try:
                tree = ast.parse(content, filename=name)
                compile(tree, name, "exec")
            except SyntaxError as ex:
                errors.append(f"syntax error in {name} line {ex.lineno}")
                continue
            for node in ast.walk(tree):
                deps = (
                    [n.name for n in node.names]
                    if isinstance(node, ast.Import)
                    else ([node.module or ""] if isinstance(node, ast.ImportFrom) else [])
                )
                for dep in deps:
                    if dep.split(".")[0] not in sys.stdlib_module_names and not (
                        dep == "PIL" and name == "eda-readonly/scripts/image_focus.py"
                    ):
                        errors.append(f"unreviewed dependency in {name}")
        if path.name == "SKILL.md":
            mat = FRONT.match(content)
            if (
                not mat
                or mat[1] != path.parent.name
                or mat[1] in names
                or not 1 <= len(mat[2].strip()) <= 1024
                or ": " in mat[2]
                or any(ch in mat[2] for ch in "<>")
                or not content[mat.end() :].strip()
            ):
                errors.append(f"invalid or duplicated skill: {name}")
            else:
                names.add(mat[1])
        if path.suffix == ".md":
            if content.count("```") % 2 or re.search(r"\[\[[^\]]+\]\]", content):
                errors.append(f"unresolved wiki reference or code fence: {name}")
            for target in LINK.findall(content):
                if target.startswith(("https://", "#")):
                    continue
                dest = (path.parent / target.split("#")[0]).resolve()
                if not dest.is_relative_to(root) or not dest.is_file():
                    errors.append(f"missing or unsafe local link in {name}")
                else:
                    links.append(dest.relative_to(root).as_posix())
    if names != SKILLS:
        errors.append("four unique skill names required")
    errors.extend(f"missing release file: {name}" for name in sorted(RELEASE_FILES - files.keys()))
    for name in files:
        if ("/scripts/" in name or "/references/" in name) and name not in links:
            errors.append(f"not linked from documentation: {name}")
        if name in BINARY_FILES and name not in links:
            errors.append(f"binary asset not linked from documentation: {name}")
    if errors:
        raise ValueError("\n".join(errors))
    return {
        "files": len(files),
        "skills": len(names),
        "local_links": len(links),
        "python_files": sum(x.endswith(".py") for x in files),
    }


if __name__ == "__main__":
    try:
        print(inspect(ROOT))
    except (ValueError, OSError) as error:
        sys.exit(str(error))
