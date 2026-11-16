/**
 * Every piece of reader-facing copy for the depth control, the term panel and
 * the passages view, in one module.
 *
 * WHY ONE MODULE. A banned-phrasing lint (copy.test.ts) runs over exactly this
 * object, so a string added here is linted and a string typed into a component
 * is not. Components must take their words from here.
 *
 * Wording rules: report what the documents state; never address the reader
 * with advice; never name a tier folder; never make a claim about accuracy.
 */
export const DEPTH_LABELS = {
  small: "Small",
  medium: "Medium",
  large: "Large",
} as const;

export type DepthKey = keyof typeof DEPTH_LABELS;

export const COPY = {
  controlLegend: "Amount of detail for this section",
  smallHint: "the answer as written",
  readingNotLoaded: "reading time shown once loaded",
  readingNotAvailable: "reading time not available",
  dontUnderstand: "I don't understand this",
  moreTechnical: "More technical detail",
  loading: "Finding more passages on this topic",
  summaryLoading: "Checking a plain-language summary against the passages",
  retry: "Try again",
  errorTitle: "More detail could not be loaded",
  mediumHeading: "Medium detail: more passages on this topic",
  largeHeading: "Large detail: clinical and research passages on this topic",
  extendedNote: "Added below the original answer. The original text above is unchanged.",
  passagesVerbatim: "Passages are shown word for word from the documents.",
  noMoreDetail: "The documentation does not contain more detail on this topic",
  closestPassages: "The closest passages found are shown below.",
  summaryToggle: "Plain-language summary",
  summaryHint: "Written only from the passages shown, then checked against them.",
  summaryHeading: "Plain-language summary, checked against the passages below",
  summaryUnverified: "This summary could not be verified against the documentation",
  summaryUnavailable: "Summary unavailable",
  summaryBudget: "The plain-language summary limit for this session has been reached.",
  summaryRetrievalOnly: "Summaries are off while the writing model is unavailable.",
  retrievalOnlyNotice: "The writing model is unavailable. Passages are shown without a summary.",
  withheldTitle: "Passages not shown",
  withheldIntro:
    "These passages describe something different from what this section is about. They are listed so nothing is hidden.",
  droppedTitle: "Retrieved but not shown",
  droppedIntro:
    "These passages were found for this topic and left out, each for the reason given. The whole original text is listed so nothing is hidden.",
  droppedShowText: "Show the original text",
  whyLabel: "Why this is shown",
  titleIncomplete: "title may be incomplete",
  wholeSection: "whole section",
  howFoundTitle: "How these passages were found",
  howFoundIntro:
    "The search was built from the cited documents' titles and headings and the drug, cancer type, stage and biomarker named in this section.",
  drugCoverageTitle: "Every document that names",
  drugShown: "shown here",
  drugInAnswer: "in the answer",
  drugNotShown: "not shown",
  sourceLink: "Source link",
  sourceLinkMissing: "Source link: not available",
  licenseLabel: "Licence",
  licenseMissing: "Licence: not available",
  passageDetailsOpen: "Show where this passage sits",
  passageDetailsClose: "Hide where this passage sits",
  termPanelLabel: "Term explanation",
  termClose: "Close term explanation",
  termSource: "Source",
  noDefinition: "No definition available",
  noDefinitionHint:
    "No document in the collection defines this term, so none is shown rather than guessed. Passages that use it can be shown instead.",
  showPassages: "Show passages that use this term",
  definitionFrom: "Definition quoted from",
  glossaryLoading: "Loading the glossary",
  glossaryError: "The glossary could not be loaded",
  stageNote: "What a stage means differs by cancer type, so the passages are the place to look.",
  notAvailable: "not available",
  referenceNotice: "Educational tool. Not medical advice.",
  limitationsLink: "Known limitations of these checks",
} as const;

/** Every string a reader can see, flattened, for the lint. */
export function allCopy(): string[] {
  return [...Object.values(COPY), ...Object.values(DEPTH_LABELS)];
}
