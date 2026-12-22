"""Course recommendations, semantic search and grounded questions (AI-02–07)."""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import Field, StringConstraints, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_index import Match, cosine, embed, mock_embedding, rank
from ai_provider import complete, model_call, require_provider
from auth import CurrentUser, SessionDep
from config import settings
from models import Course, Enrollment
from problem import responses
from schemas import CamelModel
from services import ServiceError, limit_ai

router = APIRouter(tags=["Course assistant"])
NO_MATCH = "There are no suitable courses in the catalog"
MOCK_ADVISOR = "mock-catalog-v1"
PromptText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
]


class RecommendationRequest(CamelModel):
    interests: PromptText


class Question(CamelModel):
    question: PromptText


class Recommendation(CamelModel):
    course_id: str
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]


class Suggestions(CamelModel):
    recommendations: list[Recommendation] = Field(min_length=1, max_length=5)


class Advice(CamelModel):
    recommendations: list[Recommendation] = Field(max_length=5)
    mode: str
    model: str


class GroundedAnswer(CamelModel):
    answer: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)
    ]
    sources: list[str]


class Answer(CamelModel):
    answer: str
    sources: list[Match]


def public(course: Course) -> dict:
    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "credits": course.credits,
        "level": course.level,
    }


def bad_response() -> ServiceError:
    return ServiceError(
        "AI_BAD_RESPONSE", "The assistant returned an invalid answer. Please try again."
    )


def course_facts(course: dict) -> str:
    unit = "credit" if course["credits"] == 1 else "credits"
    return f"{course['level'].capitalize()} level · {course['credits']} {unit}"


def offline_suggestions(text: str, courses: list[dict]) -> Suggestions:
    with model_call(MOCK_ADVISOR):
        interests = mock_embedding(text)

        def relevance(row: dict) -> float:
            vector = mock_embedding(
                f"{row['title']} {row['description']} {row['level']}"
            )
            return cosine(interests, vector)

        ranked = sorted(courses, key=relevance, reverse=True)
        return Suggestions(
            recommendations=[
                Recommendation(
                    course_id=course["id"],
                    reason=(
                        f"{course_facts(course)}. "
                        + (course["description"] or course["title"])
                    )[:300],
                )
                for course in ranked[:5]
            ]
        )


def recommend_for(interests: str, courses: list[dict]) -> Suggestions:
    eligible = {course["id"] for course in courses}
    for _ in range(2):
        try:
            if settings.ai_mode == "mock":
                result = offline_suggestions(interests, courses)
            else:
                reply = complete("advisor.md", interests, courses, Suggestions)
                result = Suggestions.model_validate_json(reply)
            ids = {item.course_id for item in result.recommendations}
            if len(ids) == len(result.recommendations) and ids <= eligible:
                return result
        except ValidationError:
            continue
    raise bad_response()


def find(db: Session, query: str, limit: int) -> list[tuple[Match, Course]]:
    # Return the connection borrowed for authentication before making a network call.
    db.commit()
    return rank(db, embed(query), limit, threshold=settings.search_min_score)


def answer_for(question: str, sources: list[Match], courses: list[dict]) -> Answer:
    if not courses:
        return Answer(answer=NO_MATCH, sources=[])
    if settings.ai_mode == "mock":
        with model_call(MOCK_ADVISOR):
            top = courses[0]
            return Answer(
                answer=f"{top['title']} ({course_facts(top)}). {top['description']}",
                sources=sources,
            )
    for _ in range(2):
        reply = complete("answer.md", question, courses, GroundedAnswer)
        try:
            result = GroundedAnswer.model_validate_json(reply)
        except ValidationError:
            continue
        # Never trust titles, scores or references from model output.
        verified = [match for match in sources if match.course_id in result.sources]
        if not verified:
            return Answer(answer=NO_MATCH, sources=[])
        return Answer(answer=result.answer, sources=verified)
    raise bad_response()


@router.post(
    "/ai/recommend", response_model=Advice, responses=responses(401, 422, 429, 502, 503)
)
def recommend(body: RecommendationRequest, user: CurrentUser, db: SessionDep):
    """Suggest up to five courses excluding current enrollments."""
    limit_ai(user.id)
    require_provider()
    stmt = select(Course).order_by(Course.id)
    if user.student_id is not None:
        enrolled = select(Enrollment.course_id).where(
            Enrollment.student_id == user.student_id
        )
        stmt = stmt.where(Course.id.not_in(enrolled))
    courses = [public(course) for course in db.scalars(stmt)]
    db.commit()
    model = MOCK_ADVISOR if settings.ai_mode == "mock" else settings.openai_model
    items = recommend_for(body.interests, courses).recommendations if courses else []
    return Advice(recommendations=items, mode=settings.ai_mode, model=model)


@router.get(
    "/search", response_model=list[Match], responses=responses(401, 422, 429, 503)
)
def search(
    user: CurrentUser,
    db: SessionDep,
    q: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)
    ],
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
):
    """Find courses by cosine similarity without calling the chat model."""
    limit_ai(user.id)
    require_provider()
    return [match for match, _ in find(db, q, limit)]


@router.post(
    "/ai/ask", response_model=Answer, responses=responses(401, 422, 429, 502, 503)
)
def ask(body: Question, user: CurrentUser, db: SessionDep):
    """Answer from at most four relevant courses and return verified sources."""
    limit_ai(user.id)
    require_provider()
    found = find(db, body.question, 4)
    sources = [match for match, _ in found]
    courses = [public(course) for _, course in found]
    db.commit()
    return answer_for(body.question, sources, courses)
