"use client";

import { useActionState, useEffect, useRef } from "react";
import CtaButton from "@/components/ui/cta-button";
import { sendEnquiry } from "../contact/actions";

const fields = [
  { name: "name", label: "Name", type: "text", autoComplete: "name", required: true },
  { name: "company", label: "Company Name", type: "text", autoComplete: "organization" },
  { name: "email", label: "Email Address", type: "email", autoComplete: "email", required: true },
  { name: "phone", label: "Phone Number", type: "tel", autoComplete: "tel" },
];

const inputClass =
  "w-full border-b border-black/30 bg-transparent pb-3 pt-2 text-sm tracking-[-0.03em] outline-none transition-colors placeholder:text-black/45 focus:border-black aria-invalid:border-[#E20114]";

// Sends the enquiry to the server: it's saved for the admin panel and emailed to Leonith.
export default function ContactForm() {
  const [state, action, pending] = useActionState(sendEnquiry, {});
  const messageRef = useRef<HTMLTextAreaElement>(null);
  const sourceRef = useRef<HTMLInputElement>(null);

  // Arriving from a tile in the showroom (?tile=...) starts the message for you.
  useEffect(() => {
    const tile = new URLSearchParams(window.location.search).get("tile");
    if (tile) {
      if (sourceRef.current) sourceRef.current.value = tile;
      if (messageRef.current && !messageRef.current.value) {
        messageRef.current.value = `I'd like to know more about ${tile}.`;
      }
    }
  }, []);

  const error = (name: string) => state.fieldErrors?.[name]?.[0];

  if (state.ok) {
    return (
      <div role="status" className="flex flex-col gap-3 border-t border-black/15 pt-8">
        <p className="font-display text-[1.75rem] uppercase leading-[1.05] tracking-[-0.02em]">Thank you</p>
        <p className="text-sm tracking-[-0.03em] text-black/70">We&apos;ve received your enquiry and will be in touch soon.</p>
      </div>
    );
  }

  return (
    <form action={action} className="grid gap-x-8 gap-y-10 sm:grid-cols-2">
      <input ref={sourceRef} type="hidden" name="source" defaultValue={state.values?.source} />
      {/* Hidden from people; bots fill it in. */}
      <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
        <label>
          Website
          <input name="website" type="text" tabIndex={-1} autoComplete="off" />
        </label>
      </div>
      {fields.map((field) => (
        <label key={field.name} className="block">
          <span className="sr-only">{field.label}</span>
          <input
            name={field.name}
            type={field.type}
            autoComplete={field.autoComplete}
            required={field.required}
            defaultValue={state.values?.[field.name]}
            placeholder={field.label + (field.required ? " *" : "")}
            aria-invalid={Boolean(error(field.name)) || undefined}
            className={inputClass}
          />
          {error(field.name) && <span className="mt-2 block text-xs text-[#E20114]">{error(field.name)}</span>}
        </label>
      ))}

      <label className="block sm:col-span-2">
        <span className="sr-only">Message</span>
        <textarea
          ref={messageRef}
          name="message"
          rows={5}
          defaultValue={state.values?.message}
          required
          placeholder="Message *"
          aria-invalid={Boolean(error("message")) || undefined}
          className={`${inputClass} resize-y`}
        />
        {error("message") && <span className="mt-2 block text-xs text-[#E20114]">{error("message")}</span>}
      </label>

      <div className="flex flex-wrap items-center gap-6 sm:col-span-2">
        <CtaButton type="submit" disabled={pending}>
          {pending ? "Sending…" : "Send"}
        </CtaButton>
        {state.message && (
          <p role="alert" className="text-xs tracking-[-0.03em] text-[#E20114]">
            {state.message}
          </p>
        )}
      </div>
    </form>
  );
}
