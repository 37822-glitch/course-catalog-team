import { act, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import Header from "../components/header";
import type { User } from "../lib/shared";

const router = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => location.pathname,
  useRouter: () => router,
}));

const admin: User = {
  id: 1,
  name: "Alex",
  email: "alex@example.com",
  role: "admin",
  studentId: null,
};

it("drops expired admin controls on a direct visit to the public catalog", () => {
  vi.useFakeTimers();
  try {
    const expiresAt = Date.now() + 60_000;
    history.replaceState(null, "", "/admin/courses");
    const { rerender } = render(<Header user={admin} expiresAt={expiresAt} />);
    act(() => {
      vi.advanceTimersByTime(59_000);
    });
    expect(screen.getByRole("link", { name: "Analytics" })).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(1_000);
    });
    history.replaceState(null, "", "/courses");
    rerender(<Header user={admin} expiresAt={expiresAt} />);
    expect(screen.queryByRole("link", { name: /Alex/ })).toBeNull();
    expect(screen.queryByRole("link", { name: "Analytics" })).toBeNull();
    expect(screen.getByRole("link", { name: "Log in" })).toBeInTheDocument();

    rerender(<Header user={admin} expiresAt={Date.now() + 60_000} />);
    expect(screen.getByRole("link", { name: /Alex/ })).toBeInTheDocument();
  } finally {
    vi.useRealTimers();
  }
});

it.each(["/login", "/register"])(
  "clears the expired profile and admin links on %s and later public pages",
  (path) => {
    // Client navigation reuses the layout's viewer until a server refresh.
    let viewer: User | null = admin;
    router.refresh.mockImplementation(() => {
      viewer = null;
    });
    history.replaceState(null, "", "/admin/courses");
    const { rerender } = render(<Header user={viewer} expiresAt={null} />);
    expect(screen.getByRole("link", { name: /Alex/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Analytics" })).toBeInTheDocument();

    for (const destination of [path, "/courses"]) {
      history.replaceState(null, "", destination);
      rerender(<Header user={viewer} expiresAt={null} />);
      expect(screen.queryByRole("link", { name: /Alex/ })).toBeNull();
      expect(screen.queryByRole("link", { name: "Analytics" })).toBeNull();
      expect(screen.getByRole("link", { name: "Log in" })).toBeInTheDocument();
    }
  },
);
