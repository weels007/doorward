/** Raw errors, translated into something a person can act on. */

const KNOWN: Array<{ test: RegExp; explain: string }> = [
  {
    test: /duplicate site/i,
    explain:
      "This wallet already has a site registered for that URL. Open the existing site instead.",
  },
  {
    test: /only the site owner can update/i,
    explain: "Only the site owner can update the URL.",
  },
  {
    test: /only the site owner can pause/i,
    explain: "Only the site owner can pause or resume this site.",
  },
  {
    test: /site is paused/i,
    explain: "This site is paused. The owner must resume it before an audit can run.",
  },
  {
    test: /site not found/i,
    explain: "That site does not exist on this contract.",
  },
  {
    test: /new url is identical/i,
    explain: "The new URL is identical to the current one, so there is nothing to commit.",
  },
  {
    test: /fetch failed|empty or too short|no auditable structure/i,
    explain:
      "Validators could not fetch a usable copy of the page. State is unchanged; retry the audit.",
  },
  {
    test: /exceeds the evidence cap|truncated/i,
    explain:
      "The live page exceeds the evidence caps, so no verdict was produced from a partial page. State is unchanged.",
  },
  {
    test: /url must|url has|url host|url is|url contains/i,
    explain: "The contract rejected that URL. It must be a public http(s) page with no credentials or fragment.",
  },
  {
    test: /\b429\b|rate limit|too many requests/i,
    explain: "Studionet is rate-limiting reads right now. Wait a moment and try again.",
  },
  {
    test: /user rejected|rejected the request|denied/i,
    explain: "Rejected in the wallet. Nothing was submitted.",
  },
];

export function rawErrorText(error: unknown): string {
  if (error === null || error === undefined) {
    return "";
  }
  if (typeof error === "string") {
    return error;
  }
  const record = error as Record<string, unknown>;
  for (const key of ["shortMessage", "message", "details"]) {
    const value = record[key];
    if (typeof value === "string" && value.length > 0) {
      return value;
    }
  }
  return String(error);
}

export function explainError(error: unknown): string {
  const raw = rawErrorText(error);
  for (const known of KNOWN) {
    if (known.test.test(raw)) {
      return known.explain;
    }
  }
  return raw.length > 0 ? raw.slice(0, 500) : "Something went wrong, and the node did not say what.";
}

export function isWalletRejection(error: unknown): boolean {
  const record = (error ?? {}) as Record<string, unknown>;
  return record.code === 4001 || /user rejected|rejected the request/i.test(rawErrorText(error));
}
