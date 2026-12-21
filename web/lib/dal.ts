import "server-only";
import { cache } from "react";
import { redirect, notFound } from "next/navigation";
import { api, token } from "./session";
import { loginPath, type User, type Course, type Enrollment } from "./shared";
export async function read<T>(path: string, body?: object): Promise<T> {
  const access = (await viewer()) ? await token() : undefined;
  const r = await fetch(api + path, {
    cache: "no-store",
    method: body ? "POST" : "GET",
    headers: {
      ...(access ? { Authorization: "Bearer " + access } : {}),
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(8000),
  });
  if (r.status === 404) notFound();
  if (!r.ok) throw Error("Unable to reach the course service.");
  return r.json();
}
export const viewer = cache(async (): Promise<User | null> => {
  const access = await token();
  if (!access) return null;
  const r = await fetch(api + "/me", {
    headers: { Authorization: "Bearer " + access },
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (r.status === 401) return null;
  if (!r.ok) throw Error("Account service unavailable");
  return r.json();
});
export async function requireUser(path: string) {
  const user = await viewer();
  if (!user) redirect(loginPath(path));
  return user;
}
export async function myEnrollment(user: User | null, course: string) {
  if (!user?.studentId) return null;
  for (let page = 1; ; page++) {
    const list = await read<Enrollment[]>(
      "/students/" + user.studentId + "/enrollments?page_size=100&page=" + page,
    );
    const own = list.find((e) => e.courseId === course);
    if (own || list.length < 100) return own ?? null;
  }
}
export async function favorites(user: User | null) {
  return user?.role === "student" ? read<Course[]>("/favorites") : [];
}
