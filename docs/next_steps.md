# Next Steps

This repo's current slice: which open issues are being worked, in what order. **Rate of change: weekly — rewritten wholesale, never appended to.** A finished item is deleted; its record is the entry in `memory.md`.

The docs: `aims.md` (what the package is for), `issues.md` (open problems, `N<n>`),
`spec/` (designs — `spec/timeline_assembler.md`), `cre_issues.md` (CORE vs d4k reference),
`lessons_learned.md` (durable lessons).

State of the rule library: all 210 V4 DDF rules covered (207 implemented, 3 delegated to
DDF00082's schema check).

## Next steps

Release first: 0.31.0, GitHub 102 to 115. All of it is in the code; PyPI has 0.30.0, and usdm4_protocol and usdm4_fhir already require 0.31.0. It goes with their GitHub issues:

| usdm4 | usdm4_protocol | usdm4_fhir |
|---|---|---|
| 102 amendment reason free text | 150 | 62 |
| 103 devices (both sides of the contract changed) | 154 | 63 |
| 105 no enrollment built when none is given | 158 | 64 |
| 108 several study designs | 163 | |
| 109 section 9.2 reporting rows | 165 | 65 |
| 113 sponsor signatory | 169 | 75 |
| 114 prior amendments details location | 170 | 75 |
| 115 decimal enrolment percentage | 192 | 80 |

Before it: a full pytest on the code as it stands. Dave's run on GitHub 104 (ISO 11239 dose forms) was never reported; his runs on the later issues passed. The dose forms change step 1 only, until usdm4_fhir can send them.

When CDISC publishes: drop the Signed By extra code (`tools/extra_ct.yaml`, GitHub 113) once there is a signatory role term; replace the section 9.2 extension classes (GitHub 109) once USDM 4.1 has the class.

Latest figures (NCT05676931, d4k, GitHub 106 fixer before the URI-safe pass): 3,259 → 1,538 findings; DDF00083 2,338 → 3; DDF00035 25 → 667, unmasked by unique ids (N24.7), now equal to CORE-000427's 667.

Normal development: one issue at a time, gate is tests and pins. Test inputs are written here in `usdm4`'s structured form — nothing waits on
`protocol_corpus` ground truth.

1. N24.1 — one import path for the package in tests. First: every later fix needs tests that
   test what they appear to.
2. N22, N23 — the validators must not report a clean result when rules did not run.
3. The small bugs: N14–N21 and N31, then N1.
4. N24.2–N24.11 in number order, one at a time; N24.4 and N24.5 together, N24.6 and N24.7
   together.
5. Then N2 (from CORE-000938), N11, N3.

Outside the order: M1 is to be raised with CDISC for USDM v4.1. Dave to decide: N9 (drop?) and N7
(retest on CORE engine 1.0.0 before raising).
