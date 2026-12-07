import type { Metadata } from "next";
import Link from "next/link";
import { count, desc, eq } from "drizzle-orm";
import { requireAdmin } from "@/lib/auth";
import { db, enquiries, products, projects } from "@/lib/db";
import { EmptyState, formatDate, headingFont, labelClass, PageHeader } from "../ui";

export const metadata: Metadata = { title: "Dashboard" };

export default async function DashboardPage() {
  await requireAdmin();
  const [[productCount], [projectCount], [newEnquiryCount], latest] = await Promise.all([
    db.select({ value: count() }).from(products),
    db.select({ value: count() }).from(projects),
    db.select({ value: count() }).from(enquiries).where(eq(enquiries.status, "new")),
    db.select().from(enquiries).orderBy(desc(enquiries.createdAt)).limit(5),
  ]);

  const stats = [
    { label: "Products", value: productCount.value, href: "/admin/products" },
    { label: "Projects", value: projectCount.value, href: "/admin/projects" },
    { label: "New enquiries", value: newEnquiryCount.value, href: "/admin/enquiries?status=new" },
  ];

  return (
    <>
      <PageHeader title="Dashboard" />
      <div className="grid gap-4 sm:grid-cols-3">
        {stats.map((stat) => (
          <Link key={stat.label} href={stat.href} className="rounded-xl bg-black/[0.04] p-5 transition-colors hover:bg-black/[0.07]">
            <span className={`${labelClass} text-black/50`}>{stat.label}</span>
            <span className={`${headingFont} mt-3 block text-[2.5rem] leading-none`}>{stat.value}</span>
          </Link>
        ))}
      </div>

      <section className="mt-12">
        <div className="mb-4 flex items-center justify-between">
          <h2 className={labelClass}>Latest enquiries</h2>
          <Link href="/admin/enquiries" className={`${labelClass} text-black/50 underline underline-offset-4 hover:text-black`}>
            See all
          </Link>
        </div>
        {latest.length === 0 ? (
          <EmptyState>No enquiries yet. They appear here when someone sends the contact form.</EmptyState>
        ) : (
          <ul className="divide-y divide-black/10 overflow-hidden rounded-xl bg-black/[0.03] px-4">
            {latest.map((enquiry) => (
              <li key={enquiry.id}>
                <Link href={`/admin/enquiries/${enquiry.id}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-4 hover:bg-black/[0.03]">
                  {enquiry.status === "new" && <span className={`${labelClass} rounded-md bg-[#E20114] px-2 py-0.5 text-white`}>New</span>}
                  <span className="font-medium">{enquiry.name}</span>
                  <span className="min-w-0 flex-1 truncate text-sm text-black/60">{enquiry.message}</span>
                  <span className="text-xs text-black/50">{formatDate(enquiry.createdAt)}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
