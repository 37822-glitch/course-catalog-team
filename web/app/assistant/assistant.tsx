"use client";

import {
  ArrowRight,
  ArrowUpRight,
  LoaderCircle,
  MessageCircleQuestion,
  Search,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { type FormEvent, useState } from "react";
import { ApiError, type Hit, message, request } from "@/lib/shared";
import styles from "./assistant.module.css";

const modes = {
  recommend: {
    name: "Recommend",
    icon: Sparkles,
    action: "Get recommendations",
    label: "Tell us about your interests",
    placeholder: "I enjoy Python and want to build a dashboard for my data.",
    examples: [
      "Build a web app",
      "Explore machine learning",
      "Design accessible interfaces",
    ],
  },
  ask: {
    name: "Ask",
    icon: MessageCircleQuestion,
    action: "Ask a question",
    label: "Ask about the catalog",
    placeholder: "Which course covers SQL and relational databases?",
    examples: [
      "Where can I learn forecasting?",
      "Which courses teach React?",
      "How can I build a chatbot?",
    ],
  },
  search: {
    name: "Search",
    icon: Search,
    action: "Find courses",
    label: "Search by meaning",
    placeholder: "Describe a topic or skill",
    examples: ["Plot graphs", "Password safety", "Chatbots"],
  },
};
type Mode = keyof typeof modes;
type Advice = {
  recommendations: { courseId: string; reason: string }[];
  mode: string;
  model: string;
};
type Answer = { answer: string; sources: Hit[] };
type Result = Advice | Answer | Hit[];
type Titles = Record<string, string>;

function Results({ result, titles }: { result: Result; titles: Titles }) {
  const suggestions = !Array.isArray(result) && "recommendations" in result;
  const answer = !Array.isArray(result) && "answer" in result;
  const rows = suggestions
    ? result.recommendations
    : answer
      ? result.sources
      : result;
  const heading = suggestions
    ? "Recommended for you"
    : answer
      ? "Sources"
      : "Matching courses";

  return (
    <div className={styles.results}>
      {answer && <p className={styles.answer}>{result.answer}</p>}
      {rows.length ? (
        <>
          <h2>{heading}</h2>
          <ol>
            {rows.map((course, index) => {
              const id = course.courseId;
              const fallback = id
                .replaceAll("-", " ")
                .replace(/\b\w/g, (letter) => letter.toUpperCase());
              const title =
                "title" in course ? course.title : titles[id] || fallback;
              return (
                <li key={id}>
                  <Link href={"/courses/" + id}>
                    <span aria-hidden="true" className={styles.index}>
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <span>
                      <strong>{title}</strong>
                      {"reason" in course && (
                        <span className="muted">{course.reason}</span>
                      )}
                    </span>
                    <ArrowUpRight size={20} aria-hidden="true" />
                  </Link>
                </li>
              );
            })}
          </ol>
          {suggestions && (
            <small className="muted">
              {result.mode === "mock" ? "Demo mode" : "Live mode"} ·{" "}
              {result.model}
            </small>
          )}
        </>
      ) : (
        <p className="muted">
          {suggestions
            ? "No new courses to recommend. "
            : answer
              ? "Try another topic or "
              : "No courses matched. Try another topic or "}
          <Link className={styles.browse} href="/courses">
            browse the catalog
          </Link>
          .
        </p>
      )}
    </div>
  );
}

export default function Assistant({ titles = {} }: { titles?: Titles }) {
  const [mode, setMode] = useState<Mode>("recommend");
  const [drafts, setDrafts] = useState({ recommend: "", ask: "", search: "" });
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(false);
  const current = modes[mode];
  const min = mode === "search" ? 2 : 3;
  const max = mode === "search" ? 200 : 500;

  function clear() {
    setError("");
    setResult(null);
    setRetry(false);
  }

  function fill(value: string) {
    setDrafts({ ...drafts, [mode]: value });
    clear();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const text = drafts[mode].trim();
    clear();
    if (text.length < min) {
      setError("Enter at least " + min + " characters.");
      document.getElementById("assistant-field")?.focus();
      return;
    }
    setPending(true);
    try {
      if (mode === "search") {
        setResult(
          await request<Hit[]>("/search?q=" + encodeURIComponent(text)),
        );
      } else if (mode === "ask") {
        setResult(await request<Answer>("/ai/ask", "POST", { question: text }));
      } else {
        setResult(
          await request<Advice>("/ai/recommend", "POST", { interests: text }),
        );
      }
    } catch (cause) {
      const field =
        cause instanceof ApiError && cause.problem.errors?.[0]?.message;
      setError(field || message(cause));
      setRetry(!field);
    } finally {
      setPending(false);
    }
  }

  const input = {
    id: "assistant-field",
    name: mode,
    value: drafts[mode],
    readOnly: pending,
    required: true,
    minLength: min,
    maxLength: max,
    autoComplete: "off",
    placeholder: current.placeholder,
    "aria-invalid": Boolean(error && !retry),
    "aria-describedby": error ? "assistant-error" : undefined,
  };

  return (
    <>
      <section
        className={"panel " + styles.panel}
        aria-label="Course assistant"
      >
        <div role="group" aria-label="Assistant mode" className={styles.modes}>
          {(Object.keys(modes) as Mode[]).map((key) => {
            const { name, icon: Icon } = modes[key];
            return (
              <button
                key={key}
                type="button"
                disabled={pending}
                aria-pressed={mode === key}
                onClick={() => {
                  if (key !== mode) {
                    setMode(key);
                    clear();
                  }
                }}
              >
                <Icon size={18} aria-hidden="true" />
                {name}
              </button>
            );
          })}
        </div>
        <form onSubmit={submit} noValidate aria-busy={pending}>
          <label htmlFor={input.id}>{current.label}</label>
          {mode === "search" ? (
            <input
              {...input}
              type="search"
              onChange={(event) => fill(event.target.value)}
            />
          ) : (
            <textarea
              {...input}
              rows={3}
              onChange={(event) => fill(event.target.value)}
            />
          )}
          {error && (
            <p className="alert" role="alert" id="assistant-error">
              {error}
            </p>
          )}
          <div className={styles.submit}>
            <small className="muted">
              {drafts[mode].length} / {max}
            </small>
            <button type="submit" className="btn" disabled={pending}>
              {pending ? (
                <>
                  <LoaderCircle
                    className={styles.spinner}
                    size={18}
                    aria-hidden="true"
                  />
                  Checking the catalog…
                </>
              ) : (
                <>
                  {retry ? "Retry" : current.action}
                  <ArrowRight size={18} aria-hidden="true" />
                </>
              )}
            </button>
          </div>
        </form>
      </section>
      <div aria-live="polite" aria-atomic="true">
        {pending && <span className="sr-only">Checking the catalog…</span>}
        {result && <Results result={result} titles={titles} />}
      </div>
      {!result && !pending && (
        <div className={styles.examples}>
          <span className="muted">Try</span>
          {current.examples.map((text) => (
            <button
              type="button"
              key={text}
              onClick={() => {
                fill(text);
                document.getElementById(input.id)?.focus();
              }}
            >
              {text}
            </button>
          ))}
        </div>
      )}
    </>
  );
}
