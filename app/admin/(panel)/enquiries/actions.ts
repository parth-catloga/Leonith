"use server";

import { eq } from "drizzle-orm";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireAdmin } from "@/lib/auth";
import { db, enquiries, enquiryStatuses } from "@/lib/db";

export async function setEnquiryStatus(formData: FormData) {
  await requireAdmin();
  const status = String(formData.get("status"));
  if (!enquiryStatuses.includes(status as (typeof enquiryStatuses)[number])) return;
  await db
    .update(enquiries)
    .set({ status: status as (typeof enquiryStatuses)[number] })
    .where(eq(enquiries.id, Number(formData.get("id"))));
  revalidatePath("/admin", "layout");
}

export async function deleteEnquiry(formData: FormData) {
  await requireAdmin();
  await db.delete(enquiries).where(eq(enquiries.id, Number(formData.get("id"))));
  revalidatePath("/admin", "layout");
  redirect("/admin/enquiries");
}
