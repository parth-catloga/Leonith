"use server";

import { eq } from "drizzle-orm";
import { updateTag } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { requireAdmin } from "@/lib/auth";
import { productFormOptions } from "@/lib/adminQueries";
import { findOrCreateCollection, removeEmptyCollections } from "@/lib/collections";
import { db, products } from "@/lib/db";
import { toSlug } from "@/lib/slug";
import { joinUses, splitUses } from "@/lib/uses";
import { deleteUpload, isFile, saveUpload, UploadError } from "@/lib/uploads";
import { textValues, type FormState } from "../../formState";

const required = (label: string, max = 120) => z.string().trim().min(1, `${label} is required.`).max(max, `${label} is too long.`);

const productSchema = z.object({
  name: required("Name"),
  collection: required("Collection", 80),
  finish: required("Finish"),
  size: required("Size"),
  thickness: required("Thickness", 40),
  uses: z.string().trim().max(255).default(""),
});

export async function saveProduct(_state: FormState, formData: FormData): Promise<FormState> {
  await requireAdmin();
  const values = textValues(formData);
  const id = Number(formData.get("id")) || null;

  const parsed = productSchema.safeParse(values);
  if (!parsed.success) {
    return { message: "Check the highlighted fields.", fieldErrors: z.flattenError(parsed.error).fieldErrors, values };
  }
  const data = parsed.data;

  const [current] = id ? await db.select().from(products).where(eq(products.id, id)) : [];
  if (id && !current) return { message: "This product no longer exists.", values };

  // The page address (/collection/<slug>) is made from the name when the product is added and
  // then kept, so renaming a product never breaks links people have shared.
  const slug = current?.slug ?? (await uniqueSlug(data.name));

  const photo = formData.get("image");
  if (!current && !isFile(photo)) return { fieldErrors: { image: ["Add a photo."] }, values };

  let image = current?.image;
  try {
    if (isFile(photo)) image = await saveUpload(photo, "products");
  } catch (error) {
    if (error instanceof UploadError) return { fieldErrors: { image: [error.message] }, values };
    throw error;
  }

  // A value typed in different capitals ("12 MM") is saved with the existing spelling ("12 mm"),
  // so the dropdowns and the site's filters don't get near-duplicates.
  const existing = await productFormOptions();
  const sameAs = (choices: string[], typed: string) => {
    const tidy = typed.trim().replace(/\s+/g, " ");
    return choices.find((choice) => choice.toLowerCase() === tidy.toLowerCase()) ?? tidy;
  };
  const uses = joinUses([...new Set(splitUses(data.uses).map((use) => sameAs(existing.uses, use)))]);

  const row = {
    name: data.name,
    slug,
    collectionId: await findOrCreateCollection(data.collection),
    finish: sameAs(existing.finishes, data.finish),
    size: sameAs(existing.sizes, data.size),
    thickness: sameAs(existing.thicknesses, data.thickness),
    uses,
    image: image!,
    published: formData.get("published") === "on",
  };

  if (current) {
    await db.update(products).set(row).where(eq(products.id, current.id));
    if (image !== current.image) await deleteUpload(current.image);
  } else {
    await db.insert(products).values(row);
  }
  await removeEmptyCollections();

  updateTag("products");
  redirect("/admin/products");
}

// "Calacatta Gold" -> "calacatta-gold", or "calacatta-gold-2" if that's taken.
async function uniqueSlug(name: string) {
  const base = toSlug(name) || "product";
  let slug = base;
  for (let n = 2; (await db.select({ id: products.id }).from(products).where(eq(products.slug, slug))).length; n++) {
    slug = `${base}-${n}`;
  }
  return slug;
}

export async function setProductPublished(formData: FormData) {
  await requireAdmin();
  const id = Number(formData.get("id"));
  await db.update(products).set({ published: formData.get("published") === "true" }).where(eq(products.id, id));
  updateTag("products");
}

export async function deleteProduct(formData: FormData) {
  await requireAdmin();
  const id = Number(formData.get("id"));
  const [product] = await db.select().from(products).where(eq(products.id, id));
  if (product) {
    await db.delete(products).where(eq(products.id, id));
    await deleteUpload(product.image);
    await removeEmptyCollections();
  }
  updateTag("products");
  redirect("/admin/products");
}
