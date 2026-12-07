import "server-only";
import { randomBytes } from "node:crypto";
import { mkdir, unlink, writeFile } from "node:fs/promises";
import path from "node:path";

// Uploaded photos live in UPLOAD_DIR, a folder outside the app so redeploys never wipe them,
// and are served by app/uploads/[...path]/route.ts at /uploads/<folder>/<file>.

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export type UploadFolder = "products" | "projects";

export const uploadRoot = () => {
  const dir = process.env.UPLOAD_DIR;
  if (!dir) throw new Error("UPLOAD_DIR must be set to a folder for uploaded photos.");
  return path.resolve(dir);
};

// Checks the file's first bytes, not just its name, so only real images get stored.
function imageExtension(bytes: Uint8Array) {
  if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return "jpg";
  if (bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47) return "png";
  const ascii = (from: number, to: number) => String.fromCharCode(...bytes.slice(from, to));
  if (ascii(0, 4) === "RIFF" && ascii(8, 12) === "WEBP") return "webp";
  return null;
}

export const isFile = (value: FormDataEntryValue | null): value is File =>
  typeof value === "object" && value !== null && "arrayBuffer" in value && value.size > 0;

export class UploadError extends Error {}

export async function saveUpload(file: File, folder: UploadFolder) {
  if (file.size > MAX_UPLOAD_BYTES) throw new UploadError(`"${file.name}" is over 10 MB.`);
  const bytes = new Uint8Array(await file.arrayBuffer());
  const extension = imageExtension(bytes);
  if (!extension) throw new UploadError(`"${file.name}" isn't a JPG, PNG or WebP image.`);

  const name = `${Date.now().toString(36)}-${randomBytes(6).toString("hex")}.${extension}`;
  const dir = path.join(uploadRoot(), folder);
  await mkdir(dir, { recursive: true });
  await writeFile(path.join(dir, name), bytes);
  return `/uploads/${folder}/${name}`;
}

// Removes a photo this panel uploaded. Paths outside /uploads (e.g. the original files in
// /public) are left alone.
export async function deleteUpload(publicPath: string | null | undefined) {
  if (!publicPath?.startsWith("/uploads/")) return;
  const root = uploadRoot();
  const file = path.resolve(root, publicPath.slice("/uploads/".length));
  if (!file.startsWith(root + path.sep)) return;
  await unlink(file).catch(() => {});
}
