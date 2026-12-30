/** Site and audit records, rendered as signage cards. Severity is always
 * text, never colour alone. */

import { categoryLabel, shortHex } from "../lib/format";
import { auditDateLabel, normalizeCategories, siteVerdictBadge } from "../lib/rules";
import { auditHref, siteHref } from "../lib/router";
import type { Audit, Severity, Site } from "../lib/types";
import { CopyButton } from "./States";

export function SeverityBadge({ severity }: { severity: Severity }) {
  const label =
    severity === "NONE"
      ? "No clear barriers"
      : severity === "MINOR"
        ? "Minor barriers"
        : severity === "SERIOUS"
          ? "Serious barriers"
          : "Critical barriers";
  return (
    <span className={`badge badge-${severity.toLowerCase()}`}>
      <span aria-hidden="true">{severity === "NONE" ? "●" : "▲"}</span> {label} ({severity})
    </span>
  );
}

export function NotAuditedBadge() {
  return (
    <span className="badge badge-unaudited">
      <span aria-hidden="true">○</span> Not audited yet
    </span>
  );
}

export function SiteVerdictBadgeView({ site }: { site: Site }) {
  const badge = siteVerdictBadge(site);
  return badge.kind === "unaudited" ? (
    <NotAuditedBadge />
  ) : (
    <SeverityBadge severity={badge.severity} />
  );
}

export function CategoryChips({ categories }: { categories: string[] | string }) {
  const list = normalizeCategories(categories);
  if (list.length === 0) {
    return <span className="small">No barrier categories flagged.</span>;
  }
  return (
    <ul className="chips" aria-label="Barrier categories">
      {list.map((c) => (
        <li key={c} className="chip">
          {categoryLabel(c)}
        </li>
      ))}
    </ul>
  );
}

export function SiteCard({ site }: { site: Site }) {
  return (
    <article className="card">
      <header className="card-head">
        <h3>
          <a href={siteHref(site.id)}>
            #{site.id} {site.name}
          </a>
        </h3>
        <SiteVerdictBadgeView site={site} />
      </header>
      <p className="mono small break">
        <a href={site.url} target="_blank" rel="noopener noreferrer">
          {site.url}
        </a>
      </p>
      {site.audits > 0 ? (
        <>
          <CategoryChips categories={site.last_categories} />
          <p>{site.last_summary}</p>
        </>
      ) : (
        <p>No audit has run on this site yet. Anyone can run the first one.</p>
      )}
      <p className="small">
        {site.active ? "Active" : "Paused by owner"} · {site.audits} audit
        {site.audits === 1 ? "" : "s"} · URL revision {site.url_revision} · owner{" "}
        <span className="mono" title={site.owner}>
          {shortHex(site.owner)}
        </span>
      </p>
    </article>
  );
}

export function AuditCard({ audit }: { audit: Audit }) {
  return (
    <article className="card">
      <header className="card-head">
        <h3>
          <a href={auditHref(audit.audit_id)}>Audit #{audit.audit_id}</a>{" "}
          <span className="small">
            for <a href={siteHref(audit.site_id)}>site #{audit.site_id}</a>
          </span>
        </h3>
        <SeverityBadge severity={audit.severity} />
      </header>
      <p className="mono small break">{audit.url}</p>
      <CategoryChips categories={audit.categories} />
      <p>
        {audit.summary}{" "}
        <span className="small">(advisory summary — the categories and counts are the consensus-bound record)</span>
      </p>
      <p className="small">
        {audit.images_missing_alt}/{audit.images_total} images missing alt ·{" "}
        {audit.links_empty_text}/{audit.links_total} links with no text ·{" "}
        {audit.controls_unlabelled}/{audit.controls_total} controls unlabelled ·{" "}
        {audit.headings_total} headings
        {audit.html_tag_present
          ? ` · lang ${audit.has_lang ? "present" : "missing"} · title ${audit.has_title ? "present" : "missing"}`
          : " · document element not in fetched markup"}
      </p>
      <p className="small">Audit date: {auditDateLabel(audit)}</p>
      <p className="small mono break">
        evidence {shortHex(audit.evidence_fingerprint, 12, 8)}{" "}
        <CopyButton text={audit.evidence_fingerprint} label="Copy fingerprint" />
      </p>
    </article>
  );
}
