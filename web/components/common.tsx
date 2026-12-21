import Link from "next/link";
import { ArrowRight, BookOpen, Clock3, ShieldAlert } from "lucide-react";
import type { Course, Progress } from "@/lib/shared";
import { duration } from "@/lib/shared";
export function Denied() {
  return (
    <section className="panel empty">
      <ShieldAlert />
      <h1>Insufficient permissions</h1>
      <p>Sign in with an administrator account to access this page.</p>
      <Link className="btn" href="/account">
        Account
      </Link>
    </section>
  );
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="panel empty">
      <BookOpen />
      <h2>{title}</h2>
      {children}
    </div>
  );
}
export function Metrics({ c }: { c: Course }) {
  return (
    <div className="row metrics">
      <span>
        <BookOpen />
        {c.lessonsCount} lesson{c.lessonsCount === 1 ? "" : "s"}
      </span>
      <span>
        <Clock3 />
        {duration(c.durationSeconds)}
      </span>
      <span>{c.credits} credits</span>
    </div>
  );
}
export function ProgressBar({ value: p }: { value: Progress }) {
  return (
    <div className="stack progress" aria-live="polite">
      <div className="row justify-between">
        <span>
          {p.completedLessons} of {p.totalLessons} lessons completed
        </span>
        <strong>{p.percent}%</strong>
      </div>
      <progress aria-label="Course progress" value={p.percent} max="100" />
    </div>
  );
}
export function Continue({
  course,
  p,
  first,
}: {
  course: string;
  p: Progress;
  first?: number;
}) {
  const lesson = p.nextLessonId ?? first;
  return (
    <Link
      className="btn"
      href={"/courses/" + course + (lesson ? "/lessons/" + lesson : "")}
    >
      {p.percent === 100 ? "Review" : p.completedLessons ? "Continue" : "Start"}{" "}
      <ArrowRight size={17} />
    </Link>
  );
}
