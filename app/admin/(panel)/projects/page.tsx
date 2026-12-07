import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { asc } from "drizzle-orm";
import { requireAdmin } from "@/lib/auth";
import { db, projects } from "@/lib/db";
import PublishSwitch from "../../components/PublishSwitch";
import RowActions from "../../components/RowActions";
import { buttonClass, EmptyState, labelClass, PageHeader } from "../../ui";
import { deleteProject, moveProject, setProjectPublished } from "./actions";

export const metadata: Metadata = { title: "Projects" };

const smallButton = `${labelClass} rounded-md bg-black/[0.05] px-2 py-1 hover:bg-black/10 disabled:opacity-30`;

export default async function ProjectsAdminPage() {
  await requireAdmin();
  const rows = await db.select().from(projects).orderBy(asc(projects.sortOrder), asc(projects.id));

  return (
    <>
      <PageHeader
        title="Projects"
        action={
          <Link href="/admin/projects/new" className={buttonClass}>
            + Add project
          </Link>
        }
      />
      <p className="mb-6 max-w-2xl text-sm text-black/60">
        The order here is the order on the website. The first four shown projects are featured on the About page.
      </p>
      {rows.length === 0 ? (
        <EmptyState>No projects yet. Add the first one.</EmptyState>
      ) : (
        <ul className="border-t border-black/15">
          {rows.map((project, index) => (
            <li key={project.id} className="flex flex-wrap items-center gap-4 border-b border-black/10 py-3">
              <form action={moveProject} className="flex gap-1">
                <input type="hidden" name="id" value={project.id} />
                <button type="submit" name="direction" value="up" disabled={index === 0} className={smallButton} aria-label={`Move ${project.name} up`}>
                  ↑
                </button>
                <button type="submit" name="direction" value="down" disabled={index === rows.length - 1} className={smallButton} aria-label={`Move ${project.name} down`}>
                  ↓
                </button>
              </form>
              <div className="flex min-w-0 flex-1 items-center gap-3">
                <span className="relative block h-12 w-16 shrink-0 overflow-hidden rounded-md bg-black/5">
                  <Image src={project.coverImage} alt="" fill sizes="64px" className="object-cover" />
                </span>
                <span className="min-w-0">
                  <span className="block truncate font-medium">{project.name}</span>
                  <span className="block text-xs text-black/50">
                    {project.type}
                    {project.location && ` · ${project.location}`} · {project.gallery.length} gallery photos
                  </span>
                </span>
              </div>
              <PublishSwitch action={setProjectPublished} id={project.id} published={project.published} name={project.name} />
              <RowActions
                viewHref={`/projects/${project.slug}`}
                editHref={`/admin/projects/${project.id}`}
                deleteAction={deleteProject}
                id={project.id}
                confirmMessage={`Delete "${project.name}"? Its photos are deleted too. This can't be undone.`}
              />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
