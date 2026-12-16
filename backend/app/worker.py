"""Background processing: a small thread pool fed by an in-process queue.

Document state lives in SQLite, so queued work survives restarts: on startup any document
left in 'processing' is re-queued, and any 'queued' document is picked up again.
"""
from __future__ import annotations

import logging
import queue
import threading

from app import config, db
from app.pipeline import process_document

logger = logging.getLogger("docintel.worker")


class ProcessingWorker:
    def __init__(self, worker_count: int = config.WORKER_COUNT) -> None:
        self._queue: queue.Queue[str] = queue.Queue()
        self._threads: list[threading.Thread] = []
        self._stop = threading.Event()
        self._worker_count = worker_count

    def start(self) -> None:
        if self._threads:
            return
        self._stop.clear()
        for index in range(self._worker_count):
            thread = threading.Thread(target=self._run, name=f"docintel-worker-{index}", daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        for thread in self._threads:
            thread.join(timeout=timeout)
        self._threads.clear()

    def enqueue(self, doc_id: str) -> None:
        self._queue.put(doc_id)

    def queue_depth(self) -> int:
        return self._queue.qsize()

    def recover(self) -> int:
        """Re-queue work that an earlier shutdown interrupted. Returns the number re-queued."""
        with db.transaction() as conn:
            conn.execute(
                "UPDATE documents SET status = 'queued', stage = 'recovered', updated_at = ? WHERE status = 'processing'",
                (db.now_iso(),),
            )
            rows = conn.execute(
                "SELECT id FROM documents WHERE status = 'queued' ORDER BY created_at"
            ).fetchall()
        for row in rows:
            self.enqueue(row["id"])
        if rows:
            logger.info("Re-queued %d document(s) after restart", len(rows))
        return len(rows)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                doc_id = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                process_document(doc_id)
            except Exception:  # noqa: BLE001 - keep the worker alive
                logger.exception("Worker error while processing %s", doc_id)
            finally:
                self._queue.task_done()


worker = ProcessingWorker()
