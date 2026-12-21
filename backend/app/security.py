"""Centralized defensive security helpers for the MAATRAM Student Lifecycle API.

Contains:
- Thread-safe sliding-window rate limiting and progressive login lockout
- Password strength validation (blocking common/weak passwords)
- Strict URL and CSV/XLSX formula-injection sanitization
- File upload extension + MIME + magic-byte validation and filename hardening
- Optional Fernet backup encryption (when `cryptography` and BACKUP_ENCRYPTION_KEY are set)
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Any
from urllib.parse import urlparse

from fastapi import HTTPException, Request

# Common trivial passwords to reject on registration, reset, and password change.
COMMON_PASSWORDS = frozenset({
    "password", "password1", "password123", "password123!", "passw0rd",
    "12345678", "123456789", "1234567890", "87654321", "00000000",
    "qwerty123", "qwertyuiop", "admin123", "admin1234", "maatram123",
    "maatram2025", "maatram2026", "welcome123", "letmein123", "iloveyou1",
    "student123", "alumni123", "core1234", "changeme", "changeme123",
})

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._\- ]+")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
    ".pdf": (b"%PDF-",),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".docx": (b"PK\x03\x04",),
    ".xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".xlsx": (b"PK\x03\x04",),
}

MIME_BY_EXTENSION: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

ALLOWED_DATA_URI_PREFIXES = (
    "data:image/png;base64,",
    "data:image/jpeg;base64,",
    "data:image/jpg;base64,",
    "data:image/webp;base64,",
    "data:application/pdf;base64,",
    "data:application/msword;base64,",
    "data:application/vnd.openxmlformats-officedocument.wordprocessingml.document;base64,",
)


def is_production() -> bool:
    return os.getenv("ENVIRONMENT", "").strip().lower() == "production"


def client_ip(request: Request | None) -> str:
    if request is None:
        return "local"
    # Trust X-Forwarded-For only when explicitly behind a configured reverse proxy.
    if os.getenv("TRUST_PROXY_HEADERS", "").strip().lower() == "true":
        forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        if forwarded:
            return forwarded[:64]
    return (request.client.host if request.client else "unknown")[:64]


class RateLimiter:
    """In-memory sliding-window rate limiter (per process)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, bucket: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[bucket]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Please wait before trying again.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)
            # Periodic light cleanup to bound memory growth
            if len(self._hits) > 5000:
                stale = [k for k, v in self._hits.items() if not v or v[-1] <= cutoff]
                for k in stale:
                    del self._hits[k]

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


class LoginThrottle:
    """Tracks repeated failed logins and enforces temporary lockout per account+IP."""

    def __init__(self, max_failures: int = 5, window_seconds: int = 900, lockout_seconds: int = 900) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.lockout_seconds = lockout_seconds
        self._failures: dict[str, list[float]] = defaultdict(list)
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def check_allowed(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            until = self._locked_until.get(key, 0.0)
            if until > now:
                retry_after = max(1, int(until - now))
                raise HTTPException(
                    status_code=429,
                    detail="Account temporarily locked due to repeated failed sign-in attempts. Try again later.",
                    headers={"Retry-After": str(retry_after)},
                )
            if key in self._locked_until:
                del self._locked_until[key]

    def record_failure(self, key: str) -> int:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            entries = [t for t in self._failures.get(key, []) if t > cutoff]
            entries.append(now)
            self._failures[key] = entries
            if len(entries) >= self.max_failures:
                self._locked_until[key] = now + self.lockout_seconds
            return len(entries)

    def record_success(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()
            self._locked_until.clear()


rate_limiter = RateLimiter()
login_throttle = LoginThrottle(max_failures=5, window_seconds=900, lockout_seconds=900)


def validate_password_strength(password: str) -> str:
    """Validate password length, UTF-8 byte cap (bcrypt), common list, and diversity."""
    if not isinstance(password, str):
        raise ValueError("Password must be text")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 UTF-8 bytes")
    if password.strip().lower() in COMMON_PASSWORDS:
        raise ValueError("Choose a stronger password that is not commonly guessed")
    classes = sum((
        any(c.islower() for c in password),
        any(c.isupper() for c in password),
        any(c.isdigit() for c in password),
        any(not c.isalnum() for c in password),
    ))
    if classes < 2:
        raise ValueError("Password must include at least two of: lowercase, uppercase, numbers, or symbols")
    return password


def generate_temporary_password(length: int = 18) -> str:
    """Generate a cryptographically random temporary password meeting all strength rules."""
    alphabet = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#$%&*_-+"
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(max(12, length)))
        if (
            any(c.islower() for c in candidate)
            and any(c.isupper() for c in candidate)
            and any(c.isdigit() for c in candidate)
            and any(not c.isalnum() for c in candidate)
            and len(candidate.encode("utf-8")) <= 72
        ):
            return candidate


def is_safe_external_url(value: str, *, allow_http_local: bool = False) -> bool:
    raw = (value or "").strip()
    if not raw or any(ch.isspace() for ch in raw):
        return False
    try:
        parsed = urlparse(raw)
        _ = parsed.port
    except ValueError:
        return False
    scheme = parsed.scheme.lower()
    if not parsed.hostname or parsed.username is not None or parsed.password is not None:
        return False
    if scheme == "https":
        return True
    if allow_http_local and scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}:
        return True
    return False


def is_safe_data_uri(value: str) -> bool:
    raw = (value or "").strip()
    lower = raw.lower()
    return any(lower.startswith(prefix) for prefix in ALLOWED_DATA_URI_PREFIXES)


def sanitize_filename(name: str | None, fallback: str = "file", max_len: int = 180) -> str:
    base = os.path.basename((name or "").replace("\\", "/"))
    base = base.replace("\r", "").replace("\n", "").replace('"', "").replace("'", "")
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip(" ._")
    return (cleaned or fallback)[:max_len]


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection in CSV/XLSX exports."""
    text = "" if value is None else str(value)
    stripped = text.lstrip(" ")
    if text and (text[0] in FORMULA_PREFIXES or (stripped and stripped[0] in FORMULA_PREFIXES)):
        return "'" + text
    return text


def validate_upload_bytes(
    *,
    filename: str | None,
    content: bytes,
    allowed_extensions: set[str],
    max_bytes: int,
    declared_content_type: str | None = None,
) -> tuple[str, str]:
    """Validate uploaded file extension, size, non-empty content, and magic bytes.

    Returns (canonical_content_type, sanitized_filename).
    """
    raw_base = os.path.basename((filename or "").replace("\\", "/"))
    ext = os.path.splitext(raw_base)[1].lower()
    if ext not in allowed_extensions or ext not in MAGIC_SIGNATURES:
        raise HTTPException(415, f"Unsupported file extension. Allowed: {', '.join(sorted(allowed_extensions))}")
    if not content:
        raise HTTPException(400, "The uploaded file is empty")
    if len(content) > max_bytes:
        mb = round(max_bytes / (1024 * 1024))
        raise HTTPException(413, f"File must be {mb} MB or smaller")
    signatures = MAGIC_SIGNATURES[ext]
    if not any(content.startswith(sig) for sig in signatures):
        raise HTTPException(415, "The uploaded file content does not match its extension")
    if ext == ".webp" and (len(content) < 12 or content[8:12] != b"WEBP"):
        raise HTTPException(415, "The uploaded WebP file is invalid")
    canonical_mime = MIME_BY_EXTENSION[ext]
    if declared_content_type:
        dct = declared_content_type.split(";", 1)[0].strip().lower()
        # Allow application/octet-stream from generic clients if magic bytes matched,
        # otherwise ensure claimed MIME matches the canonical type for the extension.
        equivalent_jpg = {"image/jpg", "image/jpeg"}
        if dct and dct != "application/octet-stream" and dct != canonical_mime:
            if not (canonical_mime == "image/jpeg" and dct in equivalent_jpg):
                raise HTTPException(415, "Uploaded file MIME type does not match its extension")
    safe_name = sanitize_filename(raw_base, fallback=f"upload{ext}")
    if not safe_name.lower().endswith(ext):
        safe_name = f"{safe_name[: max(1, 180 - len(ext))]}{ext}"
    return canonical_mime, safe_name


def validate_base64_image_data_uri(data_uri: str, max_decoded_bytes: int = 3 * 1024 * 1024) -> None:
    """Validate an inline base64 image data URI's prefix, decoding, size, and magic bytes."""
    raw = (data_uri or "").strip()
    lower = raw.lower()
    allowed_img_prefixes = {
        "data:image/png;base64,": ".png",
        "data:image/jpeg;base64,": ".jpg",
        "data:image/jpg;base64,": ".jpg",
        "data:image/webp;base64,": ".webp",
    }
    matched_ext = None
    b64_part = ""
    for prefix, ext in allowed_img_prefixes.items():
        if lower.startswith(prefix):
            matched_ext = ext
            b64_part = raw[len(prefix):]
            break
    if not matched_ext:
        raise HTTPException(415, "Project photo must be a PNG, JPEG, or WebP image")
    if len(b64_part) > int(max_decoded_bytes * 1.4) + 64:
        raise HTTPException(413, "Project photo must be 3 MB or smaller")
    try:
        decoded = base64.b64decode(b64_part, validate=True)
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, "Invalid base64 image encoding") from exc
    validate_upload_bytes(
        filename=f"photo{matched_ext}",
        content=decoded,
        allowed_extensions={".png", ".jpg", ".jpeg", ".webp"},
        max_bytes=max_decoded_bytes,
    )


def validate_base64_attachment(attachment_name: str, attachment_b64: str, max_decoded_bytes: int = 4 * 1024 * 1024) -> str:
    """Validate base64 attachment used by /api/informations."""
    raw_b64 = (attachment_b64 or "").strip()
    if "," in raw_b64 and raw_b64.lower().startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    if len(raw_b64) > int(max_decoded_bytes * 1.4) + 64:
        raise HTTPException(413, "Attachments must be 4 MB or smaller")
    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, "Invalid attachment encoding") from exc
    _, safe_name = validate_upload_bytes(
        filename=attachment_name,
        content=decoded,
        allowed_extensions={".pdf", ".doc", ".docx", ".xls", ".xlsx", ".png", ".jpg", ".jpeg", ".webp"},
        max_bytes=max_decoded_bytes,
    )
    return safe_name


def redact_sensitive_backup_row(table_name: str, row: dict[str, Any]) -> dict[str, Any]:
    """Never persist raw password hashes or session token hashes in plaintext JSON backups."""
    if table_name == "users":
        cleaned = dict(row)
        for col in ("hashed_password", "password_hash"):
            if col in cleaned and cleaned[col]:
                cleaned[col] = "[REDACTED_PASSWORD_HASH]"
        return cleaned
    if table_name in {"user_session_records", "user_sessions"}:
        cleaned = dict(row)
        if "token_hash" in cleaned and cleaned["token_hash"]:
            cleaned["token_hash"] = "[REDACTED_TOKEN_HASH]"
        return cleaned
    return row


def encrypt_backup_if_configured(payload: bytes) -> tuple[bytes, bool]:
    """Encrypt backup bytes with Fernet when BACKUP_ENCRYPTION_KEY is set and cryptography is installed."""
    key_material = os.getenv("BACKUP_ENCRYPTION_KEY", "").strip()
    if not key_material:
        return payload, False
    try:
        from cryptography.fernet import Fernet
    except ImportError as exc:
        raise RuntimeError(
            "BACKUP_ENCRYPTION_KEY is set, but 'cryptography' is not installed. Run: pip install cryptography"
        ) from exc
    derived_key = base64.urlsafe_b64encode(hashlib.sha256(key_material.encode("utf-8")).digest())
    fernet = Fernet(derived_key)
    return fernet.encrypt(payload), True
