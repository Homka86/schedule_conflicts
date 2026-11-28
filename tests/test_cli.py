import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "schedule_conflicts", *map(str, args)],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            check=False,
        )

    def test_example_to_stdout(self):
        result = self.run_cli("--input", "data/schedule.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual(
            report["summary"],
            {"lesson_count": 5, "active_lesson_count": 4, "conflict_count": 2},
        )
        self.assertEqual(
            report["conflicts"],
            [
                {"lesson_ids": ["math-1", "math-2"], "reasons": ["teacher"]},
                {"lesson_ids": ["math-1", "english-1"], "reasons": ["student"]},
            ],
        )

    def test_output_directory_and_strict_exit_code(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "result.json"
            result = self.run_cli(
                "--input",
                "data/schedule.json",
                "--output",
                output,
                "--fail-on-conflicts",
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(
                json.loads(output.read_text())["summary"]["conflict_count"], 2
            )

    def test_valid_schedule_returns_zero_in_strict_mode(self):
        result = self.run_cli(
            "--input", "data/schedule_valid.json", "--fail-on-conflicts"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["conflicts"], [])

    def test_missing_and_invalid_input_do_not_produce_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            output = Path(directory) / "result.json"
            for content in (None, "{", '{"schema_version": 1, "lessons": [{}]}'):
                with self.subTest(content=content):
                    if content is not None:
                        path.write_text(content, encoding="utf-8")
                    result = self.run_cli("--input", path, "--output", output)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("Ошибка:", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(output.exists())

    def test_input_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            original = '{"schema_version": 1, "lessons": []}'
            path.write_text(original, encoding="utf-8")
            result = self.run_cli("--input", path, "--output", path)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_output_io_error_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli(
                "--input", "data/schedule.json", "--output", directory
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("Ошибка:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_input_argument_is_required(self):
        self.assertEqual(self.run_cli().returncode, 2)

    def test_json_and_html_are_saved_even_with_conflicts_in_strict_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "json" / "result.json"
            html = Path(directory) / "html" / "report.html"
            result = self.run_cli(
                "--input",
                "data/schedule.json",
                "--output",
                output,
                "--html",
                html,
                "--fail-on-conflicts",
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(
                json.loads(output.read_text())["summary"]["conflict_count"], 2
            )
            self.assertIn(
                "Общий преподаватель: teacher-1", html.read_text(encoding="utf-8")
            )

    def test_html_only_preserves_json_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            html = Path(directory) / "report.html"
            result = self.run_cli("--input", "data/schedule_valid.json", "--html", html)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["conflicts"], [])
            self.assertIn("Пересечений не найдено", html.read_text(encoding="utf-8"))

    def test_html_cannot_overwrite_input_or_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            original = '{"schema_version": 1, "lessons": []}'
            path.write_text(original, encoding="utf-8")
            result = self.run_cli("--input", path, "--html", path)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            output = Path(directory) / "result.json"
            result = self.run_cli("--input", path, "--html", output, "--output", output)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(output.exists())

    def test_invalid_input_creates_neither_report(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.json"
            output = Path(directory) / "result.json"
            html = Path(directory) / "report.html"
            source.write_text("{}", encoding="utf-8")
            result = self.run_cli("--input", source, "--output", output, "--html", html)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(output.exists())
            self.assertFalse(html.exists())

    def test_html_write_error_has_no_success_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli("--input", "data/schedule.json", "--html", directory)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
