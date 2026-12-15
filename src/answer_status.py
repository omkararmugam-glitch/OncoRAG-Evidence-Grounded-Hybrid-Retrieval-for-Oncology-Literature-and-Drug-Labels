"""One rule for "may this answer text be read as checked?", shared by the API, the CLI and (through the API) the dashboard.

It reads the outcome the verifier already produced and the citations already in the text. It changes no text and no check.
"""

from __future__ import annotations

import re


def unverified_reason(*, generated: bool, outcome: str | None, blocking: int | None, answer_text: str,
                      shown_numbers: set[int]) -> str | None:
    """Why the model's text must not be read as verified, or None when it may.

    No model text reached the reader (retrieval-only, a gate refusal, a withheld answer) gives None: there is nothing to mislabel.
    """
    if not generated or outcome == "withheld":
        return None
    if outcome in (None, "not_run"):
        return "verification was off for this answer"
    if outcome == "skipped_no_quota":
        return "the correction loop ran out of model calls before the checks passed"
    if outcome == "failed_not_withheld":
        return "the checks still failed after correction and the text was not withheld"
    if blocking:
        return f"{blocking} blocking check finding(s) remain on the text shown"
    body = re.split(r"(?m)^## Sources", answer_text or "")[0]
    unseen = sorted({int(n) for n in re.findall(r"\[(\d+)\]", body)} - shown_numbers)
    if shown_numbers and unseen:
        return "cites passage(s) " + ", ".join(f"[{n}]" for n in unseen) + " that are not shown"
    return None
