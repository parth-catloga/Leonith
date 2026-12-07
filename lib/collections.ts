import "server-only";
import { isNull, max, sql } from "drizzle-orm";
import { collections, db, products } from "./db";
import { toSlug } from "./slug";

// Collections are created from the product form only (there is no separate collections page).

// Finds a collection by name ignoring case ("marble" finds "Marble"), or creates it.
// Used by the product form, where the Collection field accepts a new name.
export async function findOrCreateCollection(rawName: string) {
  const name = rawName.trim().replace(/\s+/g, " ");
  const [existing] = await db
    .select()
    .from(collections)
    .where(sql`lower(${collections.name}) = ${name.toLowerCase()}`);
  if (existing) return existing.id;

  const [{ value: lastOrder }] = await db.select({ value: max(collections.sortOrder) }).from(collections);
  const baseSlug = toSlug(name) || "collection";
  let slug = baseSlug;
  for (let n = 2; (await db.select({ id: collections.id }).from(collections).where(sql`${collections.slug} = ${slug}`)).length; n++) {
    slug = `${baseSlug}-${n}`;
  }
  const [result] = await db.insert(collections).values({ name, slug, sortOrder: (lastOrder ?? -1) + 1 });
  return result.insertId;
}

// Deletes collections no product uses any more (e.g. after a product moves to another
// collection or is deleted), so the Collection dropdown only lists ones in use.
export async function removeEmptyCollections() {
  const empty = await db
    .select({ id: collections.id })
    .from(collections)
    .leftJoin(products, sql`${products.collectionId} = ${collections.id}`)
    .where(isNull(products.id));
  for (const { id } of empty) {
    await db.delete(collections).where(sql`${collections.id} = ${id}`);
  }
}
