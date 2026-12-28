# analog-layout-skills · Analog Layout Learning Workflow

[中文](README.md) | English

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Release checks](https://github.com/lz0099/analog-layout-agent-skills/actions/workflows/checks.yml/badge.svg)](https://github.com/lz0099/analog-layout-agent-skills/actions/workflows/checks.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

This skill package distills the author's personal analog layout learning experience. AI assisted with drafting and revising the skill instructions, scripts, and synthetic examples. The technical content is for learning reference only and must not be used for tape-out sign-off.

Before layout, find the devices and modules that must match, stay close, or be isolated. After layout, extract parasitics (PEX) yourself, then compare schematic pre-layout and post-layout simulations with the same testbench.

**To make the AI use this package, explicitly write `使用/fx` or `使用/fz` in your request.** This is the invocation convention for this workflow. Different clients recognize skills in different ways; if needed, select the skill named `fx` or `fz` in your client. The skill instruction files are currently written in Chinese.

## Demo (synthetic data)

The two GIFs below use the repository's synthetic examples. They contain no real design data, and viewing them requires no Cadence or EDA environment. The `before.csv` and `after.csv` used by the `/fz` demo are shown in the [buffer delay example](fz/references/example.md).

![Analyze the synthetic sample-and-hold cell with /fx](docs/demo-fx.gif)

![Compare synthetic buffer pre- and post-layout runs with /fz](docs/demo-fz.gif)

| Stage | Example request | Deliverable |
| --- | --- | --- |
| [Before layout · fx](fx/SKILL.md) | `使用/fx，分析我提供的采样单元，只讲内部器件匹配和敏感线。` (analyze my sampling cell; focus on internal device matching and sensitive wires) | A three-column table of modules, roles, and layout notes |
| [After layout · fz](fz/SKILL.md) | `使用/fz，用我的测试台和已有 PEX 对比前后延迟，先核对测量条件。` (compare pre/post delay with my testbench and existing PEX; verify the conditions first) | Two tables, measurement notes, conclusions, and review suggestions |
| [Read-only helper](eda-readonly/SKILL.md) | Used by the main skills on demand to locate files, read schematics, and export waveforms. | Hierarchy, connectivity, CSV, or image crops |
| [Optional review](eda-collab/SKILL.md) | Recompute in the current session when explicitly requested. Cross-model automation needs your own bridge. | Recomputed results and open questions |

## Installation

Copy `fx/`, `fz/`, `eda-readonly/`, and `eda-collab/` side by side into the skills directory recognized by your client. Keep the `SKILL.md`, `references/`, and `scripts/` files inside each directory in their relative positions. Do not copy the whole repository into a single skill directory. If a skill with the same name is already installed, check its version first to avoid overwriting your local configuration.

- Claude Code: the project-level `.claude/skills/` or user-level `~/.claude/skills/`; see [Claude Code skills](https://code.claude.com/docs/en/skills).
- Codex: use the skills directory configured for your version. An existing `~/.codex/skills/` setup can be reused; check the actual entry point in the [Codex skills documentation](https://developers.openai.com/codex/skills/). After installation, confirm that all four skill names are present.

## Try the synthetic example

The [buffer delay example](fz/references/example.md) provides two CSV traces that can be checked by hand. Only Python 3.10 or newer is required. Working with existing CSV data needs no commercial EDA tool, process model, or third-party Python package.

| Goal | Prerequisites and entry point |
| --- | --- |
| Review cell placement and routing | An existing schematic or reliable hierarchy export, plus the [layout checklist](fx/references/module_layout_checklists.md) |
| Read OA data, convert binary waveforms, or crop images | Configure each tool separately; see the [data extraction guide](eda-readonly/references/tools.md) |
| Compare existing pre/post results, compute metrics, or generate a report | The [data preparation and analysis tools](fz/references/tools.md) and [metric selection guide](fz/references/measurements.md) |
| Check release material | From the repository root, run `python -B tools/check_release.py` and `python -B -m unittest discover -s tests -v`. The tests use synthetic input only and do not run real EDA. |

## Scope and boundaries

- Keep work directories separate from the skill repository. Real designs, waveforms, process files, reports, and review records stay only in approved private environments. Interpreters, tools, library names, nodes, models, and ports follow the explicit configuration of your project.
- You run DRC, LVS, PEX, and simulation in your licensed local environment. This package analyzes existing results. It does not include a simulation runner, PDK files, model libraries, or process rules. Do not change the original schematic, ADE, or extraction results.
- The default output is a Markdown report. Use your own local tool if you need a PDF. Cross-review is off by default; no external bridge is included, and no chat or engineering material is sent automatically.
- The legacy version used [psf-utils 1.11](https://pypi.org/project/psf-utils/1.11/), an external GPLv3+ dependency. This version's single-sweep ASCII reader uses the Python standard library and does not need that dependency. Per this project's distribution policy, do not bundle that library, its installation packages, or a runtime environment containing it into this skill package.
- Before adding a release file, check for engineering data, personal information, or restricted implementations, then update the [release file list](tools/check_release.py). Local checks can catch some problems before commit. GitHub Actions runs after upload and cannot prevent content already committed to history from entering it.

## MIT License

The project author uses the name `analog-layout-skills`. The skill instructions, code, and supporting documentation that this project has the right to license are released under the [MIT License](LICENSE). You may use, modify, and distribute them for free, including in commercial projects, without publishing your changes. When you copy or distribute all or a substantial part of this project, keep the copyright and license notices. When sharing an individual skill, include the root `LICENSE` file.

Third-party dependencies, commercial EDA software, and PDKs remain under their own terms. See [third-party licenses and distribution scope](THIRD_PARTY.md).
