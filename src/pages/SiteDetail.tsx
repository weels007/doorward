import { useState, type FormEvent } from "react";
import { AuditCard, CategoryChips, SeverityBadge } from "../components/Records";
import { CopyButton, EmptyState, ErrorState, LoadingState } from "../components/States";
import { TxPanel, useTxRunner } from "../components/TxPanel";
import { useSiteDetail } from "../hooks/useRegistry";
import { useWallet } from "../hooks/useWallet";
import { isSameAddress, shortHex } from "../lib/format";
import { fetchAuditsForSite, fetchSite } from "../lib/genlayer";
import { isContractError } from "../lib/types";
import {
  correlateAudit,
  extractAuditIdFromReceipt,
  parsePositiveId,
  validateUrl,
} from "../lib/rules";
import { auditHref, href } from "../lib/router";

export function SiteDetailPage({ id }: { id: string }) {
  const siteId = parsePositiveId(id);
  const detail = useSiteDetail(siteId ?? 0);
  const wallet = useWallet();
  const runner = useTxRunner();
  const [newUrl, setNewUrl] = useState("");
  const [urlError, setUrlError] = useState<string | null>(null);

  if (siteId === null) {
    return (
      <>
        <p className="kicker">Site</p>
        <h1 className="page-title">Not a valid site ID</h1>
        <EmptyState title="Site IDs are positive whole numbers.">
          <p>
            <a href={href("registry")}>Browse the site registry</a>.
          </p>
        </EmptyState>
      </>
    );
  }
  if (detail.loading) {
    return <LoadingState what={`Reading site #${siteId}, its URL revisions, and every audit.`} />;
  }
  if (detail.error) {
    return <ErrorState title="Could not read that site" error={detail.error} onRetry={detail.reload} />;
  }
  const site = detail.data?.site;
  if (!site || !detail.data) {
    return (
      <>
        <p className="kicker">Site #{siteId}</p>
        <h1 className="page-title">No such site</h1>
        <EmptyState title="The contract has no site with that ID.">
          <p>
            <a href={href("registry")}>Browse the site registry</a>.
          </p>
        </EmptyState>
      </>
    );
  }
  const { audits, revisions, latest } = detail.data;
  const isOwner = isSameAddress(site.owner, wallet.account);

  function runAudit() {
    if (!site) return;
    runner.run({
      title: `Audit site #${site.id}`,
      functionName: "audit_site",
      args: [site.id],
      review: {
        action: `Run an accessibility audit of site #${site.id}`,
        rows: [
          ["Site", `#${site.id} ${site.name}`],
          ["Page URL", site.url],
          [
            "What happens",
            "Validators fetch this page contract-side, extract its semantic skeleton, and must agree exactly on the barrier categories, signal counts, and evidence fingerprint. The sealed audit joins the public ledger under its own audit ID.",
          ],
        ],
      },
      snapshot: async () => {
        const before = await fetchAuditsForSite(site.id, true);
        return new Set(before.map((a) => Number(a.audit_id)));
      },
      correlate: async (receipt, preAuditIds) => {
        const after = await fetchAuditsForSite(site.id, true);
        const { record, method, ambiguous } = correlateAudit({
          receiptAuditId: extractAuditIdFromReceipt(receipt),
          auditsForSite: after,
          preAuditIds,
        });
        detail.reload();
        if (!record) {
          return {
            ok: false,
            body: (
              <p>
                The transaction finalized but no new audit could be correlated exactly. Check
                this site's audit history below before retrying.
              </p>
            ),
          };
        }
        return {
          ok: true,
          body: (
            <p>
              Audit #{record.audit_id} sealed and read back by ID ({method}
              {ambiguous ? "; concurrent audits make this the newest match" : ""}):{" "}
              <strong>{record.severity}</strong>.{" "}
              <a href={auditHref(record.audit_id)}>Open audit #{record.audit_id}</a>.
            </p>
          ),
        };
      },
    });
  }

  function toggleActive() {
    if (!site) return;
    const next = !site.active;
    runner.run({
      title: next ? `Resume site #${site.id}` : `Pause site #${site.id}`,
      functionName: "set_active",
      args: [site.id, next],
      review: {
        action: next ? "Resume this site" : "Pause this site",
        rows: [
          ["Site", `#${site.id} ${site.name}`],
          ["New status", next ? "Active — audits can run" : "Paused — audits are refused"],
        ],
      },
      snapshot: async () => site.active,
      correlate: async () => {
        const after = await fetchSite(site.id, true);
        detail.reload();
        if (isContractError(after) || after.active !== next) {
          return { ok: false, body: <p>Finalized, but the site status did not read back as expected.</p> };
        }
        return {
          ok: true,
          body: <p>Site #{site.id} is now {next ? "active" : "paused"}, read back from chain.</p>,
        };
      },
    });
  }

  function submitUrl(event: FormEvent) {
    event.preventDefault();
    if (!site) return;
    const trimmed = newUrl.trim();
    const error = validateUrl(trimmed);
    setUrlError(error);
    if (error) return;
    if (trimmed === site.url) {
      setUrlError("That is already the current URL.");
      return;
    }
    runner.run({
      title: `Update URL of site #${site.id}`,
      functionName: "update_url",
      args: [site.id, trimmed],
      review: {
        action: "Point this site at a new page URL",
        rows: [
          ["Site", `#${site.id} ${site.name}`],
          ["Current URL", site.url],
          ["New URL", trimmed],
          [
            "What happens",
            "The current URL is archived as a revision; past audits keep the URL they judged. The last-verdict fields reset until a new audit runs.",
          ],
        ],
      },
      snapshot: async () => site.url_revision,
      correlate: async (_receipt, preRevision) => {
        const after = await fetchSite(site.id, true);
        detail.reload();
        if (isContractError(after) || after.url !== trimmed || after.url_revision !== preRevision + 1) {
          return { ok: false, body: <p>Finalized, but the updated URL did not read back as expected.</p> };
        }
        setNewUrl("");
        return {
          ok: true,
          body: (
            <p>
              Site #{site.id} now points at the new URL (revision {after.url_revision}), read
              back from chain.
            </p>
          ),
        };
      },
    });
  }

  return (
    <>
      <p className="kicker">Site #{site.id}</p>
      <h1 className="page-title">{site.name}</h1>
      <p className="mono break">
        <a href={site.url} target="_blank" rel="noopener noreferrer">
          {site.url}
        </a>
      </p>
      <p>
        {site.audits > 0 ? (
          <SeverityBadge severity={site.last_severity} />
        ) : (
          <span className="badge badge-none">Not audited yet</span>
        )}{" "}
        <span className="small">
          {site.active ? "Active" : "Paused by owner"} · {site.audits} audit
          {site.audits === 1 ? "" : "s"} · URL revision {site.url_revision}
        </span>
      </p>
      {site.audits > 0 ? (
        <>
          <CategoryChips categories={site.last_categories} />
          <p>
            {site.last_summary}{" "}
            <span className="small">(advisory summary from the latest audit)</span>
          </p>
        </>
      ) : null}
      <dl className="record">
        <dt>Owner</dt>
        <dd className="mono break">
          {site.owner} <CopyButton text={site.owner} label="Copy owner" />
          {isOwner ? " (you)" : ""}
        </dd>
        <dt>Latest audit</dt>
        <dd>
          {latest ? (
            <a href={auditHref(latest.audit_id)}>
              Audit #{latest.audit_id} — {latest.severity}
            </a>
          ) : (
            "None yet"
          )}
        </dd>
      </dl>

      <section aria-labelledby="run-audit">
        <h2 id="run-audit" className="section-title">
          Run an audit
        </h2>
        {!wallet.account ? (
          <p className="notice">
            <strong>Connect your wallet first</strong> with the Connect Wallet button above.
            Anyone may audit any active site; the verdict is attributed to the wallet that ran
            it. Submitting never connects or signs by itself.
          </p>
        ) : null}
        <p>
          Validators fetch the stored URL themselves — no evidence is supplied by you — and
          must agree exactly before anything is sealed. A page that cannot be fetched, or that
          exceeds the evidence caps, produces no verdict and leaves state unchanged.
        </p>
        <button
          type="button"
          className="btn btn-primary"
          disabled={runner.running || !site.active}
          onClick={runAudit}
        >
          {site.active ? "Review and run audit" : "Site is paused"}
        </button>
        <TxPanel
          tx={runner.tx}
          pending={runner.pending}
          onConfirm={runner.confirm}
          onCancel={runner.cancel}
        />
      </section>

      {isOwner ? (
        <section aria-labelledby="owner-controls">
          <h2 id="owner-controls" className="section-title">
            Owner controls
          </h2>
          <p>
            <button type="button" className="btn" disabled={runner.running} onClick={toggleActive}>
              {site.active ? "Review and pause site" : "Review and resume site"}
            </button>
          </p>
          <form className="form" onSubmit={submitUrl} noValidate>
            <div className="field">
              <label htmlFor="site-new-url">New page URL</label>
              <input
                id="site-new-url"
                type="url"
                value={newUrl}
                maxLength={500}
                onChange={(e) => setNewUrl(e.target.value)}
                placeholder="https://example.org/new-page"
                aria-describedby={urlError ? "site-new-url-error" : undefined}
                aria-invalid={urlError ? true : undefined}
              />
              {urlError ? (
                <p className="field-error" id="site-new-url-error" role="alert">
                  {urlError}
                </p>
              ) : null}
            </div>
            <button type="submit" className="btn" disabled={runner.running}>
              Review URL update
            </button>
          </form>
        </section>
      ) : (
        <p className="small">
          Owner controls (pause, URL update) belong to {shortHex(site.owner)} and are enforced
          on-chain.
        </p>
      )}

      <section aria-labelledby="url-revisions">
        <h2 id="url-revisions" className="section-title">
          URL revisions
        </h2>
        <ul className="revision-list">
          {revisions.map((rev) => (
            <li key={rev.revision}>
              Revision {rev.revision}: <span className="mono break">{rev.url}</span>
              {rev.current ? " (current)" : ` — replaced by ${shortHex(rev.replaced_by)}`}
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="audit-history">
        <h2 id="audit-history" className="section-title">
          Audit history
        </h2>
        {audits.length === 0 ? (
          <EmptyState title="No audits yet for this site.">
            <p>Run the first audit above; it will appear here under its own audit ID.</p>
          </EmptyState>
        ) : (
          <div className="card-grid">
            {[...audits].reverse().map((audit) => (
              <AuditCard key={audit.audit_id} audit={audit} />
            ))}
          </div>
        )}
      </section>
    </>
  );
}
