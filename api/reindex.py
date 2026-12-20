"""Refresh only missing, outdated or incompatible course embeddings."""

from sqlalchemy import select

from ai_index import update_course
from db import SessionLocal
from models import Course


def main() -> None:
    with SessionLocal() as db:
        ids = db.scalars(select(Course.id).order_by(Course.id)).all()
    updated = sum(update_course(course_id) for course_id in ids)
    print(f"Updated {updated} of {len(ids)} course embeddings.")


if __name__ == "__main__":
    main()
