import { describe, it, vi, expect } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import Player from "../components/player";
import { request } from "../lib/shared";
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("../lib/shared", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../lib/shared")>()),
  request: vi.fn(),
}));
describe("lesson completion", () => {
  it("reflects a click immediately and reverts it if the write fails", async () => {
    const deferred = Promise.withResolvers<never>();
    vi.mocked(request).mockReturnValueOnce(deferred.promise);
    const progress = {
      completedLessonIds: [],
      completedLessons: 0,
      totalLessons: 1,
      percent: 0,
      nextLessonId: 4,
    };
    const course = {
      id: "react",
      title: "React",
      credits: 2,
      description: "",
      level: "beginner",
      likes: 0,
      durationSeconds: 5,
      enrolledCount: 1,
      lessonsCount: 1,
      isElective: false,
    };
    render(
      <Player
        student={5}
        course={course}
        initial={progress}
        item={{
          id: 4,
          position: 1,
          title: "Props",
          isPreview: false,
          durationSeconds: 5,
        }}
      />,
    );
    const mark = screen.getByRole("checkbox");
    fireEvent.click(mark);
    expect(mark).toBeChecked();
    expect(mark).toBeDisabled();
    deferred.reject(new Error("Try again"));
    await waitFor(() => expect(mark).not.toBeChecked());
    expect(screen.getByRole("alert")).toHaveTextContent("Try again");
  });
});
