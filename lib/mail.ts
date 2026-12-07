import "server-only";
import nodemailer from "nodemailer";
import type { EnquiryRow } from "./db";

// Sends the "new enquiry" alert through SMTP (Hostinger's mail server for info@leonith.in).
// Without SMTP_HOST (local development) the email is printed to the server log instead.
export async function sendEnquiryAlert(enquiry: Pick<EnquiryRow, "id" | "name" | "company" | "email" | "phone" | "message" | "source">) {
  const to = process.env.ENQUIRY_EMAIL_TO || "info@leonith.in";
  const subject = `New website enquiry from ${enquiry.name}`;
  const text = [
    `Name: ${enquiry.name}`,
    `Company: ${enquiry.company || "-"}`,
    `Email: ${enquiry.email}`,
    `Phone: ${enquiry.phone || "-"}`,
    enquiry.source ? `About: ${enquiry.source}` : null,
    "",
    enquiry.message,
    "",
    `Open it in the admin panel: ${process.env.SITE_URL ?? ""}/admin/enquiries/${enquiry.id}`,
  ]
    .filter((line) => line !== null)
    .join("\n");

  if (!process.env.SMTP_HOST) {
    console.log(`[enquiry email not sent: SMTP_HOST is empty]\nTo: ${to}\nSubject: ${subject}\n\n${text}`);
    return;
  }

  const port = Number(process.env.SMTP_PORT || 465);
  const transport = nodemailer.createTransport({
    host: process.env.SMTP_HOST,
    port,
    secure: port === 465,
    auth: { user: process.env.SMTP_USER, pass: process.env.SMTP_PASS },
  });
  await transport.sendMail({
    from: `"Leonith website" <${process.env.SMTP_USER}>`,
    to,
    replyTo: `"${enquiry.name.replace(/"/g, "")}" <${enquiry.email}>`,
    subject,
    text,
  });
}
