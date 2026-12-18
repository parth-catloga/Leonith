// One-off: copies the products in app/components/slabs.ts and the projects in
// app/components/projects.ts into the database, so the site looks the same on day one.
// Safe to run again: rows whose slug already exists are left alone.
// Usage: npm run db:seed
//
// `npm run db:setup` (--setup) runs before every build: it applies new migrations, then seeds
// only if there are no collections, products or projects, so admin edits and deletions stay.
// With no DATABASE_URL it does nothing.
import "../lib/loadEnv.mjs";
import { drizzle } from "drizzle-orm/mysql2";
import { migrate } from "drizzle-orm/mysql2/migrator";
import { eq } from "drizzle-orm";
import mysql from "mysql2/promise";
import * as schema from "../lib/db/schema";
import { slabs, looks, textureUrl } from "../app/components/slabs";
import { projects } from "../app/components/projects";

const toSlug = (value: string) =>
  value.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

async function main() {
  const setup = process.argv.includes("--setup");
  if (setup && !process.env.DATABASE_URL) {
    console.log("Database setup skipped: DATABASE_URL is not set.");
    return;
  }

  const pool = mysql.createPool({ uri: process.env.DATABASE_URL });
  const db = drizzle(pool, { schema, mode: "default" });
  if (setup) {
    await migrate(db, { migrationsFolder: "./drizzle" });
    console.log("Database tables are up to date.");
  }
  // All or nothing, so a failed first seed is retried in full next time.
  await db.transaction(async (tx) => {
    if (setup && (await hasContent(tx))) console.log("Database already has content: nothing seeded.");
    else await seed(tx);
  });
  await pool.end();
}

type Db = Pick<ReturnType<typeof drizzle<typeof schema>>, "select" | "insert" | "$count">;

async function hasContent(db: Db) {
  for (const table of [schema.collections, schema.products, schema.projects]) {
    if ((await db.$count(table)) > 0) return true;
  }
  return false;
}

async function seed(db: Db) {
  const collectionIds = new Map<string, number>();
  for (const [index, name] of looks.filter((look) => look !== "All").entries()) {
    const [existing] = await db.select().from(schema.collections).where(eq(schema.collections.name, name));
    if (existing) {
      collectionIds.set(name, existing.id);
      continue;
    }
    const [result] = await db.insert(schema.collections).values({ name, slug: toSlug(name), sortOrder: index });
    collectionIds.set(name, result.insertId);
  }

  let addedProducts = 0;
  for (const [index, slab] of slabs.entries()) {
    const [existing] = await db.select({ id: schema.products.id }).from(schema.products).where(eq(schema.products.slug, slab.id));
    if (existing) continue;
    await db.insert(schema.products).values({
      slug: slab.id,
      name: slab.name,
      collectionId: collectionIds.get(slab.look)!,
      finish: slab.finish,
      size: slab.size,
      thickness: slab.thickness,
      uses: slab.uses,
      image: textureUrl(slab),
      sortOrder: index,
    });
    addedProducts++;
  }

  let addedProjects = 0;
  for (const [index, project] of projects.entries()) {
    const [existing] = await db.select({ id: schema.projects.id }).from(schema.projects).where(eq(schema.projects.slug, project.slug));
    if (existing) continue;
    await db.insert(schema.projects).values({
      slug: project.slug,
      name: project.name,
      type: project.type,
      text: project.text,
      location: project.location,
      year: project.year,
      applications: project.applications,
      slab: project.slab,
      brief: project.brief,
      coverImage: project.image,
      gallery: project.gallery,
      sortOrder: index,
    });
    addedProjects++;
  }

  console.log(`Seeded ${collectionIds.size} collections, ${addedProducts} products, ${addedProjects} projects.`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
