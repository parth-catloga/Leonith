"use client";

import { getImageProps } from "next/image";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import Walkthrough from "./Walkthrough";

// The way into the virtual showroom: a photoreal render of the building from
// the front, with two points to click. "Sizes" flies the camera to the wall
// that lists every slab size; "Enter" walks up the path, through the
// opening doors and into the room, where the walk-through (Walkthrough) takes
// over from the same spot. Every view is pre-rendered in Blender
// (scripts/showroom/exterior_concepts.py, concept D) so it keeps the full
// render quality; the camera moves are short videos that start and end on
// those same frames. Upright screens (phones) get their own tall set of the
// same renders, the files ending in -portrait.

type View = "front" | "toSizes" | "sizes" | "fromSizes" | "enter" | "inside";

const media = "/showroom/exterior";

// Hotspot positions, as a share of the front render: the wide one, then the
// portrait one.
const spots = {
  sizes: { "--x": "73%", "--y": "50%", "--portrait-x": "77%", "--portrait-y": "52.5%" },
  door: { "--x": "50%", "--y": "53%", "--portrait-x": "50%", "--portrait-y": "55%" },
} as Record<string, React.CSSProperties>;

const portraitQuery = "(orientation: portrait)";
const watchPortrait = (onChange: () => void) => {
  const query = window.matchMedia(portraitQuery);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
};

// The front render, wide or portrait to match the screen.
function FrontImage() {
  const common = {
    alt: "The Leonith showroom from the front: a cream plaster building with a glass entrance, the logo top left and the slab sizes on the right-hand wall.",
    loading: "eager",
    fetchPriority: "high",
  } as const;
  const portrait = getImageProps({
    ...common,
    src: `${media}/front-portrait.jpg`,
    width: 1080,
    height: 2340,
    sizes: "max(100vw, 47svh)",
  }).props;
  const { alt, ...wide } = getImageProps({
    ...common,
    src: `${media}/front.jpg`,
    width: 2560,
    height: 1440,
    sizes: "max(100vw, 178svh)",
  }).props;
  return (
    <picture>
      <source media={portraitQuery} srcSet={portrait.srcSet} sizes={portrait.sizes} />
      <img {...wide} alt={alt} className="absolute inset-0 h-full w-full object-cover" />
    </picture>
  );
}

// A pulsing dot centred on its point, with its label below (or above, so two
// labels near each other on a narrow screen don't collide).
function Hotspot({
  label,
  onClick,
  style,
  above = false,
}: {
  label: string;
  onClick: () => void;
  style: React.CSSProperties;
  above?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      style={style}
      className="group absolute left-(--x) top-(--y) portrait:left-(--portrait-x) portrait:top-(--portrait-y) grid h-10 w-10 -translate-x-1/2 -translate-y-1/2 place-items-center focus:outline-none"
    >
      <span className="absolute inset-0 animate-ping rounded-full bg-cream/70" />
      <span className="relative h-4 w-4 rounded-full border-2 border-cream bg-black/70 shadow-lg transition-transform group-hover:scale-125 group-focus-visible:scale-125" />
      <span
        className={`absolute left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-black/80 px-3 py-1.5 text-[10px] uppercase tracking-[0.14em] text-cream shadow-lg backdrop-blur sm:px-4 sm:py-2 sm:text-[11px] ${
          above ? "bottom-full mb-1" : "top-full mt-1"
        }`}
      >
        {label}
      </span>
    </button>
  );
}

export default function ShowroomEntry() {
  const [view, setView] = useState<View>("front");
  // The interior mounts as soon as the door is clicked, so it loads while the
  // walk up the path plays, and stays mounted once open.
  const [interior, setInterior] = useState(false);
  const [interiorReady, setInteriorReady] = useState(false);
  // The walk in has finished; its last frame stays up until the room is ready.
  const [arrived, setArrived] = useState(false);
  const toSizes = useRef<HTMLVideoElement>(null);
  const fromSizes = useRef<HTMLVideoElement>(null);
  const enter = useRef<HTMLVideoElement>(null);

  const play = useCallback((video: HTMLVideoElement | null, next: View, after: View) => {
    if (!video) {
      setView(after);
      return;
    }
    video.currentTime = 0;
    setView(next);
    video.play().catch(() => setView(after));
  }, []);

  const walkIn = useCallback(() => {
    setInterior(true);
    setArrived(false);
    const video = enter.current;
    setView("enter");
    if (!video) {
      setArrived(true);
      return;
    }
    video.currentTime = 0;
    video.play().catch(() => setArrived(true));
  }, []);

  // From the sizes wall you step back to the front first, then walk in.
  const walkInAfter = useRef(false);

  // Which set of videos to load; unknown (none) until the page is in a browser.
  const portrait = useSyncExternalStore<boolean | null>(
    watchPortrait,
    () => window.matchMedia(portraitQuery).matches,
    () => null,
  );
  const clip = (name: string) => (portrait === null ? undefined : `${media}/${name}${portrait ? "-portrait" : ""}.mp4`);
  // Turning the phone swaps the videos, which stops any that is playing: go
  // back to the front, or straight on into the room if already walking in.
  useEffect(
    () =>
      watchPortrait(() => {
        walkInAfter.current = false;
        setArrived(true);
        setView((current) => (current === "enter" ? current : "front"));
      }),
    [],
  );

  const onReady = useCallback(() => setInteriorReady(true), []);
  const shown: View = view === "enter" && arrived && interiorReady ? "inside" : view;

  // Escape steps back from the sizes, like the Back button. Inside, Escape
  // belongs to the walk-through (it closes the tile details).
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && view === "sizes") play(fromSizes.current, "fromSizes", "front");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [view, play]);

  const outside = shown !== "inside";

  return (
    <section className="relative h-svh overflow-clip bg-[#e9e4dc]">
      {interior && (
        <div className="absolute inset-0" aria-hidden={outside}>
          <Walkthrough active={!outside} onExit={() => setView("front")} onReady={onReady} />
        </div>
      )}

      <div
        className={`absolute inset-0 z-20 bg-gradient-to-b from-[#a9c8ee] from-50% to-[#4b6a2c] to-50% transition-opacity ${
          // Slow on the way in: the room is darker underfoot than the video's last
          // frame, and a long fade reads as your eyes adjusting to the light inside.
          outside ? "opacity-100 duration-700" : "pointer-events-none opacity-0 duration-[1400ms]"
        }`}
      >
        {/* A stage in the shape of the renders that covers the screen: 16:9, or
            6:13 on an upright one. */}
        <div className="absolute left-1/2 top-1/2 aspect-video w-[max(100vw,calc(100svh*16/9))] -translate-x-1/2 -translate-y-1/2 portrait:aspect-[6/13] portrait:w-[max(100vw,calc(100svh*6/13))]">
          <FrontImage />
          <video
            ref={toSizes}
            src={clip("to-sizes")}
            muted
            playsInline
            preload="auto"
            onEnded={() => setView("sizes")}
            className={`absolute inset-0 h-full w-full object-cover ${view === "toSizes" || view === "sizes" ? "opacity-100" : "opacity-0"}`}
          />
          <video
            ref={fromSizes}
            src={clip("from-sizes")}
            muted
            playsInline
            preload="auto"
            onEnded={() => {
              if (walkInAfter.current) {
                walkInAfter.current = false;
                walkIn();
              } else setView("front");
            }}
            className={`absolute inset-0 h-full w-full object-cover ${view === "fromSizes" ? "opacity-100" : "opacity-0"}`}
          />
          <video
            ref={enter}
            src={clip("enter")}
            muted
            playsInline
            preload="auto"
            onEnded={() => setArrived(true)}
            className={`absolute inset-0 h-full w-full object-cover ${view === "enter" ? "opacity-100" : "opacity-0"}`}
          />

          {view === "front" && (
            <>
              <Hotspot label="Sizes" above style={spots.sizes} onClick={() => play(toSizes.current, "toSizes", "sizes")} />
              <Hotspot
                label="Enter the showroom"
                style={spots.door}
                onClick={walkIn}
              />
            </>
          )}
        </div>

        {view === "front" && (
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-cream/90 px-5 py-2 text-[11px] uppercase tracking-[0.14em] text-black/70 shadow backdrop-blur">
            Tap a point to explore
          </div>
        )}

        {view === "enter" && arrived && !interiorReady && (
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 rounded-full bg-black/80 px-5 py-2 text-[11px] uppercase tracking-[0.14em] text-cream shadow backdrop-blur" role="status">
            Opening the showroom
          </div>
        )}

        {view === "sizes" && (
          <div className="absolute inset-x-0 bottom-6 flex justify-center gap-3">
            <button
              type="button"
              onClick={() => play(fromSizes.current, "fromSizes", "front")}
              className="rounded-full bg-cream/90 px-5 py-2 text-[11px] uppercase tracking-[0.14em] shadow backdrop-blur"
            >
              ← Back
            </button>
            <button
              type="button"
              onClick={() => {
                setInterior(true);
                walkInAfter.current = true;
                play(fromSizes.current, "fromSizes", "front");
              }}
              className="rounded-full bg-black/85 px-5 py-2 text-[11px] uppercase tracking-[0.14em] text-cream shadow backdrop-blur"
            >
              Enter the showroom
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
