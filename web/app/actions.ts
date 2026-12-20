"use server";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { api, save } from "@/lib/session";
import { viewer } from "@/lib/dal";
import { safeNext, type Problem } from "@/lib/shared";
async function originOK() {
  return (
    (await headers()).get("origin") ===
    (process.env.FRONTEND_ORIGIN || "http://localhost:3000")
  );
}
export async function authenticate(
  register: boolean,
  next: string,
  prev: Problem,
  form: FormData,
): Promise<Problem> {
  if (!(await originOK()))
    return { detail: "Please open this form on the original website." };
  if (await viewer()) redirect("/my-courses");
  const email = String(form.get("email")).trim();
  const password = String(form.get("password"));
  const name = String(form.get("name")).trim();
  try {
    const r = await fetch(api + (register ? "/auth/register" : "/auth/login"), {
      method: "POST",
      cache: "no-store",
      headers: register ? { "Content-Type": "application/json" } : {},
      body: register
        ? JSON.stringify({ email, password, name })
        : new URLSearchParams({ username: email, password }),
      signal: AbortSignal.timeout(12000),
    });
    if (!r.ok) {
      const error: Problem = await r.json();
      return { detail: error.detail, errors: error.errors };
    }
    await save((await r.json()).access_token);
  } catch {
    return { detail: "The sign-in service is unavailable. Please try again." };
  }
  redirect(safeNext(next));
}
export async function logout() {
  if (!(await originOK())) throw Error("Invalid origin");
  await viewer();
  (await cookies()).delete("session");
  redirect("/login");
}
