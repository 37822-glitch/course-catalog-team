"""Public catalog, authenticated student actions and catalog administration."""

import logging
import sys
from typing import Annotated, Literal

from anyio import from_thread
from fastapi import Depends, FastAPI, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

import ai
import ai_index
import auth
import counter
import extras
import lessons
import problem
import realtime
import services
import video
from auth import AdminUser, CurrentUser, SessionDep
from config import settings
from graphql_api import graphql_app
from models import Course, Enrollment, Student
from problem import responses
from schemas import (
    CourseIn,
    CourseOut,
    CourseStats,
    CourseUpdate,
    EnrollmentDetail,
    EnrollmentIn,
    EnrollmentOut,
    Health,
    Level,
    PositiveID,
    StudentIn,
    StudentOut,
    UserOut,
)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    level=logging.INFO,
    stream=sys.stdout,
)
for logger in ("httpx", "httpx2", "openai"):
    logging.getLogger(logger).setLevel(logging.WARNING)

app = FastAPI(
    title="Course Catalog API",
    version="1.0",
    openapi_url=None if settings.production else "/openapi.json",
    docs_url=None if settings.production else "/docs",
    redoc_url=None if settings.production else "/redoc",
)
problem.install(app)
counter.install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Accept"],
    expose_headers=["X-Total-Count", "X-SQL-Queries"],
)

app.include_router(auth.router)
app.include_router(ai.router)
app.include_router(extras.router)
app.include_router(lessons.router)
app.include_router(realtime.router)
app.include_router(graphql_app, prefix="/graphql", include_in_schema=False)


def pagination(
    page: Annotated[int, Query(ge=1, le=2**31 - 1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, int]:
    return {"offset": (page - 1) * page_size, "limit": page_size}


Page = Annotated[dict[str, int], Depends(pagination)]


@app.get("/health", response_model=Health, responses=responses(503))
def database_health(db: SessionDep):
    db.execute(select(1))
    return Health()


@app.get("/me", response_model=UserOut, responses=responses(401))
def current_account(user: CurrentUser, db: SessionDep):
    result = UserOut.model_validate(user)
    if user.student_id:
        result.name = db.scalar(
            select(Student.name).where(Student.id == user.student_id)
        )
    return result


@app.get("/courses", response_model=list[CourseOut], responses=responses(422, 503))
def list_courses(
    db: SessionDep,
    response: Response,
    page: Page,
    is_elective: bool | None = None,
    level: Level | None = None,
    sort: Literal["popular", "title"] = "popular",
):
    """Filter and page the catalog, with the number of matches in X-Total-Count."""
    courses, total = services.catalog(db, is_elective, level, sort, **page)
    response.headers["X-Total-Count"] = str(total)
    return courses


@app.get("/courses/{id}", response_model=CourseOut, responses=responses(404))
def get_course(id: str, db: SessionDep):
    return services.get_course(db, id)


@app.post("/courses/{id}/like", response_model=CourseOut, responses=responses(401, 404))
def like_course(id: str, db: SessionDep, _: CurrentUser):
    course = services.like_course(db, id)
    from_thread.run(
        realtime.broadcast,
        {"type": "course.liked", "courseId": id, "likes": course.likes},
    )
    return course


@app.post(
    "/courses",
    response_model=CourseOut,
    status_code=201,
    responses=responses(401, 403, 409, 422),
)
def create_course(data: CourseIn, db: SessionDep, _: AdminUser):
    course = services.create_course(db, data)
    ai_index.update_course(course.id)
    return course


@app.put(
    "/courses/{id}", response_model=CourseOut, responses=responses(401, 403, 404, 422)
)
def update_course(id: str, data: CourseUpdate, db: SessionDep, _: AdminUser):
    course = services.update_course(db, id, data)
    from_thread.run(
        realtime.broadcast, {"type": "course.updated", "courseId": course.id}
    )
    ai_index.update_course(course.id)
    return course


@app.delete("/courses/{id}", status_code=204, responses=responses(401, 403, 404, 409))
def delete_course(id: str, db: SessionDep, _: AdminUser) -> None:
    for key in services.delete_course(db, id):
        video.remove_video(key)
    from_thread.run(realtime.broadcast, {"type": "course.deleted", "courseId": id})


@app.post(
    "/students",
    response_model=StudentOut,
    status_code=201,
    responses=responses(401, 403, 409, 422),
)
def create_student(data: StudentIn, db: SessionDep, _: AdminUser):
    return services.create_student(db, data)


@app.post(
    "/enrollments",
    response_model=EnrollmentOut,
    status_code=201,
    responses=responses(401, 403, 404, 409, 422),
)
def create_enrollment(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    enrollment, count = services.enroll(db, user, data.course_id, data.student_id)
    from_thread.run(
        realtime.broadcast,
        {"type": "enrollment.created", "courseId": data.course_id, "enrolled": count},
    )
    return enrollment


@app.delete(
    "/enrollments/{enrollment_id}",
    status_code=204,
    responses=responses(401, 403, 404, 422),
)
def cancel_enrollment(
    enrollment_id: PositiveID, db: SessionDep, user: CurrentUser
) -> None:
    course_id, count = services.cancel(db, user, enrollment_id)
    from_thread.run(
        realtime.broadcast,
        {"type": "enrollment.deleted", "courseId": course_id, "enrolled": count},
    )


@app.get(
    "/enrollments",
    response_model=list[EnrollmentDetail],
    responses=responses(401, 403, 422),
)
def list_enrollments(db: SessionDep, _: AdminUser, page: Page):
    return db.execute(
        services.enrollment_details().limit(page["limit"]).offset(page["offset"])
    ).all()


@app.get(
    "/students/{student_id}",
    response_model=StudentOut,
    responses=responses(401, 403, 404, 422),
)
def get_student(student_id: PositiveID, db: SessionDep, user: CurrentUser):
    return services.student_for(db, user, student_id)


@app.get(
    "/students/{student_id}/enrollments",
    response_model=list[EnrollmentDetail],
    responses=responses(401, 403, 404, 422),
)
def list_student_enrollments(
    student_id: PositiveID, db: SessionDep, user: CurrentUser, page: Page
):
    services.student_for(db, user, student_id)
    stmt = services.enrollment_details().where(Enrollment.student_id == student_id)
    return db.execute(stmt.limit(page["limit"]).offset(page["offset"])).all()


@app.get("/stats/courses", response_model=list[CourseStats], responses=responses(422))
def course_stats(db: SessionDep, page: Page):
    enrolled = func.count(Enrollment.id).label("enrolled")
    stmt = (
        select(Course.id.label("course_id"), enrolled)
        .outerjoin(Course.enrollments)
        .group_by(Course.id)
        .order_by(enrolled.desc(), Course.id)
        .limit(page["limit"])
        .offset(page["offset"])
    )
    return db.execute(stmt).all()
