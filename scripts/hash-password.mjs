// Usage: node scripts/hash-password.mjs "your-password"
// Prints the value for ADMIN_PASSWORD_HASH (scrypt, "salt:hash" in hex, no $ signs so it is
// safe in .env files and hosting panels).
import { randomBytes, scryptSync } from "node:crypto";

// Trimmed the same way the login form's password is.
const password = process.argv[2]?.trim();
if (!password || password.length < 10) {
  console.error('Give a password of at least 10 characters: node scripts/hash-password.mjs "..."');
  process.exit(1);
}
const salt = randomBytes(16).toString("hex");
console.log(`${salt}:${scryptSync(password, salt, 64).toString("hex")}`);
