// Node tests for the Doorward frontend pure rules (src/lib/rules.ts).
// Run: npm run test:frontend   (Node's type stripping imports the TS source)
import assert from "node:assert/strict";
import {
  beginWriteReview,
  collectAllPages,
  correlateAudit,
  correlateSite,
  executeGatedWrite,
  extractAuditIdFromReceipt,
  filterAudits,
  filterSites,
  auditDateLabel,
  findAuditByLookupId,
  lookupAuditId,
  lookupSites,
  navActiveName,
  siteVerdictBadge,
  normalizeCategories,
  parseContractJson,
  parsePositiveId,
  receiptExecutionState,
  toCount,
  validateSiteInput,
  validateUrl,
} from "../src/lib/rules.ts";
import { formatDateUtc, shortHex } from "../src/lib/format.ts";

let passed = 0;
function check(name, fn) {
  return Promise.resolve()
    .then(fn)
    .then(() => { passed += 1; console.log("ok - " + name); });
}

const OWNER = "0x1111111111111111111111111111111111111111";
const OTHER = "0x2222222222222222222222222222222222222222";

await check("valid site input passes and normalizes", () => {
  const { errors, value } = validateSiteInput({
    name: "  City   Lights ",
    url: " https://example.com/ ",
  });
  assert.deepEqual(errors, {});
  assert.equal(value.name, "City Lights");
  assert.equal(value.url, "https://example.com/");
});

await check("name rules mirror contract", () => {
  assert.ok(validateSiteInput({ name: "", url: "https://example.com/" }).errors.name);
  assert.ok(validateSiteInput({ name: "x".repeat(121), url: "https://example.com/" }).errors.name);
  assert.equal(validateSiteInput({ name: "x".repeat(120), url: "https://example.com/" }).errors.name, undefined);
});

await check("URL rules mirror contract", () => {
  const bad = [
    "ftp://example.com/",
    "https://user:pass@example.com/",
    "https://example.com/page#section",
    "https://localhost/admin",
    "https://app.localhost/admin",
    "https://127.0.0.1/admin",
    "https://192.168.1.1/admin",
    "https://169.254.169.254/latest",
    "https://2130706433/admin",
    "https://example.123/admin",
    "https://nodot/admin",
    "https://example.com:99999/",
    "https://exa_mple.com/",
    "example.com",
    "",
  ];
  for (const url of bad) assert.ok(validateUrl(url), url);
  const good = [
    "https://example.com/",
    "http://sub.example.co.uk/path?q=1",
    "https://8.8.8.8/status",
    "https://example.com:8443/app",
  ];
  for (const url of good) assert.equal(validateUrl(url), null, url);
});

await check("contract JSON and counts parse", () => {
  assert.deepEqual(parseContractJson('{"a":1}'), { a: 1 });
  assert.equal(parseContractJson(""), null);
  assert.equal(parseContractJson(null), null);
  assert.equal(toCount(7n), 7);
  assert.equal(toCount("3"), 3);
  assert.ok(Number.isNaN(toCount("nope")));
});

await check("categories normalize from array or comma string", () => {
  assert.deepEqual(normalizeCategories(["image_alt_text", "link_purpose"]), ["image_alt_text", "link_purpose"]);
  assert.deepEqual(normalizeCategories("image_alt_text,link_purpose"), ["image_alt_text", "link_purpose"]);
  assert.deepEqual(normalizeCategories(""), []);
  assert.deepEqual(normalizeCategories(undefined), []);
});

await check("collectAllPages aggregates until a short page", async () => {
  const pages = [[1, 2], [3, 4], [5]];
  const all = await collectAllPages(async (offset) => pages[offset / 2] ?? [], 2);
  assert.deepEqual(all, [1, 2, 3, 4, 5]);
  await assert.rejects(() => collectAllPages(async () => "nope", 2));
});

const sites = [
  { id: 1, owner: OWNER, name: "CityLights home", url: "https://www.w3.org/WAI/demos/bad/before/home.html", active: true, last_severity: "CRITICAL" },
  { id: 2, owner: OTHER, name: "Checkout", url: "https://shop.example.com/checkout", active: false, last_severity: "NONE" },
  { id: 3, owner: OWNER, name: "Docs", url: "https://docs.example.com/", active: true, last_severity: "MINOR" },
];

await check("filterSites by query, severity, status, mine", () => {
  assert.equal(filterSites(sites, { query: "w3.org", severity: "", status: "", mine: false }, null).length, 1);
  assert.equal(filterSites(sites, { query: "", severity: "MINOR", status: "", mine: false }, null)[0].id, 3);
  assert.equal(filterSites(sites, { query: "", severity: "", status: "paused", mine: false }, null)[0].id, 2);
  assert.equal(filterSites(sites, { query: "", severity: "", status: "", mine: true }, OWNER).length, 2);
  assert.equal(filterSites(sites, { query: "", severity: "", status: "", mine: true }, null).length, 0);
});

const audits = [
  { audit_id: 1, site_id: 1, url: sites[0].url, severity: "CRITICAL", barriers_found: true, categories: ["image_alt_text"], audited_by: OWNER },
  { audit_id: 2, site_id: 3, url: sites[2].url, severity: "NONE", barriers_found: false, categories: [], audited_by: OTHER },
];

await check("filterAudits by severity, outcome, query", () => {
  assert.equal(filterAudits(audits, { query: "", severity: "NONE", barriers: "" }).length, 1);
  assert.equal(filterAudits(audits, { query: "", severity: "", barriers: "barriers" })[0].audit_id, 1);
  assert.equal(filterAudits(audits, { query: "image_alt_text", severity: "", barriers: "" }).length, 1);
  assert.equal(filterAudits(audits, { query: "#2", severity: "", barriers: "" }).length, 1);
});

await check("lookupSites matches exact URL, host, and name", () => {
  assert.equal(lookupSites(sites, "https://www.w3.org/WAI/demos/bad/before/home.html").length, 1);
  assert.equal(lookupSites(sites, "www.w3.org").length, 1);
  assert.equal(lookupSites(sites, "example.com").length, 2);
  assert.equal(lookupSites(sites, "citylights").length, 1);
  assert.equal(lookupSites(sites, "absent.example").length, 0);
  assert.equal(lookupSites(sites, "").length, 0);
});

await check("extractAuditIdFromReceipt finds the returned audit_id", () => {
  const receipt = { consensus_data: { leader_receipt: [{ result: '{"audit_id": 9, "severity": "MINOR"}' }] } };
  assert.equal(extractAuditIdFromReceipt(receipt), 9);
  assert.equal(extractAuditIdFromReceipt({}), null);
  assert.equal(extractAuditIdFromReceipt(null), null);
});

await check("correlateAudit prefers receipt ID, then snapshot diff", () => {
  const list = [{ audit_id: 1 }, { audit_id: 2 }, { audit_id: 3 }];
  assert.equal(correlateAudit({ receiptAuditId: 2, auditsForSite: list, preAuditIds: new Set([1]) }).record.audit_id, 2);
  assert.equal(correlateAudit({ receiptAuditId: null, auditsForSite: list, preAuditIds: new Set([1, 2]) }).record.audit_id, 3);
  const ambiguous = correlateAudit({ receiptAuditId: null, auditsForSite: list, preAuditIds: new Set([1]) });
  assert.equal(ambiguous.record.audit_id, 3);
  assert.equal(ambiguous.ambiguous, true);
  assert.equal(correlateAudit({ receiptAuditId: null, auditsForSite: list, preAuditIds: new Set([1, 2, 3]) }).record, null);
});

await check("correlateSite matches owner and URL among new IDs", () => {
  const after = [...sites, { id: 4, owner: OWNER, name: "New", url: "https://new.example.com/" }];
  const found = correlateSite({ sites: after, preSiteIds: new Set([1, 2, 3]), owner: OWNER, url: "https://new.example.com/" });
  assert.equal(found.record.id, 4);
  assert.equal(correlateSite({ sites, preSiteIds: new Set([1, 2, 3]), owner: OWNER, url: "x" }).record, null);
});

await check("receiptExecutionState never calls errors success", () => {
  assert.equal(receiptExecutionState({ statusName: "UNDETERMINED" }).failed, true);
  assert.equal(receiptExecutionState({ statusName: "CANCELED" }).failed, true);
  assert.equal(receiptExecutionState({ txExecutionResultName: "FINISHED_WITH_ERROR" }).failed, true);
  assert.equal(receiptExecutionState({ statusName: "FINALIZED", txExecutionResultName: "FINISHED_WITH_RETURN" }).failed, false);
  assert.equal(receiptExecutionState(null).failed, false);
});

await check("parsePositiveId", () => {
  assert.equal(parsePositiveId("3"), 3);
  assert.equal(parsePositiveId("0"), null);
  assert.equal(parsePositiveId("-1"), null);
  assert.equal(parsePositiveId("1.5"), null);
  assert.equal(parsePositiveId("abc"), null);
});

await check("write gate: disconnected submit never opens a review", () => {
  assert.equal(beginWriteReview(null).decision, "connect-required");
  assert.equal(beginWriteReview(undefined).decision, "connect-required");
  assert.equal(beginWriteReview("not-an-address").decision, "connect-required");
  assert.equal(beginWriteReview(OWNER).decision, "review");
});

await check("write gate: cancel sends nothing, confirm sends exactly once", async () => {
  let sent = 0;
  const cancelled = beginWriteReview(OWNER).review;
  assert.equal(await executeGatedWrite(cancelled, "cancel", OWNER, async () => { sent += 1; }), false);
  assert.equal(sent, 0);
  const confirmed = beginWriteReview(OWNER).review;
  assert.equal(await executeGatedWrite(confirmed, "confirm", OWNER, async () => { sent += 1; }), true);
  assert.equal(sent, 1);
  // A resolved review cannot write again.
  assert.equal(await executeGatedWrite(confirmed, "confirm", OWNER, async () => { sent += 1; }), false);
  assert.equal(sent, 1);
});

await check("write gate: account switch after review blocks the send", async () => {
  let sent = 0;
  const review = beginWriteReview(OWNER).review;
  assert.equal(await executeGatedWrite(review, "confirm", OTHER, async () => { sent += 1; }), false);
  assert.equal(sent, 0);
});

await check("formatting helpers", () => {
  assert.equal(shortHex("0x1234567890abcdef"), "0x1234…cdef");
  assert.equal(formatDateUtc("2026-11-07T04:12:00Z"), "7 Nov 2026, 04:12 UTC");
  assert.equal(formatDateUtc("garbage"), "date unknown");
});

await check("unaudited site never renders as NONE verdict", () => {
  assert.deepEqual(siteVerdictBadge({ audits: 0, last_severity: "NONE" }),
    { kind: "unaudited", label: "Not audited yet" });
  assert.deepEqual(siteVerdictBadge({ audits: 2, last_severity: "NONE" }),
    { kind: "severity", severity: "NONE" });
  assert.deepEqual(siteVerdictBadge({ audits: 1, last_severity: "CRITICAL" }),
    { kind: "severity", severity: "CRITICAL" });
});

await check("audit date label is UTC or honestly absent", () => {
  assert.equal(auditDateLabel({ audited_at: "2026-12-29T04:12:00Z" }), "29 Dec 2026, 04:12 UTC");
  assert.equal(auditDateLabel({}), "date not recorded on-chain");
  assert.equal(auditDateLabel({ audited_at: "garbage" }), "date not recorded on-chain");
});

await check("lookup accepts numeric audit ID, honest not-found", () => {
  assert.equal(lookupAuditId("7"), 7);
  assert.equal(lookupAuditId("#7"), 7);
  assert.equal(lookupAuditId(" 7 "), 7);
  assert.equal(lookupAuditId("w3.org"), null);
  assert.equal(lookupAuditId("0"), null);
  assert.equal(findAuditByLookupId(audits, "2").audit_id, 2);
  assert.equal(findAuditByLookupId(audits, "7"), null);
  assert.equal(findAuditByLookupId(audits, "w3.org"), null);
});

await check("nav active state clears on unknown routes", () => {
  assert.equal(navActiveName("notfound"), null);
  assert.equal(navActiveName("consensus"), "consensus");
  assert.equal(navActiveName("site"), "registry");
  assert.equal(navActiveName("audit"), "ledger");
  assert.equal(navActiveName("landing"), "landing");
});

console.log(`\n${passed} frontend rule tests passed`);
