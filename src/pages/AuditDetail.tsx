import { AuditCard, CategoryChips, SeverityBadge } from "../components/Records";
import { CopyButton, EmptyState, ErrorState, LoadingState } from "../components/States";
import { useAuditDetail } from "../hooks/useRegistry";
import { CATEGORY_WCAG, categoryLabel } from "../lib/format";
import { auditDateLabel, normalizeCategories, parsePositiveId } from "../lib/rules";
import { href, siteHref } from "../lib/router";

export function AuditDetailPage({ id }: { id: string }) {
  const auditId = parsePositiveId(id);
  const detail = useAuditDetail(auditId ?? 0);

  if (auditId === null) {
    return (
      <>
        <p className="kicker">Audit</p>
        <h1 className="page-title">Not a valid audit ID</h1>
        <EmptyState title="Audit IDs are positive whole numbers.">
          <p>
            <a href={href("ledger")}>Browse the audit ledger</a>.
          </p>
        </EmptyState>
      </>
    );
  }
  if (detail.loading) {
    return <LoadingState what={`Reading audit #${auditId} by its exact ID.`} />;
  }
  if (detail.error) {
    return (
      <ErrorState title="Could not read that audit" error={detail.error} onRetry={detail.reload} />
    );
  }
  const audit = detail.data;
  if (!audit) {
    return (
      <>
        <p className="kicker">Audit #{auditId}</p>
        <h1 className="page-title">No such audit</h1>
        <EmptyState title="The contract has no audit with that ID.">
          <p>
            <a href={href("ledger")}>Browse the audit ledger</a>.
          </p>
        </EmptyState>
      </>
    );
  }
  const categories = normalizeCategories(audit.categories);
  return (
    <>
      <p className="kicker">
        Audit #{audit.audit_id} · site <a href={siteHref(audit.site_id)}>#{audit.site_id}</a>
      </p>
      <h1 className="page-title">
        {audit.barriers_found ? "Clear barriers found" : "No clear barriers found"}
      </h1>
      <p>
        <SeverityBadge severity={audit.severity} />
      </p>
      <AuditCard audit={audit} />

      <section aria-labelledby="audit-categories">
        <h2 id="audit-categories" className="section-title">
          Consensus-bound categories
        </h2>
        <CategoryChips categories={audit.categories} />
        {categories.length > 0 ? (
          <ul className="category-list">
            {categories.map((c) => (
              <li key={c}>
                <strong>{categoryLabel(c)}</strong>
                <span className="small"> — {CATEGORY_WCAG[c]}</span>
              </li>
            ))}
          </ul>
        ) : null}
        <p className="small">
          Validators agreed exactly on this category set, on the signal counts above, and on
          the fingerprint of the extracted page skeleton. Severity is derived in contract code
          from the category count. The summary text is advisory and not consensus-bound.
        </p>
      </section>

      <section aria-labelledby="audit-evidence">
        <h2 id="audit-evidence" className="section-title">
          Evidence record
        </h2>
        <dl className="record">
          <dt>Judged URL</dt>
          <dd className="mono break">
            <a href={audit.url} target="_blank" rel="noopener noreferrer">
              {audit.url}
            </a>{" "}
            (URL revision {audit.url_revision})
          </dd>
          <dt>Evidence fingerprint</dt>
          <dd className="mono break">
            {audit.evidence_fingerprint}{" "}
            <CopyButton text={audit.evidence_fingerprint} label="Copy fingerprint" />
          </dd>
          <dt>Audit date</dt>
          <dd>{auditDateLabel(audit)}</dd>
          <dt>Audited by</dt>
          <dd className="mono break">{audit.audited_by}</dd>
          <dt>Document</dt>
          <dd>
            {audit.html_tag_present
              ? `html tag present · lang ${audit.has_lang ? "present" : "missing"} · title ${audit.has_title ? "present" : "missing"}`
              : "document element absent from fetched markup (rendered-HTML fetch carries body markup), so lang/title are recorded, not judged"}
          </dd>
        </dl>
        <p className="small">
          This verdict covers the four semantic categories Doorward judges. It is not a WCAG
          conformance claim: keyboard operability, focus order, contrast, motion, and
          assistive-technology behaviour are outside this record.
        </p>
      </section>
    </>
  );
}
