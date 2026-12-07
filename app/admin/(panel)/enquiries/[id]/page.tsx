import type { Metadata } from "next";
import { eq } from "drizzle-orm";
import { notFound } from "next/navigation";
import { requireAdmin } from "@/lib/auth";
import { db, enquiries } from "@/lib/db";
import ConfirmButton from "../../../ConfirmButton";
import { buttonClass, formatDate, labelClass, PageHeader, secondaryButtonClass } from "../../../ui";
import { deleteEnquiry, setEnquiryStatus } from "../actions";

export const metadata: Metadata = { title: "Enquiry" };

export default async function EnquiryPage({ params }: PageProps<"/admin/enquiries/[id]">) {
  await requireAdmin();
  const id = Number((await params).id);
  const [enquiry] = Number.isInteger(id) ? await db.select().from(enquiries).where(eq(enquiries.id, id)) : [];
  if (!enquiry) notFound();

  // Opening a new enquiry marks it as read.
  if (enquiry.status === "new") {
    await db.update(enquiries).set({ status: "read" }).where(eq(enquiries.id, id));
  }

  const digits = enquiry.phone.replace(/[^\d+]/g, "");
  const details = [
    { term: "Email", value: <a href={`mailto:${enquiry.email}`} className="underline underline-offset-4">{enquiry.email}</a> },
    { term: "Phone", value: digits ? <a href={`tel:${digits}`} className="underline underline-offset-4">{enquiry.phone}</a> : "–" },
    { term: "Company", value: enquiry.company || "–" },
    { term: "About", value: enquiry.source || "–" },
    { term: "Received", value: formatDate(enquiry.createdAt) },
  ];
  const replySubject = encodeURIComponent("Re: your enquiry to Leonith");

  return (
    <>
      <PageHeader title={enquiry.name} back={{ href: "/admin/enquiries", label: "Enquiries" }} />
      <div className="grid max-w-4xl gap-10 lg:grid-cols-[1fr_18rem]">
        <section>
          <h2 className={`${labelClass} mb-3 text-black/50`}>Message</h2>
          <p className="whitespace-pre-wrap rounded-xl bg-black/[0.04] p-5 text-sm leading-[1.7]">{enquiry.message}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <a href={`mailto:${enquiry.email}?subject=${replySubject}`} className={buttonClass}>
              Reply by email
            </a>
            {digits && (
              <a href={`https://wa.me/${digits.replace("+", "")}`} target="_blank" rel="noopener noreferrer" className={secondaryButtonClass}>
                WhatsApp
              </a>
            )}
          </div>
        </section>
        <aside className="flex flex-col gap-6">
          <dl className="border-t border-black/15">
            {details.map(({ term, value }) => (
              <div key={term} className="border-b border-black/15 py-3">
                <dt className={`${labelClass} text-black/50`}>{term}</dt>
                <dd className="mt-1 break-words text-sm">{value}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap gap-3">
            <form action={setEnquiryStatus}>
              <input type="hidden" name="id" value={enquiry.id} />
              <input type="hidden" name="status" value={enquiry.status === "archived" ? "read" : "archived"} />
              <button type="submit" className={secondaryButtonClass}>
                {enquiry.status === "archived" ? "Move out of archive" : "Archive"}
              </button>
            </form>
            <form action={setEnquiryStatus}>
              <input type="hidden" name="id" value={enquiry.id} />
              <input type="hidden" name="status" value="new" />
              <button type="submit" className={secondaryButtonClass}>
                Mark as new
              </button>
            </form>
            <form action={deleteEnquiry}>
              <input type="hidden" name="id" value={enquiry.id} />
              <ConfirmButton message="Delete this enquiry? This can't be undone.">Delete</ConfirmButton>
            </form>
          </div>
        </aside>
      </div>
    </>
  );
}
