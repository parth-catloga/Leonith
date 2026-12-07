"use server";

import { asc, eq, max } from "drizzle-orm";
import { updateTag } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { requireAdmin } from "@/lib/auth";
import { db, projects, projectTypes } from "@/lib/db";
import { toSlug } from "@/lib/slug";
import { deleteUpload, isFile, saveUpload, UploadError } from "@/lib/uploads";
import { textValues, type FormState } from "../../formState";

const MAX_GALLERY = 12;

const projectSchema = z.object({
  name: z.string().trim().min(1, "Name is required.").max(120),
  type: z.enum(projectTypes, { error: "Pick a type." }),
  text: z.string().trim().min(1, "A one-line summary is required.").max(300, "Keep the summary under 300 characters."),
  location: z.string().trim().max(120).default(""),
  year: z.string().trim().max(10).default(""),
  applications: z.string().trim().max(255).default(""),
  slab: z.string().trim().max(255).default(""),
});

export async function saveProject(_state: FormState, formData: FormData): Promise<FormState> {
  await requireAdmin();
  const values = textValues(formData);
  const id = Number(formData.get("id")) || null;

  const parsed = projectSchema.safeParse(values);
  if (!parsed.success) {
    return { message: "Check the highlighted fields.", fieldErrors: z.flattenError(parsed.error).fieldErrors, values };
  }
  const data = parsed.data;

  const [current] = id ? await db.select().from(projects).where(eq(projects.id, id)) : [];
  if (id && !current) return { message: "This project no longer exists.", values };

  // The page address (/projects/<slug>) is made from the name when the project is added and
  // then kept, so renaming a project never breaks links people have shared.
  const slug = current?.slug ?? (await uniqueSlug(data.name));

  const brief = formData
    .getAll("brief")
    .map((paragraph) => String(paragraph).trim())
    .filter(Boolean);
  if (brief.length === 0) return { fieldErrors: { brief: ["Write at least one paragraph."] }, values };

  // Gallery: the photos kept (in their new order), then any new uploads.
  const kept = formData
    .getAll("gallery")
    .map(String)
    .filter((path) => current?.gallery.includes(path));
  const newFiles = formData.getAll("galleryNew").filter(isFile);
  if (kept.length + newFiles.length > MAX_GALLERY) {
    return { fieldErrors: { gallery: [`Up to ${MAX_GALLERY} gallery photos.`] }, values };
  }

  const cover = formData.get("coverImage");
  if (!current && !isFile(cover)) return { fieldErrors: { coverImage: ["Add a cover photo."] }, values };

  // Save the uploads; if one fails, remove the ones already written.
  const written: string[] = [];
  let coverImage = current?.coverImage;
  try {
    if (isFile(cover)) written.push((coverImage = await saveUpload(cover, "projects")));
    for (const file of newFiles) written.push(await saveUpload(file, "projects"));
  } catch (error) {
    await Promise.all(written.map(deleteUpload));
    if (error instanceof UploadError) {
      return { fieldErrors: { [isFile(cover) && written.length === 0 ? "coverImage" : "gallery"]: [error.message] }, values };
    }
    throw error;
  }
  const gallery = [...kept, ...written.slice(isFile(cover) ? 1 : 0)];

  const row = { ...data, slug, brief, coverImage: coverImage!, gallery, published: formData.get("published") === "on" };

  if (current) {
    await db.update(projects).set(row).where(eq(projects.id, current.id));
    // Remove photos that were replaced or taken out of the gallery.
    const stillUsed = new Set([row.coverImage, ...gallery]);
    await Promise.all([current.coverImage, ...current.gallery].filter((path) => !stillUsed.has(path)).map(deleteUpload));
  } else {
    const [{ value: lastOrder }] = await db.select({ value: max(projects.sortOrder) }).from(projects);
    await db.insert(projects).values({ ...row, sortOrder: (lastOrder ?? -1) + 1 });
  }

  updateTag("projects");
  redirect("/admin/projects");
}

// "Riverside Villa" -> "riverside-villa", or "riverside-villa-2" if that's taken.
async function uniqueSlug(name: string) {
  const base = toSlug(name) || "project";
  let slug = base;
  for (let n = 2; (await db.select({ id: projects.id }).from(projects).where(eq(projects.slug, slug))).length; n++) {
    slug = `${base}-${n}`;
  }
  return slug;
}

export async function setProjectPublished(formData: FormData) {
  await requireAdmin();
  await db
    .update(projects)
    .set({ published: formData.get("published") === "true" })
    .where(eq(projects.id, Number(formData.get("id"))));
  updateTag("projects");
}

// One place up or down. The first four are featured on the about page.
export async function moveProject(formData: FormData) {
  await requireAdmin();
  const id = Number(formData.get("id"));
  const direction = formData.get("direction") === "up" ? -1 : 1;
  const ordered = await db.select({ id: projects.id }).from(projects).orderBy(asc(projects.sortOrder), asc(projects.id));
  const from = ordered.findIndex((row) => row.id === id);
  const to = from + direction;
  if (from < 0 || to < 0 || to >= ordered.length) return;
  [ordered[from], ordered[to]] = [ordered[to], ordered[from]];
  await Promise.all(ordered.map((row, index) => db.update(projects).set({ sortOrder: index }).where(eq(projects.id, row.id))));
  updateTag("projects");
}

export async function deleteProject(formData: FormData) {
  await requireAdmin();
  const id = Number(formData.get("id"));
  const [project] = await db.select().from(projects).where(eq(projects.id, id));
  if (project) {
    await db.delete(projects).where(eq(projects.id, id));
    await Promise.all([project.coverImage, ...project.gallery].map(deleteUpload));
  }
  updateTag("projects");
  redirect("/admin/projects");
}
