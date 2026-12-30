import { CATEGORY_LABELS, CATEGORY_WCAG } from "../lib/format";
import { CONTRACT_ADDRESS } from "../lib/genlayer";
import { href } from "../lib/router";
import { CATEGORIES } from "../lib/types";

export function ConsensusPage() {
  return (
    <>
      <p className="kicker">How consensus works</p>
      <h1 className="page-title">A verdict nobody issued themselves</h1>
      <p className="lede">
        Accessibility claims are usually self-issued: a badge, a statement, a vendor scan the
        site paid for. Doorward replaces that with a judgment independent validators must
        agree on, bound to evidence they fetched themselves.
      </p>

      <section aria-labelledby="steps">
        <h2 id="steps" className="section-title">
          What happens in an audit
        </h2>
        <ol className="steps">
          <li>
            <strong>Fetch.</strong> The leader and every validator independently fetch the
            site's stored URL as rendered HTML, contract-side. Nobody supplies evidence, and
            the registered site name is never shown to the model.
          </li>
          <li>
            <strong>Extract.</strong> Identical deterministic code reduces the page to its
            semantic skeleton: landmarks, headings in order,
            every image with its alt status, every link with its text, every form control
            with its label status — plus signal counts (images missing alt, empty-text links,
            unlabelled controls).
          </li>
          <li>
            <strong>Judge.</strong> Each validator's model applies the same fixed rubric to
            that skeleton: flag a category only when a clear barrier instance is visible.
            Filename alt text counts; empty decorative alt does not. “Click here” counts;
            multiple h1 headings do not. A placeholder alone is not a form label.
          </li>
          <li>
            <strong>Agree exactly.</strong> A custom validator re-derives the whole judgment
            and accepts the leader only if the category set, the signal counts, and the
            sha256 fingerprint of the skeleton all match exactly. Severity is then derived in
            contract code from the category count — one MINOR, two SERIOUS, three or more
            CRITICAL — so it cannot drift between validators. Malformed or contradictory
            model output is rejected deterministically and consensus rotates.
          </li>
          <li>
            <strong>Seal.</strong> The audit is appended under its own audit ID with the exact
            URL and revision judged, indexed per site, and read back by ID. The summary text
            is advisory and explicitly not consensus-bound.
          </li>
        </ol>
      </section>

      <section aria-labelledby="categories">
        <h2 id="categories" className="section-title">
          The four categories
        </h2>
        <ul className="category-list">
          {CATEGORIES.map((c) => (
            <li key={c}>
              <strong>{CATEGORY_LABELS[c]}</strong>
              <span className="small"> — {CATEGORY_WCAG[c]}</span>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="limits">
        <h2 id="limits" className="section-title">
          Honest limits
        </h2>
        <ul>
          <li>
            Doorward judges semantic barriers visible in rendered HTML structure. It does not
            test keyboard operability, focus order, colour contrast, motion, target size, or
            assistive-technology behaviour. Automated scanners (axe, Lighthouse) cover some of
            those mechanically; manual testing covers the rest. Doorward's gap is the semantic
            judgment in between, as a neutral public record.
          </li>
          <li>
            A “no clear barriers” verdict is not a WCAG conformance claim, not legal advice,
            and not a certification. It says: on this date, validators agreed no clear barrier
            was visible in these four categories on this page skeleton.
          </li>
          <li>
            Pages that cannot be fetched, or whose skeleton exceeds the evidence caps, produce
            no verdict at all — never a verdict from a partial page. State is unchanged and
            the audit can be retried.
          </li>
          <li>
            The contract holds no funds, escrows nothing, and pays nothing out. Anyone can
            audit any active site; only the owner can pause it or move its URL, and URL
            history is archived, never rewritten.
          </li>
        </ul>
        <p>
          Contract: <span className="mono break">{CONTRACT_ADDRESS}</span> on GenLayer
          Studionet. <a href={href("lookup")}>Look up a verdict</a> or{" "}
          <a href={href("register")}>register a site</a>.
        </p>
      </section>
    </>
  );
}
