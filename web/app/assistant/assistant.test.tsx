import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import Assistant from "./assistant";

afterEach(() => vi.unstubAllGlobals());

it("submits a search only on Enter and links the matching course", async () => {
  const user = userEvent.setup();
  const fetchApi = vi
    .fn()
    .mockResolvedValue(
      Response.json([
        { courseId: "ai", title: "Build assistants", score: 0.4 },
      ]),
    );
  vi.stubGlobal("fetch", fetchApi);
  render(<Assistant />);
  await user.click(screen.getByRole("button", { name: "Search" }));
  await user.type(screen.getByRole("searchbox"), "chatbots");
  expect(fetchApi).not.toHaveBeenCalled();
  await user.keyboard("{Enter}");
  const link = await screen.findByRole("link", { name: /Build assistants/ });
  expect(link.getAttribute("href")).toBe("/courses/ai");
  expect(fetchApi.mock.calls[0][0]).toBe("/api/search?q=chatbots");
});

it("keeps model output as plain text and links its sources", async () => {
  const user = userEvent.setup();
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json({
        answer: "<b>PostgreSQL</b>",
        sources: [{ courseId: "sql", title: "Databases", score: 0.5 }],
      }),
    ),
  );
  render(<Assistant />);
  await user.click(screen.getByRole("button", { name: "Ask" }));
  await user.type(screen.getByRole("textbox"), "Where can I learn SQL?");
  await user.click(screen.getByRole("button", { name: "Ask a question" }));
  expect(await screen.findByText("<b>PostgreSQL</b>")).toBeTruthy();
  expect(
    screen.getByRole("link", { name: /Databases/ }).getAttribute("href"),
  ).toBe("/courses/sql");
});

it("preserves interests through an error so the learner can retry", async () => {
  const user = userEvent.setup();
  const send = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({ detail: "Temporary outage" }, { status: 503 }),
    )
    .mockResolvedValueOnce(
      Response.json({
        recommendations: [
          { courseId: "python", reason: "A first API project." },
        ],
        mode: "mock",
        model: "local",
      }),
    );
  vi.stubGlobal("fetch", send);
  render(<Assistant />);
  await user.type(screen.getByRole("textbox"), "Python");
  await user.click(screen.getByRole("button", { name: "Get recommendations" }));
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Temporary outage",
  );
  await user.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByText("A first API project.")).toBeTruthy();
  expect(
    screen.getByRole("link", { name: /Python/ }).getAttribute("href"),
  ).toBe("/courses/python");
});
