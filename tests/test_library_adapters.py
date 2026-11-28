import math
from types import SimpleNamespace
from unittest.mock import patch

from or_discovery.libraries.adapters import get_adapter
from or_discovery.libraries.adapters.base import ResourceAdapter, UnsupportedCapability
from or_discovery.libraries.adapters.lean_adapter import LeanAdapter
from or_discovery.libraries.adapters.paper_adapter import PaperAdapter
from or_discovery.libraries.adapters.python_adapter import PythonAdapter
from tests.helpers import FileTestCase
from tests.library_helpers import resource


class LibraryAdapterTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.write("Demo.lean", 'import Mathlib\nnamespace Games\nvariable (n : Nat)\ndef payoff : Nat := n\n@[simp] theorem payoff_ok : payoff n = n := by rfl\nend Games\n')
        self.write("algorithm.py", 'raise RuntimeError("MUST NEVER BE IMPORTED")\n\ndef solve(x):\n    return x + 1\n')
        self.write("paper.md", '# Matching\n\nGale-Shapley matching is discussed here.\n')

    def item(self, **changes):
        return resource(local_path=str(self.root), **changes)

    def test_all_adapters_share_the_interface_and_default_to_no_execution(self):
        for item in (self.item(), self.item(resource_type="python", programming_language="Python"), self.item(resource_type="paper", programming_language="unknown")):
            adapter = get_adapter(item)
            self.assertIsInstance(adapter, ResourceAdapter)
            self.assertFalse(adapter.capabilities.can_execute)
            self.assertFalse(adapter.capabilities.can_verify)
            with self.assertRaises(UnsupportedCapability):
                adapter.execute("anything")

    def test_lean_declarations_retain_namespace_context_and_provenance(self):
        adapter = LeanAdapter(self.item())
        items = adapter.index()
        theorem = next(item for item in items if item.kind == "theorem")
        self.assertEqual(theorem.name, "Games.payoff_ok")
        self.assertEqual(theorem.path, "Demo.lean")
        self.assertEqual(theorem.line_start, 5)
        self.assertEqual(theorem.proof_status, "not-checked")
        self.assertIn("variable (n : Nat)", "\n".join(theorem.context["scope_declarations"]))
        self.assertIn("Mathlib", theorem.context["imports"])
        self.assertTrue(adapter.search("payoff_ok"))
        self.assertIn("source_sha256", theorem.to_dict())

    def test_nested_comments_and_strings_cannot_invent_declarations(self):
        self.write("Tricky.lean", '/- theorem fake : False := by sorry /- nested -/ -/\ndef message := "theorem hidden : False"\n-- axiom bad : False\ntheorem real : True := by trivial\n')
        items = LeanAdapter(self.item()).index()
        names = {item.name for item in items}
        self.assertIn("real", names)
        self.assertNotIn("fake", names)
        self.assertNotIn("hidden", names)
        self.assertNotIn("bad", names)
        self.assertEqual(next(item for item in items if item.name == "real").proof_status, "not-checked")

    def test_scope_end_does_not_leak_namespace_or_variables(self):
        self.write("Scopes.lean", 'namespace A\nsection S\nvariable (x : Nat)\ntheorem inside : x = x := by rfl\nend S\nend A\ntheorem outside : True := by trivial\n')
        items = LeanAdapter(self.item()).index()
        outside = next(item for item in items if item.name == "outside")
        self.assertNotIn("variable (x : Nat)", outside.context["scope_declarations"])
        self.assertTrue(any(item.name == "A.inside" for item in items))

    def test_placeholder_and_axiom_are_not_marked_as_verified(self):
        self.write("Unfinished.lean", 'axiom assumption : False\ntheorem pending : True := by sorry\n')
        items = LeanAdapter(self.item()).index()
        self.assertEqual(next(i for i in items if i.name == "assumption").proof_status, "axiom")
        self.assertEqual(next(i for i in items if i.name == "pending").proof_status, "contains-placeholder")

    def test_named_argument_assignment_does_not_truncate_theorem_signature(self):
        self.write("Named.lean", "theorem somewhere : Pred (M := foo) := by trivial\ntheorem «where» : True := by trivial\n")
        items = LeanAdapter(self.item()).index()
        item = next(i for i in items if i.name == "somewhere")
        self.assertIn("(M := foo)", item.signature)
        self.assertNotIn("by trivial", item.signature)
        self.assertIn("«where» : True", next(i for i in items if i.name == "«where»").signature)

    def test_single_command_context_does_not_leak_to_later_theorems(self):
        self.write("Local.lean", "variable (n : Nat) in\ntheorem local_fact : n = n := by rfl\ntheorem later : True := by trivial\n")
        items = LeanAdapter(self.item()).index()
        local = next(i for i in items if i.name == "local_fact")
        later = next(i for i in items if i.name == "later")
        self.assertIn("variable (n : Nat) in", local.context["scope_declarations"])
        self.assertNotIn("variable (n : Nat) in", later.context["scope_declarations"])

    def test_stable_root_imports_exclude_experimental_and_example_modules(self):
        self.write("Example.lean", 'import Core\n')
        self.write("Core.lean", 'theorem stable_fact : True := by trivial\n')
        self.write("OpenProblem/Problem.lean", 'theorem unresolved : True := by sorry\n')
        adapter = LeanAdapter(self.item())
        self.assertEqual([i.name for i in adapter.index()], ["stable_fact"])
        experimental = LeanAdapter(self.item(), include_experimental=True)
        self.assertTrue(any(i.name == "unresolved" and i.proof_status == "contains-placeholder" for i in experimental.index()))

    def test_python_is_ast_only_until_host_supplies_approved_callables(self):
        item = self.item(resource_type="python", programming_language="Python")
        adapter = PythonAdapter(item)
        self.assertTrue(any(i.name.endswith("solve") for i in adapter.index()))
        with self.assertRaises(UnsupportedCapability):
            adapter.execute("solve", 1)
        trusted = PythonAdapter(self.item(resource_type="python", programming_language="Python", review_status="execution-approved"), trusted_callables={"sqrt": math.sqrt})
        self.assertTrue(trusted.capabilities.can_execute)
        self.assertEqual(trusted.execute("sqrt", 9), 3)
        with self.assertRaises(UnsupportedCapability):
            trusted.execute("unlisted", 1)

    def test_execution_review_alone_does_not_enable_loading_python(self):
        adapter = PythonAdapter(self.item(resource_type="python", programming_language="Python", review_status="execution-approved"))
        self.assertFalse(adapter.capabilities.can_execute)
        with self.assertRaises(UnsupportedCapability):
            adapter.execute("solve", 1)

    def test_wrong_adapter_type_is_rejected(self):
        for adapter in (PythonAdapter, PaperAdapter):
            with self.assertRaises(UnsupportedCapability):
                adapter(self.item())

    def test_paper_retrieval_reads_text_without_importing_code(self):
        adapter = PaperAdapter(self.item(resource_type="paper", programming_language="unknown"))
        self.assertTrue(adapter.search("matching"))
        self.assertTrue(all(i.kind == "document" and i.path.endswith(".md") for i in adapter.index()))

    def test_types_share_no_source_execution_or_file_extensions(self):
        lean = LeanAdapter(self.item())
        python = PythonAdapter(self.item(resource_type="python", programming_language="Python"))
        paper = PaperAdapter(self.item(resource_type="paper", programming_language="unknown"))
        for adapter, suffix in ((lean, ".lean"), (python, ".py"), (paper, ".md")):
            self.assertTrue(all(i.path.endswith(suffix) for i in adapter.index()))
        with self.assertRaises(UnsupportedCapability):
            lean.read_source("algorithm.py")

    def test_source_path_traversal_and_unknown_location_are_rejected(self):
        adapter = LeanAdapter(self.item())
        for path in ("../outside.lean", str(self.root / "Demo.lean")):
            with self.assertRaises(ValueError):
                adapter.read_source(path)
        with self.assertRaises(ValueError):
            LeanAdapter(resource()).index()

    def test_non_python_algorithm_source_is_read_only(self):
        self.write("algorithm.cpp", "int solve(int x) { return x; }\n")
        adapter = get_adapter(self.item(resource_type="algorithm-code", programming_language="C++"))
        self.assertFalse(adapter.capabilities.can_execute)
        self.assertTrue(any(i.path == "algorithm.cpp" for i in adapter.index()))

    def test_empty_queries_and_invalid_limits_are_rejected(self):
        adapter = LeanAdapter(self.item())
        for query, limit in ((" ", 10), ("payoff", 0), ("payoff", 101)):
            with self.assertRaises(ValueError):
                adapter.search(query, limit=limit)

    def test_invalid_python_and_pdf_sources_have_clean_parser_errors(self):
        self.write("invalid.py", "def broken(:\n")
        python = PythonAdapter(self.item(resource_type="python", programming_language="Python"))
        with self.assertRaises(ValueError):
            python.index()
        self.write("invalid.pdf", "invalid PDF content")
        def failing_reader(source):
            raise RuntimeError("parser internals must not escape")
        paper = PaperAdapter(self.item(resource_type="paper", programming_language="unknown"))
        with patch.dict("sys.modules", {"pypdf": SimpleNamespace(PdfReader=failing_reader)}):
            with self.assertRaises(ValueError):
                paper.read_source("invalid.pdf")

