"""Automated tests for Case Study 03: Digital Evidence Intake & Custody Register."""

import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evidence_register import (
    AppendOnlyViolationError,
    CustodyRegister,
    DuplicateIDError,
    EvidenceFileError,
    MalformedRecordError,
    NotFoundError,
)


class CustodyRegisterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data_dir = self.root / "data"
        self.reg = CustodyRegister(self.data_dir)

        self.sample_file = self.root / "sample.txt"
        self.sample_file.write_bytes(b"synthetic forensic sample payload\n")
        self.expected_sha256 = hashlib.sha256(
            b"synthetic forensic sample payload\n"
        ).hexdigest()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_register_case_evidence_and_search(self) -> None:
        self.reg.register_case("C-100", "Dept A", "Test device intake")
        item = self.reg.register_evidence("E-100", "C-100", self.sample_file)
        self.assertEqual(item.recorded_hash, self.expected_sha256)
        self.assertEqual(item.file_size, len(b"synthetic forensic sample payload\n"))

        by_case = self.reg.search_by_case_id("C-100")
        self.assertEqual(by_case["case"].case_id, "C-100")
        self.assertEqual(len(by_case["evidence_items"]), 1)

        by_ev = self.reg.search_by_evidence_id("E-100")
        self.assertEqual(by_ev["evidence_item"].evidence_id, "E-100")
        self.assertEqual(by_ev["case"].submitted_by, "Dept A")

    def test_missing_file_raises_clear_error(self) -> None:
        self.reg.register_case("C-101", "Dept B", "Missing file test")
        missing = self.root / "does_not_exist.bin"
        with self.assertRaises(EvidenceFileError) as ctx:
            self.reg.register_evidence("E-101", "C-101", missing)
        self.assertIn("not found", str(ctx.exception).lower())

        # Also check verification after an originally valid file is deleted
        self.reg.register_evidence("E-102", "C-101", self.sample_file)
        self.sample_file.unlink()
        with self.assertRaises(EvidenceFileError) as ctx2:
            self.reg.verify_evidence_hash("E-102")
        self.assertIn("not found", str(ctx2.exception).lower())

    def test_changed_file_triggers_hash_mismatch(self) -> None:
        self.reg.register_case("C-102", "Dept C", "Tamper detection test")
        self.reg.register_evidence("E-103", "C-102", self.sample_file)

        # Unchanged file matches
        ok = self.reg.verify_evidence_hash("E-103")
        self.assertTrue(ok["matches"])

        # Modify a single byte in the sample file
        self.sample_file.write_bytes(b"synthetic forensic sample payload!\n")
        bad = self.reg.verify_evidence_hash("E-103")
        self.assertFalse(bad["matches"])
        self.assertNotEqual(bad["recorded_hash"], bad["current_hash"])

        report = self.reg.generate_custody_report("E-103")
        self.assertIn("MISMATCH", report)

    def test_permission_error_handled_clearly(self) -> None:
        self.reg.register_case("C-103", "Dept D", "Permission test")
        with patch.object(Path, "open", side_effect=PermissionError("denied")):
            with self.assertRaises(EvidenceFileError) as ctx:
                self.reg.register_evidence("E-104", "C-103", self.sample_file)
        self.assertIn("permission denied", str(ctx.exception).lower())

        # Also test real chmod 0o000 when not running as root
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            locked = self.root / "locked.txt"
            locked.write_text("secret", encoding="utf-8")
            locked.chmod(0o000)
            try:
                with self.assertRaises(EvidenceFileError) as ctx2:
                    self.reg.register_evidence("E-105", "C-103", locked)
                self.assertIn("permission denied", str(ctx2.exception).lower())
            finally:
                locked.chmod(0o600)

    def test_duplicate_ids_and_unknown_ids_rejected(self) -> None:
        self.reg.register_case("C-104", "Dept E", "Duplicate test")
        with self.assertRaises(DuplicateIDError):
            self.reg.register_case("C-104", "Dept E", "Duplicate case")

        self.reg.register_evidence("E-106", "C-104", self.sample_file)
        with self.assertRaises(DuplicateIDError):
            self.reg.register_evidence("E-106", "C-104", self.sample_file)

        with self.assertRaises(NotFoundError):
            self.reg.register_evidence("E-999", "NO-CASE", self.sample_file)

        with self.assertRaises(NotFoundError):
            self.reg.search_by_evidence_id("NO-EV")

    def test_malformed_records_raise_clear_errors(self) -> None:
        self.reg.register_path.write_text("{bad json", encoding="utf-8")
        with self.assertRaises(MalformedRecordError) as ctx:
            self.reg.search_by_case_id("C-100")
        self.assertIn("malformed json", str(ctx.exception).lower())

        # Restore valid register, corrupt custody log
        self.reg.register_path.write_text('{"cases": {}, "evidence": {}}', encoding="utf-8")
        self.reg.custody_log_path.write_text('{"sequence_no": 99}\n', encoding="utf-8")
        with self.assertRaises(MalformedRecordError):
            self.reg.load_custody_events()

    def test_custody_events_are_strictly_append_only(self) -> None:
        self.reg.register_case("C-105", "Dept F", "Append-only test")
        self.reg.register_evidence("E-107", "C-105", self.sample_file)

        ev1 = self.reg.record_custody_event(
            "E-107", "Officer A", "Examiner B", "Intake", recorded_by_role="intake officer"
        )
        snapshot_after_first = self.reg.custody_log_path.read_bytes()

        ev2 = self.reg.record_custody_event(
            "E-107", "Examiner B", "Supervisor C", "QA check", recorded_by_role="examiner"
        )
        full_log = self.reg.custody_log_path.read_bytes()

        # First event bytes must remain identical prefix of the log
        self.assertTrue(full_log.startswith(snapshot_after_first))
        self.assertEqual(ev1.sequence_no, 1)
        self.assertEqual(ev2.sequence_no, 2)

        with self.assertRaises(AppendOnlyViolationError):
            self.reg.modify_custody_event(1)

    def test_generate_custody_report_writes_file(self) -> None:
        self.reg.register_case("C-106", "Dept G", "Report test")
        self.reg.register_evidence("E-108", "C-106", self.sample_file)
        self.reg.record_custody_event("E-108", "Submitter", "Intake", "Initial intake")

        report_out = self.root / "reports" / "E-108.txt"
        report_text = self.reg.generate_custody_report("E-108", output_path=report_out)
        self.assertTrue(report_out.exists())
        self.assertIn("E-108", report_text)
        self.assertIn(self.expected_sha256, report_text)
        self.assertIn("MATCH", report_text)
        self.assertIn("Submitter -> Intake", report_text)


if __name__ == "__main__":
    unittest.main()
