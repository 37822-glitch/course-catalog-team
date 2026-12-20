export type Course = {
  id: string;
  title: string;
  description: string;
  credits: number;
  level: string;
  isElective: boolean;
  likes: number;
  lessonsCount: number;
  durationSeconds: number;
  enrolledCount: number;
};
export type Lesson = {
  id: number;
  title: string;
  position: number;
  durationSeconds: number;
  isPreview: boolean;
  courseId?: string;
  description?: string;
  hasVideo?: boolean;
  videoSize?: number;
  videoType?: string;
};
export type User = {
  id: number;
  name: string | null;
  studentId: number | null;
  role: "student" | "admin";
  email: string;
};
export type Progress = {
  completedLessons: number;
  totalLessons: number;
  percent: number;
  completedLessonIds: number[];
  nextLessonId: number | null;
};
export type Enrollment = { id: number; courseId: string; enrolledAt: string };
export type Hit = { courseId: string; title: string; score: number };
export type Problem = {
  detail?: string;
  errors?: { field: string; message: string }[];
};
export const levels = ["beginner", "intermediate", "advanced"];
export function duration(n: number) {
  return (
    (n >= 3600 ? Math.floor(n / 3600) + ":" : "") +
    String(Math.floor((n % 3600) / 60)).padStart(n >= 3600 ? 2 : 1, "0") +
    ":" +
    String(n % 60).padStart(2, "0")
  );
}
export const slug = (s: string) =>
  /^[a-z0-9]+(-[a-z0-9]+)*$/.test(s) && s.length <= 64;
export const protectedPath = (s: string) =>
  /^\/(admin|account|assistant|favorites|my-courses|courses\/[^/]+\/lessons)(\/|$)/.test(
    s,
  );
export const safeNext = (s: unknown) =>
  typeof s === "string" &&
  /^\/(?:|about|my-courses|favorites|assistant|account|courses(?:\/[a-z0-9-]+(?:\/lessons\/\d+)?)?|admin\/(?:analytics|courses(?:\/[a-z0-9-]+\/lessons)?))$/.test(
    s,
  )
    ? s
    : "/my-courses";
export const loginPath = (p: string) =>
  "/login?next=" + encodeURIComponent(safeNext(p));
const routes: Record<string, RegExp> = {
  GET: /^(search|courses(?:\/[a-z0-9-]+(?:\/(progress|lessons))?)?|lessons\/\d+\/video)$/,
  POST: /^(ws\/ticket|enrollments|courses(?:\/[a-z0-9-]+\/(like|lessons))?|ai\/(ask|recommend))$/,
  PUT: /^((courses|favorites)\/[a-z0-9-]+|lessons\/\d+(\/(progress|video))?)$/,
  DELETE: /^((courses|favorites)\/[a-z0-9-]+|(lessons|enrollments)\/\d+)$/,
};
export function allowed(method: string, path: string) {
  return routes[method]?.test(path) ?? false;
}
export const publicApi =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const socketUrl =
  process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws";
export function message(e: unknown) {
  return e instanceof Error ? e.message : "Request failed. Please try again.";
}
export class ApiError extends Error {
  constructor(public problem: Problem) {
    super(problem.detail || "Request failed. Please try again.");
  }
}
export async function request<T>(
  path: string,
  method = "GET",
  data?: unknown,
): Promise<T> {
  const file = data instanceof File;
  const r = await fetch("/api" + path, {
    method,
    body: file ? data : JSON.stringify(data),
    headers: data && !file ? { "Content-Type": "application/json" } : {},
    cache: "no-store",
  });
  if (r.status === 401) {
    location.assign(loginPath(location.pathname));
    throw Error("Session expired");
  }
  if (!r.ok) throw new ApiError(await r.json().catch(() => ({})));
  return r.status === 204 ? (undefined as T) : await r.json();
}
