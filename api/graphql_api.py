"""Strawberry API. Each request has its own authorization context and loaders."""

import logging
from collections import defaultdict
from datetime import datetime
from typing import NoReturn

import strawberry
from fastapi.routing import APIWebSocketRoute
from graphql import GraphQLError
from sqlalchemy import select
from sqlalchemy.orm import Session
from strawberry.dataloader import DataLoader
from strawberry.extensions import (
    DisableIntrospection,
    MaskErrors,
    MaxAliasesLimiter,
    QueryDepthLimiter,
)
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.types import Info

import realtime
import services
from auth import OptionalUser, SessionDep
from config import settings
from models import Course, Enrollment, Lesson, Student, User

log = logging.getLogger(__name__)


def check_limit(limit: int) -> int:
    if not 1 <= limit <= 100:
        raise GraphQLError("limit must be between 1 and 100")
    return limit


def parse_id(value: strawberry.ID) -> int:
    try:
        result = int(value)
        if not 1 <= result < 2**63:
            raise ValueError
        return result
    except ValueError:
        raise GraphQLError("Invalid student ID") from None


def should_mask(error: GraphQLError) -> bool:
    original = error.original_error
    return original is not None and not isinstance(original, GraphQLError)


def loader(db: Session, column, *, many: bool = False, statement=None) -> DataLoader:
    """Return values in request order, including empty lists for missing groups."""
    if statement is None:
        model = column.class_
        statement = select(model).order_by(model.id)

    async def load(keys: list) -> list:
        result = db.execute(statement.where(column.in_(keys)))
        rows = result if column.class_ is Course else result.scalars()
        groups = defaultdict(list)
        for row in rows:
            groups[getattr(row, column.key)].append(row)
        if many:
            return [groups[key] for key in keys]
        return [groups[key][0] if groups[key] else None for key in keys]

    return DataLoader(load_fn=load)


class Context(BaseContext):
    def __init__(self, db: Session, user: User | None):
        super().__init__()
        self.db = db
        self.user = user
        self.course = loader(db, Course.id, statement=services.course_query())
        self.student = loader(db, Student.id)
        self.enrollments_of_course = loader(db, Enrollment.course_id, many=True)
        self.enrollments_of_student = loader(db, Enrollment.student_id, many=True)
        self.lessons = loader(
            db,
            Lesson.course_id,
            many=True,
            statement=select(Lesson)
            .where(Lesson.video_key.is_not(None))
            .order_by(Lesson.position, Lesson.id),
        )
        self.progress = DataLoader(load_fn=self.load_progress)

    async def load_progress(self, keys: list[services.ProgressKey]) -> list:
        return services.progress_batch(self.db, keys)

    def deny(self) -> NoReturn:
        status = 403 if self.user else 401
        log.warning(
            "GraphQL denied status=%s actor=%s",
            status,
            self.user.id if self.user else "guest",
        )
        raise GraphQLError("Access denied" if self.user else "Authentication required")

    def signed_in(self) -> User:
        if self.user is None:
            self.deny()
        return self.user

    def admin(self) -> None:
        if self.signed_in().role != "admin":
            self.deny()

    def owner(self, student_id: int) -> None:
        if not services.can_access_student(self.signed_in(), student_id):
            self.deny()


def get_context(db: SessionDep, user: OptionalUser) -> Context:
    return Context(db, user)


@strawberry.type(name="User")
class UserType:
    id: strawberry.ID
    email: str
    role: str
    student_id: strawberry.ID | None


@strawberry.type(name="Lesson")
class LessonType:
    id: strawberry.ID
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


@strawberry.type(name="Progress")
class ProgressType:
    completed_lesson_ids: list[strawberry.ID]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: strawberry.ID | None


@strawberry.type(name="Course")
class CourseType:
    id: strawberry.ID
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str
    enrolled_count: int
    lessons_count: int
    duration_seconds: int

    @strawberry.field
    async def lessons(self, info: Info) -> list[LessonType]:
        return await info.context.lessons.load(self.id)

    @strawberry.field
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        info.context.admin()
        return await info.context.enrollments_of_course.load(self.id)


@strawberry.type(name="Student")
class StudentType:
    id: strawberry.ID
    name: str

    @strawberry.field
    def email(self, info: Info) -> str | None:
        info.context.owner(int(self.id))
        return self.email

    @strawberry.field
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        info.context.owner(int(self.id))
        return await info.context.enrollments_of_student.load(int(self.id))


@strawberry.type(name="Enrollment")
class EnrollmentType:
    id: strawberry.ID
    enrolled_at: datetime
    course_id: strawberry.Private[str]
    student_id: strawberry.Private[int]

    @strawberry.field
    async def course(self, info: Info) -> CourseType:
        return await info.context.course.load(self.course_id)

    @strawberry.field
    async def student(self, info: Info) -> StudentType:
        info.context.owner(self.student_id)
        return await info.context.student.load(self.student_id)

    @strawberry.field
    async def progress(self, info: Info) -> ProgressType:
        info.context.owner(self.student_id)
        return await info.context.progress.load((self.student_id, self.course_id))


@strawberry.type
class UserError:
    code: str
    message: str


@strawberry.input
class EnrollInput:
    course_id: strawberry.ID
    student_id: strawberry.ID


@strawberry.type
class EnrollPayload:
    enrollment: EnrollmentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class LikePayload:
    course: CourseType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class Query:
    @strawberry.field
    def me(self, info: Info) -> UserType:
        return info.context.signed_in()

    @strawberry.field
    def courses(
        self, info: Info, is_elective: bool | None = None, limit: int = 20
    ) -> list[CourseType]:
        stmt = (
            services.course_query()
            .order_by(Course.likes.desc(), Course.id)
            .limit(check_limit(limit))
        )
        if is_elective is not None:
            stmt = stmt.where(Course.is_elective == is_elective)
        return info.context.db.execute(stmt).all()

    @strawberry.field
    async def course(self, info: Info, id: strawberry.ID) -> CourseType | None:
        return await info.context.course.load(str(id))

    @strawberry.field
    def students(self, info: Info, limit: int = 20) -> list[StudentType]:
        info.context.admin()
        stmt = select(Student).order_by(Student.id).limit(check_limit(limit))
        return info.context.db.scalars(stmt).all()

    @strawberry.field
    async def student(self, info: Info, id: strawberry.ID) -> StudentType | None:
        student_id = parse_id(id)
        info.context.owner(student_id)
        return await info.context.student.load(student_id)

    @strawberry.field
    def enrollments(self, info: Info, limit: int = 20) -> list[EnrollmentType]:
        info.context.admin()
        stmt = select(Enrollment).order_by(Enrollment.id).limit(check_limit(limit))
        return info.context.db.scalars(stmt).all()


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def enroll(self, info: Info, input: EnrollInput) -> EnrollPayload:
        context = info.context
        user = context.signed_in()
        course_id, student_id = str(input.course_id), parse_id(input.student_id)
        try:
            entry, count = services.enroll(context.db, user, course_id, student_id)
        except services.ServiceError as err:
            if err.code == "FORBIDDEN":
                context.deny()
            return EnrollPayload(
                user_errors=[UserError(code=err.code, message=err.message)]
            )
        context.course.clear_all()
        context.enrollments_of_student.clear_all()
        context.enrollments_of_course.clear_all()
        await realtime.broadcast(
            {"type": "enrollment.created", "courseId": course_id, "enrolled": count}
        )
        return EnrollPayload(enrollment=entry)

    @strawberry.mutation
    async def like_course(self, info: Info, id: strawberry.ID) -> LikePayload:
        context = info.context
        context.signed_in()
        try:
            course = services.like_course(context.db, str(id))
        except services.ServiceError as err:
            return LikePayload(
                user_errors=[UserError(code=err.code, message=err.message)]
            )
        context.course.clear_all()
        await realtime.broadcast(
            {"type": "course.liked", "courseId": str(id), "likes": course.likes}
        )
        return LikePayload(course=course)


class CatalogSchema(strawberry.Schema):
    def process_errors(self, errors, execution_context=None) -> None:
        # Strawberry's default logger includes query text and tracebacks.
        if any(should_mask(error) for error in errors):
            log.error("Unexpected GraphQL execution error")


extensions = [
    QueryDepthLimiter(max_depth=5),
    MaxAliasesLimiter(max_alias_count=10),
    MaskErrors(should_mask_error=should_mask),
]
if settings.production or not settings.graphql_introspection:
    extensions.append(DisableIntrospection())

schema = CatalogSchema(query=Query, mutation=Mutation, extensions=extensions)
graphql_app = GraphQLRouter(
    schema,
    context_getter=get_context,
    graphql_ide=None if settings.production else "graphiql",
    allow_queries_via_get=False,
    allowed_origins=settings.origins,
)
# Subscriptions aren't part of the API. /ws is the only WebSocket entry point.
graphql_app.routes[:] = [
    route for route in graphql_app.routes if not isinstance(route, APIWebSocketRoute)
]
