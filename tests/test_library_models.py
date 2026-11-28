import json
import unittest

from or_discovery.libraries.models import LibraryResource
from tests.library_helpers import resource


class LibraryModelTests(unittest.TestCase):
    def test_minimal_unknown_metadata_is_explicit(self):
        item = LibraryResource(name="Unknown")
        for field in ("version", "commit_hash", "license", "runtime", "local_path", "review_status"):
            self.assertEqual(getattr(item, field), "unknown")
        self.assertFalse(item.license_verified)
        self.assertFalse(item.reuse_permitted)

    def test_all_required_fields_and_json_round_trip(self):
        original = resource()
        payload = json.loads(json.dumps(original.to_dict()))
        self.assertEqual(LibraryResource.from_dict(payload).to_dict(), payload)
        self.assertTrue(set("name description repository_url domain resource_type programming_language runtime version commit_hash license capabilities dependencies integration_method local_path review_status security_notes".split()).issubset(payload))

    def test_unknown_license_cannot_claim_reuse(self):
        for changes in ({"license_verified": True}, {"reuse_permission": "conditional"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                resource(**changes)

    def test_named_license_needs_verification_and_evidence(self):
        self.assertFalse(resource(license="MIT").reuse_permitted)
        with self.assertRaises(ValueError):
            resource(license="MIT", reuse_permission="conditional")
        approved = resource(license="MIT", license_verified=True, license_evidence="https://example.test/LICENSE", reuse_permission="conditional")
        self.assertTrue(approved.reuse_permitted)

    def test_invalid_names_types_and_commits_are_rejected(self):
        for changes in ({"name": ""}, {"name": "../outside"}, {"resource_type": "solver-maybe"}, {"commit_hash": "latest"}, {"domain": "game-theory"}, {"review_status": "everything-is-safe"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                resource(**changes)

    def test_invalid_schema_and_unknown_fields_are_rejected(self):
        for payload in ([], None, {"name": "A", "schema_version": True}, {"name": "A", "schema_version": 2}, {"name": "A", "licence_typo": "MIT"}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                LibraryResource.from_dict(payload)

    def test_known_python_and_lean_languages_cannot_be_interchanged(self):
        for changes in ({"resource_type": "python", "programming_language": "Lean4"}, {"resource_type": "lean", "programming_language": "Python"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                resource(**changes)

    def test_metadata_snapshots_are_independent(self):
        original = resource()
        payload = original.to_dict()
        payload["domain"].append("changed")
        self.assertEqual(original.domain, ["game-theory"])

