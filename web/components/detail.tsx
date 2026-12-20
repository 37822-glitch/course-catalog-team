"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useEffect } from "react";
import {
  ArrowLeft,
  Heart,
  Users,
  LockKeyhole,
  CircleCheck,
  CirclePlay,
  ChevronRight,
} from "lucide-react";
import {
  publicApi,
  socketUrl,
  duration,
  loginPath,
  message,
  request,
  type Course,
  type Enrollment,
  type Hit,
  type User,
  type Progress,
  type Lesson,
} from "@/lib/shared";
import { ProgressBar, Continue, Metrics } from "./common";
import { Save, art } from "./catalog";

function useCourse(initial: Course, connected: boolean) {
  const [course, set] = useState(initial);
  const [online, status] = useState(false);
  const router = useRouter();
  const id = initial.id;
  useEffect(() => {
    if (!connected) return;
    let alive = true,
      delay = 1000,
      timer: ReturnType<typeof setTimeout>,
      ws: WebSocket | undefined,
      revision = 0;
    function retry() {
      if (!alive) return;
      status(false);
      timer = setTimeout(connect, delay);
      delay = Math.min(30000, delay * 2);
    }
    async function refresh() {
      const current = ++revision;
      try {
        const res = await fetch(publicApi + "/courses/" + id, {
          cache: "no-store",
        });
        if (res.status === 404) {
          router.replace("/courses");
          return;
        }
        if (!res.ok) throw Error();
        const data = await res.json();
        if (alive && current === revision) set(data);
      } catch {
        ws?.close();
      }
    }
    async function connect() {
      try {
        const { ticket } = await request<{ ticket: string }>(
          "/ws/ticket",
          "POST",
        );
        if (!alive) return;
        ws = new WebSocket(socketUrl + "?ticket=" + encodeURIComponent(ticket));
        ws.onopen = () => {
          delay = 1000;
          status(true);
          void refresh();
        };
        ws.onclose = retry;
        ws.onmessage = (e) => {
          const m = JSON.parse(e.data);
          if (m.courseId !== id) return;
          revision++;
          if (m.type === "course.liked") set((c) => ({ ...c, likes: m.likes }));
          if (
            m.type === "enrollment.created" ||
            m.type === "enrollment.deleted"
          )
            set((c) => ({ ...c, enrolledCount: m.enrolled }));
          if (m.type === "course.updated") void refresh();
          if (m.type === "course.deleted") router.replace("/courses");
        };
      } catch {
        retry();
      }
    }
    void connect();
    return () => {
      alive = false;
      clearTimeout(timer);
      ws?.close();
    };
  }, [id, connected, router]);
  return { course, online, set };
}
export default function Detail({
  initial,
  user,
  lessons,
  enrolled,
  saved,
  similar,
  progress,
}: {
  initial: Course;
  user: User | null;
  lessons: Lesson[];
  enrolled: Enrollment | null;
  saved: boolean;
  similar: Hit[];
  progress: Progress | null;
}) {
  const { course: c, set, online } = useCourse(initial, !!user);
  const [own, enroll] = useState(enrolled);
  const [p, mark] = useState(progress);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const path = "/courses/" + c.id;
  const router = useRouter();
  async function act(like: boolean) {
    if (!user) return router.push(loginPath(path));
    if (
      !like &&
      own &&
      !confirm("Cancel enrollment? Your progress will be saved.")
    )
      return;
    wait(true);
    fail("");
    try {
      if (like) set(await request<Course>(path + "/like", "POST"));
      else {
        if (own) {
          await request("/enrollments/" + own.id, "DELETE");
          enroll(null);
          mark(null);
        } else {
          enroll(
            await request<Enrollment>("/enrollments", "POST", {
              studentId: user.studentId,
              courseId: c.id,
            }),
          );
          mark(await request<Progress>(path + "/progress"));
        }
        set(await request<Course>(path));
      }
      router.refresh();
    } catch (e) {
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="stack">
      <Link href="/courses" className="back">
        <ArrowLeft size={17} /> Course catalog
      </Link>
      <div className="details panel">
        <div className="stack">
          <div className="row">
            <span className={"level " + c.level}>{c.level}</span>
            <span className="muted">
              {c.isElective ? "Elective" : "Required"}
            </span>
          </div>
          <h1>{c.title}</h1>
          <p>{c.description}</p>
          <Metrics c={c} />
          <div className="row" aria-live="polite">
            <span className="inline">
              <Users size={17} />
              {c.enrolledCount} enrolled
            </span>
            {user && (
              <span className={"live " + (online ? "on" : "")}>
                {online ? "online" : "reconnecting…"}
              </span>
            )}
          </div>
          <div className="row">
            {user?.role === "admin" ? (
              <Link className="btn" href={"/admin" + path + "/lessons"}>
                Manage lessons
              </Link>
            ) : (
              <button
                disabled={busy}
                className={"btn " + (own ? "secondary" : "")}
                onClick={() => act(false)}
              >
                {own ? "Cancel enrollment" : "Enroll"}
              </button>
            )}
            <button
              className="btn secondary"
              disabled={busy}
              onClick={() => act(true)}
            >
              <Heart size={18} />
              Like <span aria-live="polite">{c.likes}</span>
            </button>
          </div>
          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}
        </div>
        <div className="cover" style={{ backgroundImage: art(c.id) }}>
          <Save user={user} id={c.id} initial={saved} />
        </div>
      </div>
      <div className="split">
        <section className="panel stack">
          <div className="row justify-between">
            <h2>Course lessons</h2>
            {own && p && p.totalLessons > 0 && (
              <Continue course={c.id} p={p} first={lessons[0]?.id} />
            )}
          </div>
          {own && p && <ProgressBar value={p} />}
          {lessons.length === 0 && (
            <p>
              Lessons will appear here when published. Explore other courses in
              the meantime.
            </p>
          )}
          <div>
            {lessons.map((l, i) => {
              const unlocked = !!own || user?.role === "admin" || l.isPreview;
              const complete = !!own && p?.completedLessonIds.includes(l.id);
              return (
                <Link
                  className="lesson"
                  href={path + "/lessons/" + l.id}
                  key={l.id}
                >
                  <span className="inline">
                    {complete ? (
                      <CircleCheck aria-label="Completed" color="#097457" />
                    ) : unlocked ? (
                      <CirclePlay />
                    ) : (
                      <LockKeyhole aria-label="Locked" />
                    )}
                    <span>
                      {i + 1}. {l.title}
                    </span>
                  </span>
                  <span className="inline">
                    {l.hasVideo === false
                      ? "Draft"
                      : l.isPreview
                        ? "Preview"
                        : ""}{" "}
                    {duration(l.durationSeconds)}
                    <ChevronRight size={16} />
                  </span>
                </Link>
              );
            })}
          </div>
        </section>
        <aside className="panel stack">
          <h2>Similar courses</h2>
          {similar.length ? (
            similar.map((hit) => (
              <Link
                className="related"
                key={hit.courseId}
                href={"/courses/" + hit.courseId}
              >
                <div style={{ backgroundImage: art(hit.courseId) }} />
                {hit.title}
              </Link>
            ))
          ) : (
            <p>
              No close matches yet.{" "}
              <Link className="textlink" href="/courses">
                Browse the catalog
              </Link>
            </p>
          )}
        </aside>
      </div>
    </div>
  );
}
