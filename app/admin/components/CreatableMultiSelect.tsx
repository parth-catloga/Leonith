"use client";

import { useId, useState } from "react";
import { splitUses } from "@/lib/uses";
import { inputClass, labelClass } from "../ui";

const clean = (value: string) => {
  const tidy = value.trim().replace(/\s+/g, " ").replace(/,/g, "");
  return tidy.charAt(0).toUpperCase() + tidy.slice(1);
};

// Pick several values (e.g. a slab's applications) from a list, or add new ones. The picks are
// sent as one comma-separated field, the way the site shows them ("Countertops, floors").
export default function CreatableMultiSelect({
  name,
  options,
  defaultValue = "",
  noun,
}: {
  name: string;
  options: string[];
  defaultValue?: string;
  noun: string;
}) {
  const [picked, setPicked] = useState(() => splitUses(defaultValue));
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();

  const typed = clean(text);
  const isPicked = (value: string) => picked.some((item) => item.toLowerCase() === value.toLowerCase());
  const exact = options.find((option) => option.toLowerCase() === typed.toLowerCase());
  const items = [
    ...options
      .filter((option) => !isPicked(option) && option.toLowerCase().includes(typed.toLowerCase()))
      .map((option) => ({ value: option, label: option, isNew: false })),
    ...(typed && !exact && !isPicked(typed) ? [{ value: typed, label: `Add new ${noun} "${typed}"`, isNew: true }] : []),
  ];

  const add = (value: string) => {
    if (!isPicked(value)) setPicked((list) => [...list, value]);
    setText("");
    setActive(0);
  };

  return (
    <div className="relative">
      <input type="hidden" name={name} value={picked.join(", ")} />
      <div className={`${inputClass} flex flex-wrap items-center gap-1.5 py-2`}>
        {picked.map((item) => (
          <span key={item} className={`${labelClass} flex items-center gap-1.5 rounded-md bg-black py-1 pl-2.5 pr-1.5 text-white`}>
            {item}
            <button type="button" aria-label={`Remove ${item}`} className="px-1 hover:text-[#E20114]" onClick={() => setPicked((list) => list.filter((value) => value !== item))}>
              ✕
            </button>
          </span>
        ))}
        <input
          id={name}
          value={text}
          autoComplete="off"
          role="combobox"
          aria-expanded={open && items.length > 0}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={open && items[active] ? `${listId}-${active}` : undefined}
          placeholder={picked.length ? `Add another ${noun}` : `Pick ${noun}s or type a new one`}
          className="min-w-[10rem] flex-1 bg-transparent py-0.5 outline-none"
          onChange={(event) => {
            setText(event.target.value);
            setActive(0);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown") {
              event.preventDefault();
              setOpen(true);
              setActive((index) => Math.min(index + 1, items.length - 1));
            } else if (event.key === "ArrowUp") {
              event.preventDefault();
              setActive((index) => Math.max(index - 1, 0));
            } else if ((event.key === "Enter" || event.key === ",") && (items[active] || typed)) {
              event.preventDefault();
              add(items[active]?.value ?? exact ?? typed);
            } else if (event.key === "Backspace" && !text && picked.length) {
              setPicked((list) => list.slice(0, -1));
            } else if (event.key === "Escape") {
              setOpen(false);
            }
          }}
        />
      </div>
      {open && items.length > 0 && (
        <ul id={listId} role="listbox" className="absolute inset-x-0 top-full z-20 mt-1 max-h-64 overflow-auto rounded-lg border border-black/10 bg-white p-1 shadow-lg">
          {items.map((item, index) => (
            <li
              key={item.label}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === active}
              className={`cursor-pointer rounded-md px-3 py-2.5 text-sm ${index === active ? "bg-black text-white" : "hover:bg-black/5"} ${
                item.isNew ? "border-t border-black/10 font-medium" : ""
              }`}
              onMouseDown={(event) => {
                event.preventDefault();
                add(item.value);
              }}
              onMouseEnter={() => setActive(index)}
            >
              {item.isNew ? `+ ${item.label}` : item.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
