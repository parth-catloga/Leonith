"use client";

import { useMemo, useState } from "react";
import SlabCard from "./SlabCard";
import type { Product as Slab } from "@/lib/types";

type GroupKey = "collection" | "size" | "thickness" | "finish";
type Selected = Record<GroupKey, string[]>;

// A slab can come in more than one finish ("Polished and matt"), so each finish is its own option.
const finishesOf = (slab: Slab) =>
  slab.finish.split(" and ").map((finish) => finish.charAt(0).toUpperCase() + finish.slice(1));

const valuesOf: Record<GroupKey, (slab: Slab) => string[]> = {
  collection: (slab) => [slab.look],
  size: (slab) => [slab.size],
  thickness: (slab) => [slab.thickness],
  finish: finishesOf,
};

const groups: { key: GroupKey; label: string }[] = [
  { key: "collection", label: "Collection" },
  { key: "size", label: "Size" },
  { key: "thickness", label: "Thickness" },
  { key: "finish", label: "Finish" },
];

// Every option in a group, in a sensible order: collections as ordered in the admin panel,
// thickness thinnest first, the rest A–Z.
const optionsFor = (key: GroupKey, slabs: Slab[], collectionOrder: string[]) => {
  const all = [...new Set(slabs.flatMap(valuesOf[key]))];
  if (key === "collection") {
    const rank = (name: string) => (collectionOrder.includes(name) ? collectionOrder.indexOf(name) : Infinity);
    return all.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  }
  return key === "thickness" ? all.sort((a, b) => parseFloat(a) - parseFloat(b)) : all.sort();
};

const empty: Selected = { collection: [], size: [], thickness: [], finish: [] };

// A slab matches when, for every group with something ticked, it has at least one ticked value.
// `skip` leaves one group out, which is how each option's count is worked out.
const matches = (slab: Slab, selected: Selected, skip?: GroupKey) =>
  groups.every(
    ({ key }) => key === skip || selected[key].length === 0 || valuesOf[key](slab).some((v) => selected[key].includes(v)),
  );

const label = "text-xs uppercase leading-[1.4] tracking-[0.14em]";

// Collection page: filters on the left (Collection, Size, Thickness, Finish), products on the right.
// On phones the filters sit behind a "Filters" button above the grid.
export default function CollectionBrowser({
  slabs,
  collectionOrder,
}: {
  slabs: Slab[];
  collectionOrder: string[];
}) {
  const [selected, setSelected] = useState<Selected>(empty);
  const [filtersOpen, setFiltersOpen] = useState(false);

  // Always A–Z by name.
  const results = useMemo(
    () => slabs.filter((slab) => matches(slab, selected)).sort((a, b) => a.name.localeCompare(b.name)),
    [selected, slabs],
  );

  const activeCount = groups.reduce((total, { key }) => total + selected[key].length, 0);

  const toggle = (key: GroupKey, value: string) =>
    setSelected((current) => ({
      ...current,
      [key]: current[key].includes(value) ? current[key].filter((v) => v !== value) : [...current[key], value],
    }));

  return (
    <div className="mt-14 grid gap-8 border-t border-black/15 pt-8 lg:grid-cols-12 lg:gap-x-6">
      {/* Phones and tablets: a button that shows or hides the filters. */}
      <button
        type="button"
        className={`${label} flex items-center justify-between border border-black/20 px-4 py-3 lg:hidden`}
        aria-expanded={filtersOpen}
        aria-controls="collection-filters"
        onClick={() => setFiltersOpen((open) => !open)}
      >
        <span>Filters{activeCount > 0 && ` (${activeCount})`}</span>
        <span aria-hidden="true">{filtersOpen ? "−" : "+"}</span>
      </button>

      <aside
        id="collection-filters"
        aria-label="Filters"
        className={`${filtersOpen ? "block" : "hidden"} lg:sticky lg:top-28 lg:col-span-3 lg:block lg:self-start`}
      >

        {groups.map(({ key, label: groupLabel }) => (
          <details key={key} open className="group/filter border-t border-black/15 py-4">
            <summary className={`${label} flex cursor-pointer list-none items-center justify-between [&::-webkit-details-marker]:hidden`}>
              {groupLabel}
              {selected[key].length > 0 && <span className="ml-2 mr-auto text-[#E20114]">{selected[key].length}</span>}
              <span aria-hidden="true" className="group-open/filter:hidden">+</span>
              <span aria-hidden="true" className="hidden group-open/filter:inline">−</span>
            </summary>
            <ul className="mt-4 flex flex-col gap-3">
              {optionsFor(key, slabs, collectionOrder).map((option) => {
                const checked = selected[key].includes(option);
                // How many products this option would show, given the other groups' choices.
                const count = slabs.filter(
                  (slab) => matches(slab, selected, key) && valuesOf[key](slab).includes(option),
                ).length;
                return (
                  <li key={option}>
                    <label
                      className={`flex cursor-pointer items-center gap-3 text-sm tracking-[-0.03em] ${
                        count === 0 && !checked ? "opacity-40" : ""
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggle(key, option)}
                        className="size-4 shrink-0 cursor-pointer appearance-none border border-black/40 bg-cream checked:border-black checked:bg-black"
                      />
                      <span className="flex-1">{option}</span>
                      <span className="text-xs text-black/50">{count}</span>
                    </label>
                  </li>
                );
              })}
            </ul>
          </details>
        ))}

        {/* Clears every ticked option; greyed out until something is ticked. */}
        <button
          type="button"
          disabled={activeCount === 0}
          onClick={() => setSelected(empty)}
          className={`${label} mt-2 w-full border border-black px-4 py-3 transition-colors duration-300 hover:bg-black hover:text-cream disabled:cursor-not-allowed disabled:border-black/20 disabled:text-black/30 disabled:hover:bg-transparent`}
        >
          Clear all filters{activeCount > 0 && ` (${activeCount})`}
        </button>
      </aside>

      <section aria-label="Products" className="lg:col-span-9">
        {results.length > 0 ? (
          <ul className="grid grid-cols-2 gap-x-4 gap-y-10 md:grid-cols-3 lg:grid-cols-4 lg:gap-x-5">
            {results.map((slab) => (
              <li key={slab.id} className="h-full">
                <SlabCard slab={slab} />
              </li>
            ))}
          </ul>
        ) : (
          <div className="flex flex-col items-start gap-4 border-t border-black/15 py-12">
            <p className="text-sm tracking-[-0.03em]">No products match these filters.</p>
            <button type="button" className={`${label} underline underline-offset-4`} onClick={() => setSelected(empty)}>
              Clear all filters
            </button>
          </div>
        )}
      </section>
    </div>
  );
}
