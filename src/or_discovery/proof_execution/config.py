"""M4.6 limits, read centrally; no credentials are needed or forwarded."""
from dataclasses import dataclass
import math
import os
from pathlib import Path

from ..config import read_env_file
from ..errors import ConfigurationError


@dataclass(frozen=True, slots=True)
class ExecutionSettings:
    max_proof_bytes: int = 65536
    max_package_bytes: int = 2 * 1024 * 1024
    verification_timeout: float = 30.0
    max_wait_seconds: float = 30.0
    poll_interval: float = 0.1

    def __post_init__(self):
        for value, limit in ((self.max_proof_bytes, 65536),
                             (self.max_package_bytes, 16 * 1024 * 1024)):
            if type(value) is not int or not 0 < value <= limit:
                raise ValueError("Invalid proof execution byte limit")
        for value, limit in ((self.verification_timeout, 120),
                             (self.max_wait_seconds, 120), (self.poll_interval, 1)):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("Invalid proof execution time limit")
            if not math.isfinite(value) or not 0 < value <= limit:
                raise ValueError("Invalid proof execution time limit")


def load_settings(*, environ=None, env_file=Path(".env")):
    try:
        values = read_env_file(Path(env_file)) if env_file is not None else {}
    except ConfigurationError:
        raise ValueError("Invalid proof execution configuration") from None
    values.update(os.environ if environ is None else environ)
    fields = {
        "max_proof_bytes": ("OR_DISCOVERY_PROOF_MAX_BYTES", int),
        "max_package_bytes": ("OR_DISCOVERY_PROOF_PACKAGE_MAX_BYTES", int),
        "verification_timeout": ("OR_DISCOVERY_PROOF_TIMEOUT_SECONDS", float),
        "max_wait_seconds": ("OR_DISCOVERY_PROOF_MAX_WAIT_SECONDS", float),
        "poll_interval": ("OR_DISCOVERY_PROOF_POLL_SECONDS", float),
    }
    try:
        return ExecutionSettings(**{field: cast(values[name]) for field, (name, cast) in fields.items()
                                    if name in values})
    except (TypeError, ValueError):
        raise ValueError("Invalid proof execution configuration") from None
