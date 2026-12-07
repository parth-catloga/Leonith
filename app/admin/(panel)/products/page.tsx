import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { asc, eq } from "drizzle-orm";
import { requireAdmin } from "@/lib/auth";
import { collections, db, products } from "@/lib/db";
import PublishSwitch from "../../components/PublishSwitch";
import RowActions from "../../components/RowActions";
import { buttonClass, EmptyState, labelClass, PageHeader } from "../../ui";
import { deleteProduct, setProductPublished } from "./actions";

export const metadata: Metadata = { title: "Products" };

export default async function ProductsPage() {
  await requireAdmin();
  const rows = await db
    .select({
      id: products.id,
      slug: products.slug,
      name: products.name,
      image: products.image,
      size: products.size,
      published: products.published,
      collection: collections.name,
    })
    .from(products)
    .innerJoin(collections, eq(products.collectionId, collections.id))
    .orderBy(asc(products.name));

  return (
    <>
      <PageHeader
        title="Products"
        action={
          <Link href="/admin/products/new" className={buttonClass}>
            + Add product
          </Link>
        }
      />
      {rows.length === 0 ? (
        <EmptyState>No products yet. Add the first one.</EmptyState>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] border-collapse text-sm">
            <thead>
              <tr className={`${labelClass} border-b border-black/15 text-left text-black/50`}>
                <th className="py-3 pr-4 font-normal">Product</th>
                <th className="py-3 pr-4 font-normal">Collection</th>
                <th className="py-3 pr-4 font-normal">Size</th>
                <th className="py-3 pr-4 font-normal">On website</th>
                <th className="py-3 font-normal">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((product) => (
                <tr key={product.id} className="border-b border-black/10">
                  <td className="py-3 pr-4">
                    <div className="flex items-center gap-3">
                      <span className="relative block h-14 w-11 shrink-0 overflow-hidden rounded-md bg-black/5">
                        <Image src={product.image} alt="" fill sizes="44px" className="object-cover" />
                      </span>
                      <span className="font-medium">{product.name}</span>
                    </div>
                  </td>
                  <td className="py-3 pr-4">{product.collection}</td>
                  <td className="py-3 pr-4 text-black/70">{product.size}</td>
                  <td className="py-3 pr-4">
                    <PublishSwitch action={setProductPublished} id={product.id} published={product.published} name={product.name} />
                  </td>
                  <td className="py-3">
                    <RowActions
                      viewHref={`/collection/${product.slug}`}
                      editHref={`/admin/products/${product.id}`}
                      deleteAction={deleteProduct}
                      id={product.id}
                      confirmMessage={`Delete "${product.name}"? Its photo is deleted too. This can't be undone.`}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
