"use client";

import { useEffect } from "react";
import PillLink from "../PillLink";
import { sizeByKey, tileImage, type Size, type Tile } from "./tiles";

export const enquiryHref = (tile: Tile, size: Size) =>
  `/contact?tile=${encodeURIComponent(`${tile.name} (${size.label})`)}`;

// The card a tile opens: a large view of the face and its specs.
export default function TileDetail({
  tile,
  onClose,
}: {
  tile: Tile | null;
  onClose: () => void;
}) {
  useEffect(() => {
    if (!tile) return;
    const handleKey = (event: KeyboardEvent) =>
      event.key === "Escape" && onClose();
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [tile, onClose]);

  if (!tile) return null;
  const size = sizeByKey[tile.size];
  // The range sheet's columns; blank ones are left out.
  const specs = [
    ["Size", size.label],
    ["Thickness", size.thickness],
    ["Finish", tile.finish],
    ["Body", tile.body],
    ["Application", tile.uses],
  ].filter(([, value]) => value);
  const [r, g, b] = tile.variant?.tint ?? [1, 1, 1];

  // The slab's own proportions, so the photo stands upright as the tile does.
  const [w, h] = tile.imageSize ?? [size.width, size.height];

  return (
    <div
      className="fixed inset-0 z-[70] bg-black/30 font-label"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={tile.name}
    >
      {/* A sheet on the right: the upright photo on its left, the details beside it. */}
      <div
        className="absolute inset-x-3 bottom-3 flex max-h-[88svh] gap-4 overflow-auto rounded-2xl bg-cream p-3 text-black shadow-[0_20px_60px_rgba(0,0,0,0.35)] sm:inset-x-auto sm:right-4 sm:top-4 sm:bottom-4 sm:max-h-none sm:w-[min(40rem,calc(100vw-2rem))] sm:gap-5 sm:p-4"
        onClick={(event) => event.stopPropagation()}
        data-lenis-prevent
      >
        <div className="flex w-[38%] shrink-0 items-center justify-center rounded-xl bg-[#e9e4dc] p-3 sm:w-[42%] sm:p-4">
          {tile.image ? (
            // The real slab, whole and upright.
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={tile.image}
              alt={tile.name}
              className="max-h-full w-auto max-w-full rounded-[4px] object-contain shadow-[0_8px_24px_rgba(0,0,0,0.18)]"
              style={{ aspectRatio: `${w} / ${h}` }}
            />
          ) : (
            <div
              className="max-h-full w-full rounded-[4px] bg-cover shadow-[0_8px_24px_rgba(0,0,0,0.18)]"
              style={{
                aspectRatio: `${w} / ${h}`,
                backgroundImage: `url(${tileImage(tile)})`,
                backgroundPosition: `${Math.round((tile.variant?.offset ?? 0.5) * 100)}% 50%`,
                transform: tile.variant?.flip ? "scaleX(-1)" : undefined,
                // Matches the tone the placeholder has on its display.
                backgroundColor: `rgb(${r * 255} ${g * 255} ${b * 255})`,
                backgroundBlendMode: "multiply",
              }}
            />
          )}
        </div>
        <div className="flex min-w-0 flex-1 flex-col gap-4 py-1 sm:gap-5 sm:py-2">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-[11px] uppercase tracking-[0.14em] text-black/50">
                {size.comingSoon ? "Coming soon" : size.displayName}
              </p>
              <h2 className="mt-1.5 font-display text-3xl leading-none sm:text-4xl">{tile.name}</h2>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-black/5 text-lg hover:bg-black/10"
              aria-label="Close"
            >
              ×
            </button>
          </div>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            {specs.map(([label, value]) => (
              <div key={label} className={`rounded-xl bg-[#ebe5da] px-3 py-2.5 ${label === "Size" || label === "Thickness" ? "" : "col-span-2"}`}>
                <dt className="text-[10px] uppercase tracking-[0.14em] text-black/50">{label}</dt>
                <dd className="mt-0.5 leading-snug">{value}</dd>
              </div>
            ))}
          </dl>
          {!tile.image && <p className="text-xs text-black/50">Photo coming soon. The image shown is a placeholder.</p>}
          <div className="mt-auto">
            <PillLink href={enquiryHref(tile, size)}>
              {size.comingSoon ? "Get notified" : "Enquire now"}
            </PillLink>
          </div>
        </div>
      </div>
    </div>
  );
}
