import type { Metadata } from "next";
import { eq } from "drizzle-orm";
import { notFound } from "next/navigation";
import { requireAdmin } from "@/lib/auth";
import { productFormOptions } from "@/lib/adminQueries";
import { collections, db, products } from "@/lib/db";
import ConfirmButton from "../../../ConfirmButton";
import { PageHeader } from "../../../ui";
import { deleteProduct } from "../actions";
import ProductForm from "../ProductForm";

export const metadata: Metadata = { title: "Edit product" };

export default async function EditProductPage({ params }: PageProps<"/admin/products/[id]">) {
  await requireAdmin();
  const id = Number((await params).id);
  const [row] = Number.isInteger(id)
    ? await db
        .select({ product: products, collection: collections.name })
        .from(products)
        .innerJoin(collections, eq(products.collectionId, collections.id))
        .where(eq(products.id, id))
    : [];
  if (!row) notFound();
  const { product, collection } = row;

  return (
    <>
      <PageHeader
        title={product.name}
        back={{ href: "/admin/products", label: "Products" }}
        action={
          <form action={deleteProduct}>
            <input type="hidden" name="id" value={product.id} />
            <ConfirmButton message={`Delete "${product.name}"? Its photo is deleted too. This can't be undone.`}>Delete product</ConfirmButton>
          </form>
        }
      />
      <ProductForm
        options={await productFormOptions()}
        product={{
          id: product.id,
          name: product.name,
          collection,
          finish: product.finish,
          size: product.size,
          thickness: product.thickness,
          uses: product.uses,
          image: product.image,
          published: product.published,
        }}
      />
    </>
  );
}
