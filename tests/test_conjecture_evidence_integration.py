import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from or_discovery.conjectures.evidence import EvidenceClosureService
from or_discovery.optimization.base import canonical
from tests.helpers import FileTestCase


WORKSPACE = Path(__file__).resolve().parents[1]
PROPERTIES = WORKSPACE / "validation/milestone-4-3-implementation/cli-demo-accepted/properties"
ORIGINAL_EXPERIMENTS = WORKSPACE / "validation/milestone-4-implementation/cli-demo/numerical-runs"
PARAMETER_EXPERIMENTS = WORKSPACE / "validation/milestone-4-3-implementation/cli-demo-accepted/parameter-experiments"
PROJECT = "85720e4a-767f-4ea2-9688-a336ab0b6e75"
REPORTS = ("9e4f4757-0f22-4186-8107-8bfbba92c425", "9cd1d300-e092-4d3a-abdb-59839cbcb839")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class RealEvidenceClosureTests(FileTestCase):
    def request(self, reports=REPORTS, output="closure"):
        return {"project_id": PROJECT, "properties_root": str(PROPERTIES),
            "experiments_roots": [str(ORIGINAL_EXPERIMENTS), str(PARAMETER_EXPERIMENTS)],
            "property_ids": list(reports), "approved_source_roots": [str(PROPERTIES), str(ORIGINAL_EXPERIMENTS), str(PARAMETER_EXPERIMENTS)],
            "output_root": str(self.root / output), "research_question": "Trace actual mathematical property observations",
            "project_manifest_path": None}

    def collect(self, request):
        with patch("or_discovery.experiments.engine.ExperimentEngine.run", side_effect=AssertionError("No new experiments")), \
             patch("or_discovery.experiments.engine.ExperimentEngine.reproduce", side_effect=AssertionError("No reproduction")), \
             patch("or_discovery.llm.create_adapter", side_effect=AssertionError("No LLM")), \
             patch("or_discovery.knowledge_graph.store.GraphStore.add_bundle", side_effect=AssertionError("No KG writes")):
            result = EvidenceClosureService().collect(request)
        self.assertEqual(result["completeness"], "complete_for_explicit_request", result)
        return result

    def test_two_actual_counterexample_closures_independently_resolve_every_ref(self):
        before = {p:sha(p) for report in REPORTS for p in [PROPERTIES/"reports"/(report+".json")]}
        result = self.collect(self.request())
        bundle = json.loads(Path(result["bundle_path"]).read_text(encoding="utf-8"))
        self.assertEqual(bundle["project_id"], PROJECT)
        self.assertEqual(len(bundle["payload"]["property_report_refs"]), 2)
        self.assertFalse(bundle["payload"]["formal_verification"])
        by_ref = {ref["ref_id"]:ref for ref in bundle["payload"]["refs"]}
        violated_count = 0
        for ref in by_ref.values():
            artifact = ref["artifact"]
            self.assertEqual(sha(artifact["path"]), artifact["file_sha256"])
            self.assertEqual(Path(artifact["path"]).read_bytes(), Path(artifact["snapshot_path"]).read_bytes())
            self.assertEqual(sha(artifact["snapshot_path"]), artifact["snapshot_file_sha256"])
            selected = json.loads(Path(artifact["snapshot_path"]).read_text(encoding="utf-8-sig"))
            pointer = ref["locator"]["json_pointer"]
            for part in pointer.split("/")[1:] if pointer else []:
                part = part.replace("~1", "/").replace("~0", "~")
                selected = selected[int(part)] if isinstance(selected, list) else selected[part]
            self.assertEqual(hashlib.sha256(canonical(selected).encode("utf-8")).hexdigest(), ref["selected_payload_sha256"])
            self.assertTrue(set(ref["parent_ref_ids"]).issubset(by_ref))
            if ref["kind"] == "counterexample":
                self.assertEqual(selected["status"], "violated")
                self.assertEqual(ref["binding"]["experiment_id"], selected["experiment_id"])
                violated_count += 1
        self.assertEqual(violated_count, len(bundle["payload"]["counterexample_refs"]))
        self.assertGreater(violated_count, 0)
        self.assertTrue(all(sha(path)==expected for path,expected in before.items()))

    def test_repeat_sources_have_same_ref_ids_not_fake_new_external_ids(self):
        first = self.collect(self.request(output="first"))
        second = self.collect(self.request(output="second"))
        one = json.loads(Path(first["bundle_path"]).read_text(encoding="utf-8"))
        two = json.loads(Path(second["bundle_path"]).read_text(encoding="utf-8"))
        self.assertEqual({r["ref_id"] for r in one["payload"]["refs"]}, {r["ref_id"] for r in two["payload"]["refs"]})
        self.assertNotEqual(one["record_id"], two["record_id"])

    def test_reopened_snapshot_tampering_is_detected(self):
        result = self.collect(self.request(reports=REPORTS[:1]))
        bundle = json.loads(Path(result["bundle_path"]).read_text(encoding="utf-8"))
        snapshot = Path(bundle["payload"]["refs"][0]["artifact"]["snapshot_path"])
        # Only this test's new snapshot is changed, never the frozen source.
        snapshot.write_bytes(snapshot.read_bytes()+b" ")
        verified = EvidenceClosureService().revalidate(result["bundle_path"], approved_source_roots=self.request()["approved_source_roots"])
        self.assertNotEqual(verified["completeness"], "complete_for_explicit_request")

    def test_actual_multi_experiment_report_preserves_each_model_hash(self):
        selected = None
        for path in sorted((PROPERTIES/"reports").glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload["property_type"] == "parameter_sensitivity" and len(payload["tested_experiments"]) > 1 and payload["difference_values"]:
                selected = payload
                break
        self.assertIsNotNone(selected, "The accepted sensitivity report must really exist")
        request = self.request(reports=(selected["property_id"],), output="multi-experiment")
        result = self.collect(request)
        bundle = result["bundle"]["payload"]
        self.assertEqual(len(bundle["experiment_refs"]), len(selected["tested_experiments"]))
        self.assertEqual(set(bundle["model_hashes"]), {source["model_hash"] for source in selected["tested_experiments"]})
        self.assertEqual(result["counts"]["difference_rows"], len(selected["difference_values"]))

    def test_actual_historical_terminal_rows_are_retained(self):
        historical = WORKSPACE/"validation/milestone-4-3-implementation/cli-demo/properties"
        selected = None
        for path in sorted((historical/"reports").glob("*.json")):
            report = json.loads(path.read_text(encoding="utf-8"))
            horizons = {source["experiment_id"]:source["horizon"] for source in report["tested_experiments"]}
            if any(row["period"] == horizons[row["experiment_id"]] for row in report["difference_values"]):
                selected = report
                break
        self.assertIsNotNone(selected, "The historical terminal evidence must really exist")
        request = self.request(reports=(selected["property_id"],), output="terminal")
        request["properties_root"] = str(historical)
        request["approved_source_roots"].append(str(historical))
        result = EvidenceClosureService().collect(request)
        # Historical writer fingerprints differ from the frozen final M4.3
        # writer; retain the terminal rows without claiming verified completeness.
        self.assertEqual(result["completeness"], "partial", result)
        self.assertIsNotNone(result["bundle"])
        prop_ref = next(r for r in result["bundle"]["payload"]["refs"] if r["kind"] == "property_report")
        saved = json.loads(Path(prop_ref["artifact"]["snapshot_path"]).read_text(encoding="utf-8"))
        self.assertEqual(saved["difference_values"], selected["difference_values"])
        self.assertEqual(result["counts"]["difference_rows"], len(selected["difference_values"]))


if __name__ == "__main__":
    import unittest
    unittest.main()
