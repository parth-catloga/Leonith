import type { Metadata } from "next";
import Link from "next/link";
import { count, desc, eq } from "drizzle-orm";
import { requireAdmin } from "@/lib/auth";
import { db, enquiries, enquiryStatuses } from "@/lib/db";
import { EmptyState, formatDate, labelClass, PageHeader, secondaryButtonClass } from "../../ui";

export const metadata: Metadata = { title: "Enquiries" };

const tabs = [
  { value: "", label: "All but archived" },
  { value: "new", label: "New" },
  { value: "read", label: "Read" },
  { value: "archived", label: "Archived" },
];

export default async function EnquiriesPage({ searchParams }: PageProps<"/admin/enquiries">) {
  await requireAdmin();
  const requested = (await searchParams).status;
  const status = enquiryStatuses.find((value) => value === requested);

  const [rows, counts] = await Promise.all([
    status
      ? db.select().from(enquiries).where(eq(enquiries.status, status)).orderBy(desc(enquiries.createdAt))
      : db.select().from(enquiries).orderBy(desc(enquiries.createdAt)),
    db.select({ status: enquiries.status, value: count() }).from(enquiries).groupBy(enquiries.status),
  ]);
  const shown = status ? rows : rows.filter((row) => row.status !== "archived");
  const countOf = (value: string) =>
    value ? (counts.find((row) => row.status === value)?.value ?? 0) : counts.filter((row) => row.status !== "archived").reduce((sum, row) => sum + row.value, 0);

  return (
    <>
      <PageHeader
        title="Enquiries"
        action={
          // A file download from a route handler, so a plain link rather than <Link>.
          <a href="/admin/enquiries/export" download className={secondaryButtonClass}>
            Export CSV
          </a>
        }
      />
      <nav aria-label="Filter enquiries" className="mb-6 flex flex-wrap gap-2">
        {tabs.map((tab) => {
          const active = (status ?? "") === tab.value;
          return (
            <Link
              key={tab.value}
              href={tab.value ? `/admin/enquiries?status=${tab.value}` : "/admin/enquiries"}
              aria-current={active ? "page" : undefined}
              className={`${labelClass} rounded-lg px-3 py-2 transition-colors ${active ? "bg-black text-white" : "bg-black/[0.05] hover:bg-black/10"}`}
            >
              {tab.label} ({countOf(tab.value)})
            </Link>
          );
        })}
      </nav>
      {shown.length === 0 ? (
        <EmptyState>No enquiries here.</EmptyState>
      ) : (
        <ul className="divide-y divide-black/10 border-y border-black/15">
          {shown.map((enquiry) => (
            <li key={enquiry.id}>
              <Link href={`/admin/enquiries/${enquiry.id}`} className="grid gap-1 py-4 hover:bg-black/[0.03] sm:grid-cols-[12rem_1fr_auto] sm:items-center sm:gap-4">
                <span className="flex items-center gap-2">
                  {enquiry.status === "new" && <span className={`${labelClass} rounded-md bg-[#E20114] px-2 py-0.5 text-white`}>New</span>}
                  <span className={`truncate ${enquiry.status === "new" ? "font-semibold" : ""}`}>{enquiry.name}</span>
                </span>
                <span className="min-w-0 truncate text-sm text-black/60">
                  {enquiry.company && <span className="text-black">{enquiry.company} · </span>}
                  {enquiry.message}
                </span>
                <span className="text-xs text-black/50">{formatDate(enquiry.createdAt)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
