"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { Trash2, X } from "lucide-react";
import { ApiError, message, request, type Problem } from "@/lib/shared";
import styles from "@/app/admin/admin.module.css";

export function Dialog({
  title,
  busy,
  close,
  children,
}: {
  title: string;
  busy: boolean;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      className={styles.dialog}
      ref={ref}
      aria-labelledby="editor-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <div className={styles.bar}>
        <h2 id="editor-title">{title}</h2>
        <button
          type="button"
          className={styles.close}
          aria-label="Close"
          onClick={close}
          disabled={busy}
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}

export function problemFrom(error: unknown): Problem {
  return error instanceof ApiError ? error.problem : { detail: message(error) };
}

export function Issue({
  problem,
  field,
}: {
  problem: Problem;
  field?: string;
}) {
  const text = field
    ? problem.errors?.find((entry) => entry.field === field)?.message
    : problem.detail;
  return text ? (
    <span role="alert" className={styles.issue}>
      {text}
    </span>
  ) : null;
}

export function DeleteButton({
  path,
  title,
  warning,
  onDeleted,
}: {
  path: string;
  title: string;
  warning: string;
  onDeleted: () => void;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function remove() {
    setBusy(true);
    setError("");
    try {
      await request(path, "DELETE");
      setOpen(false);
      onDeleted();
      router.refresh();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <button
        type="button"
        className={styles.trash}
        aria-label={"Delete " + title}
        title="Delete"
        onClick={() => {
          setError("");
          setOpen(true);
        }}
      >
        <Trash2 size={17} />
      </button>
      {open && (
        <Dialog
          title="Confirm deletion"
          busy={busy}
          close={() => setOpen(false)}
        >
          <div className="stack">
            <p>
              Delete <strong>{title}</strong>? {warning}
            </p>
            {error && (
              <p role="alert" className="alert">
                {error}
              </p>
            )}
            <div className={styles.buttons}>
              <button
                className="btn secondary"
                onClick={() => setOpen(false)}
                disabled={busy}
              >
                Cancel
              </button>
              <button className="btn danger" onClick={remove} disabled={busy}>
                {busy ? "Deleting…" : "Delete"}
              </button>
            </div>
          </div>
        </Dialog>
      )}
    </>
  );
}
