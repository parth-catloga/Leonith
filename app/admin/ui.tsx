import Link from "next/link";
import type { ReactNode } from "react";

// Shared look for the admin panel: soft rounded corners and light grey fills (no hard boxes),
// black accents and mono labels.

// Admin headings and big numbers use Geist (the site itself uses Ovo for headings).
export const headingFont = "font-[family-name:var(--font-geist-sans)] font-medium";
export const labelClass = "text-xs uppercase leading-[1.4] tracking-[0.14em]";
export const inputClass =
  "w-full rounded-lg border border-black/15 bg-white px-3 py-2.5 text-sm tracking-[-0.02em] outline-none transition-colors focus:border-black aria-invalid:border-[#E20114]";
export const buttonClass = `${labelClass} inline-flex items-center justify-center gap-2 rounded-lg bg-black px-5 py-3 text-white transition-colors hover:bg-black/80 disabled:cursor-wait disabled:opacity-60`;
export const secondaryButtonClass = `${labelClass} inline-flex items-center justify-center gap-2 rounded-lg bg-black/[0.05] px-5 py-3 transition-colors hover:bg-black/10`;
export const dangerButtonClass = `${labelClass} inline-flex items-center justify-center gap-2 rounded-lg bg-[#E20114]/[0.08] px-4 py-2.5 text-[#E20114] transition-colors hover:bg-[#E20114] hover:text-white`;

export function PageHeader({ title, action, back }: { title: string; action?: ReactNode; back?: { href: string; label: string } }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-black/15 pb-6">
      <div>
        {back && (
          <Link href={back.href} className={`${labelClass} mb-3 block text-black/50 hover:text-black`}>
            ← {back.label}
          </Link>
        )}
        <h1 className={`${headingFont} text-[2rem] uppercase leading-none tracking-[-0.02em] lg:text-[2.5rem]`}>{title}</h1>
      </div>
      {action}
    </header>
  );
}

export function Field({
  label,
  name,
  error,
  hint,
  children,
}: {
  label: string;
  name: string;
  error?: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={name} className={`${labelClass} text-black/60`}>
        {label}
      </label>
      {children}
      {hint && !error && <p className="text-xs text-black/50">{hint}</p>}
      {error && (
        <p id={`${name}-error`} className="text-xs text-[#E20114]">
          {error}
        </p>
      )}
    </div>
  );
}

export function FormMessage({ message, ok }: { message?: string; ok?: boolean }) {
  if (!message) return null;
  return (
    <p role="status" className={`rounded-lg px-4 py-3 text-sm ${ok ? "bg-black/[0.04]" : "bg-[#E20114]/[0.08] text-[#E20114]"}`}>
      {message}
    </p>
  );
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <p className="rounded-xl bg-black/[0.03] px-6 py-12 text-center text-sm text-black/60">{children}</p>;
}

export const formatDate = (date: Date) =>
  new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" }).format(date);
