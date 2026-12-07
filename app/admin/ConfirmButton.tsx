"use client";

import type { ReactNode } from "react";
import { useFormStatus } from "react-dom";
import { dangerButtonClass } from "./ui";

// A submit button that asks "are you sure?" first (for deletes).
export default function ConfirmButton({ message, children, className = dangerButtonClass }: { message: string; children: ReactNode; className?: string }) {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      disabled={pending}
      className={className}
      onClick={(event) => {
        if (!window.confirm(message)) event.preventDefault();
      }}
    >
      {pending ? "Working…" : children}
    </button>
  );
}
