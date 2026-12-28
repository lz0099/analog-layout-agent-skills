#!/usr/bin/env python3
"""Compute a differential fundamental ratio from matching RMS phasors and one-sided PSD."""

import argparse
import json
import math


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("positive", "negative"):
        ap.add_argument(
            "--" + key, nargs=2, required=True, type=float, metavar=("REAL_V", "IMAG_V")
        )
    ap.add_argument("--offset-hz", type=float, required=True)
    kind = ap.add_mutually_exclusive_group(required=True)
    kind.add_argument("--psd", type=float, help="differential noise in V^2/Hz")
    kind.add_argument("--asd", type=float, help="differential noise in V/sqrt(Hz)")
    a = ap.parse_args()
    amplitude = abs(complex(*a.positive) - complex(*a.negative))
    density = a.asd if a.asd is not None else a.psd
    if not all(math.isfinite(x) and x > 0 for x in (density, amplitude, a.offset_hz)):
        ap.error("offset, noise and differential fundamental must be positive and finite")
    ratio = (20 if a.asd is not None else 10) * math.log10(density) - 20 * math.log10(amplitude)
    print(
        json.dumps(
            {
                "offset_hz": a.offset_hz,
                "differential_rms_v": amplitude,
                "noise_to_carrier_db_per_hz": ratio,
            },
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
