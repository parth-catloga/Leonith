// Shapes the public pages work with. Safe to import from client components.

export type Product = {
  // The URL slug, e.g. "calacatta-borghini" (kept as `id` so the collection code reads as before).
  id: string;
  name: string;
  // The collection's name, e.g. "Marble".
  look: string;
  finish: string;
  size: string;
  thickness: string;
  uses: string;
  image: string;
};

export type { Project } from "../app/components/projects";
