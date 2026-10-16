"""Upload safety: magic-byte MIME validation + optional ClamAV scan."""
from __future__ import annotations

import socket

from app.core.config import get_settings
from app.core.logging import logger

_SIGNATURES = [
    (b"%PDF", "pdf"),
    (b"\x89PNG", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"PK\x03\x04", "zip"),  # docx/xlsx are zip containers
    (b"\x1f\x8b", "gzip"),
]


def detect_magic(data: bytes) -> str | None:
    for sig, kind in _SIGNATURES:
        if data.startswith(sig):
            return kind
    if len(data) > 200:
        try:
            data[:4000].decode("utf-8")
            return "text"
        except UnicodeDecodeError:
            return None
    return "text" if not data[:8].replace(b"\x00", b"") .strip() == b"" else None


def validate_upload(data: bytes, claimed_ext: str, filename: str) -> tuple[bool, str]:
    """Returns (ok, reason). Blocks executable/unknown binaries and
    extension/magic mismatches for binary formats."""
    magic = detect_magic(data)
    ext = claimed_ext.lower().lstrip(".")
    text_exts = {"txt", "md", "csv", "json", "xml"}
    image_exts = {"png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"}

    if ext in text_exts and magic not in ("text", None):
        return False, f"{filename}: claims {ext} but binary content detected"
    if ext == "pdf" and magic not in ("pdf",):
        return False, f"{filename}: not a valid PDF"
    if ext in ("docx",) and magic not in ("zip",):
        return False, f"{filename}: not a valid DOCX"
    if ext in image_exts and magic not in ({"png": "png", "jpg": "jpeg", "jpeg": "jpeg"}.get(ext), "webp", "bmp", None):
        # some tiffs/webp have varied headers; only hard-fail clear mismatches
        if magic in ("pdf", "zip", "gzip"):
            return False, f"{filename}: image extension but {magic} content"
    if magic is None:
        return False, f"{filename}: unrecognized binary content"
    return True, ""


def clamav_scan(data: bytes) -> tuple[bool, str]:
    """Optional ClamAV INSTREAM scan — enabled when CLAMAV_HOST is set.
    Fails open with a logged warning if the scanner is unreachable."""
    s = get_settings()
    if not s.clamav_host:
        return True, ""
    try:
        with socket.create_connection((s.clamav_host, s.clamav_port), timeout=10) as sock:
            sock.sendall(b"zINSTREAM\0")
            view = memoryview(data)
            while view:
                chunk, view = view[:8192], view[8192:]
                sock.sendall(len(chunk).to_bytes(4, "big") + chunk)
            sock.sendall(b"\0\0\0\0")
            resp = b""
            while True:
                part = sock.recv(4096)
                if not part:
                    break
                resp += part
        verdict = resp.decode(errors="replace").strip("\0\n")
        if "FOUND" in verdict:
            return False, f"malware detected: {verdict}"
        return True, ""
    except OSError as e:
        logger.warning("ClamAV unreachable — failing open: %s", e)
        return True, ""
