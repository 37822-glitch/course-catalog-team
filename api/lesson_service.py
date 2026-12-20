"""Lesson authorization, ordering, storage transitions and completion marks."""

from typing import Annotated

from pydantic import Field, StrictBool, StringConstraints, computed_field
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import services
import video
from models import Course, Enrollment, Lesson, LessonProgress, User
from schemas import CamelModel, ProgressOut
from services import ServiceError


class LessonIn(CamelModel):
    position: Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)] | None = None
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)
    ]
    description: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(strict=True, ge=1, le=21600)
    is_preview: StrictBool = False


class LessonSummary(CamelModel):
    id: int
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


class LessonDetails(LessonSummary):
    course_id: str
    description: str
    video_type: str | None
    video_size: int | None

    @computed_field
    @property
    def has_video(self) -> bool:
        return self.video_type is not None


class Completion(CamelModel):
    completed: StrictBool


def require_course(db: Session, course_id: str, *, lock: bool = False) -> None:
    if db.get(Course, course_id, with_for_update=lock) is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found.")


def list_lessons(db: Session, course_id: str, user: User | None):
    require_course(db, course_id)
    stmt = (
        select(Lesson)
        .where(Lesson.course_id == course_id)
        .order_by(Lesson.position, Lesson.id)
    )
    if user and user.role == "admin":
        return [LessonDetails.model_validate(row) for row in db.scalars(stmt)]
    public = stmt.where(Lesson.video_key.is_not(None))
    return [LessonSummary.model_validate(row) for row in db.scalars(public)]


def require_lesson(db: Session, lesson_id: int, *, lock: bool = False) -> Lesson:
    lesson = db.get(Lesson, lesson_id, with_for_update=lock)
    if not lesson:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found.")
    return lesson


def accessible_lesson(
    db: Session,
    lesson_id: int,
    user: User,
    *,
    marking: bool = False,
    lock: bool = False,
) -> Lesson:
    lesson = require_lesson(db, lesson_id, lock=lock)
    if user.role == "admin" and not marking:
        return lesson
    if not lesson.video_key and user.role != "admin":
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found.")
    if lesson.is_preview and not marking:
        return lesson

    query = select(Enrollment.id).where(
        Enrollment.course_id == lesson.course_id,
        Enrollment.student_id == user.student_id,
    )
    if marking:
        query = query.with_for_update(read=True)
    if user.role != "student" or not user.student_id or not db.scalar(query):
        raise ServiceError("FORBIDDEN", "Enroll as a student to access this lesson.")
    return lesson


def create(db: Session, course_id: str, data: LessonIn) -> Lesson:
    require_course(db, course_id, lock=True)
    lesson = Lesson(course_id=course_id, **data.model_dump())
    if lesson.position is None:
        last = db.scalar(
            select(func.max(Lesson.position)).where(Lesson.course_id == course_id)
        )
        # Position ties are legal and resolved by ascending identity.
        lesson.position = min((last or 0) + 1, 2**31 - 1)
    db.add(lesson)
    db.commit()
    return lesson


def edit(db: Session, lesson_id: int, data: LessonIn) -> Lesson:
    lesson = require_lesson(db, lesson_id, lock=True)
    for key, value in data.model_dump(exclude_none=True).items():
        setattr(lesson, key, value)
    db.commit()
    return lesson


def remove(db: Session, lesson_id: int) -> None:
    lesson = require_lesson(db, lesson_id, lock=True)
    key = lesson.video_key
    db.delete(lesson)
    db.commit()
    video.remove_video(key)


def check_upload_target(db: Session, lesson_id: int) -> None:
    require_lesson(db, lesson_id)
    # Release the connection before accepting a potentially slow upload.
    db.commit()


def replace_video(db: Session, lesson_id: int, upload: video.Upload) -> LessonDetails:
    try:
        # Lock and read again. Another upload or delete could have finished meanwhile.
        lesson = require_lesson(db, lesson_id, lock=True)
        old_key = lesson.video_key
        lesson.video_key = upload.path.name
        lesson.video_type = upload.kind
        lesson.video_size = upload.size
        details = LessonDetails.model_validate(lesson)
        db.commit()
    except Exception:
        upload.path.unlink(missing_ok=True)
        raise
    video.remove_video(old_key)
    return details


def mark(db: Session, lesson_id: int, user: User, completed: bool) -> ProgressOut:
    lesson = accessible_lesson(db, lesson_id, user, marking=True, lock=True)
    student_id, course_id = user.student_id, lesson.course_id
    if completed:
        db.execute(
            insert(LessonProgress)
            .values(student_id=student_id, lesson_id=lesson_id)
            .on_conflict_do_nothing()
        )
    else:
        db.execute(
            delete(LessonProgress).where(
                LessonProgress.student_id == student_id,
                LessonProgress.lesson_id == lesson_id,
            )
        )
    db.commit()
    return services.progress(db, student_id, course_id)
