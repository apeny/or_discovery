import json
from pathlib import Path
import sqlite3
from contextlib import closing
from uuid import uuid4

from or_discovery.knowledge_graph.models import EVIDENCE_LEVELS, NODE_TYPES, RELATION_TYPES, EvidencePolicyError, GraphEdge, GraphNode
from or_discovery.knowledge_graph.store import GraphConflict, GraphNotFound, GraphStore
from tests.graph_helpers import GraphFileTestCase


class GraphStoreTests(GraphFileTestCase):
    def test_sqlite_nodes_and_edges_survive_reopening(self):
        store = self.new_store()
        first, second = self.node(), self.node("Conjecture", title="Possible equilibrium")
        for node in (first, second):
            store.add_node(node)
        edge = self.edge(first, second)
        store.add_edge(edge)
        reopened = GraphStore(store.path)
        self.assertEqual(reopened.get_node(self.project.id, first.id).to_dict(), first.to_dict())
        self.assertEqual(reopened.list_edges(self.project.id)[0].to_dict(), edge.to_dict())
        self.assertEqual(reopened.stats(self.project.id)["nodes"], 2)

    def test_all_nine_node_and_seven_relation_types_are_supported(self):
        store = self.new_store()
        nodes = [self.node(kind) for kind in NODE_TYPES]
        for node in nodes:
            store.add_node(node)
        for relation in RELATION_TYPES:
            store.add_edge(self.edge(nodes[0], nodes[1], relation))
        self.assertEqual(len(store.list_nodes(self.project.id, limit=100)), 9)
        self.assertEqual(len(store.list_edges(self.project.id, limit=100)), 7)

    def test_evidence_categories_are_explicit_and_never_promoted(self):
        self.assertEqual(set(EVIDENCE_LEVELS), {"source_declared", "static_indexed", "experimentally_observed", "literature_reported", "human_asserted", "formally_verified"})
        store = self.new_store()
        first, second = self.node("Theorem", evidence_level="static_indexed", proof_status="not-checked"), self.node("Experiment", evidence_level="experimentally_observed")
        for node in (first, second):
            store.add_node(node)
        store.add_edge(self.edge(second, first, "supports", evidence_level="experimentally_observed"))
        self.assertEqual(store.get_node(self.project.id, first.id).evidence_level, "static_indexed")
        self.assertEqual(store.stats(self.project.id)["formally_verified"], 0)

    def test_unverified_claims_cannot_enter_formal_theorem_knowledge(self):
        for changes in ({"evidence_level": "formally_verified"}, {"proof_status": "verified"}):
            with self.subTest(changes=changes), self.assertRaises(EvidencePolicyError):
                self.node("Theorem", **changes)

    def test_metadata_cannot_override_evidence_or_claim_edges_are_proofs(self):
        for metadata in ({"evidence_level": "formally_verified"}, {"proof_status": "verified"}, {"formal_verification": True}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                self.node("Theorem", metadata=metadata)
        first, second = self.node(), self.node("Conjecture")
        for metadata in ({"relationship_is_proof": True}, {"formal_verification": True}, {"evidence_level": "formally_verified"}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                self.edge(first, second, "supports", metadata=metadata)

    def test_every_node_and_edge_requires_project_and_provenance(self):
        for changes in ({"sources": []}, {"project_id": "unknown"}, {"node_type": "Module"}, {"evidence_level": "proven"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.node(**changes)
        a, b = self.node(), self.node()
        with self.assertRaises(ValueError):
            self.edge(a, b, sources=[])

    def test_projects_are_isolated_in_every_query(self):
        store = self.new_store()
        visible = self.node()
        private = self.node(title="PRIVATE_GRAPH_MARKER", project_id=str(uuid4()))
        store.add_node(visible)
        store.add_node(private)
        self.assertEqual(len(store.list_nodes(self.project.id)), 1)
        self.assertEqual(store.search(self.project.id, keyword="PRIVATE_GRAPH_MARKER"), [])
        with self.assertRaises(GraphNotFound):
            store.get_node(self.project.id, private.id)
        with self.assertRaises(GraphNotFound):
            store.neighbors(self.project.id, private.id)
        with self.assertRaises(GraphNotFound):
            store.find_paths(self.project.id, visible.id, private.id)

    def test_cross_project_edges_are_rejected(self):
        store = self.new_store()
        a, b = self.node(), self.node(project_id=str(uuid4()))
        store.add_node(a)
        store.add_node(b)
        with self.assertRaises(ValueError):
            store.add_edge(self.edge(a, b))
        self.assertEqual(store.stats(self.project.id)["edges"], 0)

    def test_duplicate_ids_cannot_replace_existing_records(self):
        store = self.new_store()
        node = self.node()
        store.add_node(node)
        with self.assertRaises(GraphConflict):
            store.add_node(self.node(id=node.id, title="replacement"))
        self.assertEqual(store.get_node(self.project.id, node.id).title, node.title)

    def test_type_domain_and_literal_keyword_filters(self):
        store = self.new_store()
        store.add_node(self.node("Theorem", title="Nash equilibrium", evidence_level="static_indexed", proof_status="not-checked"))
        store.add_node(self.node("Algorithm", title="inventory_policy", domain=["inventory-management"]))
        self.assertEqual(len(store.search(self.project.id, node_type="Theorem", domain="GAME-THEORY", keyword="Nash")), 1)
        self.assertEqual(len(store.search(self.project.id, domain="inventory-management")), 1)
        self.assertEqual(store.search(self.project.id, keyword="% OR 1=1 --"), [])

    def test_neighbors_are_bounded_and_keep_relation_provenance(self):
        store = self.new_store()
        root = self.node()
        store.add_node(root)
        for index in range(5):
            target = self.node(title=f"neighbor {index}")
            store.add_node(target)
            store.add_edge(self.edge(root, target))
        result = store.neighbors(self.project.id, root.id, limit=2)
        self.assertEqual(len(result["edges"]), 2)
        self.assertTrue(result["truncated"])
        self.assertTrue(result["edges"][0].sources)

    def test_theorem_definitions_algorithm_papers_and_question_conjectures(self):
        store = self.new_store()
        theorem, definition, algorithm, paper, question, conjecture = [self.node(kind) for kind in ("Theorem", "Definition", "Algorithm", "Paper", "ResearchQuestion", "Conjecture")]
        for node in (theorem, definition, algorithm, paper, question, conjecture):
            store.add_node(node)
        for edge in (self.edge(theorem, definition, "references"), self.edge(algorithm, paper, "cites"), self.edge(question, conjecture)):
            store.add_edge(edge)
        self.assertEqual(store.definitions_for_theorem(self.project.id, theorem.id)[0].id, definition.id)
        self.assertEqual(store.papers_for_algorithm(self.project.id, algorithm.id)[0].id, paper.id)
        self.assertEqual(store.conjectures_for_question(self.project.id, question.id)[0].id, conjecture.id)

    def test_paths_respect_depth_direction_and_cycles(self):
        store = self.new_store()
        a, b, c = self.node(), self.node(), self.node()
        for node in (a, b, c):
            store.add_node(node)
        for edge in (self.edge(a, b), self.edge(b, c), self.edge(c, a)):
            store.add_edge(edge)
        result = store.find_paths(self.project.id, a.id, c.id, max_depth=2, direction="out", limit=1)
        self.assertEqual(result["paths"][0]["node_ids"], [a.id, b.id, c.id])
        self.assertEqual(store.find_paths(self.project.id, a.id, c.id, max_depth=1, direction="out")["paths"], [])

    def test_query_limits_are_enforced_before_access(self):
        store = self.new_store()
        for limit in (0, 101, True):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                store.list_nodes(self.project.id, limit=limit)
        for depth in (-1, 7, True):
            with self.subTest(depth=depth), self.assertRaises(ValueError):
                store.find_paths(self.project.id, str(uuid4()), str(uuid4()), max_depth=depth)

    def test_database_creation_refuses_existing_file(self):
        path = self.root / "existing.sqlite3"
        path.write_bytes(b"DO_NOT_OVERWRITE")
        with self.assertRaises(FileExistsError):
            GraphStore(path).initialize()
        self.assertEqual(path.read_bytes(), b"DO_NOT_OVERWRITE")

    def test_read_operations_never_create_database(self):
        path = self.root / "missing.sqlite3"
        with self.assertRaises(GraphNotFound):
            GraphStore(path).stats(self.project.id)
        self.assertFalse(path.exists())

    def test_database_refuses_other_sqlite_schema(self):
        path = self.root / "other.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("CREATE TABLE unrelated (id INTEGER)")
            connection.commit()
        with self.assertRaises(ValueError):
            GraphStore(path).stats(self.project.id)

    def test_rows_are_append_only_even_through_sql(self):
        store = self.new_store()
        node = self.node()
        store.add_node(node)
        with closing(sqlite3.connect(store.path)) as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE nodes SET title='replaced' WHERE id=?", (node.id,))
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM nodes WHERE id=?", (node.id,))

    def test_model_roundtrip_keeps_unknowns_and_json_finite(self):
        node = self.node("Theorem", evidence_level="source_declared")
        self.assertEqual(GraphNode.from_dict(node.to_dict()).to_dict(), node.to_dict())
        self.assertEqual(node.sources[0].license, "unknown")
        with self.assertRaises(ValueError):
            self.node(metadata={"metric": float("nan")})
