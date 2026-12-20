"use client";
import { useActionState, useState } from "react";
import Link from "next/link";
import { ArrowRight, Eye, EyeOff } from "lucide-react";
import { authenticate } from "@/app/actions";
export default function Auth({
  register,
  next,
}: {
  register: boolean;
  next?: string;
}) {
  const [problem, action, pending] = useActionState(
    authenticate.bind(null, register, next || "/my-courses"),
    {},
  );
  const [visible, toggle] = useState(false);
  const [identity, set] = useState({ name: "", email: "" });
  function issue(field: string) {
    const item = problem.errors?.find((e) => e.field === field);
    return (
      item && (
        <span className="alert" role="alert">
          {item.message}
        </span>
      )
    );
  }
  return (
    <div className="auth panel stack">
      <div>
        <p className="eyebrow">Forma account</p>
        <h1>{register ? "Create an account" : "Welcome back"}</h1>
      </div>
      {next && !register && (
        <p role="status">Session expired. Log in to continue.</p>
      )}
      <form action={action} className="stack">
        {register && (
          <label>
            Full name
            <input
              autoComplete="name"
              placeholder="Your name"
              required
              name="name"
              value={identity.name}
              onChange={(e) => set({ ...identity, name: e.target.value })}
              minLength={2}
              maxLength={120}
            />
            {issue("name")}
          </label>
        )}
        <label>
          Email address
          <input
            type="email"
            name="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={identity.email}
            onChange={(e) => set({ ...identity, email: e.target.value })}
            required
          />
          {issue("email")}
        </label>
        <div>
          <label htmlFor="pass">Password</label>
          <div className="password">
            <input
              id="pass"
              name="password"
              type={visible ? "text" : "password"}
              autoComplete={register ? "new-password" : "current-password"}
              required
              minLength={register ? 15 : 1}
              maxLength={128}
            />
            <button
              type="button"
              className="icon"
              aria-label={visible ? "Hide password" : "Show password"}
              onClick={() => toggle(!visible)}
            >
              {visible ? <EyeOff /> : <Eye />}
            </button>
          </div>
          {register && <small>Use 15 to 128 characters.</small>}
          {issue("password")}
        </div>
        {problem.detail && (
          <p className="alert" role="alert">
            {problem.detail}
          </p>
        )}
        <button className="btn" disabled={pending}>
          {pending ? "Please wait…" : register ? "Create account" : "Log in"}{" "}
          <ArrowRight size={18} />
        </button>
      </form>
      <p>
        {register ? "Already registered?" : "New to Forma?"}{" "}
        <Link
          className="textlink"
          href={
            (register ? "/login" : "/register") +
            (next ? "?next=" + encodeURIComponent(next) : "")
          }
        >
          {register ? "Log in" : "Create an account"}
        </Link>
      </p>
    </div>
  );
}
