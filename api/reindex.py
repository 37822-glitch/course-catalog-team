"""Refresh only missing, outdated or incompatible course embeddings."""

from sqlalchemy import select

from ai_index import current, update_course
from config import settings
from db import SessionLocal
from models import Course, CourseEmbedding


def main() -> None:
    with SessionLocal() as db:
        ids = db.scalars(select(Course.id).order_by(Course.id)).all()
    updated = sum(update_course(course_id) for course_id in ids)
    print(f"Updated {updated} of {len(ids)} course embeddings.")
    if settings.ai_mode == "live":
        # A skipped update can mean either a current vector or a failed refresh.
        stmt = select(Course, CourseEmbedding).outerjoin(CourseEmbedding)
        with SessionLocal() as db:
            pending = sum(not current(course, row) for course, row in db.execute(stmt))
        if pending:
            noun = "embedding" if pending == 1 else "embeddings"
            raise SystemExit(
                f"Live reindex incomplete with {pending} missing or stale {noun}. "
                "Check provider access and embedding settings, then rerun reindex.py."
            )


if __name__ == "__main__":
    main()
