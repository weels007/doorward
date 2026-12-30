import { useState, type FormEvent } from "react";
import { TxPanel, useTxRunner } from "../components/TxPanel";
import { useWallet } from "../hooks/useWallet";
import { fetchAllSites } from "../lib/genlayer";
import { correlateSite, validateSiteInput } from "../lib/rules";
import { href, siteHref } from "../lib/router";

export function RegisterPage() {
  const wallet = useWallet();
  const runner = useTxRunner();
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [errors, setErrors] = useState<Partial<Record<"name" | "url", string>>>({});

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const { errors: nextErrors, value } = validateSiteInput({ name, url });
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;
    runner.run({
      title: "Register site",
      functionName: "register_site",
      args: [value.name, value.url],
      review: {
        action: "Register a new site",
        rows: [
          ["Site name", value.name],
          ["Page URL", value.url],
          ["What happens", "The site joins the public registry. No audit runs yet; anyone can run one afterwards."],
        ],
      },
      snapshot: async () => {
        const sites = await fetchAllSites(true);
        return new Set(sites.map((s) => Number(s.id)));
      },
      correlate: async (_receipt, preSiteIds, account) => {
        const sites = await fetchAllSites(true);
        const { record, method, ambiguous } = correlateSite({
          sites,
          preSiteIds,
          owner: account,
          url: value.url,
        });
        if (!record) {
          return {
            ok: false,
            body: (
              <p>
                The transaction finalized but the new site could not be correlated exactly.
                Check the <a href={href("registry")}>registry</a> before retrying, so you do not
                register twice.
              </p>
            ),
          };
        }
        return {
          ok: true,
          body: (
            <p>
              Site #{record.id} registered and read back from chain ({method}
              {ambiguous ? "; concurrent registrations make this the newest match" : ""}).{" "}
              <a href={siteHref(record.id)}>Open site #{record.id}</a> to run its first audit.
            </p>
          ),
        };
      },
    });
  }

  return (
    <>
      <p className="kicker">Register a site</p>
      <h1 className="page-title">Put a doorway on the record</h1>
      <p className="lede">
        Registration commits a public page URL under your wallet. The name is a label for
        humans only — it is never shown to the validators, so it cannot steer a verdict.
        Audits fetch the stored URL contract-side; nobody supplies evidence.
      </p>
      {!wallet.account ? (
        <p className="notice">
          <strong>Connect your wallet first</strong> with the Connect Wallet button above.
          Submitting this form never connects or signs by itself.
        </p>
      ) : null}
      <form className="form" onSubmit={onSubmit} noValidate>
        <div className="field">
          <label htmlFor="register-name">Site name</label>
          <input
            id="register-name"
            type="text"
            value={name}
            maxLength={120}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. CityLights home page"
            aria-describedby={errors.name ? "register-name-error" : undefined}
            aria-invalid={errors.name ? true : undefined}
          />
          {errors.name ? (
            <p className="field-error" id="register-name-error" role="alert">
              {errors.name}
            </p>
          ) : null}
        </div>
        <div className="field">
          <label htmlFor="register-url">Public page URL</label>
          <input
            id="register-url"
            type="url"
            value={url}
            maxLength={500}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://example.org/"
            aria-describedby={errors.url ? "register-url-error" : "register-url-hint"}
            aria-invalid={errors.url ? true : undefined}
          />
          <p className="small" id="register-url-hint">
            Public http(s) page, no credentials, no # fragment. Pages whose semantic skeleton
            exceeds the evidence caps are refused at audit time rather than judged from a
            partial copy.
          </p>
          {errors.url ? (
            <p className="field-error" id="register-url-error" role="alert">
              {errors.url}
            </p>
          ) : null}
        </div>
        <button type="submit" className="btn btn-primary" disabled={runner.running}>
          Review registration
        </button>
      </form>
      <TxPanel
        tx={runner.tx}
        pending={runner.pending}
        onConfirm={runner.confirm}
        onCancel={runner.cancel}
      />
    </>
  );
}
