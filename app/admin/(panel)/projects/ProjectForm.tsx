"use client";

import Link from "next/link";
import { useActionState } from "react";
import { projectTypes } from "@/lib/projectTypes";
import GalleryInput from "../../components/GalleryInput";
import ParagraphsInput from "../../components/ParagraphsInput";
import PhotoInput from "../../components/PhotoInput";
import SubmitButton from "../../SubmitButton";
import { Field, FormMessage, inputClass, secondaryButtonClass } from "../../ui";
import { saveProject } from "./actions";

export type ProjectFormValues = {
  id?: number;
  name: string;
  type: string;
  text: string;
  location: string;
  year: string;
  applications: string;
  slab: string;
  brief: string[];
  coverImage?: string;
  gallery: string[];
  published: boolean;
};

export default function ProjectForm({ project }: { project?: ProjectFormValues }) {
  const [state, action] = useActionState(saveProject, {});
  const value = (key: keyof ProjectFormValues) => state.values?.[key] ?? String(project?.[key] ?? "");
  const error = (key: string) => state.fieldErrors?.[key]?.[0];

  const text = (key: keyof ProjectFormValues, label: string, placeholder?: string) => (
    <Field label={label} name={key} error={error(key)}>
      <input id={key} name={key} defaultValue={value(key)} placeholder={placeholder} aria-invalid={Boolean(error(key)) || undefined} className={inputClass} />
    </Field>
  );

  return (
    <form action={action} className="flex max-w-3xl flex-col gap-8">
      {project?.id && <input type="hidden" name="id" value={project.id} />}
      <FormMessage message={state.message} ok={state.ok} />

      <div className="grid gap-6 sm:grid-cols-2">
        <Field label="Name" name="name" error={error("name")}>
          <input id="name" name="name" defaultValue={value("name")} required aria-invalid={Boolean(error("name")) || undefined} className={inputClass} />
        </Field>
        <Field label="Type" name="type" error={error("type")}>
          <select id="type" name="type" defaultValue={value("type") || projectTypes[0]} className={inputClass}>
            {projectTypes.map((type) => (
              <option key={type}>{type}</option>
            ))}
          </select>
        </Field>
        {text("location", "Location", "e.g. Ahmedabad, Gujarat")}
        {text("year", "Year completed", "e.g. 2024")}
        {text("applications", "Used for", "e.g. Kitchen countertops, flooring")}
      </div>
      {text("slab", "Slab", "e.g. Calacatta, polished, 1600 × 3200 mm")}

      <Field label="Summary" name="text" error={error("text")} hint="One line, shown in project lists and search results.">
        <textarea id="text" name="text" rows={2} defaultValue={value("text")} maxLength={300} aria-invalid={Boolean(error("text")) || undefined} className={`${inputClass} resize-y`} />
      </Field>

      <Field label="Brief" name="brief" error={error("brief")} hint="The story on the project page, one box per paragraph.">
        <ParagraphsInput name="brief" initial={project?.brief ?? []} invalid={Boolean(error("brief"))} />
      </Field>

      <Field label="Cover photo" name="coverImage" error={error("coverImage")}>
        <PhotoInput name="coverImage" current={project?.coverImage} invalid={Boolean(error("coverImage"))} required={!project} />
      </Field>

      <Field label="Gallery" name="gallery" error={error("gallery")}>
        <GalleryInput current={project?.gallery ?? []} invalid={Boolean(error("gallery"))} />
      </Field>

      <label className="flex items-center gap-3 text-sm">
        <input
          type="checkbox"
          name="published"
          defaultChecked={state.values ? state.values.published === "on" : (project?.published ?? true)}
          className="size-4 accent-black"
        />
        Show on the website
      </label>

      <div className="flex flex-wrap gap-3 border-t border-black/15 pt-6">
        <SubmitButton pending="Saving… (uploading photos)">{project ? "Save changes" : "Add project"}</SubmitButton>
        <Link href="/admin/projects" className={secondaryButtonClass}>
          Cancel
        </Link>
      </div>
    </form>
  );
}
