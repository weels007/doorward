import { useMemo, useState } from "react";
import { AuditCard } from "../components/Records";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useAudits } from "../hooks/useRegistry";
import { filterAudits } from "../lib/rules";
import { href } from "../lib/router";
import { SEVERITIES } from "../lib/types";

export function LedgerPage() {
  const audits = useAudits();
  const [query, setQuery] = useState("");
  const [severity, setSeverity] = useState("");
  const [barriers, setBarriers] = useState("");

  const filtered = useMemo(
    () =>
      audits.data
        ? filterAudits([...audits.data].reverse(), { query, severity, barriers })
        : [],
    [audits.data, query, severity, barriers],
  );

  return (
    <>
      <p className="kicker">Audit ledger</p>
      <h1 className="page-title">Every sealed verdict</h1>
      <p className="lede">
        The append-only public record, newest first, read live and in full. Each audit keeps
        the exact URL and revision it judged, the consensus-bound categories and signal counts,
        and the fingerprint of the page skeleton the validators agreed on.
      </p>

      <form className="filters" onSubmit={(e) => e.preventDefault()} aria-label="Filter audits">
        <div className="field">
          <label htmlFor="audit-query">Search URL, category, auditor, or #id</label>
          <input
            id="audit-query"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. image_alt_text or w3.org"
          />
        </div>
        <div className="field">
          <label htmlFor="audit-severity">Severity</label>
          <select id="audit-severity" value={severity} onChange={(e) => setSeverity(e.target.value)}>
            <option value="">Any severity</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="audit-barriers">Outcome</label>
          <select id="audit-barriers" value={barriers} onChange={(e) => setBarriers(e.target.value)}>
            <option value="">Barriers and clear</option>
            <option value="barriers">Clear barriers found</option>
            <option value="none">No clear barriers</option>
          </select>
        </div>
      </form>

      {audits.loading ? (
        <LoadingState what="Reading every sealed audit from the contract." />
      ) : audits.error ? (
        <ErrorState title="Could not read the ledger" error={audits.error} onRetry={audits.reload} />
      ) : audits.data && audits.data.length === 0 ? (
        <EmptyState title="No audits sealed yet.">
          <p>
            <a href={href("registry")}>Open a registered site</a> and run its first audit.
          </p>
        </EmptyState>
      ) : filtered.length === 0 ? (
        <EmptyState title="No audits match those filters.">
          <p>Clear a filter to see the whole ledger.</p>
        </EmptyState>
      ) : (
        <>
          <p className="small" role="status">
            Showing {filtered.length} of {audits.data?.length ?? 0} audits.
          </p>
          <div className="card-grid">
            {filtered.map((audit) => (
              <AuditCard key={audit.audit_id} audit={audit} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
