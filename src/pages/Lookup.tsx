import { useMemo, useState, type FormEvent } from "react";
import { AuditCard, SiteCard } from "../components/Records";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useAudits, useSites } from "../hooks/useRegistry";
import { CONTRACT_ADDRESS } from "../lib/genlayer";
import { lookupSites } from "../lib/rules";
import { href } from "../lib/router";

/**
 * The integration surface: given a URL, host, or name, show every matching
 * registered site with its latest sealed audit — the same read a wallet,
 * procurement checklist, or accessibility statement can make against the
 * contract directly (get_latest_audit per site).
 */
export function LookupPage({ initialQuery }: { initialQuery: string }) {
  const sites = useSites();
  const audits = useAudits();
  const [input, setInput] = useState(initialQuery);
  const [query, setQuery] = useState(initialQuery);

  const matches = useMemo(
    () => (sites.data && query ? lookupSites(sites.data, query) : []),
    [sites.data, query],
  );
  const latestBySite = useMemo(() => {
    const map = new Map<number, NonNullable<typeof audits.data>[number]>();
    for (const audit of audits.data ?? []) {
      map.set(audit.site_id, audit);
    }
    return map;
  }, [audits.data]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setQuery(input.trim());
  }

  const loading = sites.loading || audits.loading;
  const error = sites.error ?? audits.error;

  return (
    <>
      <p className="kicker">Verdict lookup</p>
      <h1 className="page-title">Check a doorway before you trust the badge</h1>
      <p className="lede">
        Search the public record by page URL, host, or site name. Every match is shown with
        its latest sealed audit — nothing is silently picked for you. The same verdict is
        readable directly from the contract at{" "}
        <span className="mono break">{CONTRACT_ADDRESS}</span> via{" "}
        <span className="mono">get_latest_audit(site_id)</span>, so an accessibility statement,
        procurement checklist, or wallet can cite the audit ID instead of a self-issued claim.
      </p>

      <form className="form" onSubmit={onSubmit}>
        <div className="field">
          <label htmlFor="lookup-query">URL, host, or site name</label>
          <input
            id="lookup-query"
            type="search"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="e.g. w3.org or https://www.w3.org/WAI/demos/bad/before/home.html"
          />
        </div>
        <button type="submit" className="btn btn-primary">
          Look up verdict
        </button>
      </form>

      {loading ? (
        <LoadingState what="Reading the registry and ledger from the contract." />
      ) : error ? (
        <ErrorState
          title="Could not read the record"
          error={error}
          onRetry={() => {
            sites.reload();
            audits.reload();
          }}
        />
      ) : !query ? (
        <EmptyState title="Enter a URL, host, or name to search the record.">
          <p>
            Or <a href={href("registry")}>browse every registered site</a>.
          </p>
        </EmptyState>
      ) : matches.length === 0 ? (
        <EmptyState title="No registered site matches that search.">
          <p>
            Absence from Doorward is not a verdict either way.{" "}
            <a href={href("register")}>Register the site</a> and run an audit to put it on the
            record.
          </p>
        </EmptyState>
      ) : (
        <div className="lookup-results">
          <p className="small" role="status">
            {matches.length} matching site{matches.length === 1 ? "" : "s"}.
          </p>
          {matches.map((site) => {
            const latest = latestBySite.get(site.id);
            return (
              <div key={site.id} className="lookup-match">
                <SiteCard site={site} />
                {latest ? (
                  <AuditCard audit={latest} />
                ) : (
                  <p className="small">Registered, but no audit has sealed yet.</p>
                )}
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}
