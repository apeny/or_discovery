"""Actual source fingerprints and optional Git metadata; never invented commits."""

from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from ..agent_models import fingerprint
from ..optimization.base import digest


def read_git_revision(root):
    if not (root / ".git").exists() or not shutil.which("git"):
        return "unknown", "unknown"
    try:
        result = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "HEAD"], capture_output=True, text=True, timeout=5)
        revision = result.stdout.strip()
        if result.returncode or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
            return "unknown", "unknown"
        status = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=normal"], capture_output=True, text=True, timeout=5)
        return revision, bool(status.stdout) if status.returncode == 0 else "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown", "unknown"


def capture_provenance():
    package = Path(__file__).resolve().parents[1]
    paths = [*sorted((package / "optimization").glob("*.py")), *sorted((package / "experiments").glob("*.py"))]
    paths.extend(package / name for name in ("agent_models.py", "models.py", "storage.py", "errors.py"))
    files = {path.relative_to(package).as_posix(): fingerprint(path) for path in sorted(set(paths))}
    revision, dirty = read_git_revision(package.parents[1])
    return {"source_files": files, "source_tree_hash": digest(files), "code_revision": revision,
            "code_worktree_dirty": dirty, "python_version": platform.python_version(), "platform": platform.platform(),
            "float_mantissa_bits": sys.float_info.mant_dig, "random_seed_usage": "not_used; exact finite probability enumeration"}
