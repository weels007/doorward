import { useMemo, useState } from "react";
import { SiteCard } from "../components/Records";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useSites } from "../hooks/useRegistry";
import { useWallet } from "../hooks/useWallet";
import { filterSites } from "../lib/rules";
import { href } from "../lib/router";
import { SEVERITIES } from "../lib/types";

export function RegistryPage() {
  const sites = useSites();
  const wallet = useWallet();
  const [query, setQuery] = useState("");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [mine, setMine] = useState(false);

  const filtered = useMemo(
    () =>
      sites.data
        ? filterSites(sites.data, { query, severity, status, mine }, wallet.account)
        : [],
    [sites.data, query, severity, status, mine, wallet.account],
  );

  return (
    <>
      <p className="kicker">Site registry</p>
      <h1 className="page-title">Every registered doorway</h1>
      <p className="lede">
        All sites on the contract, read live and in full. Filter by last verdict severity,
        status, or ownership. Anyone can audit any active site — the verdict belongs to the
        public record, not to whoever asked.
      </p>

      <form
        className="filters"
        onSubmit={(e) => e.preventDefault()}
        aria-label="Filter sites"
      >
        <div className="field">
          <label htmlFor="site-query">Search name, URL, owner, or #id</label>
          <input
            id="site-query"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. citylights or w3.org"
          />
        </div>
        <div className="field">
          <label htmlFor="site-severity">Last severity</label>
          <select id="site-severity" value={severity} onChange={(e) => setSeverity(e.target.value)}>
            <option value="">Any severity</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="site-status">Status</label>
          <select id="site-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Active and paused</option>
            <option value="active">Active only</option>
            <option value="paused">Paused only</option>
          </select>
        </div>
        <div className="field field-check">
          <label htmlFor="site-mine">
            <input
              id="site-mine"
              type="checkbox"
              checked={mine}
              onChange={(e) => setMine(e.target.checked)}
            />{" "}
            Only sites I own
          </label>
        </div>
      </form>

      {sites.loading ? (
        <LoadingState what="Reading every registered site from the contract." />
      ) : sites.error ? (
        <ErrorState title="Could not read the registry" error={sites.error} onRetry={sites.reload} />
      ) : sites.data && sites.data.length === 0 ? (
        <EmptyState title="No sites registered yet.">
          <p>
            <a href={href("register")}>Register the first site</a> to open the record.
          </p>
        </EmptyState>
      ) : filtered.length === 0 ? (
        <EmptyState title="No sites match those filters.">
          <p>Clear a filter, or register the site you are looking for.</p>
        </EmptyState>
      ) : (
        <>
          <p className="small" role="status">
            Showing {filtered.length} of {sites.data?.length ?? 0} sites.
          </p>
          <div className="card-grid">
            {filtered.map((site) => (
              <SiteCard key={site.id} site={site} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
