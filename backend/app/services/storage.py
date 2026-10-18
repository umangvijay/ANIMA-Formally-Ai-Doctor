"""Original-file storage — local disk by default (works everywhere), optional
GCS archive via google-auth (no extra SDK). Uploads are analyzed in-memory and
the extracted text lives encrypted in the DB; this only archives the original
document when GCS_BUCKET is set, so instances stay stateless for scaling."""
from __future__ import annotations

from pathlib import Path

from app.core.config import get_settings
from app.core.logging import logger


def archive_original(filename: str, data: bytes, report_id: str) -> dict:
    s = get_settings()
    safe_name = f"{report_id}_{Path(filename or 'report').name[:120]}"
    if s.gcs_bucket:
        try:
            from google.auth.transport.requests import Request as GAuthRequest

            from google.auth import default as g_default

            creds, _ = g_default(scopes=["https://www.googleapis.com/auth/devstorage.read_write"])
            creds.refresh(GAuthRequest())
            import httpx

            url = (f"https://storage.googleapis.com/upload/storage/v1/b/{s.gcs_bucket}/o"
                   f"?uploadType=media&name={safe_name}")
            resp = httpx.post(url, content=data,
                              headers={"Authorization": f"Bearer {creds.token}",
                                       "Content-Type": "application/octet-stream"},
                              timeout=30)
            if resp.status_code < 300:
                return {"backend": "gcs", "bucket": s.gcs_bucket, "object": safe_name}
            logger.warning("gcs archive failed: HTTP %s", resp.status_code)
        except Exception as e:
            logger.warning("gcs archive failed: %s", e)
    # local fallback (default) — works on any single-host or mounted-volume deploy
    uploads = Path(s.data_dir) / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    (uploads / safe_name).write_bytes(data)
    return {"backend": "local", "object": safe_name}
