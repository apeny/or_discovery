"""Read-only closure of historical numerical evidence and immutable snapshots.

This module never solves a new experiment, detects a new property, searches for
new counterexamples, calls a model, or writes to the original stores.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from uuid import uuid4

from ..agent_models import identifier, now
from ..discovery.data import PropertyData, PropertyDataExtractor
from ..discovery.provenance import discovery_provenance
from ..discovery.reports import PropertyReport
from ..discovery.storage import PropertyStore
from ..experiments.models import ExperimentRecord
from ..experiments.storage import ExperimentStore
from ..optimization.base import canonical
from ..storage import write_json_new
from .contracts import EvidenceBundle
from .paths import SourcePolicy, SourceChangedError
from .validation import canonical_hash, file_sha256, make_record, make_ref_id, resolve_pointer, strict_json_loads, validate_envelope


COLLECTOR_VERSION = "1.0.0"
DEFAULT_LIMITS = {"max_total_bytes": 128*1024*1024, "max_report_rows": 100000,
                  "max_experiments": 100, "max_reports": 1000, "max_counterexamples": 10000, "max_refs": 12000}
SOURCE_FIELDS = {"experiment_id", "model_hash", "source", "data_hash", "code_provenance",
                 "parameters", "demand_distribution", "horizon", "demand_moments"}


class EvidenceError(ValueError):
    def __init__(self, code, message, *, stale=False):
        super().__init__(message)
        self.code, self.stale = code, stale


def _clone(value):
    return strict_json_loads(canonical(value))


def _object(value, label):
    if not isinstance(value, dict):
        raise EvidenceError("invalid_schema", label + " must be an object.")
    return value


def _integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise EvidenceError("invalid_schema", label + " must be an integer in range.")
    return value


def _same(first, second, label):
    if canonical(first) != canonical(second):
        raise EvidenceError("source_mismatch", "Source disagreement: " + label)


def _locator(pointer, description):
    return {"json_pointer": pointer, "line_start": None, "line_end": None,
            "page_start": None, "page_end": None, "description": description}


def _unknown(reason="The numerical source does not declare this metadata."):
    return {"knowledge": "unknown", "reason": reason}


def _omission(source, code, details, *, expected=None, observed=None, critical=True):
    reasons = {"missing", "unreadable", "stale", "unknown_project", "unconfirmed", "unanchored", "unsupported", "limit", "excluded_by_request"}
    return {"requested_source": str(source), "source_kind": "numerical_evidence",
            "reason_code": code if code in reasons else "unsupported", "details": details,
            "expected_hash": {"knowledge": "known", "value": expected} if expected else _unknown("No upstream file hash was available."),
            "observed_hash": {"knowledge": "known", "value": observed} if observed else _unknown("No stable file observation was admitted."),
            "critical": critical}


def _collector_hash():
    return canonical_hash({p.name: file_sha256(p) for p in sorted(Path(__file__).parent.glob("*.py"))})


def _report_source_hashes(report):
    _same(report["tested_parameter_domain"].get("points"), report["tested_experiments"], "report tested parameter points")
    hashes = [source["model_hash"] for source in report["tested_experiments"]]
    if isinstance(report["model_hash"], list):
        _same(report["model_hash"], hashes, "report model hash list/order")
    elif len(hashes) != 1 or report["model_hash"] != hashes[0]:
        raise EvidenceError("model_hash_mismatch", "Report model hash does not identify its actual experiment(s).")
    return hashes


def _snapshot_artifact(copied):
    return {"path": copied["source_path"], "file_sha256": copied["source_sha256"],
            "snapshot_path": copied["snapshot_path"], "snapshot_file_sha256": copied["snapshot_sha256"],
            "media_type": "application/json", "hash_kind": "file_bytes"}


def _evidence_ref(project_id, kind, original_id, binding, artifact, selected, locator, parents):
    selected_hash = canonical_hash(selected)
    return {"ref_id": make_ref_id(project_id, kind, original_id, selected_hash, locator), "kind": kind,
            "project_id": project_id, "artifact": artifact, "locator": locator,
            "selected_payload_sha256": selected_hash, "evidence_level": "experimentally_observed",
            "proof_status": "not-applicable", "license": _unknown(), "repository_url": _unknown(), "commit_hash": _unknown(),
            "parent_ref_ids": list(parents), "binding": binding}


def _observation(ref, expected=None):
    artifact = ref["artifact"]
    basis = "upstream_report_declared_file_sha256" if expected else "collection_first_read_file_sha256; not an external signature"
    return {"ref_id": ref["ref_id"], "original_location": artifact["path"],
            "source_identity": basis + ":" + ref["kind"] + ":" + canonical(ref["binding"]),
            "hash_kind": "file_bytes", "observed_at": now(), "expected_sha256": expected or artifact["file_sha256"],
            "observed_sha256": artifact["file_sha256"], "snapshot_sha256": artifact["snapshot_file_sha256"], "status": "current"}


class EvidenceSourceResolver:
    def __init__(self, policy, *, experiments_roots=(), limits=None):
        self.policy = policy
        self.experiment_stores = [ExperimentStore(root) for root in experiments_roots]
        self.limits = {**DEFAULT_LIMITS, **(limits or {})}

    def resolve_property_report(self, property_id, project_id, property_store):
        identifier(property_id)
        identifier(project_id)
        path = self.policy.source(property_store.path(property_id))
        raw = self.policy.read(path)
        payload = strict_json_loads(raw.decode("utf-8-sig"))
        if type(payload.get("schema_version")) is not int or payload["schema_version"] != 1 or payload.get("record_type") != "numerical_property_report":
            raise EvidenceError("invalid_report_type", "Only PropertyReport v1 is accepted.")
        parsed = property_store.load(property_id)
        _same(parsed.to_dict(), payload, "PropertyStore parsed payload")
        if self.policy.read(path) != raw:
            raise SourceChangedError("Report changed during resolution.")
        if payload.get("metadata", {}).get("project_id") != project_id:
            raise EvidenceError("project_mismatch", "Report does not belong to the requested Research Project.")
        if payload["evidence_level"] != "experimentally_observed" or payload["formal_verification"] is not False:
            raise EvidenceError("evidence_promotion", "A numerical report must retain numerical evidence and false formal verification.")
        if not isinstance(payload["difference_values"], list) or len(payload["difference_values"]) > self.limits["max_report_rows"]:
            raise EvidenceError("limit", "Report difference row limit exceeded; no rows were silently dropped.")
        if not 1 <= len(payload["tested_experiments"]) <= self.limits["max_experiments"]:
            raise EvidenceError("limit", "Invalid source experiment count.")
        _report_source_hashes(payload)
        return {"report": payload, "path": path, "bytes": raw, "file_sha256": hashlib.sha256(raw).hexdigest()}

    def _store_for(self, source):
        declared = self.policy.source(source["source"]["record_path"])
        matches = [store for store in self.experiment_stores if store.path(source["experiment_id"]).resolve() == declared]
        if len(matches) != 1:
            raise EvidenceError("unselected_store", "Report experiment path is not in exactly one explicitly selected ExperimentStore.")
        return matches[0]

    def resolve_experiment(self, experiment_id, project_id, experiment_store, *, source_claim=None):
        identifier(experiment_id)
        identifier(project_id)
        path = self.policy.source(experiment_store.path(experiment_id))
        raw = self.policy.read(path)
        observed = hashlib.sha256(raw).hexdigest()
        if source_claim is not None:
            if set(source_claim) != SOURCE_FIELDS:
                raise EvidenceError("invalid_source_fields", "Report experiment source fields are missing or unrecognized.")
            source = source_claim["source"]
            if source.get("record_sha256") != observed:
                raise EvidenceError("stale", "Original experiment SHA256 differs from the report declaration.", stale=True)
            if self.policy.source(source["record_path"]) != path:
                raise EvidenceError("source_mismatch", "Experiment path contradicts its selected store.")
        payload = strict_json_loads(raw.decode("utf-8-sig"))
        if type(payload.get("schema_version")) is not int or payload["schema_version"] != 1 or payload.get("record_type") != "optimization_experiment":
            raise EvidenceError("invalid_experiment_type", "Only optimization_experiment v1 is accepted, never a research_experiment summary.")
        record = experiment_store.load(experiment_id, project_id=project_id)
        _same(record.to_dict(), payload, "ExperimentStore parsed payload")
        if self.policy.read(path) != raw:
            raise SourceChangedError("Experiment changed during resolution.")
        if source_claim is None:
            data = PropertyDataExtractor().from_file(path)
        else:
            # Preserve the exact path spelling used by the original data hash,
            # after checking its physical approved location against the store.
            data = PropertyDataExtractor().from_record(record, path=source_claim["source"]["record_path"], source_hash=observed)
            self._cross_source(source_claim, record, data)
        return {"record": record, "payload": payload, "data": data, "path": path, "bytes": raw, "file_sha256": observed}

    @staticmethod
    def _cross_source(claim, record, data):
        for key, actual in (("experiment_id", record.experiment_id), ("model_hash", record.model_hash),
                            ("parameters", record.parameter_set), ("demand_distribution", record.demand_distribution),
                            ("horizon", record.horizon), ("code_provenance", record.code_provenance),
                            ("data_hash", data.data_hash), ("demand_moments", data.demand_moments()), ("source", data.source)):
            _same(claim[key], actual, "tested_experiments." + key)

    def resolve_report_experiments(self, report):
        resolved = {}
        for source in report["tested_experiments"]:
            _object(source, "tested_experiments source")
            store = self._store_for(source)
            result = self.resolve_experiment(source["experiment_id"], report["metadata"]["project_id"], store, source_claim=source)
            if result["record"].model_id != report["model_id"]:
                raise EvidenceError("model_mismatch", "Report model ID differs from the experiment model ID.")
            resolved[source["experiment_id"]] = result
        return resolved

    def resolve_difference_rows(self, property_report, experiment_records):
        report = property_report.to_dict() if hasattr(property_report, "to_dict") else property_report
        rows, decision, terminal = [], 0, 0
        value_tables = {eid: {(r["period"], tuple(r["state"])): r["value"] for r in item["record"].objective_values["value_function"]}
                        for eid, item in experiment_records.items()}
        for index, row in enumerate(report["difference_values"]):
            record = experiment_records[row["experiment_id"]]["record"]
            period = _integer(row["period"], "difference period")
            if period > record.horizon:
                raise EvidenceError("invalid_period", "A difference row exceeds the original experiment horizon.")
            states = row["states"]
            values = row.get("values")
            if not isinstance(values, list) or len(values) != len(states):
                raise EvidenceError("invalid_row", "Each difference state must retain its actual value.")
            for state, value in zip(states, values):
                if type(value) not in (int, float):
                    raise EvidenceError("invalid_row", "Observed values must be finite numbers, not booleans.")
                key = (period, tuple(state))
                if key not in value_tables[record.experiment_id] or value_tables[record.experiment_id][key] != value:
                    raise EvidenceError("unreachable_or_changed_value", "A difference state/value is absent from its original complete value table.")
            if not isinstance(row.get("inequality"), str) or not row["inequality"].strip():
                raise EvidenceError("invalid_row", "Difference direction/inequality is missing.")
            if "coefficients" in row:
                coefficients = row["coefficients"]
                if not isinstance(coefficients, list) or len(coefficients) != len(states) or any(type(c) not in (int, float) for c in coefficients):
                    raise EvidenceError("invalid_row", "Malformed stored difference coefficients.")
                if "step" not in row or _integer(row["step"], "difference step", 1) < 1:
                    raise EvidenceError("invalid_row", "Stored difference step is missing.")
            if "action_values" in row:
                if not isinstance(row["action_values"], list) or len(row["action_values"]) != len(states):
                    raise EvidenceError("invalid_row", "Action witness coverage differs from its stored states.")
                for state, action_row in zip(states, row["action_values"]):
                    if action_row["period"] != period or action_row["state"] != state or action_row["stored_value"] != value_tables[record.experiment_id][(period, tuple(state))]:
                        raise EvidenceError("invalid_row", "Stored action witness does not match its value/state source.")
                    actions = [tuple(entry["action"]) for entry in action_row["q_values"]]
                    capacity = record.parameter_set["capacity"]
                    if len(actions) != len(set(actions)) or len(actions) != record.action_space["action_count"] or any(len(a) != 2 or any(type(v) is not int or v < 0 for v in a) or sum(a) > capacity for a in actions):
                        raise EvidenceError("invalid_row", "Stored Q witness does not cover the feasible action set.")
            role = "terminal_period" if period == record.horizon else "decision_period"
            decision += role == "decision_period"
            terminal += role == "terminal_period"
            rows.append({"row_index": index, "json_pointer": f"/difference_values/{index}", "row_sha256": canonical_hash(row),
                         "period": period, "period_role": role, "state_locator": f"/difference_values/{index}/states",
                         "status": row["status"], "experiment_id": record.experiment_id, "model_hash": record.model_hash})
        coverage = report["coverage"]
        omissions = []
        if "checked_stencils" not in coverage:
            omissions.append(_omission(report["property_id"], "unsupported", "coverage.checked_stencils is absent; full saved difference-list completeness cannot be confirmed."))
        elif _integer(coverage["checked_stencils"], "coverage.checked_stencils") != len(rows):
            raise EvidenceError("truncated_rows", "Stored difference row count differs from coverage.checked_stencils.")
        for key, actual in (("decision_checked_stencils", decision), ("terminal_checked_stencils", terminal)):
            if key in coverage and _integer(coverage[key], key) != actual:
                raise EvidenceError("coverage_mismatch", "Stored " + key + " differs from the actual period classification.")
        for container in (coverage, report["metadata"]):
            if any(container.get(key) is True for key in ("truncated", "rows_truncated", "has_more", "paginated")):
                omissions.append(_omission(report["property_id"], "unsupported", "The source explicitly marks the saved evidence as truncated/paginated."))
        if report["property_type"] == "parameter_sensitivity":
            per_experiment = report["metadata"].get("per_experiment_results")
            if not isinstance(per_experiment, list):
                omissions.append(_omission(report["property_id"], "unsupported", "Per-experiment sensitivity coverage is unavailable."))
            else:
                indexed = {item["experiment_id"]: item for item in per_experiment}
                if set(indexed) != set(experiment_records) or len(indexed) != len(per_experiment):
                    raise EvidenceError("coverage_mismatch", "Sensitivity experiment coverage identities differ.")
                for eid, item in indexed.items():
                    actual = sum(row["experiment_id"] == eid for row in rows)
                    if _integer(item["checked_stencils"], "per-experiment checked_stencils") != actual:
                        raise EvidenceError("coverage_mismatch", "Sensitivity row count differs from its per-experiment coverage.")
        provenance = report["metadata"].get("discovery_provenance", {})
        current = discovery_provenance()
        if provenance.get("source_tree_hash") != current["source_tree_hash"] or provenance.get("source_files") != current["source_files"]:
            omissions.append(_omission(report["property_id"], "unsupported", "The saved writer provenance does not match the inspected complete-list M4.3 implementation."))
        return {"rows": rows, "difference_row_count": len(rows), "violated_row_count": sum(r["status"] == "violated" for r in rows),
                "decision_row_count": decision, "terminal_row_count": terminal, "omissions": omissions,
                "completeness": "partial" if omissions else "complete_for_explicit_request"}


class EvidenceClosureService:
    def __init__(self):
        self._last_bundle_path = None

    @staticmethod
    def _request(request, *, inspect=False):
        data = dict(request)
        required = {"project_id", "properties_root", "property_ids", "approved_source_roots"}
        if not inspect:
            required.add("experiments_roots")
        else:
            data.setdefault("experiments_roots", [])
        allowed = required | {"experiments_roots", "output_root", "research_question", "project_manifest_path", "limits"}
        if set(data)-allowed or required-set(data) or (not inspect and {"output_root", "research_question"}-set(data)):
            raise EvidenceError("invalid_request", "Closure request has missing or unrecognized fields.")
        identifier(data["project_id"])
        if not isinstance(data["property_ids"], list) or not data["property_ids"]:
            raise EvidenceError("invalid_request", "Select at least one explicit property ID.")
        data["property_ids"] = list(dict.fromkeys(identifier(v) for v in data["property_ids"]))
        for key in ("experiments_roots", "approved_source_roots"):
            if not isinstance(data[key], list) or (not data[key] and not (inspect and key == "experiments_roots")):
                raise EvidenceError("invalid_request", "Explicit source/store roots are required.")
        if not inspect and (not isinstance(data["research_question"], str) or not data["research_question"].strip()):
            raise EvidenceError("invalid_request", "Research question must be explicit user text.")
        limits = data.get("limits", {})
        if not isinstance(limits, dict) or set(limits)-set(DEFAULT_LIMITS):
            raise EvidenceError("invalid_request", "Unknown closure limit.")
        for key, value in limits.items():
            if type(value) is not int or not 1 <= value <= DEFAULT_LIMITS[key]:
                raise EvidenceError("limit", "Limits may be lowered, never bypassed or silently truncated.")
        data["limits"] = {**DEFAULT_LIMITS, **limits}
        if len(data["property_ids"]) > data["limits"]["max_reports"]:
            raise EvidenceError("limit", "Property report limit exceeded.")
        return data

    @staticmethod
    def _policy(request, *, inspect=False):
        inputs = [request["properties_root"], *request["experiments_roots"]]
        if request.get("project_manifest_path"):
            inputs.append(request["project_manifest_path"])
        return SourcePolicy(request["approved_source_roots"], inputs, None if inspect else request["output_root"],
                            max_total_bytes=request["limits"]["max_total_bytes"])

    def inspect_report(self, request):
        request = self._request(request, inspect=True)
        policy = self._policy(request, inspect=True)
        resolver = EvidenceSourceResolver(policy, experiments_roots=request["experiments_roots"], limits=request["limits"])
        results = []
        for property_id in request["property_ids"]:
            report = resolver.resolve_property_report(property_id, request["project_id"], PropertyStore(request["properties_root"]))
            if not request["experiments_roots"]:
                value = report["report"]
                hashes = {s["experiment_id"]: s["model_hash"] for s in value["tested_experiments"]}
                rows = [{"row_index": i, "json_pointer": f"/difference_values/{i}", "row_sha256": canonical_hash(row),
                         "period": row["period"], "period_role": "unknown", "state_locator": f"/difference_values/{i}/states",
                         "status": row["status"], "experiment_id": row["experiment_id"], "model_hash": hashes[row["experiment_id"]]}
                        for i, row in enumerate(value["difference_values"])]
                results.append({"project_id": request["project_id"], "property_id": property_id,
                    "property_type": value["property_type"], "experiment_ids": list(hashes), "model_hashes": _report_source_hashes(value),
                    "source_path": str(report["path"]), "source_sha256": report["file_sha256"], "rows": rows,
                    "difference_row_count": len(rows), "violated_row_count": sum(r["status"] == "violated" for r in rows),
                    "completeness": "partial", "freshness": "unavailable", "inspection_scope": "report_structure_only", "source_closure_validated": False,
                    "omissions": [_omission(property_id, "unsupported", "Experiment stores were not selected; report structure only was inspected.")]})
                continue
            experiments = resolver.resolve_report_experiments(report["report"])
            index = resolver.resolve_difference_rows(report["report"], experiments)
            results.append({"project_id": request["project_id"], "property_id": property_id,
                "property_type": report["report"]["property_type"], "experiment_ids": list(experiments),
                "model_hashes": _report_source_hashes(report["report"]), "source_path": str(report["path"]),
                "source_sha256": report["file_sha256"], "freshness": "current", "inspection_scope": "full_source_closure", "source_closure_validated": True, **index})
        if len(results) == 1:
            return results[0]
        full = all(item["source_closure_validated"] for item in results)
        return {"project_id": request["project_id"], "reports": results, "count": len(results),
                "source_closure_validated": full, "inspection_scope": "full_source_closure" if full else "report_structure_only",
                "completeness": "complete_for_explicit_request" if all(item["completeness"] == "complete_for_explicit_request" for item in results) else "partial",
                "freshness": "current" if full else "unavailable"}

    def collect(self, request):
        request = self._request(request)
        policy = self._policy(request)
        output = policy.output(Path(request["output_root"]).absolute())
        output.mkdir(parents=True, exist_ok=False)
        bundle_id = str(uuid4())
        audit_path = policy.output(output/"audits/closure"/(bundle_id+".json"))
        refs, observations, all_experiments, report_indices, omissions = {}, {}, {}, [], []
        counts = {"difference_rows": 0, "violated_rows": 0, "counterexample_refs": 0}
        bundle = None
        try:
            resolver = EvidenceSourceResolver(policy, experiments_roots=request["experiments_roots"], limits=request["limits"])
            property_store = PropertyStore(request["properties_root"])
            experiment_refs, report_refs, counter_refs = [], [], []
            for property_id in request["property_ids"]:
                resolved = resolver.resolve_property_report(property_id, request["project_id"], property_store)
                report = resolved["report"]
                experiments = resolver.resolve_report_experiments(report)
                parents = []
                for source in report["tested_experiments"]:
                    eid = source["experiment_id"]
                    item = experiments[eid]
                    if eid in all_experiments:
                        prior = all_experiments[eid]
                        if prior["path"] != item["path"] or prior["file_sha256"] != item["file_sha256"]:
                            raise EvidenceError("identity_collision", "The same experiment ID refers to different source files.")
                        parents.append(prior["ref_id"])
                        continue
                    if len(all_experiments) >= request["limits"]["max_experiments"]:
                        raise EvidenceError("limit", "Experiment reference limit exceeded.")
                    copied = policy.snapshot(item["path"], output/"snapshots/experiments"/(eid+".json"))
                    if copied["data"] != item["bytes"]:
                        raise SourceChangedError("Experiment bytes changed before snapshot.")
                    record = item["record"]
                    binding = {"kind": "experiment", "experiment_id": eid, "source_schema_version": 1,
                        "model_id": record.model_id, "model_version": record.model_version, "model_hash": record.model_hash, "result_hash": record.result_hash}
                    ref = _evidence_ref(request["project_id"], "experiment", eid, binding, _snapshot_artifact(copied),
                                        item["payload"], _locator("", "Complete optimization_experiment v1 JSON"), [])
                    refs[ref["ref_id"]] = ref
                    observations[ref["ref_id"]] = _observation(ref, source["source"]["record_sha256"])
                    item["ref_id"] = ref["ref_id"]
                    all_experiments[eid] = item
                    experiment_refs.append(ref["ref_id"])
                    parents.append(ref["ref_id"])
                index = resolver.resolve_difference_rows(report, experiments)
                omissions.extend(index["omissions"])
                copied = policy.snapshot(resolved["path"], output/"snapshots/properties"/(property_id+".json"))
                if copied["data"] != resolved["bytes"]:
                    raise SourceChangedError("Report bytes changed before snapshot.")
                artifact = _snapshot_artifact(copied)
                prop_ref = _evidence_ref(request["project_id"], "property_report", property_id,
                    {"kind": "property_report", "property_id": property_id, "source_schema_version": 1, "model_hashes": _report_source_hashes(report)},
                    artifact, report, _locator("", "Complete numerical_property_report v1 JSON"), parents)
                refs[prop_ref["ref_id"]] = prop_ref
                observations[prop_ref["ref_id"]] = _observation(prop_ref)
                report_refs.append(prop_ref["ref_id"])
                for row_index in index["rows"]:
                    if row_index["status"] != "violated":
                        continue
                    if len(counter_refs) >= request["limits"]["max_counterexamples"]:
                        raise EvidenceError("limit", "Counterexample reference limit exceeded; no violation was silently dropped.")
                    position = row_index["row_index"]
                    row = report["difference_values"][position]
                    ref = _evidence_ref(request["project_id"], "counterexample", property_id,
                        {"kind": "counterexample", "property_id": property_id, "row_index": position,
                         "experiment_id": row_index["experiment_id"], "model_hash": row_index["model_hash"], "row_sha256": row_index["row_sha256"]},
                        artifact, row, _locator(row_index["json_pointer"], "Actual violated difference_values row"),
                        [prop_ref["ref_id"], all_experiments[row_index["experiment_id"]]["ref_id"]])
                    refs[ref["ref_id"]] = ref
                    observations[ref["ref_id"]] = _observation(ref)
                    counter_refs.append(ref["ref_id"])
                counts["difference_rows"] += index["difference_row_count"]
                counts["violated_rows"] += index["violated_row_count"]
                report_indices.append({"property_id": property_id, "property_ref_id": prop_ref["ref_id"],
                    "original_path": artifact["path"], "original_file_sha256": artifact["file_sha256"],
                    "snapshot_path": artifact["snapshot_path"], "snapshot_file_sha256": artifact["snapshot_file_sha256"], **index})
                if len(refs) > request["limits"]["max_refs"]:
                    raise EvidenceError("limit", "Evidence reference limit exceeded.")
            counts["counterexample_refs"] = len(counter_refs)
            manifest_artifact = self._project_manifest(request, policy, output)
            points = [{"experiment_ref_id": item["ref_id"], "model_hash": item["record"].model_hash,
                       "configuration": item["record"].configuration} for item in all_experiments.values()]
            grouped = {}
            for point in points:
                fixed = canonical_hash(point["configuration"])
                grouped.setdefault(fixed, []).append(point["experiment_ref_id"])
            groups = [{"group_id": "config:"+key, "experiment_ref_ids": values, "fixed_condition_hash": key, "varying_axes": []} for key, values in sorted(grouped.items())]
            payload = {"bundle_id": bundle_id, "parent_bundle_ref": None, "collection_purpose": "generation",
                "research_question": {"question_id": str(uuid4()), "text": request["research_question"], "origin": "user", "session_id": None, "turn_id": None},
                "project_manifest": manifest_artifact, "experiment_refs": experiment_refs, "property_report_refs": report_refs,
                "counterexample_refs": counter_refs, "knowledge_graph_refs": [], "confirmed_material_refs": [], "refs": list(refs.values()),
                "model_hashes": sorted({point["model_hash"] for point in points}),
                "parameter_domain": {"tested_points": points, "proposed_domain": None, "domain_kind": "finite_tested_points", "varying_axes": [],
                    "compatibility": {"status": "compatible" if len(groups) == 1 else "partitioned", "groups": groups,
                                      "reason": "Source-identity closure only: exact saved configurations are partitioned without mining a cross-experiment pattern."},
                    "extrapolation": {"proposed": False, "reason": None, "verified": False}},
                "assumption_records": [], "collection_request_hash": canonical_hash(request), "collector_version": COLLECTOR_VERSION,
                "collector_source_hash": _collector_hash(),
                "selection_policy": {"policy_id": "explicit-numerical-source-closure-v1", "include_contradictions": True, "default_period_scope": "decision_periods_only"},
                "source_manifest": list(observations.values()), "omissions": omissions,
                "completeness": "partial" if omissions else "complete_for_explicit_request", "freshness": "current",
                "evidence_level": "experimentally_observed", "formal_verification": False}
            bundle = EvidenceBundle.from_dict(make_record("evidence_bundle", request["project_id"], payload, record_id=bundle_id)).to_dict()
            # Audit rows retain every original field in the original byte snapshot;
            # the auxiliary index never changes the sealed Bundle schema.
            index_record = make_record("difference_row_index", request["project_id"], {"bundle_id": bundle_id, "reports": report_indices})
            index_path = policy.output(output/"difference-row-index.json")
            write_json_new(index_path, index_record)
            for ref in refs.values():
                if hashlib.sha256(policy.read(ref["artifact"]["path"])).hexdigest() != ref["artifact"]["file_sha256"]:
                    raise SourceChangedError("A source changed before bundle commit.")
            bundle_path = policy.output(output/"bundles"/(bundle_id+".json"))
            write_json_new(bundle_path, bundle)
            self._last_bundle_path = bundle_path
            result = {"completeness": payload["completeness"], "freshness": "current", "bundle_path": str(bundle_path),
                "audit_path": str(audit_path), "bundle": bundle, "counts": counts, "errors": [], "row_index_path": str(index_path)}
        except (ValueError, KeyError, TypeError, OSError, UnicodeError, AttributeError, OverflowError) as exc:
            stale = isinstance(exc, SourceChangedError) or getattr(exc, "stale", False)
            code = getattr(exc, "code", "missing" if isinstance(exc, FileNotFoundError) else "invalid_source")
            omissions.append(_omission("explicit closure request", "stale" if stale else code, type(exc).__name__+": "+str(exc)))
            result = {"completeness": "failed", "freshness": "stale" if stale else "unavailable", "bundle_path": None,
                      "audit_path": str(audit_path), "bundle": None, "counts": counts,
                      "errors": [{"code": code, "message": str(exc)}], "row_index_path": None}
        audit = {"request": request, "bundle_id": bundle_id, "bundle_path": result["bundle_path"],
                 "bundle_content_sha256": result["bundle"]["content_sha256"] if result["bundle"] else None,
                 "completeness": result["completeness"], "freshness": result["freshness"], "counts": counts,
                 "omissions": omissions, "errors": result["errors"], "row_index_path": result["row_index_path"],
                 "row_index_file_sha256": file_sha256(result["row_index_path"]) if result["row_index_path"] else None,
                 "hash_authentication": "File hashes establish byte identity, not an external signature or proof.",
                 "numerical_evidence_only": True, "formal_verification": False}
        write_json_new(audit_path, make_record("evidence_closure_audit", request["project_id"], audit))
        return result

    @staticmethod
    def _project_manifest(request, policy, output):
        if request.get("project_manifest_path"):
            from ..models import ResearchProject
            source = policy.source(request["project_manifest_path"])
            payload = strict_json_loads(policy.read(source).decode("utf-8-sig"))
            project = ResearchProject.from_dict(payload)
            if project.id != request["project_id"]:
                raise EvidenceError("project_mismatch", "Project manifest belongs to a different project.")
            return _snapshot_artifact(policy.snapshot(source, output/"snapshots/project/project-manifest.json"))
        source = policy.output(output/"snapshots/project/scope-manifest.json")
        generated = make_record("evidence_scope_manifest", request["project_id"],
            {"scope_kind": "application_generated_scope_manifest", "origin": "explicit_user_scope",
             "project_id": request["project_id"], "approved_source_roots": request["approved_source_roots"],
             "description": "Generated collection scope only; this is not a historical ResearchProject manifest."})
        write_json_new(source, generated)
        raw = source.read_bytes()
        snapshot = policy.output(output/"snapshots/project/scope-manifest-copy.json")
        with snapshot.open("xb") as stream:
            stream.write(raw)
        return {"path": str(source), "file_sha256": hashlib.sha256(raw).hexdigest(), "snapshot_path": str(snapshot),
                "snapshot_file_sha256": file_sha256(snapshot), "media_type": "application/json", "hash_kind": "file_bytes"}

    def validate(self, bundle, *, approved_source_roots=None, bundle_path=None):
        if isinstance(bundle, (str, Path)):
            return self.revalidate(bundle, approved_source_roots=approved_source_roots)
        bundle_path = bundle_path or self._last_bundle_path
        if bundle_path is None:
            raise ValueError("Provide bundle_path for filesystem validation; a dictionary alone does not authorize arbitrary snapshot paths.")
        parsed = bundle.to_dict() if hasattr(bundle, "to_dict") else bundle
        EvidenceBundle.from_dict(parsed)
        checked = self.revalidate(bundle_path, approved_source_roots=approved_source_roots)
        if not checked["valid"]:
            return checked
        candidate = Path(bundle_path).absolute()
        local = SourcePolicy([str(candidate.parent.parent)], [str(candidate.parent.parent)], None)
        _same(parsed, strict_json_loads(local.read(candidate)), "supplied bundle and saved artifact")
        return checked

    def revalidate(self, bundle_path, *, approved_source_roots=None, experiments_roots=None):
        errors = []
        original_checks = "performed" if approved_source_roots else "not_requested"
        freshness = "unavailable"
        result = {"valid": False, "completeness": "failed", "freshness": freshness,
                  "original_source_checks": original_checks, "errors": errors, "bundle_path": str(bundle_path)}
        try:
            supplied = Path(bundle_path)
            if ".." in supplied.parts or (supplied.drive and not supplied.is_absolute()):
                raise EvidenceError("unsafe_bundle_path", "Bundle path must not contain traversal or a drive-relative path.")
            candidate = supplied.absolute()
            if candidate.parent.name != "bundles":
                raise EvidenceError("invalid_bundle_path", "Bundle must be inside its collection bundles directory.")
            output = candidate.parent.parent
            snapshot_policy = SourcePolicy([str(output)], [str(output)], None)
            raw = snapshot_policy.read(candidate)
            bundle = EvidenceBundle.from_dict(strict_json_loads(raw.decode("utf-8-sig"))).to_dict()
            payload = bundle["payload"]
            if candidate.stem != bundle["record_id"]:
                raise EvidenceError("identity_mismatch", "Bundle filename differs from its record ID.")
            source_policy = SourcePolicy(approved_source_roots, experiments_roots or approved_source_roots, None) if approved_source_roots else None
            parsed_sources, resolved_experiments = {}, {}
            reports = {}
            for ref in payload["refs"]:
                artifact = ref["artifact"]
                snapshot_path = snapshot_policy.source(artifact["snapshot_path"])
                snapshot = snapshot_policy.read(snapshot_path)
                if hashlib.sha256(snapshot).hexdigest() != artifact["snapshot_file_sha256"] or artifact["snapshot_file_sha256"] != artifact["file_sha256"]:
                    raise EvidenceError("snapshot_hash_mismatch", "Snapshot bytes no longer match the recorded original hash.")
                data = strict_json_loads(snapshot.decode("utf-8-sig"))
                expected_type = "optimization_experiment" if ref["kind"] == "experiment" else "numerical_property_report"
                if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1 or data.get("record_type") != expected_type:
                    raise EvidenceError("invalid_source_type", "Snapshot is not the strict versioned numerical record it claims to be.")
                selected = resolve_pointer(data, ref["locator"]["json_pointer"])
                if canonical_hash(selected) != ref["selected_payload_sha256"]:
                    raise EvidenceError("selected_hash_mismatch", "Selected JSON payload/row hash mismatch.")
                if source_policy:
                    original = Path(artifact["path"])
                    binding = ref["binding"]
                    folder = "records" if ref["kind"] == "experiment" else "reports"
                    expected_id = binding["experiment_id"] if ref["kind"] == "experiment" else binding["property_id"]
                    if original.parent.name != folder or original.name != expected_id+".json":
                        raise EvidenceError("unsafe_source_shape", "Original evidence path must identify its typed record in its declared store.")
                    physical = source_policy.source(artifact["path"])
                    if ref["kind"] == "experiment" and experiments_roots and physical.parent.parent not in {Path(root).resolve() for root in experiments_roots}:
                        raise EvidenceError("unselected_store", "Original experiment is outside explicitly selected ExperimentStores.")
                    try:
                        current = source_policy.read(artifact["path"])
                    except FileNotFoundError:
                        raise EvidenceError("stale", "A previously captured original source is now missing.", stale=True) from None
                    if hashlib.sha256(current).hexdigest() != artifact["file_sha256"]:
                        raise EvidenceError("stale", "An original source file changed since collection.", stale=True)
                parsed_sources[ref["ref_id"]] = data
                if ref["kind"] == "experiment":
                    record = ExperimentRecord.from_dict(data)
                    if record.project_id != bundle["project_id"] or record.experiment_id != ref["binding"]["experiment_id"] or record.model_hash != ref["binding"]["model_hash"] or record.result_hash != ref["binding"]["result_hash"] or record.model_id != ref["binding"]["model_id"] or record.model_version != ref["binding"]["model_version"]:
                        raise EvidenceError("source_mismatch", "Experiment reference binding differs from the snapshot.")
                    # Rebuild the original data digest without unauthorized reads.
                    values, policy = {}, {}
                    for row in record.objective_values["value_function"]:
                        values.setdefault(row["period"], {})[tuple(row["state"])] = row["value"]
                    for row in record.optimal_policy:
                        policy.setdefault(row["period"], {})[tuple(row["state"])] = tuple(row["action"])
                    resolved_experiments[record.experiment_id] = {"record": record, "payload": data, "path": artifact["path"],
                        "values": values, "policy": policy, "file_sha256": artifact["file_sha256"]}
                elif ref["kind"] == "property_report":
                    report = PropertyReport.from_dict(data).to_dict()
                    if report["property_id"] != ref["binding"]["property_id"] or report["metadata"]["project_id"] != bundle["project_id"]:
                        raise EvidenceError("source_mismatch", "Property reference identity/project differs from snapshot.")
                    _same(_report_source_hashes(report), ref["binding"]["model_hashes"], "property reference hashes")
                    reports[report["property_id"]] = report
            for point in payload["parameter_domain"]["tested_points"]:
                ref = next(r for r in payload["refs"] if r["ref_id"] == point["experiment_ref_id"])
                actual = resolved_experiments[ref["binding"]["experiment_id"]]["record"].configuration
                _same(point["configuration"], actual, "Bundle parameter point and original configuration")
            for group in payload["parameter_domain"]["compatibility"]["groups"]:
                for refid in group["experiment_ref_ids"]:
                    point = next(p for p in payload["parameter_domain"]["tested_points"] if p["experiment_ref_id"] == refid)
                    if group["fixed_condition_hash"] != canonical_hash(point["configuration"]) or group["varying_axes"]:
                        raise EvidenceError("source_mismatch", "Phase 1A configuration partition differs from original fixed conditions.")
            total_rows = total_violated = 0
            verified_indices = {}
            for report in reports.values():
                subset = {}
                for claim in report["tested_experiments"]:
                    item = resolved_experiments[claim["experiment_id"]]
                    record = item["record"]
                    source = {"source_kind": "optimization_experiment", "record_path": claim["source"]["record_path"],
                        "record_sha256": item["file_sha256"], "hash_kind": "file_sha256", "project_id": record.project_id,
                        "reachability_verified": True, "model_version": record.model_version,
                        "assumptions": record.model_description["assumptions"], "result_hash": record.result_hash}
                    if Path(source["record_path"]) != Path(item["path"]) or source["record_sha256"] != item["file_sha256"]:
                        raise EvidenceError("source_mismatch", "Historical report path/hash differs from captured experiment.")
                    data = PropertyData(record.experiment_id, record.model_id, record.model_hash, record.horizon,
                        item["values"], item["policy"], record.parameter_set, record.demand_distribution,
                        record.state_space, record.action_space, record.numerical_tolerance, record.code_provenance,
                        source, record.configuration, canonical(item["payload"]))
                    EvidenceSourceResolver._cross_source(claim, record, data)
                    subset[record.experiment_id] = item
                index = EvidenceSourceResolver(snapshot_policy).resolve_difference_rows(report, subset)
                verified_indices[report["property_id"]] = index
                prop_ref = next(r for r in payload["refs"] if r["kind"] == "property_report" and r["binding"]["property_id"] == report["property_id"])
                expected_parents = {r["ref_id"] for r in payload["refs"] if r["kind"] == "experiment" and r["binding"]["experiment_id"] in subset}
                if set(prop_ref["parent_ref_ids"]) != expected_parents:
                    raise EvidenceError("parent_mismatch", "Report parents must be exactly its original experiments.")
                if index["omissions"] and payload["completeness"] == "complete_for_explicit_request":
                    raise EvidenceError("completeness_unproven", "Bundle claims complete although report completeness is unproven.")
                actual_counter = {r["binding"]["row_index"] for r in payload["refs"] if r["kind"] == "counterexample" and r["binding"]["property_id"] == report["property_id"]}
                expected_counter = {r["row_index"] for r in index["rows"] if r["status"] == "violated"}
                if actual_counter != expected_counter:
                    raise EvidenceError("counterexample_closure_incomplete", "Not every stored violated row has a matching evidence reference.")
                total_rows += index["difference_row_count"]
                total_violated += index["violated_row_count"]
            for ref in payload["refs"]:
                if ref["kind"] == "counterexample":
                    row = resolve_pointer(reports[ref["binding"]["property_id"]], ref["locator"]["json_pointer"])
                    record = resolved_experiments[row["experiment_id"]]["record"]
                    if row["status"] != "violated" or row["experiment_id"] != ref["binding"]["experiment_id"] or record.model_hash != ref["binding"]["model_hash"]:
                        raise EvidenceError("counterexample_binding", "Counterexample identity must match the actual original violated row.")
            # The row audit is independently hash-bound by the closure receipt.
            audit_path = snapshot_policy.source(output/"audits/closure"/(bundle["record_id"]+".json"))
            audit = strict_json_loads(snapshot_policy.read(audit_path).decode("utf-8-sig"))
            validate_envelope(audit, record_type="evidence_closure_audit")
            if audit["project_id"] != bundle["project_id"] or audit["payload"]["bundle_id"] != bundle["record_id"]:
                raise EvidenceError("audit_scope", "Closure receipt scope differs from this bundle.")
            expected_audit = canonical_hash({k: v for k, v in audit.items() if k != "content_sha256"})
            if audit["content_sha256"] != expected_audit or audit["payload"]["bundle_content_sha256"] != bundle["content_sha256"]:
                raise EvidenceError("audit_hash_mismatch", "Closure audit no longer binds this exact bundle.")
            if canonical_hash(audit["payload"]["request"]) != payload["collection_request_hash"]:
                raise EvidenceError("request_hash_mismatch", "Collection request no longer matches its bound hash.")
            if audit["payload"]["request"]["project_id"] != bundle["project_id"] or set(audit["payload"]["request"]["property_ids"]) != set(reports):
                raise EvidenceError("request_scope", "Collection request does not identify exactly these reports and project.")
            index_path = snapshot_policy.source(audit["payload"]["row_index_path"])
            if file_sha256(index_path) != audit["payload"]["row_index_file_sha256"]:
                raise EvidenceError("row_index_hash_mismatch", "Difference row index file hash mismatch.")
            row_audit = strict_json_loads(snapshot_policy.read(index_path).decode("utf-8-sig"))
            validate_envelope(row_audit, record_type="difference_row_index")
            indexed_reports = row_audit["payload"]["reports"]
            if row_audit["project_id"] != bundle["project_id"] or row_audit["payload"]["bundle_id"] != bundle["record_id"] or len(indexed_reports) != len(reports) or {r["property_id"] for r in indexed_reports} != set(reports):
                raise EvidenceError("row_index_truncated", "The row audit must cover exactly every captured report.")
            if row_audit["content_sha256"] != canonical_hash({k: v for k, v in row_audit.items() if k != "content_sha256"}):
                raise EvidenceError("row_index_hash_mismatch", "Difference row audit canonical hash mismatch.")
            for item in row_audit["payload"]["reports"]:
                report = reports[item["property_id"]]
                _same(item["rows"], verified_indices[report["property_id"]]["rows"], "full row audit including period roles and experiment identity")
                if len(item["rows"]) != len(report["difference_values"]):
                    raise EvidenceError("row_index_truncated", "Difference row index is truncated.")
                for position, row in enumerate(item["rows"]):
                    expected_pointer = f"/difference_values/{position}"
                    if row["row_index"] != position or row["json_pointer"] != expected_pointer or row["row_sha256"] != canonical_hash(resolve_pointer(report, expected_pointer)):
                        raise EvidenceError("row_index_mismatch", "Difference row index position/hash does not identify the original row.")
            manifest = payload["project_manifest"]
            manifest_raw = snapshot_policy.read(manifest["snapshot_path"])
            if hashlib.sha256(manifest_raw).hexdigest() != manifest["snapshot_file_sha256"] or manifest["file_sha256"] != manifest["snapshot_file_sha256"]:
                raise EvidenceError("project_manifest_hash", "Project/scope snapshot hash mismatch.")
            project = strict_json_loads(manifest_raw.decode("utf-8-sig"))
            if project.get("record_type") == "evidence_scope_manifest":
                validate_envelope(project, record_type="evidence_scope_manifest")
                original_scope = snapshot_policy.read(manifest["path"])
                if hashlib.sha256(original_scope).hexdigest() != manifest["file_sha256"]:
                    raise EvidenceError("stale", "Generated scope manifest changed since collection.", stale=True)
                if project["payload"].get("project_id") != bundle["project_id"] or project["payload"].get("scope_kind") != "application_generated_scope_manifest":
                    raise EvidenceError("project_mismatch", "Generated scope manifest payload is inconsistent.")
            elif source_policy:
                try:
                    original_project = source_policy.read(manifest["path"])
                except FileNotFoundError:
                    raise EvidenceError("stale", "Original project manifest is now missing.", stale=True) from None
                if hashlib.sha256(original_project).hexdigest() != manifest["file_sha256"]:
                    raise EvidenceError("stale", "Original project manifest changed since collection.", stale=True)
            actual_project = project.get("project_id") if project.get("record_type") == "evidence_scope_manifest" else project.get("id")
            if actual_project != bundle["project_id"]:
                raise EvidenceError("project_mismatch", "Project/scope manifest has a different project.")
            result.update(valid=True, completeness=payload["completeness"], bundle_id=bundle["record_id"],
                freshness="current" if approved_source_roots else "unavailable",
                bundle_content_sha256=bundle["content_sha256"], counts={"difference_rows": total_rows, "violated_rows": total_violated,
                    "counterexample_refs": len(payload["counterexample_refs"])}, evidence_level="experimentally_observed", formal_verification=False)
        except (ValueError, TypeError, KeyError, OSError, UnicodeError, AttributeError, OverflowError) as exc:
            if isinstance(exc, SourceChangedError) or getattr(exc, "stale", False):
                result["freshness"] = "stale"
            errors.append({"code": getattr(exc, "code", "validation_failed"), "message": str(exc)})
        return result
