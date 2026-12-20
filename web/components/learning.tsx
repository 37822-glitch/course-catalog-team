"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { type Course, type Progress, message, request } from "@/lib/shared";
import { Continue, ProgressBar, Empty } from "./common";
import { art } from "./catalog";
export default function Learning({
  items,
}: {
  items: {
    id: string;
    course: Course;
    progress: Progress;
    enrolledAt: string;
  }[];
}) {
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const router = useRouter();
  async function cancel(id: string) {
    if (!confirm("Cancel enrollment? Your progress will be saved.")) return;
    wait(true);
    fail("");
    try {
      await request("/enrollments/" + id, "DELETE");
      router.refresh();
    } catch (e) {
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="stack">
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
      {items.length ? (
        items.map(({ id, course: c, progress: p, enrolledAt }) => (
          <div className="panel learning" key={id}>
            <div className="cover" style={{ backgroundImage: art(c.id) }} />
            <div className="stack">
              <div>
                <p className="muted">
                  Enrolled on{" "}
                  {new Date(enrolledAt).toLocaleDateString("en-GB", {
                    dateStyle: "medium",
                    timeZone: "UTC",
                  })}
                </p>
                <h2>
                  <Link href={"/courses/" + c.id}>{c.title}</Link>
                </h2>
              </div>
              <ProgressBar value={p} />
              <div className="row">
                <Continue course={c.id} p={p} />
                <button
                  className="btn secondary"
                  disabled={busy}
                  onClick={() => cancel(id)}
                >
                  Cancel enrollment
                </button>
              </div>
            </div>
          </div>
        ))
      ) : (
        <Empty title="Start your first course">
          <p>Choose a course in the catalog to begin learning.</p>
          <Link className="btn" href="/courses">
            Explore courses
          </Link>
        </Empty>
      )}
    </div>
  );
}
