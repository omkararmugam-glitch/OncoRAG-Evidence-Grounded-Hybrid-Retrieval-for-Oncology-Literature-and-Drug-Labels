import evidence from "../reference/evidence.json";

/**
 * "Self-correct (experimental)": off by default, per request, never remembered.
 *
 * The help text states the measured evidence plainly. Every figure is read from
 * `reference/evidence.json`, which is resolved from the results files by
 * `scripts/build_evidence.py`: no number is typed here. Two measurements are
 * quoted and labelled, because they are not the same thing: the held-out A/B
 * (criteria fixed before it ran) and the first A/B on the design set, which ran
 * before the verifier's false-positive fix and is superseded as a decision.
 */
type Facts = Record<string, string>;
const f = evidence as Facts;

export function SelfCorrectToggle({
  checked,
  onChange,
  disabled,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className="rounded-md border border-border bg-bg p-3 text-sm">
      <label className="flex items-start gap-2">
        <input
          type="checkbox"
          checked={checked}
          disabled={disabled}
          onChange={(event) => onChange(event.target.checked)}
          aria-describedby="self-correct-help"
          className="mt-1"
        />
        <span>
          <span className="font-medium">Self-correct (experimental)</span>{" "}
          <span className="text-muted">
            Off by default. Repairs an answer the verifier would withhold, instead of withholding it whole.
          </span>
        </span>
      </label>
      <details className="mt-2 text-xs text-muted">
        <summary className="cursor-pointer">What the measurements show</summary>
        <div id="self-correct-help" className="mt-2 space-y-2">
          <p>
            <strong>Held-out A/B</strong> (criteria written before the run): whole-answer withholding fell from{" "}
            {f.sc_heldout_withheld_before} to {f.sc_heldout_withheld_after}, and a further{" "}
            {f.sc_heldout_partial_after} were partly withheld. The hand-read found the meaning changed in{" "}
            {f.sc_heldout_meaning_changed}. False corrections: {f.sc_heldout_false_correction}. The 5% bound{" "}
            {f.sc_heldout_criterion_b} (it needs {f.sc_heldout_needed}).
          </p>
          <p>
            <strong>Same held-out set, run again</strong> (the model is not deterministic): whole-answer withholding{" "}
            {f.sc_rerun_withheld_before} to {f.sc_rerun_withheld_after}, {f.sc_rerun_changed}, false corrections{" "}
            {f.sc_rerun_false_correction}. The criteria were not changed.
          </p>
          <p>
            <strong>First A/B, design set</strong> (superseded: it ran before the verifier fix and mostly repaired
            false alarms): withholding fell from {f.sc_design_withheld_before} to {f.sc_design_withheld_after};
            meaning changed in {f.sc_design_meaning_changed}; false corrections {f.sc_design_false_correction}.
          </p>
          <p>
            A corrected answer lists every change under &ldquo;Corrections made&rdquo; with the before and after
            text. The loop could not be shown to have a false-correction rate under 5%, so it ships off and the
            default answer is unchanged.
          </p>
        </div>
      </details>
    </div>
  );
}
