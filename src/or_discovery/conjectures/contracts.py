"""Immutable JSON-backed data objects for evidence source closure only."""

from __future__ import annotations

from dataclasses import dataclass
import json

from ..optimization.base import canonical
from . import validation


@dataclass(frozen=True, slots=True)
class _Contract:
    _json: str

    def __post_init__(self):
        payload = validation.strict_json_loads(self._json)
        self._validate(payload)
        object.__setattr__(self, "_json", canonical(payload))

    @classmethod
    def from_dict(cls, value):
        validation._json_tree(value)
        return cls(canonical(value))

    def to_dict(self):
        return json.loads(self._json)

    @staticmethod
    def _validate(value):
        raise NotImplementedError


class ArtifactRef(_Contract):
    _validate = staticmethod(validation.validate_artifact)


class Locator(_Contract):
    _validate = staticmethod(validation.validate_locator)


class EvidenceRef(_Contract):
    _validate = staticmethod(validation.validate_evidence_ref)


class SourceObservation(_Contract):
    _validate = staticmethod(validation.validate_source_observation)


class Omission(_Contract):
    _validate = staticmethod(validation.validate_omission)


class EvidenceBundle(_Contract):
    _validate = staticmethod(validation.validate_bundle)

    @property
    def record_id(self):
        return self.to_dict()["record_id"]

    @property
    def project_id(self):
        return self.to_dict()["project_id"]

    @property
    def payload(self):
        return self.to_dict()["payload"]

    @property
    def content_sha256(self):
        return self.to_dict()["content_sha256"]
