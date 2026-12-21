"""Shared transactions, access rules and read models for REST and GraphQL."""

from collections import defaultdict, deque
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from math import ceil
from threading import Lock
from time import monotonic

from sqlalchemy import and_, func, select, tuple_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from config import settings
from demo_accounts import DEMO_LOGINS
from models import Course, Enrollment, Lesson, LessonProgress, Student, User
from schemas import (
    CourseIn,
    CourseOut,
    CourseUpdate,
    ProgressOut,
    Registration,
    StudentIn,
)
from security import DUMMY_HASH, password_hash


class ServiceError(Exception):
    def __init__(self, code: str, message: str, *, headers: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.headers = headers


EMAIL_TAKEN = ("EMAIL_TAKEN", "Email already in use")
COURSE_NOT_FOUND = ("COURSE_NOT_FOUND", "Course not found")
STUDENT_NOT_FOUND = ("STUDENT_NOT_FOUND", "Student not found")
CONSTRAINT_ERRORS = {
    "students_email_key": EMAIL_TAKEN,
    "users_email_key": EMAIL_TAKEN,
    "courses_pkey": ("COURSE_ID_TAKEN", "Course ID already in use"),
    "enrollments_course_id_student_id_key": (
        "ALREADY_ENROLLED",
        "Student is already enrolled in this course",
    ),
    "enrollments_course_id_fkey": COURSE_NOT_FOUND,
    "enrollments_student_id_fkey": STUDENT_NOT_FOUND,
    "favorites_course_id_fkey": COURSE_NOT_FOUND,
    "lessons_course_id_fkey": COURSE_NOT_FOUND,
}


@contextmanager
def transaction(db: Session, *, deleting_course: bool = False) -> Iterator[None]:
    """Catch errors during flush as well as commit, including racing inserts."""
    try:
        yield
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint = exc.orig.diag.constraint_name
        if deleting_course and constraint == "enrollments_course_id_fkey":
            raise ServiceError(
                "COURSE_HAS_ENROLLMENTS",
                "Cancel enrollments before deleting this course",
            ) from None
        if constraint in CONSTRAINT_ERRORS:
            raise ServiceError(*CONSTRAINT_ERRORS[constraint]) from None
        raise
    except Exception:
        db.rollback()
        raise


class AttemptWindow:
    """Sliding limits in this API process. Reserve before expensive verification."""

    def __init__(self, limit: int, seconds: int):
        self.limit = limit
        self.seconds = seconds
        self.entries: dict[int | str, deque[float]] = {}
        self.lock = Lock()
        self.next_cleanup = monotonic() + seconds

    def reserve(self, key: int | str) -> float:
        with self.lock:
            now = monotonic()
            cutoff = now - self.seconds
            if now >= self.next_cleanup:
                self.entries = {
                    k: times
                    for k, times in self.entries.items()
                    if times and times[-1] > cutoff
                }
                self.next_cleanup = now + self.seconds
            times = self.entries.setdefault(key, deque())
            while times and times[0] <= cutoff:
                times.popleft()
            if len(times) >= self.limit:
                raise ServiceError(
                    "RATE_LIMITED",
                    "Too many requests. Try again later.",
                    headers={"Retry-After": str(max(1, ceil(times[0] - cutoff)))},
                )
            times.append(now)
            return now

    def release(self, key: int | str, timestamp: float) -> None:
        with self.lock:
            times = self.entries.get(key)
            if times and timestamp in times:
                times.remove(timestamp)
                if not times:
                    del self.entries[key]


_login = AttemptWindow(5, 15 * 60)
_ai = AttemptWindow(10, 60)


def limit_ai(user_id: int) -> None:
    _ai.reserve(user_id)


def authenticate(db: Session, email: str, password: str) -> User:
    email = email.strip().lower()
    started = _login.reserve(email)
    try:
        user = db.scalar(select(User).where(User.email == email))
        hashed = user.password_hash if user is not None else DUMMY_HASH
        valid = password_hash.verify(password, hashed)
    except Exception:
        _login.release(email, started)
        raise
    if (
        user is None
        or not valid
        or (settings.production and DEMO_LOGINS.get(email) == password)
    ):
        raise ServiceError("UNAUTHORIZED", "Incorrect email or password")
    _login.release(email, started)
    return user


def register(db: Session, data: Registration) -> User:
    hashed = password_hash.hash(data.password)
    with transaction(db):
        student = Student(name=data.name, email=data.email)
        db.add(student)
        db.flush()
        user = User(
            email=data.email,
            password_hash=hashed,
            role="student",
            student_id=student.id,
        )
        db.add(user)
    return user


def can_access_student(user: User, student_id: int) -> bool:
    return user.role == "admin" or user.student_id == student_id


def require_owner(user: User, student_id: int) -> None:
    if not can_access_student(user, student_id):
        raise ServiceError(
            "FORBIDDEN", "You can only access your own student profile and enrollments"
        )


def student_for(db: Session, user: User, student_id: int) -> Student:
    require_owner(user, student_id)
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError(*STUDENT_NOT_FOUND)
    return student


def create_student(db: Session, data: StudentIn) -> Student:
    with transaction(db):
        if db.scalar(select(User.id).where(User.email == data.email)) is not None:
            raise ServiceError(*EMAIL_TAKEN)
        student = Student(name=data.name, email=data.email)
        db.add(student)
    return student


def course_query():
    """Aggregate independently so lessons cannot multiply enrollment counts."""
    content = (
        select(
            Lesson.course_id,
            func.count().label("count"),
            func.sum(Lesson.duration_seconds).label("duration"),
        )
        .where(Lesson.video_key.is_not(None))
        .group_by(Lesson.course_id)
        .subquery()
    )
    counts = (
        select(Enrollment.course_id, func.count().label("count"))
        .group_by(Enrollment.course_id)
        .subquery()
    )
    return (
        select(
            *Course.__table__.columns,
            func.coalesce(counts.c.count, 0).label("enrolled_count"),
            func.coalesce(content.c.count, 0).label("lessons_count"),
            func.coalesce(content.c.duration, 0).label("duration_seconds"),
        )
        .select_from(Course)
        .outerjoin(counts, counts.c.course_id == Course.id)
        .outerjoin(content, content.c.course_id == Course.id)
    )


def catalog(
    db: Session,
    is_elective: bool | None,
    level: str | None,
    sort: str,
    limit: int,
    offset: int,
) -> tuple[Sequence, int]:
    filters = []
    if is_elective is not None:
        filters.append(Course.is_elective == is_elective)
    if level is not None:
        filters.append(Course.level == level)
    order = Course.title if sort == "title" else Course.likes.desc()
    total = db.scalar(select(func.count()).select_from(Course).where(*filters))
    rows = db.execute(
        course_query()
        .where(*filters)
        .order_by(order, Course.id)
        .limit(limit)
        .offset(offset)
    )
    return rows.all(), total


def get_course(db: Session, course_id: str) -> CourseOut:
    row = db.execute(course_query().where(Course.id == course_id)).one_or_none()
    if row is None:
        raise ServiceError(*COURSE_NOT_FOUND)
    return CourseOut.model_validate(row)


def create_course(db: Session, data: CourseIn) -> CourseOut:
    with transaction(db):
        db.add(Course(**data.model_dump()))
        db.flush()
        return get_course(db, data.id)


def update_course(db: Session, course_id: str, data: CourseUpdate) -> CourseOut:
    with transaction(db):
        course = db.get(Course, course_id, with_for_update=True)
        if course is None:
            raise ServiceError(*COURSE_NOT_FOUND)
        for key, value in data.model_dump().items():
            setattr(course, key, value)
        db.flush()
        return get_course(db, course_id)


def delete_course(db: Session, course_id: str) -> list[str]:
    with transaction(db, deleting_course=True):
        course = db.get(Course, course_id, with_for_update=True)
        if course is None:
            raise ServiceError(*COURSE_NOT_FOUND)
        keys = db.scalars(
            select(Lesson.video_key)
            .where(Lesson.course_id == course_id)
            .with_for_update()
        ).all()
        db.delete(course)
    return [key for key in keys if key]


def like_course(db: Session, course_id: str) -> CourseOut:
    with transaction(db):
        db.execute(
            update(Course).where(Course.id == course_id).values(likes=Course.likes + 1)
        )
        return get_course(db, course_id)


def enrolled_count(db: Session, course_id: str) -> int:
    return db.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(Enrollment.course_id == course_id)
    )


def enroll(
    db: Session, user: User, course_id: str, student_id: int
) -> tuple[Enrollment, int]:
    require_owner(user, student_id)
    with transaction(db):
        # Serialize count changes for each course. PostgreSQL still owns the
        # missing-course, missing-student and duplicate-enrollment checks.
        db.scalar(select(Course.id).where(Course.id == course_id).with_for_update())
        enrollment = Enrollment(course_id=course_id, student_id=student_id)
        db.add(enrollment)
        db.flush()
        count = enrolled_count(db, course_id)
    return enrollment, count


def cancel(db: Session, user: User, enrollment_id: int) -> tuple[str, int]:
    with transaction(db):
        entry = db.get(Enrollment, enrollment_id, with_for_update=True)
        if entry is None:
            raise ServiceError("ENROLLMENT_NOT_FOUND", "Enrollment not found")
        require_owner(user, entry.student_id)
        course_id = entry.course_id
        db.scalar(select(Course.id).where(Course.id == course_id).with_for_update())
        db.delete(entry)
        db.flush()
        count = enrolled_count(db, course_id)
    return course_id, count


def enrollment_details():
    return (
        select(
            Enrollment.id,
            Enrollment.course_id,
            Course.title.label("course_title"),
            Enrollment.student_id,
            Student.name.label("student_name"),
            Enrollment.enrolled_at,
        )
        .join(Enrollment.course)
        .join(Enrollment.student)
        .order_by(Enrollment.id)
    )


ProgressKey = tuple[int, str]


def progress_batch(db: Session, keys: Sequence[ProgressKey]) -> list[ProgressOut]:
    """Start from enrollment so cancellation hides marks until re-enrollment."""
    stmt = (
        select(
            Enrollment.student_id,
            Enrollment.course_id,
            Lesson.id,
            LessonProgress.completed_at.is_not(None).label("done"),
        )
        .join(Lesson, Lesson.course_id == Enrollment.course_id)
        .outerjoin(
            LessonProgress,
            and_(
                LessonProgress.student_id == Enrollment.student_id,
                LessonProgress.lesson_id == Lesson.id,
            ),
        )
        .where(
            tuple_(Enrollment.student_id, Enrollment.course_id).in_(keys),
            Lesson.video_key.is_not(None),
        )
        .order_by(Lesson.position, Lesson.id)
    )
    summaries = defaultdict(ProgressOut)
    for student, course, lesson, done in db.execute(stmt):
        summary = summaries[student, course]
        summary.total_lessons += 1
        if done:
            summary.completed_lesson_ids.append(lesson)
            summary.completed_lessons += 1
        elif summary.next_lesson_id is None:
            summary.next_lesson_id = lesson
    for summary in summaries.values():
        summary.percent = round(100 * summary.completed_lessons / summary.total_lessons)
    return [summaries[key] for key in keys]


def progress(db: Session, student_id: int | None, course_id: str) -> ProgressOut:
    if db.get(Course, course_id) is None:
        raise ServiceError(*COURSE_NOT_FOUND)
    if student_id is None:
        return ProgressOut()
    return progress_batch(db, [(student_id, course_id)])[0]
