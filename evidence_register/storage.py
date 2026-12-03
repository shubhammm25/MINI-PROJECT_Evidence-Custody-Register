"""Persistent storage, search, append-only custody log, and report generation."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .hashing import compute_sha256_and_size, verify_file_integrity
from .models import (
    VALID_ROLES,
    AppendOnlyViolationError,
    CaseRecord,
    CustodyEvent,
    DuplicateIDError,
    EvidenceFileError,
    EvidenceItem,
    MalformedRecordError,
    NotFoundError,
)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class CustodyRegister:
    """Administrative prototype register for cases, evidence items, and custody events.

    - Cases and evidence items are stored in ``case_register.json``.
    - Custody events are stored in ``custody_events.jsonl`` as an append-only
      JSON Lines log. Existing events are never overwritten or deleted.
    """

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.register_path = self.data_dir / "case_register.json"
        self.custody_log_path = self.data_dir / "custody_events.jsonl"
        self._ensure_storage()

    def _ensure_storage(self) -> None:
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            if not self.register_path.exists():
                self._write_register({"cases": {}, "evidence": {}})
            if not self.custody_log_path.exists():
                self.custody_log_path.touch()
        except PermissionError as exc:
            raise EvidenceFileError(
                f"Permission denied initializing register directory '{self.data_dir}'."
            ) from exc
        except OSError as exc:
            raise EvidenceFileError(
                f"Unable to initialize register storage in '{self.data_dir}': {exc}"
            ) from exc

    def _load_register(self) -> Dict[str, Dict[str, Any]]:
        try:
            raw_text = self.register_path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise MalformedRecordError(
                f"Register file is missing: '{self.register_path}'."
            ) from exc
        except PermissionError as exc:
            raise EvidenceFileError(
                f"Permission denied reading register file '{self.register_path}'."
            ) from exc
        except OSError as exc:
            raise EvidenceFileError(
                f"Unable to read register file '{self.register_path}': {exc}"
            ) from exc

        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise MalformedRecordError(
                f"Malformed JSON in '{self.register_path}': {exc}"
            ) from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("cases"), dict) or not isinstance(payload.get("evidence"), dict):
            raise MalformedRecordError(
                f"Malformed register structure in '{self.register_path}': expected 'cases' and 'evidence' objects."
            )

        cases = {
            cid: CaseRecord.from_dict(cdata)
            for cid, cdata in payload["cases"].items()
        }
        evidence = {
            eid: EvidenceItem.from_dict(edata)
            for eid, edata in payload["evidence"].items()
        }
        return {"cases": cases, "evidence": evidence}

    def _write_register(self, payload: Dict[str, Dict[str, Any]]) -> None:
        serializable = {
            "cases": {
                k: (v.to_dict() if isinstance(v, CaseRecord) else v)
                for k, v in payload["cases"].items()
            },
            "evidence": {
                k: (v.to_dict() if isinstance(v, EvidenceItem) else v)
                for k, v in payload["evidence"].items()
            },
        }
        try:
            self.register_path.write_text(
                json.dumps(serializable, indent=2) + "\n", encoding="utf-8"
            )
        except PermissionError as exc:
            raise EvidenceFileError(
                f"Permission denied writing register file '{self.register_path}'."
            ) from exc
        except OSError as exc:
            raise EvidenceFileError(
                f"Unable to write register file '{self.register_path}': {exc}"
            ) from exc

    def load_custody_events(self) -> List[CustodyEvent]:
        """Load and validate all append-only custody events."""
        try:
            lines = self.custody_log_path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError as exc:
            raise MalformedRecordError(
                f"Custody log file is missing: '{self.custody_log_path}'."
            ) from exc
        except PermissionError as exc:
            raise EvidenceFileError(
                f"Permission denied reading custody log '{self.custody_log_path}'."
            ) from exc
        except OSError as exc:
            raise EvidenceFileError(
                f"Unable to read custody log '{self.custody_log_path}': {exc}"
            ) from exc

        events: List[CustodyEvent] = []
        for line_no, line in enumerate(lines, start=1):
            if not line.strip():
                raise MalformedRecordError(
                    f"Malformed custody log line {line_no} in '{self.custody_log_path}': blank line is not allowed."
                )
            try:
                raw_event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise MalformedRecordError(
                    f"Malformed JSON on line {line_no} of '{self.custody_log_path}': {exc}"
                ) from exc
            event = CustodyEvent.from_dict(raw_event)
            expected_seq = len(events) + 1
            if event.sequence_no != expected_seq:
                raise MalformedRecordError(
                    f"Custody log sequence gap or tampering detected on line {line_no}: "
                    f"expected sequence_no {expected_seq}, found {event.sequence_no}."
                )
            events.append(event)
        return events

    def register_case(
        self,
        case_id: str,
        submitted_by: str,
        description: str,
        received_at: Optional[str] = None,
    ) -> CaseRecord:
        """Register a new case with a unique case ID."""
        state = self._load_register()
        clean_id = case_id.strip()
        if not clean_id:
            raise MalformedRecordError("Case ID must be non-empty.")
        if clean_id in state["cases"]:
            raise DuplicateIDError(f"Duplicate case ID: '{clean_id}' already exists.")

        record = CaseRecord.from_dict(
            {
                "case_id": clean_id,
                "received_at": (received_at or utc_now_iso()).strip(),
                "submitted_by": submitted_by,
                "description": description,
            }
        )
        state["cases"][clean_id] = record
        self._write_register(state)
        return record

    def register_evidence(
        self,
        evidence_id: str,
        case_id: str,
        sample_file: Path,
        original_filename: Optional[str] = None,
        registered_at: Optional[str] = None,
    ) -> EvidenceItem:
        """Register an evidence item and compute its SHA-256 hash from ``sample_file``."""
        state = self._load_register()
        clean_eid = evidence_id.strip()
        clean_cid = case_id.strip()
        if not clean_eid:
            raise MalformedRecordError("Evidence ID must be non-empty.")
        if clean_cid not in state["cases"]:
            raise NotFoundError(f"Cannot register evidence: case '{clean_cid}' not found.")
        if clean_eid in state["evidence"]:
            raise DuplicateIDError(
                f"Duplicate evidence ID: '{clean_eid}' already exists."
            )

        path = Path(sample_file)
        digest, file_size = compute_sha256_and_size(path)
        try:
            stored_path = str(path.resolve().relative_to(Path.cwd().resolve()))
        except ValueError:
            stored_path = str(path.resolve())
        item = EvidenceItem.from_dict(
            {
                "evidence_id": clean_eid,
                "case_id": clean_cid,
                "original_filename": (original_filename or path.name).strip(),
                "file_path": stored_path,
                "file_size": file_size,
                "recorded_hash": digest,
                "registered_at": (registered_at or utc_now_iso()).strip(),
            }
        )
        state["evidence"][clean_eid] = item
        self._write_register(state)
        return item

    def record_custody_event(
        self,
        evidence_id: str,
        giver: str,
        receiver: str,
        purpose: str,
        timestamp: Optional[str] = None,
        recorded_by_role: str = "intake officer",
    ) -> CustodyEvent:
        """Append a new immutable custody event. Never overwrites earlier events."""
        state = self._load_register()
        clean_eid = evidence_id.strip()
        if clean_eid not in state["evidence"]:
            raise NotFoundError(
                f"Cannot record custody event: evidence '{clean_eid}' not found."
            )
        clean_role = recorded_by_role.strip().lower()
        if clean_role not in VALID_ROLES:
            raise MalformedRecordError(
                f"Invalid role '{recorded_by_role}'. Must be one of: {', '.join(VALID_ROLES)}."
            )

        existing_events = self.load_custody_events()
        next_seq = len(existing_events) + 1
        event = CustodyEvent.from_dict(
            {
                "sequence_no": next_seq,
                "evidence_id": clean_eid,
                "giver": giver,
                "receiver": receiver,
                "timestamp": (timestamp or utc_now_iso()).strip(),
                "purpose": purpose,
                "recorded_by_role": clean_role,
            }
        )

        # Open strictly in append mode ('a') so earlier lines are never overwritten.
        try:
            with self.custody_log_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event.to_dict()) + "\n")
        except PermissionError as exc:
            raise EvidenceFileError(
                f"Permission denied appending to custody log '{self.custody_log_path}'."
            ) from exc
        except OSError as exc:
            raise EvidenceFileError(
                f"Unable to append to custody log '{self.custody_log_path}': {exc}"
            ) from exc

        return event

    def modify_custody_event(self, sequence_no: int) -> None:
        """Explicitly disallow modifying or overwriting earlier custody events."""
        raise AppendOnlyViolationError(
            f"Operation denied: custody event #{sequence_no} is immutable. "
            "The custody log is append-only; record a corrective follow-up event instead."
        )

    def search_by_case_id(self, case_id: str) -> Dict[str, Any]:
        """Return case details, linked evidence items, and their custody events."""
        state = self._load_register()
        clean_cid = case_id.strip()
        if clean_cid not in state["cases"]:
            raise NotFoundError(f"Case '{clean_cid}' not found.")
        case = state["cases"][clean_cid]
        items = [
            item for item in state["evidence"].values() if item.case_id == clean_cid
        ]
        item_ids = {item.evidence_id for item in items}
        events = [
            ev for ev in self.load_custody_events() if ev.evidence_id in item_ids
        ]
        return {"case": case, "evidence_items": items, "custody_events": events}

    def search_by_evidence_id(self, evidence_id: str) -> Dict[str, Any]:
        """Return one evidence item, its parent case, and its custody events."""
        state = self._load_register()
        clean_eid = evidence_id.strip()
        if clean_eid not in state["evidence"]:
            raise NotFoundError(f"Evidence item '{clean_eid}' not found.")
        item = state["evidence"][clean_eid]
        case = state["cases"].get(item.case_id)
        events = [
            ev for ev in self.load_custody_events() if ev.evidence_id == clean_eid
        ]
        return {"case": case, "evidence_item": item, "custody_events": events}

    def verify_evidence_hash(
        self, evidence_id: str, file_path: Optional[Path] = None
    ) -> Dict[str, Any]:
        """Re-compute SHA-256 for an evidence item and compare against recorded_hash."""
        result = self.search_by_evidence_id(evidence_id)
        item: EvidenceItem = result["evidence_item"]
        target = Path(file_path) if file_path is not None else Path(item.file_path)
        matches, actual_hash, current_size = verify_file_integrity(
            target, item.recorded_hash
        )
        return {
            "evidence_id": item.evidence_id,
            "file_path": str(target),
            "recorded_hash": item.recorded_hash,
            "current_hash": actual_hash,
            "recorded_size": item.file_size,
            "current_size": current_size,
            "matches": matches,
            "note": (
                "A matching SHA-256 digest confirms the file bytes match the recorded "
                "baseline; it does not prove handler identity, lawful collection, or legal admissibility."
            ),
        }

    def generate_custody_report(
        self, evidence_id: str, output_path: Optional[Path] = None
    ) -> str:
        """Build a formatted chain-of-custody report for one evidence item."""
        info = self.search_by_evidence_id(evidence_id)
        item: EvidenceItem = info["evidence_item"]
        case: Optional[CaseRecord] = info["case"]
        events: List[CustodyEvent] = info["custody_events"]

        try:
            verification = self.verify_evidence_hash(item.evidence_id)
            integrity_line = (
                f"MATCH (SHA-256 unchanged: {verification['current_hash']})"
                if verification["matches"]
                else (
                    "MISMATCH! Content differs from intake baseline.\n"
                    f"  Recorded SHA-256 : {verification['recorded_hash']}\n"
                    f"  Current SHA-256  : {verification['current_hash']}"
                )
            )
        except EvidenceFileError as exc:
            integrity_line = f"UNVERIFIED ({exc})"

        lines = [
            "=" * 72,
            "DIGITAL EVIDENCE CHAIN-OF-CUSTODY REPORT (ADMINISTRATIVE PROTOTYPE)",
            "=" * 72,
            f"Report Generated : {utc_now_iso()}",
            f"Evidence ID      : {item.evidence_id}",
            f"Original File    : {item.original_filename}",
            f"Linked File Path : {item.file_path}",
            f"File Size        : {item.file_size} bytes",
            f"Recorded SHA-256 : {item.recorded_hash}",
            f"Registered At    : {item.registered_at}",
            f"Integrity Check  : {integrity_line}",
            "",
            "--- Associated Case ---",
        ]
        if case:
            lines.extend(
                [
                    f"Case ID          : {case.case_id}",
                    f"Received At      : {case.received_at}",
                    f"Submitted By     : {case.submitted_by}",
                    f"Description      : {case.description}",
                ]
            )
        else:
            lines.append("Case details unavailable.")

        lines.extend(["", "--- Append-Only Custody History ---"])
        if not events:
            lines.append("No custody transfer events recorded.")
        else:
            for ev in events:
                lines.append(
                    f"[Seq #{ev.sequence_no}] {ev.timestamp} | "
                    f"{ev.giver} -> {ev.receiver} | "
                    f"Role: {ev.recorded_by_role} | Purpose: {ev.purpose}"
                )

        lines.extend(
            [
                "",
                "--- Scope & Limitations Notice ---",
                "This report is generated by an administrative intake prototype, not a",
                "forensic acquisition tool. A matching SHA-256 hash detects byte-level",
                "content changes only; it does not establish handler identity, lawful",
                "collection, or court admissibility.",
                "=" * 72,
            ]
        )
        report_text = "\n".join(lines) + "\n"

        if output_path is not None:
            out = Path(output_path)
            try:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(report_text, encoding="utf-8")
            except PermissionError as exc:
                raise EvidenceFileError(
                    f"Permission denied writing custody report '{out}'."
                ) from exc
            except OSError as exc:
                raise EvidenceFileError(
                    f"Unable to write custody report '{out}': {exc}"
                ) from exc

        return report_text
