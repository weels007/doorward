/**
 * Data hooks over the contract views. Every hook reads live from chain;
 * there is no local or placeholder data anywhere in the app. `reload`
 * re-reads fresh, bypassing the short read cache in lib/genlayer.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchAllAudits,
  fetchAllSites,
  fetchAuditById,
  fetchAuditCount,
  fetchAuditsForSite,
  fetchLatestAudit,
  fetchSite,
  fetchSiteCount,
  fetchUrlRevisions,
} from "../lib/genlayer";
import { isContractError, type Audit, type Site, type UrlRevision } from "../lib/types";

export interface AsyncState<T> {
  data: T | null;
  loading: boolean;
  error: unknown;
  reload: () => void;
}

function useAsync<T>(load: (fresh: boolean) => Promise<T>, deps: unknown[]): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [nonce, setNonce] = useState(0);
  const loadRef = useRef(load);
  loadRef.current = load;

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    loadRef
      .current(nonce > 0)
      .then((value) => {
        if (cancelled) return;
        setData(value);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err);
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { data, loading, error, reload };
}

export function useSites(): AsyncState<Site[]> {
  return useAsync((fresh) => fetchAllSites(fresh), []);
}

export function useAudits(): AsyncState<Audit[]> {
  return useAsync((fresh) => fetchAllAudits(fresh), []);
}

export interface LedgerStats {
  siteCount: number;
  auditCount: number;
  barrierCount: number;
  severeCount: number;
  latestAudits: Audit[];
}

export function useLedgerStats(): AsyncState<LedgerStats> {
  return useAsync(async (fresh) => {
    const [siteCount, auditCount, audits] = await Promise.all([
      fetchSiteCount(fresh),
      fetchAuditCount(fresh),
      fetchAllAudits(fresh),
    ]);
    return {
      siteCount,
      auditCount,
      barrierCount: audits.filter((a) => a.barriers_found).length,
      severeCount: audits.filter((a) => a.severity === "SERIOUS" || a.severity === "CRITICAL").length,
      latestAudits: audits.slice(-6).reverse(),
    };
  }, []);
}

export interface SiteDetail {
  site: Site | null;
  revisions: UrlRevision[];
  audits: Audit[];
  latest: Audit | null;
}

export function useSiteDetail(siteId: number): AsyncState<SiteDetail> {
  return useAsync(
    async (fresh) => {
      const site = await fetchSite(siteId, fresh);
      if (isContractError(site)) {
        return { site: null, revisions: [], audits: [], latest: null };
      }
      const [revisions, audits] = await Promise.all([
        fetchUrlRevisions(siteId, fresh),
        fetchAuditsForSite(siteId, fresh),
      ]);
      return {
        site,
        revisions: Array.isArray(revisions) ? revisions : [],
        audits,
        latest: audits.length > 0 ? audits[audits.length - 1] : null,
      };
    },
    [siteId],
  );
}

export function useAuditDetail(auditId: number): AsyncState<Audit | null> {
  return useAsync(
    async (fresh) => {
      const audit = await fetchAuditById(auditId, fresh);
      return isContractError(audit) ? null : audit;
    },
    [auditId],
  );
}

export async function fetchLatestAuditOrNull(siteId: number): Promise<Audit | null> {
  const latest = await fetchLatestAudit(siteId);
  return isContractError(latest) ? null : latest;
}
