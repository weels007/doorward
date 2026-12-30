import { DoorScene } from "../components/DoorScene";
import { AuditCard } from "../components/Records";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useLedgerStats } from "../hooks/useRegistry";
import { CATEGORY_LABELS, CATEGORY_WCAG } from "../lib/format";
import { href } from "../lib/router";
import { CATEGORIES } from "../lib/types";

export function LandingPage() {
  const stats = useLedgerStats();
  return (
    <>
      <section className="hero hero-split">
        <div className="hero-copy">
        <p className="kicker">Public accessibility verdicts · GenLayer Studionet</p>
        <h1 className="hero-title">
          Can everyone
          <br />
          get in?
        </h1>
        <p className="lede">
          Doorward is a public record of accessibility barrier verdicts for web pages. Register
          a page, and GenLayer validators independently fetch it, extract its semantic skeleton
          — headings, image alt text, link text, form labels,  and
          must agree exactly on which barrier categories are present before a verdict is sealed
          on-chain. Site owners and agencies get a verdict they did not issue themselves;
          procurement teams and users get a record they can check instead of a badge they have
          to trust.
        </p>
        <div className="hero-cta">
          <a className="btn btn-primary" href={href("register")}>
            Register a site
          </a>
          <a className="btn" href={href("lookup")}>
            Look up a verdict
          </a>
          <a className="btn" href={href("consensus")}>
            How consensus works
          </a>
        </div>
        </div>
        <DoorScene />
      </section>

      <section aria-labelledby="live-heading">
        <h2 id="live-heading" className="section-title">
          The record so far
        </h2>
        {stats.loading ? (
          <LoadingState what="Counting registered sites and sealed audits from the contract." />
        ) : stats.error ? (
          <ErrorState title="Could not read the contract" error={stats.error} onRetry={stats.reload} />
        ) : stats.data ? (
          <>
            <ul className="stat-row">
              <li>
                <strong>{stats.data.siteCount}</strong> registered sites
              </li>
              <li>
                <strong>{stats.data.auditCount}</strong> sealed audits
              </li>
              <li>
                <strong>{stats.data.barrierCount}</strong> audits with clear barriers
              </li>
              <li>
                <strong>{stats.data.severeCount}</strong> serious or critical
              </li>
            </ul>
            {stats.data.latestAudits.length > 0 ? (
              <div className="card-grid">
                {stats.data.latestAudits.map((audit) => (
                  <AuditCard key={audit.audit_id} audit={audit} />
                ))}
              </div>
            ) : (
              <EmptyState title="No audits sealed yet.">
                <p>
                  <a href={href("register")}>Register the first site</a> and run its first audit.
                </p>
              </EmptyState>
            )}
          </>
        ) : null}
      </section>

      <section aria-labelledby="categories-heading">
        <h2 id="categories-heading" className="section-title">
          Four barrier categories, judged semantically
        </h2>
        <p>
          Automated scanners check whether an alt attribute exists; they cannot tell whether it
          says anything. Doorward judges meaning — filename alt text, “click here” links,
          placeholder-only form fields — and binds that judgment to validator consensus and a
          fingerprint of the exact page skeleton judged. Severity is derived in contract code
          from the number of categories flagged: one is MINOR, two SERIOUS, three or more
          CRITICAL.
        </p>
        <ul className="category-list">
          {CATEGORIES.map((c) => (
            <li key={c}>
              <strong>{CATEGORY_LABELS[c]}</strong>
              <span className="small"> — {CATEGORY_WCAG[c]}</span>
            </li>
          ))}
        </ul>
        <p className="small">
          Honest limits: Doorward judges the semantic barriers visible in rendered HTML
          structure. It does not test keyboard operability, focus order, colour contrast,
          motion, or assistive-technology behaviour, and a “no clear barriers” verdict is not a
          WCAG conformance claim or legal certification.
        </p>
      </section>
    </>
  );
}
