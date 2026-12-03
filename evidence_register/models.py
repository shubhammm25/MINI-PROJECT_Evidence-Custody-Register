"""Data models and domain exceptions for the evidence intake register."""

from dataclasses import asdict, dataclass
from typing import Any, Dict


VALID_ROLES = ("intake officer", "examiner", "lab supervisor")


class EvidenceRegisterError(Exception):
    """Base exception for all register errors."""


class DuplicateIDError(EvidenceRegisterError):
    """Raised when attempting to register an existing case or evidence ID."""


class NotFoundError(EvidenceRegisterError):
    """Raised when a referenced case or evidence ID does not exist."""


class MalformedRecordError(EvidenceRegisterError):
    """Raised when stored JSON/JSONL data or input fields are malformed."""


class EvidenceFileError(EvidenceRegisterError):
    """Raised when an evidence file is missing, unreadable, or inaccessible."""


class AppendOnlyViolationError(EvidenceRegisterError):
    """Raised when an operation attempts to modify or delete existing custody history."""


def _require_non_empty_str(data: Dict[str, Any], key: str, context: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise MalformedRecordError(
            f"Malformed {context}: field '{key}' must be a non-empty string."
        )
    return value.strip()


@dataclass(frozen=True)
class CaseRecord:
    """Metadata for an intake case."""

    case_id: str
    received_at: str
    submitted_by: str
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CaseRecord":
        if not isinstance(data, dict):
            raise MalformedRecordError("Malformed case record: expected JSON object.")
        return cls(
            case_id=_require_non_empty_str(data, "case_id", "case record"),
            received_at=_require_non_empty_str(data, "received_at", "case record"),
            submitted_by=_require_non_empty_str(data, "submitted_by", "case record"),
            description=_require_non_empty_str(data, "description", "case record"),
        )


@dataclass(frozen=True)
class EvidenceItem:
    """Metadata and recorded SHA-256 hash for a registered evidence item."""

    evidence_id: str
    case_id: str
    original_filename: str
    file_path: str
    file_size: int
    recorded_hash: str
    registered_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EvidenceItem":
        if not isinstance(data, dict):
            raise MalformedRecordError("Malformed evidence record: expected JSON object.")
        file_size = data.get("file_size")
        if not isinstance(file_size, int) or isinstance(file_size, bool) or file_size < 0:
            raise MalformedRecordError(
                "Malformed evidence record: 'file_size' must be a non-negative integer."
            )
        recorded_hash = _require_non_empty_str(data, "recorded_hash", "evidence record")
        if len(recorded_hash) != 64 or any(c not in "0123456789abcdefABCDEF" for c in recorded_hash):
            raise MalformedRecordError(
                "Malformed evidence record: 'recorded_hash' must be a 64-character SHA-256 hex digest."
            )
        return cls(
            evidence_id=_require_non_empty_str(data, "evidence_id", "evidence record"),
            case_id=_require_non_empty_str(data, "case_id", "evidence record"),
            original_filename=_require_non_empty_str(
                data, "original_filename", "evidence record"
            ),
            file_path=_require_non_empty_str(data, "file_path", "evidence record"),
            file_size=file_size,
            recorded_hash=recorded_hash.lower(),
            registered_at=_require_non_empty_str(data, "registered_at", "evidence record"),
        )


@dataclass(frozen=True)
class CustodyEvent:
    """Immutable, append-only custody transfer entry."""

    sequence_no: int
    evidence_id: str
    giver: str
    receiver: str
    timestamp: str
    purpose: str
    recorded_by_role: str = "intake officer"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CustodyEvent":
        if not isinstance(data, dict):
            raise MalformedRecordError("Malformed custody event: expected JSON object.")
        seq = data.get("sequence_no")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            raise MalformedRecordError(
                "Malformed custody event: 'sequence_no' must be a positive integer."
            )
        role = data.get("recorded_by_role", "intake officer")
        if not isinstance(role, str) or role.strip().lower() not in VALID_ROLES:
            raise MalformedRecordError(
                f"Malformed custody event: 'recorded_by_role' must be one of {VALID_ROLES}."
            )
        return cls(
            sequence_no=seq,
            evidence_id=_require_non_empty_str(data, "evidence_id", "custody event"),
            giver=_require_non_empty_str(data, "giver", "custody event"),
            receiver=_require_non_empty_str(data, "receiver", "custody event"),
            timestamp=_require_non_empty_str(data, "timestamp", "custody event"),
            purpose=_require_non_empty_str(data, "purpose", "custody event"),
            recorded_by_role=role.strip().lower(),
        )
