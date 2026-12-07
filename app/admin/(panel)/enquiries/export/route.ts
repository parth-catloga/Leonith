import { desc } from "drizzle-orm";
import { isAdmin } from "@/lib/auth";
import { db, enquiries } from "@/lib/db";

// Every enquiry as a CSV file (opens in Excel / Google Sheets).
export async function GET() {
  if (!(await isAdmin())) return new Response("Not signed in", { status: 401 });

  const rows = await db.select().from(enquiries).orderBy(desc(enquiries.createdAt));
  // Quote every cell; a leading =, +, - or @ is prefixed so spreadsheets don't run it as a formula.
  const cell = (value: string | number | Date) => {
    let text = value instanceof Date ? value.toISOString() : String(value);
    if (/^[=+\-@]/.test(text)) text = `'${text}`;
    return `"${text.replace(/"/g, '""')}"`;
  };
  const header = ["Received", "Status", "Name", "Company", "Email", "Phone", "About", "Message"];
  const lines = [
    header.map(cell).join(","),
    ...rows.map((row) => [row.createdAt, row.status, row.name, row.company, row.email, row.phone, row.source, row.message].map(cell).join(",")),
  ];
  const date = new Date().toISOString().slice(0, 10);
  return new Response(`﻿${lines.join("\r\n")}`, {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="leonith-enquiries-${date}.csv"`,
      "Cache-Control": "no-store",
    },
  });
}
