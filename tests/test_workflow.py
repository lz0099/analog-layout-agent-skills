"""Offline synthetic tests, with an isolated temporary directory per test."""

import ast
import csv
import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FZ = ROOT / "fz" / "scripts"
READ = ROOT / "eda-readonly" / "scripts"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.before, self.after = self.work / "a.csv", self.work / "b.csv"
        self.example = (ROOT / "fz/references/example.md").read_text(encoding="utf-8")
        self.csvs = re.findall(r"```csv\n(.*?)```", self.example, flags=re.DOTALL)
        self.before.write_text(self.csvs[0], encoding="utf-8")
        self.after.write_text(self.csvs[1], encoding="utf-8")
        self.report = self.work / "out.md"

    def cli(self, script, *args, fails=False):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(script), *map(str, args)],
            cwd=self.work,
            check=False,
            capture_output=True,
            encoding="utf-8",
            timeout=12,
        )
        self.assertNotIn("Traceback", result.stderr)
        if fails:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def delay(self, limit="3e-9", end="4e-9", fails=False):
        return self.cli(
            FZ / "compare.py",
            "--pre",
            self.before,
            "--post",
            self.after,
            "--axis",
            "time",
            "--signal",
            "sense",
            "--reference",
            "drive",
            "--unit",
            "V",
            "--window",
            "0",
            end,
            "--level",
            ".5",
            "--ref-level",
            ".5",
            "--max-delay",
            limit,
            "--condition",
            "![demo](image-placeholder.png)",
            "--report",
            self.report,
            fails=fails,
        )

    def test_examples_and_report(self):
        result = json.loads(self.delay())
        self.assertAlmostEqual(result["pre"]["delay"] * 1e9, 1)
        self.assertAlmostEqual(result["post"]["delay"] * 1e9, 2)
        self.assertAlmostEqual(result["change_percent"]["delay"], 100)
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("+100%", text)
        self.assertIn("所有参考沿均有完整等待窗", text)
        self.assertNotIn("等待窗不完整", text)
        self.assertNotIn("![demo]", text)
        self.assertEqual(text.count("| 指标 |"), 2)
        self.delay(fails=True)
        self.assertEqual(self.report.read_text(encoding="utf-8"), text)

    def test_missing_tail(self):
        self.delay(end="5e-9", fails=True)
        self.assertFalse(self.report.exists())

    def test_touch_is_not_a_crossing(self):
        self.after.write_text("time,drive,sense\n0,0,0\n1e-9,1,0\n2e-9,1,0\n3e-9,1,.5\n4e-9,1,0\n")
        self.delay(fails=True)
        self.assertFalse(self.report.exists())

    def test_exact_limit(self):
        self.after.write_text(self.csvs[0])
        self.assertAlmostEqual(json.loads(self.delay(limit="1e-9"))["pre"]["delay"] * 1e9, 1)

    def test_mismatched_pair_counts(self):
        self.before.write_text(self.csvs[0] + "5e-9,0,0\n6e-9,1,0\n7e-9,1,1\n9e-9,1,1\n")
        self.after.write_text(self.csvs[1] + "5e-9,0,0\n6e-9,0,0\n7e-9,1,1\n9e-9,1,1\n")
        self.assertIn("counts", self.delay(end="9e-9", fails=True))
        self.assertFalse(self.report.exists())

    def test_multiple_edges(self):
        self.after.write_text("time,drive,sense\n0,0,0\n1e-9,1,1\n2e-9,1,0\n3e-9,1,1\n4e-9,1,1\n")
        self.delay(fails=True)
        self.assertFalse(self.report.exists())

    def test_time_weighting_and_zero_reference(self):
        self.before.write_text("t,y\n0,0\n1,0\n4,0\n")
        self.after.write_text("t,y\n0,0\n1,3\n4,3\n")
        output = json.loads(
            self.cli(
                FZ / "compare.py",
                "--pre",
                self.before,
                "--post",
                self.after,
                "--axis",
                "t",
                "--signal",
                "y",
                "--unit",
                "A",
                "--window",
                0.5,
                3.5,
            )
        )
        self.assertAlmostEqual(output["post"]["mean"], 2.875)
        self.assertIsNone(output["change_percent"]["mean"])

    def test_frequency_on_differential_signals(self):
        for path in (self.before, self.after):
            path.write_text(
                "t,a,b\n" + "".join(f"{i},0,{(1, -1, -1, 1)[i % 4]}\n" for i in range(13))
            )
        result = json.loads(
            self.cli(
                FZ / "compare.py",
                "--pre",
                self.before,
                "--post",
                self.after,
                "--axis",
                "t",
                "--signal",
                "a",
                "--negative",
                "b",
                "--unit",
                "V",
                "--window",
                0,
                12,
                "--frequency",
                "--level",
                0,
            )
        )
        self.assertAlmostEqual(result["pre"]["frequency"], 0.25)

    def test_noise_reference_and_units(self):
        for flag, value in (("--psd", 4e-12), ("--asd", 2e-6)):
            pn = json.loads(
                self.cli(
                    FZ / "pn_extract.py",
                    "--positive",
                    0,
                    1,
                    "--negative",
                    0,
                    -1,
                    "--offset-hz",
                    100,
                    flag,
                    value,
                )
            )
            self.assertEqual(pn["differential_rms_v"], 2)
            self.assertAlmostEqual(pn["noise_to_carrier_db_per_hz"], -120)
        self.cli(
            FZ / "pn_extract.py",
            "--positive",
            1,
            1,
            "--negative",
            1,
            1,
            "--offset-hz",
            100,
            "--psd",
            1,
            fails=True,
        )

    def test_psf_real_complex_and_filter(self):
        psf = self.work / "trace.ascii"
        psf.write_text(
            'SWEEP\n"x" "sweep"\nTRACE\nVALUE\n"x" 1\n"a" (1.2 -3)\n"b" 9\n'
            '"x" 2\n"a" (2, 3)\n"b" 4\nEND\n'
        )
        before = psf.read_bytes()
        dest = self.work / "table.csv"
        self.cli(READ / "psf_read.py", psf, "--axis", "x", "--signals", "a", "--csv", dest)
        with dest.open(newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(
            rows, [["x", "a.re", "a.im"], ["1.0", "1.2", "-3.0"], ["2.0", "2.0", "3.0"]]
        )
        self.assertEqual(psf.read_bytes(), before)
        self.cli(
            READ / "psf_read.py", psf, "--axis", "x", "--signals", "b", "--csv", dest, fails=True
        )

    def test_psf_validation_leaves_no_output(self):
        for data in [
            '"x" 2\n',
            '"x" 2\n"a" 1\n"a" 3\n',
            '"x" 1\n"a" 3\n',
            '"x" 2\n"a" (1 2)\n',
            '"x" 2\n"a" NaN\n',
        ]:
            psf = self.work / "input.ascii"
            psf.write_text('VALUE\n"x" 1\n"a" 0\n' + data + "END\n")
            self.cli(
                READ / "psf_read.py",
                psf,
                "--axis",
                "x",
                "--signals",
                "a",
                "--csv",
                self.report,
                fails=True,
            )
            self.assertFalse(self.report.exists())

    def test_psf_header_safety(self):
        p = self.work / "wave.ascii"
        p.write_text('VALUE\n"x" 1\n"=a" 2\nEND\n')
        self.cli(
            READ / "psf_read.py",
            p,
            "--axis",
            "x",
            "--signals",
            "=a",
            "--csv",
            self.report,
            fails=True,
        )
        self.assertFalse(self.report.exists())

    def test_passive_clusters(self):
        p = self.work / "toy"
        p.write_text("""mr_pp 'r "r1" '("mid" "in") 4
mr_pp 'c "c1" '("mid" "ret") 2p
mr_pp 'c "c2" '("in" "ret") 3p
""")
        rows = json.loads(self.cli(FZ / "pex.py", "summary", p, "--rails", "ret"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["class"], "signal_rail")
        self.assertTrue(math.isclose(rows[0]["farads"], 5e-12))

    def test_explicit_device_mapping(self):
        p = self.work / "toy"
        p.write_text("""mr_pi "toy" "u1" '("a+" "b") '(("size" 3u))\n""")
        conf = self.work / "config"
        conf.write_text(
            '{"nodes":{"a+":"in_a"},"models":{"toy":{"target":"demo","pins":2,'
            '"parameters":{"size":"width"}}}}'
        )
        flags = ["convert", p, "--top", "sample", "--ports", "a+", "b", "--out", self.report]
        self.cli(FZ / "pex.py", *flags, fails=True)
        self.assertFalse(self.report.exists())
        self.cli(FZ / "pex.py", *flags, "--map", conf)
        self.assertIn("u1 (in_a b) demo width=3e-06", self.report.read_text())

    def test_no_lossy_deck(self):
        p = self.work / "toy"
        for row in [
            """mr_pp 'c "c" '("a" "b") 3x""",
            "unrecognized input",
            """mr_pi "other" "dev" '("a" "b") '()""",
        ]:
            p.write_text(row + "\n")
            self.cli(
                FZ / "pex.py",
                "convert",
                p,
                "--top",
                "demo",
                "--ports",
                "a",
                "b",
                "--out",
                self.report,
                fails=True,
            )
            self.assertFalse(self.report.exists())

    def test_nonuniform_tone_with_different_dc_offsets(self):
        for path, k in ((self.before, 2), (self.after, 3)):
            points = [i / 32 for i in range(65) if i % 8 != 3]
            rows = ["t,driver,probe"]
            for x in points:
                y = math.sin(2 * math.pi * x)
                rows.append(f"{x},{y + 8},{y * k - 13}")
            path.write_text("\n".join(rows) + "\n")
        args = [
            "--pre",
            self.before,
            "--post",
            self.after,
            "--axis",
            "t",
            "--signal",
            "probe",
            "--unit",
            "A",
            "--tone-hz",
            1,
            "--drive",
            "driver",
            "--drive-unit",
            "V",
            "--window",
            0,
        ]
        result = json.loads(self.cli(FZ / "compare.py", *args, 2))
        self.assertAlmostEqual(result["pre"]["gain"], 2)
        self.assertAlmostEqual(result["change_percent"]["gain"], 50)
        self.cli(FZ / "compare.py", *args, 1.5, fails=True)

    def test_no_automatic_execution(self):
        for folder in (FZ, READ):
            for script in folder.glob("*.py"):
                tree = ast.parse(script.read_text(encoding="utf-8"))
                self.assertTrue(
                    any(
                        isinstance(x, ast.If) and ast.unparse(x.test) == "__name__ == '__main__'"
                        for x in tree.body
                    ),
                    script.name,
                )
                self.assertIn("usage:", self.cli(script, "--help").lower())

    def test_find_paths_are_relative(self):
        (self.work / "demo_hold.scs").write_text("fake input")
        found = json.loads(
            self.cli(READ / "eda_find.py", "--root", self.work, "--cell", "DEMO_HOLD")
        )
        self.assertEqual(found["candidates"], ["demo_hold.scs"])


if __name__ == "__main__":
    unittest.main()
