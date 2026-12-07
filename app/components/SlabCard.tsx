import Image from "next/image";
import Link from "next/link";
import type { Product as Slab } from "@/lib/types";

const name = "font-display uppercase leading-[1.05] tracking-[-0.02em]";
const size = "text-[10px] uppercase leading-[1.6] tracking-[0.12em]";

// Product card: the slab inset in a bordered tile with its name and size underneath, linking to
// its product page. The border darkens and an arrow slides in on hover. Two lines are kept for
// the name so every card is the same height and the sizes line up across a row.
export default function SlabCard({ slab }: { slab: Slab }) {
  return (
    <Link
      href={`/collection/${slab.id}`}
      className="group flex h-full flex-col border border-black/15 p-3 transition-colors duration-300 hover:border-black focus-visible:border-black"
    >
      <div className="relative aspect-[3/4] overflow-hidden bg-black/5">
        <Image
          src={slab.image}
          alt={`${slab.name} porcelain slab`}
          fill
          sizes="(min-width: 1024px) 18vw, (min-width: 768px) 32vw, 50vw"
          className="object-cover transition-transform duration-700 ease-out group-hover:scale-105"
        />
      </div>
      <div className="flex flex-1 items-end justify-between gap-3 px-1 pb-1 pt-4">
        <div>
          <h3 className={`${name} line-clamp-2 min-h-[2.1em] text-[1.05rem] lg:text-[1.15rem]`}>{slab.name}</h3>
          <p className={`${size} mt-1 text-black/60`}>{slab.size}</p>
        </div>
        <span
          aria-hidden="true"
          className="-translate-x-2 text-lg opacity-0 transition-all duration-300 group-hover:translate-x-0 group-hover:opacity-100"
        >
          →
        </span>
      </div>
    </Link>
  );
}
