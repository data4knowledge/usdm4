# USDM4 — Working Memory

The session log. **Rate of change: per session, appended. Never retired.**

An entry is a dated record of what happened, and the file's one job is total
recall — a cold start on another machine reads this plus `docs/lessons_learned.md`
plus `CLAUDE.md` and resumes without the chat. Nothing is removed.

Entries are appended at the END, headed `## YYYY-MM-DD — title` and nothing else.
Several entries may share a date. The plan is `docs/next_steps.md`, rewritten
wholesale; it holds no log.

Every session that works a `usdm4` issue is entered here in full, whichever
Claude project drove it. Entries up to 2026-10-02 were moved verbatim from the
Session Log formerly in `docs/next_steps.md`.

References in entries up to 2026-09-27 to "design § n" and "plan …" are to
`timeline_assembler_design.md` and `timeline_assembler_plan.md`, both retired that day (git
history). The design's as-built sections are now in the entries they belong to; the current
rules and decisions (U4-n) are in `docs/spec/timeline_assembler.md`.

## 2026-12-03 — GitHub 112: prior protocol amendments assembled from M11 12.3

**Repos.** usdm4 (this entry), branch `112-assemble-prior-protocol-amendments`. Found from udp_prism's section 12.3 analysis (its entry, 2026-12-03; project library `section_12_3_analysis.md`); usdm4_protocol reads 12.3 next.

**What it was.** The assembler took one amendment, the current one. M11 12.3 lists the prior amendments (identifier, sponsor approval date, optional enrollment, an Overview of Changes each); mapping 04.01 rows 314 to 321 map them to further StudyAmendment instances chained by previousId. With none held, the Amendment Details statement, derived from the number of amendments, said "first protocol amendment" in 11 of the 27 udp_prism documents that print "amended previously". USDM 4.0 requires primaryReason and at least one geographicScope on every StudyAmendment (checked in `usdm-4-0-schema.json`; usdm4 refuses both missing), and 12.3 states neither for a prior amendment. Dave, 2026-12-03: primary reason Other with "Not in source document"; scope Global when not stated.

**What changed.**
- `src/usdm4/assembler/schema/amendments_schema.py` — `PriorAmendmentInput` (identifier, approval_date, enrollment, changes); `AmendmentsInput.prior_amendments`, most recent first.
- `src/usdm4/assembler/amendments_assembler.py` — `_create_prior_amendments`: one StudyAmendment each, built oldest first so each points at the next older; primary reason Other "Not in source document", Global scope, no impacts or secondary reasons, summary empty; the approval date a GovernanceDate (C71476, Global) when it parses; enrollment only when a whole number (text left out with a warning); changes as the current amendment's. An item with no identifier is left out with a warning. The current amendment's previousId is the most recent prior one; `amendments` property gives current then priors. Names carry the prior's position (`PRIOR_1_CHANGE_1`, `PRIOR-1-ENROLLMENT`, `PRIOR-AMENDMENT-1-APPROVAL-DATE`): the builder's cross reference refuses a repeated name, and without it the second date and every prior change failed to build.
- `src/usdm4/assembler/study_assembler.py` — the version takes `amendments_assembler.amendments`.
- `README.md` — the input and its rules.
- Tests: `tests/usdm4/assembler/test_amendments_assembler.py` (`TestPriorAmendments`, 12), `tests/usdm4/assembler/schema/test_amendments_schema.py` (1); shared Builder, no new CT loads.

**Figures.** Dave's pytest passed. Spot check by script: a current amendment with three prior ones chains 4 → 3 → 2 → 1 with dates, enrollment and change names right; a whole assembled study with a prior amendment adds no USDM 4.0 schema error and no d4k rule failure against the same study without it. Version not changed.

**Rejected.** Storing the Amendment Details statement as printed: the fault is that the prior amendments are not read (Dave). Leaving reason and scope empty: not valid USDM 4.0.

**Found, not this work.** None.
