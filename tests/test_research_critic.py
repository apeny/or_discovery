from or_discovery.research_context import ResearchContextBuilder
from or_discovery.research_critic import ResearchCritic
from tests.agent_helpers import AgentFileTestCase


class ResearchCriticTests(AgentFileTestCase):
    def setUp(self):
        super().setUp()
        self.context = ResearchContextBuilder().build(self.session(), "Describe demand")
        self.source = next(s for s in self.context.sources if s.kind == "dataset")

    def evaluate(self, text):
        return ResearchCritic().evaluate(text, self.context)

    def test_explicit_assumptions_valid_evidence_and_limits_pass(self):
        critique = self.evaluate(f"Assumptions: Only the observed rows.\nEvidence: [{self.source.id}] demand mean = 15.\nUncertainty: This does not establish a universal result.")
        self.assertEqual(critique.verdict, "pass")
        self.assertFalse(critique.to_dict()["formal_verification"])

    def test_missing_assumptions_evidence_and_uncertainty_are_flagged(self):
        codes = {f.code for f in self.evaluate("The answer is 15.").findings}
        self.assertTrue({"missing-assumptions", "missing-evidence", "missing-uncertainty"}.issubset(codes))

    def test_nonexistent_citation_requires_review(self):
        critique = self.evaluate("Assumptions: finite sample.\nEvidence: [src:dataset:missing]\nUncertainty: limited data.")
        self.assertEqual(critique.verdict, "review-required")
        self.assertIn("unknown-citation", {f.code for f in critique.findings})

    def test_obvious_metric_conflict_is_detected(self):
        critique = self.evaluate(f"Assumptions: observed rows.\nEvidence: [{self.source.id}] demand mean = 999.\nUncertainty: sample limits.")
        self.assertIn("statistic-conflict", {f.code for f in critique.findings})

    def test_universal_claim_from_finite_data_requires_review(self):
        critique = self.evaluate("这些数据已经证明所有库存策略在所有需求分布下都全局最优。")
        self.assertEqual(critique.verdict, "review-required")

    def test_honest_insufficient_evidence_is_not_a_correctness_failure(self):
        critique = self.evaluate("Assumptions: None beyond the available observations.\nEvidence: Data are insufficient.\nUncertainty: We cannot prove all policies are globally optimal.")
        self.assertNotEqual(critique.verdict, "review-required")
        self.assertNotIn("overgeneralization", {f.code for f in critique.findings})

    def test_blank_section_headings_do_not_count_as_checks(self):
        codes = {f.code for f in self.evaluate("Assumptions:\nEvidence:\nUncertainty:").findings}
        self.assertIn("missing-assumptions", codes)
        self.assertIn("missing-uncertainty", codes)

    def test_malformed_source_citation_is_reported_as_invalid(self):
        critique = self.evaluate("Assumptions: observed rows.\nEvidence: [src:dataset:bad/reference]\nUncertainty: limited data.")
        self.assertIn("unknown-citation", {f.code for f in critique.findings})

    def test_not_just_does_not_negate_a_universal_claim(self):
        critique = self.evaluate("All inventory policies are globally optimal, not just these two cases.")
        self.assertIn("overgeneralization", {f.code for f in critique.findings})

    def test_unchecked_lean_source_cannot_be_claimed_as_kernel_verified(self):
        from or_discovery.agent_models import LibraryReference
        from or_discovery.libraries.models import LibraryResource
        from or_discovery.libraries.registry import LibraryRegistry
        path = self.write("Proof.lean", "theorem result : True := by trivial\n")
        registry = LibraryRegistry(self.root / "registry")
        registry.register(LibraryResource(name="Proof", resource_type="lean", programming_language="Lean4", local_path=str(path)))
        context = ResearchContextBuilder().build(self.session(libraries=[LibraryReference("Proof", "result")], registry_path=registry.directory), "Discuss result")
        source = next(s for s in context.sources if s.kind == "library")
        critique = ResearchCritic().evaluate(f"Assumptions: Lean model.\nEvidence: [{source.id}] This result is kernel-verified.\nUncertainty: finite model only.", context)
        self.assertIn("unverified-formal-claim", {f.code for f in critique.findings})

