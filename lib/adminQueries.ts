import "server-only";
import { asc } from "drizzle-orm";
import { collections, db, products } from "./db";
import { splitUses } from "./uses";

const byName = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true });

// Distinct values, ignoring differences in capitals (first spelling wins).
const distinct = (values: string[]) => {
  const seen = new Map<string, string>();
  for (const value of values.map((item) => item.trim()).filter(Boolean)) {
    if (!seen.has(value.toLowerCase())) seen.set(value.toLowerCase(), value);
  }
  return [...seen.values()];
};

// The choices for the product form's dropdowns: everything already used on a product.
export async function productFormOptions() {
  const [collectionRows, productRows] = await Promise.all([
    db.select({ name: collections.name }).from(collections).orderBy(asc(collections.sortOrder), asc(collections.name)),
    db.select({ finish: products.finish, size: products.size, thickness: products.thickness, uses: products.uses }).from(products),
  ]);
  return {
    collections: collectionRows.map((row) => row.name),
    finishes: distinct(productRows.map((row) => row.finish)).sort(byName),
    sizes: distinct(productRows.map((row) => row.size)).sort(byName),
    thicknesses: distinct(productRows.map((row) => row.thickness)).sort((a, b) => parseFloat(a) - parseFloat(b) || byName(a, b)),
    uses: distinct(productRows.flatMap((row) => splitUses(row.uses))).sort(byName),
  };
}

export type ProductFormOptions = Awaited<ReturnType<typeof productFormOptions>>;
