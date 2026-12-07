import Image from "next/image";
import Link from "next/link";
import { Suspense } from "react";
import { logout } from "../actions";
import { labelClass } from "../ui";
import AdminNav from "./AdminNav";

// Admin shell: sidebar (top bar on phones) and the page. Pages read the session cookie and the
// database, so they render inside a Suspense boundary.
export default function PanelLayout({ children }: LayoutProps<"/admin">) {
  return (
    <div className="lg:grid lg:min-h-svh lg:grid-cols-[15rem_1fr]">
      <aside className="flex flex-col gap-6 border-b border-black/15 p-4 lg:sticky lg:top-0 lg:h-svh lg:border-b-0 lg:border-r lg:p-6">
        <div className="flex items-center justify-between lg:block">
          <Link href="/admin" className="block">
            <Image src="/logos/leonith-logo-black.png" alt="Leonith" width={1600} height={566} className="h-auto w-28" priority />
            <span className={`${labelClass} mt-2 hidden text-black/50 lg:block`}>Admin</span>
          </Link>
          <form action={logout} className="lg:hidden">
            <button type="submit" className={`${labelClass} text-black/60 hover:text-black`}>
              Log out
            </button>
          </form>
        </div>
        <AdminNav />
        <div className="mt-auto hidden flex-col gap-3 lg:flex">
          <Link href="/" target="_blank" className={`${labelClass} text-black/60 hover:text-black`}>
            View site ↗
          </Link>
          <form action={logout}>
            <button type="submit" className={`${labelClass} text-black/60 hover:text-black`}>
              Log out
            </button>
          </form>
        </div>
      </aside>
      <main className="min-w-0 p-4 lg:p-10">
        <Suspense fallback={<p className={`${labelClass} text-black/50`}>Loading…</p>}>{children}</Suspense>
      </main>
    </div>
  );
}
