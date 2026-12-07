import Link from "next/link";
import ConfirmButton from "../ConfirmButton";
import { labelClass } from "../ui";

// "View · Edit · Delete" for a row in the products or projects list.
export default function RowActions({
  viewHref,
  editHref,
  deleteAction,
  id,
  confirmMessage,
}: {
  viewHref: string;
  editHref: string;
  deleteAction: (formData: FormData) => Promise<void>;
  id: number;
  confirmMessage: string;
}) {
  const dot = <span aria-hidden="true" className="text-black/25">·</span>;
  return (
    // The left margin keeps the links clear of the show/hide switch beside them.
    <div className={`${labelClass} ml-6 flex items-center justify-end gap-2.5 lg:ml-12`}>
      <Link href={viewHref} target="_blank" className="text-black/50 transition-colors hover:text-black">
        View
      </Link>
      {dot}
      <Link href={editHref} className="transition-colors hover:text-black/60">
        Edit
      </Link>
      {dot}
      <form action={deleteAction}>
        <input type="hidden" name="id" value={id} />
        <ConfirmButton message={confirmMessage} className="uppercase tracking-[0.14em] text-[#E20114] transition-opacity hover:opacity-70">
          Delete
        </ConfirmButton>
      </form>
    </div>
  );
}
