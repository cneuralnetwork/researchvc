"""`rvc-worker` — process background jobs (ingestion, audits) from the database queue."""

from __future__ import annotations

import logging
import signal
import time


def main() -> None:
    from rvc_api import tasks  # noqa: F401  (registers handlers)
    from rvc_api.app import configure_logging
    from rvc_api.jobs import recover_stale, work_once

    configure_logging()
    log = logging.getLogger("rvc.worker")
    stop = {"flag": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(flag=True))
    signal.signal(signal.SIGINT, lambda *_: stop.update(flag=True))
    n = recover_stale()
    log.info("worker started", extra={"user": f"recovered {n} stale job(s)"})
    idle = 0.5
    while not stop["flag"]:
        try:
            did = work_once()
        except Exception:  # noqa: BLE001
            log.exception("worker loop error")
            did = False
        if did:
            idle = 0.5
        else:
            time.sleep(idle)
            idle = min(idle * 1.5, 5.0)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
