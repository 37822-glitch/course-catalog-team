import "server-only";
import { cookies } from "next/headers";
export const api = process.env.API_URL || "http://localhost:8000";
export async function token() {
  return (await cookies()).get("session")?.value;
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
