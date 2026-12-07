"use client";

import { useState } from "react";
import { inputClass, labelClass } from "../ui";

// A list of paragraphs (the project "Brief"): add, edit or remove; each is a "brief" field.
// Controlled, so what was typed survives a save that comes back with an error.
export default function ParagraphsInput({ name, initial, invalid }: { name: string; initial: string[]; invalid?: boolean }) {
  const [rows, setRows] = useState(() => (initial.length ? initial : [""]).map((text, index) => ({ key: index, text })));
  const [nextKey, setNextKey] = useState(rows.length);

  return (
    <div className="flex flex-col gap-3">
      {rows.map((row, index) => (
        <div key={row.key} className="flex gap-2">
          <textarea
            id={index === 0 ? name : undefined}
            name={name}
            rows={4}
            value={row.text}
            onChange={(event) => {
              const text = event.target.value;
              setRows((list) => list.map((item) => (item.key === row.key ? { ...item, text } : item)));
            }}
            aria-label={`Paragraph ${index + 1}`}
            aria-invalid={invalid || undefined}
            className={`${inputClass} resize-y`}
          />
          {rows.length > 1 && (
            <button
              type="button"
              className={`${labelClass} self-start rounded-md bg-[#E20114]/[0.08] px-2 py-1.5 text-[#E20114] hover:bg-[#E20114]/15`}
              onClick={() => setRows((list) => list.filter((item) => item.key !== row.key))}
              aria-label={`Remove paragraph ${index + 1}`}
            >
              ✕
            </button>
          )}
        </div>
      ))}
      <button
        type="button"
        className={`${labelClass} self-start rounded-lg bg-black/[0.05] px-3 py-2 hover:bg-black/10`}
        onClick={() => {
          setRows((list) => [...list, { key: nextKey, text: "" }]);
          setNextKey((key) => key + 1);
        }}
      >
        + Add paragraph
      </button>
    </div>
  );
}
