"""Backend unit tests for SEC-01, SEC-12, RT-01–03, and VID-04–05 (Issue #4)."""

import secrets
import tempfile
import unittest
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import models
import realtime
from config import settings
from db import engine, get_db
from main import app
from security import create_access_token, password_hash

SAMPLE_MP4 = b"\x00\x00\x00\x18ftypmp42" + b"0123456789abcdef" * 4


class BackendSecurityBase(unittest.TestCase):
    """Run against a rolled-back transaction savepoint so tests leave no rows behind."""

    def setUp(self):
        connection = engine.connect()
        self.addCleanup(connection.close)
        transaction = connection.begin()
        self.addCleanup(transaction.rollback)
        self.db = Session(bind=connection, join_transaction_mode="create_savepoint")
        self.addCleanup(self.db.close)
        app.dependency_overrides[get_db] = lambda: self.db
        self.addCleanup(app.dependency_overrides.pop, get_db, None)
        self.client = self.enterContext(TestClient(app))
        self.password = f"pw-{secrets.token_hex(10)}"

    def make_user(self, *, admin: bool = False):
        email = f"sec-{secrets.token_hex(8)}@example.com"
        student_id = None
        if not admin:
            student = models.Student(email=email, name="Security Tester")
            self.db.add(student)
            self.db.flush()
            student_id = student.id
        account = models.User(
            role="admin" if admin else "student",
            email=email,
            password_hash=password_hash.hash(self.password),
            student_id=student_id,
        )
        self.db.add(account)
        self.db.commit()
        token = create_access_token(account.id)
        return {"Authorization": f"Bearer {token}"}, account, student_id, token

    def make_course_with_lesson(self, video_dir: Path, *, is_preview: bool = False):
        course = models.Course(
            id=f"sec-course-{secrets.token_hex(6)}",
            title="Security Test Course",
            description="Course for backend access boundary tests.",
            credits=3,
            level="intermediate",
            is_elective=False,
        )
        self.db.add(course)
        self.db.flush()
        key = f"{secrets.token_hex(12)}.mp4"
        (video_dir / key).write_bytes(SAMPLE_MP4)
        lesson = models.Lesson(
            course_id=course.id,
            title="Protected Lesson",
            description="Private stream test lesson.",
            position=1,
            duration_seconds=14,
            is_preview=is_preview,
            video_key=key,
            video_type="mp4",
            video_size=len(SAMPLE_MP4),
        )
        self.db.add(lesson)
        self.db.commit()
        return course, lesson


class WebSocketTicketAndPrivacyTests(BackendSecurityBase):
    def test_missing_expired_and_reused_tickets_refused_and_fresh_ticket_reconnects(
        self,
    ):
        headers, account, _, _ = self.make_user()
        origin = {"Origin": settings.origins[0]}

        # Missing ticket query parameter is refused with 4401 and guest actor log.
        with (
            self.assertLogs("realtime", level="WARNING") as logs,
            self.assertRaises(Exception) as missing_err,
            self.client.websocket_connect("/ws", headers=origin),
        ):
            self.fail("WebSocket accepted without a ticket")
        self.assertEqual(getattr(missing_err.exception, "code", None), 4401)
        self.assertIn("actor=guest", "\n".join(logs.output))

        # Foreign Origin is refused with 4401.
        ticket_resp = self.client.post("/ws/ticket", headers=headers)
        self.assertEqual(ticket_resp.status_code, 200)
        self.assertEqual(ticket_resp.headers.get("cache-control"), "no-store")
        ticket = ticket_resp.json()["ticket"]
        with (
            self.assertRaises(Exception) as origin_err,
            self.client.websocket_connect(
                f"/ws?ticket={ticket}", headers={"Origin": "https://evil.example"}
            ),
        ):
            self.fail("WebSocket accepted with foreign Origin")
        self.assertEqual(getattr(origin_err.exception, "code", None), 4401)

        # Expired ticket is refused with 4401.
        expired_ticket = f"expired-{secrets.token_urlsafe(12)}"
        realtime._tickets[expired_ticket] = (account.id, monotonic() - 5)
        with (
            self.assertRaises(Exception) as expired_err,
            self.client.websocket_connect(
                f"/ws?ticket={expired_ticket}", headers=origin
            ),
        ):
            self.fail("WebSocket accepted with expired ticket")
        self.assertEqual(getattr(expired_err.exception, "code", None), 4401)

        # Original valid ticket succeeds once, responds to ping with pong, then cannot be reused.
        with self.client.websocket_connect(f"/ws?ticket={ticket}", headers=origin) as ws:
            ws.send_json({"type": "ping"})
            self.assertEqual(ws.receive_json(), {"type": "pong"})

        with (
            self.assertRaises(Exception) as reuse_err,
            self.client.websocket_connect(f"/ws?ticket={ticket}", headers=origin),
        ):
            self.fail("WebSocket accepted a reused ticket")
        self.assertEqual(getattr(reuse_err.exception, "code", None), 4401)

        # Reconnecting with a freshly issued ticket succeeds.
        fresh = self.client.post("/ws/ticket", headers=headers).json()["ticket"]
        with self.client.websocket_connect(f"/ws?ticket={fresh}", headers=origin) as ws:
            ws.send_json({"type": "ping"})
            self.assertEqual(ws.receive_json(), {"type": "pong"})

    def test_broadcast_events_contain_only_public_counters_and_no_pii(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        course, _ = self.make_course_with_lesson(Path(tmp))
        headers, account, student_id, token = self.make_user()
        origin = {"Origin": settings.origins[0]}
        ticket = self.client.post("/ws/ticket", headers=headers).json()["ticket"]

        with self.client.websocket_connect(f"/ws?ticket={ticket}", headers=origin) as ws:
            like = self.client.post(f"/courses/{course.id}/like", headers=headers)
            self.assertEqual(like.status_code, 200)
            like_event = ws.receive_json()
            self.assertEqual(
                set(like_event.keys()), {"type", "courseId", "likes"}
            )
            self.assertEqual(like_event["type"], "course.liked")
            self.assertEqual(like_event["courseId"], course.id)

            enroll = self.client.post(
                "/enrollments",
                json={"studentId": student_id, "courseId": course.id},
                headers=headers,
            )
            self.assertEqual(enroll.status_code, 201)
            enroll_event = ws.receive_json()
            self.assertEqual(
                set(enroll_event.keys()), {"type", "courseId", "enrolled"}
            )
            self.assertEqual(enroll_event["type"], "enrollment.created")

            combined = f"{like_event} {enroll_event}"
            for secret in (account.email, "Security Tester", token, self.password):
                self.assertNotIn(secret, combined)


class VideoAccessAndProgressTests(BackendSecurityBase):
    def test_locked_video_range_revocation_and_progress_isolation(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(settings, "video_dir", Path(tmp)))
        course, lesson = self.make_course_with_lesson(Path(tmp), is_preview=False)
        owner_headers, _, owner_sid, _ = self.make_user()
        other_headers, _, _, _ = self.make_user()

        # Denied before enrollment.
        self.assertEqual(
            self.client.get(f"/lessons/{lesson.id}/video", headers=owner_headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.put(
                f"/lessons/{lesson.id}/progress",
                json={"completed": True},
                headers=owner_headers,
            ).status_code,
            403,
        )

        # Enroll owner -> 200 full video, 206 valid Range, 416 invalid Range.
        enr = self.client.post(
            "/enrollments",
            json={"studentId": owner_sid, "courseId": course.id},
            headers=owner_headers,
        )
        self.assertEqual(enr.status_code, 201)
        enrollment_id = enr.json()["id"]

        full = self.client.get(f"/lessons/{lesson.id}/video", headers=owner_headers)
        self.assertEqual(full.status_code, 200)
        self.assertEqual(full.content, SAMPLE_MP4)

        partial = self.client.get(
            f"/lessons/{lesson.id}/video",
            headers={**owner_headers, "Range": "bytes=0-9"},
        )
        self.assertEqual(partial.status_code, 206)
        self.assertEqual(partial.content, SAMPLE_MP4[:10])
        self.assertEqual(
            partial.headers.get("content-range"), f"bytes 0-9/{len(SAMPLE_MP4)}"
        )
        self.assertEqual(partial.headers.get("content-length"), "10")

        bad_range = self.client.get(
            f"/lessons/{lesson.id}/video",
            headers={**owner_headers, "Range": "bytes=999999-"},
        )
        self.assertEqual(bad_range.status_code, 416)
        self.assertEqual(
            bad_range.headers.get("content-range"), f"bytes */{len(SAMPLE_MP4)}"
        )

        # Owner marks progress; another student is refused both progress mutation and owner list.
        marked = self.client.put(
            f"/lessons/{lesson.id}/progress",
            json={"completed": True},
            headers=owner_headers,
        )
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(marked.json()["completedLessons"], 1)

        self.assertEqual(
            self.client.put(
                f"/lessons/{lesson.id}/progress",
                json={"completed": False},
                headers=other_headers,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/students/{owner_sid}/enrollments", headers=other_headers
            ).status_code,
            403,
        )

        # Cancel enrollment -> immediate 403 on video, visible progress resets to 0.
        cancel = self.client.delete(
            f"/enrollments/{enrollment_id}", headers=owner_headers
        )
        self.assertEqual(cancel.status_code, 204)
        self.assertEqual(
            self.client.get(f"/lessons/{lesson.id}/video", headers=owner_headers).status_code,
            403,
        )
        hidden = self.client.get(
            f"/courses/{course.id}/progress", headers=owner_headers
        )
        self.assertEqual(hidden.status_code, 200)
        self.assertEqual(hidden.json()["completedLessons"], 0)

        # Re-enroll -> previous completion mark is preserved and video access returns.
        reenroll = self.client.post(
            "/enrollments",
            json={"studentId": owner_sid, "courseId": course.id},
            headers=owner_headers,
        )
        self.assertEqual(reenroll.status_code, 201)
        restored = self.client.get(
            f"/courses/{course.id}/progress", headers=owner_headers
        )
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.json()["completedLessons"], 1)
        self.assertEqual(
            self.client.get(f"/lessons/{lesson.id}/video", headers=owner_headers).status_code,
            200,
        )


class OutageAndLogHygieneTests(BackendSecurityBase):
    def test_database_outage_returns_safe_503_and_recovers(self):
        def broken_db():
            raise OperationalError(
                "SELECT 1",
                {},
                Exception("postgresql://catalog:secret-db-pass@db:5432/catalog down"),
            )

        app.dependency_overrides[get_db] = broken_db
        with self.assertLogs("problem", level="ERROR"):
            outage = self.client.get("/courses")
        self.assertEqual(outage.status_code, 503)
        self.assertEqual(outage.headers["content-type"], "application/problem+json")
        self.assertEqual(outage.json()["detail"], "Database temporarily unavailable.")
        for forbidden in (
            "Traceback",
            "OperationalError",
            "postgresql://",
            "secret-db-pass",
            "db:5432",
        ):
            self.assertNotIn(forbidden, outage.text)

        # Restoring DB connection immediately recovers normal 200 responses.
        app.dependency_overrides[get_db] = lambda: self.db
        recovered = self.client.get("/courses")
        self.assertEqual(recovered.status_code, 200)

    def test_refusals_log_401_403_429_without_leaking_secrets_or_ai_prompts(self):
        student_headers, account, _, valid_token = self.make_user()
        fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI5OTkifQ.secret-sig-marker"
        fake_api_key = "sk-test-secret-openai-key-marker"
        prompt_marker = "private-ai-prompt-marker-xyz"
        wrong_password = "wrong-password-secret-marker"

        with (
            patch.object(settings, "openai_api_key", fake_api_key),
            self.assertLogs("problem", level="WARNING") as problem_logs,
        ):
            # 401 with invalid JWT
            r401 = self.client.get(
                "/me", headers={"Authorization": f"Bearer {fake_jwt}"}
            )
            self.assertEqual(r401.status_code, 401)

            # 403 student attempting admin analytics
            r403 = self.client.get("/admin/analytics", headers=student_headers)
            self.assertEqual(r403.status_code, 403)

            # 429 rate-limited login after 5 failed attempts
            for _ in range(5):
                self.client.post(
                    "/auth/login",
                    data={"username": account.email, "password": wrong_password},
                )
            r429 = self.client.post(
                "/auth/login",
                data={"username": account.email, "password": wrong_password},
            )
            self.assertEqual(r429.status_code, 429)

            # AI ask request should not log prompt text or API key
            with self.assertLogs("ai_provider", level="INFO") as ai_logs:
                r_ai = self.client.post(
                    "/ai/ask",
                    json={"question": prompt_marker},
                    headers=student_headers,
                )
                self.assertEqual(r_ai.status_code, 200)

        all_logs = "\n".join(problem_logs.output + ai_logs.output)
        self.assertIn("status=401", all_logs)
        self.assertIn("status=403", all_logs)
        self.assertIn("status=429", all_logs)
        for sensitive in (
            fake_jwt,
            valid_token,
            fake_api_key,
            prompt_marker,
            wrong_password,
            self.password,
        ):
            self.assertNotIn(sensitive, all_logs)
