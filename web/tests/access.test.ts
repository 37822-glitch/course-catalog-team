import { describe, it, expect } from "vitest";
import {
  safeNext,
  loginPath,
  allowed,
  protectedPath,
  duration,
} from "../lib/shared";

describe("navigation and proxy", () => {
  it.each([
    "//evil.com",
    "//evil.example",
    "https://evil.com",
    "https://evil.example",
    "http://evil.example/courses",
    "javascript:alert(1)",
    "/\\evil.com",
    "/%2fexample.com",
    "/%252Fexample.com",
    "/../..//example.com",
    "/courses/sql?next=https://evil.example",
    "/api/lessons/1/video",
    "/login",
    "",
  ])("rejects %s", (x) => expect(safeNext(x)).toBe("/my-courses"));
  it("falls back to /my-courses for non-string next values", () => {
    expect(safeNext(undefined)).toBe("/my-courses");
    expect(safeNext(null)).toBe("/my-courses");
  });
  it("preserves a local lesson", () =>
    expect(safeNext("/courses/sql/lessons/1")).toBe("/courses/sql/lessons/1"));
  it("builds a safe login redirect path for session expiry", () => {
    expect(loginPath("/courses/modern-frontend/lessons/1")).toBe(
      "/login?next=%2Fcourses%2Fmodern-frontend%2Flessons%2F1",
    );
    expect(loginPath("https://evil.example")).toBe(
      "/login?next=%2Fmy-courses",
    );
    expect(loginPath("//evil.example")).toBe("/login?next=%2Fmy-courses");
  });
  it("keeps the catalog public and a lesson protected", () => {
    expect(protectedPath("/courses/sql")).toBe(false);
    expect(protectedPath("/courses/sql/lessons/1")).toBe(true);
    expect(protectedPath("/admin/analytics")).toBe(true);
    expect(protectedPath("/account")).toBe(true);
    expect(protectedPath("/my-courses")).toBe(true);
  });
  it("only proxies allowed interactions", () => {
    expect(allowed("PUT", "lessons/12/video")).toBe(true);
    expect(allowed("POST", "auth/login")).toBe(false);
    expect(allowed("DELETE", "courses/../../auth")).toBe(false);
    expect(allowed("GET", "ws/ticket")).toBe(false);
  });
  it("formats short clips and long classes", () => {
    expect(duration(14)).toBe("0:14");
    expect(duration(3601)).toBe("1:00:01");
  });
});
