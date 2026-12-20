"""lessons progress favorites and embeddings

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-20 23:07:12.438226

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


COURSE_CHECKS = {
    "slug": "char_length(id) <= 64 AND id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
    "title": "char_length(title) BETWEEN 3 AND 120",
    "description": "char_length(description) <= 2000",
    "level": "level IN ('beginner','intermediate','advanced')",
}


def upgrade() -> None:
    # Existing profiles are normalized in the same transaction. A collision
    # aborts migration instead of silently merging two students' enrollments.
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")
    op.execute("UPDATE students SET email = lower(email) WHERE email <> lower(email)")
    for table in ("students", "users"):
        op.create_check_constraint("email_lower", table, "email = lower(email)")
    for name, expression in COURSE_CHECKS.items():
        op.create_check_constraint(name, "courses", expression)

    op.create_table(
        "course_embeddings",
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("embedding", sa.ARRAY(sa.REAL()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "cardinality(embedding) > 0", name=op.f("course_embeddings_dimension_check")
        ),
        sa.CheckConstraint(
            "char_length(content_hash) > 0", name=op.f("course_embeddings_hash_check")
        ),
        sa.CheckConstraint(
            "char_length(model) > 0", name=op.f("course_embeddings_model_check")
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("course_embeddings_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("course_id", name=op.f("course_embeddings_pkey")),
    )
    op.create_index(
        op.f("course_embeddings_model_idx"),
        "course_embeddings",
        ["model"],
        unique=False,
    )
    op.create_table(
        "favorites",
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("favorites_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name=op.f("favorites_student_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("student_id", "course_id", name=op.f("favorites_pkey")),
    )
    op.create_index(
        op.f("favorites_course_id_idx"), "favorites", ["course_id"], unique=False
    )
    op.create_index(
        op.f("favorites_student_id_created_at_idx"),
        "favorites",
        ["student_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "lessons",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column(
            "description", sa.Text(), server_default=sa.text("''"), nullable=False
        ),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column(
            "is_preview", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("video_key", sa.Text(), nullable=True),
        sa.Column("video_type", sa.Text(), nullable=True),
        sa.Column("video_size", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR (video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL AND video_size > 0 AND video_type IN ('mp4','webm'))",
            name=op.f("lessons_video_check"),
        ),
        sa.CheckConstraint(
            "char_length(description) <= 2000", name=op.f("lessons_description_check")
        ),
        sa.CheckConstraint(
            "char_length(title) BETWEEN 3 AND 120", name=op.f("lessons_title_check")
        ),
        sa.CheckConstraint(
            "duration_seconds BETWEEN 1 AND 21600", name=op.f("lessons_duration_check")
        ),
        sa.CheckConstraint("position >= 1", name=op.f("lessons_position_check")),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("lessons_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("lessons_pkey")),
        sa.UniqueConstraint("video_key", name=op.f("lessons_video_key_key")),
    )
    op.create_index(
        op.f("lessons_course_id_position_id_idx"),
        "lessons",
        ["course_id", "position", "id"],
        unique=False,
    )
    op.create_table(
        "lesson_progress",
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("lesson_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lessons.id"],
            name=op.f("lesson_progress_lesson_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name=op.f("lesson_progress_student_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "student_id", "lesson_id", name=op.f("lesson_progress_pkey")
        ),
    )
    op.create_index(
        op.f("lesson_progress_lesson_id_idx"),
        "lesson_progress",
        ["lesson_id"],
        unique=False,
    )
    op.create_index(
        op.f("courses_is_elective_idx"), "courses", ["is_elective"], unique=False
    )
    op.create_index(op.f("courses_level_idx"), "courses", ["level"], unique=False)
    op.create_index(op.f("courses_likes_idx"), "courses", ["likes"], unique=False)
    op.create_index(op.f("courses_title_idx"), "courses", ["title"], unique=False)
    op.create_index(
        op.f("enrollments_enrolled_at_idx"),
        "enrollments",
        ["enrolled_at"],
        unique=False,
    )


def downgrade() -> None:
    for table in ("students", "users"):
        op.drop_constraint("email_lower", table, type_="check")
    for name in COURSE_CHECKS:
        op.drop_constraint(name, "courses", type_="check")
    op.drop_index(op.f("enrollments_enrolled_at_idx"), table_name="enrollments")
    op.drop_index(op.f("courses_title_idx"), table_name="courses")
    op.drop_index(op.f("courses_likes_idx"), table_name="courses")
    op.drop_index(op.f("courses_level_idx"), table_name="courses")
    op.drop_index(op.f("courses_is_elective_idx"), table_name="courses")
    op.drop_index(op.f("lesson_progress_lesson_id_idx"), table_name="lesson_progress")
    op.drop_table("lesson_progress")
    op.drop_index(op.f("lessons_course_id_position_id_idx"), table_name="lessons")
    op.drop_table("lessons")
    op.drop_index(op.f("favorites_student_id_created_at_idx"), table_name="favorites")
    op.drop_index(op.f("favorites_course_id_idx"), table_name="favorites")
    op.drop_table("favorites")
    op.drop_index(op.f("course_embeddings_model_idx"), table_name="course_embeddings")
    op.drop_table("course_embeddings")
