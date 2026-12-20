import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CourseManager from "@/components/admin-courses";
import LessonManager from "@/components/admin-lessons";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh() {} }) }));

// jsdom currently omits the native dialog methods.
if (!HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
}
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Course administration", () => {
  it("keeps the course ID read-only and shows errors next to invalid fields", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("fetch", async () =>
      Response.json(
        {
          detail: "Please check the highlighted fields.",
          errors: [{ field: "title", message: "Choose a longer title" }],
        },
        { status: 422 },
      ),
    );
    render(
      <CourseManager
        courses={[
          {
            id: "design",
            title: "Design",
            description: "Foundations",
            isElective: true,
            level: "beginner",
            credits: 4,
            likes: 0,
            lessonsCount: 0,
            durationSeconds: 0,
            enrolledCount: 0,
          },
        ]}
      />,
    );
    await user.click(screen.getByRole("button", { name: /edit design/i }));
    expect(screen.getByLabelText(/course id/i)).toHaveAttribute("readonly");
    await user.click(screen.getByRole("button", { name: /save changes/i }));
    expect(await screen.findByText("Choose a longer title")).toHaveAttribute(
      "role",
      "alert",
    );
  });

  it("preserves a draft after a rejected file and retries on the same lesson", async () => {
    const user = userEvent.setup();
    const lesson = {
      id: 19,
      title: "Opening",
      position: 1,
      durationSeconds: 90,
      isPreview: false,
      hasVideo: false,
    };
    const sent: string[] = [];
    vi.stubGlobal("fetch", async (url: string) => {
      sent.push(url);
      if (url.endsWith("/lessons"))
        return Response.json(lesson, { status: 201 });
      if (sent.length === 2)
        return Response.json({ detail: "Unsupported video" }, { status: 415 });
      return Response.json({ ...lesson, hasVideo: true });
    });
    render(<LessonManager courseId="sql" lessons={[]} maxMB={5} />);
    await user.click(screen.getByRole("button", { name: /new lesson/i }));
    await user.type(screen.getByLabelText(/^title/i), "Opening");
    const file = new File(["example"], "lesson.mp4", { type: "video/mp4" });
    await user.upload(screen.getByLabelText(/video file/i), file);
    await user.click(screen.getByRole("button", { name: /create lesson/i }));
    expect(await screen.findByText(/unsupported video/i)).toHaveAttribute(
      "role",
      "alert",
    );
    await user.upload(
      screen.getByLabelText(/video file/i),
      new File(["different"], "second.mp4", { type: "video/mp4" }),
    );
    await user.click(screen.getByRole("button", { name: /upload video/i }));
    expect(await screen.findByText(/video uploaded/i)).toBeVisible();
    expect(sent).toEqual([
      "/api/courses/sql/lessons",
      "/api/lessons/19/video",
      "/api/lessons/19/video",
    ]);
  });
});

it("shows exact dates and values in the accessible enrollment breakdown", async () => {
  const { default: Report } = await import("@/components/admin-report");
  render(
    <Report
      data={{
        byDay: [
          { day: "2026-01-01", enrolled: 0 },
          { day: "2026-01-02", enrolled: 4 },
        ],
        byCourse: [{ courseId: "test", title: "Example course", enrolled: 4 }],
        popularCourses: [],
        completedLessons: [],
      }}
    />,
  );
  await userEvent.click(screen.getByText("View daily counts"));
  const breakdown = screen.getByRole("table", { name: "Daily enrollments" });
  expect(breakdown).toHaveTextContent("Jan 1");
  expect(breakdown).toHaveTextContent("Jan 2");
  expect(screen.getByRole("link", { name: "Example course" })).toHaveAttribute(
    "href",
    "/courses/test",
  );
});

it("confirms lesson deletion before replacing any earlier status", async () => {
  const user = userEvent.setup();
  vi.stubGlobal("fetch", async () => new Response(null, { status: 204 }));
  render(
    <LessonManager
      courseId="sql"
      maxMB={5}
      lessons={[
        {
          id: 3,
          title: "First steps",
          position: 1,
          durationSeconds: 80,
          isPreview: false,
          hasVideo: false,
        },
      ]}
    />,
  );
  await user.click(screen.getByRole("button", { name: "Delete First steps" }));
  expect(screen.getByRole("dialog")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Delete" }));
  expect(await screen.findByRole("status")).toHaveTextContent(
    "Lesson deleted.",
  );
});
