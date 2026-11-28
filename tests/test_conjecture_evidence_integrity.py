"""Filesystem invariants for Phase 1A evidence bytes, not numerical experiments."""

import hashlib
import os
from pathlib import Path
import stat
from types import SimpleNamespace
from unittest.mock import patch

from or_discovery.conjectures.paths import SafetyError, SourceChangedError, SourcePolicy
from tests.helpers import FileTestCase


class EvidencePathIntegrityTests(FileTestCase):
    def setUp(self):
        super().setUp()
        self.input_root = self.root / "inputs"
        self.input_root.mkdir()
        self.output_root = self.root / "output"
        self.source = self.input_root / "record.json"
        self.source.write_bytes(b'{\r\n "value": 1\r\n}\r\n')

    def policy(self, **kwargs):
        return SourcePolicy([self.input_root], [self.input_root], self.output_root, **kwargs)

    def test_snapshot_preserves_exact_original_bytes_and_both_hashes(self):
        before = self.source.read_bytes()
        destination = self.output_root / "snapshots" / "record.json"
        result = self.policy().snapshot(self.source, destination)
        expected = hashlib.sha256(before).hexdigest()
        self.assertEqual(result["data"], before)
        self.assertEqual(result["source_sha256"], expected)
        self.assertEqual(result["snapshot_sha256"], expected)
        self.assertEqual(destination.read_bytes(), before)
        self.assertEqual(self.source.read_bytes(), before)

    def test_existing_snapshot_is_never_replaced(self):
        destination = self.output_root / "existing.json"
        destination.parent.mkdir()
        destination.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.policy().snapshot(self.source, destination)
        self.assertEqual(destination.read_bytes(), b"keep")

    def test_sources_must_be_absolute_and_approved(self):
        outside = self.root / "outside.json"
        outside.write_bytes(b"other")
        for path in (outside, Path("record.json"), "https://example.invalid/record.json", "file:///C:/record.json"):
            with self.subTest(path=str(path)), self.assertRaises(SafetyError):
                self.policy().source(path)

    def test_traversal_is_rejected_even_if_it_returns_inside_root(self):
        path = self.input_root / "other" / ".." / "record.json"
        with self.assertRaises(SafetyError):
            self.policy().source(path)
        with self.assertRaises(SafetyError):
            self.policy().output("snapshots/../record.json")

    def test_output_must_not_contain_or_be_inside_actual_input_root(self):
        for path in (self.input_root, self.input_root / "output", self.root):
            with self.subTest(path=str(path)), self.assertRaises(SafetyError):
                SourcePolicy([self.input_root], [self.input_root], path)

    def test_broad_permission_root_does_not_make_output_readable_as_input(self):
        policy = SourcePolicy([self.root], [self.input_root], self.output_root)
        self.output_root.mkdir()
        generated = self.output_root / "generated.json"
        generated.write_bytes(b"output")
        with self.assertRaises(SafetyError):
            policy.source(generated)

    def test_output_path_cannot_escape_output_root(self):
        with self.assertRaises(SafetyError):
            self.policy().output(self.root / "elsewhere.json")
        self.assertFalse(self.output_root.exists())

    def test_read_only_policy_creates_nothing(self):
        policy = SourcePolicy([self.input_root], [self.input_root], None)
        self.assertEqual(policy.read(self.source), self.source.read_bytes())
        with self.assertRaises(SafetyError):
            policy.output("snapshot.json")
        with self.assertRaises(SafetyError):
            policy.snapshot(self.source, self.output_root / "snapshot.json")
        self.assertFalse(self.output_root.exists())

    def test_changed_file_since_first_read_is_stale(self):
        policy = self.policy()
        policy.read(self.source)
        self.source.write_bytes(b'{"value":2}')
        with self.assertRaises(SourceChangedError):
            policy.read(self.source)

    def test_change_during_read_is_stale(self):
        policy = self.policy()
        original = policy._read_once
        calls = 0

        def change_after_read(path):
            nonlocal calls
            result = original(path)
            calls += 1
            if calls == 1:
                self.source.write_bytes(b'{"value":2}')
            return result

        with patch.object(policy, "_read_once", side_effect=change_after_read):
            with self.assertRaises(SourceChangedError):
                policy.read(self.source)

    def test_disappearance_during_read_is_stale_not_an_initial_missing_file(self):
        policy = self.policy()
        original = policy._read_once
        moved = self.input_root / "moved.json"

        def move_after_read(path):
            result = original(path)
            if not moved.exists():
                self.source.rename(moved)
            return result

        with patch.object(policy, "_read_once", side_effect=move_after_read):
            with self.assertRaises(SourceChangedError):
                policy.read(self.source)

    def test_disappearance_after_observation_is_stale(self):
        policy = self.policy()
        policy.read(self.source)
        self.source.rename(self.input_root / "moved.json")
        with self.assertRaises(SourceChangedError):
            policy.read(self.source)

    def test_snapshot_corruption_is_detected(self):
        policy = self.policy()
        destination = self.output_root / "snapshot.json"
        original = policy._read_once

        def corrupt_snapshot(path):
            if Path(path).resolve() == destination.resolve():
                destination.write_bytes(b"corrupted")
            return original(path)

        with patch.object(policy, "_read_once", side_effect=corrupt_snapshot):
            with self.assertRaises(SafetyError):
                policy.snapshot(self.source, destination)
        self.assertEqual(self.source.read_bytes(), b'{\r\n "value": 1\r\n}\r\n')

    def test_source_change_after_snapshot_copy_is_stale(self):
        policy = self.policy()
        destination = self.output_root / "snapshot.json"
        original = policy._read_once

        def change_source_after_snapshot_read(path):
            result = original(path)
            if Path(path).resolve() == destination.resolve():
                self.source.write_bytes(b"changed after copy")
            return result

        with patch.object(policy, "_read_once", side_effect=change_source_after_snapshot_read):
            with self.assertRaises(SourceChangedError):
                policy.snapshot(self.source, destination)

    def test_unique_source_byte_budget_and_file_limit(self):
        size = len(self.source.read_bytes())
        policy = self.policy(max_total_bytes=size)
        self.assertEqual(policy.read(self.source), policy.read(self.source))
        second = self.input_root / "second.json"
        second.write_bytes(b"x")
        with self.assertRaises(SafetyError):
            policy.read(second)
        with self.assertRaises(SafetyError):
            self.policy(max_file_bytes=size-1).read(self.source)
        for limit in (True, 0, -1):
            with self.assertRaises(SafetyError):
                self.policy(max_total_bytes=limit)

    def test_windows_case_is_same_source_and_other_drive_rejected(self):
        if os.name != "nt":
            self.skipTest("Windows case/drive semantics are not available on this platform")
        policy = self.policy()
        self.assertEqual(policy.read(str(self.source).swapcase()), self.source.read_bytes())
        other_drive = "Z:" if self.source.drive.upper() != "Z:" else "Y:"
        with self.assertRaises(SafetyError):
            policy.source(other_drive + "\\outside\\record.json")

    def test_path_and_descriptor_ctime_variance_does_not_falsify_byte_stability(self):
        actual_stat = Path.stat

        def changed_ctime(path, *args, **kwargs):
            info = actual_stat(path, *args, **kwargs)
            if path.name != self.source.name:
                return info
            return SimpleNamespace(st_dev=info.st_dev, st_ino=info.st_ino, st_mode=info.st_mode,
                                   st_size=info.st_size, st_mtime_ns=info.st_mtime_ns,
                                   st_ctime_ns=info.st_ctime_ns+1000000)

        with patch.object(Path, "stat", changed_ctime):
            self.assertEqual(self.policy().read(self.source), self.source.read_bytes())

    def test_windows_alternate_streams_and_device_names_are_rejected(self):
        if os.name != "nt":
            self.skipTest("Windows namespace syntax is not available on this platform")
        for path in (str(self.source)+":stream", "\\\\?\\"+str(self.source), str(self.input_root / "CON.json")):
            with self.subTest(path=path), self.assertRaises(SafetyError):
                self.policy().source(path)
        with self.assertRaises(SafetyError):
            SourcePolicy(["D:relative"], ["D:relative"], None)

    def test_symlink_escape_is_rejected_if_platform_allows_creation(self):
        outside = self.root / "outside.json"
        outside.write_bytes(b"outside")
        link = self.input_root / "link.json"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("Symlink creation unavailable: " + type(exc).__name__)
        with self.assertRaises(SafetyError):
            self.policy().source(link)

    def test_reparse_attribute_is_treated_as_a_link(self):
        fake = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
        real_lstat = Path.lstat

        def marked(path, *args, **kwargs):
            return fake if path == self.source else real_lstat(path, *args, **kwargs)

        with patch.object(Path, "lstat", marked):
            with self.assertRaises(SafetyError):
                self.policy().source(self.source)
