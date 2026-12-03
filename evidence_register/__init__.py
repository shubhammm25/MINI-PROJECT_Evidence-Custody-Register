"""Digital Evidence Intake and Chain-of-Custody Register (administrative prototype)."""

from .models import (
    AppendOnlyViolationError,
    CaseRecord,
    CustodyEvent,
    DuplicateIDError,
    EvidenceFileError,
    EvidenceItem,
    EvidenceRegisterError,
    MalformedRecordError,
    NotFoundError,
)
from .storage import CustodyRegister

__all__ = [
    "AppendOnlyViolationError",
    "CaseRecord",
    "CustodyEvent",
    "CustodyRegister",
    "DuplicateIDError",
    "EvidenceFileError",
    "EvidenceItem",
    "EvidenceRegisterError",
    "MalformedRecordError",
    "NotFoundError",
]
