import { labelClass } from "../ui";

// On/off switch for "show on the website". Submits the given server action with the item's id
// and the new state.
export default function PublishSwitch({
  action,
  id,
  published,
  name,
}: {
  action: (formData: FormData) => Promise<void>;
  id: number;
  published: boolean;
  // The item's name, for screen readers ("Show Verde Alpi on the website").
  name: string;
}) {
  return (
    <form action={action} className="flex items-center gap-2.5">
      <input type="hidden" name="id" value={id} />
      <input type="hidden" name="published" value={String(!published)} />
      <button
        type="submit"
        role="switch"
        aria-checked={published}
        aria-label={`Show ${name} on the website`}
        title={published ? "Shown on the website. Click to hide." : "Hidden from the website. Click to show."}
        className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors duration-200 ${published ? "bg-black" : "bg-black/20"}`}
      >
        <span
          aria-hidden="true"
          className={`inline-block size-3.5 rounded-full bg-white shadow-sm transition-transform duration-200 ${published ? "translate-x-[18px]" : "translate-x-[3px]"}`}
        />
      </button>
      {/* Fixed width fits "Hidden", so flipping the switch never shifts the table's columns. */}
      <span className={`${labelClass} inline-block w-16 ${published ? "" : "text-black/40"}`}>{published ? "Shown" : "Hidden"}</span>
    </form>
  );
}
