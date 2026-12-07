import type { Metadata } from "next";
import { requireAdmin } from "@/lib/auth";
import { PageHeader } from "../../../ui";
import ProjectForm from "../ProjectForm";

export const metadata: Metadata = { title: "Add project" };

export default async function NewProjectPage() {
  await requireAdmin();
  return (
    <>
      <PageHeader title="Add project" back={{ href: "/admin/projects", label: "Projects" }} />
      <ProjectForm />
    </>
  );
}
