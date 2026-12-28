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

## 2026-12-06 — GitHub 113: sponsor signatory held as a person, its location apart

**Repos.** usdm4 (this entry), branch `113-sponsor-signatory-as-person`. With usdm4_protocol GitHub 169 and usdm4_fhir GitHub 75 (their entries, 2026-12-06); checked in udp_prism (its entry). Started from usdm4_fhir's rows not sent (sheet 04.01 row 46, `signatureMethod`).

**What it was.** The M11 Title Page Sponsor Signatory entry holds either the signatory (name, title) or the location of the signatory information: two M11 elements, Sponsor Signatory and Sponsor Signatory Location. usdm4 stored the whole entry as text in d4k extension 007, so a location statement was the signatory and the location was never held. The two matching pairs were already apart: Sponsor Approval Date (GovernanceDate, location in 008) and Medical Expert Contact (AssignedPerson under the Medical Expert role, location in 006). USDM 4.0 and the 4.1 release branch have no signatory attribute and the study role code list (C215480) has no signatory term. Dave: the signatory is a person in the sponsor organisation with a signatory role; a current NCIt code as a temporary measure.

**What changed.**
- `src/usdm4/assembler/schema/identification_schema.py` — `SponsorSignatory` (name, job_title, reference); `other.sponsor_signatory` takes it in place of a string.
- `src/usdm4/assembler/identification_assembler.py` — `_sponsor_signatory`: a name gives a StudyRole coded NCIt C125891 "Signed By" holding one AssignedPerson (job title as given, else empty; organisation the sponsor's); otherwise the reference lines (joined with a line break) are the location. Never both. The role names no organisation: DDF00190 refuses a role with persons and organisations. `_create_assigned_person` takes name, job title and organisation; `sponsor_signatory_location` property replaces `sponsor_signatory`.
- `src/usdm4/assembler/study_assembler.py` — writes the location as extension 034.
- `src/usdm4/api/extensions_d4k.py` — `SSL_EXT_URL` 034 (Sponsor signatory location); 007 retired, never reused.
- `src/usdm4/api/study_version.py` — `sponsor_signatory()` returns the person under C125891; `sponsor_signatory_location()`.
- `tools/m11_ct.py` and `tools/extra_ct.yaml` (new) — the tool also reads extra codes for any extensible CDISC codelist from `tools/extra_ct.yaml` and writes them into `missing_ct.yaml` with source `NCIt-extra`; a code is left out once its codelist holds it. The aim is an empty file (Dave). Holds C125891 in C215480.
- `src/usdm4/ct/cdisc/missing/missing_ct.yaml` — regenerated with the tool.
- `README.md`, `CLAUDE.md` — the input, the role code and `tools/extra_ct.yaml`.
- Tests: identification assembler, study assembler, identification schema, StudyVersion, `tests/tools/test_m11_ct.py`.

**Figures.** Dave's pytest passed (one exception test reworked first: the builder now catches a bad name itself). By script: the role builds with C125891 and no errors; a corpus USDM with the role added gives no new d4k rule failure. udp_prism run 2026-12-06: the location carried round trip on the 7 documents that state one; title page 0 unexplained. Version not changed.

**Rejected.** M11's Sponsor Signatory concept (C222014) as the role code: it defines the text block, not the person (Dave). Putting the code in the M11 tool by hand, then a hand-kept `d4k_ct.yaml` with a loader change: the existing missing-CT mechanism is used, fed from one extra-codes file (Dave). The sponsor organisation on the role (DDF00190). Treating Sponsor Signatory Location as a document facet with no USDM home: it is the same shape as the other two locations (Dave).

**Found, not this work.** N31.

## 2026-12-06 — GitHub 114: prior amendments details location held on the study version

**Repos.** usdm4 (this entry), branch `114-prior-amendments-details-location`. With usdm4_protocol GitHub 170 and usdm4_fhir GitHub 75 (their entries, 2026-12-06); checked in udp_prism.

**What it was.** M11 12.3 ends its standard sentence with a choice: the Overview of Changes from each prior amendment is provided below, or at an alternative location ("specify alternative location"; sheet 04.01 row 317, `detailsLocation`). usdm4 held the prior amendments (GitHub 112) but had nowhere for the location; USDM 4.0 and 4.1 have no attribute. Dave: an extension, as for the other locations.

**What changed.**
- `src/usdm4/api/extensions_d4k.py` — `PADL_EXT_URL` 035, prior amendments details location.
- `src/usdm4/assembler/schema/amendments_schema.py` — `AmendmentsInput.prior_amendments_location` (text, default "").
- `src/usdm4/assembler/amendments_assembler.py` — holds the trimmed location (blank is None); `prior_amendments_location` property.
- `src/usdm4/assembler/study_assembler.py` — writes extension 035 on the study version.
- `src/usdm4/api/study_version.py` — `prior_amendments_location()`.
- `README.md` — the input.
- Tests: amendments assembler, amendments schema, study assembler, StudyVersion.

**Figures.** Dave's pytest passed. udp_prism run 2026-12-06: nothing moved (no document states a location). Version not changed.

**Rejected.** Leaving the sentence in the 12.3 narrative (Dave: an extension, annoying but right). One per amendment: M11 has one per section.

## 2026-12-21 — GitHub 115: decimal enrolment percentage kept

**Repos.** usdm4 (this entry), branch `115-decimal-enrolment-percentage-lost`. Checked in udp_prism (Dave's run; nothing changed there). Registered, not changed: usdm4_protocol N225, usdm4_fhir P-24.

**What it was.** M11 (C218478) gives an integer for a number and one decimal place for a percentage. The input schema typed the enrolment value `int | str`, so a decimal number from the prompt (12.5) failed validation and `Assembler.execute` built no study at all. A decimal as text went through `_to_int`, which logged an exception and stored 0; a prior amendment's "12.5" was dropped by a digits-only check; a missing or unreadable value also became 0, never stated by the protocol.

**What changed.**
- `src/usdm4/assembler/schema/amendments_schema.py` — `AmendmentEnrollment.value` is `int | float | str`.
- `src/usdm4/assembler/amendments_assembler.py` — `_enrollment_value` replaces `_to_int`: a whole number is an int, a percentage keeps its decimal; no value, text that is not a number, or a count with a fraction is None, and `_create_enrollment` warns and builds no enrolment. `_prior_enrollment` uses the same path (its own digits check removed).
- Tests: `tests/usdm4/assembler/test_amendments_assembler.py` (the `_to_int` tests replaced by `_enrollment_value` and decimal / not-a-number enrolment tests; a prior amendment's "12.5"), `tests/usdm4/assembler/schema/test_amendments_schema.py` (decimal accepted).
- `docs/next_steps.md` — GitHub 115 ready.

**Figures.** Dave's pytest passed. By script, 12.5 and "12.5" hold 12.5 for the current and prior amendments. udp_prism run 2026-12-21: nothing moved, as predicted (no decimal enrolment in the 27); round trip 0 unexplained, 27 / 27.

**Rejected.** None.

**Found, not this work.** usdm4_protocol N225 (non-AI reader and title page view cut the decimal); usdm4_fhir P-24 (export and import cut the decimal). Both fixed the same day (usdm4_protocol GitHub 192, usdm4_fhir GitHub 80), so the decimal survives the whole chain..

## 2026-12-22 — Issue register weeded, M series added, cross-repo issue numbers dropped

**Repos.** usdm4 (this entry), docs only. No GitHub issue. Read only: udp_prism (results of 2026-12-21), usdm4_fhir (issues, mapping sheets 04.01 and 04.04), DDF-RA (`release-4-1-0`).

**What it was.** `docs/issues.md` still held finished work and old figures. References to other repos' issue numbers went dead when those issues were closed and deleted: roughly half of about 45 across the repos.

**Closed.**
- N10 (rule tests without fixtures) — done: no rule test is skipped, and all 210 rule test files call `validate`.
- N25 (arm to intervention link lost) — built 2026-10-02 (that day's entry). In the udp_prism results every arm reaches its interventions in the step 1 and step 3 USDM. `validate/run.sh` on a step 3 file with the lone epoch was never recorded as run. The `StudyArm.studyInterventionIds` proposal is in the 2026-10-02 entry.
- N30 (d4k rules miss findings on duplicate ids) — not fixed: same cause and fix as N24.7, its figures moved there.
- N28, for a few minutes M2 (primary reason holds one) — not a model gap: the current mapping sheets say 0..1 and USDM has `secondaryReasons`. Now a lesson. The number M2 is used.

**What changed.**
- `docs/issues.md` — the closed rows and sections deleted. New `M<n>` series for CDISC model issues to be raised for USDM v4.1; `N<n>` is `usdm4` itself (Dave). N26 is now M1. N2, N4, N5 and N17 trimmed to what is left, with current figures. The header names `memory.md` as the log. Line numbers and counts corrected in N1, N11, N18, N19, N20 and N24.1 to N24.5.
- `docs/next_steps.md` — cut to the plan (Dave): release notes, old figures and finished work removed, and the products item (usdm4_fhir closed its side with GitHub 74). The two reminders that wait on CDISC are now N32 and N33.
- `docs/lessons_learned.md` — new lesson on checking the current mapping sheet; N30 is now N24.7; a `protocol_corpus` issue number replaced by what was built.
- `docs/spec/timeline_assembler.md` — U4-37 and U4-38 no longer cite `protocol_corpus` issue numbers.
- `CLAUDE.md` — the two issue series.
- The `save-session` skill (Dave saved it) — no doc cites another repo's local issue number: state the fact, or cite the GitHub issue where work depends on it. Older log entries are left alone.

**Figures.** N2: 9 d4k rules, 10 findings. N5: 241 findings, 22 rules (was 339, about 30). Rule, integration and package tests run by Claude on a copy, with cdisc-rules-engine 1.0.0: 1,268 passed, 2 xfailed, 3 skipped (the CORE tests, no cache). CORE validation on 1.0.0, which the `>=0.16.0` pin allows, was not run.

**Rejected.** Keeping a one-line stub for each closed issue, and renaming the M series: not needed once repos stop citing each other's numbers (Dave).

**Found, not this work.** None.

## 2026-12-22 — GitHub 116: small error handling fixes

**Repos.** usdm4 (this entry), branch `116-small-error-handling-fixes`.

**What it was.** Four small faults. Messages in `USDM4.load` and `DataStore` had no `f` prefix, so they printed `{filepath}` and `{id}`; `loadd` recorded its location as `from_dict`. Two calls in the identification assembler used `errors.exception` with no exception, so the location went into the exception slot and none was recorded. The BC library's `valid` returned the error count, so it was true when there were errors. The BC `Library` stored the CT library class, not the instance it was given.

**What changed.**
- `src/usdm4/__init__.py` — `load` names the file; `loadd` records `loadd`.
- `src/usdm4/data_store/data_store.py` — the duplicate id message names the id.
- `src/usdm4/assembler/identification_assembler.py` — `errors.error` for an identifier or organization that was not created.
- `src/usdm4/bc/cdisc/library_api.py` — `valid` is true when there are no errors.
- `src/usdm4/bc/cdisc/library.py` — keeps the `ct_library` instance.
- `src/usdm4/minimum/test_write_2` — empty file deleted.
- Tests: one for each fix, in `test_package.py`, `data_store/test_data_store.py`, `assembler/test_assembler_edges.py`, `bc/cdisc/test_library.py` and `bc/cdisc/test_library_api.py`. The last had asserted the inverted `valid`. The `test_example_2` xfail reason gives the current count.
- `docs/issues.md` — N19, N20 and N21 closed; the stray file dropped from N24.11; N5 no longer calls the xfail reason out of date.

**Figures.** Dave's pytest passed. The new checks fail without the fixes. No built USDM changes, so udp_prism was not run. No rule, engine or CORE wrapper change, so the sample files were not run.

**Rejected.** None.

**Found, not this work.** None.

## 2026-12-22 — GitHub 117: validators report rules that did not run

**Repos.** usdm4 (this entry), branch `117-validators-hide-failed-rules`. Read only: usdm4_protocol and the other repos that use the validation results.

**What it was.** Both validators could give a clean result for a check that never happened. The d4k rule loader dropped a rule file that failed to load; a rule that failed when created was recorded against the previous rule, or crashed the run if it was the first. CORE returned an empty list when the rules or the CT could not be loaded, and no findings meant valid. A CORE rule that crashed still counted as one that ran, so a file came back valid when every rule crashed; this had happened before, on an engine upgrade (`docs/cre_issues.md`).

**What changed.**
- `src/usdm4/rules/engine.py` — rule files load in name order. A file that does not load, or holds no rule class, and a rule that fails when created, are each an exception under their own rule id; the other rules run.
- `src/usdm4/rules/results.py` — `to_errors()` includes exceptions; a result with no outcomes does not pass.
- `src/usdm4/core/core_validator.py` — a failure to load the rules, the CT package list or a CT package goes into `execution_errors` with its reason (failed download, empty answer, no key and no cache). A rule that crashes is not counted in `rules_executed`.
- `src/usdm4/core/core_validation_result.py` — `is_valid` is false when no rules ran; new `load_errors`, also in `to_dict()`, `to_errors()` and the text report ("NOT VALIDATED"). Missing CT alone does not make the result invalid; it is reported.
- `validate/core.py`, `validate/d4k.py` — say "NOT VALIDATED" when no rules ran.
- `README.md` — the CORE result properties.
- Tests in `tests/usdm4/rules/` and `tests/usdm4/core/`: each fix, and that every `rule_ddf*.py` file loads. The tests that asserted the silence were replaced.
- `docs/issues.md` — N22 and N23 closed; N24.10 no longer lists `to_errors()`.

**Figures.** Dave's pytest passed, coverage 100%. All 213 d4k rule files load, so none was being dropped. Samples 1 to 7, both engines (Dave's runs): CORE ran 205 rules on each with no load errors and no crashes, and gave the same results before and after the crashed-rule change; d4k had no rule exceptions and the same finding counts as the old code. No CORE results from before this issue were kept to compare with. No assembler change, so udp_prism was not run.

**Rejected.** Making a CORE result invalid when only the CT is missing: the rules did run, so the findings decide and the gap is reported. Treating a failure the CORE engine handles itself (an "execution error" result) as a rule that did not run: it also happens when a rule does not fit the file.

**Found, not this work.** usdm4_protocol: `to_errors()` on its validation results leaves out exceptions, as the d4k one did. Not changed.

## 2026-12-22 — GitHub 118: tests import the package by one path

**Repos.** usdm4 (this entry), branch `118-one-import-path-in-tests`. Tests and pytest setup only; nothing under `src` changed.

**What it was.** 74 test files used `src.usdm4`, the rest `usdm4`, so one run held two copies of every class. A patch or an `isinstance` on one copy did not reach the other. Two document assembler tests had been skipping because of it: the document version could not be built from the other copy's class.

**What changed.**
- `pytest.ini` — `pythonpath = . src`. The root stays because tests import from `tests` and `tools`.
- The 74 test files — every import and patch target is `usdm4`; the workarounds and comments about two copies removed (`tests/conftest.py`, `tests/usdm4/integration/conftest.py`, `rules/test_engine.py` and the study design and edge tests).
- `tests/usdm4/assembler/test_document_assembler.py` — the two tests assert that the document version is built, where they used to skip.
- `tests/usdm4/test_import_path.py` — new: fails if a test uses `src.usdm4`, or if the package does not come from the repo.
- `docs/lessons_learned.md` — the two-copies lesson rewritten to the one path.

**Figures.** Dave's pytest: 4,315 passed, 2 xfailed, none skipped, coverage 100%. No test was lost; two were added. No test failed once there was one copy, so no fault in the package came up. The M11 terminology test (`tests/tools/test_m11_ct.py`) had also been skipping on the Air, because `xlrd` from `requirements.txt` was not installed there; it now runs and passes.

**Rejected.** `--cov=usdm4`: it also counts the fake rule files that the engine tests write to a temporary folder, which gives 99% and fails the run. `--cov=src` stays.

**Found, not this work.** None.

## 2026-12-22 — GitHub 119: small assembler fixes

**Repos.** usdm4 (this entry), branch `119-small-assembler-fixes`. udp_prism: one line of `results/06_Expected/fixes.yaml` (below). Read only: usdm4_protocol and usdm4_fhir.

**What it was.** Four small faults in the assembler. The sponsor approval date was named `SPONSOR-APPORVAL-DATE`. The sponsor approval, confidentiality and original protocol extensions were written with no value, because the code tested for the key and the schema's defaults always put it there. The lines after a medical expert's name (address, phone, email) were dropped. A medical expert location of several lines was joined with a literal `/n`.

**What changed.**
- `src/usdm4/assembler/study_assembler.py` — the date is `SPONSOR-APPROVAL-DATE`; the three extensions are written only when there is a value. "No" for original protocol is a value and is written as false; no answer writes nothing, and `original_version()` still returns false.
- `src/usdm4/assembler/identification_assembler.py` — the lines after the name go to the contact details extension (010) on the `AssignedPerson`, read with `contact_details()`; the location lines are joined with a line break.
- `tests/usdm4/integration/test_assembler_protocol_inputs.py` — new: the assembler run on two saved inputs, the USDM written, loaded back and its values checked. The inputs, `tests/usdm4/test_files/integration/assembler_input_IG_Example_Source_CPT.json` and `assembler_input_TCBCPT_02.json`, are `USDM4M11.source` after a usdm4_protocol import of each document. Both protocols are made-up examples.
- Unit tests for each fix in `test_study_assembler.py` and `test_identification_assembler.py`; three that had the faults built in are corrected.
- `docs/issues.md` — N17, N18 and N31 closed.
- udp_prism `results/06_Expected/fixes.yaml` — the expected medical expert location for WA42380 had `/n` in it; now line breaks.

**Figures.** Dave's pytest passed. The new tests fail without the fixes. Dave's udp_prism run, 27 protocols: the date name is right and the empty extensions are gone in every USDM; five protocols now keep the contact lines (both IG Examples, TCBCPT_04, DEUCRALIP, RadVax). Round trip 0 unexplained, 27 / 27 in every check. End to end 14 unexplained (title page 1, objectives 4, interventions 9), none in a field this change touches: usdm4_protocol moved from 0.12.0.a8-8 to a8-23 since the run before, and the AI reading was redone for many protocols. Not traced one by one. App import 87, unchanged. No rule, engine or CORE wrapper change, so the sample files were not run.

**Rejected.** A hand-made input for the integration tests: the saved input tests what usdm4_protocol sends. Reading udp_prism's files at test time: usdm4's tests need no other repo.

**Found, not this work.** The contact lines reach the USDM only: neither usdm4_protocol's M11 view nor usdm4_fhir's export reads `contact_details()`. usdm4_fhir's `import_prism3.py` has a comment that still describes the `/n` join. BI_409306: usdm4_protocol now reads the department name into the sponsor address. Not changed.

## 2026-12-22 — GitHub 120: one CDISC Library key, and a refresh that cannot lose the cache

**Repos.** usdm4 (this entry), branch `120-cdisc-library-key-and-cache`.

**What it was.** The CT and BC libraries read `CDISC_API_KEY`, the CORE code `CDISC_LIBRARY_API_KEY`, so one key could not serve both. The CT, BC and CORE refreshes deleted the cache before fetching, so one failed request lost it. Failures were also quiet: a BC request that failed was logged and the rest saved as if complete, the CORE engine returns nothing for a failed request and that was saved as an empty rule or CT list, and one schema file on disk counted as all of them.

**What changed.**
- `src/usdm4/utility/cdisc_library.py` — new: the one place that reads the key. `CDISC_LIBRARY_API_KEY`; the old name still works, with a `FutureWarning`. Used by `ct/`, `bc/`, `core/` and the tools.
- `src/usdm4/file_cache/file_cache.py` — `replace()` writes beside the old file and swaps it in; `delete()` removed, nothing else used it.
- `src/usdm4/ct/cdisc/library.py`, `library_api.py` — `refresh()`: raises if a package or code list is not received.
- `src/usdm4/bc/cdisc/library.py`, `library_api.py` — `refresh()`: raises if any request fails, if an answer has no list of BCs, or if no BCs come back.
- `src/usdm4/core/core_cache_manager.py` — `refresh()` downloads into a folder beside the cache and swaps the two only when complete. An empty rule list or CT package list counts as missing and is not saved. Every JSONata and schema file is checked for, only the missing ones are fetched, and each is put in place when complete. 14 schema files that are not in the CORE engine's repository are off the list; none of the others refers to them.
- `src/usdm4/core/core_validator.py` — does not save an empty rule or CT package list.
- `tools/ct_cache.py`, `bc_cache.py`, `prepare_core_cache.py` — use the refreshes; exit with an error that says what was not received. `tools/cdisc_bc_download.py` — the shared key, and it reads `.development_env`.
- `tests/conftest.py` — no test sees the developer's own key.
- Tests: `tests/tools/test_library_cache_tools.py`, `tests/usdm4/core/test_core_cache_refresh.py` and `tests/usdm4/utility/test_cdisc_library.py` are new; none uses the network.
- `README.md`, `CLAUDE.md` — the key and the refreshes.
- `docs/issues.md` — N15 and N16 closed.

**Figures.** Dave's pytest passed. Samples 1 to 7, both engines (Dave's runs): the same findings as before the change, no load errors. A real `prepare_core_cache.py --force` into a temporary folder: 207 rules, 214 CT packages, complete; that was before the change to the schema file check, after which the GitHub download was run again for real and was complete. Not run: a CT or BC refresh against the real CDISC Library, which changes the cache files in the repo. No assembler change, so udp_prism was not run.

**Rejected.** Keeping what did arrive when part of a refresh fails: a cache with gaps looks complete. It means one BC that cannot be fetched stops the BC refresh; the error names it.

**Found, not this work.** None.

## 2026-12-23 — GitHub 121: CORE engine 1.0.0, CT and BC caches of 2026-09-25

**Repos.** usdm4 (this entry), branch `121-update-caches-and-core-engine`. Read only: udp_prism (results of a new run), usdm4_protocol, usdm4_fhir, study_definitions_workbench.

**What it was.** The CORE engine was 0.16.0 and the CDISC caches held the 2026-03-27 release. The refreshes brought out four faults. `ct_cache.py` refreshed only the file with the code lists USDM uses, not the file with every list. Where a code list is in two CT packages, the one read last won, even if older. The BC reader ignored a value CDISC fixes for a property (`assignedTerm`, now used in place of a one-value list), and looked values up only in the code lists USDM uses, so values were lost without a failure. CDISC had also renamed two objective levels, so a file that used the old name correctly was reported as wrong.

**What changed.**
- `setup.py`, `requirements.txt` — `cdisc-rules-engine>=1.0.0`. It needs pandas 3.
- `src/usdm4/core/core_validator.py`, `core_validation_result.py`, `validate/compare.py` — CORE-000955 and CORE-000956 run; the exclusion list and `rules_skipped` are gone.
- `src/usdm4/ct/cdisc/library.py`, `config/` — the later release of a code list is kept; `former_names` in `ct_config.yaml` lists the names CDISC has replaced and the release that replaced them.
- `src/usdm4/rules/rule_template.py`, `src/usdm4/fixer/ct_fixer.py` — a former name is accepted in a file that states an earlier release.
- `src/usdm4/rules/library/rule_ddf00155.py` — 2026-09-25 is a release date.
- `src/usdm4/bc/cdisc/library.py`, `library_api.py` — values are looked up in the code list CDISC names, from the file with every list; a fixed value is the property's one response code, except on the topic variable, where it is the BC's own code. The first stage of the refresh shows a heading and a count.
- `tools/ct_cache.py` — refreshes both CT files, each on its own.
- The three cache files, and the CT date in the expected test files.
- `docs/cre_issues.md` — issue 6 resolved, *CRE 1.0.0 upgrade notes* added. `README.md`, `CLAUDE.md` — the version, the refreshes, no `rules_skipped`.
- Tests for each change, and one that CORE reports a repeated study identifier (CORE-000955, CORE-000956).

**Figures.** Dave's pytest passed after the last change, coverage 100%. Engine: the same findings on samples 1 to 7 with 0.16.0 and 1.0.0. CT: 59 lists in the USDM file, 4,139 to 4,157 terms, none removed; the full file 1,273 to 1,371 lists, 10 removed (RACE and ETHNIC among them), none used in usdm4_protocol, usdm4_fhir or udp_prism. BC: 1,487 to 1,659, none removed. CORE cache: 207 rules, 214 CT packages. Samples 1 to 7 gave the same findings in both engines before and after the CT, BC and CORE refreshes. udp_prism, 27 protocols: the only change in the USDM is the CT date; the check results are the same.

**Rejected.** Accepting an old name whatever release the file states: it is wrong in a file that states the new one. Putting back "Total-Body Irradiation" on two radiation therapy BCs (PRDECOD): CDISC names code list C101858 there, which does not hold it.

**Found, not this work.** study_definitions_workbench still shows "Rules skipped" for a CORE run; it falls back to 0. Not changed.

## 2026-12-23 — N9 dropped: udp_prism is not a usdm4 validation set

**Repos.** usdm4 (this entry), docs only.

**What it was.** N9 asked whether to give 21 udp_prism protocols their own frozen baseline under `validate/`. The plan was older than the 234-protocol corpus baseline, which covers what those protocols exercise. Dave dropped it.

**What changed.** `docs/issues.md`, `docs/next_steps.md` — N9 removed. udp_prism runs are still used to check a change to the assembler's input or output.

## 2026-12-23 — GitHub 122: d4k rules checked against CDISC v4.0 and CORE

**Repos.** usdm4 (this entry), branch `122-core-validation`. Read only: CDISC DDF-RA, tag v4.0.0.

**What it was.** N6 and N8 were open. Settling N6 raised the question whether the d4k rules do what CDISC's rules say, and many did not. 25 rules did not check what their text says: 13 read a class or attribute the model does not have and never fired, 6 checked the wrong thing, 5 looked at one of the two study design classes only, and 1 used the wrong codelist. Another 32 were wrong mostly in edge cases, such as null ids and references to ids not in the file, and running every rule against CORE showed more. DDF00081, 125 and 126 always passed and DDF00082 stopped at its first error, because of the way they read the schema. The codelist check did not look at the code system or the version. The tests did not show it: they used mocks given the same wrong names. Loading a file also turned an observational study into an interventional one, and the converter left v3 class names and wrote the code system as `cdisc.org`.

**What changed.**
- `src/usdm4/rules/library/` — the rules corrected. DDF00045 and DDF00140 removed: they are v3 rules, not in CDISC's v4.0 list. DDFSDW001, our own check of the wrapper version, is now D4K00001, so it does not look like a CDISC rule; the engine loads every `rule_*.py`.
- `src/usdm4/rules/rule_template.py`, `primitives.py`, `usdm_ref.py` — the checks that rules share, in one place each. The codelist check covers system, version, code and name.
- `src/usdm4/rules/schema/schema_validation.py` — the four schema rules read CORE's schema (`core/data/usdm-4-0-schema.json`), which is the DDF-RA v4.0.0 API schema plus "no extra attributes" and 22 lists that must not be empty. The copy in `rules/library/schema/` is gone, and with it the direct dependency on `referencing`.
- `src/usdm4/rules/results.py` — a rule with only warnings does not make a file invalid. A new term in an extensible codelist is a warning.
- `src/usdm4/ct/cdisc/releases.py` — new: the CDISC release dates, used by the rules and the fixer. `library.py` — `release_dates()`, `required_codelist()`, `is_extensible()`.
- `src/usdm4/convert/convert.py` — v4 class names, and the right code system.
- `src/usdm4/api/` and the load — a study design keeps its class.
- `src/usdm4/core/core_validator.py`, `src/usdm4/__init__.py`, `validate/core.py` — `verbose` / `--verbose` shows the engine's own output.
- Tests: `tests/usdm4/rules/study_file.py` (a study built from the API classes) and `test_rules_on_study_file.py` (615 cases, a passing and a failing one for every rule). `test_rule_library_against_cdisc.py` holds the library to CDISC's rule list. Mocked rule tests that the study cases replace are gone; 55 are kept (N24.6).
- `docs/cre_issues.md` — issues 5, 6 and 7 are gone in engine 1.0.0; the differences kept, each with its reason.
- `docs/issues.md` — N6 and N8 closed.

**Figures.** Dave's pytest passed after the last change: 4,682 passed, 2 xfailed, coverage 100%. Samples 1 to 7, both engines (Dave's run): CORE's findings are unchanged; d4k's went from 25, 24, 87, 40, 21, 87, 3 to 48, 25, 94, 42, 21, 94, 6: one on sample 1 from a corrected rule, the rest from the schema rules. The differences left are explained in `docs/cre_issues.md`. The corpus was not run, so its counts there are still those of CORE 0.16.0. No assembler change, so udp_prism was not run.

**Rejected.** Accepting a new term in an extensible codelist in silence, as CORE does: a code and name that are both wrong would pass unseen. Keeping the DDF-RA schema file for the four rules: it does not say which lists must not be empty.

**Found, not this work.** None.

## 2026-12-23 — GitHub 123: v3 to v4 conversion removed

**Repos.** usdm4 (this entry), branch `123-remove-v3-to-v4-conversion`. The Python in the other repos of the github folder was searched: none calls the conversion.

**What it was.** `USDM4.convert()` turned USDM v3 JSON into v4. It is no longer needed (Dave). N13 and N14 were both about it.

**What changed.**
- `src/usdm4/convert/`, `USDM4.convert()` — removed, with `tests/usdm4/convert/` and `tests/usdm4/test_files/convert/`.
- `tests/usdm4/helpers/` — `rule_error.py` and the two YAML functions in `files.py` removed; only the convert tests used them.
- `tests/usdm4/rules/test_rules_on_study_file.py` — a DDF00187 case with four XHTML errors in one text. Only the convert tests reached the rule's "and N more" line.
- `src/usdm4/rules/results.py` — a docstring named the deleted baselines.
- `README.md` — the expander example called `USDM4().expander()`, which does not exist; it now uses `Expander`.
- `README.md`, `CLAUDE.md` — the build command deletes `build/` first. `build/lib` still held the convert package, and `python3 -m build --sdist --wheel` builds the wheel in the repo folder, so deleted modules could ship.
- `docs/aims.md`, `docs/lessons_learned.md`, `docs/next_steps.md`, `docs/issues.md` — mentions removed, N13 and N14 closed.

**Figures.** Dave's full pytest after the last change: no failures, coverage 100% (read from its coverage and cache files). The rule code and the assembler did not change, so the samples and udp_prism were not run.

**Rejected.** Keeping the four convert tests that pinned the whole d4k output on converted files: every rule has its own cases on a real study file. Validating v3 files with CORE (`version="3-0"`) is separate and stays.

**Found, not this work.** None.

## 2026-12-24 — Issue register: the issues GitHub 124 finished are closed

**Repos.** usdm4 (this entry), docs only, on branch `124-improve-assembler-output-quality`. Each open issue was checked against the code. GitHub 124 itself is still open (the run on a few protocols and udp_prism are to do) and gets its own entry when it closes.

**Closed**, each with the commit that did it.
- N1 (made-up procedure code) — `aad170b`: no `Procedure` is built.
- N2 (minimum study fails the rules) — `9278527`: a full study is checked by d4k and CORE instead, and the findings accepted on it are listed with reasons in `tests/usdm4/helpers/accepted_findings.py`. The minimum study only has to build.
- N3 (small timeline defects) — `1d69c35`, `9a66e6a`.
- N4 (site-scoped amendment is Global) — not changed: no sender has a site's country, so it stays Global with a warning (Dave, 2026-12-23).
- N11 (empty population label) — `15fd619`: named `POPULATION`, or `STUDY-DESIGN` for a design, with a warning.
- N12 (mixed timing units) — `06624b7`.
- N24.2 (typed input) — `e53a249` to `2c87d73`. The study design assembler still takes the population and timeline assemblers, because it connects their results.
- N24.3 (exception handling) — `5d69a6d`.
- N24.4 and N24.5 (code tables, encoder) — `9c169d2`. `assembler/m11_phase_aliases.py` and some `Encoder` tables stay as names that other repos read.
- N27 (epoch match table) — `e64da7a`. An epoch that matches nothing is typed Treatment, which is intended (Dave).

**What changed.** `docs/issues.md`, `docs/next_steps.md`.

## 2026-12-24 — GitHub 124: better assembler output, and a tidier package

**Repos.** usdm4 (this entry), branch `124-improve-assembler-output-quality`. 23 items, one or more commits each. The register entry above says which issue each of the first 14 closed. usdm4_protocol and usdm4_fhir must send only fields the input schema has: Dave ran both with this version, usdm4_protocol through protocol_corpus.

**What it was.** The assembler made things up (a procedure code, an amendment, an empty address) or lost input without saying so, and the tests compared parts of its output, never the whole. The package around it had copied rule checks, tests on mocks that hid wrong attribute names, a data store that lost instances with a repeated id, and two validation results with different meanings of valid.

**What changed.**
- `src/usdm4/assembler/schema/` — every block is an `InputModel`: an unknown field is an error and no study is built. New: amendment enrollment by cohort, planned enrollment as a range, several strengths, document language. `study.name.compound` is now `compound_code`.
- `src/usdm4/assembler/` — every assembler takes typed input; products, interventions and quantities have their own modules; one failed item no longer loses the study (`BaseAssembler._catch`). Output fixes: epoch types (`house_names.yaml`), activity order (DDF00161), durations not stated, timings in mixed units, names for a population, design or study with no label, names unique across designs, biomedical concepts built once.
- `src/usdm4/ct/codes.py` — new: every C-code the package sets, with the labels that mean it.
- `src/usdm4/ct/cdisc/` — `former_terms` in `ct_config.yaml`: codes and names CDISC has replaced are right in a file that states the earlier release. `C51282` (Clinic) gave 50 false DDF00157 findings on one sample.
- `src/usdm4/rules/` — checks that several rules made are methods of `RuleTemplate`; `data_store/` keeps every instance, with its own path and parent.
- `src/usdm4/base/validation_result.py` — new: both engines' results share one interface; valid means that rules ran and found nothing worse than a warning.
- `src/usdm4/core/engine_environment.py` — new: each CORE run has a temporary folder, one run at a time; the JSONata files ship with the package.
- `src/usdm4/api/study_version_queries.py` — new: the queries of `StudyVersion`. The deprecated ones are gone, except `USDM4.from_json`, which other repos call.
- `setup.py` — Python 3.12 or later, pandas 3 only; the one list of runtime dependencies.
- `tests/usdm4/integration/` — a full study against both engines (`helpers/accepted_findings.py` has the findings accepted, with reasons), every saved study (`test_saved_studies.py`), and seven real files (`test_samples.py`).
- Closing review — four places where input was lost, all older than this issue: a study with only a `label` was not built, "Pending Review" became Draft, a footnote marker on a repeat linked to nothing, and an arm's `planned_enrollment` and an organization's `description` were dropped without a warning.

**Figures.** Dave's full pytest after the last change: no failures, coverage 100% (read from its coverage and cache files). protocol_corpus, before the closing review's fixes: 43 protocols, nothing worse, USDM the same as the previous package apart from the random study id. After them: `repeating`, 12 protocols, nothing worse, USDM and d4k findings the same again. udp_prism was run after item 21 and not after the closing review's fixes; the saved M11 studies in the tests did not change. The samples through both engines are in `test_samples.py`, with live CORE on the two small files and saved CORE counts for the rest.

**Rejected.** Hiding the pandas warnings that the CORE engine causes (Dave: a warning says something is wrong). Typing an epoch that matches nothing as anything but Treatment. A second issue for the package work: Dave wanted it in this one. Live CORE on all samples in every pytest run: it added over 5 minutes.

**Found, not this work.** None.

## 2026-12-24 — GitHub 125: a region's code is labelled UN M49

**Repos.** usdm4 (this entry), branch `125-label-region-codes-un-m49`. usdm4_fhir GitHub 86 (the FHIR system of an amendment's region) is the other half, with its own entry.

**What it was.** A region ("Europe") is looked up in the ISO 3166 country file, which gives each country the UN M49 code of its region (150). The code was stored with the country code system, "ISO 3166 1 alpha3"; ISO 3166 has no code for a region.

**What changed.**
- `src/usdm4/ct/iso/iso3166/library.py` — `region_system`, "UN M49".
- `src/usdm4/builder/builder.py` — `iso3166_region_code` uses it. Code, name and version are unchanged, and a country keeps its ISO system.
- `src/usdm4/assembler/amendments_assembler.py` — a region that is not found is reported as not in UN M49.
- Tests: `test_builder.py`, `test_iso3166_library.py`, `test_amendments_assembler.py`; saved study `expected_TCBCPT_02.json`, the label in two places. `README.md` — what `regions` take.
- `docs/lessons_learned.md` — what the tests need after a refresh of the CORE cache.

**Figures.** Dave's pytest passed on the Mini, after its CORE engine and cache were brought up to date. udp_prism run 2026-12-24: no figure moved.

**Rejected.** None.

## 2026-12-27 — GitHub 126: final UDP alignment, five parts

**Repos.** usdm4 (this entry), branch `126-final-udp-alignment`. One issue in each of usdm4, usdm4_protocol (GitHub 195) and usdm4_fhir (GitHub 87), a comment and a commit per part with one numbering across the three; parts 6 and 11 to 14 touch this repo. The whole list is in usdm4_fhir `memory.md`, same date.

**What it was.** Values the UDP mapping sheet 04.04 and the demo app carry had no place in the assembler input, or were filled in with something the source did not say.

**What changed.**
- Part 6 — `assembler/product_assembler.py`: a product's label is its proprietary name (M11 C71898) and nothing else; it is no longer filled from the product name. `api/study_version_queries.py`: `StudyVersion.proprietary_names()`. New `ruff.toml` for ruff 0.17, all findings cleared, output unchanged.
- Part 11 — `assembler/objectives_assembler.py` `_by_name_and_label`: an intervention is found by its name before any label, so one intervention's label no longer hides another's name and an estimand links to the right one.
- Part 12 — `assembler/timeline/blank.py` (new): a planned duration of trial participation with no timeline gets a blank main timeline to hold it, marked with extension 036 (`BTL_EXT_URL`). `assembler/schema/study_design_schema.py`: `IndicationInput` and `CodeInput`, so a condition keeps its codes.
- Part 13 — `assembler/schema/population_schema.py`, `assembler/population_assembler.py`: `age_min_unit` and `age_max_unit`; without one, `age_unit` applies to both as before.
- Part 14 — `assembler/product_assembler.py`: a dose form the assembler had to default to Unknown is marked with extension 037 (`DFP_EXT_URL`): none supplied, or not decoded with the text given. One coded, or held as an EDQM alias, has no mark.
- `tests/usdm4/api/test_extensions_d4k.py` (new): no extension name or address is used twice.

**Corrected in part 13.** Part 12 gave the blank timeline mark the constant name `TLP_EXT_URL`, already the profile timeline's placement (014), so a placement was written as 036. `test_timeline_pin` showed it.

**Figures.** In udp_prism: 1.1.2 round trip 19 known differences to 0 (part 12); app import 0 unexplained. Dave's full pytest passed 2026-12-27.

**Rejected.** An extension for the participation duration: USDM holds it on the main timeline (Dave: "create a blank main timeline").

**Closed 2026-12-28.** The branch was checked against main for unused code and support of old versions: none.

## 2026-12-28 — GitHub 127: "Adverse Event" finds the live concept, not the retired one

**Repos.** usdm4 (this entry), branch `127-adverse-event-returns-retired-concept`. Found in the Excel pilot.

**What it was.** The biomedical concept index took every synonym, then every name, so a name always won. CDISC's cache still holds 26 retired entries of 1659, and the name of one, "Adverse Event" (C41331, disposition variables), is also a synonym of live concepts. Where several live concepts share a synonym, the last in the cache won, by accident of file order.

**What changed.**
- `src/usdm4/bc/cdisc/library.py` — `_create_bc_index`, later entries winning: retired synonyms and names, live synonyms, general synonyms, live names. Retired: the decode of the code ends in `[RETIRED]`. General: a synonym of the live concept named "<synonym> Free Text Format", CDISC's naming for the general one.
- `tests/usdm4/bc/cdisc/test_library.py` — which concept a name finds is tested on the packaged cache; the mock concepts have a code.

**Figures.** Old and new index compared over the whole cache: the same lookups exist and five give another concept. Adverse Event, Clinical Event, Medical History, Concomitant Medication and Procedure now give their Free Text Format concept. Dave's full pytest passed 2026-12-28. No udp_prism run: its USDM files hold no biomedical concepts.

**Rejected.** An entry in the code for "Adverse Event" alone (Dave: nothing specific to these concepts). The concept with the fewest variables: it changed 83 lookups, some for the worse ("Radiation Therapy" gave the breast cancer one). Putting concepts without a pre-specified flag first: "Medical History" gave one single diagnosis.

**Left as it is.** Over 300 other synonyms shared by several live concepts are still settled by file order.

**Found, not this work.** None.

## 2026-12-28 — 0.31.0 released, with a release skill

**Repos.** usdm4 (this entry). The skills are Dave's, not in the repo.

**What it was.** The work since 0.30.0, GitHub 98 to 127, was built and not released. The plan said 102 to 127, but 98 to 101 also came after the 0.30.0 tag. The repo had a skill for closing an issue and none for a release.

**What changed.**
- `release-usdm4` skill — the six steps of the raw_docx one: contents, ruff, tests, build and upload, tag, release note. It covers this repo only (Dave deals with the repos that use it).
- `CLAUDE.md` — a release is made with the skill; `build` is deleted before a build, `dist` keeps the earlier versions, and only the new version's files are uploaded.
- `README.md` — the build and upload commands, the same way.
- `docs/next_steps.md` — the release removed.

**Not logged before.** Two pieces of work in this release had no entry:
- 2026-12-24 (its commit names no GitHub issue): the findings of a review of the whole repo. A date that is not full is left out with a warning (`assembler/parsing.py`); everyday country names are known (`ct/iso/iso3166/common_names.py`), and a country or region that is not known is reported; a repeated administration, endpoint, objective, estimand, intercurrent event or substance name gets a number and is no longer dropped; lists linked by `previousId` and `nextId` are read in one place, and a list of one is no longer empty (`api/chain.py`); the expander stops at a timeline run from itself and at an instance with no timing (`expander/expander.py`, `timing_chain.py`); `Study` has `extensionAttributes`; `twine` 7.
- 2026-12-27 (its commit names no GitHub issue): a later column may be timed from the timeline's start when the first column is, for follow-up visits such as "4 and 20 weeks after surgery" (`assembler/schema/schedule_timeline_schema.py`, `assembler/timeline/plan.py`).

**Figures.** Ruff 0.17.8 clean on 584 files. Dave's full pytest passed. The wheel and the sdist hold the 479 files of `src/usdm4`, no more and no fewer, each the same. Installed from the wheel on a clean Python 3.12, all 211 d4k rules ran with no exception. The files on PyPI are the ones built. Before the build, `build/lib` held 140 files no longer in the source, DDF00045 among them: the wheel would have shipped them.

**Rejected.** A check in the skill of the other repos that use usdm4 (Dave).

**Found, not this work.** None.
