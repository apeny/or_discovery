from uuid import uuid4

from or_discovery.agent_models import fingerprint
from or_discovery.knowledge_graph.library_import import LibraryGraphImporter
from or_discovery.knowledge_graph.retrieval import GraphRetriever, RetrievalConfig, analyze_topics
from tests.graph_helpers import GraphFileTestCase


class GraphRetrievalTests(GraphFileTestCase):
    def test_topics_are_deterministic_and_bounded(self):
        topics = analyze_topics("请研究博弈论中的 Nash equilibrium，以及相关定义和论文。")
        self.assertIn("nash", topics["keywords"])
        self.assertIn("game-theory", topics["domains"])
        self.assertLessEqual(len(topics["keywords"]), 6)

    def test_search_expands_related_definitions_papers_and_algorithms(self):
        store = self.new_store()
        theorem = self.node("Theorem", title="Nash existence", evidence_level="static_indexed", proof_status="not-checked")
        definition = self.node("Definition", title="Feasible strategies")
        algorithm = self.node("Algorithm", title="Nash solver")
        paper = self.node("Paper", title="Equilibrium source paper", evidence_level="literature_reported")
        for node in (theorem, definition, algorithm, paper):
            store.add_node(node)
        store.add_edge(self.edge(theorem, definition, "references"))
        store.add_edge(self.edge(algorithm, paper, "cites"))
        result = GraphRetriever(store, RetrievalConfig(max_nodes=8)).retrieve(self.project.id, "Nash")
        self.assertTrue({theorem.id, definition.id, algorithm.id, paper.id}.issubset({n.id for n in result["nodes"]}))
        self.assertTrue(result["edges"])

    def test_retrieval_respects_node_edge_depth_and_project_limits(self):
        store = self.new_store()
        parent = self.node(title="Nash root")
        store.add_node(parent)
        for index in range(10):
            child = self.node("Definition", title=f"definition {index}")
            store.add_node(child)
            store.add_edge(self.edge(parent, child, "references"))
        private = self.node(title="Nash PRIVATE", project_id=str(uuid4()))
        store.add_node(private)
        result = GraphRetriever(store, RetrievalConfig(max_nodes=3, max_edges=2, max_depth=1)).retrieve(self.project.id, "Nash")
        self.assertLessEqual(len(result["nodes"]), 3)
        self.assertLessEqual(len(result["edges"]), 2)
        self.assertNotIn(private.id, {n.id for n in result["nodes"]})
        result = GraphRetriever(store, RetrievalConfig(max_depth=0)).retrieve(self.project.id, "Nash")
        self.assertEqual(result["edges"], [])

    def test_stale_library_nodes_are_excluded_and_explained(self):
        store, registry = self.new_store(), self.lean_registry()
        LibraryGraphImporter(store, registry).import_library(self.project, "Mini")
        self.write("lean/Mini/Basic.lean", "def changed := 1\n")
        result = GraphRetriever(store).retrieve(self.project.id, "feasible")
        self.assertEqual(result["nodes"], [])
        self.assertTrue(any(entry["reason"] == "stale-library-snapshot" for entry in result["skipped"]))

    def test_disabled_graph_never_accesses_database(self):
        store = self.new_store()
        from unittest.mock import patch
        with patch.object(store, "search", side_effect=AssertionError("must not query")):
            result = GraphRetriever(store, RetrievalConfig(enabled=False)).retrieve(self.project.id, "Nash")
        self.assertEqual(result["status"], "disabled")

    def test_retrieval_is_read_only_and_reports_no_match(self):
        store = self.new_store()
        store.add_node(self.node())
        before = fingerprint(store.path)
        result = GraphRetriever(store).retrieve(self.project.id, "unrelated_xyz")
        self.assertEqual(result["status"], "no-matches")
        self.assertEqual(fingerprint(store.path), before)

    def test_config_rejects_unbounded_queries(self):
        for changes in ({"max_nodes": 0}, {"max_nodes": 31}, {"max_depth": 3}, {"max_edges": 61}, {"enabled": 1}, {"snapshot_ids": ("invalid",)}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                RetrievalConfig(**changes)

    def test_large_theorem_pool_does_not_hide_matching_papers_and_algorithms(self):
        store = self.new_store()
        for index in range(10):
            store.add_node(self.node("Theorem", title=f"A Nash result {index}"))
        paper = self.node("Paper", title="Z Nash paper")
        algorithm = self.node("Algorithm", title="Z Nash algorithm")
        store.add_node(paper)
        store.add_node(algorithm)
        result = GraphRetriever(store).retrieve(self.project.id, "Nash")
        self.assertTrue({paper.id, algorithm.id}.issubset({node.id for node in result["nodes"]}))
