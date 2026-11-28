"""Strict Phase 1A contract fixtures; not production experiment claims."""

import copy
import unittest
from pathlib import Path

from or_discovery.conjectures.contracts import ArtifactRef, EvidenceBundle, EvidenceRef, Locator, Omission, SourceObservation
from or_discovery.conjectures.validation import canonical_hash, make_record, make_ref_id

PROJECT = "85720e4a-767f-4ea2-9688-a336ab0b6e75"
EXPERIMENT = "00000000-0000-4000-8000-000000000001"
PROPERTY = "00000000-0000-4000-8000-000000000002"
HASH = "0" * 64


def minimal_bundle():
    """Schema-only synthetic fixture; no filesystem/provenance assertion."""
    def artifact(name):
        return {"path": str((Path.cwd()/"unit-fixture"/name).resolve()), "file_sha256": HASH,
                "snapshot_path": str((Path.cwd()/"unit-snapshot"/name).resolve()), "snapshot_file_sha256": HASH,
                "media_type": "application/json", "hash_kind": "file_bytes"}
    locator = {"json_pointer": "", "line_start": None, "line_end": None, "page_start": None, "page_end": None, "description": "whole synthetic fixture"}
    unknown = {"knowledge": "unknown", "reason": "not supplied by synthetic fixture"}
    def ref(kind, identifier, binding, parents):
        return {"ref_id": make_ref_id(PROJECT, kind, identifier, HASH, locator), "kind": kind, "project_id": PROJECT,
                "artifact": artifact(kind+".json"), "locator": copy.deepcopy(locator), "selected_payload_sha256": HASH,
                "evidence_level": "experimentally_observed", "proof_status": "not-applicable",
                "license": copy.deepcopy(unknown), "repository_url": copy.deepcopy(unknown), "commit_hash": copy.deepcopy(unknown),
                "parent_ref_ids": parents, "binding": binding}
    experiment = ref("experiment", EXPERIMENT, {"kind": "experiment", "experiment_id": EXPERIMENT,
        "source_schema_version": 1, "model_id": "fixture-model", "model_version": "1.0.0", "model_hash": HASH, "result_hash": HASH}, [])
    report = ref("property_report", PROPERTY, {"kind": "property_report", "property_id": PROPERTY,
        "source_schema_version": 1, "model_hashes": [HASH]}, [experiment["ref_id"]])
    payload = {"bundle_id": "00000000-0000-4000-8000-000000000003", "parent_bundle_ref": None, "collection_purpose": "generation",
        "research_question": {"question_id": "00000000-0000-4000-8000-000000000004", "text": "Inspect the synthetic evidence fixture", "origin": "user", "session_id": None, "turn_id": None},
        "project_manifest": artifact("project.json"), "experiment_refs": [experiment["ref_id"]], "property_report_refs": [report["ref_id"]],
        "counterexample_refs": [], "knowledge_graph_refs": [], "confirmed_material_refs": [], "refs": [experiment, report], "model_hashes": [HASH],
        "parameter_domain": {"tested_points": [{"experiment_ref_id": experiment["ref_id"], "model_hash": HASH, "configuration": {"fixture": True}}],
            "proposed_domain": None, "domain_kind": "finite_tested_points", "varying_axes": [],
            "compatibility": {"status": "compatible", "groups": [{"group_id": "fixture-conditions", "experiment_ref_ids": [experiment["ref_id"]], "fixed_condition_hash": HASH, "varying_axes": []}], "reason": "single explicit fixture"},
            "extrapolation": {"proposed": False, "reason": None, "verified": False}},
        "assumption_records": [], "collection_request_hash": HASH, "collector_version": "1.0.0", "collector_source_hash": HASH,
        "selection_policy": {"policy_id": "source-closure-v1", "include_contradictions": True, "default_period_scope": "decision_periods_only"},
        "source_manifest": [{"ref_id": item["ref_id"], "original_location": item["artifact"]["path"], "source_identity": "collection_baseline:synthetic-unit-fixture",
            "hash_kind": "file_bytes", "observed_at": "2026-11-27T00:00:00+00:00", "expected_sha256": HASH, "observed_sha256": HASH, "snapshot_sha256": HASH, "status": "current"} for item in (experiment, report)],
        "omissions": [], "completeness": "complete_for_explicit_request", "freshness": "current", "evidence_level": "experimentally_observed", "formal_verification": False}
    return make_record("evidence_bundle", PROJECT, payload, record_id=payload["bundle_id"])


def rehash(record):
    record["content_sha256"] = canonical_hash({key: value for key, value in record.items() if key != "content_sha256"})
    return record


class EvidenceContractTests(unittest.TestCase):
    def test_direct_constructor_cannot_bypass_strict_contract(self):
        for contract in (ArtifactRef, Locator, EvidenceRef, SourceObservation, Omission, EvidenceBundle):
            with self.subTest(contract=contract.__name__):
                with self.assertRaises(ValueError): contract('{"unexpected":true}')

    def test_bundle_round_trip_and_immutable_detached_payload(self):
        raw = minimal_bundle()
        bundle = EvidenceBundle.from_dict(raw)
        self.assertEqual(bundle.to_dict(), raw)
        self.assertEqual(bundle.record_id, raw["record_id"])
        self.assertEqual(bundle.project_id, PROJECT)
        detached = bundle.payload
        detached["formal_verification"] = True
        raw["payload"]["formal_verification"] = True
        self.assertFalse(bundle.payload["formal_verification"])

    def test_all_small_contracts_round_trip(self):
        raw = minimal_bundle()["payload"]
        for contract, item in ((ArtifactRef, raw["project_manifest"]), (EvidenceRef, raw["refs"][0]),
                               (Locator, raw["refs"][0]["locator"]), (SourceObservation, raw["source_manifest"][0])):
            with self.subTest(contract=contract.__name__):
                self.assertEqual(contract.from_dict(item).to_dict(), item)

    def test_envelope_rejects_wrong_version_fields_and_hash(self):
        for field, value in (("schema_version", True), ("schema_version", 2), ("record_type", "optimization_experiment"),
                             ("record_id", "not-a-uuid"), ("project_id", "unknown"), ("content_sha256", "a"*64),
                             ("created_at", "2026-11-27T10:00:00")):
            with self.subTest(field=field, value=value):
                raw = minimal_bundle(); raw[field] = value
                with self.assertRaises(ValueError): EvidenceBundle.from_dict(raw)
        for mutate in (lambda raw: raw.update(extra=0), lambda raw: raw.pop("created_at")):
            raw = minimal_bundle(); mutate(raw)
            with self.assertRaises(ValueError): EvidenceBundle.from_dict(raw)

    def test_nested_extra_missing_and_wrong_values_are_rejected(self):
        mutations = [lambda p: p.update(extra=True), lambda p: p.pop("source_manifest"),
                     lambda p: p.update(formal_verification=True), lambda p: p.update(evidence_level="formally_verified"),
                     lambda p: p.update(collection_purpose="counterexample_result"),
                     lambda p: p["research_question"].update(origin="research_session"),
                     lambda p: p["selection_policy"].update(include_contradictions=False),
                     lambda p: p["parameter_domain"]["extrapolation"].update(verified=True),
                     lambda p: p["parameter_domain"]["tested_points"][0].update(model_hash="f"*64)]
        for mutate in mutations:
            raw = minimal_bundle(); mutate(raw["payload"])
            with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_phase1a_cannot_admit_graph_material_or_assumption_objects(self):
        for key in ("knowledge_graph_refs", "confirmed_material_refs", "assumption_records"):
            raw = minimal_bundle(); raw["payload"][key] = ["unsupported"]
            with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_locator_accepts_root_and_escaped_tokens_but_rejects_bad_forms(self):
        locator = minimal_bundle()["payload"]["refs"][0]["locator"]
        for pointer in ("", "/a~1b/~0c/0"):
            self.assertEqual(Locator.from_dict({**locator, "json_pointer": pointer}).to_dict()["json_pointer"], pointer)
        for changes in ({"json_pointer": None}, {"json_pointer": "not/a/pointer"}, {"json_pointer": "/bad~2"},
                        {"line_start": True, "line_end": 1}, {"line_start": 2, "line_end": 1}, {"page_start": 1}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError): Locator.from_dict({**locator, **changes})

    def test_evidence_bindings_are_closed_and_source_schema_is_integer(self):
        item = minimal_bundle()["payload"]["refs"][0]
        for change in ({"source_schema_version": True}, {"model_hash": "wrong"}, {"kind": "research_experiment"}, {"extra": "no"}):
            invalid = copy.deepcopy(item); invalid["binding"].update(change)
            with self.assertRaises(ValueError): EvidenceRef.from_dict(invalid)

    def test_phase1a_numeric_refs_reject_unverified_line_or_page_locations(self):
        item = minimal_bundle()["payload"]["refs"][0]
        for changes in ({"line_start": 1, "line_end": 2}, {"page_start": 1, "page_end": 2}):
            locator = {**item["locator"], **changes}
            self.assertEqual(Locator.from_dict(locator).to_dict(), locator)
            invalid = copy.deepcopy(item)
            invalid["locator"] = locator
            invalid["ref_id"] = make_ref_id(PROJECT, "experiment", EXPERIMENT, HASH, locator)
            with self.assertRaises(ValueError): EvidenceRef.from_dict(invalid)

    def test_omission_known_unknown_hash_and_boolean_fields(self):
        item = {"requested_source": "selected-report", "source_kind": "property_report", "reason_code": "missing", "details": "not found",
                "expected_hash": {"knowledge": "unknown", "reason": "no upstream value"},
                "observed_hash": {"knowledge": "unknown", "reason": "file missing"}, "critical": True}
        self.assertEqual(Omission.from_dict(item).to_dict(), item)
        for change in ({"critical": 1}, {"reason_code": "invented"}, {"expected_hash": {"knowledge": "unknown", "reason": "missing", "value": HASH}}):
            with self.assertRaises(ValueError): Omission.from_dict({**item, **change})

    def test_limits_are_errors_without_silent_truncation(self):
        raw = minimal_bundle(); raw["payload"]["experiment_refs"] *= 101
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw = minimal_bundle(); raw["payload"]["counterexample_refs"] = ["e:"+HASH]*10001
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))


if __name__ == "__main__": unittest.main()
