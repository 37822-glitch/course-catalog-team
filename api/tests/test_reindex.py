"""Live CLI status against transaction-local tables, without external requests."""

import runpy
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from sqlalchemy.orm import sessionmaker

from config import settings
from db import engine
from models import Course, CourseEmbedding


class ReindexTests(unittest.TestCase):
    def setUp(self):
        connection = self.enterContext(engine.connect())
        self.addCleanup(connection.rollback)
        connection.exec_driver_sql(
            "CREATE TEMP TABLE courses (LIKE courses INCLUDING ALL) ON COMMIT DROP"
        )
        connection.exec_driver_sql(
            "CREATE TEMP TABLE course_embeddings "
            "(LIKE course_embeddings INCLUDING ALL) ON COMMIT DROP"
        )
        self.sessions = sessionmaker(
            bind=connection, join_transaction_mode="create_savepoint"
        )
        self.enterContext(patch("db.SessionLocal", self.sessions))
        self.enterContext(patch("ai_index.SessionLocal", self.sessions))
        self.enterContext(patch.object(settings, "ai_mode", "live"))
        self.enterContext(patch.object(settings, "openai_api_key", None))
        self.enterContext(patch.object(settings, "embedding_dimensions", 2))
        self.output = self.enterContext(redirect_stdout(StringIO()))
        with self.sessions.begin() as db:
            db.add(
                Course(
                    id="python",
                    title="Python",
                    description="Build APIs",
                    credits=3,
                    level="beginner",
                )
            )

    def test_missing_embedding_and_unavailable_provider_fail_the_command(self):
        with (
            self.assertLogs("ai_index", "WARNING"),
            self.assertRaises(SystemExit) as error,
        ):
            runpy.run_module("reindex", run_name="__main__")
        self.assertIn("1", str(error.exception))
        self.assertIn("embedding", str(error.exception))

    def test_changed_content_cannot_pass_with_a_stale_vector(self):
        with patch("ai_index.embed", return_value=[1.0, 0.0]):
            runpy.run_module("reindex", run_name="__main__")
        with self.sessions.begin() as db:
            db.get(Course, "python").title = "More Python"
        with self.assertLogs("ai_index", "WARNING"), self.assertRaises(SystemExit):
            runpy.run_module("reindex", run_name="__main__")

    def test_current_index_succeeds_without_repeating_provider_calls(self):
        with patch("ai_index.embed", return_value=[1.0, 0.0]):
            runpy.run_module("reindex", run_name="__main__")
        with self.assertNoLogs("ai_index", "WARNING"):
            runpy.run_module("reindex", run_name="__main__")
        self.assertIn("Updated 0 of 1", self.output.getvalue())
        with self.sessions() as db:
            self.assertEqual(db.get(CourseEmbedding, "python").embedding, [1.0, 0.0])
