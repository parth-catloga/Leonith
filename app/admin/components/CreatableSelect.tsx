"use client";

import { useId, useMemo, useState } from "react";
import { inputClass } from "../ui";

const clean = (value: string) => value.trim().replace(/\s+/g, " ");

// A dropdown of existing values that also accepts a new one: type to filter and pick, or type
// a new value and choose "+ Add new …" (it's saved with the product and appears in the list
// from then on). Typing an existing value in different capitals picks the existing one.
export default function CreatableSelect({
  name,
  options,
  defaultValue = "",
  invalid,
  placeholder,
  noun,
}: {
  name: string;
  options: string[];
  defaultValue?: string;
  invalid?: boolean;
  placeholder?: string;
  // What one value is called in the "+ Add new …" option, e.g. "collection" or "size".
  noun: string;
}) {
  const [value, setValue] = useState(defaultValue);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  // Show every option when the list opens; filter only once something is typed.
  const [filtering, setFiltering] = useState(false);
  const listId = useId();

  const typed = clean(value);
  const exact = options.find((option) => option.toLowerCase() === typed.toLowerCase());
  const matches = useMemo(
    () => (filtering ? options.filter((option) => option.toLowerCase().includes(typed.toLowerCase())) : options),
    [options, typed, filtering],
  );
  const items = [
    ...matches.map((option) => ({ value: option, label: option, isNew: false })),
    ...(filtering && typed && !exact ? [{ value: typed, label: `Add new ${noun} "${typed}"`, isNew: true }] : []),
  ];

  const choose = (option: string) => {
    setValue(option);
    setOpen(false);
  };

  return (
    <div className="relative">
      <input
        id={name}
        name={name}
        value={value}
        required
        autoComplete="off"
        role="combobox"
        aria-expanded={open && items.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={open && items[active] ? `${listId}-${active}` : undefined}
        aria-invalid={invalid || undefined}
        placeholder={placeholder ?? `Pick a ${noun} or type a new one`}
        className={`${inputClass} pr-9`}
        onChange={(event) => {
          setValue(event.target.value);
          setActive(0);
          setFiltering(true);
          setOpen(true);
        }}
        onFocus={() => {
          setFiltering(false);
          setActive(Math.max(0, options.indexOf(exact ?? "")));
          setOpen(true);
        }}
        onClick={() => setOpen(true)}
        onBlur={() => {
          setOpen(false);
          // Use the existing spelling when the typed value only differs in capitals or spaces.
          if (exact) setValue(exact);
        }}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            setOpen(true);
            setActive((index) => Math.min(index + 1, items.length - 1));
          } else if (event.key === "ArrowUp") {
            event.preventDefault();
            setActive((index) => Math.max(index - 1, 0));
          } else if (event.key === "Enter" && open && items[active]) {
            event.preventDefault();
            choose(items[active].value);
          } else if (event.key === "Escape") {
            setOpen(false);
          }
        }}
      />
      <span aria-hidden="true" className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs text-black/40">
        ▾
      </span>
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
                choose(item.value);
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
