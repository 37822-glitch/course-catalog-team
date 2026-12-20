"""Versioned embeddings, safe incremental indexing and cosine ranking."""

import hashlib
import logging
import math
import re

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ai_provider import client, model_call, unavailable
from config import settings
from db import SessionLocal
from models import Course, CourseEmbedding
from schemas import CamelModel
from services import ServiceError

log = logging.getLogger(__name__)

# The offline model canonicalizes a few common English synonyms before hashing.
# This is a finite glossary, not semantic inference. Bump the version on changes.
MOCK_MODEL = "hashed-words-en-v1"
CONCEPTS = {
    "charts": "chart plots plot graphs graph visualization visualisation",
    "security": "safety secure protection cybersecurity",
    "authentication": "authenticate login logins passwords password",
    "assistant": "chatbot chatbots bot bots",
    "deployment": "deploy deploying releases rollout rollouts",
    "database": "databases db",
    "postgresql": "postgres",
    "interfaces": "ui interface",
    "predictions": "prediction forecasting forecasts",
    "containers": "container containerization",
    "typescript": "ts",
    "websockets": "websocket sockets socket",
}
ALIASES = {word: key for key, group in CONCEPTS.items() for word in group.split()}
STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "can",
        "course",
        "courses",
        "do",
        "does",
        "for",
        "from",
        "get",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "learn",
        "me",
        "my",
        "of",
        "on",
        "or",
        "should",
        "study",
        "teach",
        "that",
        "the",
        "there",
        "to",
        "want",
        "what",
        "where",
        "which",
        "will",
        "with",
        "would",
        "you",
    ]
)


class Match(CamelModel):
    course_id: str
    title: str
    score: float


def embedding_model() -> str:
    return MOCK_MODEL if settings.ai_mode == "mock" else settings.openai_embedding_model


def mock_embedding(text: str) -> list[float]:
    vector = [0.0] * settings.embedding_dimensions
    for term in re.findall(r"[^\W_]+", text.casefold()):
        if term in STOP:
            continue
        token = ALIASES.get(term, term)
        digest = hashlib.blake2b(token.encode(), digest_size=9).digest()
        bucket = int.from_bytes(digest[:8], "big") % len(vector)
        vector[bucket] += 1.0 if digest[-1] & 1 else -1.0
    return vector


def embed(text: str) -> list[float]:
    model = embedding_model()
    with model_call(model) as usage:
        if settings.ai_mode == "mock":
            return mock_embedding(text)
        with client() as api:
            result = api.embeddings.create(
                input=text,
                model=model,
                dimensions=settings.embedding_dimensions,
                encoding_format="float",
            )
        if result.usage:
            usage["tokens"] = result.usage.total_tokens
        if (
            not result.data
            or len(result.data[0].embedding) != settings.embedding_dimensions
        ):
            raise unavailable()
        return result.data[0].embedding


def cosine(left: list[float], right: list[float]) -> float:
    size = math.hypot(*left) * math.hypot(*right)
    if not size:
        return 0.0
    return max(-1.0, min(1.0, math.sumprod(left, right) / size))


def content(course: Course) -> str:
    return f"{course.title}\n{course.description}\n{course.level}"


def fingerprint(course: Course) -> str:
    return hashlib.sha256(content(course).encode()).hexdigest()


def current(course: Course, row: CourseEmbedding | None) -> bool:
    return (
        row is not None
        and row.model == embedding_model()
        and len(row.embedding) == settings.embedding_dimensions
        and row.content_hash == fingerprint(course)
    )


def refresh(course_id: str) -> bool:
    """Compute without holding a connection. Avoid overwriting a concurrent edit."""
    with SessionLocal() as db:
        course = db.get(Course, course_id)
        if course is None or current(course, db.get(CourseEmbedding, course_id)):
            return False
        text, digest = content(course), fingerprint(course)
    vector = embed(text)
    with SessionLocal.begin() as db:
        course = db.get(Course, course_id, with_for_update=True)
        if course is None or fingerprint(course) != digest:
            return False
        db.merge(
            CourseEmbedding(
                course_id=course_id,
                model=embedding_model(),
                content_hash=digest,
                embedding=vector,
            )
        )
    return True


def update_course(course_id: str) -> bool:
    """Best effort after commit. A failed index operation never rolls back a course."""
    try:
        return refresh(course_id)
    except (ServiceError, SQLAlchemyError, ValueError, TypeError):
        log.warning("Index update deferred for course=%s", course_id)
        return False


def rank(
    db: Session,
    vector: list[float],
    limit: int,
    *,
    exclude: str | None = None,
    threshold: float = -1,
) -> list[tuple[Match, Course]]:
    stmt = (
        select(Course, CourseEmbedding)
        .join(CourseEmbedding)
        .where(CourseEmbedding.model == embedding_model())
    )
    matches = []
    for course, row in db.execute(stmt):
        if course.id == exclude or not current(course, row):
            continue
        score = cosine(vector, row.embedding)
        if score >= threshold:
            match = Match(course_id=course.id, title=course.title, score=score)
            matches.append((match, course))
    matches.sort(key=lambda pair: (-pair[0].score, pair[0].course_id))
    return matches[:limit]
