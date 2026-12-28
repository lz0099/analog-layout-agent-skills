# 来源、许可和分发范围

本目录提供 `fx`、`fz`、`eda-readonly`、`eda-collab` 四个技能及其辅助代码。作者结合个人学习经验，在 AI 辅助下整理了工作流。层级只读导出、原生 PSF 转换和图片分块沿用了早期项目的部分实现。文档示例、演示 GIF 和回归测试使用人工构造的数据。

## 项目许可范围

[MIT 许可证](LICENSE) 适用于本项目有权授权的技能说明、代码、文档及合成示例。第三方软件、工艺文件和用户提供的设计数据仍受各自的许可及保密约定约束。使用本项目不会自动获得这些材料的使用或转授权利。

早期双技能版的 MIT 声明为 `Copyright (c) 2026 analog-layout-skills contributors`。这里保留历史署名，本版作者使用根目录许可证中的项目笔名。

## 当前依赖

| 名称与上游条款 | 用途 | 分发方式 |
| --- | --- | --- |
| [Python](https://docs.python.org/3/license.html) · PSF-2.0 等随解释器的许可 | 标准库提供参数处理、数据读写、测量、报告与测试 | 用户提供 Python 3.10+。仓库不含解释器或标准库副本。 |
| [Pillow 许可](https://github.com/python-pillow/Pillow/blob/main/LICENSE) · [上游项目元数据](https://github.com/python-pillow/Pillow/blob/main/pyproject.toml) 标注 MIT-CMU | 仅 `image_focus.py` 裁剪和切分图片时导入 PIL | 可选安装，建议使用维护中的 Pillow 版本。未附库源码、二进制分发包或其自带的图像库。具体版本以安装包声明为准。 |
| [Tcl/Tk](https://www.tcl-lang.org/software/tcltk/license.html) | OA 导出使用本机 Tcl 和 Python 的 tkinter 解析 Tcl 列表 | 由本地环境提供，未附运行库。 |
| Cadence OA/Tcl 环境、Cadence `psf` | 读取已保存的原理图或转换二进制波形。已有 CSV 时可跳过 | 使用者在获授权环境中自行提供。不分发厂商软件、许可证文件、工艺模型或工艺规则。 |
| 已有 PEX 输入 | 局部识别文档所列的扁平文本记录 | 不捆绑或执行提取软件，不含原始提取文件、工艺专用器件封装或实测数据库。 |
| [actions/checkout](https://github.com/actions/checkout/blob/d23441a48e516b6c34aea4fa41551a30e30af803/LICENSE) · MIT | GitHub Actions 获取待检查的代码 | 仅工作流按指定提交引用，不打包 Action 实现。 |

## 已排除的内容

- [psf-utils 1.11](https://pypi.org/project/psf-utils/1.11/) 是旧版的外部 GPLv3+ 依赖。本项目要求发布包排除该库及其安装包和运行环境。本版 `psf_read.py` 用标准库读取文档所列的单扫描文本子集，不能代替完整格式支持。
- 本版不依赖 NumPy、Matplotlib、外部模型客户端或私有复核程序。
- 不含原工程设计、真实案例、厂商网表模板、授权配置、用户工作区或外部验证记录。分发文件时排除版本控制目录。

## 维护说明

维护时，应持续核实新增或改写的代码和模板的来源及授权范围。后续若增加二进制包、第三方源码、真实案例、工艺接口或网络服务，需重新核实条款和数据权限，并更新本清单。
