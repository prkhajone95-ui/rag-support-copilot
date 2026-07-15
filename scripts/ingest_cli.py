"""Port of scripts/ingest.ts -- one-shot batch ingestion of everything under content/docs/."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.base import create_all, session_scope
from app.ingestion.ingest import load_doc_files, ingest_document


def main() -> None:
    create_all()
    files = load_doc_files()

    with session_scope() as session:
        for file in files:
            try:
                result = ingest_document(session, file.title, file.category, file.content, file.rel_path)
                print(f'  - "{file.title}" [{file.category.value}] -> {result.chunk_count} chunk(s)')
            except Exception as err:  # noqa: BLE001 -- one failure shouldn't stop the batch
                print(f'  ! "{file.title}" failed: {err}')

    print(f"Done. Ingested {len(files)} document(s).")


if __name__ == "__main__":
    main()
