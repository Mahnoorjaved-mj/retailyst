"""Clean-up at API startup and every hour (ADR 0018).

Startup:
- uploads stuck in 'pending' or 'processing' become 'failed' (their file is kept: Retry);
- webhook events stuck in 'processing' become 'failed' (they can be retried);
- then the hourly clean-up below.

Hourly (scheduler) and at startup:
- delete kept upload files older than UPLOAD_FILE_KEEP_DAYS days;
- delete login attempts older than one day and refresh tokens expired over a day ago.
"""

import logging

from core.backend.database import SessionLocal
from core.backend.datahub.service import delete_old_upload_files, recover_stuck_uploads
from core.backend.sessions import delete_old_security_rows
from core.backend.webhook import recover_stuck_events

log = logging.getLogger("retailyst.jobs")


def hourly_cleanup() -> dict[str, int]:
    with SessionLocal() as db:
        counts = {
            "old_upload_files": delete_old_upload_files(db),
            "old_security_rows": delete_old_security_rows(db),
        }
        db.commit()
    return counts


def startup_cleanup() -> dict[str, int]:
    """Never stops the API from starting: errors are only logged."""
    try:
        with SessionLocal() as db:
            counts = {
                "stuck_uploads": recover_stuck_uploads(db),
                "stuck_webhook_events": recover_stuck_events(db),
            }
            db.commit()
        counts.update(hourly_cleanup())
    except Exception:
        log.exception("Startup clean-up failed")
        return {}
    if any(counts.values()):
        log.info("Startup clean-up: %s", counts)
    return counts
