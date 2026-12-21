"""Run against a migrated disposable PostgreSQL database with unittest discover."""

import secrets
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import models
from db import engine, get_db
from main import app
from security import create_access_token, password_hash


class CoreAPITests(unittest.TestCase):
    """Use a savepoint so API commits don't leave user data behind."""

    def setUp(self):
        connection = engine.connect()
        self.addCleanup(connection.close)
        transaction = connection.begin()
        self.addCleanup(transaction.rollback)
        self.db = Session(bind=connection, join_transaction_mode="create_savepoint")
        self.addCleanup(self.db.close)
        app.dependency_overrides[get_db] = lambda: self.db
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.client = self.enterContext(TestClient(app))
        self.key = secrets.token_hex(8)
        self.email = f"core-{self.key}@example.test"
        self.password = secrets.token_hex(10)
        self.course = {
            "id": "test-" + self.key,
            "title": "Test course",
            "description": "One test subject",
            "credits": 2,
            "isElective": True,
            "level": "beginner",
        }

    def user(self, admin=False):
        email = f"user-{secrets.token_hex(8)}@example.com"
        student_id = None
        if not admin:
            student = models.Student(email=email, name="Test User")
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
        return {
            "Authorization": "Bearer " + create_access_token(account.id)
        }, student_id

    def test_registration_and_normalization(self):
        body = {
            "name": "One User",
            "email": self.email.upper(),
            "password": self.password,
        }
        result = self.client.post("/auth/register", json=body)
        self.assertEqual(result.status_code, 201, result.text)
        headers = {"Authorization": "Bearer " + result.json()["access_token"]}
        self.assertEqual(
            self.client.get("/me", headers=headers).json()["email"], self.email
        )
        duplicate = self.client.post(
            "/auth/register", json={**body, "email": self.email}
        )
        self.assertEqual(duplicate.status_code, 409)
        self.assertTrue(duplicate.json()["type"].endswith("/email-taken"))
        profile = select(models.Student).where(models.Student.email == self.email)
        self.assertIsNotNone(self.db.scalars(profile).one())

    def test_existing_admin_cannot_leave_orphan_student(self):
        self.user(admin=True)
        email = self.db.scalar(
            select(models.User.email).where(models.User.role == "admin")
        )
        result = self.client.post(
            "/auth/register",
            json={"name": "A Student", "email": email, "password": self.password},
        )
        self.assertEqual(result.status_code, 409)
        self.assertIsNone(
            self.db.scalar(select(models.Student).where(models.Student.email == email))
        )

    def test_invalid_fields_privacy(self):
        for length in (14, 129):
            password = "x" * length
            invalid = self.client.post(
                "/auth/register",
                json={"name": "Student", "email": self.email, "password": password},
            )
            self.assertEqual(invalid.status_code, 422)
            self.assertEqual(
                invalid.headers["content-type"], "application/problem+json"
            )
            self.assertEqual(set(invalid.json()["errors"][0]), {"field", "message"})
            self.assertNotIn(password, invalid.text)

    def test_login_rate_limit(self):
        for email in [
            self.email,
            self.email.upper(),
            self.email,
            self.email,
            self.email,
        ]:
            invalid = self.client.post(
                "/auth/login", data={"username": email, "password": self.password}
            )
            self.assertEqual(invalid.status_code, 401)
        blocked = self.client.post(
            "/auth/login", data={"username": self.email, "password": self.password}
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked.headers["retry-after"]), 0)

    def test_public_and_protected_endpoints(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        for query in ("sort=other", "level=x", "page=0", "page_size=101"):
            self.assertEqual(self.client.get("/courses?" + query).status_code, 422)
        for route in ("/students/42", "/students/42/enrollments"):
            self.assertEqual(self.client.get(route).status_code, 401)
        for route in ("/courses", "/courses/missing/like", "/students"):
            self.assertEqual(self.client.post(route).status_code, 401)

    def test_course_management_and_enrollment_constraints(self):
        admin, _ = self.user(admin=True)
        owner, student_id = self.user()
        other, _ = self.user()
        path = "/courses/" + self.course["id"]
        result = self.client.post("/courses", json=self.course, headers=admin)
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(result.json()["likes"], 0)
        self.assertEqual(
            self.client.post("/courses", json=self.course, headers=admin).status_code,
            409,
        )
        update = {k: v for k, v in self.course.items() if k != "id"}
        self.assertEqual(
            self.client.put(
                path, json={**update, "likes": 1}, headers=admin
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.put(path, json=update, headers=admin).status_code, 200
        )
        self.assertEqual(
            self.client.post(path + "/like", headers=owner).json()["likes"], 1
        )
        body = {"courseId": self.course["id"], "studentId": student_id}
        self.assertEqual(
            self.client.post("/enrollments", json=body, headers=other).status_code, 403
        )
        enrolled = self.client.post("/enrollments", json=body, headers=owner)
        self.assertEqual(enrolled.status_code, 201)
        self.assertEqual(self.client.get(path).json()["enrolledCount"], 1)
        self.assertEqual(self.client.delete(path, headers=admin).status_code, 409)
        enrollment = f"/enrollments/{enrolled.json()['id']}"
        self.assertEqual(self.client.delete(enrollment, headers=other).status_code, 403)
        self.assertEqual(self.client.delete(enrollment, headers=owner).status_code, 204)
        self.assertEqual(self.client.delete(enrollment, headers=owner).status_code, 404)
        self.assertEqual(self.client.delete(path, headers=admin).status_code, 204)
        response = self.client.post("/enrollments", json=body, headers=owner)
        self.assertEqual(response.status_code, 404)

    def test_graphql_guards_private_data(self):
        owner, student_id = self.user()
        other, _ = self.user()
        query = {"query": f"{{ student(id:{student_id}) {{ name }} }}"}
        for headers in ({}, other):
            self.assertIn(
                "errors",
                self.client.post("/graphql", json=query, headers=headers).json(),
            )
        self.assertNotIn(
            "errors", self.client.post("/graphql", json=query, headers=owner).json()
        )

    def test_graphql_progress_batches_and_excludes_drafts(self):
        owner, student_id = self.user()
        query = """
        query($id: ID!) {
          student(id:$id) {
            enrollments {
              id enrolledAt
              course { id lessonsCount durationSeconds enrolledCount lessons { id } }
              progress { completedLessons totalLessons nextLessonId percent }
            }
          }
        }
        """
        counts = []
        for i in range(5):
            course_id = f"course-{self.key}-{i}"
            self.db.add(
                models.Course(
                    id=course_id,
                    title="New subject",
                    description="",
                    credits=1,
                    level="beginner",
                )
            )
            self.db.flush()
            self.db.add(models.Enrollment(course_id=course_id, student_id=student_id))
            self.db.add(
                models.Lesson(
                    course_id=course_id,
                    position=1,
                    title="Unpublished draft",
                    duration_seconds=90,
                )
            )
            lesson = models.Lesson(
                course_id=course_id,
                position=2,
                title="Published lesson",
                duration_seconds=14,
                video_key=f"{self.key}-{i}.mp4",
                video_type="mp4",
                video_size=1024,
            )
            self.db.add(lesson)
            self.db.flush()
            self.db.add(
                models.LessonProgress(student_id=student_id, lesson_id=lesson.id)
            )
            self.db.commit()
            if i not in (0, 4):
                continue
            # Open the fixture's savepoint before counting application SQL.
            self.db.connection()
            result = self.client.post(
                "/graphql",
                json={"query": query, "variables": {"id": student_id}},
                headers=owner,
            )
            self.assertNotIn("errors", result.json())
            rows = result.json()["data"]["student"]["enrollments"]
            self.assertEqual(len(rows), i + 1)
            for row in rows:
                self.assertEqual(row["course"]["lessonsCount"], 1)
                self.assertEqual(len(row["course"]["lessons"]), 1)
                self.assertEqual(row["course"]["durationSeconds"], 14)
                self.assertEqual(row["course"]["enrolledCount"], 1)
                self.assertEqual(
                    row["progress"],
                    {
                        "completedLessons": 1,
                        "totalLessons": 1,
                        "nextLessonId": None,
                        "percent": 100,
                    },
                )
            counts.append(int(result.headers["x-sql-queries"]))
        self.assertEqual(counts[0], counts[1])
        self.assertLessEqual(counts[1], 6)

    def test_graphql_mutations_return_committed_results(self):
        owner, student_id = self.user()
        admin, _ = self.user(admin=True)
        self.client.post("/courses", json=self.course, headers=admin).raise_for_status()
        for mutation, payload in [
            ("likeCourse(id:$course)", "course { id likes }"),
            (
                "enroll(input:{courseId:$course, studentId:" + str(student_id) + "})",
                "enrollment { id }",
            ),
        ]:
            response = self.client.post(
                "/graphql",
                headers=owner,
                json={
                    "query": f"mutation($course:ID!) {{ action: {mutation} {{ {payload} userErrors {{ code }} }} }}",
                    "variables": {"course": self.course["id"]},
                },
            )
            self.assertNotIn("errors", response.json())
            self.assertEqual(response.json()["data"]["action"]["userErrors"], [])
        result = self.client.get("/courses/" + self.course["id"]).json()
        self.assertEqual((result["likes"], result["enrolledCount"]), (1, 1))
