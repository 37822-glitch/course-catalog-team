"""Student favorites, public recommendations by proximity and admin reports."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import Date, and_, cast, delete, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import services
from ai_index import Match, current, rank
from auth import AdminUser, CurrentUser, SessionDep
from models import (
    Course,
    CourseEmbedding,
    Enrollment,
    Favorite,
    Lesson,
    LessonProgress,
    User,
)
from problem import responses
from schemas import CamelModel, CourseOut
from services import ServiceError

router = APIRouter(tags=["Favorites, similar courses and analytics"])


class FavoriteResult(CamelModel):
    course_id: str


class DayTotal(CamelModel):
    day: date
    enrolled: int


class CourseTotal(CamelModel):
    course_id: str
    title: str
    enrolled: int


class PopularCourse(CourseTotal):
    likes: int


class CompletedLesson(CamelModel):
    lesson_id: int
    course_id: str
    title: str
    completed: int


class Analytics(CamelModel):
    by_day: list[DayTotal]
    by_course: list[CourseTotal]
    popular_courses: list[PopularCourse]
    completed_lessons: list[CompletedLesson]


def student_for(user: User) -> int:
    if user.role != "student" or user.student_id is None:
        raise ServiceError("FORBIDDEN", "Favorites require a student account.")
    return user.student_id


@router.get("/favorites", response_model=list[CourseOut], responses=responses(401, 403))
def list_favorites(user: CurrentUser, db: SessionDep):
    """List only the signed-in student's favorites, most recent first."""
    stmt = (
        services.course_query()
        .join(Favorite, Favorite.course_id == Course.id)
        .where(Favorite.student_id == student_for(user))
        .order_by(Favorite.created_at.desc(), Course.id)
    )
    return db.execute(stmt).all()


@router.put(
    "/favorites/{courseId}",
    response_model=FavoriteResult,
    responses=responses(401, 403, 404),
)
def save_favorite(courseId: str, user: CurrentUser, db: SessionDep):
    """Save a course to the signed-in student's favorites, idempotently."""
    student_id = student_for(user)
    with services.transaction(db):
        db.execute(
            insert(Favorite)
            .values(course_id=courseId, student_id=student_id)
            .on_conflict_do_nothing()
        )
    return FavoriteResult(course_id=courseId)


@router.delete("/favorites/{courseId}", status_code=204, responses=responses(401, 403))
def remove_favorite(courseId: str, user: CurrentUser, db: SessionDep) -> None:
    """Remove the current student's saved course, idempotently."""
    student_id = student_for(user)
    with services.transaction(db):
        db.execute(
            delete(Favorite).where(
                Favorite.student_id == student_id, Favorite.course_id == courseId
            )
        )


@router.get(
    "/courses/{id}/similar", response_model=list[Match], responses=responses(404, 422)
)
def similar_courses(
    id: str,
    db: SessionDep,
    limit: Annotated[int, Query(ge=1, le=10)] = 4,
):
    """Return the nearest other courses using stored vectors only."""
    course = db.get(Course, id)
    if course is None:
        raise ServiceError(*services.COURSE_NOT_FOUND)
    row = db.get(CourseEmbedding, id)
    if not current(course, row):
        return []
    return [match for match, _ in rank(db, row.embedding, limit, exclude=id)]


def report(db: Session, today: date) -> Analytics:
    start_day = today - timedelta(days=29)
    start = datetime.combine(start_day, datetime.min.time(), tzinfo=UTC)
    end = start + timedelta(days=30)
    recent = and_(Enrollment.enrolled_at >= start, Enrollment.enrolled_at < end)
    enrolled = func.count(Enrollment.id).label("enrolled")
    completed = func.count(LessonProgress.student_id).label("completed")
    # Generate all 30 UTC dates, including days without an enrollment.
    offsets = select(func.generate_series(0, 29).label("offset")).subquery()
    day = (literal(start_day) + offsets.c.offset).label("day")
    enrolled_day = cast(func.timezone("UTC", Enrollment.enrolled_at), Date)
    daily = (
        select(day, enrolled)
        .select_from(offsets)
        .outerjoin(Enrollment, and_(recent, enrolled_day == day))
        .group_by(day)
        .order_by(day)
    )
    totals = (
        select(Course.id.label("course_id"), Course.title, enrolled)
        .outerjoin(Enrollment, and_(Enrollment.course_id == Course.id, recent))
        .group_by(Course.id)
        .order_by(enrolled.desc(), Course.id)
    )
    popular = (
        select(Course.id.label("course_id"), Course.title, Course.likes, enrolled)
        .outerjoin(Enrollment, Enrollment.course_id == Course.id)
        .group_by(Course.id)
        .order_by(Course.likes.desc(), enrolled.desc(), Course.id)
        .limit(5)
    )
    most_completed = (
        select(Lesson.id.label("lesson_id"), Lesson.course_id, Lesson.title, completed)
        .join(LessonProgress, LessonProgress.lesson_id == Lesson.id)
        .where(Lesson.video_key.is_not(None))
        .group_by(Lesson.id)
        .order_by(completed.desc(), Lesson.id)
        .limit(5)
    )
    return Analytics(
        by_day=db.execute(daily).all(),
        by_course=db.execute(totals).all(),
        popular_courses=db.execute(popular).all(),
        completed_lessons=db.execute(most_completed).all(),
    )


@router.get("/admin/analytics", response_model=Analytics, responses=responses(401, 403))
def analytics(user: AdminUser, db: SessionDep):
    """Show recent enrollments and all-time leaders by likes and lesson completions."""
    return report(db, datetime.now(UTC).date())
