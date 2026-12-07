"use client";

import { useSelectedLayoutSegment } from "next/navigation";
import type { ReactNode } from "react";
import SiteLoader from "./SiteLoader";
import SmoothScroll from "./SmoothScroll";

// The public site gets smooth scrolling and the intro loader; the admin panel gets neither.
// Reads the top-level route segment ("admin", "collection", ...) rather than the full URL, which
// is known at build time for every page, so it doesn't hold up prerendering.
export default function SiteChrome({ children }: { children: ReactNode }) {
  if (useSelectedLayoutSegment() === "admin") return children;
  return (
    <SmoothScroll>
      <SiteLoader />
      {children}
    </SmoothScroll>
  );
}
