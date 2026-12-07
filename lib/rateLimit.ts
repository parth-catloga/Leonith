import "server-only";
import { headers } from "next/headers";

// A small in-memory limiter (one Node process on Hostinger, so this is enough to slow down
// password guessing and form spam). Resets when the app restarts.
const hits = new Map<string, number[]>();

export async function clientIp() {
  const list = await headers();
  return list.get("x-forwarded-for")?.split(",")[0]?.trim() || list.get("x-real-ip") || "unknown";
}

// True when `key` has made fewer than `limit` attempts in the last `windowMs`; records this one.
export function allow(key: string, limit: number, windowMs: number) {
  const now = Date.now();
  const recent = (hits.get(key) ?? []).filter((time) => now - time < windowMs);
  if (recent.length >= limit) {
    hits.set(key, recent);
    return false;
  }
  recent.push(now);
  hits.set(key, recent);
  if (hits.size > 5000) hits.clear();
  return true;
}
