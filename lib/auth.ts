import "server-only";
import { scryptSync, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { createSessionToken, isValidSessionToken, SESSION_COOKIE, SESSION_DAYS } from "./session";

// The one shared admin account lives in env vars: ADMIN_EMAIL and ADMIN_PASSWORD_HASH
// (made with `npm run hash-password -- "..."`).
export function checkCredentials(email: string, password: string) {
  const expectedEmail = (process.env.ADMIN_EMAIL ?? "").trim().toLowerCase();
  const [salt, hash] = (process.env.ADMIN_PASSWORD_HASH ?? "").split(":");
  if (!expectedEmail || !salt || !hash) return false;

  const expected = Buffer.from(hash, "hex");
  // Spaces around a copy-pasted password are never meant to be part of it.
  const actual = scryptSync(password.trim(), salt, expected.length);
  // Always run the comparison so a wrong email takes as long as a wrong password.
  const passwordOk = actual.length === expected.length && timingSafeEqual(actual, expected);
  return passwordOk && email.trim().toLowerCase() === expectedEmail;
}

export async function startSession() {
  (await cookies()).set(SESSION_COOKIE, await createSessionToken(), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: SESSION_DAYS * 24 * 60 * 60,
  });
}

export async function endSession() {
  (await cookies()).delete(SESSION_COOKIE);
}

export async function isAdmin() {
  return isValidSessionToken((await cookies()).get(SESSION_COOKIE)?.value);
}

// Call at the top of every admin page and every admin server action. This is the real check;
// proxy.ts only redirects early for convenience.
export async function requireAdmin() {
  if (!(await isAdmin())) redirect("/admin/login");
}
