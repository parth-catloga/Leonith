import type { Metadata } from "next";

// Admin pages read the session cookie and the database on every request, and waiting for that
// on navigation is fine for an internal tool, so they're exempt from instant-navigation checks.
export const instant = false;

export const metadata: Metadata = {
  title: { template: "%s | Leonith admin", default: "Leonith admin" },
  robots: { index: false, follow: false },
};

export default function AdminRootLayout({ children }: LayoutProps<"/admin">) {
  // Plain white (#FFFFFF) background for the whole admin panel.
  return <div className="min-h-svh bg-white font-label text-black">{children}</div>;
}
