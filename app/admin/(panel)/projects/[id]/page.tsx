import type { Metadata } from "next";
import { eq } from "drizzle-orm";
import { notFound } from "next/navigation";
import { requireAdmin } from "@/lib/auth";
import { db, projects } from "@/lib/db";
import ConfirmButton from "../../../ConfirmButton";
import { PageHeader } from "../../../ui";
import { deleteProject } from "../actions";
import ProjectForm from "../ProjectForm";

export const metadata: Metadata = { title: "Edit project" };

export default async function EditProjectPage({ params }: PageProps<"/admin/projects/[id]">) {
  await requireAdmin();
  const id = Number((await params).id);
  const [project] = Number.isInteger(id) ? await db.select().from(projects).where(eq(projects.id, id)) : [];
  if (!project) notFound();

  return (
    <>
      <PageHeader
        title={project.name}
        back={{ href: "/admin/projects", label: "Projects" }}
        action={
          <form action={deleteProject}>
            <input type="hidden" name="id" value={project.id} />
            <ConfirmButton message={`Delete "${project.name}"? Its photos are deleted too. This can't be undone.`}>Delete project</ConfirmButton>
          </form>
        }
      />
      <ProjectForm
        project={{
          id: project.id,
          name: project.name,
          type: project.type,
          text: project.text,
          location: project.location,
          year: project.year,
          applications: project.applications,
          slab: project.slab,
          brief: project.brief,
          coverImage: project.coverImage,
          gallery: project.gallery,
          published: project.published,
        }}
      />
    </>
  );
}
