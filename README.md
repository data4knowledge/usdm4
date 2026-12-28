# USDM4

A Python library for the CDISC TransCelerate Unified Study Data Model (USDM) Version 4.

## Overview

USDM4 provides tools for building, assembling, validating, and expanding clinical study definitions using the USDM Version 4 specification. It enables programmatic creation and manipulation of machine-readable study definitions that conform to CDISC standards.

## Features

- **Build** - Create USDM4 study structures programmatically with a fluent builder interface
- **Assemble** - Orchestrate complete study assembly from structured input data
- **Validate** - Validate USDM4 JSON files via two complementary engines (the bundled d4k Python rule library and the CDISC CORE engine)
- **Load** - Load USDM4 data from JSON files or dictionaries
- **Expand** - Expand schedule timelines for study designs

## Installation

```bash
pip install usdm4
```

### Requirements

- Python 3.12 or higher (required by the `cdisc-rules-engine` dependency)

## Quick Start

```python
from usdm4 import USDM4
from simple_error_log.errors import Errors

# Initialize
usdm = USDM4()
errors = Errors()

# Create a minimal study
wrapper = usdm.minimum("My Study", "SPONSOR-001", "1.0", errors)

# Access the study
print(wrapper.study.id)
```

## Usage

### Loading Studies

Load a study from a JSON file:

```python
errors = Errors()
wrapper = USDM4().load("study.json", errors)
```

Load from a dictionary:

```python
data = {...}
wrapper = USDM4().loadd(data, errors)
```

### Validating Studies

USDM4 provides two complementary validation engines, both invoked from the
`USDM4` facade.

The d4k engine — usdm4's own Python rule library — runs the V4 DDF rule
catalogue. It is fast enough for tight feedback loops and has no external
dependencies:

```python
result = USDM4().validate("study.json")

if result.passed_or_not_implemented():
    print("Validation passed")
else:
    print("Validation failed")
```

A file with only warnings passes. `result.to_dict()` and `result.format_text()` give the
warnings as well as the errors, so read them after a pass too.

The CDISC CORE engine — wrapping the `cdisc-rules-engine` package — runs the
same catalogue in JSONata against authoritative CDISC sources. Use it as an
independent cross-check; it needs a CDISC Library API key and downloads
rule definitions on first use:

```python
import os

os.environ["CDISC_LIBRARY_API_KEY"] = "your-api-key-here"

result = USDM4().validate_core("study.json")

if result.is_valid:
    print("CORE validation passed")
else:
    print(result.format_text())
```

To pre-populate the CORE cache (useful at server startup or before running
in offline environments):

```python
USDM4().prepare_core()
```

Both results have `is_valid`, `rules_executed`, `finding_count`, `format_text()`, `to_errors()`
and `report()`, and they mean the same in both. A file is valid if rules ran and nothing worse
than a warning was found. `report()` gives the result as a dictionary with the same layout for
both engines, ready for YAML or JSON. What `to_dict()` returns differs per engine.

For running both engines and aligning their per-rule results from the
command line, see `validate/README.md`.

#### CORE validation API

For more control, use `CoreValidator` directly without the `USDM4` facade:

```python
from usdm4.core import CoreValidator

validator = CoreValidator(
    cache_dir="/path/to/my/cache",
    api_key="my-api-key",
)
result = validator.validate("study.json", version="4-0")
```

`validate_core(file_path, version="4-0", cache_dir=None, api_key=None, verbose=False)` parameters:

- `file_path` — Path to the USDM JSON file.
- `version` — `"3-0"` or `"4-0"` (default `"4-0"`).
- `cache_dir` — Optional path to the cache directory. Defaults to a platform-appropriate location via `platformdirs` (see "CORE validation cache" below).
- `api_key` — Optional CDISC Library API key. Falls back to the `CDISC_LIBRARY_API_KEY` environment variable. The old name, `CDISC_API_KEY`, still works, with a warning.
- `verbose` — `True` shows the engine's own log and console output, hidden by default. It is long; use it to diagnose a run.

`CoreValidationResult` properties:

- `is_valid` — `True` if rules ran and nothing worse than a warning was found. `False` when no rules ran.
- `finding_count` — Total number of individual validation errors across all findings.
- `execution_error_count` — Number of rule execution errors (rules that don't apply to this file) and load errors.
- `load_errors` — Why the rules or the CT could not be loaded, e.g. a failed download or no API key. Empty when all loaded.
- `rules_executed` — Total rules that ran. A rule that crashed is not counted.
- `ct_packages_available` — Number of CT packages known to CDISC Library.
- `ct_packages_loaded` — List of CT package names loaded for this file.
- `findings` — List of `CoreRuleFinding` objects.

`CoreValidationResult` methods:

- `format_text()` — Human-readable text report.
- `to_dict()` — JSON-serialisable dictionary.

`CoreRuleFinding` — one rule that reported errors:

- `rule_id` — The CORE rule identifier (e.g. `"CORE-000996"`).
- `description` — Human-readable description of what the rule checks.
- `message` — Error message template from the rule.
- `errors` — List of error detail dicts.
- `ddf_id` — The CDISC DDF rule that the CORE rule implements (e.g. `"DDF00010"`), empty if it names none.
- `level` — `Errors.ERROR` or `Errors.WARNING`, the level of that DDF rule. A rule with no DDF rule is an error.
- `error_count` — Number of errors for this rule.

`CoreCacheManager` — accessed via `validator.cache_manager`:

- `cache_dir` — The root cache directory path.
- `clear()` — Remove all cached resources; they will re-download on next use.
- `refresh(version="4-0", api_key=None)` — Download everything again and replace the cache. If anything is not received the cache is left as it was, and the returned status is not ready, with `details` naming what is missing.
- `rules(version)`, `ct_packages()`, `ct_package_data(package)` — The rules, the names of the CT packages and the codelists of one package: from the cache, or else downloaded and cached. `CDISCLibraryError` if not received.

#### CORE validation cache

The rules and the CT are downloaded from the CDISC Library when first needed and kept on disk.

| Resource | Location | Source on first run |
|----------|----------|---------------------|
| Validation rules | `{cache_dir}/rules/usdm/4-0.json` | CDISC Library API |
| CT package list | `{cache_dir}/ct/published_packages.json` | CDISC Library API |
| CT codelist data | `{cache_dir}/ct/data/{package}.json` | CDISC Library API |

The JSONata functions and XSD schemas that the engine also needs are part of this package.

The engine reads its files from the working directory, so each run changes to a temporary folder and back. The working directory belongs to the whole process: a second `validate_core` in another thread waits for the first, and other threads should not use relative paths during a run.

The default `cache_dir` is platform-appropriate, resolved via `platformdirs`:

- macOS: `~/Library/Caches/usdm4/core/`
- Windows: `%LOCALAPPDATA%/usdm4/Cache/core/`
- Linux: `~/.cache/usdm4/core/`

For web-server deployments, pass an explicit `cache_dir` to `USDM4(cache_dir=...)` or `CoreValidator(cache_dir=...)`. To force a fresh download:

```python
from usdm4.core import CoreValidator

status = CoreValidator().cache_manager.refresh()
```

#### Troubleshooting CORE validation

- **"No CDISC API key"** — Set `CDISC_LIBRARY_API_KEY` in the environment.
- **Slow first run** — The first validation downloads rules and CT packages. Subsequent runs use the cache.
- **CT validation failures** — Check that `codeSystemVersion` values in your USDM JSON correspond to published CT packages. `result.ct_packages_loaded` shows which packages were loaded.
- **A rule that fails or gives an odd result** — Run with `verbose=True` (or `validate/core.py --verbose`) to see the engine's own output.
- **Stale cache** — If rules or CT packages have been updated upstream, replace the cache with `validator.cache_manager.refresh()`.

Engine bugs and workarounds are catalogued in `docs/cre_issues.md`.

#### CORE validation references

- [CDISC Rules Engine (CORE)](https://github.com/cdisc-org/cdisc-rules-engine)
- [CDISC Library](https://www.cdisc.org/cdisc-library)
- [USDM Specification](https://www.cdisc.org/standards/foundational/usdm)
- [cdisc-rules-engine on PyPI](https://pypi.org/project/cdisc-rules-engine/)

### Building Studies

Use the builder for programmatic study creation with access to controlled terminology:

```python
from usdm4.api.study_title import StudyTitle

errors = Errors()
builder = USDM4().builder(errors)

# Get CDISC codes
code = builder.cdisc_code("C207616")

# Get ISO codes
country = builder.iso3166_code("USA")
language = builder.iso639_code("en")

# Create organizations
sponsor = builder.sponsor("My Pharma Corp")

# Create any USDM4 class; None, with the reason in errors, when it is not valid
title = builder.create(StudyTitle, {"text": "My Study", "type": code})
```

### Assembling Studies

For structured assembly of complete studies from domain-organized input:

```python
errors = Errors()
assembler = USDM4().assembler(errors)

assembler.execute(
    {
        "identification": {...},
        "document": {...},
        "population": {...},
        "study_design": {...},
        "amendments": {...},
        "study": {...},
    }
)

wrapper = assembler.wrapper("MySystem", "1.0")
```

### Assembler JSON Input Structure

The assembler accepts a single dictionary with the following top-level keys, each processed by a dedicated sub-assembler:

```json
{
  "identification": { ... },
  "document": { ... },
  "population": { ... },
  "amendments": { ... },
  "study_design": { ... },
  "soa": [ ... ],
  "study": { ... }
}
```

All top-level keys are required except `amendments` and `soa`, which are optional.

A field that the input schema (`src/usdm4/assembler/schema`) does not have is refused, at every level: the assembler logs an error that names it (`Schema validation: study.compound — Extra inputs are not permitted`) and builds no study.

---

#### `identification`

Study identification, titles, identifiers, organizations, and roles.

```json
{
  "titles": {
    "brief": "string",
    "official": "string",
    "public": "string",
    "scientific": "string",
    "acronym": "string"
  },
  "identifiers": [
    {
      "identifier": "string",
      "scope": {
        "standard": "string",
        "non_standard": {
          "type": "string",
          "role": "string | null",
          "name": "string",
          "description": "string",
          "label": "string",
          "identifier": "string",
          "identifierScheme": "string",
          "legalAddress": {
            "lines": ["string"],
            "city": "string",
            "district": "string",
            "state": "string",
            "postalCode": "string",
            "country": "string"
          }
        }
      }
    }
  ],
  "roles": {
    "co_sponsor": {
      "name": "string",
      "address": {
        "lines": ["string"],
        "city": "string",
        "district": "string",
        "state": "string",
        "postalCode": "string",
        "country": "string"
      }
    },
    "local_sponsor": { },
    "device_manufacturer": { }
  },
  "other": {
    "sponsor_signatory": {
      "name": "string | null",
      "job_title": "string | null",
      "reference": ["string"]
    },
    "medical_expert": {
      "name": "string | null",
      "reference": ["string"]
    },
    "compound_names": "string | null",
    "compound_codes": "string | null"
  }
}
```

**Notes:**

- `titles` is optional (defaults to empty). Valid title types: `brief`, `official`, `public`, `scientific`, `acronym`.
- `identifiers` is optional (defaults to empty list). Each identifier `scope` must contain either `standard` or `non_standard`, not both.
- Valid `standard` keys: `nct`, `ema`, `fda-ind`, `fda-ide`, `jrct`, `nmpa`, `who`, `other`. Each is a predefined organization; all but `other` (an unknown organization) have an address.
- Valid `non_standard` type values: `registry`, `regulator`, `healthcare`, `pharma`, `lab`, `cro`, `gov`, `academic`, `medical_device`, `unknown`.
- Valid `role` values: `co-sponsor`, `manufacturer`, `investigator`, `pharmacovigilance`, `project manager`, `local sponsor`, `laboratory`, `study subject`, `medical expert`, `sponsor signatory`, `statistician`, `idmc`, `care provider`, `principal investigator`, `outcomes assessor`, `dec`, `clinical trial physician`, `sponsor`, `adjudication committee`, `study site`, `dsmb`, `regulatory agency`, `contract research`.
- `country` is an ISO 3166 code or name (`"US"`, `"DNK"`, `"Denmark"`), or a name in everyday use (`"United States"`, `"South Korea"`). One that is not known is left out of the address, with a warning.
- `roles` is optional (defaults to empty). Each role key (`co_sponsor`, `local_sponsor`, `device_manufacturer`) can be `null` to skip. The `address` field within each role is optional.
- `other` is optional. When present, all four sub-fields are read directly.
- `other.sponsor_signatory` is the M11 Title Page Sponsor Signatory entry, decoded by the caller: a signatory, or the location where the signatory information can be found, never both. With a `name`, a signatory role is created holding one assigned person with that name, the `job_title` (empty when not given) and the sponsor organisation as its organisation. The role names no organisation, as a role references persons or organisations, not both (DDF00190). The role code is NCIt "Signed By", an extra code added to the extensible study role codelist through `tools/extra_ct.yaml` until a signatory role term is published. With no `name`, the `reference` lines are the Sponsor Signatory Location, an extension attribute on the study version. Read with `StudyVersion.sponsor_signatory()` and `StudyVersion.sponsor_signatory_location()`.

---

#### `document`

Protocol document metadata and hierarchical content sections.

```json
{
  "document": {
    "label": "string",
    "version": "string",
    "status": "string",
    "template": "string",
    "version_date": "string",
    "language": "string"
  },
  "sections": [
    {
      "section_number": "string",
      "section_title": "string",
      "text": "string"
    }
  ]
}
```

**Notes:**

- All fields in `document` are optional.
- `language` is an ISO 639-1 code or language name (`"fr"`, `"French"`), English when not given. One that is not known becomes English, with a warning.
- Valid `status` values: `APPROVED`, `DRAFT`, `DFT`, `FINAL`, `OBSOLETE`, `PENDING`, `PENDING REVIEW` (case-insensitive).
- `version_date` should be in ISO format (e.g. `2024-01-15`). A date without a day, month or year (`"March 2024"`) is left out with a warning, as USDM needs a full date.
- Section hierarchy is determined by `section_number` depth: `"1"` = level 1, `"1.1"` = level 2, `"1.1.1"` = level 3.
- `text` content may contain HTML.

---

#### `population`

Population definitions and eligibility criteria.

```json
{
  "label": "string",
  "inclusion_exclusion": {
    "inclusion": ["string"],
    "exclusion": ["string"]
  },
  "planned_enrollment": 300,
  "cohorts": [
    { "name": "string", "planned_enrollment": { "minimum": 0, "maximum": 100 } }
  ]
}
```

**Notes:**

- `planned_enrollment`, on the population, a cohort or an entry of `study_designs`, is a number when it is a target. When it has an upper limit ("Maximum 300 participants") it is `{ "maximum": 300 }`, with a `minimum` when one is stated. It goes on the object it is stated for: state it for the population or for the cohorts, not both.
- Each inclusion and exclusion item is a text string describing the criterion.
- The `label` is used to generate the internal name (uppercased, spaces replaced with hyphens). With no label the name is `POPULATION`, with a warning. A study design is named from its `label` in the same way, and is `STUDY-DESIGN` without one.

---

#### `amendments`

Study amendment information. Can be `null` or empty to skip amendment processing entirely.

```json
{
  "identifier": "string",
  "summary": "string",
  "reasons": {
    "primary": "string",
    "secondary": "string"
  },
  "impact": {
    "safety_and_rights": {
      "safety": { "substantial": boolean, "reason": "string" },
      "rights": { "substantial": boolean, "reason": "string" }
    },
    "reliability_and_robustness": {
      "reliability": { "substantial": boolean, "reason": "string" },
      "robustness": { "substantial": boolean, "reason": "string" }
    }
  },
  "enrollment": {
    "value": "number | string",
    "unit": "string",
    "cohort": "string"
  },
  "scope": {
    "global": boolean,
    "countries": ["string"],
    "regions": ["string"],
    "sites": ["string"],
    "unknown": ["string"]
  },
  "changes": [
    {
      "section": "string",
      "description": "string",
      "rationale": "string"
    }
  ],
  "prior_amendments": [
    {
      "identifier": "string",
      "approval_date": "string",
      "enrollment": { "value": "number | string", "unit": "string", "cohort": "string" },
      "changes": [ { "section": "string", "description": "string", "rationale": "string" } ]
    }
  ],
  "prior_amendments_location": "string"
}
```

**Notes:**

- `reasons` values are the reason as written, with no code and no label: a term from the amendment reason codelist (e.g. `"New Safety Information Available"`), matched ignoring case, or `"Other: <text>"`. Any other text becomes Other with the text kept. `secondary` may be a list when there are several. The assembler builds the codes.
- Reason terms: Regulatory Agency Request To Amend, New Regulatory Guidance, IRB/IEC Feedback, New Safety Information Available, Manufacturing Change, IMP Addition, Change In Strategy, Change In Standard Of Care, New Data Available (Other Than Safety Data), Investigator/Site Feedback, Recruitment Difficulty, Inconsistency And/Or Error In The Protocol, Protocol Design Error, Other, Not Applicable.
- `enrollment` is optional: one enrollment, or a list of them when it is stated by cohort. `value` is a whole number, or a percentage with `unit` `"%"`. `cohort` is the name of one of the population's `cohorts`; without it the enrollment is for the amendment's scope.
- `scope` is optional. `countries` take ISO 3166 names or codes, or names in everyday use, and `regions` UN M49 names or codes (`"Europe"`, `"150"`); one that is not known is left out with a warning. Items in `unknown` are resolved to a country or region the same way. Empty strings in `unknown` are skipped.
- `prior_amendments` (M11 12.3) are the amendments before the current one, most recent first. Each becomes a StudyAmendment chained by `previousId` (the current amendment points at the first). 12.3 states no reason, impact or scope, so each takes primary reason Other ("Not in source document"), a Global scope and no impacts. `approval_date` becomes a Global Approval Date; a date that does not parse, or an enrollment value that is not a number, is left out with a warning.
- `prior_amendments_location` (M11 12.3 "specify alternative location") is where the Overview of Changes from each prior amendment can be found, when the protocol gives a location in place of the tables. Optional; held once as an extension attribute on the study version, read with `StudyVersion.prior_amendments_location()`.
- `changes` section references use `"NUMBER, TITLE"` format (e.g. `"1.5, Safety Considerations"`), which are matched against document sections.

---

#### `study_design`

Study design structure and trial phase.

```json
{
  "label": "string",
  "rationale": "string",
  "trial_phase": "string"
}
```

**Notes:**

- No field is required. With no `trial_phase`, or one that is not known, the phase is Not Applicable, with a warning.
- Valid `trial_phase` values: `0`, `PRE-CLINICAL`, `1`, `I`, `1-2`, `1/2`, `1/2/3`, `1/3`, `1A`, `IA`, `1B`, `IB`, `2`, `II`, `2-3`, `II-III`, `2A`, `IIA`, `2B`, `IIB`, `3`, `III`, `3A`, `IIIA`, `3B`, `IIIB`, `4`, `IV`, `5`, `V`, `2/3/4`. Prefixes `PHASE` or `TRIAL` are automatically stripped.
- Default intervention model is Parallel Study (CDISC code C82639).
- `products` and `devices` (optional) declare administrable products and medical devices by name. A device's `embedded_product` names a product the device holds (a drug/device combination product, e.g. a pre-filled inhaler). An administration names its product with `product_name` and its device with `device_name`. When the device embeds the administration's product, the product is reached through the device only (DDF00205). Devices are placed on `StudyVersion.medicalDevices`.

```json
{
  "products": [
    {
      "name": "Ace Powder",
      "dose_form": "Inhalation Powder",
      "substances": [{ "name": "Ace", "strength": ["100 ug", "200 ug"] }]
    }
  ],
  "devices": [{ "name": "Ace Inhaler", "embedded_product": "Ace Powder", "sourcing": "Locally Sourced" }],
  "interventions": [
    {
      "name": "Ace",
      "type": "Combination Product",
      "administrations": [{ "dose": "200 ug", "product_name": "Ace Powder", "device_name": "Ace Inhaler" }]
    }
  ]
}
```

- A substance's `strength` is text (`"10 mg"`, `"50 mg/5 mL"`), or a list when it comes in several strengths (`["10 mg", "20 mg"]`).
- A product's `dose_form` is a CDISC dose form (C66726) or an ISO 11239 (EDQM Standard Terms) pharmaceutical dose form, as M11 allows. An EDQM term is coded with the C66726 term of the same NCIt concept, or Unknown (C17998) when C66726 has none, and the EDQM term is kept in `standardCodeAliases` (code system `http://standardterms.edqm.eu`). The EDQM terms are packaged in `src/usdm4/ct/edqm/dose_forms.yaml`, generated by `tools/edqm_ct.py` from the NCI EVS EDQM-HealthCare Terminology Subsets (https://evs.nci.nih.gov/ftp1/EDQM-HealthCare/); the file header gives the NCI release and retrieval dates. Data from the EDQM Standard Terms database (http://standardterms.edqm.eu), reproduced with the permission of the European Directorate for the Quality of Medicines & HealthCare, Council of Europe (EDQM). The EDQM Standard Terms database is not a static list and content can change over time.

---

#### `soa` (Schedule of Activities)

A list of timelines, one entry per printed schedule. This entire section is optional.

```json
[
  {
    "type": "main",
    "id": "main",
    "title": "Schedule of Activities",
    "columns": [
      {
        "id": "c1",
        "epoch": { "text": "Screening" },
        "visit": { "text": "Visit 1", "markers": ["a"] },
        "timing": { "text": "Day -28 to -1", "start": -28, "end": -1, "unit": "days" }
      },
      {
        "id": "c2",
        "epoch": { "text": "Treatment" },
        "visit": { "text": "Visit 2" },
        "timing": { "text": "Day 1", "value": 1, "unit": "days" }
      },
      {
        "id": "c3",
        "epoch": { "text": "Treatment" },
        "visit": { "text": "Visit 3" },
        "timing": { "text": "Day 15", "value": 15, "unit": "days" },
        "window": { "text": "±3 days", "before": 3, "after": 3, "unit": "days" }
      }
    ],
    "activities": [
      { "name": "Informed Consent", "cells": [{ "column": "c1", "text": "X" }] },
      { "name": "Laboratory" },
      {
        "name": "Haematology",
        "parent": "Laboratory",
        "bcs": ["Hemoglobin Measurement"],
        "cells": [{ "column": "c1", "text": "X" }, { "column": "c3", "text": "X", "markers": ["b"] }]
      },
      { "name": "PK Sampling", "cells": [{ "column": "c2", "text": "X" }] }
    ],
    "footnotes": [
      { "marker": "a", "text": "May be done by telephone." },
      { "marker": "b", "text": "Only if clinically indicated." }
    ]
  },
  {
    "type": "profile",
    "title": "PK Sampling",
    "attaches_to": "PK Sampling",
    "columns": [
      { "id": "h0", "timing": { "text": "Pre-dose", "value": 0, "unit": "hours" } },
      { "id": "h2", "timing": { "text": "2 h", "value": 2, "unit": "hours" } }
    ],
    "activities": [
      { "name": "Blood Sample", "cells": [{ "column": "h0", "text": "X" }, { "column": "h2", "text": "X" }] }
    ]
  }
]
```

A timeline:

| Field | Content |
|---|---|
| `type` | Required: `main`, `extension_study`, `continued_access`, `follow_up`, `arm`, `cohort`, `unscheduled`, `early_termination`, `adverse_event`, `profile` or `unclassified`. The first `main` timeline is the main timeline; with none, the first timeline is. |
| `id` | Names the timeline so that another can refer to it. Unique in the list. |
| `title`, `description` | The timeline's label and description. |
| `entry_condition` | When a participant enters the timeline. With none, a default for the type is used. |
| `attaches_to` | A profile only: the name of the activity it details. |
| `attaches_at` | A profile only, instead of `attaches_to`: the visits it is run from, each `{ "timeline": "<timeline id>", "column": "<column id>" }`. |
| `day_zero` | `true` when the protocol numbers a Day 0. Default `false`: Day -1 is the day before Day 1. |
| `classification` | How the table was printed: `orientation`, `unit`, `placement`. |
| `rows` | The printed labels of the header rows, by field (`epoch`, `visit`, `cycle`, `cycle_length`, `timing`, `window`). Kept, not read. |
| `columns` | The columns in document order. A timeline with no columns is not built. |
| `activities` | The body rows in document order. |
| `footnotes` | The legend: each `marker` and its `text`. A marker is listed once. |

A column has an `id`, unique in its timeline, and any of these:

| Field | Content |
|---|---|
| `epoch`, `visit` | The printed `text`. |
| `timing` | A point (`value`, `unit`) or a range (`start`, `end`, `unit`). With `from`, a point is a delay after another column, given by its id; `"start"` is the start of the timeline: the first column may use it, and a later column when the first column does too. |
| `window` | `before`, `after` and `unit`. Neither may be negative. |
| `cycle` | `first` and `last`. The same number twice is one cycle; no `last` is open-ended (`Cycle 3+`). |
| `cycle_length` | `value` and `unit`. |
| `delay` | A gap of variable length, such as a washout: `min`, `max` (optional) and `unit`. The column then has no `timing` or `window`. |
| `repeat` | A visit that repeats: `visits` (`first`, `last`), `period` (`value`, `unit`) and `end` (a timing). Not with `cycle` or `delay`. |
| `copy_of` | The column of an earlier timeline that this one prints again, as `{ "timeline": "<timeline id>", "column": "<column id>" }`. The two share one encounter. |
| `notes` | Further header rows, each a `role`, a `text` and `markers`. |

An activity has a `name`, the `parent` row it sits under (by name), `markers`, `bcs` (Biomedical Concept names; one named by several activities is built once) and `cells`. A cell has its `column`, its printed `text` and `markers`.

**Notes:**

- The printed text is never read. Every value in a column takes `text` (used as the label), `markers` (the footnote markers printed on it) and `redacted` (`true` when the sponsor redacted it, with no other field set). A value sent as text only keeps its label, and a warning is logged when that leaves something out.
- `unit` is one of `minutes`, `hours`, `days`, `weeks`, `months` or `years`.
- Day numbers are sent as printed.
- A marker links its footnote to the column, activity or cell it is printed on. Each footnote becomes a `Condition`.
- Biomedical Concepts known to the CDISC BC library are used; any other name creates a `BiomedicalConceptSurrogate`.
- With `study_designs`, each design has its own `soa`. Two designs may use the same names, for visits or arms for example: in the study a name that an earlier design uses gets the design in front (`D2-E1`), and the label stays the same.

The full rules are in `docs/spec/timeline_assembler.md`.

---

#### `study`

Core study information and metadata.

```json
{
  "name": {
    "identifier": "string",
    "acronym": "string",
    "compound_code": "string"
  },
  "label": "string",
  "version": "string",
  "rationale": "string",
  "sponsor_approval_date": "string",
  "confidentiality": "string",
  "original_protocol": "string",
  "safety_event_reporting": [
    {
      "event_type": "string",
      "other_event_type": "string",
      "situational_scope": "string",
      "reporting_period_start": "string",
      "reporting_period_end": "string",
      "reporting_timing": "string",
      "reporting_method": "string",
      "backup_reporting_method": "string"
    }
  ]
}
```

**Notes:**

- The study is named from the first of `identifier`, `acronym`, `compound_code` and `label` that is stated: uppercased, non-alphanumeric characters removed. With none of them the name is `STUDY`, with a warning.
- `version` and `rationale` are empty in the study when not given.
- `sponsor_approval_date`, `confidentiality`, and `original_protocol` are all optional.
- `original_protocol` is converted to boolean: `"true"`, `"1"`, `"yes"`, `"y"` map to `true` (case-insensitive).
- `sponsor_approval_date` should be in ISO format (e.g. `2024-01-15`). Text that is not a full date is kept as the sponsor approval location.
- When present, `confidentiality`, `original_protocol`, `compound_codes` and `compound_names` are stored as extension attributes on the study version, as are the medical expert and sponsor signatory locations when no person is named.
- `safety_event_reporting` is optional: the rows of the M11 9.2 reporting table. Only `event_type` is required in a row. It is text: a C217287 term, matched ignoring case and a trailing full stop, takes its code; any other text becomes Other with the text kept as the other event type. `other_event_type` is kept only when `event_type` is Other. A row with a blank `event_type` is left out with a warning. Each row is held as an extension attribute on the study version whose value is an extension class, read with `StudyVersion.safety_event_reporting()`.

---

### Expanding Timelines

```python
from simple_error_log.errors import Errors
from usdm4 import USDM4
from usdm4.expander.expander import Expander

errors = Errors()
wrapper = USDM4().load("study.json", errors)
study_design = wrapper.study.versions[0].studyDesigns[0]
expander = Expander(study_design, study_design.scheduleTimelines[0], errors)
expander.process()
timepoints = [node.to_dict() for node in expander.nodes]  # in time order
```

## API Classes

Domain model classes are organised by area:

| Domain | Classes |
|--------|---------|
| Study Structure | `Study`, `StudyVersion`, `StudyDesign`, `StudyArm`, `StudyEpoch`, `StudyElement` |
| Interventions | `StudyIntervention`, `Activity`, `Administration`, `Procedure`, `Encounter` |
| Population | `StudyDesignPopulation`, `AnalysisPopulation`, `EligibilityCriterion`, `SubjectEnrollment` |
| Documents | `StudyDefinitionDocument`, `StudyDefinitionDocumentVersion`, `StudyAmendment` |
| Coding | `Code`, `AliasCode`, `BiomedicalConcept`, `Objective`, `Endpoint` |
| Timelines | `ScheduleTimeline`, `ScheduledActivityInstance`, `ScheduledDecisionInstance` |
| Organization | `StudyIdentifier`, `Organization`, `StudySite` |

## Development

### Running Tests

```bash
pytest
```

Tests require 100% code coverage.

### Code Formatting

```bash
ruff format
ruff check
```

### Building the Package

```bash
rm -rf build && python3 -m build --sdist --wheel
```

### Publishing

```bash
twine upload dist/usdm4-X.Y.Z*
```

Replace `X.Y.Z` with the new version: `dist/` keeps the files of earlier releases.

## License

This project is licensed under the GNU General Public License v3.0 - see the [LICENSE](LICENSE) file for details.

