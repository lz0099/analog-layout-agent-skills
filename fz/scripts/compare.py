#!/usr/bin/env python3
"""Compare two numeric CSV traces with explicit signals, time window and units."""

import argparse
import bisect
import csv
import json
import math
from itertools import pairwise
from pathlib import Path
from statistics import fmean


def load_csv(path, axis, names):
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.reader(src)
        header = next(reader, [])
        if len(set(header)) != len(header) or any(not c.strip() for c in header):
            raise ValueError("CSV headers must be distinct and non-empty")
        if axis in names or not {axis, *names}.issubset(header):
            raise ValueError("check axis and exact signal names")
        cols = [header.index(n) for n in (axis, *names)]
        data = []
        for i, row in enumerate(reader, 2):
            if len(row) != len(header):
                raise ValueError(f"unexpected column count on row {i}")
            sample = [float(row[k]) for k in cols]
            if not all(map(math.isfinite, sample)) or (data and sample[0] <= data[-1][0]):
                raise ValueError(f"expected finite samples and increasing time on row {i}")
            data.append(sample)
    if len(data) < 2:
        raise ValueError("at least two time samples required")
    return data


def window(rows, lo, hi):
    if not rows[0][0] <= lo < hi <= rows[-1][0]:
        raise ValueError("both traces must cover the full requested interval")
    result = []
    for start, end in pairwise(rows):
        t0, t1 = start[0], end[0]
        if t1 <= lo or t0 >= hi:
            continue
        if t0 <= lo:
            u = (lo - t0) / (t1 - t0)
            result.append([lo] + [a + (b - a) * u for a, b in zip(start[1:], end[1:])])
        if t1 >= hi:
            u = (hi - t0) / (t1 - t0)
            result.append([hi] + [a + (b - a) * u for a, b in zip(start[1:], end[1:])])
            break
        result.append(end)
    return result


def edges(t, y, threshold, falling=False):
    crossings = []
    previous = None
    for i, value in enumerate(y):
        if value == threshold:
            continue
        if previous is not None:
            x = y[previous]
            crossed = (x > threshold > value) if falling else (x < threshold < value)
            if crossed:
                if i > previous + 2:
                    raise ValueError("ambiguous threshold plateau")
                if i == previous + 2:
                    crossings.append(t[i - 1])
                else:
                    crossings.append(
                        t[previous] + (threshold - x) * (t[i] - t[previous]) / (value - x)
                    )
        previous = i
    return crossings


def tone_amplitude(t, waveform, hz):
    """Single-frequency projection on a complete cycle window, with nonuniform time weights."""
    cycles = (t[-1] - t[0]) * hz
    if (
        not math.isfinite(cycles)
        or round(cycles) < 1
        or not math.isclose(cycles, round(cycles), rel_tol=1e-10)
    ):
        raise ValueError("use a whole number of cycles for tone analysis")
    if max(b - a for a, b in pairwise(t)) * hz >= 0.5:
        raise ValueError("insufficient time resolution for the requested tone")

    def average(v):
        return math.fsum(
            (b - a) * (y + z) * 0.5 for (a, b), (y, z) in zip(pairwise(t), pairwise(v))
        ) / (t[-1] - t[0])

    center = average(waveform)

    def project(fn):
        return average(
            [(v - center) * fn(2 * math.pi * hz * (x - t[0])) for x, v in zip(t, waveform)]
        )

    return 2 * math.hypot(project(math.cos), project(math.sin))


def measure(rows, args):
    samples = window(rows, *args.window)
    t = [p[0] for p in samples]

    def trace(start, diff):
        return [p[start] - (p[start + 1] if diff else 0.0) for p in samples]

    y = trace(1, args.negative)
    avg = math.fsum((b - a) * (v + w) / 2 for a, b, v, w in zip(t, t[1:], y, y[1:])) / (
        t[-1] - t[0]
    )
    values = {"mean": avg, "min": min(y), "max": max(y), "peak_to_peak": max(y) - min(y)}
    notes = {"points": len(t)}
    if args.tone_hz is not None:
        drive = [p[-1] for p in samples]
        denominator = tone_amplitude(t, drive, args.tone_hz)
        if denominator <= 16 * math.ulp(max(map(abs, drive))):
            raise ValueError("drive amplitude is zero or below numeric resolution")
        values["gain"] = tone_amplitude(t, y, args.tone_hz) / denominator
    if args.frequency:
        hits = edges(t, y, args.level)
        if len(hits) < 3:
            raise ValueError("need at least two complete periods in the interval")
        values["frequency"] = (len(hits) - 1) / (hits[-1] - hits[0])
        notes["periods"] = len(hits) - 1
    if args.reference:
        ref = trace(2 + int(bool(args.negative)), args.ref_negative)
        src = edges(t, ref, args.ref_level)
        dest = edges(t, y, args.level, args.inverting)
        delays = []
        notes["skipped"] = 0
        for i, ti in enumerate(src):
            next_edge = src[i + 1] if i + 1 < len(src) else math.inf
            end = ti + args.max_delay
            eps = 8 * max(math.ulp(ti), math.ulp(end), math.ulp(args.max_delay))
            if not math.isfinite(end):
                raise ValueError("invalid delay limit")
            if end > t[-1] + eps:
                notes["skipped"] += 1
                continue
            if end >= next_edge - eps:
                raise ValueError("use a delay bound shorter than the reference period")
            start_index = bisect.bisect_left(dest, ti - eps)
            stop_index = bisect.bisect_right(dest, end + eps)
            if stop_index - start_index != 1:
                raise ValueError("missing or ambiguous response edge within the delay limit")
            delays.append(max(0.0, dest[start_index] - ti))
        if not delays:
            raise ValueError("no complete delay windows")
        values["delay"] = fmean(delays)
        notes["pairs"] = len(delays)
    if not all(map(math.isfinite, values.values())):
        raise ValueError("non-finite metric")
    return values, notes


def pct(a, b):
    if a == 0:
        return None
    delta = (b - a) / abs(a) * 100
    if not math.isfinite(delta):
        raise ValueError("non-finite percentage")
    return delta


def label(value):
    # Allow plain text only. In particular, a label cannot embed Markdown images.
    return "".join(
        c if c.isalnum() or c in " .,，。" else f"&#{ord(c)};" if c.isprintable() else " "
        for c in value
    )


def report(results, a):
    titles = {
        "mean": "时间加权均值",
        "min": "最小值",
        "max": "最大值",
        "peak_to_peak": "峰峰值",
        "frequency": "频率",
        "gain": "指定频点幅值比",
        "delay": "平均传播延迟",
    }
    units = {"frequency": "Hz", "delay": "s"}
    if a.tone_hz is not None:
        units["gain"] = label(a.unit) + "/" + label(a.drive_unit)
    lines = ["# 前后仿对比", ""]
    for key, title in (("pre", "原理图前仿"), ("post", "版图后仿")):
        lines.extend(["## " + title, "", "| 指标 | 结果 | 判定或相对变化 |", "|---|---:|---|"])
        for name, num in results[key].items():
            unit = units.get(name, label(a.unit))
            c = results["change_percent"][name]
            note = (
                "未输入规格"
                if key == "pre"
                else ("前仿为零，比例未定义" if c is None else f"{c:+.4g}%")
            )
            lines.append(f"| {titles[name]} | {num:.8g} {unit} | {note} |")
        lines.append("")
    notes = results["selection"]
    lines += [
        "## 测量口径",
        "",
        "条件由调用者提供，需核对两次仿真是否一致。" + label(a.condition),
        "",
        f"时间窗 {a.window[0]:.8g} 至 {a.window[1]:.8g} s，轴为 {label(a.axis)}。",
        "信号为 " + label(a.signal) + (" 减 " + label(a.negative) if a.negative else "") + "。",
        "边界按相邻采样点线性插值，均值按时间以梯形积分。变化率按差值除以前仿绝对值计算。",
    ]
    if a.tone_hz is not None:
        lines.append(
            f"正弦扰动频率 {a.tone_hz:.8g} Hz，输出与 {label(a.drive)} 的幅值比由去均值后的整周期正交投影计算。"
        )
    if a.frequency:
        lines.append(
            f"输出上升沿阈值 {a.level:g}，完整周期数前仿 {notes['pre']['periods']}，后仿 {notes['post']['periods']}。"
        )
    if a.reference:
        ref = label(a.reference) + (" 减 " + label(a.ref_negative) if a.ref_negative else "")
        sense = "下降沿" if a.inverting else "上升沿"
        lines.append(
            f"参考 {ref} 上升沿阈值 {a.ref_level:g}，输出{sense}阈值 {a.level:g}，限时 {a.max_delay:g} s。"
            f"配对数前仿 {notes['pre']['pairs']}，后仿 {notes['post']['pairs']}。"
        )
        if notes["pre"]["skipped"]:
            lines.append(f"因尾部等待窗不完整，前后仿各略过 {notes['pre']['skipped']} 个参考沿。")
        else:
            lines.append("所有参考沿均有完整等待窗。")
    lines.extend(["", "## 总结", ""])
    for n in ("mean", "peak_to_peak", "frequency", "delay", "gain"):
        if n in results["pre"]:
            diff = results["post"][n] - results["pre"][n]
            unit = units.get(n, label(a.unit))
            lines.append(f"- {titles[n]}的后仿与前仿之差为 {diff:+.6g} {unit}。")
    lines += ["", "尚未核实设计规格及完整系统表现，无法据此判定合格。", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("pre", "post"):
        ap.add_argument("--" + name, type=Path, required=True)
    ap.add_argument("--axis", required=True, help="Time column in seconds")
    ap.add_argument("--signal", required=True, help="Positive or single-ended output")
    ap.add_argument("--negative")
    ap.add_argument("--unit", required=True)
    ap.add_argument("--window", nargs=2, type=float, required=True, metavar=("START_S", "END_S"))
    ap.add_argument("--frequency", action="store_true")
    ap.add_argument("--level", type=float)
    ap.add_argument("--tone-hz", type=float, help="Frequency for a whole-cycle amplitude ratio")
    ap.add_argument("--drive")
    ap.add_argument("--drive-unit")
    ap.add_argument("--reference")
    ap.add_argument("--ref-negative")
    ap.add_argument("--ref-level", type=float)
    ap.add_argument("--max-delay", type=float)
    ap.add_argument("--inverting", action="store_true")
    ap.add_argument("--condition", help="Verified conditions to include in the local report")
    ap.add_argument("--report", type=Path, help="New Markdown file")
    a = ap.parse_args()
    if a.tone_hz is not None:
        if a.tone_hz <= 0 or not math.isfinite(a.tone_hz) or not a.drive or not a.drive_unit:
            ap.error("tone needs a positive frequency, --drive and --drive-unit")
    elif a.drive or a.drive_unit:
        ap.error("drive options need --tone-hz")
    if a.report and not a.condition:
        ap.error("--report needs --condition")
    if a.reference and (a.ref_level is None or a.max_delay is None or a.max_delay <= 0):
        ap.error("delay needs --ref-level and a positive --max-delay")
    if not a.reference and (
        a.inverting or a.ref_negative or a.ref_level is not None or a.max_delay is not None
    ):
        ap.error("delay options need --reference")
    if (a.frequency or a.reference) and a.level is None:
        ap.error("supply --level for edge measurements")
    if any(not math.isfinite(n) for n in (a.level, a.ref_level, a.max_delay) if n is not None):
        ap.error("levels and delay must be finite")
    names = [n for n in (a.signal, a.negative, a.reference, a.ref_negative, a.drive) if n]
    if len(set(names)) != len(names) or not a.signal.strip():
        ap.error("use distinct nonempty signal names")
    try:
        if a.pre.samefile(a.post):
            ap.error("supply two different files")
        results = {"selection": {}}
        for key in ("pre", "post"):
            data = load_csv(getattr(a, key), a.axis, names)
            results[key], results["selection"][key] = measure(data, a)
        if a.reference and any(
            results["selection"]["pre"][k] != results["selection"]["post"][k]
            for k in ("pairs", "skipped")
        ):
            ap.error("different valid or skipped edge counts; align conditions and windows")
        results["change_percent"] = {
            k: pct(v, results["post"][k]) for k, v in results["pre"].items()
        }
        if a.report:
            body = report(results, a)
            with a.report.open("x", encoding="utf-8") as fh:
                fh.write(body)
        print(json.dumps(results, allow_nan=False))
    except (OSError, ValueError, csv.Error, OverflowError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
