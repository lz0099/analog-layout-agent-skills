# 本地取数工具

示例使用技能目录作为当前目录，文件名仅示意。真实输入、工艺配置和所有输出由调用者指定，必须放在技能仓库之外。下面的 shell 环境变量均代表使用者在本机指定的值。`WORK` 是独立的私有工作区。

## 定位与图像

[eda_find.py](../scripts/eda_find.py) 按显式的目录、单元名和可选库名筛选相对路径。默认只列前 20 个候选，不读取文件内容。避免把整个磁盘、软件目录或 PDK 作为检索根。

```bash
python scripts/eda_find.py --root "${WORK:?}" --cell demo_hold --limit 10
```

[image_focus.py](../scripts/image_focus.py) 只处理已有图像，需要可选的 Pillow。`--crop X Y W H` 与 `--tile SIZE` 二选一，后者可用 `--overlap` 指定重叠像素。图片、分块索引和摘要仅用于本地核对。

```bash
python scripts/image_focus.py "${WORK:?}/input.png" --crop 20 10 120 60 --scale 2 --out-dir "${WORK:?}/focus"
```

## 读取原理图

[schematic_read.py](../scripts/schematic_read.py) 使用 [oa_dump.tcl](../scripts/oa_dump.tcl) 导出真实主单元、端口、实例、连接、参数和坐标。需要获授权的 OA/Tcl、带 Tk/Tcl 的 Python、有效工程映射和运行库。可用 `--tclsh` 选择解释器，重复 `--runtime-lib-dir` 添加运行库。

```bash
python scripts/schematic_read.py --lib "${LIB:?}" --cell "${CELL:?}" \
  --project "${PROJECT:?}" --oa-package-dir "${OA_PACKAGE:?}" \
  --protected-root "${DESIGNS:?}" --protected-root "${PDK:?}" \
  --stop-lib "${PRIMITIVES:?}" --out-dir "${WORK:?}/oa-export"
```

按实际库名重复指定 `--stop-lib`，阻止递归进入指定工艺或原语库。`--protected-root` 可重复，列出设计库及工艺库等禁止写入的目录。结果为 `schematic.json`、`facts.tcllist` 和 `read.log`。先核对缺失的主单元、告警和实例数量。

## 波形

[psf_convert.py](../scripts/psf_convert.py) 可调用指定的 Cadence `psf` 将原生二进制结果转为单扫描 ASCII。先在输出目录暂存完整文本，磁盘空间应足够。用精确信号名筛选并保留扫描轴。已经有 ASCII 时可跳过。

```bash
python scripts/psf_convert.py "${WORK:?}/native.psf" --psf-bin "${PSF_BIN:?}" \
  --signals out_a out_b --out "${WORK:?}/selected.ascii"
python scripts/psf_read.py "${WORK:?}/selected.ascii" --axis time
python scripts/psf_read.py "${WORK:?}/selected.ascii" --axis time \
  --signals out_a out_b --csv "${WORK:?}/selected.csv"
```

[psf_read.py](../scripts/psf_read.py) 独立解析一维平坦文本。每个点先出现扫描轴，随后每行一个带双引号的名称和实数或括号内的实部、虚部。各点信号集合必须一致。示例数据为人工编写的格式说明。

```text
VALUE
"time" 0
"out_a" 0.1
"out_b" 0.0
"time" 1e-9
"out_a" 0.3
"out_b" 0.1
END
```

复数输出列为 `.re`、`.im`，数值单位沿用输入，CSV 不保留全部原生元数据。记录单位后再交给测量脚本。对多维扫描、分组、结构体、缺失值或重复轴，先用原生工具导出独立的可比较曲线。不要自动插值填补缺点。
