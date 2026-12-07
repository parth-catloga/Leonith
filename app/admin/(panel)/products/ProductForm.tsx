"use client";

import Link from "next/link";
import { useActionState } from "react";
import type { ProductFormOptions } from "@/lib/adminQueries";
import CreatableMultiSelect from "../../components/CreatableMultiSelect";
import CreatableSelect from "../../components/CreatableSelect";
import PhotoInput from "../../components/PhotoInput";
import SubmitButton from "../../SubmitButton";
import { Field, FormMessage, inputClass, secondaryButtonClass } from "../../ui";
import { saveProduct } from "./actions";

export type ProductFormValues = {
  id?: number;
  name: string;
  collection: string;
  finish: string;
  size: string;
  thickness: string;
  uses: string;
  image?: string;
  published: boolean;
};

export default function ProductForm({ product, options }: { product?: ProductFormValues; options: ProductFormOptions }) {
  const [state, action] = useActionState(saveProduct, {});
  const value = (key: keyof ProductFormValues) => state.values?.[key] ?? String(product?.[key] ?? "");
  const error = (key: string) => state.fieldErrors?.[key]?.[0];

  // A dropdown of values already used on products, which also accepts a new one.
  const select = (key: keyof ProductFormValues, label: string, choices: string[], noun: string) => (
    <Field label={label} name={key} error={error(key)}>
      <CreatableSelect name={key} options={choices} defaultValue={value(key)} invalid={Boolean(error(key))} noun={noun} />
    </Field>
  );

  return (
    <form action={action} className="flex max-w-3xl flex-col gap-8">
      {product?.id && <input type="hidden" name="id" value={product.id} />}
      <FormMessage message={state.message} ok={state.ok} />

      <div className="grid gap-6 sm:grid-cols-2">
        <Field label="Name" name="name" error={error("name")}>
          <input id="name" name="name" defaultValue={value("name")} required aria-invalid={Boolean(error("name")) || undefined} className={inputClass} />
        </Field>
        {select("collection", "Collection", options.collections, "collection")}
        {select("finish", "Finish", options.finishes, "finish")}
        {select("size", "Size", options.sizes, "size")}
        {select("thickness", "Thickness", options.thicknesses, "thickness")}
      </div>
      <Field label="Best for" name="uses" error={error("uses")}>
        <CreatableMultiSelect name="uses" options={options.uses} defaultValue={value("uses")} noun="use" />
      </Field>

      <Field label="Photo" name="image" error={error("image")}>
        <PhotoInput name="image" current={product?.image} invalid={Boolean(error("image"))} required={!product} />
      </Field>

      <label className="flex items-center gap-3 text-sm">
        <input
          type="checkbox"
          name="published"
          defaultChecked={state.values ? state.values.published === "on" : (product?.published ?? true)}
          className="size-4 accent-black"
        />
        Show on the website
      </label>

      <div className="flex flex-wrap gap-3 border-t border-black/15 pt-6">
        <SubmitButton>{product ? "Save changes" : "Add product"}</SubmitButton>
        <Link href="/admin/products" className={secondaryButtonClass}>
          Cancel
        </Link>
      </div>
    </form>
  );
}
