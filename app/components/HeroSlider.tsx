"use client";

import Image from "next/image";
import { useEffect, useState, useSyncExternalStore } from "react";
import { SITE_LOADED_EVENT } from "./SiteLoader";

// Add, remove or reorder photos here, each with its own headline and line of text. `position` picks the part of the photo that
// stays in view when it is cropped, mostly on phones.
const slides = [
  {
    src: "/images/about/lobby-calacutta-borghini.jpg",
    name: "Lobby",
    position: "42% 50%",
    title: "Bigger, Bolder, Better",
    text: "Large-format porcelain slabs",
  },
  {
    src: "/images/about/kitchen-calacutta-luxe.jpg",
    name: "Kitchen",
    position: "50% 60%",
    title: "Made for real kitchens",
    text: "Countertops, islands and splashbacks",
  },
  {
    src: "/images/about/hero-camoflague-esperada.jpg",
    name: "Bar",
    position: "65% 60%",
    title: "Bold from every seat",
    text: "Bars, counters and tables",
  },
  {
    src: "/images/about/bedroom-lithic-antracite.jpg",
    name: "Bedroom",
    position: "55% 60%",
    title: "Calm, wall to wall",
    text: "Walls and floors in one look",
  },
  {
    src: "/images/applications/facade-pool-villa.jpg",
    name: "Facade",
    position: "50% 42%",
    title: "First impressions that last",
    text: "Weatherproof facade cladding",
  },
  {
    src: "/images/sizes/1600x3200.webp",
    name: "Outdoor",
    position: "70% 50%",
    title: "Take it outside",
    text: "Slabs up to 1600 × 3200 mm",
  },
];

const SLIDE_DURATION = 5000;

// The slideshow waits for the site loader, so the first photo gets its full time on screen.
const subscribeToLoader = (onChange: () => void) => {
  window.addEventListener(SITE_LOADED_EVENT, onChange);
  return () => window.removeEventListener(SITE_LOADED_EVENT, onChange);
};
const isSiteLoaded = () => document.documentElement.dataset.siteLoaded === "true";

// Six tall panels standing side by side like slabs (stacked on phones). The active one opens up;
// they take turns on their own, and hovering or tapping a panel opens it.
export default function HeroSlider() {
  const [activeSlide, setActiveSlide] = useState(0);
  const isLoaded = useSyncExternalStore(subscribeToLoader, isSiteLoaded, () => false);

  useEffect(() => {
    // Visitors who ask for less motion only see the panels move when they pick one.
    if (!isLoaded || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    const timer = window.setTimeout(
      () => setActiveSlide((slide) => (slide + 1) % slides.length),
      SLIDE_DURATION,
    );

    return () => window.clearTimeout(timer);
  }, [activeSlide, isLoaded]);

  return (
    <section
      className="relative flex h-svh flex-col gap-1 overflow-hidden bg-zinc-950 font-label text-white lg:flex-row"
      aria-label="Leonith introduction"
    >
      {/* The page's one fixed heading; the headlines below change with the photos. */}
      <h1 className="sr-only">Leonith large-format porcelain slabs</h1>

      {slides.map((slide, index) => {
        const isActive = index === activeSlide;

        return (
          <button
            key={slide.src}
            type="button"
            onClick={() => setActiveSlide(index)}
            onMouseEnter={() => setActiveSlide(index)}
            aria-label={`Show photo ${index + 1} of ${slides.length}: ${slide.name}`}
            aria-current={isActive}
            className={`relative min-h-0 min-w-0 basis-0 overflow-hidden text-left transition-[flex-grow] duration-[900ms] ease-[cubic-bezier(.76,0,.24,1)] focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-white motion-reduce:transition-none ${
              isActive ? "grow-[7]" : "grow"
              // On phones the first panel sits behind the navbar, so it never gets shorter than that.
            } ${index === 0 ? "max-lg:min-h-24" : ""}`}
          >
            {/* Bigger than a closed panel, so opening reveals the photo instead of stretching it. */}
            <span className="absolute left-1/2 block w-full -translate-x-1/2 max-lg:top-1/2 max-lg:h-[60svh] max-lg:-translate-y-1/2 lg:inset-y-0 lg:w-[60vw]">
              <Image
                src={slide.src}
                alt=""
                fill
                sizes="(min-width: 1024px) max(60vw, 150vh), max(100vw, 90vh)"
                preload={index === 0}
                loading={index === 0 ? undefined : "eager"}
                className="object-cover"
                style={{ objectPosition: slide.position }}
              />
            </span>

            {/* Closed panels are dimmed; the bottom shade keeps the text readable. */}
            <span className={`absolute inset-0 transition-colors duration-700 ${isActive ? "bg-black/20" : "bg-black/50"}`} />
            <span className="absolute inset-x-0 bottom-0 h-1/2 bg-linear-to-t from-black/60 to-transparent" />

            <span
              className={`absolute bottom-3 left-4 whitespace-nowrap text-xs uppercase tracking-[0.14em] transition-opacity duration-500 lg:bottom-8 lg:left-1/2 lg:-translate-x-1/2 lg:rotate-180 lg:[writing-mode:vertical-rl] ${
                isActive ? "opacity-0" : "opacity-100"
              } ${index === 0 ? "max-lg:hidden" : ""}`}
            >
              {slide.name}
            </span>

            {/* Fixed width, so the lines don't rewrap while the panel opens. */}
            <span
              className={`absolute bottom-4 left-4 block w-[85vw] transition-opacity lg:bottom-10 lg:left-10 lg:w-[48vw] ${
                isActive ? "opacity-100 delay-500 duration-700" : "opacity-0 duration-200"
              }`}
            >
              <span className="block text-balance font-display text-[clamp(2rem,4.6vw,4.75rem)] uppercase leading-none tracking-[-0.02em]">
                {slide.title}
              </span>
              <span className="mt-3 block text-sm lg:mt-5">{slide.text}</span>
            </span>
          </button>
        );
      })}
    </section>
  );
}
