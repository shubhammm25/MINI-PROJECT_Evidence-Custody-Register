"""Standard-library SHA-256 hashing and verification helpers."""

import hashlib
from pathlib import Path
from typing import Tuple

from .models import EvidenceFileError

CHUNK_SIZE = 65536


def compute_sha256_and_size(file_path: Path) -> Tuple[str, int]:
    """Read a file in binary mode and return (sha256_hex, size_in_bytes).

    Uses ``hashlib.file_digest`` when running on Python 3.11+ and falls back to
    chunked ``hashlib.sha256`` reading on earlier Python 3 versions.
    """
    path = Path(file_path)
    if not path.exists():
        raise EvidenceFileError(f"Evidence file not found: '{path}'.")
    if path.is_dir():
        raise EvidenceFileError(f"Expected a file but found a directory: '{path}'.")

    try:
        file_size = path.stat().st_size
        with path.open("rb") as handle:
            if hasattr(hashlib, "file_digest"):
                digest = hashlib.file_digest(handle, "sha256").hexdigest()
            else:
                hasher = hashlib.sha256()
                while True:
                    chunk = handle.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    hasher.update(chunk)
                digest = hasher.hexdigest()
    except PermissionError as exc:
        raise EvidenceFileError(
            f"Permission denied while reading evidence file '{path}'."
        ) from exc
    except OSError as exc:
        raise EvidenceFileError(
            f"I/O error while reading evidence file '{path}': {exc}"
        ) from exc

    return digest, file_size


def verify_file_integrity(file_path: Path, expected_hash: str) -> Tuple[bool, str, int]:
    """Compute current SHA-256 of ``file_path`` and compare to ``expected_hash``."""
    actual_hash, file_size = compute_sha256_and_size(file_path)
    return actual_hash == expected_hash.lower(), actual_hash, file_size
