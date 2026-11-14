import { useState } from "react";
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, ShieldAlert, Wrench } from "lucide-react";

import { Badge, Button } from "./Primitives";
import { HelpButton } from "../reference/HelpPanel";
import type { components } from "../api/schema";

type Verification = components["schemas"]["Verification"];
type CorrectionRecord = components["schemas"]["CorrectionRecord"];
type FactorCoverage = components["schemas"]["FactorCoverageRef"];

/**
 * The verification badge and the "Corrections made" panel.
 *
 * WHY THE CORRECTIONS ARE INSPECTABLE AND NOT A COUNT. A badge that says
 * "Corrected" and offers no way to see what changed is a claim the reader has
 * to take on trust - which is the opposite of what every citation in this
 * project exists for. So each correction shows its before and after text, and
 * a REJECTED repair is shown too: that one is the guard refusing to drop a
 * supported value, and it is the most informative row in the table.
 *
 * The badge never implies more than the outcome supports. `failed_not_withheld`
 * means the checks found something and the answer was shown anyway because
 * withholding is switched off - so it reads "Not verified", not "Verified".
 */

const OUTCOME_LABEL: Record<string, string> = {
  passed: "Verified",
  corrected: "Corrected",
  partially_withheld: "Partially withheld",
  withheld: "Withheld",
  regenerated: "Corrected",
  failed_not_withheld: "Not verified",
  skipped_no_quota: "Not checked — no quota",
  skipped_refusal: "Refusal — not corrected",
  skipped_disabled: "Correction off",
  not_run: "Not checked",
};

const OUTCOME_TONE: Record<string, "ok" | "warn" | "danger" | "neutral"> = {
  passed: "ok",
  corrected: "warn",
  partially_withheld: "warn",
  withheld: "danger",
  regenerated: "warn",
  failed_not_withheld: "danger",
  skipped_no_quota: "neutral",
  skipped_refusal: "neutral",
  skipped_disabled: "neutral",
  not_run: "neutral",
};

const OUTCOME_EXPLANATION: Record<string, string> = {
  passed:
    "Every number, name and quoted phrase in this answer was found in a block it cites.",
  corrected:
    "The first draft contained something its cited sources did not support. It was repaired and the repaired text passed the same checks.",
  partially_withheld:
    "Part of this answer could not be verified against the sources and has been replaced. The rest passed.",
  withheld:
    "None of the generated text could be verified against the sources, so it is not shown. The retrieved passages are below.",
  failed_not_withheld:
    "The checks found claims the cited sources do not support, and this answer is being shown anyway because withholding is switched off for this run.",
  skipped_no_quota:
    "The correction budget was spent, so this answer was not checked further. It is not labelled verified.",
  skipped_refusal:
    "This is a refusal. Refusals are never corrected into answers.",
  skipped_disabled: "The correction loop is switched off.",
  not_run: "Verification did not run for this answer.",
};

const REPAIR_LABEL: Record<string, string> = {
  citation_fix: "citation corrected",
  regenerated: "section rewritten",
  re_retrieved: "more evidence retrieved",
  withheld: "section withheld",
};

export function VerificationBadge({
  verification,
}: {
  verification: Verification | null | undefined;
}) {
  if (!verification) return null;
  const outcome = verification.outcome ?? "not_run";
  const label = OUTCOME_LABEL[outcome] ?? outcome;
  const tone = OUTCOME_TONE[outcome] ?? "neutral";
  const Icon =
    tone === "ok" ? CheckCircle2 : tone === "danger" ? ShieldAlert : AlertTriangle;

  return (
    <span className="inline-flex items-center gap-1.5">
      <Badge tone={tone} title={OUTCOME_EXPLANATION[outcome] ?? undefined}>
        <Icon className="mr-1 inline h-3 w-3" aria-hidden="true" />
        {label}
      </Badge>
      <HelpButton term="grounding" label="what verification checks" />
    </span>
  );
}

/**
 * The factor guard's note, when the corpus had nothing on a named factor.
 *
 * Rendered as the system speaking, visually separate from the answer, because
 * a reader has to be able to tell "the documents are silent" from "the
 * documents say no".
 */
export function FactorCoverageNotice({
  coverage,
}: {
  coverage: FactorCoverage | null | undefined;
}) {
  const missing = coverage?.still_missing ?? [];
  const named = coverage?.named ?? [];
  const covered = coverage?.covered ?? [];
  if (!coverage || !coverage.fired || missing.length === 0) {
    return null;
  }
  return (
    <div
      role="note"
      className="rounded-lg border border-border bg-surface-2 p-3 text-sm"
    >
      <p className="font-medium">
        The retrieved documentation contains nothing about {missing.join(", ")}.
      </p>
      <p className="mt-1 text-xs text-muted">
        This question named {named.length}{" "}
        {named.length === 1 ? "factor" : "factors"}; the retrieved passages
        support {covered.length}. The system checked before generating, so the
        answer does not fill the gap; it says so in its own closing sentence as
        well.
      </p>
    </div>
  );
}

export function CorrectionsPanel({
  verification,
}: {
  verification: Verification | null | undefined;
}) {
  const [open, setOpen] = useState(false);
  const corrections = verification?.corrections ?? [];
  const withheld = verification?.withheld_sections ?? [];
  if (!verification || corrections.length === 0) return null;

  const rejected = corrections.filter((c) => !c.succeeded);

  return (
    <section
      aria-labelledby="corrections-heading"
      className="rounded-lg border border-border bg-surface-2"
    >
      <h3 id="corrections-heading" className="sr-only">
        Corrections made to this answer
      </h3>
      <Button
        variant="ghost"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-controls="corrections-body"
        className="flex w-full items-center justify-between gap-2 p-3 text-left"
      >
        <span className="inline-flex items-center gap-2 text-sm font-medium">
          <Wrench className="h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
          Corrections made ({corrections.length})
          {rejected.length > 0 ? (
            <Badge tone="warn">
              {rejected.length} refused
            </Badge>
          ) : null}
        </span>
        {open ? (
          <ChevronDown className="h-4 w-4 shrink-0" aria-hidden="true" />
        ) : (
          <ChevronRight className="h-4 w-4 shrink-0" aria-hidden="true" />
        )}
      </Button>

      {open ? (
        <div id="corrections-body" className="space-y-4 border-t border-border p-3">
          <p className="text-xs text-muted">
            {verification.rounds_used} correction{" "}
            {verification.rounds_used === 1 ? "round" : "rounds"} used of a
            maximum of 2
            {verification.retrieval_used
              ? ", including the one targeted re-retrieval"
              : ""}
            . A refused repair is one that would have dropped a number, unit,
            drug name, gene symbol or stage that the sources do support — those
            are rejected in code and the section is left as it was.
          </p>

          {corrections.map((correction, index) => (
            <CorrectionDetail key={index} correction={correction} />
          ))}

          {withheld.length > 0 ? (
            <p className="text-xs text-muted">
              Withheld {withheld.length === 1 ? "section" : "sections"}:{" "}
              {withheld.join(", ")}. The retrieved passages for these are shown
              with their citations below.
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

function CorrectionDetail({ correction }: { correction: CorrectionRecord }) {
  return (
    <article className="rounded-md border border-border bg-surface p-3 text-sm">
      <header className="flex flex-wrap items-center gap-2">
        <Badge tone={correction.succeeded ? "warn" : "danger"}>
          {REPAIR_LABEL[correction.repair] ?? correction.repair}
        </Badge>
        {!correction.succeeded ? <Badge tone="danger">refused</Badge> : null}
        <span className="text-xs text-muted">
          {correction.section ? (
            <>
              in <strong>{correction.section}</strong>
            </>
          ) : (
            "in the opening text"
          )}
          {" · failed check: "}
          <code className="font-mono">{correction.failed_check}</code>
        </span>
      </header>

      {correction.claim ? (
        <p className="mt-2 text-xs text-muted">
          Could not be verified:{" "}
          <code className="font-mono">{correction.claim}</code>
        </p>
      ) : null}
      {correction.detail ? (
        <p className="mt-1 text-xs text-muted">{correction.detail}</p>
      ) : null}

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted">
            Before
          </h4>
          <p className="mt-1 whitespace-pre-wrap break-words text-xs">
            {correction.before_text || "not available"}
          </p>
        </div>
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted">
            After
          </h4>
          <p className="mt-1 whitespace-pre-wrap break-words text-xs">
            {correction.after_text || "not available"}
          </p>
        </div>
      </div>
    </article>
  );
}
