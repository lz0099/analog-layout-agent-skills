#!/usr/bin/env python3
"""Inspect flat passive records or translate an explicitly mapped subset to a new file."""

import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path

ID = r"[A-Za-z_][A-Za-z_0-9]*"
NODE = r"[A-Za-z0-9_][A-Za-z0-9_+/@.-]*"
NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?[a-zA-Z]*"
PASSIVE = re.compile(
    rf"""mr_pp\s+'([rc])\s+"({ID})"\s+'\(\s*"({NODE})"\s+"({NODE})"\s*\)\s+({NUM})"""
)
DEVICE = re.compile(rf"""mr_pi\s+"({ID})"\s+"({ID})"\s+'\(((?:\s*"{NODE}")+\s*)\)\s+'\((.*)\)""")
PAIR = re.compile(rf'\s*\(\s*"({ID})"\s+({NUM})\s*\)')
FACTORS = {"": 1, "a": 1e-18, "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3}


def number(raw):
    suffix = re.search("[a-zA-Z]*$", raw)[0]
    if suffix not in FACTORS:
        raise ValueError("unsupported unit suffix")
    val = float(raw.removesuffix(suffix)) * FACTORS[suffix]
    if not math.isfinite(val):
        raise ValueError("nonfinite parameter")
    return val


def read(path):
    seen = set()
    records = []
    with path.open(encoding="utf-8-sig") as stream:
        for no, line in enumerate(stream, 1):
            s = line.strip()
            if not s or s.startswith((";", "//", "*")):
                continue
            p = PASSIVE.fullmatch(s)
            d = DEVICE.fullmatch(s)
            if p:
                kind, name, a, b, raw = p.groups()
                nodes, props = (a, b), {kind: number(raw)}
                if props[kind] < 0:
                    raise ValueError(f"negative passive on line {no}")
            elif d:
                kind, name, terminals, text = d.groups()
                if kind in {"r", "c"}:
                    raise ValueError("ambiguous device kind")
                nodes = tuple(re.findall('"([^"]+)"', terminals))
                props = {}
                while text.strip():
                    item = PAIR.match(text)
                    if not item or item[1] in props:
                        raise ValueError(f"unsupported or duplicate parameter on line {no}")
                    props[item[1]] = number(item[2])
                    text = text[item.end() :]
            else:
                raise ValueError(f"unsupported record on line {no}; no partial conversion")
            if name in seen:
                raise ValueError(f"duplicate element on line {no}")
            seen.add(name)
            records.append((kind, name, nodes, props))
    if not records:
        raise ValueError("empty netlist")
    return records


def summarize(items, rails):
    parent = {node: node for _, _, nodes, _ in items for node in nodes}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for kind, _, nodes, _ in items:
        if kind == "r":
            left, right = map(root, nodes)
            if left != right:
                parent[max(left, right)] = min(left, right)
    if set(rails) - set(parent):
        raise ValueError("rail outside the netlist")
    supplies = {root(n) for n in rails}
    pairs = defaultdict(float)
    counts = defaultdict(int)
    for kind, _, nodes, props in items:
        if kind == "c":
            a, b = sorted(map(root, nodes))
            category = (
                "internal"
                if a == b
                else ("signal_signal", "signal_rail", "rail_rail")[
                    int(a in supplies) + int(b in supplies)
                ]
            )
            key = (a, b, category)
            pairs[key] += props["c"]
            counts[key] += 1
    return [
        {"pair": [k[0], k[1]], "class": k[2], "farads": v, "count": counts[k]}
        for k, v in sorted(pairs.items(), key=lambda kv: -kv[1])
    ]


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key in mapping")
    return dict(pairs)


def convert(items, top, ports, config):
    if not re.fullmatch(ID, top) or len(set(ports)) != len(ports):
        raise ValueError("invalid subcircuit or duplicate ports")
    raw_nodes = {n for _, _, nodes, _ in items for n in nodes}
    if set(ports) - raw_nodes:
        raise ValueError("port missing from input")
    aliases = config.get("nodes", {})
    models = config.get("models", {})
    if set(config) - {"nodes", "models"} or set(aliases) - raw_nodes:
        raise ValueError("unknown mapping field or node")
    names = {n: aliases.get(n, n) for n in raw_nodes}
    if any(not re.fullmatch(r"(?:0|" + ID + r")", n) for n in names.values()):
        raise ValueError("provide explicit safe aliases for special node names")
    if len(set(names.values())) != len(names) or ("0" in names and names["0"] != "0"):
        raise ValueError("alias collision or ground remapping")
    lines = ["subckt " + top + " " + " ".join(names[n] for n in ports)]
    for kind, instance, nodes, props in items:
        if kind in ("r", "c"):
            model = {"r": "resistor", "c": "capacitor"}[kind]
            keys = {kind: kind}
        else:
            rule = models.get(kind)
            if not isinstance(rule, dict) or set(rule) != {"target", "pins", "parameters"}:
                raise ValueError("missing or invalid explicit model rule")
            model, keys = rule["target"], rule["parameters"]
            if rule["pins"] != len(nodes) or set(props) != set(keys):
                raise ValueError("pin count or complete parameter set mismatch")
            if not re.fullmatch(ID, model) or any(
                not re.fullmatch(ID, key) for key in keys.values()
            ):
                raise ValueError("invalid model or parameter identifier")
            if len(set(keys.values())) != len(keys):
                raise ValueError("parameter mapping collision")
        params = " ".join(f"{keys[k]}={v:.15g}" for k, v in props.items())
        wire = " ".join(names[n] for n in nodes)
        lines.append(f"  {instance} ({wire}) {model} {params}".rstrip())
    return "\n".join(lines + ["ends " + top, ""])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(required=True, dest="operation")
    summary = sub.add_parser("summary")
    summary.add_argument("input", type=Path)
    summary.add_argument(
        "--rails", nargs="*", required=True, help="Explicit supply/bias nodes; leave empty for none"
    )
    deck = sub.add_parser("convert")
    deck.add_argument("input", type=Path)
    deck.add_argument("--top", required=True)
    deck.add_argument("--ports", nargs="+", required=True)
    deck.add_argument("--map", type=Path, help="Local JSON describing nodes and models")
    deck.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    try:
        items = read(a.input)
        if a.operation == "summary":
            print(json.dumps(summarize(items, a.rails), indent=2, allow_nan=False))
            return
        config = (
            json.loads(a.map.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
            if a.map
            else {}
        )
        result = convert(items, a.top, a.ports, config)
        with a.out.open("x", encoding="utf-8") as f:
            f.write(result)
        print(json.dumps({"records": len(items), "ports": len(a.ports)}))
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
