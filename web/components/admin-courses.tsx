"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ListVideo, Pencil, Plus, Search } from "lucide-react";
import {
  DeleteButton,
  Dialog,
  Issue,
  problemFrom,
} from "@/components/admin-controls";
import {
  duration,
  levels,
  request,
  type Course,
  type Problem,
} from "@/lib/shared";
import styles from "@/app/admin/admin.module.css";

function CourseEditor({
  course,
  close,
  saved,
}: {
  course?: Course;
  close: () => void;
  saved: (course: Course) => void;
}) {
  const [problem, setProblem] = useState<Problem>({});
  const [busy, setBusy] = useState(false);

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const details = {
      title: String(data.get("title")).trim(),
      description: String(data.get("description")).trim(),
      credits: Number(data.get("credits")),
      level: String(data.get("level")),
      isElective: data.has("isElective"),
    };
    if (details.title.length < 3) {
      setProblem({
        errors: [
          { field: "title", message: "Enter at least three characters." },
        ],
      });
      return;
    }
    setBusy(true);
    setProblem({});
    try {
      const result = course
        ? await request<Course>("/courses/" + course.id, "PUT", details)
        : await request<Course>("/courses", "POST", {
            id: data.get("id"),
            ...details,
          });
      saved(result);
    } catch (err) {
      const next = problemFrom(err);
      if (!course && next.detail === "Course ID already in use") {
        next.errors = [
          { field: "id", message: "Choose a different course ID." },
        ];
      }
      setProblem(next);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      title={course ? "Edit course" : "New course"}
      busy={busy}
      close={close}
    >
      <form onSubmit={save} className={styles.form} autoComplete="off">
        <label>
          Title
          <input
            name="title"
            defaultValue={course?.title}
            minLength={3}
            maxLength={120}
            required
          />
          <Issue field="title" problem={problem} />
        </label>
        <label>
          Course ID
          <input
            name="id"
            defaultValue={course?.id}
            readOnly={!!course}
            required
            maxLength={64}
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
            placeholder="e.g. web-design"
            title="Use lowercase letters, numbers and single hyphens."
          />
          <small>
            {course
              ? "The course ID is permanent."
              : "Use lowercase letters, numbers and single hyphens. This ID becomes part of the course URL."}
          </small>
          <Issue field="id" problem={problem} />
        </label>
        <label>
          Description
          <textarea
            name="description"
            rows={4}
            defaultValue={course?.description}
            maxLength={2000}
          />
          <Issue field="description" problem={problem} />
        </label>
        <div className={styles.pair}>
          <label>
            Level
            <select name="level" defaultValue={course?.level || levels[0]}>
              {levels.map((level) => (
                <option value={level} key={level}>
                  {level[0].toUpperCase() + level.slice(1)}
                </option>
              ))}
            </select>
            <Issue field="level" problem={problem} />
          </label>
          <label>
            Credits
            <input
              type="number"
              name="credits"
              min={1}
              max={2147483647}
              required
              defaultValue={course?.credits ?? 3}
            />
            <Issue field="credits" problem={problem} />
          </label>
        </div>
        <label className={styles.check}>
          <input
            type="checkbox"
            name="isElective"
            defaultChecked={course?.isElective}
          />{" "}
          Elective course
        </label>
        <Issue problem={problem} />
        <div className={styles.buttons}>
          <button
            type="button"
            className="btn secondary"
            disabled={busy}
            onClick={close}
          >
            Cancel
          </button>
          <button type="submit" className="btn" disabled={busy}>
            {busy ? "Saving…" : course ? "Save changes" : "Create course"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function CourseManager({ courses }: { courses: Course[] }) {
  const router = useRouter();
  const [editing, setEditing] = useState<Course | "new" | null>(null);
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState("");
  const shown = courses.filter((c) =>
    (c.title + " " + c.id).toLowerCase().includes(query.toLowerCase().trim()),
  );

  return (
    <section className={styles.admin}>
      <div className={styles.bar}>
        <div>
          <span className="eyebrow">Administration</span>
          <h1>Manage courses</h1>
        </div>
        <button className="btn" onClick={() => setEditing("new")}>
          <Plus size={18} />
          New course
        </button>
      </div>
      {notice && (
        <p role="status" className={styles.success}>
          {notice}
        </p>
      )}
      {editing && (
        <CourseEditor
          course={editing === "new" ? undefined : editing}
          close={() => setEditing(null)}
          saved={(course) => {
            setEditing(null);
            setQuery("");
            setNotice(
              course.title +
                (editing === "new" ? " was created." : " was updated."),
            );
            router.refresh();
          }}
        />
      )}
      {courses.length > 0 && (
        <div className={styles.bar}>
          <label className={styles.search}>
            <Search size={18} aria-hidden="true" />
            <input
              placeholder="Find a course by title or ID"
              aria-label="Search courses"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              autoComplete="off"
            />
          </label>
          <span className="muted" aria-live="polite">
            {shown.length} of {courses.length}{" "}
            {courses.length === 1 ? "course" : "courses"}
          </span>
        </div>
      )}
      {shown.length ? (
        <div className={styles.sheet}>
          <table className={styles.table} aria-label="Courses">
            <thead>
              <tr>
                <th>Course</th>
                <th>Level</th>
                <th>Lessons</th>
                <th>Enrolled</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((c) => (
                <tr key={c.id}>
                  <td>
                    <Link className={styles.primary} href={"/courses/" + c.id}>
                      {c.title}
                    </Link>
                    <small>
                      {c.id} · {c.credits}{" "}
                      {c.credits === 1 ? "credit" : "credits"}
                      {c.isElective ? " · Elective" : ""}
                    </small>
                  </td>
                  <td data-label="Level" className={styles.capitalize}>
                    {c.level}
                  </td>
                  <td data-label="Lessons">
                    {c.lessonsCount} · {duration(c.durationSeconds)}
                  </td>
                  <td data-label="Enrolled">{c.enrolledCount}</td>
                  <td>
                    <div className={styles.actions}>
                      <Link
                        className="btn secondary small"
                        href={`/admin/courses/${c.id}/lessons`}
                        aria-label={"Lessons for " + c.title}
                      >
                        <ListVideo size={17} />
                        Lessons
                      </Link>
                      <button
                        className="btn secondary small"
                        onClick={() => setEditing(c)}
                        aria-label={"Edit " + c.title}
                      >
                        <Pencil size={15} />
                        Edit
                      </button>
                      <DeleteButton
                        onDeleted={() => setNotice("Course deleted.")}
                        title={c.title}
                        path={"/courses/" + c.id}
                        warning="This permanently removes all lessons and videos. Courses with enrollments cannot be deleted."
                      />
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="panel empty">
          <h2>{courses.length ? "No matching courses" : "No courses yet"}</h2>
          <p>
            {courses.length
              ? "Try a different title or ID."
              : "Create your first course, then add its lessons."}
          </p>
        </div>
      )}
    </section>
  );
}
