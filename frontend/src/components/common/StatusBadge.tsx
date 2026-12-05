import { clsx } from "clsx";

export function StatusBadge({ status }: { status: string }) {
  const norm = status.toLowerCase();
  let style = "bg-stone-100 text-stone-700 border-stone-200";

  if (
    norm.includes("approved") ||
    norm.includes("confirmed") ||
    norm.includes("completed") ||
    norm.includes("delivered") ||
    norm.includes("captured") ||
    norm.includes("paid") ||
    norm.includes("received")
  ) {
    style = "bg-sage-100 text-sage-800 border-sage-200";
  } else if (
    norm.includes("awaiting") ||
    norm.includes("pending") ||
    norm.includes("review") ||
    norm.includes("scheduled") ||
    norm.includes("created")
  ) {
    style = "bg-khaki-100 text-khaki-600 border-khaki-200";
  } else if (norm.includes("reject") || norm.includes("cancel") || norm.includes("fail") || norm.includes("expired")) {
    style = "bg-rose-50 text-rose-700 border-rose-200";
  }

  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
        style
      )}
    >
      {status}
    </span>
  );
}
