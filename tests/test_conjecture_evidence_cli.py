from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys

from or_discovery.conjectures.cli import main
from tests.helpers import FileTestCase


WORKSPACE = Path(__file__).resolve().parents[1]
PROPERTIES = WORKSPACE / "validation/milestone-4-3-implementation/cli-demo-accepted/properties"
EXPERIMENTS = WORKSPACE / "validation/milestone-4-implementation/cli-demo/numerical-runs"
PROJECT = "85720e4a-767f-4ea2-9688-a336ab0b6e75"
REPORT = "9e4f4757-0f22-4186-8107-8bfbba92c425"


class EvidenceCliTests(FileTestCase):
    def cli(self, *args):
        out, error = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(error):
            try:
                code = main(list(map(str, args)))
            except SystemExit as exc:
                code = exc.code
        value = out.getvalue()
        return code, json.loads(value) if value.lstrip().startswith("{") else value, error.getvalue()

    def close_arguments(self, output=None):
        return ["evidence", "close", "--project-id", PROJECT, "--properties-root", PROPERTIES,
                "--experiments-root", EXPERIMENTS, "--property-id", REPORT,
                "--approved-source-root", PROPERTIES, "--approved-source-root", EXPERIMENTS,
                "--output-root", output or self.root / "closure", "--research-question", "Trace the actual inventory property evidence"]

    def test_close_and_verify_real_sources(self):
        code, result, error = self.cli(*self.close_arguments())
        self.assertEqual(code, 0, error)
        self.assertEqual(result["completeness"], "complete_for_explicit_request")
        self.assertEqual(result["freshness"], "current")
        self.assertTrue(Path(result["bundle_path"]).is_file())
        code, verified, error = self.cli("evidence", "verify", "--bundle", result["bundle_path"],
            "--approved-source-root", PROPERTIES, "--approved-source-root", EXPERIMENTS)
        self.assertEqual(code, 0, error)
        self.assertEqual(verified["freshness"], "current")

    def test_inspect_report_is_read_only_and_explicitly_scoped(self):
        code, result, error = self.cli("evidence", "inspect-report", "--project-id", PROJECT,
            "--properties-root", PROPERTIES, "--property-id", REPORT,
            "--approved-source-root", PROPERTIES)
        self.assertEqual(code, 0, error)
        self.assertEqual(result["property_id"], REPORT)
        self.assertEqual(result["project_id"], PROJECT)
        self.assertGreater(result["difference_row_count"], 0)
        self.assertFalse(result["source_closure_validated"])
        self.assertFalse((self.root / "closure").exists())

    def test_output_collision_is_not_overwritten(self):
        output = self.root / "existing"
        output.mkdir()
        marker = self.write("existing/sentinel.txt", "preserved")
        code, _, error = self.cli(*self.close_arguments(output))
        self.assertEqual(code, 2)
        self.assertEqual(marker.read_text(), "preserved")
        self.assertNotIn("Traceback", error)

    def test_full_source_inspection_succeeds_with_explicit_stores(self):
        code, result, error = self.cli("evidence", "inspect-report", "--project-id", PROJECT,
            "--properties-root", PROPERTIES, "--property-id", REPORT,
            "--experiments-root", EXPERIMENTS, "--approved-source-root", PROPERTIES,
            "--approved-source-root", EXPERIMENTS)
        self.assertEqual(code, 0, error)
        self.assertEqual(result["freshness"], "current")
        self.assertTrue(result["source_closure_validated"])

    def test_bad_scope_or_identifier_has_no_traceback(self):
        for replacement in ("not-a-uuid", "00000000-0000-0000-0000-000000000000"):
            args = self.close_arguments(self.root / replacement)
            args[args.index("--project-id")+1] = replacement
            code, _, error = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", error)

    def test_required_source_roots_are_not_inferred_from_uuid(self):
        code, _, error = self.cli("evidence", "close", "--project-id", PROJECT,
            "--properties-root", PROPERTIES, "--experiments-root", EXPERIMENTS,
            "--property-id", REPORT, "--output-root", self.root/"missing-roots", "--research-question", "Trace")
        self.assertEqual(code, 2)
        self.assertIn("approved-source-root", error)

    def test_help_works_from_another_directory_without_llm(self):
        env = {k:v for k,v in os.environ.items() if not k.startswith("OR_DISCOVERY_")}
        result = subprocess.run([sys.executable, "-m", "or_discovery.conjectures", "--help"],
            cwd=self.root, env=env, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("evidence", result.stdout)
        self.assertNotIn("generate", result.stdout)


if __name__ == "__main__":
    import unittest
    unittest.main()
