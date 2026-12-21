import { describe, it, expect } from "vitest";
import { safeNext, allowed, protectedPath, duration } from "../lib/shared";

describe("navigation and proxy", () => {
  it.each([
    "//evil.com",
    "https://evil.com",
    "/\\evil.com",
    "/%2fexample.com",
    "/%252Fexample.com",
    "/../..//example.com",
    "/api/lessons/1/video",
    "/login",
  ])("rejects %s", (x) => expect(safeNext(x)).toBe("/my-courses"));
  it("preserves a local lesson", () =>
    expect(safeNext("/courses/sql/lessons/1")).toBe("/courses/sql/lessons/1"));
  it("keeps the catalog public and a lesson protected", () => {
    expect(protectedPath("/courses/sql")).toBe(false);
    expect(protectedPath("/courses/sql/lessons/1")).toBe(true);
    expect(protectedPath("/admin/analytics")).toBe(true);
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
