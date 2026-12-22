import { fireEvent, render, screen } from "@testing-library/react";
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

it("shows loading state and blocks duplicate submissions while pending", async () => {
  const user = userEvent.setup();
  let resolveFetch!: (value: Response) => void;
  const fetchApi = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        resolveFetch = resolve;
      }),
  );
  vi.stubGlobal("fetch", fetchApi);

  const { container } = render(
    <Assistant titles={{ "modern-frontend": "Modern Frontend Development" }} />,
  );
  const textbox = screen.getByRole("textbox");
  await user.type(textbox, "React interfaces");
  expect(fetchApi).not.toHaveBeenCalled();

  const submitButton = screen.getByRole("button", {
    name: "Get recommendations",
  });
  await user.click(submitButton);

  expect(fetchApi).toHaveBeenCalledTimes(1);
  expect(
    screen.getByRole("button", { name: /Checking the catalog/ }),
  ).toBeDisabled();
  expect(screen.getByRole("button", { name: "Search" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();
  expect(textbox).toHaveAttribute("readonly");
  const form = container.querySelector("form")!;
  expect(form).toHaveAttribute("aria-busy", "true");

  fireEvent.submit(form);
  expect(fetchApi).toHaveBeenCalledTimes(1);

  resolveFetch(
    Response.json({
      recommendations: [
        { courseId: "modern-frontend", reason: "Hands-on React projects." },
      ],
      mode: "mock",
      model: "local",
    }),
  );

  const link = await screen.findByRole("link", {
    name: /Modern Frontend Development/,
  });
  expect(link.getAttribute("href")).toBe("/courses/modern-frontend");
  expect(form).toHaveAttribute("aria-busy", "false");
});

it("shows an empty-state message with catalog link when search returns no matches", async () => {
  const user = userEvent.setup();
  const fetchApi = vi.fn().mockResolvedValue(Response.json([]));
  vi.stubGlobal("fetch", fetchApi);

  render(<Assistant />);
  await user.click(screen.getByRole("button", { name: "Search" }));
  await user.type(screen.getByRole("searchbox"), "zzqbmxst{Enter}");

  expect(await screen.findByText(/No courses matched\./)).toBeTruthy();
  expect(
    screen.getByRole("link", { name: "browse the catalog" }).getAttribute("href"),
  ).toBe("/courses");
});

it("validates short input without calling the API", async () => {
  const user = userEvent.setup();
  const fetchApi = vi.fn();
  vi.stubGlobal("fetch", fetchApi);

  render(<Assistant />);
  const textbox = screen.getByRole("textbox");
  await user.type(textbox, "ab");
  expect(fetchApi).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: "Get recommendations" }));
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Enter at least 3 characters.",
  );
  expect(textbox).toHaveAttribute("aria-invalid", "true");
  expect(fetchApi).not.toHaveBeenCalled();
});

it("redirects safely to login when the session expires with 401", async () => {
  const user = userEvent.setup();
  const assign = vi.fn();
  vi.stubGlobal("location", {
    ...window.location,
    pathname: "/assistant",
    assign,
  });
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json({ detail: "Unauthorized" }, { status: 401 }),
      ),
  );

  render(<Assistant />);
  await user.type(screen.getByRole("textbox"), "Python backend");
  await user.click(screen.getByRole("button", { name: "Get recommendations" }));

  expect((await screen.findByRole("alert")).textContent).toContain(
    "Session expired",
  );
  expect(assign).toHaveBeenCalledWith("/login?next=%2Fassistant");
});
