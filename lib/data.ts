import "server-only";
import { asc, eq } from "drizzle-orm";
import { cacheLife, cacheTag } from "next/cache";
import { collections, db, products, projects } from "./db";
import type { Product, Project } from "./types";

// Public-site reads. Cached and tagged so the admin panel can refresh them with updateTag()
// the moment something changes. Only published rows are returned.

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
