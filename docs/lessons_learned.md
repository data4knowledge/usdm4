# USDM4 — Lessons Learned

Distilled from completed work. Kept short on purpose — the code is the source
of truth, this file captures the *why* and the non-obvious.

## 1. Assembler input schema (Pydantic at the boundary)

**What was done.** `Assembler.execute()` used to accept an untyped `dict`, and
failures surfaced deep inside sub-assemblers as `KeyError` / `AttributeError`
with no context. Added Pydantic schemas at the boundary in
`src/usdm4/assembler/schema/` — `AssemblerInput` plus seven domain schemas
(identification, document, population, amendments, timeline, study_design,
study). The assembler validates input, calls `model_dump()`, and passes plain
dicts to the sub-assemblers unchanged.

**Why this shape.**

- The *boundary* is where unknown input enters the package. Validating there
  produces one error report at one place, rather than a cascade of
  `KeyError`s.
- Keeping the sub-assembler internals dict-based meant no rewrite of the
  existing chain — strictly additive.
- `ConfigDict(strict=False)` is the production default: callers who pass
  slightly loose input still work. A `validate_strict()` helper catches
  quality issues during development.

**Lesson.** When you own both sides of an interface (external callers and
internal chain), validate once at the door, then let the internals use
whatever shape they already expect. Pydantic's `model_dump(by_alias=True)` is
essential — export schema domains (`usdm4.assembler.schema.AssemblerInput`
and siblings) so packages like `usdm4_protocol` can construct typed input
directly.

## 2. Lazy CT library loading

**Before:** `Builder.__init__()` eagerly loaded four CT libraries (CDISC CT,
CDISC BC, ISO 3166, ISO 639). Every test that constructed a `Builder` or
`Assembler` paid a 3+ second penalty.

**After:** Libraries are instantiated but not loaded. `_ensure_ct_loaded()`
is called at the start of every method that actually reads CT data. First
call loads; subsequent calls are a cheap boolean check.

**Impact on the test suite:** ~80 s → ~50 s for ~1,540 tests (38 % faster).

**Lesson.** An expensive resource should do the minimum at construction time.
If a method genuinely needs the resource, have it be the one that calls
`_ensure_X_loaded()`. Do this even when "production code always needs it" —
tests are the caller you'll have most often, and lazy initialisation is
free in the steady state.

## 3. Test-suite performance — the real bottleneck is import-time work

The CT library problem surfaced as slow *setup* times (3–4 s per test file).
Per-test work looked fine in isolation (~50 ms each) but the sum was dominated
by module-import-time cost that pytest pays for every file that imports the
Builder directly or indirectly.

**Lesson.** When "individual tests fast but total run slow", look at setup
vs call times in `--durations=50`. Module-import cost is invisible in
per-test profiling; it masquerades as fixture / conftest overhead.

## 4. V3 → V4 merge (zero remnants)

Merging `usdm3` into `usdm4` followed a fixed sequence:

1. **Catalogue** — `grep -rn "usdm3"` across `src/` and `tests/`; group by
   submodule; list consumer files.
2. **Copy** modules to their target locations verbatim, without editing.
3. **Rewrite imports** with a single sed-style pass (`from usdm3.X` →
   `from usdm4.X`) that skips wrapper files matching a specific regex.
4. **Inline wrapper bodies** (files like `from usdm3.rules.library.rule_ddf#####
   import RuleDDF##### as V3Rule`) by copying the v3 source in, adjusting its
   relative import, and preserving any v4-specific override.
5. **Drop the dependency** from `setup.py` and add the transitive deps that
   were coming in via v3 (`jsonschema`, `pyyaml`, `requests`, `pydantic`).
6. **Verify** with a fresh `grep -r "usdm3"` (returns nothing) plus the
   existing test suite.

### Pitfalls that cost time

- **"Wrapper" files often aren't just `pass`.** Of 25 v3-wrapper files in
  `usdm4.rules.library/`, five carried v4-specific overrides — e.g.
  `RuleDDF00105` used `["InterventionalStudyDesign",
  "ObservationalStudyDesign"]` as its scope instead of v3's generic
  `["StudyDesign"]`. Blindly inlining the v3 body lost those overrides and
  caused real behaviour change (16 false-positive findings per test
  fixture). Detect overrides by line count / presence of `def` in the
  wrapper file before inlining.
- **Broken dead code can exist in v3.** `usdm3/bc/cdisc/bc_library.py` had
  its entire class body commented out and didn't parse. Nothing imported
  it — we simply didn't carry it over. Check `py_compile` on every copied
  file; skip anything that fails.

### Diagnostic lesson

After the merge, `grep -r "usdm3"` showed zero hits but 16 rule findings
appeared on test data that previously had none. `inspect.getsource()` on
the affected rule object showed the *actual* source file Python had
resolved to — that's what revealed the missing override. For silent
behaviour changes after structural moves: use `inspect.getsourcefile()`
and `inspect.getsource()` on the live class; trust those over `cat`ing
files, because `__mro__` lookups can land on a different file than you
think.

## 5. Two-stage rule generator

Rather than going directly from CORE + xlsx → Python, we emit an
intermediate YAML per rule first, then generate Python from that.

**Why two stages.** The intermediate YAML is reviewable in under a minute per
rule. The alternative — reviewing ~200 Python rule bodies — took an order of
magnitude longer and missed misclassifications. The YAML concentrates what
matters (`class`, `attribute`, `scope`, `predicate`, `message`) and hides
boilerplate.

**Classifier confidence bands** matter more than precise labels:

- `HAS_IMPLEMENTATION` — existing working code. Preserve, extract metadata
  from the code, cross-check against CORE inference.
- `HIGH_*` — mechanical from CORE structured conditions. Emit working Python.
- `MED_TEXT` — CORE is JSONata string; rule text matches a known idiom.
  Flag `review_required: true`.
- `LOW_CUSTOM` — no pattern match. Emit stub with CORE JSONata preserved as a
  reference comment for later hand-authoring.
- `STUB` — not in CORE at all.

### Design decisions that held up

- **DataStore primitives are the authoritative API for rule bodies.** Generated
  code should prefer `data.instances_by_klass(X)`, `data.parent_by_klass(id,
  [...])`, `data.instance_by_id(id)` over raw JSON walking. Hand-written rules
  already did this; generated rules must match that style for reviewability.
- **Existing implementations are the ground truth, not the CORE inference.**
  Stage 1 introspects `rule_ddf#####.py`; if a real `validate()` exists, the
  YAML is populated from the code (class, scope, predicate, failure
  messages), not from CORE. This prevented stage 2 from overwriting working
  code with stubs.
- **`# MANUAL: do not regenerate` sentinel.** Hand-authored rules survive
  regeneration when the marker is present in the file.

### JSONata translator — narrow coverage is fine

Pattern-matching translator for 5 patterns (cross-instance unique,
intra-attribute unique, subset within scope, incompatible codes,
at-least-one-of) covers 8 of 92 JSONata rules. Not more — CORE's 92 JSONata
rules have rule-specific shapes and a narrow translator hits its ceiling
fast. Still worthwhile because the translated bodies are idiomatic Python,
not runtime JSONata.

### Predicate dispatch extends MED_TEXT coverage with review-flagged code

MED_TEXT rules have CORE conditions as JSONata strings the narrow
translator can't parse — but the rule *text* matched a known idiom during
stage 1, so the YAML carries a text-inferred `predicate` plus class /
attribute / scope. Stage 2 dispatches MED_TEXT by predicate the same way
HIGH_* dispatches by classification, reusing the same body renderers
(`render_body_required_attribute`, `render_body_unique`, etc.) plus two
new ones (`render_body_idref`, `render_body_mutex_listed_attrs`).

Generated code from text-inferred predicates carries a
`# GENERATED — predicate inferred from rule text, please review.` header
so the reviewer knows the confidence is lower than structured-CORE
generation.

Coverage delta from one dispatch extension:

- 15 / 15 `required-attribute` → real
- 11 / 11 `id-reference-resolves` → real
-  4 /  7 `unique-within-scope` → real (3 stubbed, no scope in YAML)
-  0 /  2 `format` → stub (format kind wasn't ISO 8601 duration)
-  0 /  2 `mutual-exclusion` → stub (needed ≥ 2 attrs, had only 1)
-  0 / 24 `conditional` → stub (rule-specific "if X then Y", no template)

~30 rules moved from stub to generated body in one pass. The `conditional`
bucket is the honest ceiling — each one is bespoke logic.

### Generator pitfalls

- **CORE's `instance_type` ≠ xlsx entity.** CORE walks into child classes
  (e.g. `Code`) when the semantic rule is about the parent's list attribute
  (`StudyVersion.businessTherapeuticAreas`). When they disagree and the
  xlsx attribute is plural, the rule is almost always intra-attribute
  uniqueness on the parent's list. Emit that, not cross-instance on the
  CORE class. This one bug alone produced 424 false-positive findings.
- **Not every CT pair has a codelist.** Generate `_ct_check(config, X, Y)`
  only after calling `CTLibrary.klass_and_attribute(X, Y)` at *generation
  time*. If it returns None, emit a stub — a runtime `CTException` is
  worse than a `NotImplementedError` because it's a crash, not a rule
  outcome.
- **JSONata variable leakage.** If the stage-1 attribute starts with `$`,
  the extractor picked up a JSONata variable name by mistake. Treat as
  unresolved and stub.
- **Text classifiers fold "at least one of A or B" into "required A".**
  The `required-attribute` regex matches "must be specified" which also
  appears in "at least X or Y must be specified". DDF00030 ("At least
  the text or the family name must be specified for a person name") was
  generated as a required-attribute check on `text` only, missing the
  alternation. Generated code is a starting point; the
  `# GENERATED — please review` header is doing real work.

### Retired 2026-05-02

Once all 210 V4 rules were implemented, the generator was removed: the
intermediate YAMLs (`src/usdm4/rules/intermediate/`, 205 files) and the
three scripts (`generate_rule_intermediate.py`, `generate_rule_python.py`,
`translate_jsonata.py`). The engine never read the YAMLs, and 119 of them
no longer matched their hand-rewritten rule — DDF00249's still described a
`criterionItem` field that doesn't exist, which cost investigation time. A
future rule library (USDM 4.1, say) would regenerate from its new sources,
not reuse the old snapshot. `tools/prepare_core_cache.py` stays; CORE
validation needs it. New rules are written by hand — §9.

## 6. Debugging patterns that paid off repeatedly

- **Staged diagnostic programs.** For silent pipeline failures (everything
  returns None with no error), build a small script that runs each stage
  independently, printing counts and types between stages. Catches the
  silent-exception pattern (top-level try/except returns None for every
  failure mode).
- **Sanity-check the shape before trusting the field.** When YAML / xlsx /
  CORE agree on a class but disagree on an attribute, prefer the xlsx
  attribute (the human-curated source). When they disagree on the class,
  prefer the xlsx entity if the attribute is list-shaped; otherwise prefer
  CORE's `instance_type`.
- **Protect existing tests from regeneration by default.** When a test file
  already exists, the default is "preserve it". Explicit `--overwrite-tests`
  flag required to replace. The tests/usdm4/rules/test_rule_ddf00105.py
  file had a sophisticated hand-authored mock-based test; a naïve
  regeneration would have lost it silently.
- **Severity is a silent trap when hand-authoring.** When you write a rule
  body by hand, `RuleTemplate.ERROR` is the natural default. But a rule's
  severity is determined by the xlsx (surfaced in the YAML's `severity`
  field) and may be `WARNING`. Two of three rules I hand-authored in the
  global-scope batch defaulted to ERROR when the YAML said WARNING — the
  metadata test caught both. **Always copy `severity` from the YAML**, not
  from muscle memory.
- **xlsx attribute names ≠ USDM JSON field names.** The xlsx "Attributes"
  column uses *semantic* names (`members`, `children`, `scope`, `dose`);
  the actual USDM JSON uses the reference convention
  (`memberIds`, `childIds`, `scopeId`). The generated metadata echoes the
  xlsx, but the `validate()` body must use the real JSON field names. Always
  verify via `dataStructure.yml` before coding.

- **Fix duplicate ids before trusting d4k counts.** `DataStore` keeps one object per id, so
  on a file with duplicate ids most rules see only one of each duplicate. On NCT05676931,
  making ids unique moved DDF00035 from 25 to 667 (N24.7). A rise in findings after an id fix
  is findings that were already there, not a regression; compare rule by rule, not totals.

## 7. Authoritative sources for CT codelist bindings

When generating rules that call `_ct_check(config, class, attribute)`, the
hard question is *which codelist does values of this attribute draw from?*
Three sources can answer, and they answer different questions:

- **`DDF-RA/Deliverables/UML/dataStructure.yml`** gives the attribute's
  *own concept* NCI C-code. For `Timing.relativeToFrom` the UML says
  `NCI C-Code: C201297` — that's "Timing Relative To From" (the attribute
  name concept), **not** the codelist the values come from. Using this
  as a codelist binding is wrong — I tripped on this.
- **`DDF-RA/Deliverables/CT/USDM_CT.xlsx`**, sheet `DDF Entities&Attributes`,
  column `Codelist URL` — this *is* the authoritative binding. For
  `Timing.relativeToFrom` the URL is
  `https://evsexplore.semantics.cancer.gov/.../C201265`. Extract the
  `C#####` from the URL. Only 55 of the ~255 attributes carry a URL;
  the rest don't have a controlled value-set.
- **CORE rule text**, e.g. `"... (C201265) DDF codelist"`. Regex out
  `\((C\d+)\)` from rule text. Usually agrees with USDM_CT.xlsx when
  both are populated.

**Preferred pipeline:** extract the C-code from rule text (regex over
xlsx source text); validate with USDM_CT.xlsx if available; never treat
UML's attribute NCI code as a codelist binding.

### Three conditions must all hold for a CT rule to run

`ct_config.yaml` has two sections with a silent precondition between
them:

1. The `klass_attribute_mapping` entry registers the `(class, attribute,
   codelist)` triple.
2. The codelist must appear in the top-level `code_lists:` list so the
   CT library loads its terms at init.
3. The codelist must actually be published in one of the loaded CDISC
   packages (`ddfct`, `sdtmct`, `protocolct`). Adding `C215479` to
   `code_lists:` when it isn't in any cached CDISC package fails: either
   silently (lookup returns None → `_ct_check` raises `CTException`) or
   loudly (CT library tries to fetch from CDISC Library API at load
   time → network call → ProxyError in offline environments).

All three conditions were satisfied for our 8 config additions. When
testing a new codelist, refresh the CT cache first; the library needs
the data before code-gen can rely on it.

### UML cross-check has a different job

`dataStructure.yml` doesn't give the codelist binding, but it does
validate whether `(class, attribute)` exists at all. Two of my initial
10 proposals — `StudyIntervention.productDesignation` and
`StudyDesignPopulation.unit` — failed this check: the attribute doesn't
exist on the stated class. Rule DDF00210 is really about
`AdministrableProduct.productDesignation` (CORE walked through the
wrong parent); DDF00237 targets `Quantity.unit` nested in `plannedAge`.
UML caught both as stage-1 class-identification bugs before I shipped
bad config.

**Workflow:** use USDM_CT.xlsx as the primary codelist source; use UML
as a validator that the (class, attribute) actually exists in the model.

### M11 codelists come from the published terminology, never the specification text

The ICH M11 Technical Specification prints codelists, and they are not the published
terminology. Its C217272 (section number and name) listed the per-section data-element
codelists C217342–C217357, 16 entries; the NCI EVS ICH M11 Terminology file has 160 section
codes. Three other codelists differed too. Generate M11 CT from the NCI EVS `.xls` only
(`tools/m11_ct.py`), and give other packages a read interface (`USDM4().ct_library()`,
`Library.codelist()`) so no package keeps a copy that can drift.

### A fixer leaves valid CT versions alone

Setting `codeSystemVersion` to the cache date only on codes whose attribute is mapped in
`ct_config.yaml` split a file between 2024-09-27 (1,183 BC codes) and 2026-03-27 (593):
DDF00073 (one version per code system) fired where it had not. A valid release date is not an
error. The fixer (GitHub 106) changes only versions that are not release dates, to the date
most used in the file.

## 8. "Complete the blanks" predicates — biconditional and implication

Some rule patterns are detectable from rule text but can't be fully
generated from text alone — you need the specific attributes and check
kinds filled in by a human. We handled two of these explicitly:

- **`biconditional`** — rule text contains `"vice versa"` or `"while if"`.
  Fires when the truth values of two conditions diverge.
- **`implication`** — rule text matches `"if ... then"` without biconditional
  markers. Fires when the antecedent holds but the consequent doesn't.

### The two-tier pattern

Stage-1 classifier sets `predicate: biconditional` (or `implication`) but
leaves the side specs (`side_a` / `side_b`, or `antecedent` / `consequent`)
empty. Stage-2's renderer stubs anything with incomplete specs and
generates working code for anything complete.

A human fills in the YAML specs between runs:

```yaml
# MANUAL: do not regenerate    ← stage-1 preserves the file
predicate: biconditional
class: Duration
side_a:
  attr: durationWillVary
  check: equal_to_bool
  value: true
side_b:
  attr: reasonDurationWillVary
  check: non_empty
```

The MANUAL sentinel on the YAML is essential — without it, the next
stage-1 regeneration clobbers the hand-completed specs.

### Shared check-kind library

Both predicates share the same check expressions, defined once in
`_biconditional_check_expr()`. Adding a new check kind gives both
predicates a new capability:

- `non_empty` — truthy value present
- `empty` — opposite of non_empty (used for inverse biconditionals)
- `equal_to_bool` — `item.attr is True` / `is False`
- `equal_to` — `item.attr == literal`
- `code_equals` — `item.attr.code == "C#####"` (for embedded Code/AliasCode attributes)

### What we got in two small passes

- **6 biconditional rules** generated from text classification + YAML specs
- **3 implication rules** (DDF00013, DDF00178, and DDF00261 which reclassified as biconditional after broadening the regex to include "while if")

Total: **9 more rules real for roughly 100 lines of generator code plus
~80 lines of YAML hand-edits**. The value isn't just these 9 rules —
it's the two templates' availability for any future MED_TEXT stub that
fits the pattern.

### When this approach fails

The "global-scope singular" cluster looked like a candidate (3 rules,
shared `if scope is global then ...` shape) but each rule's constraint
was actually different (cross-type uniqueness vs total-count-one vs a
different parent walk). A unified predicate would have needed three
parameter groups — more engineering than three hand-authored rules.

**Rule of thumb:** if two rules' Python bodies would have ≥ 70% line
overlap after parameter extraction, a template is worthwhile. Less than
that, hand-author each.

## 9. Adding or changing a rule

Rules are written by hand; the generator is gone (§5). Auto-discovery
means a rule is one file and its test another — no registry.

1. **Decide where the rule belongs.** A V4 catalogue rule (a
   `Version 4.0 = Y` row in `DDF-RA/Deliverables/RULES/USDM_CORE_Rules.xlsx`)
   takes its DDF id. A `usdm4`-only rule needs its own identifier scheme.
2. **Interpret the semantics.** Rule text is primary; CORE's JSONata
   (in the CORE cache, `<cache>/rules/usdm/4-0.json`) is a useful guide
   to which parent class to iterate and which codes to match. Where the
   two disagree, mirror CORE — `cre_issues.md` § *Policy*.
3. **Check field names in `dataStructure.yml`.** The xlsx attribute
   column uses semantic names that don't always match USDM JSON field
   names (see §6 on `members` vs `memberIds`).
4. **Write `src/usdm4/rules/library/rule_<id>.py`** — one `RuleTemplate`
   subclass; rule id, severity and rule text in `__init__`; `validate(self,
   config)` on the `DataStore` primitives (`instances_by_klass`,
   `parent_by_klass`, `instance_by_id`, `path_by_id`). Copy the severity
   from the xlsx row — the default is ERROR (§6). A neighbouring rule of
   the same predicate shape is the shortest path. The
   `# MANUAL: do not regenerate` line on many files is informational only:
   it marks a rule written deliberately by hand.
5. **Write `tests/usdm4/rules/test_rule_<id>.py`.** `DataStore` is a
   `MagicMock` with those four methods set; `test_rule_ddf00035.py` is a
   typical example (metadata test, a `_data()` helper, pass and fail
   cases). For WARNING-level rules assert with `count()`, not substring
   matching on `dump()`.
6. **Run the tests locally.** The engine's `_load_rules` registers the new
   class on the next instantiation; `validate/d4k.py` or
   `USDM4.validate(...)` exercises it.

Typical timings:
- Cardinality / mutex / at-least-one-of / simple scoped check — 3 min each
- Cross-reference / scoped group-by — 5-8 min each
- Rules with inline helper functions in CORE's JSONata — 8-15 min each

## 10. Coverage realism — don't over-promise

After all the generator infrastructure (stage-1 YAML, stage-2 dispatch,
JSONata translator, MED_TEXT predicate dispatch, HAS_IMPLEMENTATION
preservation, CT codelist precheck, CT config extended, biconditional
and implication predicates, plus ~13 hand-authored rules),
**123 of 210 V4 rules have real implementations** (~59 %). The
remaining 87 fall into predictable buckets:

- 52 LOW_CUSTOM — rule-specific logic the JSONata translator can't help with
- 14 MED_TEXT conditional — rule-specific "if X then Y" logic that
  doesn't fit biconditional or simple implication (min < max comparisons,
  cross-class walks, ordering consistency, etc.)
- 11 HIGH_CT_MEMBER — class / attribute pair has no registered CT
  codelist; several of these are stage-1 bugs where CORE's condition
  walked into `codeSystemVersion` of a nested Code object and the
  extractor took that as the attribute
- 4 STUB — not in CORE at all
- 3 HIGH_UNIQUE_WITHIN_SCOPE — scope not inferable from CORE or rule text
- 1 HIGH_FORMAT — format kind not identified

Getting from 123 to 150+ means domain-knowledge hand-authoring per
rule, at roughly 5 minutes each per §9's workflow. Not more generator
engineering — the generator ceiling for this rule catalogue is around
60 %. Know this going in; don't chase an 80 % auto-generation target —
you'll either produce quietly-wrong rules or spend exponentially more
effort for diminishing returns.

**Session totals across a representative day:**

```
  84  start of session (after initial merge + stage-1/2 pipeline)
 101  + CT config + stage-2 xlsx-attribute fallback (+ cache refresh)
 111  + 10 hand-authored (at-least-one / cardinality / mutex / uniqueness)
 117  + biconditional batch (6)
 120  + implication batch (3)
 123  + global-scope batch (3 hand-authored)
```

A follow-up day pushed the total further via six hand-authored clusters:

```
 135  + cluster A self-reference (4: DDF00021/22/184/253)
       + cluster B quantity-unit (4: DDF00234/35/238/39)
       + cluster C mixed simple (5: DDF00033/44/63/188/256)
 143  + cluster E distinct-within-scope (4: DDF00219/20/21/22)
       + cluster F mutex scope (4: DDF00189/195/205/250)
 151  + cluster G orphan / reverse-FK (3: DDF00080/96/99)
       + cluster one-offs (5: DDF00018/42/186/236/241)
 163  + cluster amendment / reason (3: DDF00196/255/258)
       + cluster XHTML well-formedness (2: DDF00187/247)
       + cluster masking/blinding (2: DDF00191/192)
       + cluster scoped uniqueness (2: DDF00173/174)
       + cluster context/reference (3: DDF00114/124/244)
 168  + cluster harder-after-all (5: DDF00006/7/10/160/162)
 182  + cluster cross-design / CT / at-least-one (16: DDF00017/26/35/75/
         76/101/107/115/127/153/163/203/206/212/213/232)
 197  + Stage 1 batch — same-design / dateValues / mutex / conditional /
         grid / uniqueness (15: DDF00019/24/28/29/46/47/73/93/152/181/
         185/198/231/243/245)
 200  + DDF00081/125/126 marked as no-op delegates to DDF00082 (not new
         implementations; the schema validation has always been there)
 206  + Stage 2 batch — doubly-linked-list consistency / sibling-dup /
         ref-format / CT-codelist (6: DDF00023/27/137/210/237/246)
 210  + Stage 3 batch — cross-class prev/next vs. SAI flow / Condition
         appliesTo / Activity preorder walk (4: DDF00087/88/91/161)
```

**210 of 210 = 100 % coverage** (207 implemented + 3 delegated to
DDF00082). Stage 3 was the "interactive" batch where Dave's domain
answers unblocked each rule. Key clarification: prev/next on Activity
is a **display order** (preorder walk of the childIds tree) for SoA
rendering — not a graph-topology constraint. Once that was said,
DDF00161 collapsed into three short FK checks.

### Noting the DDF00082 delegation

DDF00081 ("class relationships conform to USDM schema"), DDF00125
("required/additional properties"), and DDF00126 ("cardinalities")
are all already enforced by DDF00082, which runs full `jsonschema`
validation against `src/usdm4/rules/library/schema/usdm_v4-0-0.json`.
The per-rule files for 00081/00125/00126 are deliberate no-ops that
`return True` with a module-level comment pointing at DDF00082. This
avoids duplicating the same schema violation as three separate rule
failures with different wording.

**Lesson.** When a CORE rule's English is "matches the reference
schema" and a real schema validator already exists in the codebase,
wire the rule to delegate rather than re-implementing the check.
Keep the rule registered (so coverage accounting is complete) and
document the delegation inline.

**Stub-count caveat.** `grep -l NotImplementedError src/usdm4/rules/library/rule_ddf*.py`
returns ~75 files, but many of those correspond to DDF IDs outside
the V4 subset — legacy rule files from pre-V4 catalogues. The
authoritative V4 rule list is the `Version 4.0 = Y` rows in
`DDF-RA/Deliverables/RULES/USDM_CORE_Rules.xlsx`; cross-reference
the `grep` output against that catalogue to get the V4-specific
figure. (Earlier in this project the intermediate YAMLs at
`src/usdm4/rules/intermediate/` provided this filter cheaply, but
those YAMLs and the generator that produced them were retired on
2026-05-02 — see §5.)

A day of focused work can add ~40 rules when patterns emerge; hand-authoring
alone is ~10 rules/hour once the workflow is clean.

**Fixture quality and validation development are co-work.** As rules go
from stub to active, test fixtures that passed quietly start flagging
real data issues (placeholder codes like `C12345`, literal string
`"Decode"`, null values serialised as `"None"`). Plan for a
regenerate-expected-errors pass after each substantial generator run,
and expect a few tests to need fixture updates rather than code fixes.

**CT cache refreshes create their own failures.** Tests that pin a
specific CT package version (hardcoded dates like `"2025-09-26"` or
fixture JSONs generated against a specific package) break when the
cache is refreshed to a newer package. This isn't a regression in the
code under test — it's test-data drift. Either make the assertion
version-agnostic (check format rather than the date string), regenerate
the fixture at the new version with a save flag, or pin the
test to a specific CT package version if snapshotting matters.

## 11. DataStore traversal patterns

The hand-authored rules accumulated a small vocabulary of DataStore
access patterns. Reach for these before inventing new ones.

**`instances_by_klass(klass)`** — iterate every indexed instance of a
type. The workhorse. Returns a list of dicts from `_decompose`; they
are live references into the input JSON tree.

**`instance_by_id(id)`** — FK resolution. Use when a rule needs the
target of an `xxxId` attribute. Returns `None` for unknown ids — always
guard with `isinstance(..., dict)` before reading fields.

**`parent_by_klass(id, "Class")`** — typed ancestor walk. Returns the
nearest ancestor with `instanceType == "Class"` or `None` if none
exists. Essential when a rule scope is "X within Y" and you need Y's
fields. Examples: DDF00080 (SAI's parent `ScheduleTimeline` — we need
its `mainTimeline` flag), DDF00096 (Endpoint's parent `Objective` —
we need its `level.code`).

**`data._parent.get(id)`** — immediate parent of any class. Private
attribute; no public API for this. Use when the parent's *type* isn't
known up front, only that you need whatever's directly above. Examples:
DDF00044 (ConditionAssignment's immediate container, which varies —
ScheduledDecisionInstance in practice but nothing in the rule hinges
on that), DDF00260 (any instance with a space in its id). Access is
safe but not future-proofed: if DataStore grows a public `parent(id)`
accessor, switch to it.

**`data._ids`** — full id → instance dict. Use for model-wide passes
that aren't scoped to any class (DDF00260 is the only current example).
Same private-access caveat as `_parent`.

**`path_by_id(id)`** — the `$.Study....` string used in error
locations. Always use this rather than constructing paths manually.

### Scope a rule by semantic parent, not by the raw class

CORE sometimes over-broadens the scope class. The rule text is
authoritative: "the range for a planned age" means *specifically* the
Range under `StudyDesignPopulation.plannedAge` / `StudyCohort.plannedAge`,
not every Range instance in the model (there are many — under durations,
strengths, timings, etc.). DDF00042 scopes on the parent classes and
pulls `instance.get("plannedAge")`; DDF00241 stayed on all Ranges
because its rule text isn't parent-specific.

Read the rule text critically before trusting the YAML's `class` field.
If the rule says "the X of a Y", you almost always want to iterate Y
and pull `.get("x")`.

### Counter for "distinct within scope"

`collections.Counter` + list comprehension is the clean idiom for the
CORE "group by X, flag groups with count > 1" pattern:

```python
codes = [e.get("code") for e in entries if isinstance(e, dict) and e.get("code")]
duplicates = [c for c, n in Counter(codes).items() if n > 1]
```

Used across cluster E (DDF00219-222). If CORE groups by multiple fields
(e.g. DDF00221 groups by `codeSystem + codeSystemVersion + code`), use
tuples as keys.

### Reverse-FK / orphan via set intersection

Several rules are shaped "every X must be referenced from some Y". Build
the set of referenced ids in one pass, then check each X:

```python
referenced = {sai.get("epochId") for sai in data.instances_by_klass("SAI") if sai.get("epochId")}
for epoch in data.instances_by_klass("StudyEpoch"):
    if epoch["id"] not in referenced:
        self._add_failure(...)
```

DDF00099 (epochs), DDF00250 (dual-reference detection via `pop_refs &
cohort_refs`).

## 12. "Specified" can mean "has an id" in CORE semantics

Several rules use the shape "if X is specified, then Y". The natural
Python interpretation is `if x:` (truthy). CORE's JSONata is often
stricter — `$exists($st.denominator.id)` — meaning "the embedded object
has been materialised with an id". An empty dict `{}` or a dict with
only `{"extensionAttributes": []}` is *not* "specified" in CORE terms.

Examples where this matters:
- **DDF00186** (strength denominator) — the test is
  `$exists(denominator.id) and ($exists(denominator.unit)=false or unit=null)`.
  Implemented as `if not denominator.get("id"): continue`.
- **DDF00238** / **DDF00239** — "specified" means having a `value` set,
  not just `denominator is not None`.

When the rule has a CORE JSONata reference block, read the
`$exists(...)` guard carefully and mirror its condition in Python
rather than defaulting to truthiness.

## 13. YAML `classification` tag goes stale after a predicate fill-in

When you hand-fill `predicate: biconditional` + `side_a` / `side_b` on
an intermediate YAML, the `classification: MED_TEXT` tag stays put.
Stage-2 uses the predicate (not the classification) to dispatch, so
the rule is effectively implemented — but a filter like
`grep "classification: MED_TEXT"` will still show it as a stub.

**Use `grep -l NotImplementedError src/usdm4/rules/library/rule_ddf*.py`
as the true signal** of which rules still need work. The YAML
classification is a stage-1 hint, not the final state.

This is how 6 rules in "cluster D" (DDF00020/34/39/164/165/177) looked
like stubs on a classification filter but were actually rendered and
passing — the YAMLs had been filled earlier in the same session.

## 14. Fixture firings on real data are findings, not bugs

Hand-authored rules increasingly fire against the long-standing
`test_package.py` fixtures. Some observed this session:

- **DDF00188** — `example_2.json` encodes `plannedSex` as a single
  `"Both"` (C49636) code rather than separate Male (C20197) + Female
  (C16576) entries. The rule matches CORE's check exactly; the
  fixture is non-compliant.
- **DDF00189** — `example_2.json` has a StudyRole with
  `appliesToIds: []`. CORE's condition (`appliesToIds and ...`)
  requires non-empty. Rule correctly flags it.
- **DDF00236** — `example_2.json` has a BC with a synonym equal
  (case-insensitive) to its label. WARNING-severity.

These are legitimate findings against stale fixtures. They don't
change the pass/fail outcome of the tests that were already failing
on pre-existing issues (DDF00166 "Protocol" decode, DDF00217 "Decode"
placeholder), but they'll need to be reconciled when the fixtures get
cleaned up — either update the fixtures to be rule-compliant or add
the rule firings to the expected baseline.

**Work order for fixture cleanup:** resolve DDF00166 / DDF00217 first
(they're the hard-failure blockers). Once `test_validate` and
`test_example_2` are green, the package tests become a live regression
detector for every new rule addition; today any new firing hides
behind the existing failure.

## 15. Patterns from the amendment / masking / reference batch

A further batch across amendment, XHTML well-formedness, masking, and
reference-validation domains surfaced four small patterns worth a
separate entry.

### XHTML well-formedness via wrap-and-parse

`NarrativeContentItem.text` and `EligibilityCriterionItem.text` /
`Characteristic.text` / etc. are supposed to be XHTML. The CORE text
says "HTML formatted" but a practical check is **is it parseable as
XML once we declare the ambient namespaces?**

```python
WRAPPER_OPEN = '<root xmlns="http://www.w3.org/1999/xhtml" xmlns:usdm="http://example.com/usdm">'
WRAPPER_CLOSE = "</root>"

def _is_well_formed(text):
    try:
        ET.fromstring(WRAPPER_OPEN + text + WRAPPER_CLOSE)
        return True
    except ET.ParseError:
        return False
```

The declared `usdm` prefix is a placeholder — we only care that the
parser tolerates `<usdm:ref>` tags. This caught real issues in
`example_2.json`: `<table "="" class="...">` (bare `""=""` attribute),
unescaped ampersands, and unclosed elements. Used by DDF00187 and DDF00247.

### `<usdm:ref>` validation via regex + instance lookup

Several rules need to parse `<usdm:ref klass="X" id="Y" attribute="Z"/>`
markers out of a string and resolve each to a live instance. The
attributes come in arbitrary order, so don't hard-code position:

```python
USDM_REF_RE = re.compile(r"<usdm:ref\b([^>]*)(?:/>|>\s*</usdm:ref>)")
ATTR_RE = {
    "klass": re.compile(r'klass="([a-zA-Z]+)"'),
    "id": re.compile(r'id="([\w-]+)"'),
    "attribute": re.compile(r'attribute="([a-zA-Z]+)"'),
}
```

For each match, run each attribute regex over the captured `([^>]*)`
opening-tag innards and build a `{klass, id, attribute}` dict. Then
validate: `instance_by_id(id)` resolves, its `instanceType == klass`,
and `attribute` is in the instance dict. DDF00124 and DDF00244 share
this pattern; helpers are inlined in both rule files. Promote to a
shared utility if a third caller lands.

### Blinding-schema codes live on an AliasCode

The blinding schema is an `AliasCode`:

```
StudyDesign.blindingSchema = AliasCode {
    id, standardCode: Code { code, decode, ... }, standardCodeAliases: [...]
}
```

So the check is
`design.get("blindingSchema").get("standardCode").get("code")`, not
`design.get("blindingSchema").get("code")`. Relevant CT codes:
`C49659` open label, `C15228` double blind. DDF00191 and DDF00192 both
use this lookup; extracted a `_blinding_code(design)` helper in each.

### Inconsistent 1:1 via two dicts-of-sets

DDF00196 wants a one-to-one mapping between `sectionNumber` and
`sectionTitle` inside each StudyAmendment. The natural shape is two
`defaultdict(set)` lookups (number → set of titles, title → set of
numbers), populate both, then for each reference flag when either
side's set has >1 entry:

```python
num_to_titles = defaultdict(set)
title_to_nums = defaultdict(set)
for ref in refs:
    num_to_titles[(applies, ref["sectionNumber"])].add(ref["sectionTitle"])
    title_to_nums[(applies, ref["sectionTitle"])].add(ref["sectionNumber"])

for ref in refs:
    if len(num_to_titles[(applies, ref["sectionNumber"])]) > 1 \
       or len(title_to_nums[(applies, ref["sectionTitle"])]) > 1:
        fail(ref)
```

This is the clean idiom whenever "1:1 within a scope" shows up.

## 16. Patterns from the "harder after all" batch

Five rules originally flagged as harder (DDF00006/7/10/160/162) turned
out to be tractable with the toolkit the session built up. The patterns
are worth a separate entry because the rule texts read harder than the
implementations actually are.

### All-or-nothing across N attributes

"If any of {A, B, C} is defined then all must be defined." Filter the
input through a uniform "is specified" helper, count, and flag when
0 < specified < N:

```python
def _is_specified(value):
    if value is None:                 return False
    if isinstance(value, str):        return value.strip() != ""
    if isinstance(value, (list, dict)): return bool(value)
    return True

specified = [attr for attr in WINDOW_ATTRS if _is_specified(timing.get(attr))]
if specified and len(specified) < len(WINDOW_ATTRS):
    fail(...)
```

The helper is necessary because "specified" across embedded Duration
objects, strings, and primitives needs a single definition. DDF00006
uses this; the same helper serves any "all-or-nothing" rule.

### CT-code-gated implication

Several rules are "if `type.code == Cxxxxx` then ...". Pull the
constant to a module-level name for readability, guard on the code
early, then run the consequent check:

```python
FIXED_REFERENCE_CODE = "C201358"

for timing in data.instances_by_klass("Timing"):
    type_obj = timing.get("type")
    if not isinstance(type_obj, dict):
        continue
    if type_obj.get("code") != FIXED_REFERENCE_CODE:
        continue
    # consequent check here
```

Constants for known CT codes accumulated this session:

```
C15228   Double Blind Study           (blinding)
C17649   Other (reason)
C20197   Male                         (plannedSex)
C15228   Double Blind Study
C16576   Female                       (plannedSex)
C46079   Randomized
C48660   Not Applicable               (amendment reason)
C49636   Both                         (plannedSex — disallowed encoding)
C49659   Open Label                   (blinding)
C68846   Global                       (geographic scope)
C70793   Sponsor                      (study role)
C85826   Trial Primary Objective
C94496   Primary                      (endpoint level)
C25689   Stratification
C147145  Stratified Randomisation
C201358  Fixed Reference              (timing)
C207605  (used as a primary amendment reason code in fixtures)
```

Keep these inline in the rule file rather than a shared constants
module — the CT rule binding already lives in `ct_config.yaml` and
introducing a second constants surface invites drift. When a code is
referenced from >2 rules we can promote.

### Mutex "has X implies not any of Y1..Yn"

DDF00160: an Activity with `childIds` populated must not populate any
of five leaf-reference attributes. Same helper as §16.1 applies:

```python
LEAF_REF_ATTRS = ["biomedicalConceptIds", "bcCategoryIds", "bcSurrogateIds", "timelineId", "definedProcedures"]
if activity.get("childIds"):
    populated = [a for a in LEAF_REF_ATTRS if _is_populated(activity.get(a))]
    if populated:
        fail(...)
```

Shorthand: "when the parent flag is set, each of the children-flags
must be empty."

### Rule-text vs CORE-JSONata when they disagree

DDF00010's rule text says "names of child instances of the **same
parent class**" — which reads as "per-parent uniqueness". CORE's
JSONata ignores the parent entirely and does global uniqueness per
(instanceType, name). When these two primary sources disagree:

- **Mirror CORE.** It's the authoritative reference implementation.
  Hand-authors are trying to match its behaviour, not reinterpret
  the English.
- **Note the disagreement in the code comment** so a later reader
  understands the stricter behaviour was intentional, not sloppy.
- If the stricter behaviour is wrong in practice, the fix is a
  spec/CORE change, not a behavioural divergence in the Python.

**Now lives as policy in `cre_issues.md`** ("Rule-text-vs-CORE-JSONata
disagreement — policy" section) so a future reader investigating a
divergence finds it on the catalogue side without having to dig into
the lessons-learned narrative. The two known exceptions (DDF00164/165,
DDF00187) are in the same file, § *Policy*.

### Iterator-returning malformed-tag detector

DDF00162 needed "find every malformed `<usdm:ref>` tag in a string
and report each". Cleanest shape is a generator that yields
`(matched_text, reason)` pairs — keeps the rule's `validate()` body
tight and makes the detection reusable / testable in isolation:

```python
def _find_malformed(text: str):
    idx = 0
    while True:
        start = text.find("<usdm:ref", idx)
        if start < 0:
            return
        idx = start + len("<usdm:ref")
        # ...parse, decide, yield or fallthrough...

for tag, reason in _find_malformed(nci.get("text", "")):
    self._add_failure(f"... {reason} — {tag[:80]}", ...)
```

For strict-format validation (value character classes), keep the
regexes per-attribute rather than trying to build one giant regex
covering all permutations — attribute order is arbitrary.

## 17. Patterns from the 88 % push

A 16-rule batch spanning CT-code gating, at-least-one-of, cross-class
FK validation, and cross-design walks — the long tail beyond the first
80 %. Few new patterns per se; mostly combinations of the existing
idioms. Worth noting where combinations matter.

### Same-study-design cross-walk

Idiom for "X must reference Y where Y lives in the same StudyDesign
as X":

```python
STUDY_DESIGN_KLASSES = ["InterventionalStudyDesign", "ObservationalStudyDesign"]

x_design = data.parent_by_klass(x_id, STUDY_DESIGN_KLASSES)
y_design = data.parent_by_klass(y_id, STUDY_DESIGN_KLASSES)
if x_design and y_design and x_design["id"] != y_design["id"]:
    fail(...)
```

Shared by DDF00107 (SAI → sub-timeline) and DDF00127 (Encounter →
scheduledAt Timing). `parent_by_klass` takes a list so the same call
handles Interventional and Observational without branching.

### "Only-X" via set difference

DDF00206: an AP is "only embedded" if it appears in
embeddedProductIds but not in any Administration's
administrableProductId. Build both sets from a StudyVersion in one
pass, check each AP for membership:

```python
embedded_ids = {d["embeddedProductId"] for d in sv["medicalDevices"] if d.get("embeddedProductId")}
administered_ids = {a["administrableProductId"] for i in sv["studyInterventions"] for a in i.get("administrations", [])}

for ap in sv["administrableProducts"]:
    if ap["id"] in embedded_ids and ap["id"] not in administered_ids:
        # "only embedded" AP
        check_constraint(ap)
```

Companion to the intersection idiom from DDF00250
(`pop_refs & cohort_refs`). The two read similarly in code, so pick
based on what the rule is counting.

### Wrapper-vs-leaf exclusion on the same attribute

Activity carries both `childIds` (if it's a container) and a set of
leaf-reference attributes (for direct-referencing activities). Rules
that check the leaf attrs should skip activities with `childIds` —
they delegate to children:

```python
for activity in data.instances_by_klass("Activity"):
    if activity.get("childIds"):
        continue  # wrapper; children do the referencing
    if not any(activity.get(a) for a in LEAF_REF_ATTRS):
        fail(...)
```

DDF00075 uses this exclusion; DDF00160 inverts it (if you have
children, leaf attrs must be empty). Keep the two consistent.

### FK filtering before threshold counts

DDF00213 filters studyInterventionIds against the set of known
StudyIntervention ids before counting:

```python
known = {si["id"] for si in sv.get("studyInterventions", [])}
referenced = {i for i in design.get("studyInterventionIds", []) if i in known}
if len(referenced) <= 1:
    fail(...)
```

Without the filter, a dangling id in studyInterventionIds would
inflate the count and mask a real "too few interventions" failure.
Same trick applies wherever a cardinality check reads from an FK list.

### Polymorphic "acceptable" helpers for CT-qualified fields

DDF00017's `_is_acceptable_unit` accepts four shapes: None, False,
empty dict, dict with `standardCode.code == PERCENT_CODE`. CORE has
several rules of this shape ("attribute must be empty or match these
specific CT codes"). The helper reads cleanly when the acceptable
set is expressed as a sequence of narrowing checks — short-circuit
on each.

### More CT codes that landed this batch

Append to the table in §16.2:

```
C25613   Percent                      (SubjectEnrollment.quantity.unit)
C70793   Sponsor                      (study role, reused from earlier)
C82637   Parallel Group Design        (intervention model)
C82638   Crossover Design
C82639   Factorial Design
C98388   Interventional Study Type
C207616  Official Study Title         (StudyTitle.type)
```

Same rule as before: keep the codes as module-level constants in
the rule file; promote to shared only if a third caller shows up.

## 18. Patterns from Stage 1 (the 95 % push)

Stage 1 (15 rules) mostly applied existing patterns but surfaced three
worth lifting to their own sections.

### `frozenset` as part of the group key for set-equivalence

When grouping by "this entry's *set* of scope codes" (rather than an
ordered list), use `frozenset` in the key so equivalent sets compare
equal regardless of order:

```python
def _date_key(date):
    type_code = (date.get("type") or {}).get("code")
    scopes = date.get("geographicScopes") or []
    scope_codes = frozenset(
        (s.get("type") or {}).get("code")
        for s in scopes
        if isinstance(s, dict) and isinstance(s.get("type"), dict)
    )
    return (type_code, scope_codes)

groups = defaultdict(list)
for date in parent.get("dateValues", []):
    groups[_date_key(date)].append(date)
for key, entries in groups.items():
    if len(entries) > 1:
        fail(...)
```

Used by DDF00093 and DDF00181 (dateValues uniqueness by type + scope
set). Without `frozenset` — say, sorting into a tuple — the key
construction is more verbose and less obvious about intent.

### Grid coverage: Cartesian product vs. observed set

DDF00243 requires "one StudyCell per (StudyArm, StudyEpoch) pair" —
that is, the full Cartesian product must be covered with multiplicity
exactly 1. Three-step check:

```python
arm_ids = {a["id"] for a in design["arms"]}
epoch_ids = {e["id"] for e in design["epochs"]}
expected = {(a, e) for a in arm_ids for e in epoch_ids}

cell_counts = Counter(
    (c["armId"], c["epochId"])
    for c in design["studyCells"]
    if c["armId"] in arm_ids and c["epochId"] in epoch_ids
)

missing = expected - set(cell_counts)
duplicated = {pair for pair, n in cell_counts.items() if n > 1}
if missing or duplicated:
    fail(...)
```

Report both missing and duplicated in the same message — the rule is
really "exactly one per pair", so both directions of deviation matter.
Filtering the Counter input to valid arm/epoch ids avoids polluting
the report with cells that point at non-existent arms/epochs.

### Iterate-then-filter-by-ancestor for scoped cross-cutting checks

When a rule scopes to "X within Y" and X instances are scattered
deep in the tree, it's ergonomic to iterate X globally then filter
by ancestor rather than walking down from Y:

```python
for code_inst in data.instances_by_klass("Code"):
    code_sv = data.parent_by_klass(code_inst["id"], "StudyVersion")
    if code_sv is None or code_sv["id"] != sv_id:
        continue
    # ...collect this Code for the current SV...
```

DDF00073 uses this to collect all Codes within each StudyVersion.
Walking down from StudyVersion would mean enumerating every field
that can hold a Code — tedious and fragile. The filter-by-ancestor
approach doesn't care about shape.

**Trade-off:** O(|Code| × |StudyVersion|) instead of O(|Code|). Fine
at clinical-trial scale. If a future rule scales worse, invert to
build a Code-by-SV index once up front.

### Delegation as a coverage strategy

See §10 for the broader framing. The specific case: DDF00081 /
DDF00125 / DDF00126 each cite "USDM schema" as the check. DDF00082
runs full `jsonschema` validation against the same schema. Rather
than three separate re-implementations, make 00081/125/126
`return True` with a module-level comment pointing at DDF00082. The
rule files stay registered for coverage accounting; the test files
assert the no-op behaviour explicitly so a future refactor can't
silently turn them into real checks.

## 19. Patterns from Stage 2 (the 98 % push)

Six rules that leaned on existing idioms plus a few new wrinkles.
Most are straightforward; flagging three that are worth a separate
note.

### Doubly-linked-list consistency in both directions

DDF00023 checks back-links: for each instance I, `I.previousId` must
point at an A where `A.nextId = I.id` (if A has a nextId at all).
Symmetric for `I.nextId` → B, require `B.previousId = I.id`. The
rule text says "the previous id value must match the next id value
of the referred instance" — slightly ambiguous but CORE's conditions
spell out both directions.

The idiom is terse once you trust the structure:

```python
for instance in data.instances_by_klass(klass):
    self_id = instance["id"]
    for forward, backward in [("previousId", "nextId"), ("nextId", "previousId")]:
        target_id = instance.get(forward)
        if not target_id:
            continue
        target = data.instance_by_id(target_id)
        if isinstance(target, dict) and target.get(backward):
            if target[backward] != self_id:
                fail(...)
```

Missing back-links (A has no nextId at all) aren't flagged — that's
a different rule's concern. Only *mismatched* back-links fail.

### CT codelist registered but not yet in cache (superseded)

**Superseded 2026-05-21.** The earlier guidance here proposed a
"defensive skip" when a registered codelist hadn't yet been pulled
into the CT cache (rules returned True silently when the codelist
was absent). That pattern is now wrong — see the new lesson "Missing
codelist must raise" below for the current rule. The original DDF00237
defensive-skip implementation has been removed; the rule now lets
`MissingCodelistError` propagate so a missing codelist surfaces as a
per-rule EXCEPTION outcome, not as silent pass.

The remaining three-layer situation for adding a new SDTM codelist
to the USDM cache (register in `ct_config.yaml`, refresh the cache,
ensure CDISC publishes it) is unchanged. What changed is the rule's
behaviour while the cache is stale: now raise, don't skip.

### When `klass_attribute_mapping` can't express the path

`ct_config.yaml`'s `klass_attribute_mapping` is flat: `Class: { attr:
codelist }`. For DDF00237 the target is `plannedAge.unit` — two
levels deep from StudyDesignPopulation. Can't be encoded in the
flat mapping.

The current pattern (post-2026-05-21 consolidation):

- Hardcode the codelist ID as a module-level constant.
- Call `ct.is_in_codelist(value, codelist_id, by=...)` or
  `ct.find_in_codelist(...)` directly — the same predicate
  `_ct_check` now routes through. Extensions are honoured
  transparently.
- Let `MissingCodelistError` propagate if the codelist isn't loaded
  — do not gate with `has_codelist` (the method has been removed).

The previous workaround that reached into `ct._by_code_list[code_id]`
is no longer needed; the public predicates are the seam to use.

### When stage-1 gets the class wrong

DDF00210's YAML lists `class=StudyIntervention`, but the rule is
actually about `AdministrableProduct.productDesignation` (per
ct_config.yaml's existing binding and the CORE conditions). Stage-1
has a recurring class-extraction weakness documented in §7 — when
CORE's walk traverses through a parent to reach the actual scoped
class, stage-1 may record the walk's origin rather than the target.

**When this shows up,** the fix is a one-line override in the
`validate()` body: just point `_ct_check` (or the equivalent) at
the correct class. Don't try to fix it upstream in stage-1 — the
surface area is too broad. Note the correction in a comment so a
future reader doesn't trust the YAML's class field.

## 20. Patterns from Stage 3 (the 100 % push)

Four rules that needed a paragraph of domain context each before the
Python became obvious. The context mattered more than the code. Three
patterns worth recording.

### Dual-graph comparison with consecutive-dedup

DDF00087 and DDF00088 both compare two linked-list orderings derived
from the same underlying structure:

- Graph A: a simple prev/next walk through a flat list (encounters,
  epochs).
- Graph B: a walk through a different structure (SAIs via
  `defaultConditionId`), collecting an FK (`encounterId`, `epochId`)
  at each hop, then **deduping consecutive repeats** because one
  encounter / epoch can span multiple adjacent SAIs.

```python
def _walk_chain(by_id, head_id, next_attr):
    visited, order = set(), []
    cur = head_id
    while cur:
        if cur in visited:
            return order, True  # cycle
        visited.add(cur)
        order.append(cur)
        node = by_id.get(cur)
        cur = node.get(next_attr) if isinstance(node, dict) else None
    return order, False

def _dedupe_consecutive(seq):
    out = []
    for item in seq:
        if not out or out[-1] != item:
            out.append(item)
    return out
```

Both checks ship cycle detection via a visited set (Dave: "yes, allow
for looping and detect if we can"). Multiple chain heads — more than
one node with no `previousId` — are flagged as a separate warning;
they indicate a fragmented chain, which is a setup problem even if
the orderings technically align on the first head.

### Domain context collapses spec ambiguity

DDF00161's rule text reads like a graph-theory problem: "parents
preceding their children in the prev/next ordering." CORE's JSONata
is three interlocking predicates. But Dave's one-sentence context —
"prev/next is the display order for the SoA; parent row, then child
rows, then next parent row" — reframes it as preorder traversal of
the childIds tree. The three CORE predicates become three cheap FK
checks:

1. If I have children, my `nextId` must be one of them (step into
   the first child).
2. If I'm a child, my `previousId` must be within my parent's
   subtree (transitively — includes descendants of older siblings).
3. If my `previousId` points at a node that has children, I must
   be one of those children (symmetric of 1).

No topological sort; no graph algorithm; just three lookups per
Activity. Total implementation: ~40 lines.

**Lesson.** When a rule reads as "topology / ordering / consistency"
and CORE's JSONata has three nested `not-any-of` clauses, ask the
domain owner *what the attribute is actually used for in practice*.
The answer often reduces the implementation dramatically.

### Reuse the DDF00114 / DDF00212 shape for "FK must resolve to one
of these classes"

DDF00091 is the fourth instance of this pattern in the session.
Shape is stable enough to template:

```python
ALLOWED_CLASSES = {"Procedure", "Activity", "BiomedicalConcept", ...}

for source in data.instances_by_klass(SCOPE):
    for target_id in source.get("<fk list attr>") or []:
        if not target_id:
            continue
        target = data.instance_by_id(target_id)
        target_type = target.get("instanceType") if isinstance(target, dict) else None
        if target_type not in ALLOWED_CLASSES:
            self._add_failure(...)
```

Four callers (DDF00091, DDF00114, DDF00189's variant, DDF00212). Not
yet worth a shared utility — each has a different ALLOWED_CLASSES
set, a different attribute name, and a slightly different failure
message. Promote when the fifth arrives.

## 21. Stage-by-stage session retrospective

Looking back at the seven batches that took coverage from 64 % to
100 %:

| Stage | Rules | Dominant pattern | Time per rule |
|-------|-------|------------------|---------------|
| Early batches | 29 | Direct CORE translation (self-ref, mutex, at-least-one) | 3-5 min |
| Cross-design / CT / at-least-one | 16 | `parent_by_klass` + FK resolution | 5 min |
| Stage 1 | 15 | Same-design twins + dateValues dedup + grid | 4-5 min |
| Stage 2 | 6 | Doubly-linked-list + CT cache work | 8-10 min |
| Stage 3 | 4 | Domain discussion first, Python second | 5-15 min |

**Observations.**

- Pattern libraries compound. Stage 1 was faster per rule than the
  earlier batches because `parent_by_klass` / `Counter` / defaultdict
  idioms were already locked in.
- The last 10 % of rules took ~40 % of the time. The "easy 90 / hard
  10" intuition holds.
- Interactive domain input was the unlock for Stage 3. Without
  Dave's "prev/next is display order" sentence, DDF00161 would have
  been a half-day of wrong topology implementations.
- The `classification` field in the intermediate YAMLs is unreliable
  as a difficulty signal. Six rules classed MED_TEXT/HIGH_CT_MEMBER
  turned out to be one-line fixes once the pattern was recognised.
  Use `NotImplementedError` grep + rule-text reading instead.
- No new generator features needed after the first ~150 rules.
  Hand-authoring from stage-1 YAMLs was more productive than
  extending stage-2 for ever-more-specific predicate shapes.

## 22. `_ct_check` must dive into `standardCode` for AliasCode attrs

The CT membership helper in `RuleTemplate._ct_check` originally
read `item["code"]` / `item["decode"]` directly from whatever
landed in the CT-bound attribute slot. That works for plain `Code`
attributes (like Encounter.type) but silently returns `None` for
AliasCode-shaped ones — where the real code/decode lives on
`item.standardCode`, not on `item`. AliasCode-bound attrs include
`blindingSchema`, `studyPhase`, etc.

Symptom: rules like DDF00217 ("blindingSchema must be a Trial
Blinding Schema code") would report `"None"/"None"` against valid
data because the lookup was pointed at the wrong level of the
embedded structure.

The fix is three lines in `_ct_check`:

```python
target = item
if "standardCode" in item and isinstance(item["standardCode"], dict):
    target = item["standardCode"]
code = target.get("code")
decode = target.get("decode")
```

**Lesson.** USDM has two parallel Code shapes — plain `Code` and
`AliasCode` (wrapping a `standardCode` plus `standardCodeAliases`).
Any generic helper that reads code/decode from a Code-valued
attribute must handle both. This trap surfaces silently: the rule
fires with a `None`/`None` error that *looks* like placeholder
data, not like a helper bug. When you see a CT finding reporting
the literal string `'None'` for both code and decode, check
whether the attribute is AliasCode-shaped before you go looking
at the fixture.

## 23. Auto-stubbed rule bodies are landmines

Most of this session's rule library was real hand-authored logic.
But a few rules (notably DDF00193 before it was rewritten) shipped
with auto-generated stub bodies that don't raise
`NotImplementedError` — they return a result but the check is
wrong. Example:

```python
# Auto-stub for DDF00193 — wrong shape
for item in data.instances_by_klass("StudyRole"):
    if not item.get("masking"):
        self._add_failure("Required attribute 'masking' is missing or empty", ...)
```

Rule text: "A masking is **expected for at least one study role** in
a study design with a blinding schema that is **not open label or
double blind**." The auto-stub enforced masking on every role,
regardless of blinding schema. It only got caught once the
`test_package.py` blockers were cleared and the engine started
running every rule against real fixtures.

**Lesson.** `NotImplementedError` stubs are honest — they fail
loudly and get counted as "not implemented" rather than "passing".
Rule bodies that ship a plausible-looking but wrong check are
worse: they quietly succeed on some fixtures and surface only when
a richer fixture exercises the rule's precondition. When sweeping
up remaining stubs, read the rule body, not just whether the file
has `NotImplementedError`. Cross-check against the rule text and
CORE JSONata.

## 24. `RulesValidationResults.to_dict()` row shape is a downstream contract

`usdm4.rules.results.RulesValidationResults` was rewritten in April
2026 as a `RuleStatus` enum plus a `RuleOutcome` dataclass, mirroring
the shape of `usdm4.core.core_validation_result.CoreValidationResult`.
The two sibling engines (CDISC CORE JSONata, usdm4 Python library)
now expose a consistent contract: dataclass results, `Errors` only as
an edge-serialisation target via `to_errors()`.

What's worth recording here is the **implicit contract on `to_dict()`
row keys** — one that lives in a Jinja template in a different repo,
so the coupling is invisible from this codebase.

**The contract.** `study_definitions_workbench` at
`app/templates/validate/partials/results.html` iterates the
`to_dict()` list and reads these row keys by name:

```
rule_id, status, message, level, klass, attribute, path, exception
```

It also filters with `{% if item['status'] not in ['Not Implemented',
'Success'] %}`, so the status string values (`"Failure"`,
`"Exception"`, etc.) are contract too. `RuleStatus(str, Enum)` keeps
bare-string equality working, so the template doesn't need to change.

**Why this lives in two places.** The row shape is produced by
`_row()` in `results.py` and consumed by the template in the
workbench repo. Neither file references the other. The `tests/usdm4/
test_files/convert/*_errors.yaml` baselines also pin the shape, but
those will regenerate silently if row keys change — the workbench
template won't. It'll just render blank cells.

**How to apply.**

- Do not simplify `_row()`'s key set until the workbench cuts over
  to a v4-only path (at which point both engines produce the same
  row shape and the template can be reconsidered).
- Adding new keys to rows is safe; removing or renaming existing ones
  is not.
- If you ever replace ValidationLocation with a richer location type,
  keep the five `ValidationLocation.headers()` keys populated in the
  row (even if empty strings) for back-compat. `_row()` does this by
  default — don't remove the initialisation loop without also
  checking the template.
- `to_dict()` takes `include_success` / `include_not_implemented`
  flags. Default is False for both, which matches what every current
  caller wants (template filters phantom rows anyway; tests filter by
  status). Flipping the defaults is a behavioural change to every
  caller — don't.

**Warning-level findings.** A second subtle trap: `Errors.to_dict()`
defaults to `level=ERROR`, which drops warnings. `_row()` calls it
with `level=Errors.DEBUG` explicitly so rules constructed at
`RuleTemplate.WARNING` (e.g. `rule_ddf00088.py`) still surface. Don't
remove the level argument.

## 24. Missing codelist must raise — one predicate, one contract

Standing invariant (2026-05-21): when a CT-checking rule asks the
Library to evaluate membership against a codelist that isn't loaded,
the Library raises `MissingCodelistError`. The rule does NOT catch
it. The rule engine (`rules/engine.py`) records it as a per-rule
EXCEPTION outcome — distinct from SUCCESS / FAILURE / NOT_IMPLEMENTED
— so the operator sees the config flaw immediately.

The earlier "defensive skip" pattern (return True when codelist
isn't loaded, on the theory that a cache refresh will activate the
rule) is forbidden. A stale CT cache that silently passes every
value is worse than a noisy exception: the validator is reporting
success on data it didn't actually validate.

**Implementation.** All CT-checking rules route through a single
membership predicate — `Library.find_in_codelist` (with
`Library.is_in_codelist` as a thin wrapper). The internal helpers
that previously lived on `RuleTemplate` (`_check_codelist`,
`_codes_and_decodes`, `_find_index`) and the public `has_codelist`
method are gone. `RuleTemplate._ct_check` delegates to the predicate.
DDF00229 and DDF00237 call the predicate directly because they
need shapes `_ct_check` doesn't support (cross-standard PT warning;
nested attribute path).

`MissingCodelistError` is raised on two conditions:

- The codelist isn't loaded in `_by_code_list` at all.
- The codelist is loaded but `terms[]` is empty.

Both are config flaws — the cache was built without a codelist a
rule requires, or with a malformed entry. The previous distinction
("loaded-but-empty rejects every value vs not-loaded skips silently")
is gone; both now raise the same exception.

**M11 validator side.** `RuleM11_002` follows the same invariant
with two additional config-flaw checks: it raises `RuntimeError` if
`ctx.ct is None` (validator was bypassed) and `MissingBindingError`
if `codelist_bindings.yaml` has no entry for an element listed in
the rule's hardcoded `_CT_ELEMENTS`. Three exception classes, each
pointing at exactly the config flaw to fix: regenerate the CT cache
(MissingCodelistError), wire the validator correctly (RuntimeError),
or regenerate `codelist_bindings.yaml` (MissingBindingError).

**Drift fixes shipped alongside.** Decode matching is now
case-insensitive (`find_in_codelist` casefolds preferredTerm and
submissionValue). `concept_id` matching stays case-sensitive
because NCI conceptIds are normatively uppercase. Empty-terms
behaviour is consistent across all CT-checking rules.

**Test infrastructure.** A single `FakeCT` stub lives in each repo's
test tree (`tests/usdm4/rules/ct_helpers.py` and
`tests/validation/m11/rules/helpers.py`) so DDF00229 / DDF00237 /
M11_002 tests use the same stub and can't drift from the Library
contract. The two copies are deliberately not shared across repos.

**How to apply.**

- New d4k rule that checks CT membership: subclass `RuleTemplate`,
  delegate to `self._ct_check(config, klass, attribute)`. Don't write
  your own `is_in_codelist`/`has_codelist` call unless you need
  something `_ct_check` can't express (nested attribute, custom
  severity logic).
- New M11 rule that checks CT membership: subclass the M11
  `RuleTemplate`, call `ct.is_in_codelist(value, codelist_id,
  by="any")` directly. Let `MissingCodelistError` propagate. Don't
  add a `has_codelist` guard — the method doesn't exist anymore.
- Codelist not loading at runtime: don't paper over with a skip;
  regenerate the CT cache (or the missing-CT extension YAML) so the
  rule has data to validate against.

## 25. A schema that ignores extra keys eats the fields its consumer reads

`Assembler.execute` validates its input with `AssemblerInput.model_validate` and then passes
`model_dump()` to the sub-assemblers. Any key a schema model does not declare is dropped there by
pydantic's default `extra="ignore"` — silently, before the assembler that reads it ever runs.

`TimelineInput` declared only its six feature blocks, so `table_type` never reached
`TimelineAssembler._main_index` and `table_title` never reached `_add_timeline`. Neither failed
visibly: `_main_index` falls back to the first table, the caller puts the main table first, and a
dead mechanism and a working one agree on every input anyone had tried. The unit tests missed it
because they call `timeline_assembler.execute()` with raw dicts — bypassing the validation step
that was doing the damage.

**Rules.** Every field a sub-assembler reads out of its input must be declared on the
corresponding schema model; reading it with `.get()` and a default is not enough, because the
default hides the loss. Prefer declaring the field to opening `extra="allow"` — the declaration is
the contract. And when a test builds assembler input by hand, it is not exercising the path
production uses: assert the field end to end, through `Assembler.execute`, at least once.

## A caught exception that leaves half its work behind is worse than one that propagates (2026-09-18)

`TimelineAssembler._execute_one` registered a table's activities, then failed building that table's
timepoints and timeline, twice, on an empty timepoints list. Both failures were caught and logged
exactly as the error-handling convention asks. The result still corrupted the output: the
activities stayed in `self._activities` with no `ScheduledActivityInstance` referencing them, so
the study design carried 90 activities across eight protocols that were linked to nothing, and
`usdm.json` looked clean. The loss was visible only in the error log.

Worse, `_main_index` had already chosen the main timeline before the failure. On two protocols its
pick was the table that died, so the study ended up with no `mainTimeline` at all — a conformance
defect caused entirely by the recovery path.

**Rules.** Catch-and-log is only safe where the caught operation has no side effects before the
throw. Where it does, validate the precondition before the side effects start, not after. And when
a choice is made across a set — which table is main, which item is primary — make it over the
members that actually survived, because a choice made over the input silently points at nothing.

## Test what a fix does to the output, not what it does to the error log (2026-09-18)

The register row this closed predicted the corpus quality gate would fall, because five of the
eight affected protocols agreed with their reference while losing timelines to the crash. It did
not move at all. Those tables crashed because the decode found no timing row and no visit row, so
`timepoints.items` was empty — and the timepoints list is the spine that epochs, encounters and
SAIs are attached to by positional index. A table without it could never have produced a
`ScheduleTimeline` however the crash was handled. A destroyed timeline and an impossible one are
indistinguishable in a count.

Running the candidate as a monkey-patch against the three real input shapes, before writing it,
gave the true answer — counts unchanged, orphans gone, main flag restored — and gave it cheaply
enough to correct the issue text before it was raised.

**Rule.** Before fixing a crash that is suspected of hiding content, work out what the code would
have produced had it not crashed. If the answer is *nothing*, the fix is correctness and hygiene,
not a scoring change, and saying so up front is worth more than the fix.

## `100%` coverage makes a test's premise part of the contract (2026-09-18)

`pytest.ini` enforces `--cov-fail-under=100`, and one existing test reached `execute`'s outer
`except` by passing a non-dict table element, relying on `_main_index` raising on it. The new
precondition check answers False for a non-dict and skips it, so nothing reached that handler any
more. Every assertion in the test still passed; the suite would have failed on coverage.

**Rule.** Under a 100% gate, a test that exercises a branch *by side effect* is holding that branch
open. When a change alters how input reaches it, the test has to be rewritten to reach it
deliberately — here by making the final ordering pass raise — and the case it used to cover keeps
its own test.

## Restructure behind a pin of the output, and the output includes the creation order (2026-09-25)

Issue 63 replaced the timeline assembler's input and split one 1,200-line class into
parse → plan → build → naming. It kept behaviour because the output was pinned
BEFORE any code moved: five fixed inputs, everything the other assemblers read,
saved as JSON by one run with the save flag on, on the unchanged code
(`tests/usdm4/assembler/test_timeline_pin.py`). Four reproduced byte for byte after
the restructure; the fifth differed in exactly the one place the new grammar
predicted, and that difference was listed with its reason before the expected file
was re-saved.

- **Ids are output.** The builder numbers ids per class in creation order, and CT
  codes are objects too, so creating an epoch's `type` code a step earlier renumbers
  every later `Code`. The build stage creates objects in the old order on purpose —
  a "harmless" reordering is a diff in every downstream id.
- **Pin first, then convert the fixtures once, mechanically.** The old inputs were
  rewritten into the new schema by rules written down beside them (the plan, 63.5,
  and `validate/corpus_adapter.timeline_input_to_schedule`), so a difference could
  only come from the code.
- **Refuse unknown keys at a public input.** The old schema's `extra="ignore"` once
  hid `table_type` from the assembler; the new one refuses them, and the retired
  shape fails loudly instead of assembling to nothing.
- **A monkeypatch targets the module object the code looks the name up in.**
- **Keep a known defect pinned, and say so in the test.** A blank timing still gets
  no `Timing`; the test names the later rule (R4) that changes it, so fixing it is a
  deliberate diff rather than a surprise.

## Tie work together by its reason, and check the callers before you do (2026-09-26)

The timeline design said the expander change "ships in the same branch as R5, never after". The
reason was real — R5's loop makes the unfixed expander recurse without end — but the reason only
required *not after*. A search for callers showed nothing on the protocol → USDM build path uses
the expander (only `usdm4`'s own tests), so it gates the release, not the build. Splitting it out
made R5 smaller and left B and C unaffected.

- **When a design binds two pieces of work, write down what breaks if they are split.** Here:
  a release in which the assembler emits a loop the expander cannot walk. That names the real
  gate (the release) and the real ordering (no later than).
- **Check the callers before accepting a coupling.** One grep across the sibling repos settled it.
- **Under a frozen input schema, read every open decision against the schema.** U4-7's "unless the
  caller supplies one" looked harmless and had no field to arrive in; the only route was a
  `HeaderNote` side channel, which the project rules out.

## A bare number never guesses a length (2026-09-26)

U4-15 lets a unitless timing default to days. U4-28 refuses the same for a cycle length: a wrong
cycle length moves every later cycle's `Day 1` through the U4-27 chain, where a wrong timing moves
one column. Units come from what is printed — the value, the field's row label, then the timing
row label — and otherwise the field is unread with a warning that says why.

## An id is only an identity within the scope that checks it (2026-09-26)

R6's design said a column "in two timelines (same `id`)" is one visit. The schema checks column
ids unique per timeline only, and every caller numbers them `c1…` per timeline, so across
timelines the same id routinely names different visits (`features`, `nct04557384` pins). Keying a
shared `Encounter` on it would have merged unrelated visits with no error.

- **Before keying cross-scope identity on an id, find where uniqueness is enforced and how callers
  mint it.** The validator's scope is the id's scope; anything wider is a new contract.
- **A silent merge is worse than a visible duplicate.** When the identity can't be trusted, build the safe interim (one `Encounter` each), pin it in a test, and log the real fix
  (an explicit reference on the input, since built as `ColumnInput.copy_of`).

## A field the schema accepts is not a field the build reads (2026-09-26)

R6 and R7 each found the same defect: `entry_condition` and `attaches_to` were declared on
`ScheduleTimelineInput`, validated (family checks included), and then dropped — `parse_timeline`
never copied them onto `ParsedTimeline`. A caller got no error and no effect.

- **When a rule consumes a schema field, trace it from the schema to the object that uses it
  first.** The validator passing proves nothing about the build.
- **Frozen-schema fields added "for a later rule" are the ones at risk.** Every field on
  `ScheduleTimelineInput` is now carried; check the next one added the same way.

## Pick a test case from its headers, not its row names (2026-09-26)

NCT02674152 was proposed for R7 from its activity names (a `Pharmacokinetics` row on main, a PK
profile beside it). Its column headers, read after Dave had accepted it, showed a 48-column,
course-spanning PK schedule with a day and a clock time per column — not an Hour-0 profile, and more
than the frozen schema can carry. The pin had to be cut to course 1 Day 1.

- **Read `build/timepoints.yaml` (or `draft_patterns.py show <ID>`) before proposing a case.** The
  header shape decides what the case can exercise; the row names do not.
- **A fixture built from unreviewed drafts freezes the drafts' errors.** NCT02674152's main timing
  roles are wrong (`Week` as timing), so the pin carries wrong USDM. Say so in the fixture's
  `source` note and the as-built section, so a later change to that output is not mistaken for a
  regression.
- **The corpus "profiles" are mostly schedules.** Activity-level attachment is the only form the
  frozen schema allows; on real data it nests a whole course-by-course schedule in every visit
  that ticks the activity.

## Convert fixtures with the old code when the input contract changes (2026-09-26)

Issue 73 replaced text + pattern with structured values. The pin inputs were converted by a
one-off script that ran the OLD parse on each input and wrote down what the old code had read
— each timing, window, cycle and the Day 0 the old plan inferred — so the new input states
exactly what the old input meant. Every expected output then stayed byte-identical, and the pin
proved the refactor instead of being re-saved to agree with it. Hand-converting would have mixed
"what the protocol says" with "what the old reader managed", and a re-save would have hidden both.

## A reader in the wrong layer hides in the fallback, not the main path (2026-09-26)

`usdm4` took a strict pattern grammar, which looked like structured input — but every field fell
back to reading printed text when the pattern was missing, and the planner decided Day 0 from
whether a `Day 0` column was printed. The principle "`usdm4` is algorithm only" was broken by the
fallbacks and inferences, not the grammar. When a layer must not interpret text, list every
place it decides something from what is (or is not) printed, including emptiness checks
(`is_placeholder` read whether the timing label was blank).

## A period boundary is a new anchor, not a new rule (2026-09-27)

Issue 74 (R8). A crossover's second period restarts its day count after the washout. Rather than a
period field or a restart rule, the gate splits the columns into periods and the existing anchor
rule (U4-2, first column ≥ 0) runs inside each period. Every other rule — U4-3's zero timing, time
ranges, the crossing-zero rule — then applies per period unchanged, and U4-14's "one timeline per
period" was never needed. When a new structure seems to need a new rule, first ask whether it only
changes the scope an existing rule runs over.

## Check the committed code before asking or building (2026-09-27)

Twice in one session a question was put that the design already answered (the gate's start node,
U4-10 (a)), and work nearly restarted on something assumed built. Read the design's § 9 decisions and
grep the committed code for the field in question (`git grep` at the branch head) before asking Dave
anything or starting a build. A decision already taken is not re-asked; a feature already in the code
is not rebuilt.

## Running the timeline tests in the Cowork sandbox (2026-09-27)

Python 3.10, no `cdisc-rules-engine`. Install `simple_error_log`, `pydantic`, `pyyaml`,
`python-dateutil`, `platformdirs`, `jsonschema`, `lxml`, `requests`, `beautifulsoup4`, `pytest`,
`pytest-cov` and run with `PYTHONPATH=src:.`. The repo's `.coverage` cannot be removed from the
mount: set `COVERAGE_FILE` to a fresh directory under `/tmp`. The whole `tests/usdm4/assembler`
directory hangs at `test_amendments_assembler.py`; run the timeline subset (the re-verify command)
instead. `pkill -f <pattern>` kills the calling shell when its own command line matches.
**2026-09-27 (#75):** copying `src` and `tests` out of the mount (`tar`, excluding `.git` and
`__pycache__`) into `/tmp` and running there avoids both the `.coverage` and the permission
problems; the rest of `tests/usdm4/assembler` then ran in 144 s (813 pass). A bash call is cut at
about 3 minutes and a background process dies with it, so split a run to fit.

## Absent is not the same as blank until the build says so (2026-09-27)

Issue 75. Dropping the epoch from a copied column in the r6 pin was meant to remove a duplicate
epoch. It would have replaced it with an empty-label one: the build treated "no epoch sent" as
"epoch with empty text" and still created and linked a `StudyEpoch`. Two other pins already
carried that defect unnoticed (`T2-EP1`, `T3-EP1`). Before removing a value from a fixture to make
an object disappear, check what the build does with the value absent — run it and look.

## A memory note is not repo state (2026-09-27)

A project memory line said Dave had "given up on the expander". It was read as the work being
abandoned, and a non-existent "release rule" problem was built on it. The repo docs said the
opposite. When a note and the repo disagree, the repo is the state; ask what the note means rather
than infer from it.

## The expander shows every day of a subject; never simplify its output (2026-09-27)

The expander exists to show what happens to a subject, day by day. A washout loop of 1 day
with a 7-day minimum is seven timepoints, not one entry and a jump: collapsing repeats for
readability removes the thing the expander is for (Dave). It is illustrative, not normative —
its rules (run a loop twice, run a gate to a minimum read from the condition text) are a
demonstration of execution, not a statement of what USDM means.

## On a looped walk, time depends on the path, not the timing chain (2026-09-27)

A timing chain gives an instance's time from its anchor, once. On a second pass, or after a
second anchor, the same chain gives the same time, so the walk must carry a shift. Only the
loop's start, entered from the decision, is re-timed — re-timing every instance met again put
the second pass of `C3+D15` on the first pass's `C3+D1` day. Check a pass-2 time on a pin
before trusting the rule.

## A doc's claim about the code is checked against the code before it is carried forward (2026-09-27)

Tidying `docs/` meant moving claims from old documents into new ones. Three had gone false
without anyone noticing: the design said timings in a unit other than the anchor's were
converted (never built — N12); the CRE notes and the new issue N7 said execution errors were
classified by string matching (replaced by `executionStatus` in #54, two months earlier); the
integration README quoted d4k counts two revisions out of date. Each was caught only by opening
the source file. When a statement moves from one doc to another, read the code it describes
first; a doc repeating another doc is not evidence.

Separately: before deleting a doc, grep code, tests and fixtures for its name, not just `docs/`.
The timeline design was cited by four modules, a schema test and six pin input files.

## A review finding is logged only after it is checked in the code (2026-09-27)

The structure review ran as three parallel read-only reviews. Their findings were claims, not
evidence: one ("the `in data` guards in `identification_assembler.py` are always true") was
wrong — those guards default harmlessly — and was dropped once the lines were read. Before a
finding becomes an `N` row, open the cited lines and confirm the mechanism. And sort findings
by effect, not by where they were found: the silent rule loader and the zero-rules CORE pass
came up as "structure" but give wrong validation results, so they were logged as bugs
(fixed in GitHub 117), not parked in the tidy-up group.

## `valueCode` takes a `BaseCode`, and a failed create is silent (2026-10-09)

`ExtensionAttribute.valueCode` is typed `BaseCode`, not the API `Code` that `builder.cdisc_code()` returns. Passing the `Code` fails validation inside `builder.create`, which logs the exception and returns `None`, so the extension is simply missing. Convert with `BaseCode(**code.model_dump(include={...}))` as `identification_assembler._identifier_type` does, and test the stored value, not the absence of an error. Found by GitHub 86's first test run.

## One import path in tests, and the rule engine reloads library modules (2026-11-11, 2026-12-22)

Tests import `usdm4`, never `src.usdm4`: the second name loads a second copy of every class, so `cls is klass` is false, a patch misses the code under test and pydantic refuses the other copy's instances. Until GitHub 118 the suite used both, and two document assembler tests had skipped themselves on the clash, with a message that blamed the builder. `tests/usdm4/test_import_path.py` now refuses the second name. A test asserts its own setup; it never skips because the setup failed.

The rule engine loads each `rule_ddf*.py` with `spec_from_file_location` under the module name already in `sys.modules`, replacing it, so `patch("usdm4.rules.library.rule_x.name")` can patch a module the test's imported class no longer uses. **How to apply:** patch a rule's dependency through `RuleX.validate.__globals__`.

Coverage is measured on `src`, not `usdm4`: the name also counts the fake rule files the engine tests write to a temporary folder.

## Warnings are fixed, never filtered (2026-11-25)

Dave's rule: a warning is fixed where it is caused, never hidden with a `filterwarnings` entry. A test that calls deprecated code on purpose checks the warning with `pytest.warns`, so the test fails if the warning goes. With `referencing`, enter a component by `$ref` into the registered file: handing the bare component to a validator reads its `#/components/...` references against the component. Found by GitHub 110.

## A second object of the same kind needs its own name (2026-12-03)

The builder's cross reference refuses an object whose name it already holds, and `builder.create` then logs the failure and returns None, so the object silently goes missing. GitHub 112 built prior amendments with the same names as the current one ("CHANGE_1", "ENROLLMENT") and the same date name twice: the second date and every prior change were dropped. Anything built once per item in a list, beside one built once per study, needs a name that carries the item (`PRIOR_1_CHANGE_1`). Check by building two and counting what comes back.

## Check the current mapping sheet before calling something a USDM gap (2026-12-22)

`StudyAmendment.primaryReason` holding one reason was logged as a model gap because M11 says "Multiple values can be selected" for Primary Reason for Amendment and M11 to FHIR mapping sheet 03.13 said multiple. Sheets 04.01 and 04.04 say 0..1. The issue here cited another repo's issue; that one was closed on 2026-12-03 and ours stayed open. One primary reason is right; any others go in `secondaryReasons`. **How to apply:** state the evidence in the issue itself, never by another repo's issue number, and recheck it against the current sheet and M11 before raising anything with CDISC.

## No findings is a pass only if something ran (2026-12-22)

"No findings" and "nothing was checked" look the same unless the result says how much ran. The d4k loader, the CORE loader and the CORE crash handler each hid a failure behind an empty list, and each gave a clean result (GitHub 117). Existing tests had asserted that silence, so full coverage did not show it. Any code that catches an exception on the way to a verdict records what did not run, and the verdict is not a pass when the count that ran is zero.

## An expected value copied from the output carries the fault (2026-12-22)

The assembler joined lines with a literal `/n`. A unit test and udp_prism's `fixes.yaml` both had `/n` in the expected value, because each was taken from what the code produced, so both passed on the fault and failed on the fix (GitHub 119). Another test asserted `len(...) >= 0` on the misspelt date name and could not fail. **How to apply:** take an expected value from the source document or the input, never from the output, and check that a new assertion fails without the code it covers.

## A refresh gets everything first, then swaps (2026-12-22)

The CT, BC and CORE refreshes each deleted the cache and then downloaded, so one failed request left no cache or part of one (GitHub 120). Fetching first is not enough by itself, because the failures were quiet: `cdisc_rules_engine`'s `CDISCLibraryService` catches a failed request and returns `{}` or `[]`, the BC reader logged it and went on, and one schema file on disk counted as all of them. **How to apply:** write beside the old copy and swap at the end; count an empty answer, or one without the expected part, as a failure; check for every file, not one that stands for the rest.

## A test for "no key" must clear the developer's own key (2026-12-22)

Five CORE tests cleared `CDISC_LIBRARY_API_KEY` only. They passed on a machine with no key and failed on Dave's, where the old name `CDISC_API_KEY` is set, and pytest printed the key in the failure output (GitHub 120). `tests/conftest.py` now removes both names for the whole run; a test that needs a key sets a made-up one. **How to apply:** when code starts to read a new environment variable, run its tests with that variable set as well as without.

## After a cache refresh, compare the content; passing tests do not show a loss (2026-12-23)

The first BC refresh of GitHub 121 completed and the tests passed, but comparing the old and new files property by property showed that fixed values had gone, because CDISC had moved them from `valueList` to `assignedTerm`. The CT comparison showed two renamed terms and an older package winning over a newer one. **How to apply:** after a CT or BC refresh, compare old and new by list, term and value, explain everything that went, and run the samples in both engines. Add a renamed term to `former_names` in `ct_config.yaml` if its code list is in `klass_attribute_mapping`.

## Retest a workaround when the engine moves (2026-12-23)

CORE-000955 and CORE-000956 were left out of every run because an early engine crashed on them. They already ran on 0.16.0, so two rules were not checked for longer than needed (GitHub 121). **How to apply:** at each engine upgrade, take each workaround in `docs/cre_issues.md` out and see whether the fault is still there.
