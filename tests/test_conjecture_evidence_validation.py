import copy
import json
import unittest

from or_discovery.conjectures.contracts import EvidenceBundle
from or_discovery.conjectures.validation import canonical_hash, make_ref_id, resolve_pointer, strict_json_loads
from tests.test_conjecture_evidence_contracts import HASH, PROJECT, minimal_bundle, rehash


class EvidenceValidationTests(unittest.TestCase):
    def counter_bundle(self):
        raw = minimal_bundle()
        payload = raw["payload"]
        experiment, report = payload["refs"]
        witness = copy.deepcopy(report)
        witness["kind"] = "counterexample"
        witness["locator"]["json_pointer"] = "/difference_values/25"
        witness["binding"] = {"kind": "counterexample", "property_id": report["binding"]["property_id"], "row_index": 25,
                              "experiment_id": experiment["binding"]["experiment_id"], "model_hash": HASH, "row_sha256": HASH}
        witness["parent_ref_ids"] = [report["ref_id"], experiment["ref_id"]]
        witness["ref_id"] = make_ref_id(PROJECT, "counterexample", report["binding"]["property_id"], HASH, witness["locator"])
        payload["refs"].append(witness)
        payload["counterexample_refs"] = [witness["ref_id"]]
        observation = copy.deepcopy(payload["source_manifest"][1]); observation["ref_id"] = witness["ref_id"]
        payload["source_manifest"].append(observation)
        return rehash(raw)

    def test_counterexample_exact_locator_and_two_parent_kinds(self):
        valid = self.counter_bundle()
        self.assertEqual(EvidenceBundle.from_dict(valid).payload["refs"][-1]["binding"]["row_index"], 25)
        mutations = [lambda w: w["binding"].update(row_index=True), lambda w: w["binding"].update(row_sha256="f"*64),
                     lambda w: w["binding"].update(experiment_id="00000000-0000-4000-8000-000000000019"),
                     lambda w: w["binding"].update(model_hash="a"*64),
                     lambda w: w["locator"].update(json_pointer="/difference_values/24"),
                     lambda w: w.update(parent_ref_ids=[w["parent_ref_ids"][0]])]
        for mutation in mutations:
            raw = copy.deepcopy(valid); mutation(raw["payload"]["refs"][-1])
            with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_observation_unknown_status_and_current_hash_mismatch_are_rejected(self):
        for change in ({"status": "validated"}, {"status": True}, {"expected_sha256": "b"*64}, {"observed_at": "2026-11-27"}):
            raw = minimal_bundle(); raw["payload"]["source_manifest"][0].update(change)
            with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_partial_omission_is_not_promoted_to_complete(self):
        raw = minimal_bundle(); raw["payload"]["omissions"] = [{"requested_source": "explicit-report", "source_kind": "property_report", "reason_code": "unsupported",
            "details": "completeness metadata absent", "expected_hash": {"knowledge": "unknown", "reason": "no claim"},
            "observed_hash": {"knowledge": "known", "value": HASH}, "critical": False}]
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw["payload"]["completeness"] = "partial"
        self.assertEqual(EvidenceBundle.from_dict(rehash(raw)).payload["completeness"], "partial")

    def test_duplicate_keys_nonfinite_and_trailing_json_are_rejected(self):
        for raw in ('{"a":1,"a":2}', '{"a":{"x":0,"x":1}}', '{"n":NaN}', '{"n":Infinity}', '{"n":1e999}', '{} {}'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError): strict_json_loads(raw)

    def test_json_input_depth_limit(self):
        with self.assertRaises(ValueError): strict_json_loads('['*34+'0'+']'*34)

    def test_json_pointer_root_escapes_and_missing_indices(self):
        raw = {"a/b": {"~c": [10, 20]}, "": 5}
        self.assertIs(resolve_pointer(raw, ""), raw)
        self.assertEqual(resolve_pointer(raw, "/a~1b/~0c/1"), 20)
        self.assertEqual(resolve_pointer(raw, "/"), 5)
        for pointer in ("/a~1b/~0c/01", "/a~1b/~0c/-", "/a~1b/~0c/2", "/missing", "/bad~3"):
            with self.subTest(pointer=pointer):
                with self.assertRaises(ValueError): resolve_pointer(raw, pointer)

    def test_refid_is_deterministic_and_sensitive_to_identity_locator(self):
        item = minimal_bundle()["payload"]["refs"][0]
        args = (PROJECT, "experiment", item["binding"]["experiment_id"], HASH, item["locator"])
        self.assertEqual(make_ref_id(*args), make_ref_id(*copy.deepcopy(args)))
        self.assertEqual(make_ref_id(*args), item["ref_id"])
        self.assertNotEqual(make_ref_id(*args), make_ref_id(*args[:-1], {**item["locator"], "json_pointer": "/configuration"}))

    def test_canonical_hash_matches_original_project_encoder(self):
        import hashlib
        from or_discovery.optimization.base import canonical
        raw = {"库存": [1, 2.5], "b": True}
        self.assertEqual(canonical_hash(raw), hashlib.sha256(canonical(raw).encode("utf-8")).hexdigest())
        self.assertEqual(canonical_hash(raw), canonical_hash({"b": True, "库存": [1, 2.5]}))
        for value in (float("nan"), float("inf")):
            with self.assertRaises(ValueError): canonical_hash(value)

    def test_ref_parent_must_exist_and_cannot_form_cycle(self):
        raw = minimal_bundle(); raw["payload"]["refs"][1]["parent_ref_ids"] = ["e:"+"f"*64]
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw = minimal_bundle(); raw["payload"]["refs"][0]["parent_ref_ids"] = [raw["payload"]["refs"][1]["ref_id"]]
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_ref_project_and_category_are_not_inferred_or_mixed(self):
        raw = minimal_bundle(); raw["payload"]["refs"][0]["project_id"] = "00000000-0000-4000-8000-000000000009"
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw = minimal_bundle(); raw["payload"]["experiment_refs"] = list(raw["payload"]["property_report_refs"])
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_unknown_and_duplicate_refids_are_rejected(self):
        raw = minimal_bundle(); raw["payload"]["refs"][0]["ref_id"] = "wrong"
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw = minimal_bundle(); raw["payload"]["refs"].append(copy.deepcopy(raw["payload"]["refs"][0]))
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_source_manifest_requires_every_ref_and_matching_hashes(self):
        raw = minimal_bundle(); raw["payload"]["source_manifest"].pop()
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw = minimal_bundle(); raw["payload"]["source_manifest"][0]["snapshot_sha256"] = "a"*64
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_complete_bundle_cannot_hide_stale_or_omitted_sources(self):
        raw = minimal_bundle(); raw["payload"]["freshness"] = "stale"
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw = minimal_bundle(); raw["payload"]["source_manifest"][0]["status"] = "stale"
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))

    def test_modelhash_and_parameter_point_reference_closure(self):
        raw = minimal_bundle(); raw["payload"]["model_hashes"] = ["f"*64]
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))
        raw = minimal_bundle(); raw["payload"]["parameter_domain"]["tested_points"][0]["experiment_ref_id"] = raw["payload"]["property_report_refs"][0]
        with self.assertRaises(ValueError): EvidenceBundle.from_dict(rehash(raw))


if __name__ == "__main__": unittest.main()
