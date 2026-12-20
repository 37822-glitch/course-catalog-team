import { NextRequest } from "next/server";
import { api, token } from "@/lib/session";
import { allowed } from "@/lib/shared";
type Context = { params: Promise<{ path: string[] }> };
function deny(status: number, detail: string) {
  return Response.json({ status, detail }, { status });
}
async function relay(req: NextRequest, { params }: Context) {
  const method = req.method;
  if (
    method !== "GET" &&
    req.headers.get("origin") !==
      (process.env.FRONTEND_ORIGIN || "http://localhost:3000")
  )
    return deny(403, "Invalid request origin");
  const parts = (await params).path;
  const path = parts.join("/");
  if (parts.some((s) => s.includes("/")) || !allowed(method, path))
    return deny(404, "Unknown resource");
  const access = await token();
  if (!access) return deny(401, "Session expired");
  const headers = new Headers({ Authorization: "Bearer " + access });
  for (const k of ["content-type", "range", "content-length"]) {
    const v = req.headers.get(k);
    if (v) headers.set(k, v);
  }
  const options: RequestInit & { duplex: "half" } = {
    method,
    headers,
    redirect: "error",
    cache: "no-store",
    body: req.body,
    duplex: "half",
    signal: req.signal,
  };
  try {
    const r = await fetch(api + "/" + path + req.nextUrl.search, options);
    const out = new Headers({
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
    });
    for (const k of [
      "content-type",
      "content-range",
      "content-length",
      "accept-ranges",
      "retry-after",
    ]) {
      const v = r.headers.get(k);
      if (v) out.set(k, v);
    }
    return new Response(r.body, { status: r.status, headers: out });
  } catch {
    return deny(503, "The service is unavailable. Please retry.");
  }
}
export { relay as GET, relay as POST, relay as PUT, relay as DELETE };
