// Loads .env.local then .env for scripts that run outside Next (drizzle-kit, seed).
// Next loads these files itself; on the server the hosting panel's variables win anyway.
for (const file of [".env.local", ".env"]) {
  try {
    process.loadEnvFile(file);
  } catch {
    // File not there: fine.
  }
}
