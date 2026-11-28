from unittest.mock import patch

from or_discovery.libraries.discovery import discover_local
from tests.helpers import FileTestCase


class LibraryDiscoveryTests(FileTestCase):
    def test_lean_toolchain_and_direct_dependencies_are_read_statically(self):
        self.write("lean-toolchain", "leanprover/lean4:v4.30.0\n")
        self.write("lakefile.toml", 'name="Demo"\n[[require]]\nname="mathlib"\nrev="v4.30.0"\n')
        result = discover_local(self.root)
        self.assertEqual(result["resource_type"], "lean")
        self.assertEqual(result["programming_language"], "Lean4")
        self.assertEqual(result["runtime"], "leanprover/lean4:v4.30.0")
        self.assertIn("mathlib@v4.30.0", result["dependencies"])

    def test_python_configuration_is_never_imported(self):
        self.write("pyproject.toml", '[project]\nname="demo"\nversion="1.2"\ndependencies=["numpy"]\n')
        self.write("__init__.py", 'raise RuntimeError("must not run")\n')
        with patch("subprocess.run") as process:
            result = discover_local(self.root)
        self.assertEqual(result["resource_type"], "python")
        self.assertEqual(result["version"], "1.2")
        process.assert_not_called()

    def test_license_presence_does_not_imply_verified_permission(self):
        self.write("LICENSE", "MIT")
        self.write("paper.md", "Some mathematics")
        result = discover_local(self.root)
        self.assertEqual(result["license"], "unknown")
        self.assertFalse(result["license_verified"])
        self.assertEqual(result["reuse_permission"], "unknown")

    def test_paper_and_unknown_sources_are_distinguished(self):
        self.write("paper.txt", "Theorem discussion")
        self.assertEqual(discover_local(self.root)["resource_type"], "paper")
        empty = self.root / "empty"
        empty.mkdir()
        self.assertEqual(discover_local(empty)["resource_type"], "unknown")

    def test_missing_path_is_rejected(self):
        with self.assertRaises(ValueError):
            discover_local(self.root / "missing")

