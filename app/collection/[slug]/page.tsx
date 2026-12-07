import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import CtaButton from "@/components/ui/cta-button";
import SiteNavbar from "../../components/SiteNavbar";
import Breadcrumbs from "../../components/Breadcrumbs";
import SlabCard from "../../components/SlabCard";
import { ContactFooter } from "../../components/HomeSections";
import { getProduct, getProducts } from "@/lib/data";
import type { Product as Slab } from "@/lib/types";
import { whatsappLink } from "../../components/contactDetails";

const label = "text-xs uppercase leading-[1.4] tracking-[0.14em]";

// Each slab is prerendered; ones added later in the admin panel render on first visit.
// Any slug not in the database hits notFound() below. Cache Components needs at least one
// param, so with no published slabs a placeholder (a 404) keeps the build from failing.
export async function generateStaticParams() {
  const params = (await getProducts()).map(({ id }) => ({ slug: id }));
  return params.length > 0 ? params : [{ slug: "_none" }];
}

// A one-line summary built from the slab's specs (until written product copy arrives).
const summaryOf = (slab: Slab) =>
  `A ${slab.look.toLowerCase()}-look porcelain slab in a ${slab.finish.toLowerCase()} finish, made in a ${slab.size} format at ${slab.thickness} thick.`;

export async function generateMetadata({ params }: PageProps<"/collection/[slug]">): Promise<Metadata> {
  const slab = await getProduct((await params).slug);
  return slab ? { title: `${slab.name} | Leonith`, description: summaryOf(slab) } : {};
}

type Params = PageProps<"/collection/[slug]">["params"];

// Same shell as the other pages: the navbar and footer render straight away, and only the
// slab-specific content waits on params inside its own Suspense boundary.
export default function ProductPage({ params }: PageProps<"/collection/[slug]">) {
  return (
    <>
      <SiteNavbar />
      <Suspense fallback={<main className="min-h-svh bg-cream" />}>
        <ProductContent params={params} />
      </Suspense>
      <ContactFooter />
    </>
  );
}

async function ProductContent({ params }: { params: Params }) {
  const { slug } = await params;
  const slabs = await getProducts();
  const slab = slabs.find((item) => item.id === slug);
  if (!slab) notFound();

  const specs = [
    { term: "Collection", value: slab.look },
    { term: "Finish", value: slab.finish },
    { term: "Size", value: slab.size },
    { term: "Thickness", value: slab.thickness },
    { term: "Best for", value: slab.uses },
  ];

  // Others from the same collection first, then the rest, four in all.
  const related = [
    ...slabs.filter((other) => other.id !== slab.id && other.look === slab.look),
    ...slabs.filter((other) => other.id !== slab.id && other.look !== slab.look),
  ].slice(0, 4);

  return (
    <main className="bg-cream px-4 pb-24 pt-32 font-label text-black lg:px-14 lg:pb-40 lg:pt-40">
      <Breadcrumbs
        items={[{ label: "Home", href: "/" }, { label: "Collection", href: "/collection" }, { label: slab.name }]}
      />
      {/* Same header as the collection page. */}
      <h1 className="font-display text-[2.5rem] uppercase leading-[0.9] tracking-[-0.02em] lg:text-[4rem]">
        {slab.name}
      </h1>

      {/* Photo on the left (stays in view on desktop), details on the right. */}
      <div className="mt-14 grid gap-10 border-t border-black/15 pt-8 lg:grid-cols-12 lg:gap-x-6">
        <div className="lg:sticky lg:top-28 lg:col-span-7 lg:self-start">
          <div className="relative aspect-[4/5] overflow-hidden bg-black/5">
            <Image
              src={slab.image}
              alt={`${slab.name} porcelain slab`}
              fill
              priority
              sizes="(min-width: 1024px) 55vw, 100vw"
              className="object-cover"
            />
          </div>
        </div>

        <section aria-label="Product details" className="flex flex-col gap-10 lg:col-span-5 lg:pl-8">
          <div className="flex flex-col gap-4">
            <span className={`${label} text-[#E20114]`}>{slab.look} collection</span>
            <h2 className="font-display text-[clamp(1.75rem,2.8vw,2.75rem)] uppercase leading-[1.05] tracking-[-0.02em]">
              {slab.name}
            </h2>
          </div>

          <dl className="border-t border-black/15">
            {specs.map(({ term, value }) => (
              <div key={term} className="grid grid-cols-[8rem_1fr] gap-4 border-b border-black/15 py-4">
                <dt className={`${label} text-black/50`}>{term}</dt>
                <dd className="text-sm tracking-[-0.03em]">{value}</dd>
              </div>
            ))}
          </dl>

          <div className="flex flex-wrap items-center gap-6">
            <CtaButton
              href={whatsappLink(`Hi Leonith, I'd like to know more about ${slab.name} (${slab.size}, ${slab.thickness}).`)}
              target="_blank"
              rel="noopener noreferrer"
            >
              Enquire now
            </CtaButton>
            <Link href="/collection" className={`${label} underline underline-offset-4 hover:text-black/60`}>
              Back to collection
            </Link>
          </div>
        </section>
      </div>

      {/* More slabs, same cards as the collection page. */}
      <section aria-labelledby="related-heading" className="mt-24 border-t border-black/15 pt-8 lg:mt-40">
        <h2 id="related-heading" className={`${label} mb-8`}>
          You may also like
        </h2>
        <ul className="grid grid-cols-2 gap-x-4 gap-y-10 md:grid-cols-4 lg:gap-x-5">
          {related.map((other) => (
            <li key={other.id} className="h-full">
              <SlabCard slab={other} />
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
