"use client";

import Image from "next/image";
import { useEffect, useState } from "react";

// A photo picker that previews the chosen file next to the current photo.
export default function PhotoInput({ name, current, invalid, required }: { name: string; current?: string; invalid?: boolean; required?: boolean }) {
  const [preview, setPreview] = useState<string | null>(null);
  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  const shown = preview ?? current;
  return (
    <div className="flex flex-wrap items-start gap-4">
      <div className="relative aspect-[3/4] w-32 shrink-0 overflow-hidden rounded-lg bg-black/5">
        {shown ? (
          <Image src={shown} alt="" fill sizes="128px" className="object-cover" unoptimized={Boolean(preview)} />
        ) : (
          <span className="absolute inset-0 grid place-items-center text-xs text-black/40">No photo</span>
        )}
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <input
          id={name}
          name={name}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          required={required}
          aria-invalid={invalid || undefined}
          className="text-sm file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-black/[0.06] file:px-3 file:py-2 hover:file:bg-black/10 file:text-xs file:uppercase file:tracking-[0.14em]"
          onChange={(event) => {
            const file = event.target.files?.[0];
            setPreview(file ? URL.createObjectURL(file) : null);
          }}
        />
      </div>
    </div>
  );
}
