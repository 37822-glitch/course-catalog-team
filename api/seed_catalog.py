"""Initial catalog fixtures. Never reset user changes on restart."""

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from config import settings
from db import SessionLocal
from demo_accounts import DEMO_ADMIN, DEMO_LOGINS
from models import Course, Enrollment, Lesson, LessonProgress, Student, User
from security import password_hash

CATALOG = [
    (
        "modern-frontend",
        "Modern Frontend Development",
        "Build fast, accessible interfaces with React and Next.js. Move from reusable components to a complete web application.",
        5,
        False,
        186,
        "intermediate",
        [
            "Thinking in components",
            "From props to state",
            "Rendering on the server",
            "Deploy a Next.js application",
        ],
    ),
    (
        "ai-integration",
        "AI & LLM Integration",
        "Build an AI assistant with Python and the OpenAI API. Learn to design prompts, search embeddings and ground answers in real data.",
        5,
        True,
        248,
        "beginner",
        [
            "How language models work",
            "Your first prompt",
            "Finding context with embeddings",
            "Answers with sources",
        ],
    ),
    (
        "web-security",
        "Web Security Essentials",
        "Protect web applications from XSS, CSRF and injection. Implement secure authentication with JWT and test access controls.",
        4,
        False,
        159,
        "intermediate",
        ["Trust boundaries", "Session security", "Protecting a form"],
    ),
    (
        "backend-fastapi",
        "Python & FastAPI",
        "Build REST endpoints in Python, validate requests with Pydantic and connect a PostgreSQL database to FastAPI.",
        5,
        False,
        126,
        "beginner",
        ["A first endpoint", "Input validation", "Database sessions"],
    ),
    (
        "databases-postgresql",
        "PostgreSQL for Developers",
        "Design relational databases with SQL, plan indexes and migrate a live schema with Alembic and SQLAlchemy.",
        5,
        False,
        114,
        "intermediate",
        [
            "Choose a primary key",
            "Joining tables",
            "Reading query plans",
            "Schema migrations",
        ],
    ),
    (
        "api-design",
        "REST & GraphQL Design",
        "Compare REST and GraphQL APIs. Design resource URLs, write a schema and avoid redundant queries with DataLoader.",
        4,
        True,
        103,
        "advanced",
        ["Resource design", "GraphQL types", "Batching related data"],
    ),
    (
        "interaction-design",
        "Interaction Design",
        "Prototype accessible interfaces and turn feedback into useful states. Design for the keyboard, touch and responsive layouts.",
        3,
        True,
        99,
        "beginner",
        ["Map a user journey", "Prototype a screen", "Test usability"],
    ),
    (
        "cloud-native",
        "Containers & Deployment",
        "Package a web application with Docker Compose, configure a reverse proxy and deploy with a working CI pipeline.",
        4,
        False,
        96,
        "advanced",
        ["Images and layers", "Compose services", "Continuous delivery"],
    ),
    (
        "typescript",
        "Practical TypeScript",
        "Model a React application with TypeScript. Narrow unions, reuse generic types and handle API responses safely.",
        4,
        True,
        87,
        "intermediate",
        ["Typing data", "Narrowing unions", "Generic components"],
    ),
    (
        "data-visualization",
        "Data Visualization",
        "Turn raw data into meaningful interactive charts. Use Python to compare distributions and build a dashboard.",
        4,
        True,
        82,
        "beginner",
        ["Encode a value", "Compare groups", "Build a dashboard"],
    ),
    (
        "machine-learning",
        "Applied Machine Learning",
        "Train a classifier with Python and evaluate its predictions. Compare algorithms and make sense of model metrics.",
        5,
        True,
        75,
        "advanced",
        ["Prepare a dataset", "Train your model", "Measure accuracy"],
    ),
    (
        "realtime-web",
        "Real-time Web Apps",
        "Build a live application with WebSockets. Authenticate clients, broadcast events and restore connections after network failures.",
        4,
        False,
        63,
        "advanced",
        ["Open a socket", "Publish events", "Recover after disconnects"],
    ),
]
PEOPLE = [
    "Aigerim Sadykova",
    "Daniyar Bekov",
    "Asel Omarova",
    "Amir Sapar",
    "Amina Toleu",
    "Miras Kim",
    "Aliya Idris",
    "Arman Dosov",
]


def seed():
    files = []
    with SessionLocal() as db:
        if settings.production:
            # A reused development volume must never publish demo accounts.
            users = db.scalars(select(User).where(User.email.in_(DEMO_LOGINS.keys())))
            for user in users:
                if password_hash.verify(DEMO_LOGINS[user.email], user.password_hash):
                    raise SystemExit(
                        "Existing demo credentials found. Configure a separate production database."
                    )
            if db.scalar(select(User).where(User.role == "admin")):
                return
            if (
                not settings.admin_email
                or not 15 <= len(settings.admin_password or "") <= 128
            ):
                raise SystemExit(
                    "Set ADMIN_EMAIL and ADMIN_PASSWORD (15–128 characters)"
                )
            email = settings.admin_email.strip().lower()
            if not email or settings.admin_password in DEMO_LOGINS.values():
                raise SystemExit(
                    "Choose a production admin email and a non-demo password."
                )
            db.add(
                User(
                    email=email,
                    role="admin",
                    password_hash=password_hash.hash(settings.admin_password),
                )
            )
            db.commit()
            return
        if db.scalar(select(User.id).limit(1)) is not None:
            return
        sample = Path(__file__).parent / "seed" / "sample.mp4"
        settings.video_dir.mkdir(parents=True, exist_ok=True)
        try:
            lessons = {}
            for (
                slug,
                title,
                description,
                credits,
                elective,
                likes,
                level,
                topics,
            ) in CATALOG:
                db.add(
                    Course(
                        id=slug,
                        title=title,
                        description=description,
                        credits=credits,
                        is_elective=elective,
                        likes=likes,
                        level=level,
                    )
                )
                db.flush()
                lessons[slug] = []
                for i, topic in enumerate(topics, 1):
                    filename = f"{uuid4()}.mp4"
                    target = settings.video_dir / filename
                    files.append(target)
                    shutil.copyfile(sample, target)
                    lesson = Lesson(
                        course_id=slug,
                        title=topic,
                        position=i,
                        is_preview=i == 1,
                        duration_seconds=14,
                        video_key=filename,
                        video_type="mp4",
                        video_size=target.stat().st_size,
                        description=f"{topic}. {description} This short sample clip demonstrates the player and progress controls.",
                    )
                    db.add(lesson)
                    lessons[slug].append(lesson)
            students = [
                Student(name=name, email=f"{name.split()[0].lower()}@example.com")
                for name in PEOPLE
            ]
            db.add_all(students)
            db.flush()
            db.add(
                User(
                    email=DEMO_ADMIN,
                    role="admin",
                    password_hash=password_hash.hash(DEMO_LOGINS[DEMO_ADMIN]),
                )
            )
            for person in students:
                password = DEMO_LOGINS.get(person.email)
                if password is None:
                    continue
                db.add(
                    User(
                        email=person.email,
                        role="student",
                        student_id=person.id,
                        password_hash=password_hash.hash(password),
                    )
                )
            for i, courses in enumerate(
                [[0, 1], [0, 3, 1], [], [1, 2, 5], [7, 0], [1, 2, 3], [4, 5], [1, 4, 8]]
            ):
                for j, index in enumerate(courses):
                    slug = CATALOG[index][0]
                    date = datetime.now(UTC) - timedelta(days=(i * 3 + j * 5) % 28)
                    db.add(
                        Enrollment(
                            course_id=slug, student_id=students[i].id, enrolled_at=date
                        )
                    )
                    for lesson in lessons[slug][: (i + j + 1) % 4]:
                        db.add(
                            LessonProgress(
                                lesson_id=lesson.id, student_id=students[i].id
                            )
                        )
            db.commit()
        except BaseException:
            for target in files:
                target.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    seed()
