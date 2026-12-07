import "server-only";
import { drizzle } from "drizzle-orm/mysql2";
import mysql from "mysql2/promise";
import * as schema from "./schema";

// One connection pool per server process. In dev, keep it on globalThis so hot reloads
// don't open a new pool each time.
const globalForDb = globalThis as unknown as { leonithDbPool?: mysql.Pool };

const createPool = () => {
  // Every connection talks UTC both ways, so dates are right whatever time zone the
  // MySQL server is set to (Hostinger's and a Mac's differ). Pages format them for India.
  const created = mysql.createPool({ uri: process.env.DATABASE_URL, connectionLimit: 5, waitForConnections: true, timezone: "Z" });
  created.pool.on("connection", (connection) => {
    connection.query("SET time_zone = '+00:00'");
  });
  return created;
};

const pool = globalForDb.leonithDbPool ?? createPool();

if (process.env.NODE_ENV !== "production") globalForDb.leonithDbPool = pool;

export const db = drizzle(pool, { schema, mode: "default" });
export * from "./schema";
