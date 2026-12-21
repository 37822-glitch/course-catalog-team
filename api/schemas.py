"""Transport contracts. Accept QA addresses like user@example.test without doing DNS."""

from datetime import datetime
from typing import Annotated, Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)
from pydantic.alias_generators import to_camel

from config import settings
from demo_accounts import DEMO_LOGINS


def canonical_email(value: str) -> str:
    try:
        return validate_email(
            value.strip(), check_deliverability=False, test_environment=True
        ).normalized.lower()
    except EmailNotValidError:
        raise ValueError("Enter a valid email address") from None


Email = Annotated[str, AfterValidator(canonical_email)]
Level = Literal["beginner", "intermediate", "advanced"]
Slug = Annotated[str, Field(max_length=64, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
PositiveID = Annotated[int, Field(gt=0, le=2**63 - 1)]


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        from_attributes=True,
        extra="forbid",
    )


class CourseUpdate(CamelModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)
    ]
    description: str = Field(default="", max_length=2000)
    credits: int = Field(strict=True, gt=0, le=2**31 - 1)
    is_elective: bool = Field(default=False, strict=True)
    level: Level


class CourseIn(CourseUpdate):
    id: Slug


class CourseOut(CourseIn):
    likes: int
    enrolled_count: int
    lessons_count: int
    duration_seconds: int


class ProgressOut(CamelModel):
    completed_lesson_ids: list[int] = Field(default_factory=list)
    completed_lessons: int = 0
    total_lessons: int = 0
    percent: int = 0
    next_lesson_id: int | None = None


class StudentIn(CamelModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)
    ]
    email: Email


class Registration(StudentIn):
    password: str = Field(min_length=15, max_length=128, repr=False, exclude=True)

    @field_validator("password")
    @classmethod
    def reject_demo_login(cls, value: str, info: ValidationInfo) -> str:
        # Public sign-ups cannot recreate a credential pair refused by startup.
        if settings.production and DEMO_LOGINS.get(info.data.get("email")) == value:
            raise ValueError("Choose a password different from the public demo.")
        return value


class StudentOut(StudentIn):
    id: int


class EnrollmentIn(CamelModel):
    course_id: Slug
    student_id: PositiveID


class EnrollmentOut(CamelModel):
    id: int
    course_id: str
    student_id: int
    enrolled_at: datetime


class EnrollmentDetail(EnrollmentOut):
    course_title: str
    student_name: str


class CourseStats(CamelModel):
    course_id: str
    enrolled: int


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(CamelModel):
    id: int
    email: str
    role: str
    student_id: int | None
    name: str | None = None


class Health(BaseModel):
    status: Literal["ok"] = "ok"
