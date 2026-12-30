#!/usr/bin/env node
/**
 * Read-only Studionet check for the deployed Doorward contract.
 *
 * Reads CONTRACT_ADDRESS from src/lib/genlayer.ts (the single source) and
 * verifies, against real Studionet state, that the contract answers its
 * views: site and audit counts, the first site, and the first audit.
 * No keys, no writes, nothing signed — deployment itself is a separate,
 * deliberate step (see DEPLOY.md).
 *
 * Usage: npm run studionet
 */

import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createClient } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");

async function contractAddress() {
  const source = await readFile(path.join(ROOT, "src/lib/genlayer.ts"), "utf8");
  const match = source.match(/export const CONTRACT_ADDRESS = "(0x[0-9a-fA-F]{40})";/);
  if (!match) {
    throw new Error("CONTRACT_ADDRESS not found in src/lib/genlayer.ts");
  }
  return match[1];
}

async function main() {
  const address = await contractAddress();
  console.log(`[studionet] Doorward at ${address}`);
  const client = createClient({ chain: studionet });
  const read = (functionName, args = []) =>
    client.readContract({ address, functionName, args });

  const siteCount = Number(await read("get_site_count"));
  const auditCount = Number(await read("get_audit_count"));
  console.log(`[studionet] sites: ${siteCount}, audits: ${auditCount}`);

  if (siteCount > 0) {
    const site = JSON.parse(await read("get_site", [1]));
    console.log(
      `[studionet] site #1: ${site.name} — ${site.url} (active=${site.active}, audits=${site.audits}, last_severity=${site.last_severity})`,
    );
  }
  if (auditCount > 0) {
    const audit = JSON.parse(await read("get_audit_by_id", [1]));
    console.log(
      `[studionet] audit #1: site #${audit.site_id}, barriers_found=${audit.barriers_found}, severity=${audit.severity}, evidence=${audit.evidence_fingerprint}`,
    );
  }
  console.log("[studionet] read-only check passed");
}

main().catch((error) => {
  console.error(`[studionet] failed: ${error.message ?? error}`);
  process.exitCode = 1;
});
