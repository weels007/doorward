/** Wayfinding-signage shell: skip link first, labelled navigation,
 * current page marked for assistive technology, not colour alone. */

import type { ReactNode } from "react";
import { useWallet } from "../hooks/useWallet";
import { CONTRACT_ADDRESS, DEPLOYMENT_LABEL, IS_DEPLOYED } from "../lib/genlayer";
import { href, type Route } from "../lib/router";
import { navActiveName } from "../lib/rules";
import { explorerAddress } from "../lib/wallet";
import { ConnectButton } from "./ConnectButton";
import { DoorMark } from "./DoorMark";

const NAV: Array<[Route["name"], string, string]> = [
  ["landing", "", "Home"],
  ["registry", "registry", "Site registry"],
  ["ledger", "ledger", "Audit ledger"],
  ["register", "register", "Register a site"],
  ["lookup", "lookup", "Verdict lookup"],
  ["consensus", "consensus", "How consensus works"],
];

export function Layout({ route, children }: { route: Route; children: ReactNode }) {
  const wallet = useWallet();
  const activeNav = navActiveName(route.name);
  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <header className="masthead">
        <div className="masthead-inner">
          <a className="brand" href={href("")} aria-label="Doorward home">
            <DoorMark size={44} />
            <span>
              <span className="brand-name">DOORWARD</span>
              <span className="brand-tag">Can everyone get in?</span>
            </span>
          </a>
          <ConnectButton />
        </div>
        <nav className="main-nav" aria-label="Main">
          <ul>
            {NAV.map(([name, path, label]) => (
              <li key={name}>
                <a
                  href={href(path)}
                  aria-current={activeNav === name ? "page" : undefined}
                  className={activeNav === name ? "is-current" : undefined}
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="tactile-strip" aria-hidden="true" />
      </header>

      {wallet.wrongChain ? (
        <div className="banner" role="alert">
          <p>
            Your wallet is on chain {wallet.chainId}. Doorward writes need GenLayer Studionet
            (chain 61999). Reads stay open either way.
          </p>
          <button type="button" className="btn btn-small" onClick={() => void wallet.switchChain()}>
            Switch to Studionet
          </button>
        </div>
      ) : null}
      {!IS_DEPLOYED ? (
        <div className="banner" role="alert">
          <p>This build has no deployed Doorward address yet, so chain reads are disabled.</p>
        </div>
      ) : null}

      <main id="main" className="main" tabIndex={-1}>
        {children}
      </main>

      <footer className="footer">
        <div className="tactile-strip" aria-hidden="true" />
        <p>
          Doorward is public verdict infrastructure: consensus-bound accessibility barrier
          verdicts anyone can read. It is not a WCAG conformance claim, not legal advice, and
          not a substitute for manual testing with assistive technology. The contract holds no
          funds.
        </p>
        <p className="small">
          {DEPLOYMENT_LABEL}:{" "}
          <a
            className="mono"
            href={explorerAddress(CONTRACT_ADDRESS)}
            target="_blank"
            rel="noopener noreferrer"
          >
            {CONTRACT_ADDRESS}
          </a>{" "}
          ·{" "}
          <a href="https://github.com/weels007/doorward" target="_blank" rel="noopener noreferrer">
            Source on GitHub
          </a>
        </p>
      </footer>
    </div>
  );
}
