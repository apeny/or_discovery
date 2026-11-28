from pathlib import Path
import platform
import sys

from ..agent_models import fingerprint
from ..optimization.base import digest


def discovery_provenance():
    root = Path(__file__).parent
    files = {path.name: fingerprint(path) for path in sorted(root.glob("*.py"))}
    return {"engine_version": "1.0.0", "source_files": files, "source_tree_hash": digest(files),
            "python_version": platform.python_version(), "float_mantissa_bits": sys.float_info.mant_dig,
            "formal_verification": False}
