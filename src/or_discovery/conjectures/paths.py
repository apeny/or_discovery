"""Approved local paths and stable byte snapshots for evidence closure.

The policy never parses or rewrites a source artifact.  Input checks and output
checks remain separate, including when a broad approved root also contains the
new output directory.  Hashes detect changed bytes; they are not signatures.
"""

from __future__ import annotations

import errno
import hashlib
import os
from pathlib import Path
import re
import stat


class SafetyError(ValueError):
    def __init__(self, message, code="unsafe_path"):
        super().__init__(message)
        self.code = code


class SourceChangedError(SafetyError):
    def __init__(self, message="Evidence source changed during or after its first observation."):
        super().__init__(message, "source_changed")


def _positive_integer(value, label):
    if type(value) is not int or value < 1:
        raise SafetyError(label + " must be a positive integer.", "limit_invalid")
    return value


def _path(value, *, absolute=False):
    try:
        raw = os.fspath(value)
    except TypeError:
        raise SafetyError("A local filesystem path is required.") from None
    if not isinstance(raw, str) or not raw.strip() or "\0" in raw:
        raise SafetyError("A non-empty local filesystem path is required.")
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", raw):
        raise SafetyError("URLs are not evidence filesystem paths.")
    # UNC/device namespaces introduce network access and Win32 alias semantics
    # outside the approved local-drive contract of this first implementation.
    if raw.startswith(("\\\\", "//")):
        raise SafetyError("UNC and device namespaces are not supported source roots.")
    candidate = Path(raw)
    if os.name == "nt" and candidate.drive and not candidate.is_absolute():
        raise SafetyError("Drive-relative Windows paths are ambiguous and not allowed.")
    if ".." in candidate.parts:
        raise SafetyError("Parent traversal is not allowed in evidence paths.")
    if absolute and not candidate.is_absolute():
        raise SafetyError("Evidence source paths must be absolute.")
    if os.name == "nt":
        reserved = {"CON", "PRN", "AUX", "NUL", *("COM"+str(i) for i in range(1, 10)), *("LPT"+str(i) for i in range(1, 10))}
        for part in candidate.parts:
            if part == candidate.anchor:
                continue
            if ":" in part or part.endswith((" ", ".")) or part.split(".")[0].upper() in reserved:
                raise SafetyError("Windows streams, device names and ambiguous trailing names are not allowed.")
    return candidate if candidate.is_absolute() else Path.cwd() / candidate


def _no_links(path):
    for component in reversed([path, *path.parents]):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            raise SafetyError("Evidence path metadata is unreadable.", "unreadable") from None
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            raise SafetyError("Symbolic links and reparse-point paths are not allowed.")


def _inside(path, root):
    # pathlib uses native Windows case-insensitive drive/path comparisons on
    # Windows, and will not treat another drive as a child of this root.
    return path == root or path.is_relative_to(root)


def _identity(info):
    # CPython 3.12 Windows can report creation time for Path.stat().st_ctime
    # and modification time for fstat().st_ctime.  They are not comparable.
    # File identity, byte length, mtime and two complete byte reads are used.
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


class SourcePolicy:
    def __init__(self, approved_source_roots, input_roots, output_root=None, *,
                 max_total_bytes=128*1024*1024, max_file_bytes=64*1024*1024):
        self.max_total_bytes = _positive_integer(max_total_bytes, "Total source byte limit")
        self.max_file_bytes = _positive_integer(max_file_bytes, "Per-file source byte limit")
        self.approved_source_roots, self._approved_aliases = self._roots(approved_source_roots, "approved source")
        self.input_roots, self._input_aliases = self._roots(input_roots, "input")
        for root in self.input_roots:
            if not any(_inside(root, allowed) for allowed in self.approved_source_roots):
                raise SafetyError("An input root is not contained in the approved source roots.")
        if output_root is None:
            self.output_root = None
            self._output_alias = None
        else:
            output = _path(output_root)
            self._output_alias = output
            _no_links(output)
            output = output.resolve()
            if any(_inside(output, root) or _inside(root, output) for root in self.input_roots):
                raise SafetyError("Output and actual input roots must be disjoint in both directions.")
            self.output_root = output
        self._observations = {}
        self.total_source_bytes = 0

    @staticmethod
    def _roots(values, label):
        if isinstance(values, (str, bytes, os.PathLike)):
            raise SafetyError("Provide an explicit list of " + label + " roots.")
        try:
            values = list(values)
        except TypeError:
            raise SafetyError("Provide an explicit list of " + label + " roots.") from None
        if not values:
            raise SafetyError("At least one " + label + " root is required.")
        roots, aliases = [], []
        for value in values:
            root = _path(value)
            aliases.append(root)
            _no_links(root)
            root = root.resolve()
            if root not in roots:
                roots.append(root)
        return tuple(roots), tuple(aliases)

    def source(self, value):
        candidate = _path(value, absolute=True)
        # Check lexical permission before touching metadata outside that scope.
        if not any(_inside(candidate, root) for root in (*self.approved_source_roots, *self._approved_aliases)):
            raise SafetyError("Evidence path is outside approved source roots.")
        if self.output_root is not None and any(_inside(candidate, root) for root in (self.output_root, self._output_alias)):
            raise SafetyError("Generated output is not an original evidence source.")
        _no_links(candidate)
        resolved = candidate.resolve()
        if not any(_inside(resolved, root) for root in self.approved_source_roots):
            raise SafetyError("Resolved evidence path escapes approved source roots.")
        if self.output_root is not None and _inside(resolved, self.output_root):
            raise SafetyError("Resolved evidence path enters generated outputs.")
        if not resolved.exists():
            if os.path.normcase(str(resolved)) in self._observations:
                raise SourceChangedError("An already observed evidence file is now missing.")
            raise FileNotFoundError(errno.ENOENT, "Evidence source file is missing", str(resolved))
        if not resolved.is_file():
            raise SafetyError("Evidence sources must be regular files.", "not_a_file")
        return resolved

    def output(self, value):
        if self.output_root is None:
            raise SafetyError("This read-only policy has no output root.")
        checked = _path(value)
        raw = os.fspath(value)
        supplied = Path(raw)
        # _path checks unnormalised traversal/Win32 ambiguity before resolving.
        candidate = checked if supplied.is_absolute() else _path(self.output_root / supplied)
        if _inside(candidate, self._output_alias):
            candidate = self.output_root / candidate.relative_to(self._output_alias)
        if not _inside(candidate, self.output_root):
            raise SafetyError("Output path escapes its isolated root.")
        _no_links(candidate)
        resolved = candidate.resolve()
        if not _inside(resolved, self.output_root):
            raise SafetyError("Resolved output escapes its isolated root.")
        return resolved

    def _read_once(self, path):
        _no_links(path)
        before = path.stat()
        if not stat.S_ISREG(before.st_mode):
            raise SafetyError("Evidence must be a regular file.", "not_a_file")
        if before.st_size > self.max_file_bytes:
            raise SafetyError("Evidence file exceeds the per-file byte limit.", "limit_exceeded")
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            if _identity(before) != _identity(opened):
                raise SourceChangedError()
            data = stream.read(self.max_file_bytes+1)
            after = os.fstat(stream.fileno())
        _no_links(path)
        current = path.stat()
        if len(data) > self.max_file_bytes:
            raise SafetyError("Evidence file exceeds the per-file byte limit.", "limit_exceeded")
        if _identity(opened) != _identity(after) or _identity(after) != _identity(current) or len(data) != after.st_size:
            raise SourceChangedError()
        return data, _identity(after)

    def read(self, value):
        path = self.source(value)
        key = os.path.normcase(str(path))
        size = path.stat().st_size
        previous = self._observations.get(key)
        if previous is not None and size != previous[1]:
            raise SourceChangedError()
        if previous is None and self.total_source_bytes + size > self.max_total_bytes:
            raise SafetyError("Evidence inputs exceed the total byte limit.", "limit_exceeded")
        try:
            data, before = self._read_once(path)
            self.source(path)
            checked, after = self._read_once(path)
            self.source(path)
            current = _identity(path.stat())
        except FileNotFoundError:
            raise SourceChangedError("Evidence disappeared during a stable-byte read.") from None
        observed = hashlib.sha256(data).hexdigest()
        if before != after or data != checked or current != after:
            raise SourceChangedError()
        if previous is not None and previous[0] != observed:
            raise SourceChangedError()
        if previous is None:
            if self.total_source_bytes + len(data) > self.max_total_bytes:
                raise SafetyError("Evidence inputs exceed the total byte limit.", "limit_exceeded")
            self._observations[key] = (observed, len(data))
            self.total_source_bytes += len(data)
        return data

    def snapshot(self, value, destination):
        output = self.output(destination)
        source = self.source(value)
        data = self.read(source)
        source_sha = hashlib.sha256(data).hexdigest()
        output.parent.mkdir(parents=True, exist_ok=True)
        output = self.output(output)
        with output.open("xb") as stream:
            stream.write(data)
            stream.flush()
        self.output(output)
        snapshot, _ = self._read_once(output)
        snapshot_sha = hashlib.sha256(snapshot).hexdigest()
        if snapshot_sha != source_sha or snapshot != data:
            raise SafetyError("Snapshot bytes do not match the source bytes.", "snapshot_hash_mismatch")
        # Detect changes between report parsing, copying and final source audit.
        checked = self.read(source)
        if hashlib.sha256(checked).hexdigest() != source_sha:
            raise SourceChangedError()
        return {"source_path": str(source), "source_sha256": source_sha,
                "snapshot_path": str(output), "snapshot_sha256": snapshot_sha, "data": data}
