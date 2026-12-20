"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, ArrowRight, LockKeyhole } from "lucide-react";
import {
  message,
  request,
  type Lesson,
  type Progress,
  type Course,
} from "@/lib/shared";
import { ProgressBar } from "./common";
export default function Player({
  course,
  item,
  before,
  after,
  initial,
  student,
}: {
  course: Course;
  item: Lesson | null;
  before?: number;
  after?: number;
  initial: Progress | null;
  student: number | null;
}) {
  const [latest, set] = useState<Progress | null>(null);
  const p = latest ?? initial;
  const [error, fail] = useState("");
  const [unavailable, flag] = useState(false);
  const [busy, wait] = useState(false);
  const router = useRouter();
  const path = "/courses/" + course.id;
  const done = item && p?.completedLessonIds.includes(item.id);
  async function submit() {
    wait(true);
    fail("");
    try {
      if (item && p)
        set(
          await request<Progress>("/lessons/" + item.id + "/progress", "PUT", {
            completed: !done,
          }),
        );
      else
        await request("/enrollments", "POST", {
          courseId: course.id,
          studentId: student,
        });
      router.refresh();
    } catch (e) {
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <section className="stack player">
      <Link href={path} className="back">
        <ArrowLeft size={17} />
        {course.title}
      </Link>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {!item ? (
        <div className="panel empty">
          <LockKeyhole />
          <h1>Enrollment required</h1>
          <p>Enroll in this course to unlock all lessons.</p>
          <button className="btn" disabled={busy} onClick={submit}>
            Enroll
          </button>
        </div>
      ) : (
        <>
          <h1>{item.title}</h1>
          {item.hasVideo === false ? (
            <p>This lesson is a draft. No video uploaded yet.</p>
          ) : (
            <video
              controls
              preload="metadata"
              src={"/api/lessons/" + item.id + "/video"}
              onError={() => flag(true)}
              aria-label={item.title}
            />
          )}
          {unavailable && (
            <p className="alert" role="alert">
              Video unavailable. Check your connection and sign in again.
            </p>
          )}
          <p>{item.description}</p>
          {p && <ProgressBar value={p} />}
          <div className="row justify-between">
            {before && (
              <Link
                className="btn secondary"
                href={path + "/lessons/" + before}
              >
                <ArrowLeft size={17} />
                Previous
              </Link>
            )}
            {p ? (
              <label className="inline">
                <input
                  type="checkbox"
                  checked={busy ? !done : !!done}
                  aria-busy={busy}
                  disabled={busy}
                  onChange={submit}
                />
                Completed
              </label>
            ) : student ? (
              <Link href={path} className="textlink">
                Enroll to save progress
              </Link>
            ) : null}
            <Link
              className="btn"
              href={after ? path + "/lessons/" + after : path}
            >
              {after ? "Next lesson" : "Back to course"}
              <ArrowRight size={17} />
            </Link>
          </div>
        </>
      )}
    </section>
  );
}
