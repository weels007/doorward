import { useEffect } from "react";
import { Layout } from "./components/Layout";
import { EmptyState } from "./components/States";
import { href, useRoute, type Route } from "./lib/router";
import { AuditDetailPage } from "./pages/AuditDetail";
import { ConsensusPage } from "./pages/Consensus";
import { LandingPage } from "./pages/Landing";
import { LedgerPage } from "./pages/Ledger";
import { LookupPage } from "./pages/Lookup";
import { RegisterPage } from "./pages/Register";
import { RegistryPage } from "./pages/Registry";
import { SiteDetailPage } from "./pages/SiteDetail";

const TITLES: Record<Route["name"], string> = {
  landing: "Doorward — can everyone get in?",
  registry: "Site Registry — Doorward",
  site: "Site — Doorward",
  ledger: "Audit Ledger — Doorward",
  audit: "Audit — Doorward",
  register: "Register a Site — Doorward",
  lookup: "Verdict Lookup — Doorward",
  consensus: "How Consensus Works — Doorward",
  notfound: "No such doorway — Doorward",
};

export default function App() {
  const route = useRoute();

  useEffect(() => {
    document.title = TITLES[route.name];
  }, [route.name]);

  return (
    <Layout route={route}>
      {route.name === "landing" ? <LandingPage /> : null}
      {route.name === "registry" ? <RegistryPage /> : null}
      {route.name === "site" ? <SiteDetailPage id={route.id} /> : null}
      {route.name === "ledger" ? <LedgerPage /> : null}
      {route.name === "audit" ? <AuditDetailPage id={route.id} /> : null}
      {route.name === "register" ? <RegisterPage /> : null}
      {route.name === "lookup" ? <LookupPage initialQuery={route.query} /> : null}
      {route.name === "consensus" ? <ConsensusPage /> : null}
      {route.name === "notfound" ? (
        <>
          <p className="kicker">No such doorway</p>
          <h1 className="page-title">That page is not part of this building</h1>
          <EmptyState title="Nothing is registered at that route.">
            <p>
              <a href={href("registry")}>Browse the site registry</a> or{" "}
              <a href={href("ledger")}>the audit ledger</a>.
            </p>
          </EmptyState>
        </>
      ) : null}
    </Layout>
  );
}
