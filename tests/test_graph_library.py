from dataclasses import replace
import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from or_discovery.knowledge_graph.library_import import LibraryGraphImporter
from or_discovery.knowledge_graph.store import GraphNotFound
from or_discovery.libraries.adapters import get_adapter
from or_discovery.libraries.registry import LibraryRegistry
from or_discovery.models import ResearchProject
from or_discovery.storage import write_json_new
from tests.graph_helpers import GraphFileTestCase


class GraphLibraryTests(GraphFileTestCase):
    def setup_import(self):
        store, registry = self.new_store(), self.lean_registry()
        importer = LibraryGraphImporter(store, registry)
        return store, registry, importer

    def test_lean_import_has_all_real_declaration_fields(self):
        store, registry, importer = self.setup_import()
        result = importer.import_library(self.project, "Mini")
        self.assertEqual(result["declarations"], 2)
        theorem = store.search(self.project.id, node_type="Theorem")[0]
        expected = get_adapter(registry.get("Mini")).index()[-1]
        for field in ("library_id", "declaration_name", "module_name", "source_file", "line_range", "repository_url", "commit_hash", "license", "proof_status", "evidence_level", "source_hash"):
            self.assertIn(field, theorem.metadata)
        self.assertEqual(theorem.metadata["declaration_name"], expected.name)
        self.assertEqual(theorem.metadata["source_file"], expected.path)
        self.assertEqual(theorem.metadata["line_range"], [expected.line_start, expected.line_end])
        self.assertEqual(theorem.metadata["source_hash"], expected.source_sha256)
        self.assertEqual(theorem.proof_status, "not-checked")
        self.assertEqual(theorem.evidence_level, "static_indexed")

    def test_contains_imports_and_lexical_definition_references(self):
        store, _, importer = self.setup_import()
        importer.import_library(self.project, "Mini")
        self.assertTrue(store.list_edges(self.project.id, relation="contains"))
        self.assertTrue(store.list_edges(self.project.id, relation="imports"))
        theorem = store.search(self.project.id, node_type="Theorem")[0]
        definition = store.definitions_for_theorem(self.project.id, theorem.id)[0]
        self.assertEqual(definition.title, "Mini.feasible")
        references = store.list_edges(self.project.id, relation="references")
        self.assertTrue(all(edge.metadata["resolution"] == "lexical-candidate; not Lean elaboration" for edge in references))

    def test_unknown_license_stays_unknown_and_does_not_grant_reuse(self):
        store, _, importer = self.setup_import()
        result = importer.import_library(self.project, "Mini")
        snapshot = store.get_snapshot(self.project.id, result["snapshot_id"])
        self.assertEqual(snapshot["resource"]["license"], "unknown")
        self.assertEqual(snapshot["resource"]["reuse_permission"], "unknown")
        self.assertTrue(all(node.sources[0].license == "unknown" for node in store.list_nodes(self.project.id, limit=100)))

    def test_repeat_import_is_idempotent_and_preserves_snapshot(self):
        store, _, importer = self.setup_import()
        first = importer.import_library(self.project, "Mini")
        snapshot_before = store.get_snapshot(self.project.id, first["snapshot_id"])
        count = store.stats(self.project.id)
        second = importer.import_library(self.project, "Mini")
        self.assertTrue(second["already_present"])
        self.assertEqual(second["snapshot_id"], first["snapshot_id"])
        self.assertEqual(store.stats(self.project.id), count)
        self.assertEqual(store.get_snapshot(self.project.id, first["snapshot_id"]), snapshot_before)

    def test_snapshot_detects_changed_missing_and_registry_metadata(self):
        store, registry, importer = self.setup_import()
        result = importer.import_library(self.project, "Mini")
        self.assertEqual(importer.check_snapshot(self.project.id, result["snapshot_id"])["status"], "current")
        self.write("lean/Mini/Basic.lean", "def changed : Nat := 3\n")
        (self.root / "lean/Mini/Results.lean").unlink()
        state = importer.check_snapshot(self.project.id, result["snapshot_id"])
        self.assertEqual(state["status"], "stale")
        reasons = {entry["reason"] for entry in state["changes"]}
        self.assertIn("source-hash-changed", reasons)
        self.assertIn("source-missing", reasons)
        next_registry = LibraryRegistry(self.root / "next-registry")
        next_registry.register(replace(registry.get("Mini"), version="next", commit_hash="b" * 40))
        state = LibraryGraphImporter(store, next_registry).check_snapshot(self.project.id, result["snapshot_id"])
        self.assertTrue(any(entry["reason"] == "registry-metadata-changed" for entry in state["changes"]))

    def test_new_version_is_appended_without_replacing_old_nodes(self):
        store, registry, importer = self.setup_import()
        first = importer.import_library(self.project, "Mini")
        old = store.get_snapshot(self.project.id, first["snapshot_id"])
        next_registry = LibraryRegistry(self.root / "new-registry")
        next_registry.register(replace(registry.get("Mini"), version="next", commit_hash="b" * 40))
        second = LibraryGraphImporter(store, next_registry).import_library(self.project, "Mini")
        self.assertNotEqual(first["snapshot_id"], second["snapshot_id"])
        self.assertEqual(store.get_snapshot(self.project.id, first["snapshot_id"]), old)
        self.assertEqual(store.stats(self.project.id)["snapshots"], 2)

    def test_newly_resolved_local_import_marks_snapshot_stale(self):
        store, _, importer = self.setup_import()
        self.write("lean/Mini.lean", "import Mini.Results\nimport Pending.More\n")
        imported = importer.import_library(self.project, "Mini")
        self.write("lean/Pending/More.lean", "def new_local_declaration : Nat := 1\n")
        state = importer.check_snapshot(self.project.id, imported["snapshot_id"])
        self.assertEqual(state["status"], "stale")
        self.assertTrue(any(change["reason"] == "source-set-changed" for change in state["changes"]))

    def test_project_library_associations_do_not_cross_projects(self):
        store, _, importer = self.setup_import()
        first = importer.import_library(self.project, "Mini")
        other = ResearchProject("other")
        second = importer.import_library(other, "Mini")
        self.assertNotEqual(first["library_node_id"], second["library_node_id"])
        with self.assertRaises(GraphNotFound):
            store.get_snapshot(self.project.id, second["snapshot_id"])

    def test_saved_export_is_validated_against_real_index(self):
        store, registry, importer = self.setup_import()
        payload = {"schema_version": 1, "resource": registry.get("Mini").to_dict(), "items": [item.to_dict() for item in get_adapter(registry.get("Mini")).index()]}
        path = write_json_new(self.root / "index.json", payload)
        result = importer.import_library(self.project, "Mini", index_file=path)
        self.assertEqual(result["declarations"], 2)
        self.assertEqual(importer.check_snapshot(self.project.id, result["snapshot_id"])["status"], "current")

    def test_tampered_export_cannot_invent_verification_or_statements(self):
        store, registry, importer = self.setup_import()
        payload = {"schema_version": 1, "resource": registry.get("Mini").to_dict(), "items": [item.to_dict() for item in get_adapter(registry.get("Mini")).index()]}
        payload["items"][0]["proof_status"] = "verified"
        path = write_json_new(self.root / "tampered.json", payload)
        with self.assertRaises(ValueError):
            importer.import_library(self.project, "Mini", index_file=path)
        self.assertEqual(store.stats(self.project.id)["nodes"], 0)
        self.assertEqual(store.stats(self.project.id)["snapshots"], 0)

    def test_placeholder_keeps_source_declaration_status(self):
        store, _, importer = self.setup_import()
        self.write("lean/Mini/Results.lean", "import Mini.Basic\ntheorem unfinished : True := by sorry\n")
        importer.import_library(self.project, "Mini")
        theorem = store.search(self.project.id, node_type="Theorem")[0]
        self.assertEqual(theorem.proof_status, "contains-placeholder")
        self.assertEqual(theorem.metadata["knowledge_status"], "unverified-source-declaration")

    def test_import_is_transactional_if_an_edge_cannot_be_inserted(self):
        store, _, importer = self.setup_import()
        original = store.add_bundle

        def invalid_bundle(nodes, edges, **kwargs):
            invalid = self.edge(nodes[0], self.node())  # Valid UUID, absent endpoint.
            return original(nodes, [*edges, invalid], **kwargs)

        with patch.object(store, "add_bundle", side_effect=invalid_bundle):
            with self.assertRaises(ValueError):
                importer.import_library(self.project, "Mini")
        self.assertEqual(store.stats(self.project.id)["nodes"], 0)

    def test_real_econcslib_imports_all_2175_declarations_without_execution(self):
        store = self.new_store()
        registry = LibraryRegistry(Path(__file__).resolve().parents[1] / ".or-discovery/library-registry")
        with patch("or_discovery.libraries.adapters.lean_adapter.LeanAdapter.execute") as execute:
            result = LibraryGraphImporter(store, registry).import_library(self.project, "EconCSLib", index_file=Path(__file__).resolve().parents[1] / "validation/library-hub/econcslib-index.json")
        execute.assert_not_called()
        self.assertEqual(result["declarations"], 2175)
        self.assertEqual(store.stats(self.project.id)["node_types"]["Theorem"], 1263)
        self.assertEqual(store.stats(self.project.id)["formally_verified"], 0)
