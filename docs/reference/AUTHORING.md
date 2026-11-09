# Authoring the reference section

How to add a topic, a glossary term, or a placeholder — and what the build
will refuse.

```bash
python scripts/build_reference.py --check    # validate, write nothing
python scripts/build_reference.py --report   # coverage + reading grade
python scripts/build_reference.py            # write the UI payload
python -m pytest tests/test_reference.py
```

---

## The one rule

**A fact that can change is never typed.** Write `{{corpus.documents}}`, not
`4,167`.

This is not style. The README of this project has twice drifted from its own
measurements — it claimed 85,624 chunks against a real 85,153, and 424 unit
tests against a collected 969 — and both times the only thing that noticed
was a test comparing prose with JSON. A reference section is read by people
who cannot check the numbers themselves, so here the numbers are not written
down at all; they are resolved from the file that measured them, every build.

The build **fails** rather than emit a page that breaks this. There is no
warning mode and no fallback rendering, because a page that fails to build is
a far smaller problem than a page that misinforms.

---

## Adding a topic

1. **Decide whether it is core or Large-only.** A core topic must exist at all
   three depths; a Large-only topic exists at Large alone. Add the id to
   `CORE_TOPICS` or `LARGE_ONLY_TOPICS` in `scripts/build_reference.py`.

2. **Write the files.** `docs/reference/<topic>.<depth>.md`, one per depth for
   a core topic. Frontmatter is required:

   ```yaml
   ---
   id: my-topic              # must equal the filename's topic
   depth: small              # must equal the filename's depth
   title: "Human title"      # quote it: a colon breaks unquoted YAML
   summary: "One sentence."
   audience: "anyone"
   last_verified: 2026-11-09
   depends_on: [other-topic] # topics a reader should have read first
   ---
   ```

3. **Match the depth's contract**, which the tests enforce:

   | Depth | Length | Reading level | Must contain |
   |---|---|---|---|
   | Small | <= 220 words (authored pages; a generated body is exempt) | grade ≤ 8 (reported) | the educational-use notice |
   | Medium | ~15 min | grade 10–12 (reported) | a **Worked example** and a **Common confusions** list |
   | Large | as long as it needs | not targeted | the notice |

4. **Carry the notice.** Every page must contain "not medical advice". A test
   checks every page, at every depth.

5. **Build.** `python scripts/build_reference.py --check`.

### What a topic may not say

The banned-phrasing lint runs over every authored topic page -- the build
reads the `<topic>.<depth>.md` files by name, so this guide is not itself
linted, which is why it can quote the banned phrases below. It distinguishes
two kinds:

- **Advice phrasing** — "you should", "we recommend", "recommended treatment",
  "you qualify", "best treatment" — is rejected **even inside a negation**. A
  reader skimming "we do not recommend X" still reads a recommendation. If you
  need to say the tool avoids advice, find other words; several pages here do.
- **Claim phrasing** — "is accurate", "clinically validated" — is rejected
  only when **unqualified**. "Not clinically validated" is the disclosure this
  project is required to make and is allowed; so is a claim with a measured
  figure on the same line.

Also rejected: naming an internal prompt rule, and any single figure that
covers both refusal layers.

---

## Adding a glossary term

One file: `docs/reference/glossary.yml`. The tooltip component, the Reference
page's glossary and the generated glossary document all read it, so there is
no second copy to disagree with — and a test asserts the tooltip text and the
Reference page text are identical.

```yaml
  - id: my-term               # kebab-case, used in [[my-term]] links
    term: my term             # the display name
    short: >
      One or two sentences, plain language. This is what a tooltip shows and
      what the Small depth prints. No jargon that is not itself a term here.
    medium: >
      A fuller paragraph for someone using the tool seriously.
    large: >
      The technical note: formulas, current values, file references. May be
      omitted when there is nothing technical to add.
    related: [other-term]     # must exist; a dangling id fails the build
    see_also: [some-topic]    # must be a real topic id
```

Placeholders work in all three fields, and should be used for every number.

**If a term annotates a UI element**, add it to the required set in
`tests/test_reference.py::test_the_glossary_covers_every_ui_annotation_point`
so the "?" icon can never point at a term that does not exist.

---

## Adding a placeholder

Placeholders live in `src/reference_data.py`, one function per namespace.

| Namespace | Resolves from | Example |
|---|---|---|
| `corpus.*` | `evaluation/results/corpus_composition.json` | `{{corpus.documents}}`, `{{corpus.by_tier}}` |
| `config.*` | `src/config.py::Config` | `{{config.POOL_FLOOR}}` |
| `index.*` | `src/index_identity.py`, `scale_build.json` | `{{index.version}}`, `{{index.stages}}` |
| `eval.*` | the measurement JSON under `evaluation/results/` | `{{eval.recall_at_5.hybrid_rerank}}` |
| `tests.*` | `evaluation/results/test_counts.json` | `{{tests.fast}}` |
| `example.*` | `docs/reference/_examples/*.json` | `{{example.tiers.hybrid_rerank}}` |

To add one, extend the relevant namespace function and return a `Resolved`
with its `source`. Three rules the resolver enforces for you:

- an evaluation value is emitted with its **95% interval and its sample size**;
- a value from the synthetic question set carries the words **"synthetic,
  LLM-generated questions"**;
- `eval.refusal.rate` **does not exist** and will not be added. Refusal happens
  in two layers that measure different things, and this project's earlier
  write-ups were corrected for reporting one as if it were the other. Use
  `eval.refusal.gate_only` and `eval.refusal.end_to_end`, each labelled.

**Secret-bearing config fields cannot be rendered.** Any field whose name has
a `KEY`, `TOKEN`, `SECRET` or `PASSWORD` segment is refused by name, so a
credential added later is excluded by default rather than by being remembered.
(Matched on whole segments: `CHUNK_SIZE_TOKENS` is a token *count*, not a
credential, and resolves normally.)

### Hyphens are allowed, and that was a bug once

The expression pattern is `[a-zA-Z0-9_.\-]+`. It originally omitted the
hyphen, so `{{example.compare-methods.movement}}` never matched, was never
resolved, was never reported as unresolved, and sat in six pages as literal
text. The build now also runs a **loose** `{{...}}` check after rendering, so
a too-narrow expression pattern cannot hide a leftover again.

---

## Generated topics

Three topics have generated bodies. Author only their frontmatter and an
introductory paragraph; the body is appended at build time.

| Topic | Generated from |
|---|---|
| `configuration` | `service/core/config.py::Settings` (pydantic-settings) and `src/config.py::Config` |
| `api` | `web/src/api/openapi.json` |
| `glossary` | `docs/reference/glossary.yml` |

**Every setting needs a `description`.** The build refuses an undocumented one
— an undocumented variable in a reference section is worse than an absent one,
because a reader sees a name and a default and has to guess. A test also fails
if the generated reference documents a setting that no longer exists.

The API reference is never hand-written, and a test asserts `api.large.md`
contains no endpoint documentation of its own.

---

## Worked examples

Medium pages need a worked example built from a **real captured run**:

```bash
python scripts/capture_reference_examples.py   # retrieval only, costs nothing
```

This writes `docs/reference/_examples/*.json` and the pages embed them with
`{{example.<name>.<view>}}`. Views: `question`, `captured_at`, `bm25`,
`vector`, `hybrid`, `hybrid_rerank`, `movement`.

A hand-written example table would be a hand-typed fact with extra steps — a
plausible-looking ranking that never came from the system, which a reader has
no way to distinguish from a real one. Captures record the index version they
were taken under, and a test fails when they fall behind the current index.

---

## What the build refuses

In the order the refusals tend to fire:

1. An **unresolved placeholder**, with the namespace it tried and the keys
   that namespace has.
2. A **hand-typed number** next to a measurement word. Checked on the authored
   text before anything generated is appended, so a generated table's real
   figures are not mistaken for typing.
3. An **evaluation value without its sample size**, or a synthetic-set value
   without its label.
4. A **single refusal rate** with no layer named.
5. **Advice phrasing**, or an unqualified accuracy claim.
6. A **broken internal link or anchor**, a dangling `[[glossary-term]]`, a
   `depends_on` or `see_also` naming a topic that does not exist.
7. Anything still **brace-wrapped** after rendering.
8. A **secret-bearing config field** in the generated configuration table.
9. An **undocumented setting**.

Reading level is **reported, not enforced**. The Flesch-Kincaid formula has no
idea that "trastuzumab" is a word a reader of this corpus may well know, and
it penalises every clinical term as jargon — so it is an indicator, and
`--report` prints it per page with the pages above target flagged.

---

## After changing a measurement

If you rebuild the index or re-run an evaluation script, the reference's
numbers change on the next build — that is the point. Re-run:

```bash
python scripts/record_test_counts.py           # if the test count moved
python scripts/capture_reference_examples.py   # if the index changed
python scripts/build_reference.py
python -m pytest tests/test_reference.py
```

`tests/test_reference.py::test_changing_a_config_default_changes_the_rendered_reference`
is the test that proves this works: it patches a config default and asserts
the rendered output follows. An implementation that resolved from a snapshot
would pass every other test in that file and fail that one.
