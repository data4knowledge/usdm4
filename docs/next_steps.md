# Next Steps

This repo's current slice: which open issues are being worked, in what order. **Rate of change: weekly — rewritten wholesale, never appended to.** A finished item is deleted; its record is the entry in `memory.md`.

The docs: `aims.md` (what the package is for), `issues.md` (open problems, `N<n>`),
`spec/` (designs — `spec/timeline_assembler.md`), `cre_issues.md` (CORE vs d4k reference),
`lessons_learned.md` (durable lessons).

State of the rule library: all 210 V4 DDF rules covered (207 implemented, 3 delegated to
DDF00082's schema check).

## Next steps

Release first: GitHub 102 (with usdm4_protocol 150, usdm4_fhir 62) and GitHub 103 (with usdm4_protocol 154, usdm4_fhir 63; both sides of the device contract changed). GitHub 105 (no enrollment built when none is given) goes with usdm4_protocol 158 and usdm4_fhir 64. GitHub 104 (ISO 11239 dose forms) is on its branch, Dave's pytest not yet reported; it changes step 1 only until usdm4_fhir I-13. GitHub 103 also carries the coverage work: Dave's full pytest after the last test fixes is not yet reported; the target is 100%. GitHub 115 (a decimal enrolment percentage kept; never 0 for a value that is not a number) is ready, Dave's pytest and udp_prism run passed; the same cut to a whole number is left in usdm4_protocol N225 and usdm4_fhir P-24. GitHub 106 (`USDM4().fix()`, `tools/fix_usdm.py`) and GitHub 107 (builder CT libraries load on first access) are being merged; Dave's full pytest passed on both.

GitHub 108 (several study designs in one assembly: `study_designs`, criteria shared, objectives per design) is built on `108-assembler-builds-multiple-studydesigns`, Dave's pytest passed at 100% coverage; it goes with usdm4_protocol 163. GitHub 109 (9.2 reporting rows as extension classes) is built, Dave's pytest passed; it goes with usdm4_protocol 165 and usdm4_fhir 65. Replace the extensions when USDM 4.1 publishes the class.

GitHub 111 (a profile attached at the timepoints it runs from: `attaches_at`, `ScheduledActivityInstance.timelineId`) is built on `111-attach-profiles-at-timepoints`; Dave's full pytest passed; protocol_corpus builds against it.

GitHub 112 (prior protocol amendments from M11 12.3: `prior_amendments`, chained by `previousId`, primary reason Other "Not in source document", Global scope) is built on `112-assemble-prior-protocol-amendments`; Dave's pytest passed; usdm4_protocol reads 12.3 into it next, then usdm4_fhir sends and reads it (mapping 04.01 rows 314 to 321).

GitHub 113 (the M11 Sponsor Signatory as a person under an NCIt "Signed By" study role, its location in extension 034; extra codes from `tools/extra_ct.yaml`) is built on `113-sponsor-signatory-as-person`; Dave's pytest passed; goes with usdm4_protocol 169 and usdm4_fhir 75; udp_prism run 2026-12-06 clean. Drop the Signed By extra code when CDISC publishes a signatory role term.

GitHub 114 (the M11 12.3 alternative location, extension 035 on the study version) is built on `114-prior-amendments-details-location`; Dave's pytest passed; goes with usdm4_protocol 170 and usdm4_fhir 75; udp_prism run 2026-12-06 clean.

GitHub 110 (`RefResolver` replaced by `referencing`) is built on `110-replace-deprecated-jsonschema-refresolver`; Dave's full pytest passes with no warnings.

Latest figures (NCT05676931, d4k, GitHub 106 fixer before the URI-safe pass): 3,259 → 1,538 findings; DDF00083 2,338 → 3; DDF00035 25 → 667, unmasked by unique ids (N30), now equal to CORE-000427's 667.

Normal development: one issue at a time, gate is tests and pins. Test inputs are written here in `usdm4`'s structured form — nothing waits on
`protocol_corpus` ground truth.

1. N24.1 — one import path for the package in tests. First: every later fix needs tests that
   test what they appear to.
2. N22, N23 — the validators must not report a clean result when rules did not run.
3. The small bugs: N14–N21 and N31, then N1.
4. N24.2–N24.11 in number order, one at a time; N24.4 and N24.5 together, N24.6 and N24.7
   together.
5. Then N2 (from CORE-000938), N11, N3.
6. Products, for usdm4_fhir P-17. Devices with an embedded product are done (GitHub 103).
