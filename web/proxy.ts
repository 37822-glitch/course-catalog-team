import { NextRequest, NextResponse } from "next/server";
import { protectedPath, loginPath, publicApi, socketUrl } from "./lib/shared";
export function proxy(req: NextRequest) {
  const path = req.nextUrl.pathname;
  if (protectedPath(path) && !req.cookies.get("session")?.value)
    return NextResponse.redirect(new URL(loginPath(path), req.url));
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const dev = process.env.NODE_ENV === "development";
  const csp = [
    "default-src 'self'",
    "script-src 'self' 'nonce-" +
      nonce +
      "' 'strict-dynamic'" +
      (dev ? " 'unsafe-eval'" : ""),
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self'",
    "media-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
    "form-action 'self'",
    "connect-src 'self' " +
      new URL(publicApi).origin +
      " " +
      new URL(socketUrl).origin +
      (dev ? " ws://localhost:3000" : ""),
  ].join("; ");
  const headers = new Headers(req.headers);
  headers.set("Content-Security-Policy", csp);
  headers.set("x-nonce", nonce);
  const r = NextResponse.next({ request: { headers } });
  r.headers.set("Content-Security-Policy", csp);
  r.headers.set("X-Content-Type-Options", "nosniff");
  r.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  if (process.env.ENV === "production")
    r.headers.set("Strict-Transport-Security", "max-age=31536000");
  return r;
}
export const config = {
  matcher: ["/((?!api/|_next/static|_next/image|favicon.ico|art/).*)"],
};
