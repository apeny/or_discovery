import unittest

from or_discovery.libraries.adapters import get_adapter
from or_discovery.libraries.adapters.lean_adapter import LeanAdapter
from or_discovery.libraries.catalog import econcslib_resource


class EconCSLibMetadataTests(unittest.TestCase):
    def test_repository_identity_and_pinned_revision_are_verified(self):
        item = econcslib_resource()
        self.assertEqual(item.repository_url, "https://github.com/gametheoryinlean/EconCSLib")
        self.assertEqual(item.commit_hash, "7cf3a05abbad108bdda61e018444aa58995e47cc")
        self.assertEqual(item.version, "0.1.0")

    def test_lean_library_is_not_a_python_solver(self):
        item = econcslib_resource()
        self.assertEqual(item.resource_type, "lean")
        self.assertEqual(item.programming_language, "Lean4")
        self.assertIsInstance(get_adapter(item), LeanAdapter)
        self.assertFalse(get_adapter(item).capabilities.can_execute)
        self.assertFalse(get_adapter(item).capabilities.can_verify)

    def test_license_is_verified_with_pinned_evidence(self):
        item = econcslib_resource()
        self.assertEqual(item.license, "Apache-2.0")
        self.assertTrue(item.license_verified)
        self.assertTrue(item.reuse_permitted)
        self.assertIn(item.commit_hash, item.license_evidence)
        self.assertTrue(item.license_evidence.endswith("/LICENSE"))

    def test_toolchain_dependencies_and_scope_are_explicit(self):
        item = econcslib_resource()
        self.assertIn("v4.30.0", item.runtime)
        self.assertTrue(any("mathlib" in dependency for dependency in item.dependencies))
        self.assertIn("game-theory", item.domain)
        self.assertEqual(item.integration_method, "lean-source-retrieval")
        self.assertEqual(item.review_status, "reviewed")
        self.assertTrue(any("not" in note.lower() and "verified" in note.lower() for note in item.security_notes))

