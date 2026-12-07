import type { Metadata } from "next";
import SiteNavbar from "../components/SiteNavbar";
import Breadcrumbs from "../components/Breadcrumbs";
import CollectionBrowser from "../components/CollectionBrowser";
import { ContactFooter } from "../components/HomeSections";
import { getCollectionNames, getProducts } from "@/lib/data";

export const metadata: Metadata = {
  title: "Collection | Leonith",
  description: "Browse Leonith large-format porcelain slabs by collection, size, thickness and finish.",
};

// Same header as the other pages, then the filterable product grid.
// Products and collections come from the database (managed in the admin panel).
export default async function CollectionPage() {
  const [products, collectionOrder] = await Promise.all([getProducts(), getCollectionNames()]);
  return (
    <>
      <SiteNavbar />
      <main className="bg-cream px-4 pb-24 pt-32 font-label text-black lg:px-14 lg:pb-40 lg:pt-40">
        <Breadcrumbs items={[{ label: "Home", href: "/" }, { label: "Collection" }]} />
        <h1 className="font-display text-[2.5rem] uppercase leading-[0.9] tracking-[-0.02em] lg:text-[4rem]">
          Collection
        </h1>
        <CollectionBrowser slabs={products} collectionOrder={collectionOrder} />
      </main>
      <ContactFooter />
    </>
  );
}
