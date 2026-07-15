"""Port of scripts/watch-docs.ts -- watches content/docs/**/*.md and re-ingests on change."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from app.db.base import create_all, session_scope
from app.ingestion.ingest import DOCS_ROOT, derive_category, derive_title
from app.ingestion.ingest import ingest_document

DEBOUNCE_SECONDS = 0.3


class _Handler(FileSystemEventHandler):
    def __init__(self):
        self._pending: dict[str, float] = {}

    def on_modified(self, event):
        self._schedule(event)

    def on_created(self, event):
        self._schedule(event)

    def _schedule(self, event):
        if event.is_directory or not event.src_path.lower().endswith(".md"):
            return
        self._pending[event.src_path] = time.time() + DEBOUNCE_SECONDS

    def flush_due(self):
        now = time.time()
        due = [path for path, when in self._pending.items() if when <= now]
        for path in due:
            del self._pending[path]
            self._ingest(path)

    def _ingest(self, path: str) -> None:
        with open(path, encoding="utf-8") as f:
            content = f.read()
        fallback = os.path.splitext(os.path.basename(path))[0]
        title = derive_title(content, fallback)
        category = derive_category(path)
        rel_path = os.path.relpath(path, os.getcwd())

        with session_scope() as session:
            result = ingest_document(session, title, category, content, rel_path)
            print(f'[watch] ingested "{title}" -> {result.chunk_count} chunk(s)')


def main() -> None:
    create_all()
    handler = _Handler()
    observer = Observer()
    observer.schedule(handler, DOCS_ROOT, recursive=True)
    observer.start()
    print(f"Watching {DOCS_ROOT} for changes...")
    try:
        while True:
            time.sleep(DEBOUNCE_SECONDS)
            handler.flush_due()
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


if __name__ == "__main__":
    main()
