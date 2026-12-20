"use client";

import { useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { FileVideo, Pencil, Plus, Upload } from "lucide-react";
import {
  DeleteButton,
  Dialog,
  Issue,
  problemFrom,
} from "@/components/admin-controls";
import {
  duration,
  message,
  request,
  type Lesson,
  type Problem,
} from "@/lib/shared";
import styles from "@/app/admin/admin.module.css";

type Editing = { mode: "new" } | { mode: "edit" | "video"; lesson: Lesson };
type EditorProps = {
  initial: Editing;
  courseId: string;
  maxMB: number;
  saved: (message: string) => void;
  close: () => void;
};

function LessonEditor({ initial, courseId, maxMB, saved, close }: EditorProps) {
  const router = useRouter();
  const [editing, setEditing] = useState(initial);
  const [problem, setProblem] = useState<Problem>({});
  const [working, setWorking] = useState<"Saving" | "Uploading" | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const lesson = editing.mode === "new" ? undefined : editing.lesson;
  const uploadOnly = editing.mode === "video";
  const action = uploadOnly
    ? lesson?.hasVideo
      ? "Replace video"
      : "Upload video"
    : lesson
      ? "Save changes"
      : "Create lesson";

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const file = fileInput.current?.files?.[0];
    setProblem({});
    if (uploadOnly && !file) {
      setProblem({
        errors: [
          { field: "video", message: "Choose an MP4 or WebM file to upload." },
        ],
      });
      return;
    }
    let target = lesson;
    try {
      if (!uploadOnly) {
        const durationSeconds =
          Number(data.get("minutes")) * 60 + Number(data.get("seconds"));
        const title = String(data.get("title")).trim();
        const errors = [];
        if (title.length < 3)
          errors.push({
            field: "title",
            message: "Enter at least three characters.",
          });
        if (durationSeconds < 1 || durationSeconds > 21600)
          errors.push({
            field: "durationSeconds",
            message: "Enter a duration from 1 second to 6 hours.",
          });
        if (errors.length) {
          setProblem({ errors });
          return;
        }
        const details = {
          title,
          durationSeconds,
          description: String(data.get("description")).trim(),
          isPreview: data.has("isPreview"),
          ...(data.get("position")
            ? { position: Number(data.get("position")) }
            : {}),
        };
        setWorking("Saving");
        target = lesson
          ? await request<Lesson>("/lessons/" + lesson.id, "PUT", details)
          : await request<Lesson>(
              `/courses/${courseId}/lessons`,
              "POST",
              details,
            );
        if (!file) {
          saved(
            lesson
              ? "Lesson updated."
              : "Draft created. Upload a video to publish it.",
          );
          return;
        }
        // Retry only the file after a failed upload. Metadata is already committed.
        setEditing({ mode: "video", lesson: target });
      }
      if (!target || !file) return;
      setWorking("Uploading");
      if (file.size > maxMB * 1024 * 1024)
        throw new Error(`Choose a file up to ${maxMB} MB.`);
      await request<Lesson>(`/lessons/${target.id}/video`, "PUT", file);
      saved(
        target.hasVideo
          ? "Video replaced."
          : "Video uploaded. The lesson is now published.",
      );
    } catch (err) {
      if ((uploadOnly || file) && target) {
        const status = target.hasVideo
          ? "The previous video is still available."
          : "The lesson is saved as a draft.";
        setProblem({
          errors: [{ field: "video", message: message(err) + " " + status }],
        });
        router.refresh();
      } else setProblem(problemFrom(err));
    } finally {
      setWorking(null);
    }
  }

  return (
    <Dialog
      title={uploadOnly ? action : lesson ? "Edit lesson" : "New lesson"}
      busy={!!working}
      close={close}
    >
      <form onSubmit={save} className={styles.form} autoComplete="off">
        {uploadOnly ? (
          <strong>{lesson?.title}</strong>
        ) : (
          <>
            <label>
              Title
              <input
                name="title"
                required
                minLength={3}
                maxLength={120}
                defaultValue={lesson?.title}
              />
              <Issue field="title" problem={problem} />
            </label>
            <label>
              Description
              <textarea
                name="description"
                rows={3}
                defaultValue={lesson?.description}
                maxLength={2000}
              />
              <Issue field="description" problem={problem} />
            </label>
            <fieldset>
              <legend>Duration</legend>
              <div className={styles.pair}>
                <label>
                  Minutes
                  <input
                    type="number"
                    name="minutes"
                    required
                    min={0}
                    max={360}
                    defaultValue={
                      lesson ? Math.floor(lesson.durationSeconds / 60) : 1
                    }
                  />
                </label>
                <label>
                  Seconds
                  <input
                    type="number"
                    name="seconds"
                    required
                    min={0}
                    max={59}
                    defaultValue={lesson ? lesson.durationSeconds % 60 : 0}
                  />
                </label>
              </div>
              <Issue field="durationSeconds" problem={problem} />
            </fieldset>
            <label>
              Position
              <input
                type="number"
                name="position"
                defaultValue={lesson?.position}
                min={1}
                max={2147483647}
                placeholder="Last"
                required={!!lesson}
              />
              <Issue field="position" problem={problem} />
            </label>
            <label className={styles.check}>
              <input
                name="isPreview"
                type="checkbox"
                defaultChecked={lesson?.isPreview}
              />{" "}
              Allow previews before enrollment
            </label>
          </>
        )}
        {editing.mode !== "edit" && (
          <label>
            Video file
            <input
              type="file"
              ref={fileInput}
              aria-required={uploadOnly}
              accept="video/mp4,video/webm,.mp4,.webm"
              disabled={!!working}
            />
            <small>
              MP4 or WebM, up to {maxMB} MB.{" "}
              {!uploadOnly && "Leave blank to create a draft."}
            </small>
            <Issue field="video" problem={problem} />
          </label>
        )}
        <Issue problem={problem} />
        {working === "Uploading" && <progress aria-label="Uploading video" />}
        <div className={styles.buttons}>
          <button
            className="btn secondary"
            type="button"
            onClick={close}
            disabled={!!working}
          >
            Cancel
          </button>
          <button
            className="btn"
            type="submit"
            disabled={!!working}
            aria-live="polite"
          >
            {working ? working + "…" : action}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function fileSize(bytes: number) {
  return bytes >= 1024 * 1024
    ? (bytes / (1024 * 1024)).toFixed(1) + " MB"
    : Math.ceil(bytes / 1024) + " KB";
}

export default function LessonManager({
  courseId,
  lessons,
  maxMB,
}: {
  courseId: string;
  lessons: Lesson[];
  maxMB: number;
}) {
  const router = useRouter();
  const [editing, setEditing] = useState<Editing | null>(null);
  const [notice, setNotice] = useState("");
  const published = lessons.filter((lesson) => lesson.hasVideo).length;
  return (
    <>
      <div className={styles.bar}>
        <div>
          <h2>Lessons</h2>
          <p className="muted">
            {published} published · {lessons.length - published}{" "}
            {lessons.length - published === 1 ? "draft" : "drafts"}
          </p>
        </div>
        <button className="btn" onClick={() => setEditing({ mode: "new" })}>
          <Plus size={17} />
          New lesson
        </button>
      </div>
      {notice && (
        <p className={styles.success} role="status">
          {notice}
        </p>
      )}
      {editing && (
        <LessonEditor
          initial={editing}
          courseId={courseId}
          maxMB={maxMB}
          close={() => setEditing(null)}
          saved={(text) => {
            setNotice(text);
            setEditing(null);
            router.refresh();
          }}
        />
      )}
      {lessons.length ? (
        <div className={styles.sheet}>
          <table className={styles.table} aria-label="Course lessons">
            <thead>
              <tr>
                <th>Order</th>
                <th>Lesson</th>
                <th>Duration</th>
                <th>Video</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {lessons.map((item) => (
                <tr key={item.id}>
                  <td data-label="Order">{item.position}</td>
                  <td>
                    {item.hasVideo ? (
                      <Link
                        className={styles.primary}
                        href={`/courses/${courseId}/lessons/${item.id}`}
                      >
                        {item.title}
                      </Link>
                    ) : (
                      <strong>{item.title}</strong>
                    )}
                    <small>
                      {item.isPreview ? "Preview" : "Enrolled students"}
                    </small>
                  </td>
                  <td data-label="Duration">
                    {duration(item.durationSeconds)}
                  </td>
                  <td data-label="Video">
                    {item.hasVideo ? (
                      <span className={styles.file}>
                        <FileVideo size={17} /> {item.videoType?.toUpperCase()}{" "}
                        · {fileSize(item.videoSize || 0)}
                      </span>
                    ) : (
                      <span className={styles.draft}>No video</span>
                    )}
                  </td>
                  <td>
                    <div className={styles.actions}>
                      <button
                        className="btn secondary small"
                        onClick={() =>
                          setEditing({ mode: "video", lesson: item })
                        }
                      >
                        <Upload size={16} />
                        {item.hasVideo ? "Replace video" : "Upload video"}
                      </button>
                      <button
                        className="btn secondary small"
                        aria-label={"Edit " + item.title}
                        onClick={() =>
                          setEditing({ mode: "edit", lesson: item })
                        }
                      >
                        <Pencil size={15} />
                        Edit
                      </button>
                      <DeleteButton
                        onDeleted={() => setNotice("Lesson deleted.")}
                        title={item.title}
                        path={"/lessons/" + item.id}
                        warning="The video and all completion marks will be permanently removed."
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
          <h2>No lessons yet</h2>
          <p>Add a lesson, then upload an MP4 or WebM to publish it.</p>
        </div>
      )}
    </>
  );
}
