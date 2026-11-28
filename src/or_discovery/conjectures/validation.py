"""Strict, standard-library contracts for the Phase 1A evidence slice only.

Structure/hash validation is deliberately separate from filesystem/source
revalidation in evidence.py. No detector, experiment or LLM is invoked here.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path, PureWindowsPath
import re
from uuid import uuid4

from ..agent_models import identifier, now, timestamp
from ..optimization.base import canonical

MAX_JSON_BYTES = 64 * 1024 * 1024
MAX_JSON_DEPTH = 32
KINDS = {"experiment", "property_report", "counterexample"}
ENVELOPE_KEYS = {"schema_version", "record_type", "record_id", "project_id", "created_at", "content_sha256", "payload"}
BUNDLE_KEYS = {"bundle_id", "parent_bundle_ref", "collection_purpose", "research_question", "project_manifest",
    "experiment_refs", "property_report_refs", "counterexample_refs", "knowledge_graph_refs", "confirmed_material_refs",
    "refs", "model_hashes", "parameter_domain", "assumption_records", "collection_request_hash", "collector_version",
    "collector_source_hash", "selection_policy", "source_manifest", "omissions", "completeness", "freshness",
    "evidence_level", "formal_verification"}


def _fail(label, reason):
    raise ValueError(f"Invalid {label}: {reason}.")


def _obj(value, keys, label):
    if type(value) is not dict or set(value) != set(keys):
        _fail(label, "required/extra fields do not match the closed contract")
    return value


def _text(value, label, *, empty=False, limit=16000):
    if not isinstance(value, str) or (not empty and not value.strip()) or len(value) > limit or "\x00" in value:
        _fail(label, "expected bounded text")
    return value


def _literal(value, expected, label):
    if type(value) is not type(expected) or value != expected:
        _fail(label, "unexpected literal")


def _enum(value, allowed, label):
    if type(value) is not str or value not in allowed:
        _fail(label, "unknown value")


def _integer(value, label, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        _fail(label, "expected integer within bounds (boolean is not an integer)")
    return value


def _sha(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        _fail(label, "expected lowercase SHA256")
    return value


def _uuid(value, label):
    try:
        identifier(value)
    except (ValueError, TypeError, AttributeError):
        _fail(label, "expected canonical UUID")
    return value


def _time(value, label):
    _text(value, label)
    try:
        timestamp(value)
    except (ValueError, TypeError, OverflowError):
        _fail(label, "expected timezone-aware ISO timestamp")


def _array(value, label, minimum=0, maximum=12000, *, unique=False):
    if type(value) is not list or not minimum <= len(value) <= maximum:
        _fail(label, "expected list within explicit count limit")
    if unique and len({canonical_hash(item) for item in value}) != len(value):
        _fail(label, "duplicate entries")
    return value


def _refid(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"e:[0-9a-f]{64}", value):
        _fail(label, "expected host-derived e:SHA256 reference")
    return value


def _json_tree(value, *, depth=0):
    if depth > MAX_JSON_DEPTH:
        _fail("JSON", "maximum nesting depth exceeded")
    kind = type(value)
    if value is None or kind in (str, bool, int):
        return
    if kind is float:
        if not math.isfinite(value):
            _fail("JSON", "nonfinite number")
        return
    if kind is list:
        for item in value:
            _json_tree(item, depth=depth+1)
        return
    if kind is dict and all(type(key) is str for key in value):
        for item in value.values():
            _json_tree(item, depth=depth+1)
        return
    _fail("JSON", "non-JSON object or non-string key")


def canonical_hash(value):
    """Hash JSON semantic content using the frozen project's canonical encoder."""
    _json_tree(value)
    try:
        return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()
    except (UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("Invalid JSON canonical encoding.") from exc


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024*1024), b""):
            digest.update(block)
    return digest.hexdigest()


def strict_json_loads(value, *, max_bytes=MAX_JSON_BYTES):
    """Reject duplicate keys, nonfinite values, trailing data and deep JSON."""
    _integer(max_bytes, "max_bytes", 1, 128*1024*1024)
    if isinstance(value, bytes):
        if len(value) > max_bytes:
            _fail("JSON", "byte limit exceeded")
        try:
            value = value.decode("utf-8-sig")
        except UnicodeError:
            _fail("JSON", "invalid UTF-8")
    if not isinstance(value, str):
        _fail("JSON", "expected text or UTF-8 bytes")
    try:
        if len(value.encode("utf-8")) > max_bytes:
            _fail("JSON", "byte limit exceeded")
    except UnicodeError:
        _fail("JSON", "invalid Unicode")
    # Count outside strings before json.loads can recurse into hostile inputs.
    depth, quoted, escaped = 0, False, False
    for character in value:
        if quoted:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                quoted = False
        elif character == '"':
            quoted = True
        elif character in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                _fail("JSON", "maximum nesting depth exceeded")
        elif character in "]}":
            depth -= 1
    def pairs(items):
        result = {}
        for key, item in items:
            if key in result:
                _fail("JSON", "duplicate object key")
            result[key] = item
        return result
    def invalid_constant(_):
        _fail("JSON", "nonfinite literal")
    try:
        result = json.loads(value, object_pairs_hook=pairs, parse_constant=invalid_constant)
        _json_tree(result)
    except (UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("Invalid JSON input.") from exc
    return result


def _pointer_tokens(pointer):
    _text(pointer, "JSON pointer", empty=True)
    if pointer == "":
        return []
    if not pointer.startswith("/") or re.search(r"~(?:[^01]|$)", pointer):
        _fail("JSON pointer", "invalid RFC6901 syntax")
    return [token.replace("~1", "/").replace("~0", "~") for token in pointer[1:].split("/")]


def resolve_pointer(payload, pointer):
    current = payload
    for token in _pointer_tokens(pointer):
        if type(current) is dict and token in current:
            current = current[token]
        elif type(current) is list and re.fullmatch(r"0|[1-9][0-9]*", token) and int(token) < len(current):
            current = current[int(token)]
        else:
            _fail("JSON pointer", "location does not exist")
    return current


def _fact(value, label, validator=_text):
    if type(value) is not dict:
        _fail(label, "expected known/unknown fact")
    if value.get("knowledge") == "known":
        _obj(value, {"knowledge", "value"}, label)
        validator(value["value"], label+".value")
    elif value.get("knowledge") == "unknown":
        _obj(value, {"knowledge", "reason"}, label)
        _text(value["reason"], label+".reason")
    else:
        _fail(label, "unknown knowledge status")


def validate_artifact(value):
    _obj(value, {"path", "file_sha256", "snapshot_path", "snapshot_file_sha256", "media_type", "hash_kind"}, "ArtifactRef")
    for key in ("path", "snapshot_path"):
        path = _text(value[key], "ArtifactRef."+key)
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", path) or ".." in PureWindowsPath(path).parts:
            _fail("ArtifactRef", "URL or traversal is not a local artifact")
        if not (Path(path).is_absolute() or PureWindowsPath(path).is_absolute()):
            _fail("ArtifactRef", "path must be absolute")
    _sha(value["file_sha256"], "ArtifactRef.file_sha256")
    _sha(value["snapshot_file_sha256"], "ArtifactRef.snapshot_file_sha256")
    if value["file_sha256"] != value["snapshot_file_sha256"]:
        _fail("ArtifactRef", "byte-preserving snapshot hash differs")
    _literal(value["media_type"], "application/json", "ArtifactRef.media_type")
    _literal(value["hash_kind"], "file_bytes", "ArtifactRef.hash_kind")
    return value


def validate_locator(value):
    _obj(value, {"json_pointer", "line_start", "line_end", "page_start", "page_end", "description"}, "Locator")
    if value["json_pointer"] is not None:
        _pointer_tokens(value["json_pointer"])
    for first, last in (("line_start", "line_end"), ("page_start", "page_end")):
        if value[first] is None and value[last] is None:
            continue
        _integer(value[first], "Locator."+first, 1)
        _integer(value[last], "Locator."+last, value[first])
    if value["json_pointer"] is None and value["line_start"] is None and value["page_start"] is None:
        _fail("Locator", "at least one location is required")
    _text(value["description"], "Locator.description")
    return value


def make_ref_id(project_id, kind, original_id, content_hash, locator):
    _uuid(project_id, "project_id")
    _enum(kind, KINDS, "source kind")
    _uuid(original_id, "original source ID")
    _sha(content_hash, "selected content hash")
    validate_locator(locator)
    return "e:"+canonical_hash({"project_id": project_id, "kind": kind, "original_id": original_id,
                                "content_hash": content_hash, "locator": locator})


def validate_evidence_ref(value):
    _obj(value, {"ref_id", "kind", "project_id", "artifact", "locator", "selected_payload_sha256", "evidence_level", "proof_status",
                 "license", "repository_url", "commit_hash", "parent_ref_ids", "binding"}, "EvidenceRef")
    _refid(value["ref_id"], "EvidenceRef.ref_id")
    _enum(value["kind"], KINDS, "EvidenceRef.kind")
    _uuid(value["project_id"], "EvidenceRef.project_id")
    validate_artifact(value["artifact"])
    validate_locator(value["locator"])
    if value["locator"]["json_pointer"] is None or any(value["locator"][key] is not None for key in ("line_start", "line_end", "page_start", "page_end")):
        _fail("EvidenceRef.locator", "Phase 1A verifies JSON pointers only; unverified line/page claims are not admitted")
    _sha(value["selected_payload_sha256"], "EvidenceRef.selected_payload_sha256")
    _literal(value["evidence_level"], "experimentally_observed", "EvidenceRef.evidence_level")
    _literal(value["proof_status"], "not-applicable", "EvidenceRef.proof_status")
    for key in ("license", "repository_url", "commit_hash"):
        _fact(value[key], "EvidenceRef."+key)
    for parent in _array(value["parent_ref_ids"], "EvidenceRef.parent_ref_ids", maximum=32, unique=True):
        _refid(parent, "parent_ref_id")
    binding = value["binding"]
    kind = value["kind"]
    if kind == "experiment":
        _obj(binding, {"kind", "experiment_id", "source_schema_version", "model_id", "model_version", "model_hash", "result_hash"}, "experiment binding")
        original = _uuid(binding["experiment_id"], "experiment_id")
        _literal(binding["source_schema_version"], 1, "source_schema_version")
        for key in ("model_id", "model_version"):
            _text(binding[key], key)
        for key in ("model_hash", "result_hash"):
            _sha(binding[key], key)
        if value["parent_ref_ids"]:
            _fail("experiment reference", "root experiment cannot have a parent")
    elif kind == "property_report":
        _obj(binding, {"kind", "property_id", "source_schema_version", "model_hashes"}, "property report binding")
        original = _uuid(binding["property_id"], "property_id")
        _literal(binding["source_schema_version"], 1, "source_schema_version")
        for item in _array(binding["model_hashes"], "model_hashes", 1, 100):
            _sha(item, "model_hash")
        if not value["parent_ref_ids"]:
            _fail("property report reference", "experiment parents are required")
    else:
        _obj(binding, {"kind", "property_id", "row_index", "experiment_id", "model_hash", "row_sha256"}, "counterexample binding")
        original = _uuid(binding["property_id"], "property_id")
        _uuid(binding["experiment_id"], "experiment_id")
        _integer(binding["row_index"], "row_index", maximum=99999)
        _sha(binding["model_hash"], "model_hash")
        _sha(binding["row_sha256"], "row_sha256")
        if binding["row_sha256"] != value["selected_payload_sha256"]:
            _fail("counterexample reference", "selected payload and row hash disagree")
        if value["locator"]["json_pointer"] != "/difference_values/"+str(binding["row_index"]):
            _fail("counterexample reference", "exact original row pointer is required")
        if len(value["parent_ref_ids"]) != 2:
            _fail("counterexample reference", "one report and one experiment parent are required")
    _literal(binding["kind"], kind, "binding.kind")
    if kind != "counterexample" and value["locator"]["json_pointer"] != "":
        _fail("source reference", "Phase 1A preserves the entire source record")
    expected = make_ref_id(value["project_id"], kind, original, value["selected_payload_sha256"], value["locator"])
    if value["ref_id"] != expected:
        _fail("EvidenceRef", "RefID does not match deterministic source identity")
    return value


def validate_source_observation(value):
    _obj(value, {"ref_id", "original_location", "source_identity", "hash_kind", "observed_at", "expected_sha256", "observed_sha256", "snapshot_sha256", "status"}, "SourceObservation")
    _refid(value["ref_id"], "SourceObservation.ref_id")
    for key in ("original_location", "source_identity"):
        _text(value[key], "SourceObservation."+key)
    _literal(value["hash_kind"], "file_bytes", "SourceObservation.hash_kind")
    _time(value["observed_at"], "SourceObservation.observed_at")
    for key in ("expected_sha256", "observed_sha256", "snapshot_sha256"):
        _sha(value[key], "SourceObservation."+key)
    _enum(value["status"], {"current", "stale"}, "SourceObservation.status")
    if value["status"] == "current" and len({value["expected_sha256"], value["observed_sha256"], value["snapshot_sha256"]}) != 1:
        _fail("SourceObservation", "current source hashes disagree")
    return value


def validate_omission(value):
    _obj(value, {"requested_source", "source_kind", "reason_code", "details", "expected_hash", "observed_hash", "critical"}, "Omission")
    for key in ("requested_source", "source_kind", "details"):
        _text(value[key], "Omission."+key)
    _enum(value["reason_code"], {"missing", "unreadable", "stale", "unknown_project", "unconfirmed", "unanchored", "unsupported", "limit", "excluded_by_request"}, "Omission.reason_code")
    for key in ("expected_hash", "observed_hash"):
        _fact(value[key], "Omission."+key, _sha)
    if type(value["critical"]) is not bool:
        _fail("Omission.critical", "expected boolean")
    return value


def validate_envelope(value, *, record_type=None):
    _obj(value, ENVELOPE_KEYS, "record envelope")
    _literal(value["schema_version"], 1, "schema_version")
    _text(value["record_type"], "record_type")
    if record_type is not None:
        _literal(value["record_type"], record_type, "record_type")
    _uuid(value["record_id"], "record_id")
    _uuid(value["project_id"], "project_id")
    _time(value["created_at"], "created_at")
    _sha(value["content_sha256"], "content_sha256")
    if type(value["payload"]) is not dict:
        _fail("payload", "expected object")
    expected = canonical_hash({key: item for key, item in value.items() if key != "content_sha256"})
    if expected != value["content_sha256"]:
        _fail("record envelope", "canonical content SHA256 mismatch")
    return value


def make_record(record_type, project_id, payload, record_id=None):
    _text(record_type, "record_type")
    _uuid(project_id, "project_id")
    _json_tree(payload)
    if type(payload) is not dict:
        _fail("payload", "expected object")
    record = {"schema_version": 1, "record_type": record_type, "record_id": identifier(record_id) if record_id is not None else str(uuid4()),
              "project_id": project_id, "created_at": now(), "payload": payload}
    record["content_sha256"] = canonical_hash(record)
    return strict_json_loads(canonical(record))


def _validate_domain(value, experiment_refs):
    _obj(value, {"tested_points", "proposed_domain", "domain_kind", "varying_axes", "compatibility", "extrapolation"}, "ParameterDomain")
    _literal(value["proposed_domain"], None, "proposed_domain")
    _literal(value["domain_kind"], "finite_tested_points", "domain_kind")
    for axis in _array(value["varying_axes"], "varying_axes", maximum=12, unique=True):
        _text(axis, "varying axis")
    points = {}
    for point in _array(value["tested_points"], "tested_points", 1, 100):
        _obj(point, {"experiment_ref_id", "model_hash", "configuration"}, "ParameterPoint")
        refid = _refid(point["experiment_ref_id"], "experiment_ref_id")
        if refid not in experiment_refs or refid in points:
            _fail("ParameterPoint", "unknown or duplicate experiment reference")
        _sha(point["model_hash"], "model_hash")
        if point["model_hash"] != experiment_refs[refid]["binding"]["model_hash"]:
            _fail("ParameterPoint", "model hash differs from its experiment")
        if type(point["configuration"]) is not dict:
            _fail("ParameterPoint.configuration", "expected original configuration object")
        _json_tree(point["configuration"])
        points[refid] = point
    if set(points) != set(experiment_refs):
        _fail("ParameterDomain", "every experiment requires its actual parameter point")
    compatibility = value["compatibility"]
    _obj(compatibility, {"status", "groups", "reason"}, "Compatibility")
    _enum(compatibility["status"], {"compatible", "partitioned", "incompatible"}, "Compatibility.status")
    _text(compatibility["reason"], "Compatibility.reason")
    grouped, group_ids = set(), set()
    groups = _array(compatibility["groups"], "Compatibility.groups", 1, 100)
    for group in groups:
        _obj(group, {"group_id", "experiment_ref_ids", "fixed_condition_hash", "varying_axes"}, "Compatibility group")
        _text(group["group_id"], "group_id")
        if group["group_id"] in group_ids:
            _fail("Compatibility", "duplicate group identifier")
        group_ids.add(group["group_id"])
        _sha(group["fixed_condition_hash"], "fixed_condition_hash")
        for axis in _array(group["varying_axes"], "group varying_axes", maximum=12, unique=True):
            _text(axis, "varying axis")
        for refid in _array(group["experiment_ref_ids"], "group experiment_ref_ids", 1, 100, unique=True):
            if refid not in experiment_refs or refid in grouped:
                _fail("Compatibility", "unknown or multiply grouped experiment")
            grouped.add(refid)
    if grouped != set(experiment_refs):
        _fail("Compatibility", "groups must cover all experiments")
    if compatibility["status"] == "compatible" and len(groups) != 1:
        _fail("Compatibility", "compatible evidence has one fixed-condition group")
    _obj(value["extrapolation"], {"proposed", "reason", "verified"}, "extrapolation")
    _literal(value["extrapolation"]["proposed"], False, "extrapolation.proposed")
    _literal(value["extrapolation"]["reason"], None, "extrapolation.reason")
    _literal(value["extrapolation"]["verified"], False, "extrapolation.verified")


def validate_bundle(value):
    validate_envelope(value, record_type="evidence_bundle")
    payload = _obj(value["payload"], BUNDLE_KEYS, "EvidenceBundle payload")
    _literal(payload["bundle_id"], value["record_id"], "bundle_id")
    _literal(payload["parent_bundle_ref"], None, "parent_bundle_ref")
    _literal(payload["collection_purpose"], "generation", "collection_purpose")
    _obj(payload["research_question"], {"question_id", "text", "origin", "session_id", "turn_id"}, "research_question")
    question = payload["research_question"]
    _uuid(question["question_id"], "question_id")
    _text(question["text"], "research_question.text")
    _literal(question["origin"], "user", "research_question.origin")
    _literal(question["session_id"], None, "research_question.session_id")
    _literal(question["turn_id"], None, "research_question.turn_id")
    validate_artifact(payload["project_manifest"])
    for field in ("knowledge_graph_refs", "confirmed_material_refs", "assumption_records"):
        _literal(payload[field], [], field)
    _sha(payload["collection_request_hash"], "collection_request_hash")
    _text(payload["collector_version"], "collector_version")
    _sha(payload["collector_source_hash"], "collector_source_hash")
    _literal(payload["evidence_level"], "experimentally_observed", "evidence_level")
    _literal(payload["formal_verification"], False, "formal_verification")
    _obj(payload["selection_policy"], {"policy_id", "include_contradictions", "default_period_scope"}, "selection_policy")
    _text(payload["selection_policy"]["policy_id"], "policy_id")
    _literal(payload["selection_policy"]["include_contradictions"], True, "include_contradictions")
    _literal(payload["selection_policy"]["default_period_scope"], "decision_periods_only", "default_period_scope")
    _enum(payload["completeness"], {"complete_for_explicit_request", "partial", "failed"}, "completeness")
    _enum(payload["freshness"], {"current", "stale", "unavailable"}, "freshness")
    refs = {}
    for ref in _array(payload["refs"], "refs", 2, 12000):
        validate_evidence_ref(ref)
        if ref["project_id"] != value["project_id"] or ref["ref_id"] in refs:
            _fail("EvidenceBundle", "duplicate reference or different project")
        refs[ref["ref_id"]] = ref
    for field, kind, low, high in (("experiment_refs", "experiment", 1, 100), ("property_report_refs", "property_report", 1, 1000), ("counterexample_refs", "counterexample", 0, 10000)):
        selected = _array(payload[field], field, low, high, unique=True)
        expected = {refid for refid, ref in refs.items() if ref["kind"] == kind}
        if set(selected) != expected:
            _fail(field, "category must contain exactly its referenced source objects")
    for ref in refs.values():
        parents = ref["parent_ref_ids"]
        if any(parent not in refs for parent in parents):
            _fail("EvidenceBundle", "dangling parent reference")
        if ref["kind"] == "property_report":
            if any(refs[parent]["kind"] != "experiment" for parent in parents):
                _fail("property report parents", "only actual experiment parents are allowed")
            if set(ref["binding"]["model_hashes"]) != {refs[parent]["binding"]["model_hash"] for parent in parents}:
                _fail("property report parents", "model hashes disagree")
        elif ref["kind"] == "counterexample":
            kinds = {refs[parent]["kind"] for parent in parents}
            if kinds != {"experiment", "property_report"}:
                _fail("counterexample parents", "one original report and experiment are required")
            experiment = next(refs[p] for p in parents if refs[p]["kind"] == "experiment")
            report = next(refs[p] for p in parents if refs[p]["kind"] == "property_report")
            if (experiment["binding"]["experiment_id"] != ref["binding"]["experiment_id"] or
                experiment["binding"]["model_hash"] != ref["binding"]["model_hash"] or
                report["binding"]["property_id"] != ref["binding"]["property_id"] or experiment["ref_id"] not in report["parent_ref_ids"]):
                _fail("counterexample parents", "original report/experiment linkage differs")
            if ref["artifact"] != report["artifact"]:
                _fail("counterexample artifact", "must locate the original report snapshot")
    experiments = {key: item for key, item in refs.items() if item["kind"] == "experiment"}
    hashes = _array(payload["model_hashes"], "model_hashes", 1, 100, unique=True)
    for digest in hashes:
        _sha(digest, "model_hash")
    if set(hashes) != {ref["binding"]["model_hash"] for ref in experiments.values()}:
        _fail("model_hashes", "must preserve the actual experiment hash union")
    _validate_domain(payload["parameter_domain"], experiments)
    observed = {}
    for observation in _array(payload["source_manifest"], "source_manifest", 1, 12000):
        validate_source_observation(observation)
        refid = observation["ref_id"]
        if refid not in refs or refid in observed:
            _fail("source_manifest", "unknown or duplicate reference")
        artifact = refs[refid]["artifact"]
        if observation["original_location"] != artifact["path"] or observation["snapshot_sha256"] != artifact["snapshot_file_sha256"]:
            _fail("source_manifest", "artifact location/snapshot hash differs")
        if observation["status"] == "current" and observation["observed_sha256"] != artifact["file_sha256"]:
            _fail("source_manifest", "observed original hash differs")
        observed[refid] = observation
    if set(observed) != set(refs):
        _fail("source_manifest", "every source reference requires an observation")
    for omission in _array(payload["omissions"], "omissions", maximum=12000):
        validate_omission(omission)
    if payload["freshness"] == "current" and any(item["status"] != "current" for item in observed.values()):
        _fail("freshness", "stale source cannot be marked current")
    if payload["completeness"] == "complete_for_explicit_request" and (payload["freshness"] != "current" or payload["omissions"] or payload["parameter_domain"]["compatibility"]["status"] == "incompatible"):
        _fail("completeness", "unresolved evidence cannot be marked complete")
    return value
