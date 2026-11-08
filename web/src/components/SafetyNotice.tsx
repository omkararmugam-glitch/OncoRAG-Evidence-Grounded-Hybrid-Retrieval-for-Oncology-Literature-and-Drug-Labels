import { AlertTriangle } from "lucide-react";
import { useEffect, useState } from "react";

/**
 * The persistent safety banner and footer.
 *
 * WHY THIS CANNOT BE DISMISSED PERMANENTLY. It is part of the layout, not a
 * component with a "dismissed" flag in storage, so it re-renders on every
 * page load by construction. There is deliberately no mechanism to turn it
 * off - a reader who has hidden the "not medical advice" notice is exactly
 * the reader who most needs to see it.
 *
 * The copy also obeys invariant 4: no "recommended treatment", no "you
 * should", nothing that frames the output as advice. It describes what the
 * tool DOES ("reports what retrieved documents say") rather than what the
 * reader ought to do.
 */
export function SafetyBanner() {
  return (
    <div
      role="note"
      aria-label="Important notice about this tool"
      className="border-b border-warn/40 bg-warn/15 px-4 py-2 text-sm text-fg"
    >
      <div className="mx-auto flex max-w-7xl items-start gap-2">
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-warn"
          aria-hidden="true"
        />
        <p>
          <strong className="font-semibold">
            Educational and research tool. Not medical advice.
          </strong>{" "}
          This console reports what retrieved documents state. It is not a
          diagnostic or treatment-planning tool, it has no clinical
          validation, and it does not have the complete clinical picture any
          care decision requires.
        </p>
      </div>
    </div>
  );
}

export function SafetyFooter() {
  return (
    <footer className="mt-8 border-t border-border bg-surface px-4 py-5 text-xs text-muted">
      <div className="mx-auto max-w-7xl space-y-2">
        <p>
          <strong className="font-semibold text-fg">
            Not medical advice. Not for diagnosis or treatment planning.
          </strong>{" "}
          Answers are generated from retrieved passages of published sources
          (NCI PDQ summaries, FDA drug labels, MedlinePlus topics, open-access
          research articles and ClinicalTrials.gov records) and are reports of
          what those documents say.
        </p>
        <p>
          Trial registry records describe what a study was registered to do.
          Eligibility criteria shown are each study&apos;s own enrolment rules
          and are not an assessment of any reader. Research findings are
          individual studies, not established practice.
        </p>
        <p>
          Do not enter personal health information. Questions are stored as a
          one-way hash with timing metadata; question text is not stored
          unless an operator has explicitly enabled redacted logging.
        </p>
      </div>
    </footer>
  );
}

/**
 * First-use notice about not entering personal health information.
 *
 * This one IS dismissible, because it is an instruction the reader has
 * acknowledged rather than a disclaimer about the output. Dismissal is stored
 * per browser; the permanent version of the warning lives in the footer,
 * which cannot be dismissed.
 */
export function PrivacyFirstUseNotice() {
  const KEY = "clinicalrag.privacyNoticeSeen";
  const [seen, setSeen] = useState(true);

  useEffect(() => {
    try {
      setSeen(localStorage.getItem(KEY) === "true");
    } catch {
      setSeen(false);
    }
  }, []);

  if (seen) return null;

  return (
    <div
      role="note"
      className="mb-4 rounded-lg border border-accent/40 bg-accent/10 p-4 text-sm"
    >
      <h2 className="font-semibold">Before you type a question</h2>
      <p className="mt-1 text-muted">
        Do not enter personal health information — no names, dates of birth,
        record numbers or contact details. By default this console stores only
        a one-way hash of your question plus timing metadata, never the text
        itself.
      </p>
      <button
        type="button"
        className="mt-3 rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-accent-fg"
        onClick={() => {
          try {
            localStorage.setItem(KEY, "true");
          } catch {
            /* dismissal is a convenience; the footer notice is permanent */
          }
          setSeen(true);
        }}
      >
        I understand
      </button>
    </div>
  );
}
