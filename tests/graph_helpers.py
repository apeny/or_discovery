from or_discovery.knowledge_graph.models import GraphEdge, GraphNode, Provenance
from or_discovery.knowledge_graph.store import GraphStore
from or_discovery.libraries.registry import LibraryRegistry
from tests.agent_helpers import AgentFileTestCase
from tests.library_helpers import resource


class GraphFileTestCase(AgentFileTestCase):
    def new_store(self):
        store = GraphStore(self.root / "graph.sqlite3")
        store.initialize()
        return store

    def node(self, kind="ResearchQuestion", **changes):
        values = dict(project_id=self.project.id, node_type=kind, title="Nash research question",
                      evidence_level="human_asserted", domain=["game-theory"],
                      sources=[Provenance(source_id="test:manual", locator="explicit validation fixture")])
        values.update(changes)
        return GraphNode(**values)

    def edge(self, first, second, relation="related_to", **changes):
        values = dict(project_id=self.project.id, source_id=first.id, target_id=second.id,
                      relation=relation, evidence_level="human_asserted",
                      sources=[Provenance(source_id="test:relation", locator="explicit validation fixture")])
        values.update(changes)
        return GraphEdge(**values)

    def lean_registry(self):
        self.write("lean/Mini.lean", "import Mini.Results\n")
        self.write("lean/Mini/Basic.lean", "namespace Mini\ndef feasible (n : Nat) : Prop := n >= 0\nend Mini\n")
        self.write("lean/Mini/Results.lean", "import Mini.Basic\nnamespace Mini\ntheorem feasible_zero : feasible 0 := by decide\nend Mini\n")
        registry = LibraryRegistry(self.root / "registry")
        registry.register(resource("Mini", local_path=str(self.root / "lean"), commit_hash="a" * 40))
        return registry
