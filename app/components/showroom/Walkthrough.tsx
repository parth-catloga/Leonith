"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Joystick from "./Joystick";
import TileDetail, { enquiryHref } from "./TileDetail";
import { sizeByKey, tileImage, tilesBySize, type Tile } from "./tiles";
import type { Manifest, Selection, WalkApi } from "./walk";

// A walk-through of the showroom interior: walk with W A S D, the arrow keys
// or the stick, drag to look, click a tile to see it.
// `onReady` fires once it can be shown, or has failed and can say so.
export default function Walkthrough({ active, onExit, onReady }: { active: boolean; onExit: () => void; onReady: () => void }) {
  const hostRef = useRef<HTMLDivElement>(null);
  const apiRef = useRef<WalkApi | null>(null);
  const [progress, setProgress] = useState(0);
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [failed, setFailed] = useState(false);
  const [selection, setSelection] = useState<Selection>(null);
  const [openTile, setOpenTile] = useState<Tile | null>(null);
  const [helpOpen, setHelpOpen] = useState(true);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    let cancelled = false;
    let api: WalkApi | undefined;
    import("./walk")
      .then(({ createWalk }) =>
        createWalk(host, {
          onProgress: setProgress,
          onZone: () => {},
          onSelect: setSelection,
          onOpen: setOpenTile,
          onPose: () => {},
        }),
      )
      .then((created) => {
        if (cancelled) {
          created.dispose();
          return;
        }
        api = created;
        apiRef.current = created;
        setManifest(created.manifest);
      })
      .catch((error) => {
        console.error(error);
        setFailed(true);
      });
    return () => {
      cancelled = true;
      api?.dispose();
      apiRef.current = null;
    };
  }, []);

  // Outside, the room stops drawing and the keys go back to the page. Coming in
  // always starts just inside the doors, where the walk-in video ends.
  useEffect(() => {
    if (active) apiRef.current?.enter();
    apiRef.current?.setActive(active);
  }, [active, manifest]);

  useEffect(() => {
    if (manifest || failed) onReady();
  }, [manifest, failed, onReady]);

  const closeTile = useCallback(() => setOpenTile(null), []);
  const onMove = useCallback((x: number, y: number) => apiRef.current?.setMove(x, y), []);

  const ready = manifest !== null;
  // The card shows only once a design is picked: nothing pops up just for
  // walking past a display.
  const size = selection ? sizeByKey[selection.size] : null;
  const tile = selection ? selection.tile : null;

  return (
    <div className="absolute inset-0 bg-[#141312]">
      <div ref={hostRef} data-lenis-prevent className="absolute inset-0 touch-none" aria-label="3D showroom" />

      {ready && active && helpOpen && !selection && (
        <div className="absolute left-4 right-4 top-[15rem] flex max-w-xs flex-col gap-2 bg-cream/90 p-5 text-[11px] uppercase tracking-[0.12em] text-black/70 shadow-[0_10px_40px_rgba(0,0,0,0.25)] backdrop-blur sm:right-auto sm:top-24 lg:left-10 lg:top-28">
          <div className="flex items-start justify-between gap-4">
            <h1 className="font-display text-3xl normal-case leading-none tracking-normal text-black">Walk the showroom</h1>
            <button type="button" onClick={() => setHelpOpen(false)} aria-label="Hide help" className="-mr-1 -mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full border border-black/15 text-sm">
              ×
            </button>
          </div>
          <p className="hidden [@media(pointer:fine)]:block">Walk with W A S D or the arrow keys</p>
          <p className="[@media(pointer:fine)]:hidden">Walk with the stick, bottom left</p>
          <p>Drag to look around</p>
          <p>Tap a tile to see it, tap again for details</p>
        </div>
      )}

      {!ready && (
        <div className="absolute inset-0 grid place-items-center bg-[#141312]">
          <div className="flex w-56 flex-col items-center gap-4">
            <p className="text-xs uppercase tracking-[0.14em] text-cream/70">
              {failed ? "The showroom couldn't load on this device." : "Opening the showroom"}
            </p>
            {failed && active && (
              <button type="button" onClick={onExit} className="rounded-full bg-cream px-4 py-2 text-[11px] uppercase tracking-[0.14em] text-black">
                ← Back outside
              </button>
            )}
            {!failed && (
              <div className="h-px w-full bg-cream/20">
                <div className="h-px bg-cream transition-[width] duration-300" style={{ width: `${Math.round(progress * 100)}%` }} />
              </div>
            )}
          </div>
        </div>
      )}


      {ready && active && (
        <div className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-col gap-3 p-4 lg:p-8">
          <div className="flex items-end gap-3">
            <Joystick onMove={onMove} />
            <button
              type="button"
              onClick={onExit}
              className="pointer-events-auto ml-auto whitespace-nowrap rounded-full bg-cream/90 px-4 py-2 text-[11px] uppercase tracking-[0.14em] text-black shadow backdrop-blur hover:bg-cream"
            >
              ← Back outside
            </button>
          </div>
          {size && tile && selection && (
            // The picked design: a slim dark glass bar along the bottom.
            <div className="pointer-events-auto mx-auto flex w-full max-w-4xl flex-wrap items-center gap-x-4 gap-y-3 rounded-xl border border-cream/15 bg-[#121110]/90 p-3 text-cream shadow-[0_10px_40px_rgba(0,0,0,0.35)] backdrop-blur-md sm:flex-nowrap sm:px-4">
              <div
                className="h-14 w-9 shrink-0 rounded-[3px] bg-cover bg-center ring-1 ring-cream/20"
                style={{
                  backgroundImage: `url(${tile.image ?? tileImage(tile)})`,
                  backgroundColor: tile.image ? undefined : `rgb(${(tile.variant?.tint ?? [1, 1, 1]).map((c) => Math.round(c * 255)).join(" ")})`,
                  backgroundBlendMode: tile.image ? undefined : "multiply",
                }}
                aria-hidden
              />
              <div className="min-w-0 flex-1 max-sm:basis-[calc(100%-3.25rem)]">
                <p className="truncate font-display text-xl leading-tight">{tile.name}</p>
                <p className="mt-0.5 truncate text-[11px] uppercase tracking-[0.12em] text-cream/55">
                  {size.label} · {size.thickness}
                  {tile.finish ? ` · ${tile.finish}` : ""}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-1 max-sm:flex-1">
                <button type="button" onClick={() => apiRef.current?.step(selection.size, -1)} aria-label="Previous design" className="grid h-9 w-9 place-items-center rounded-full border border-cream/25 hover:bg-cream/10">
                  ←
                </button>
                <span className="w-12 text-center text-[11px] tabular-nums text-cream/55">
                  {selection.index + 1} / {tilesBySize(selection.size).length}
                </span>
                <button type="button" onClick={() => apiRef.current?.step(selection.size, 1)} aria-label="Next design" className="grid h-9 w-9 place-items-center rounded-full border border-cream/25 hover:bg-cream/10">
                  →
                </button>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <button type="button" onClick={() => setOpenTile(tile)} className="rounded-full border border-cream/30 px-4 py-2 text-[11px] uppercase tracking-[0.12em] hover:bg-cream/10">
                  Details
                </button>
                <a href={enquiryHref(tile, size)} className="rounded-full bg-cream px-4 py-2 text-[11px] uppercase tracking-[0.12em] text-black hover:bg-white">
                  Enquire
                </a>
              </div>
            </div>
          )}
        </div>
      )}

      <TileDetail tile={openTile} onClose={closeTile} />
    </div>
  );
}
