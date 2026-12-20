"""Production startup checks. Use a migrated disposable PostgreSQL database."""

import os
import runpy
import secrets
import unittest
from unittest.mock import patch

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

import seed_catalog
from config import settings
from db import engine
from models import User
from schemas import Registration
from security import password_hash
from services import ServiceError, authenticate


class BootTests(unittest.TestCase):
    def test_only_mock_runs_a_full_index_before_serving(self):
        for mode in ("mock", "live"):
            commands = []
            env = {
                "AI_MODE": mode,
                "ENV": "development",
                "SECRET_KEY": secrets.token_hex(32),
                "DATABASE_URL": settings.database_url,
                "FRONTEND_ORIGIN": settings.frontend_origin,
            }
            with (
                self.subTest(mode=mode),
                patch.dict(os.environ, env),
                patch(
                    "subprocess.run",
                    side_effect=lambda args, out=commands, **kwargs: out.append(
                        args[-1]
                    ),
                ),
                patch(
                    "os.execvp",
                    side_effect=lambda name, args, out=commands: out.append(name),
                ),
            ):
                runpy.run_module("boot", run_name="__main__")
                expected = ["head", "seed_catalog.py"]
                if mode == "mock":
                    expected.append("reindex.py")
                self.assertEqual(commands, [*expected, "uvicorn"])


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(settings, "env", "production"))
        self.enterContext(
            patch.object(settings, "admin_email", "operator@example.test")
        )
        self.enterContext(
            patch.object(settings, "admin_password", secrets.token_hex(20))
        )
        connection = self.enterContext(engine.connect())
        self.addCleanup(connection.rollback)
        # Keep all test writes in a transaction-local table, even across seed commits.
        connection.exec_driver_sql(
            "CREATE TEMP TABLE users (LIKE users INCLUDING ALL) ON COMMIT DROP"
        )
        self.sessions = sessionmaker(
            bind=connection, join_transaction_mode="create_savepoint"
        )
        self.enterContext(patch.object(seed_catalog, "SessionLocal", self.sessions))

    def accounts(self):
        with self.sessions() as db:
            return db.execute(select(User.email, User.password_hash, User.role)).all()

    def test_production_seed_is_idempotent_and_admin_only(self):
        seed_catalog.seed()
        first = self.accounts()
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0].role, "admin")
        self.assertEqual(first[0].email, settings.admin_email)
        seed_catalog.seed()
        self.assertEqual(self.accounts(), first)

    def test_reused_demo_database_is_refused_without_modification(self):
        with self.sessions.begin() as db:
            db.add(
                User(
                    email="admin@example.com",
                    role="admin",
                    password_hash=password_hash.hash("admin-demo-password"),
                )
            )
        before = self.accounts()
        with self.assertRaisesRegex(SystemExit, "demo"):
            seed_catalog.seed()
        self.assertEqual(self.accounts(), before)

    def test_demo_student_detected_even_when_admin_already_changed(self):
        seed_catalog.seed()
        with self.sessions.begin() as db:
            db.add(
                User(
                    email="asel@example.com",
                    role="student",
                    password_hash=password_hash.hash("asel-demo-password"),
                )
            )
        before = self.accounts()
        with self.assertRaisesRegex(SystemExit, "demo"):
            seed_catalog.seed()
        self.assertEqual(self.accounts(), before)

    def test_demo_login_refused_even_when_server_runs_without_bootstrap(self):
        with self.sessions.begin() as db:
            db.add(
                User(
                    email="admin@example.com",
                    role="admin",
                    password_hash=password_hash.hash("admin-demo-password"),
                )
            )
        with self.sessions() as db, self.assertRaises(ServiceError) as error:
            authenticate(db, "Admin@example.com", "admin-demo-password")
        self.assertEqual(error.exception.code, "UNAUTHORIZED")

    def test_cannot_configure_demo_admin_credentials(self):
        settings.admin_email = "Admin@example.com"
        settings.admin_password = "admin-demo-password"
        with self.assertRaisesRegex(SystemExit, "demo"):
            seed_catalog.seed()
        self.assertEqual(self.accounts(), [])

    def test_registration_cannot_recreate_demo_credentials_and_block_a_restart(self):
        with self.assertRaises(ValidationError):
            Registration(
                name="Learner",
                email="Aigerim@example.com",
                password="aigerim-demo-pass",
            )
        Registration(
            name="Learner", email="Aigerim@example.com", password=secrets.token_hex(20)
        )
