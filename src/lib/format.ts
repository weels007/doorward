/** Formatting for wayfinding signage: addresses, hashes, category names. */

export const CATEGORY_LABELS: Record<string, string> = {
  image_alt_text: "Image alt text",
  link_purpose: "Link purpose",
  heading_structure: "Heading structure",
  form_labels: "Form labels",
};

export const CATEGORY_WCAG: Record<string, string> = {
  image_alt_text: "WCAG 1.1.1 Non-text Content",
  link_purpose: "WCAG 2.4.4 Link Purpose (In Context)",
  heading_structure: "WCAG 1.3.1 Info and Relationships / 2.4.6 Headings and Labels",
  form_labels: "WCAG 3.3.2 Labels or Instructions / 4.1.2 Name, Role, Value",
};

export function categoryLabel(key: string): string {
  return CATEGORY_LABELS[key] ?? key;
}

export function shortHex(value: string, head = 6, tail = 4): string {
  if (value.length <= head + tail + 1) {
    return value;
  }
  return `${value.slice(0, head)}…${value.slice(-tail)}`;
}

export function isAddress(value: string | null | undefined): value is string {
  return typeof value === "string" && /^0x[0-9a-fA-F]{40}$/.test(value);
}

export function isSameAddress(
  left: string | null | undefined,
  right: string | null | undefined,
): boolean {
  if (!isAddress(left) || !isAddress(right)) {
    return false;
  }
  return left.toLowerCase() === right.toLowerCase();
}

export function normalizeSpace(value: string): string {
  return value.split(/\s+/).filter(Boolean).join(" ");
}

const MONTHS = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

/** Unambiguous UTC date, e.g. "7 Nov 2026, 04:12 UTC". Never locale order. */
export function formatDateUtc(value: Date | number | string): string {
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return "date unknown";
  const day = date.getUTCDate();
  const month = MONTHS[date.getUTCMonth()];
  const year = date.getUTCFullYear();
  const hh = String(date.getUTCHours()).padStart(2, "0");
  const mm = String(date.getUTCMinutes()).padStart(2, "0");
  return `${day} ${month} ${year}, ${hh}:${mm} UTC`;
}
