/** The shapes contracts/doorward.py returns. Views answer JSON strings. */

export type Severity = "NONE" | "MINOR" | "SERIOUS" | "CRITICAL";

export const SEVERITIES: Severity[] = ["NONE", "MINOR", "SERIOUS", "CRITICAL"];

export const CATEGORIES = [
  "image_alt_text",
  "link_purpose",
  "heading_structure",
  "form_labels",
] as const;

export interface Site {
  id: number;
  owner: string;
  name: string;
  url: string;
  url_revision: number;
  active: boolean;
  audits: number;
  last_barriers_found: boolean;
  last_severity: Severity;
  last_categories: string[] | string;
  /** Advisory only: not consensus-bound, never consequential. */
  last_summary: string;
  summary_is_advisory?: boolean;
}

export interface Audit {
  audit_id: number;
  site_id: number;
  audited_by: string;
  barriers_found: boolean;
  severity: Severity;
  /** Advisory only: not consensus-bound, never consequential. */
  summary: string;
  summary_is_advisory?: boolean;
  /** The contract stores these comma-joined and returns a JSON array. */
  categories: string[] | string;
  url: string;
  url_revision: number;
  evidence_fingerprint: string;
  images_total: number;
  images_missing_alt: number;
  links_total: number;
  links_empty_text: number;
  headings_total: number;
  controls_total: number;
  controls_unlabelled: number;
  /** Not stored by the current contract; present only if a future record carries it. */
  audited_at?: string | number;
  created_at?: string | number;
  timestamp?: string | number;
  date?: string | number;
  html_tag_present: boolean;
  has_lang: boolean;
  has_title: boolean;
}

export interface UrlRevision {
  site_id: number;
  revision: number;
  url: string;
  replaced_by: string;
  current: boolean;
}

export interface ContractError {
  error: string;
  site_id?: number;
  audit_id?: number;
}

export function isContractError<T>(value: T | ContractError): value is ContractError {
  return (
    value !== null &&
    typeof value === "object" &&
    typeof (value as ContractError).error === "string"
  );
}
