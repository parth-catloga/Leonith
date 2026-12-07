import type { Metadata } from "next";
import { requireAdmin } from "@/lib/auth";
import { productFormOptions } from "@/lib/adminQueries";
import { PageHeader } from "../../../ui";
import ProductForm from "../ProductForm";

export const metadata: Metadata = { title: "Add product" };

export default async function NewProductPage() {
  await requireAdmin();
  return (
    <>
      <PageHeader title="Add product" back={{ href: "/admin/products", label: "Products" }} />
      <ProductForm options={await productFormOptions()} />
    </>
  );
}
