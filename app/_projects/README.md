# Projects pages (hidden for now)

Taken off the site until there is real project data. Next.js ignores folders that start with
`_`, so nothing in here is public. The design is unchanged:

- `page.tsx`: the `/projects` list
- `[slug]/page.tsx`: each project's own page
- `../components/ProjectsSection.tsx`: the "Our projects" section from the bottom of `/about`

The admin panel's Projects screen and the database table are still in place.

## Bringing it back

1. In `/admin/projects`, delete or hide the dummy projects and add the real ones.
2. Rename this folder from `app/_projects` to `app/projects` and delete this file.
3. In `tsconfig.json`, remove `"app/_projects"` from `exclude`.
4. In `app/components/navLinks.ts`, add this after Applications:

   ```ts
   { href: "/projects", label: "Projects" },
   ```

5. In `app/about/page.tsx`, add the imports:

   ```tsx
   import { Suspense } from "react";
   import ProjectsSection from "../components/ProjectsSection";
   import { getProjects } from "@/lib/data";
   ```

   this right after the Technology `</section>`:

   ```tsx
   <Suspense fallback={null}>
     <Projects />
   </Suspense>
   ```

   and this at the end of the file:

   ```tsx
   async function Projects() {
     return <ProjectsSection projects={await getProjects()} />;
   }
   ```
6. In the main `README.md`, put the Projects row's pages back: `/projects`, `/projects/<name>`, first four on `/about`.
