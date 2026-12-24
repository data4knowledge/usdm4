# USDM4 — open issues

Problems that need solving. Open items only: when one is closed, delete its row and its
section (the session log, `memory.md`, records how it was closed). `next_steps.md` says
which of these is being worked and in what order.

Two series. `N<n>` is `usdm4` itself. `M<n>` is a CDISC model issue: the USDM has to change, so it
is to be raised with CDISC for v4.1, not fixed here.

Numbers are never reused. A group of related issues shares one number with
sub-issues `N<n>.<m>`, `m` from 1; the group closes when its last sub-issue does. A GitHub issue, when one is raised, is noted on the
row.

| #  | Issue | Area |
|----|-------|------|
| N5 | `test_example_2` xfail — 243 findings on `example_2.json` | rules / fixtures |
| N7 | Upstream CRE bugs not yet raised with the CRE team | CORE |
| N24 | Structural tidy-up (N24.6–N24.11, below) | package |
| N24.6 | Rule library copy-paste; leftover generator markers | rules |
| N24.7 | Data store loses duplicate ids; rules read its private fields | data_store / rules |
| N24.8 | CORE wrapper mutates global and installed state, duplicates the cache manager | CORE |
| N24.9 | `StudyVersion` carries a query layer | api |
| N24.10 | The two validation result types are not parallel | rules / CORE |
| N24.11 | Packaging, coverage-gate artefacts | package |
| N32 | "Signed By" extra code to be dropped when CDISC publishes a signatory role term | ct |
| N33 | Section 9.2 reporting extensions to be replaced when USDM v4.1 has the class | api / assembler |

### CDISC model issues, to be raised for USDM v4.1

| #  | Issue | Model element |
|----|-------|---------------|
| M1 | A required string attribute accepts `""` (no minimum length), so an empty version identifier passes | `StudyVersion.versionIdentifier`, `StudyDefinitionDocumentVersion.version` |

---

## N5 — `test_example_2` xfail

`tests/usdm4/test_package.py::test_example_2` is `xfail(strict=True)`: the V4 rule library
fires 243 findings on `example_2.json` across 23 rules (2026-12-23). When the file produces none, the
xfail turns XPASS and the run fails — the signal to remove the marker.

- **Fixture drift** — DDF00157 (50), DDF00199 (2) (invalid CT codes/decodes), DDF00075 (33,
  activities with no leaf references). Fix the fixture, or for DDF00075 reconsider the rule's
  strictness.
- **Rule interpretation** — DDF00010 (108) checks `(instanceType, name)` model-wide, matching CORE's
  JSONata; the rule text says "same parent class", and `SubjectEnrollment` names repeat across
  amendments. The mirror-CORE policy (`cre_issues.md`) says keep it; the question is whether
  this is a case for a spec change.
- **The rest** — 50 findings: DDF00006, 00035, 00039, 00101, 00126, 00153, 00164, 00165, 00172, 00181,
  00182, 00185, 00187, 00188, 00189, 00201, 00236, 00247, 00259. Triage per finding before
  working it.

## N7 — Upstream CRE bugs not yet raised

Seven of the ten numbered issues in `cre_issues.md` are still in engine 1.0.0: 1, 2, 3, 4, 8, 9 and 10 (retested 2026-12-23). Each carries a *Suggested fix* for the CRE team, none is recorded as raised, and each needs a workaround here. Issues 5, 6 and 7 are resolved.

## N24 — Structural tidy-up

From a structure and design review on 2026-09-27. The design holds; the problems are layers of
guards, copies and workarounds added session by session. Sub-issues are closed one at a time
(delete the row and section); N24 closes when the last one does. Order is set in
`next_steps.md`. Leave alone: the `timeline/` split, `Naming`, `IdManager`, `TagResolver`,
`FileCache`, the `RuleTemplate` contract and `RuleOutcome`.

### N24.6 — Rule library copy-paste; leftover generator markers

Three pairs of rules still have identical `validate` bodies (00097/98, 00132/133, 00234/235) and
00164/165 are near copies. `_is_specified` is copied into 5 files and the copies disagree on
whitespace. 133 files still say `MANUAL: do not regenerate`; there is no generator. 55 rules still
have a test file on mock data, because the study cases do not reach their guards for entries that
are not instances. Needed: shared checks for the copies; unused primitives removed; strip the
markers; drop the guards and the mock tests with them.

### N24.7 — Data store loses duplicate ids; rules read its private fields

`DataStore` (`data_store.py` ~lines 88-94) overwrites an earlier instance with the same id; the
`DUP_ID` error it records is never read. DDF00083 re-walks the raw JSON to find duplicates;
four rules read `_ids` / `_parent` directly (00010, 00260, 00027, 00044). Needed: keep every
instance; expose `duplicate_ids()`, `parent_of()`, `all_instances()`; the engine reports the
store's errors.

Because one object is kept per id, rules that walk `instances_by_klass` see one of each
duplicated object, so d4k counts on a file with duplicate ids are a floor (was N30, found with
GitHub 106). On NCT05676931, fixing the ids moved DDF00035 from 25 to 667 (CORE-000427: 667)
and DDF00260 from 11 to 35. DDF00083 walks the raw JSON and is not affected.

### N24.8 — CORE wrapper mutates global and installed state, duplicates the cache manager

`core_validator.py` changes the working directory, `sys.stdout`/`sys.stderr`, logging and
`os.environ`, and copies files into the installed `cdisc_rules_engine` package (skipped if
present, so `--force` never reaches them; fails on a read-only install). It downloads rules and
CT itself, duplicating `core_cache_manager.py`. Cache resources come from GitHub `main`,
unpinned. Needed: the validator reads only from the cache manager; side effects in one context
manager, or the engine in a subprocess.

### N24.9 — `StudyVersion` carries a query layer

`api/study_version.py`: ~77 methods on a data class, ~20 hard-coded NCI codes, return types
wrong on several (`*_identifier_text` annotated `StudyIdentifier`, return `str`;
`official_title` etc. annotated `StudyIdentifier`, return `StudyTitle`).
`_identifier_scoped_by_org` raises `KeyError` on a dangling organisation reference. Needed: a
query module with named constants; thin delegates on `StudyVersion` for downstream callers.

### N24.10 — The two validation result types are not parallel

`results.py` says `RulesValidationResults` and `CoreValidationResult` are parallel. They are
not: `is_valid` means "no errors, warnings allowed" in one and "rules ran, no findings" in the other;
`to_dict()` returns a list in one and a summary dict in the other. `validate/` rebuilds
serialisation in three places. Needed: one shared interface; move `validate/d4k.py`'s serialisation into `results.py`.

### N24.11 — Packaging, coverage-gate artefacts

- `setup.py`: no `python_requires` (the engine needs 3.12+); `python-dateutil` pinned exactly;
  `typing_extensions` imported but not declared; `tests_require` deprecated;
  `requirements.txt` repeats every runtime dependency.
- `--cov-fail-under=100` with no `pragma: no cover`: 7 `*_branches.py` test files and ~21
  test docstrings citing source line numbers that go stale on every edit; deprecated methods
  (`USDM4.from_json`, `StudyVersion.sponsor`) kept alive by their tests. Needed: allow
  `pragma: no cover` on defensive branches, drop the line-number docstrings, remove deprecated
  methods with their tests.
- Tests use paths relative to the working directory; ~20 files each define their own
  `"src/usdm4"` root helper. One `conftest` fixture based on `__file__`.

## N32 — "Signed By" extra code is a stand-in

Waits on CDISC. The M11 Sponsor Signatory's study role uses NCIt C125891 "Signed By", added to the Study Role codelist (C215480) through `tools/extra_ct.yaml` because CDISC has no term for it (GitHub 113). When CDISC publishes one, remove the entry, rerun `tools/m11_ct.py` and use the new code.

## N33 — Section 9.2 reporting rows held as extensions

Waits on USDM v4.1. USDM 4.0 has no home for the M11 section 9.2 reporting table, so each row is held as d4k extensions 024 to 033 on `StudyVersion` (GitHub 109). CDISC has proposed a v4.1 class, one row per event type. When it is published, replace the extensions with it.

## M1 — A required string attribute accepts `""`: `versionIdentifier` empty passes

Was N26. Found 2026-10-06 in udp_prism. ICH M11 makes Version Number optional; a protocol
that prints none (ICH_M11 1776 / 2060, both amendments) has no version to give.
usdm4_protocol stores `StudyVersion.versionIdentifier = ""` (and the protocol document
version `""`) rather than invent one. usdm4_fhir's export wrote `"1"` in its place, so the
round trip changed the value; udp_prism chose to keep the empty value end to end (Dave,
2026-10-06), which needs this USDM behaviour to stay as it is today.

**The point.** In the USDM 4 schema (`core/data/usdm-4-0-schema.json`)
`versionIdentifier` is required, typed `string`, with no `minLength`, so `""` is valid.
The same holds for `StudyDefinitionDocumentVersion.version`. A required identifier that may
be empty is against the spirit of USDM (Dave): it should be `minLength: 1`, and a source
that does not state a version should say so in a recognisable way rather than with an
empty string.

**No rule catches it.** DDF00126 ("required properties have at least one value") checks the file
against this schema in both engines. The schema gives `name` a `minLength` but not
`versionIdentifier`, so `""` passes in both (run 2026-12-23).

**Not a usdm4 code change on its own.** The schema is the DDF's; `usdm4` follows it. Options:
raise with DDF (`minLength: 1` on required identifier strings, or a rule that required
strings are non-empty), and decide what a producer writes when the source has no version.
Until then usdm4 accepts `""` and udp_prism keeps it.

**v4.1 draft.** DDF-RA `release-4-1-0` (c2e8925, 2026-12-17): `versionIdentifier` is still a required
`string` with no `minLength`.
