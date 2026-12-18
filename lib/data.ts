import "server-only";
import { asc, eq } from "drizzle-orm";
import { cacheLife, cacheTag } from "next/cache";
import { connection } from "next/server";
import { collections, db, products, projects } from "./db";
import type { Product, Project } from "./types";

// Public-site reads. Cached and tagged so the admin panel can refresh them with updateTag()
// the moment something changes. Only published rows are returned.

// The build may run without database settings. Each public read waits for this first: with no
// DATABASE_URL, a build stops prerendering here and leaves the content for the first visit
// (so callers need a Suspense boundary). On a running server, a missing setting is an error.
async function databaseConfigured() {
  if (process.env.DATABASE_URL) return;
  await connection();
  throw new Error("DATABASE_URL is not set. Add it to the server's environment variables (see .env.example).");
}

// For generateStaticParams, which has no request to wait for. Cache Components needs at least
// one param, so with nothing to prerender a placeholder (a 404) keeps the build from failing.
async function staticSlugs(readSlugs: () => Promise<string[]>) {
  const slugs = process.env.DATABASE_URL ? await readSlugs() : [];
  return (slugs.length > 0 ? slugs : ["_none"]).map((slug) => ({ slug }));
}

export const productStaticParams = () => staticSlugs(async () => (await readProducts()).map(({ id }) => id));
export const projectStaticParams = () => staticSlugs(async () => (await readProjects()).map(({ slug }) => slug));

const productColumns = {
  id: products.slug,
  name: products.name,
  look: collections.name,
  finish: products.finish,
  size: products.size,
  thickness: products.thickness,
  uses: products.uses,
  image: products.image,
};

export async function getProducts(): Promise<Product[]> {
  await databaseConfigured();
  return readProducts();
}

async function readProducts(): Promise<Product[]> {
  "use cache";
  cacheLife("max");
  cacheTag("products");
  return db
    .select(productColumns)
    .from(products)
    .innerJoin(collections, eq(products.collectionId, collections.id))
    .where(eq(products.published, true))
    .orderBy(asc(products.name));
}

export async function getProduct(slug: string): Promise<Product | undefined> {
  return (await getProducts()).find((product) => product.id === slug);
}

// Collection names in the order set in the admin panel (only those with published products).
export async function getCollectionNames(): Promise<string[]> {
  await databaseConfigured();
  return readCollectionNames();
}

async function readCollectionNames(): Promise<string[]> {
  "use cache";
  cacheLife("max");
  cacheTag("products");
  const rows = await db
    .selectDistinct({ name: collections.name, sortOrder: collections.sortOrder })
    .from(collections)
    .innerJoin(products, eq(products.collectionId, collections.id))
    .where(eq(products.published, true))
    .orderBy(asc(collections.sortOrder), asc(collections.name));
  return rows.map((row) => row.name);
}

export async function getProjects(): Promise<Project[]> {
  await databaseConfigured();
  return readProjects();
}

async function readProjects(): Promise<Project[]> {
  "use cache";
  cacheLife("max");
  cacheTag("projects");
  const rows = await db
    .select()
    .from(projects)
    .where(eq(projects.published, true))
    .orderBy(asc(projects.sortOrder), asc(projects.id));
  return rows.map((row) => ({
    slug: row.slug,
    name: row.name,
    type: row.type,
    text: row.text,
    image: row.coverImage,
    location: row.location,
    year: row.year,
    applications: row.applications,
    slab: row.slab,
    brief: row.brief,
    gallery: row.gallery,
  }));
}

export async function getProject(slug: string): Promise<Project | undefined> {
  return (await getProjects()).find((project) => project.slug === slug);
}
