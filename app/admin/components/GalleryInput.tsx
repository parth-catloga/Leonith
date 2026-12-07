"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { labelClass } from "../ui";

const smallButton = `${labelClass} rounded-md bg-black/[0.05] px-2 py-1 hover:bg-black/10 disabled:opacity-30`;

// Project gallery: the current photos (reorder or remove; each is sent back as a hidden
// "gallery" field in order) plus a picker for new photos, which are added at the end.
export default function GalleryInput({ current, invalid }: { current: string[]; invalid?: boolean }) {
  const [photos, setPhotos] = useState(current);
  const [previews, setPreviews] = useState<string[]>([]);
  useEffect(() => () => previews.forEach((url) => URL.revokeObjectURL(url)), [previews]);

  const move = (index: number, by: number) =>
    setPhotos((list) => {
      const next = [...list];
      [next[index], next[index + by]] = [next[index + by], next[index]];
      return next;
    });

  return (
    <div className="flex flex-col gap-4">
      {photos.length > 0 && (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {photos.map((photo, index) => (
            <li key={photo} className="flex flex-col gap-2">
              <input type="hidden" name="gallery" value={photo} />
              <div className="relative aspect-[3/4] overflow-hidden rounded-lg bg-black/5">
                <Image src={photo} alt={`Gallery photo ${index + 1}`} fill sizes="160px" className="object-cover" />
                <span className={`${labelClass} absolute left-1.5 top-1.5 rounded bg-white px-1.5`}>{index + 1}</span>
              </div>
              <div className="flex gap-1">
                <button type="button" className={smallButton} disabled={index === 0} onClick={() => move(index, -1)} aria-label={`Move photo ${index + 1} earlier`}>
                  ←
                </button>
                <button type="button" className={smallButton} disabled={index === photos.length - 1} onClick={() => move(index, 1)} aria-label={`Move photo ${index + 1} later`}>
                  →
                </button>
                <button type="button" className={`${smallButton} ml-auto text-[#E20114]`} onClick={() => setPhotos((list) => list.filter((item) => item !== photo))}>
                  Remove
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-col gap-2">
        <input
          id="gallery"
          name="galleryNew"
          type="file"
          multiple
          accept="image/jpeg,image/png,image/webp"
          aria-invalid={invalid || undefined}
          className="text-sm file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-black/[0.06] file:px-3 file:py-2 hover:file:bg-black/10 file:text-xs file:uppercase file:tracking-[0.14em]"
          onChange={(event) => setPreviews([...(event.target.files ?? [])].map((file) => URL.createObjectURL(file)))}
        />
        <p className="text-xs text-black/50">Add photos (you can pick several). They go after the ones above. Portrait 3:4 crops look best.</p>
        {previews.length > 0 && (
          <ul className="grid grid-cols-4 gap-2 sm:grid-cols-8">
            {previews.map((url) => (
              <li key={url} className="relative aspect-[3/4] overflow-hidden rounded-lg ring-2 ring-black/10">
                <Image src={url} alt="" fill sizes="80px" className="object-cover" unoptimized />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
