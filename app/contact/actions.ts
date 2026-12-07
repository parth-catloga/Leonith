"use server";

import { after } from "next/server";
import { z } from "zod";
import { db, enquiries } from "@/lib/db";
import { sendEnquiryAlert } from "@/lib/mail";
import { allow, clientIp } from "@/lib/rateLimit";

export type EnquiryState = {
  ok?: boolean;
  message?: string;
  fieldErrors?: Record<string, string[] | undefined>;
  // What was typed, so the form can show it again after an error.
  values?: Record<string, string>;
};

const enquirySchema = z.object({
  name: z.string().trim().min(1, "Please enter your name.").max(120),
  company: z.string().trim().max(160).default(""),
  email: z.email("Please enter a valid email address.").trim().max(200),
  phone: z.string().trim().max(40).default(""),
  message: z.string().trim().min(1, "Please write a message.").max(5000, "Please keep the message under 5000 characters."),
  source: z.string().trim().max(200).default(""),
});

// Saves a contact-form enquiry for the admin panel, then emails an alert in the background.
export async function sendEnquiry(_state: EnquiryState, formData: FormData): Promise<EnquiryState> {
  // Bots fill every field, including this one hidden from people. Pretend it worked.
  if (String(formData.get("website") ?? "").trim()) return { ok: true };

  const values = Object.fromEntries([...formData.entries()].filter(([key, value]) => typeof value === "string" && key !== "website")) as Record<string, string>;

  if (!allow(`enquiry:${await clientIp()}`, 5, 10 * 60 * 1000)) {
    return { message: "You've sent several messages just now. Please wait a few minutes, or call or WhatsApp us.", values };
  }

  const parsed = enquirySchema.safeParse(values);
  if (!parsed.success) return { message: "Please check the form.", fieldErrors: z.flattenError(parsed.error).fieldErrors, values };

  const [result] = await db.insert(enquiries).values(parsed.data);
  const enquiry = { id: result.insertId, ...parsed.data };
  after(() => sendEnquiryAlert(enquiry).catch((error) => console.error("Enquiry alert email failed:", error)));

  return { ok: true };
}
