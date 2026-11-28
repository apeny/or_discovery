"""Source closure tests use copied historical records, never new DP experiments."""

import copy
import json
from pathlib import Path
from unittest.mock import patch

from or_discovery.discovery.data import PropertyDataExtractor
from or_discovery.discovery.reports import source_reference
from or_discovery.discovery.storage import PropertyStore
from or_discovery.experiments.storage import ExperimentStore
from or_discovery.conjectures.evidence import EvidenceClosureService
from tests.helpers import FileTestCase


WORKSPACE = Path(__file__).resolve().parents[1]
ACCEPTED = WORKSPACE / "validation/milestone-4-3-implementation/cli-demo-accepted"
MONOTONICITY = "9e4f4757-0f22-4186-8107-8bfbba92c425"
SUBMODULARITY = "9cd1d300-e092-4d3a-abdb-59839cbcb839"


def copied_case(root, property_id=MONOTONICITY):
    """Copied fixture with explicit relocated-file data hashes, not a new study."""
    report = PropertyStore(ACCEPTED / "properties").load(property_id).to_dict()
    experiments_root = root / "inputs/experiments"
    (experiments_root / "records").mkdir(parents=True)
    sources = []
    for source in report["tested_experiments"]:
        path = ExperimentStore(experiments_root).path(source["experiment_id"])
        path.write_bytes(Path(source["source"]["record_path"]).read_bytes())
        sources.append(source_reference(PropertyDataExtractor().from_file(path)))
    report["tested_experiments"] = sources
    report["tested_parameter_domain"]["points"] = copy.deepcopy(sources)
    properties_root = root / "inputs/properties"
    path = properties_root / "reports" / (property_id + ".json")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    request = dict(project_id=report["metadata"]["project_id"], properties_root=str(properties_root),
                   experiments_roots=[str(experiments_root)], property_ids=[property_id],
                   approved_source_roots=[str(root.resolve())], output_root=str(root/"output"),
                   research_question="Trace the numerical inventory evidence.", project_manifest_path=None)
    return request, report, path


class EvidenceClosureSourceTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.request, self.report, self.report_path = copied_case(self.root)
        self.service = EvidenceClosureService()

    def rewrite(self):
        self.report_path.write_text(json.dumps(self.report, ensure_ascii=False, indent=2), encoding="utf-8")

    def test_complete_real_source_closure_and_full_byte_snapshots(self):
        original = self.report_path.read_bytes()
        with patch("or_discovery.experiments.engine.ExperimentEngine.run", side_effect=AssertionError("no new experiment")):
            result = self.service.collect(self.request)
        self.assertEqual(result["completeness"], "complete_for_explicit_request", result)
        self.assertEqual(result["freshness"], "current")
        self.assertEqual(self.report_path.read_bytes(), original)
        bundle = result["bundle"]
        report_ref = next(r for r in bundle["payload"]["refs"] if r["kind"] == "property_report")
        self.assertEqual(Path(report_ref["artifact"]["snapshot_path"]).read_bytes(), original)
        self.assertEqual(result["counts"]["difference_rows"], len(self.report["difference_values"]))
        self.assertFalse(bundle["payload"]["formal_verification"])

    def test_inspect_report_is_read_only_and_has_full_row_index(self):
        result = self.service.inspect_report(self.request)
        self.assertEqual(result["property_id"], MONOTONICITY)
        self.assertEqual(result["difference_row_count"], len(self.report["difference_values"]))
        self.assertFalse(Path(self.request["output_root"]).exists())

    def test_all_violations_including_twenty_first_are_cited(self):
        row = next(r for r in self.report["difference_values"] if r["status"] == "violated")
        self.report["difference_values"] = [copy.deepcopy(row) for _ in range(26)]
        self.report["counterexamples"] = []  # The cache is deliberately irrelevant.
        self.report["coverage"]["checked_stencils"] = 26
        self.report["coverage"]["decision_checked_stencils"] = 26
        self.report["coverage"]["terminal_checked_stencils"] = 0
        self.report["tested_state_count"] = len({tuple(s) for s in row["states"]})
        self.report["tested_periods"] = [row["period"]]
        self.rewrite()
        result = self.service.collect(self.request)
        self.assertEqual(result["counts"]["counterexample_refs"], 26, result)
        refs = [r for r in result["bundle"]["payload"]["refs"] if r["kind"] == "counterexample"]
        twenty_first = next(r for r in refs if r["binding"]["row_index"] == 20)
        self.assertEqual(twenty_first["locator"]["json_pointer"], "/difference_values/20")
        self.assertEqual(twenty_first["binding"]["row_sha256"], twenty_first["selected_payload_sha256"])

    def test_missing_coverage_proof_is_partial_not_complete(self):
        self.report["coverage"].pop("checked_stencils")
        self.rewrite()
        result = self.service.collect(self.request)
        self.assertEqual(result["completeness"], "partial", result)
        self.assertTrue(result["bundle"]["payload"]["omissions"])

    def test_truncated_difference_array_is_rejected_against_coverage(self):
        self.report["difference_values"] = self.report["difference_values"][:-1]
        self.rewrite()
        result = self.service.collect(self.request)
        self.assertEqual(result["completeness"], "failed", result)
        self.assertIsNone(result["bundle"])

    def test_project_mismatch_fails_without_fake_bundle(self):
        self.request["project_id"] = "11111111-1111-4111-8111-111111111111"
        result = self.service.collect(self.request)
        self.assertEqual(result["completeness"], "failed", result)
        self.assertIsNone(result["bundle"])

    def test_missing_experiment_is_failed(self):
        path = Path(self.report["tested_experiments"][0]["source"]["record_path"])
        path.unlink()  # Temporary copied fixture only.
        result = self.service.collect(self.request)
        self.assertEqual(result["completeness"], "failed", result)

    def test_changed_source_file_is_stale(self):
        path = Path(self.report["tested_experiments"][0]["source"]["record_path"])
        with path.open("ab") as out:
            out.write(b"\n")
        result = self.service.collect(self.request)
        self.assertEqual(result["freshness"], "stale", result)
        self.assertEqual(result["completeness"], "failed")

    def test_wrong_data_hash_is_rejected(self):
        self.report["tested_experiments"][0]["data_hash"] = "0"*64
        self.rewrite()
        self.assertEqual(self.service.collect(self.request)["completeness"], "failed")

    def test_wrong_model_hash_is_rejected(self):
        self.report["model_hash"] = "0"*64
        self.rewrite()
        self.assertEqual(self.service.collect(self.request)["completeness"], "failed")

    def test_same_uuid_in_unselected_store_cannot_be_used(self):
        self.request["experiments_roots"] = [str(self.root/"other-store")]
        self.assertEqual(self.service.collect(self.request)["completeness"], "failed")

    def test_unknown_field_and_invalid_record_type_are_rejected(self):
        self.report["record_type"] = "research_experiment"
        self.rewrite()
        self.assertEqual(self.service.collect(self.request)["completeness"], "failed")

    def test_revalidate_reads_every_reference_and_detects_snapshot_damage(self):
        result = self.service.collect(self.request)
        checked = self.service.revalidate(result["bundle_path"], approved_source_roots=self.request["approved_source_roots"])
        self.assertEqual(checked["freshness"], "current", checked)
        self.assertTrue(checked["valid"])
        ref = result["bundle"]["payload"]["refs"][0]
        Path(ref["artifact"]["snapshot_path"]).write_bytes(b"{}")
        checked = self.service.revalidate(result["bundle_path"], approved_source_roots=self.request["approved_source_roots"])
        self.assertFalse(checked["valid"])

    def test_revalidate_reports_actual_source_change(self):
        result = self.service.collect(self.request)
        self.report_path.write_bytes(self.report_path.read_bytes()+b"\n")
        checked = self.service.revalidate(result["bundle_path"], approved_source_roots=self.request["approved_source_roots"])
        self.assertFalse(checked["valid"])
        self.assertEqual(checked["freshness"], "stale")

    def test_revalidation_without_authorized_sources_does_not_claim_current(self):
        result = self.service.collect(self.request)
        checked = self.service.revalidate(result["bundle_path"])
        self.assertEqual(checked["freshness"], "unavailable")
        self.assertEqual(checked["original_source_checks"], "not_requested")

    def test_duplicate_requests_deduplicate_references(self):
        self.request["property_ids"] *= 2
        result = self.service.collect(self.request)
        refs = result["bundle"]["payload"]["refs"]
        self.assertEqual(len(refs), len({r["ref_id"] for r in refs}))
        self.assertEqual(len(result["bundle"]["payload"]["property_report_refs"]), 1)

    def test_output_collision_never_overwrites(self):
        self.service.collect(self.request)
        with self.assertRaises(FileExistsError):
            self.service.collect(self.request)

    def test_row_limit_does_not_silently_truncate(self):
        self.request["limits"] = {"max_report_rows": 1}
        result = self.service.collect(self.request)
        self.assertEqual(result["completeness"], "failed", result)

    def rewrite_bundle_and_receipt(self, result, bundle):
        from or_discovery.conjectures.validation import canonical_hash, file_sha256
        bundle["content_sha256"] = canonical_hash({k:v for k,v in bundle.items() if k != "content_sha256"})
        Path(result["bundle_path"]).write_text(json.dumps(bundle), encoding="utf-8")
        audit_path = Path(result["audit_path"])
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        audit["payload"]["bundle_content_sha256"] = bundle["content_sha256"]
        if result["row_index_path"]:
            audit["payload"]["row_index_file_sha256"] = file_sha256(result["row_index_path"])
        audit["content_sha256"] = canonical_hash({k:v for k,v in audit.items() if k != "content_sha256"})
        audit_path.write_text(json.dumps(audit), encoding="utf-8")

    def test_revalidate_does_not_trust_rehashed_fake_parameter_points(self):
        result = self.service.collect(self.request)
        bundle = result["bundle"]
        bundle["payload"]["parameter_domain"]["tested_points"][0]["configuration"]["capacity"] += 1
        self.rewrite_bundle_and_receipt(result, bundle)
        checked = self.service.revalidate(result["bundle_path"], approved_source_roots=self.request["approved_source_roots"])
        self.assertFalse(checked["valid"])

    def test_revalidate_detects_missing_entire_report_row_index(self):
        from or_discovery.conjectures.validation import canonical_hash
        result = self.service.collect(self.request)
        index_path = Path(result["row_index_path"])
        index = json.loads(index_path.read_text(encoding="utf-8"))
        index["payload"]["reports"] = []
        index["content_sha256"] = canonical_hash({k:v for k,v in index.items() if k != "content_sha256"})
        index_path.write_text(json.dumps(index), encoding="utf-8")
        self.rewrite_bundle_and_receipt(result, result["bundle"])
        checked = self.service.revalidate(result["bundle_path"], approved_source_roots=self.request["approved_source_roots"])
        self.assertFalse(checked["valid"])

    def test_revalidate_detects_changed_generated_scope_original(self):
        result = self.service.collect(self.request)
        scope_path = Path(result["bundle"]["payload"]["project_manifest"]["path"])
        scope_path.write_bytes(scope_path.read_bytes()+b"\n")
        checked = self.service.revalidate(result["bundle_path"], approved_source_roots=self.request["approved_source_roots"])
        self.assertFalse(checked["valid"])

    def test_parameter_domain_cannot_contradict_declared_experiments(self):
        self.report["tested_parameter_domain"]["points"][0]["model_hash"] = "0"*64
        self.rewrite()
        self.assertEqual(self.service.collect(self.request)["completeness"], "failed")

    def test_validate_checks_bundle_layout_before_any_unscoped_text_read(self):
        result = self.service.collect(self.request)
        invalid_path = self.root / "not-a-bundle-layout.json"
        invalid_path.write_text(json.dumps(result["bundle"]), encoding="utf-8")
        with patch.object(Path, "read_text", side_effect=AssertionError("No raw read before path policy")):
            checked = self.service.validate(result["bundle"], bundle_path=invalid_path,
                approved_source_roots=self.request["approved_source_roots"])
        self.assertFalse(checked["valid"])


if __name__ == "__main__":
    import unittest
    unittest.main()
