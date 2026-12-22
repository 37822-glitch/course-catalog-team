import "server-only";
import { cookies } from "next/headers";
export const api = process.env.API_URL || "http://localhost:8000";
export async function token() {
  return (await cookies()).get("session")?.value;
}
// Only for the header timer after viewer() has validated the session with /me.
export async function sessionExpiry() {
  const payload = (await token())?.split(".")[1];
  if (!payload) return null;
  const { exp } = JSON.parse(Buffer.from(payload, "base64url").toString());
  return typeof exp === "number" ? exp * 1000 : null;
}
export async function save(value: string) {
  (await cookies()).set("session", value, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 60 * Number(process.env.ACCESS_TOKEN_MINUTES || 15),
  });
}
