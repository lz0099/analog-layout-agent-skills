# analog-layout-skills · 模拟版图学习工作流

[English](README.en.md) | 中文

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Release checks](https://github.com/lz0099/analog-layout-agent-skills/actions/workflows/checks.yml/badge.svg)](https://github.com/lz0099/analog-layout-agent-skills/actions/workflows/checks.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

本技能包根据作者的个人版图学习经验整理，使用 AI 辅助生成和修订技能说明、脚本与合成示例。技术内容仅供学习参考，不能作为流片签核依据。

画版图前，先从原理图找出必须匹配、靠近或隔离的器件与模块。画完并自行提取寄生参数（PEX）后，再用同一测试台比较原理图前仿和版图后仿。

**让 AI 使用本技能包时，请在请求中明确写「使用/fx」或「使用/fz」。** 这是本工作流的调用约定。不同客户端识别技能的方式可能不同，必要时先在客户端选择同名技能。

## 演示（合成数据）

下面两个 GIF 使用仓库内的合成案例，不含真实设计数据；查看演示不需要 Cadence 或 EDA 环境。`/fz` 演示中的 `before.csv`、`after.csv` 内容见[缓冲器延迟示例](fz/references/example.md)。

![使用 /fx 分析合成采样保持单元](docs/demo-fx.gif)

![使用 /fz 对比合成缓冲器前后仿](docs/demo-fz.gif)

| 阶段 | 可以直接发给 AI 的示例 | 交付 |
| --- | --- | --- |
| [画图前 · fx](fx/SKILL.md) | 使用/fx，分析我提供的采样单元，只讲内部器件匹配和敏感线。 | 模块、作用和版图要点三列表 |
| [画图后 · fz](fz/SKILL.md) | 使用/fz，用我的测试台和已有 PEX 对比前后延迟，先核对测量条件。 | 两张表、测量口径、结论和复查建议 |
| [只读辅助](eda-readonly/SKILL.md) | 由主技能按需查找文件、读取原理图和导出波形。 | 层级、连接、CSV 或图片分块 |
| [可选复核](eda-collab/SKILL.md) | 明确要求时在当前会话复算。跨模型自动协同需自备桥接程序。 | 复算结果与尚未确定的事项 |

## 安装

把 `fx/`、`fz/`、`eda-readonly/` 和 `eda-collab/` 四个目录并列复制到客户端识别的技能目录。各目录内的 `SKILL.md`、`references/` 和 `scripts/` 保持相对位置。不要复制整个仓库到某个单独的技能目录。若已安装同名技能，先核对版本，避免覆盖个人配置。

- Claude Code 可选项目的 `.claude/skills/` 或用户的 `~/.claude/skills/`，详见 [Claude Code 技能说明](https://code.claude.com/docs/en/skills)。
- Codex 按所用版本配置的技能目录安装，已有 `~/.codex/skills/` 配置的环境可沿用该目录。按 [技能说明](https://developers.openai.com/codex/skills/) 核对实际入口。安装后检查四个名称是否出现。

## 先用合成数据试一遍

[缓冲器延迟示例](fz/references/example.md) 给出两份可以手算的波形。只需 Python 3.10 或更高版本。直接处理已有 CSV 无需商用 EDA、工艺模型或第三方 Python 包。

| 想做的事 | 条件与入口 |
| --- | --- |
| 核对单元摆放和走线 | 现有原理图或可靠的层级导出，加上[布局清单](fx/references/module_layout_checklists.md) |
| 读取 OA、转换二进制波形、裁剪图片 | 各工具独立配置。详见[取数说明](eda-readonly/references/tools.md) |
| 核对已有的前后仿结果、计算指标、生成报告 | [数据准备与分析工具](fz/references/tools.md) 和 [指标选择](fz/references/measurements.md) |
| 检查发布材料 | 在根目录运行 `python -B tools/check_release.py` 和 `python -B -m unittest discover -s tests -v`。测试只用合成输入，不运行真实 EDA。 |

## 使用边界

- 工作目录与技能仓库分开。真实设计、波形、工艺文件、报告和复核记录只留在获准的私有环境。解释器、工具、库名、节点、模型和端口按本项目显式指定。
- 用户在获授权的本地环境中完成 DRC、LVS、PEX 和仿真。本包分析已有结果，不附仿真运行器，也不随包提供 PDK 文件、模型库或工艺规则。不得更改原图、ADE 或原始提取结果。
- 默认输出 Markdown 报告。如需 PDF，可用自备的本地工具转换。复核默认关闭，不附外部桥接程序，不自动发送对话或工程材料。
- 旧版使用的 [psf-utils 1.11](https://pypi.org/project/psf-utils/1.11/) 是外部 GPLv3+ 依赖。本版的单扫描 ASCII 读取器使用 Python 标准库，无需安装该依赖。按本项目的分发约定，不得将该库、安装包或含该库的运行环境打包进本技能包。
- 新增发布文件时，先检查是否包含工程数据、个人信息或受限实现，再更新 [发布文件清单](tools/check_release.py)。本地检查可在提交前发现部分问题。GitHub Actions 在上传后才运行，无法阻止已提交的内容进入历史。

## MIT 许可证

项目作者以 `analog-layout-skills` 署名。本项目有权授权的技能说明、代码和配套文档采用 [MIT 许可证](LICENSE)。你可以免费使用、修改和分发，也可以用于商业项目，无需公开修改后的源码。复制或分发本项目的全部或实质性部分时，请保留版权声明和许可声明。单独分享某个技能时，可随附根目录的 `LICENSE` 文件。

第三方依赖、商用 EDA 软件和 PDK 各自适用其原有条款。详见 [第三方许可与分发范围](THIRD_PARTY.md)。
