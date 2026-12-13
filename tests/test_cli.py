"""Black-box CLI contract tests using filename-only fixtures."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Commands(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.wheels = self.root / "wheelhouse"
        self.wheels.mkdir()
        self.pins = self.root / "pins.txt"
        self.pins.write_text("demo-pkg==1.0\n", encoding="utf-8")
        self.target = self.root / "target.json"
        self.target.write_text(
            json.dumps(
                {
                    "schema": 1,
                    "label": "win",
                    "tags": ["cp312-cp312-win_amd64", "cp38-abi3-win_amd64", "py3-none-any"],
                }
            ),
            encoding="utf-8",
        )

    def run_command(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "wheelhouse_matrix.cli", *map(str, args)],
            capture_output=True,
            text=True,
            check=False,
        )

    def check_cli(self, *args):
        return self.run_command(
            "check", self.wheels, "--pins", self.pins, "--target", self.target, "--json", *args
        )

    def add(self, name):
        (self.wheels / name).touch()

    def case(self, code, state):
        result = self.check_cli()
        self.assertEqual(result.returncode, code, result.stderr)
        row = json.loads(result.stdout)["rows"][0]
        self.assertEqual(row["status"], state)
        return row

    def test_capture_is_reusable(self):
        out = self.run_command("capture", "actual")
        self.assertEqual(out.returncode, 0)
        self.target.write_text(out.stdout, encoding="utf-8")
        self.add("demo_pkg-1.0-py3-none-any.whl")
        self.assertEqual(self.case(0, "covered")["target"], "actual")

    def test_target_preference(self):
        self.add("demo_pkg-1.0-py3-none-any.whl")
        self.add("demo_pkg-1.0-cp312-cp312-win_amd64.whl")
        self.assertEqual(self.case(0, "covered")["matched_tag"], "cp312-cp312-win_amd64")

    def test_compressed_tags(self):
        self.add("demo_pkg-1.0-py2.py3-none-any.whl")
        self.assertEqual(self.case(0, "covered")["matched_tag"], "py3-none-any")

    def test_stable_abi(self):
        self.add("demo_pkg-1.0-cp38-abi3-win_amd64.whl")
        self.case(0, "covered")

    def test_matching_subtags_are_not_enough(self):
        self.add("demo_pkg-1.0-cp312-cp312-manylinux_2_28_x86_64.whl")
        self.add("demo_pkg-1.0-cp312-abi3-win_amd64.whl")
        self.case(1, "incompatible_tags")

    def test_missing_version(self):
        self.add("demo_pkg-2.0-py3-none-any.whl")
        self.case(1, "missing_version")

    def test_cross_target_mixed_result(self):
        other = self.root / "other.json"
        other.write_text(
            '{"schema":1,"label":"linux","tags":["cp312-cp312-manylinux_2_28_x86_64"]}'
        )
        self.add("demo_pkg-1.0-cp312-cp312-win_amd64.whl")
        result = self.check_cli("--target", other)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            [x["status"] for x in json.loads(result.stdout)["rows"]],
            ["covered", "incompatible_tags"],
        )

    def test_bom_pin_input(self):
        self.pins.write_text("demo-pkg==1.0\n", encoding="utf-8-sig")
        self.add("demo_pkg-1.0-py3-none-any.whl")
        self.case(0, "covered")

    def test_unsupported_requirements_syntax(self):
        self.pins.write_text("demo-pkg>=1.0\n", encoding="utf-8")
        self.assertEqual(self.check_cli().returncode, 2)

    def test_wheel_filename_error(self):
        self.add("broken.whl")
        result = self.check_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid wheel filename", result.stderr)

    def test_bad_snapshot(self):
        self.target.write_text('{"schema":true,"label":"example","tags":[]}')
        self.assertEqual(self.check_cli().returncode, 2)

    def test_duplicate_target_label(self):
        self.assertEqual(self.check_cli("--target", self.target).returncode, 2)

    def test_conflicting_pin(self):
        self.pins.write_text("demo-pkg==1\nDemo_Pkg==2\n", encoding="utf-8")
        self.assertEqual(self.check_cli().returncode, 2)


if __name__ == "__main__":
    unittest.main()
