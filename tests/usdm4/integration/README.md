# Integration tests

End-to-end tests that wire the assembler to a validation engine. Each test
takes an `AssemblerInput` dict, runs `Assembler.execute`, serialises the
resulting `Wrapper`, and validates the JSON output with d4k or CDISC CORE.

## Why these are separate from `tests/usdm4/assembler/`

The unit tests under `assembler/` exercise individual sub-assemblers in
isolation with mocked dependencies. They're fast and they catch unit-level
regressions.

These integration tests answer a different question: **does the assembler
produce output that passes validation?** That requires a real run of the
whole pipeline, which is slower and depends on the validation engines.
Keeping them separate means `pytest tests/usdm4/assembler` stays snappy and
deterministic.

## What's here

| File | Engine | Run by default? |
| --- | --- | --- |
| `conftest.py` | — | the minimum input, and the assembled full study as a JSON file |
| `test_assembler_to_d4k.py` | d4k (Python rules) | yes |
| `test_assembler_to_core.py` | CDISC CORE | yes, if the CORE cache is populated; marked `slow` |
| `test_assembler_protocol_inputs.py` | — | yes — the assembler on input saved from two usdm4_protocol M11 imports (`test_files/integration/assembler_input_*.json`); checks the values in the USDM (GitHub 119) |
| `test_assembler_saved_output.py` | — | yes — the whole USDM for each saved input, compared with the saved output in `test_files/assembler_output` (GitHub 124); to re-save, see `tests/usdm4/helpers/saved_output.py` |
| `test_saved_studies.py` | d4k (Python rules) | yes — the quality of each saved output: references, chains, d4k findings, placeholders, and nothing in the input lost (GitHub 124); what is accepted is in `tests/usdm4/helpers/accepted_findings.py` |
| `test_samples.py` | d4k and CDISC CORE | yes — the real files in `validate/samples` and a made-up study with the model classes that they lack (GitHub 124). The findings of d4k and CORE equal those in `test_files/sample_findings`, and the two differ only where `accepted_findings.py` has a reason; loading and writing back loses nothing; the fixer makes nothing worse. CORE runs on the two small files only: after an engine upgrade, run the file once with `USDM4_SAVE_EXPECTED=1` to do them all, and look at what changed |
| `test_fixer_d4k.py` | d4k (Python rules) | yes — `USDM4().fix()` on sample 7 with injected duplicate ids and CT faults; the fixed file must fail only what the sample fails (GitHub 106) |

## The full study and the minimum study

`test_files/integration/assembler_input_full.json` is a made-up study with
everything the assembler can build. d4k and CORE must report nothing on it
except the findings in `tests/usdm4/helpers/accepted_findings.py`, each of
which has its reason. A new finding is a fault to fix, not an entry to add,
unless it can't be met from what the input holds. An accepted finding that
goes away fails the test too, so take it off the list.

The minimum study in `conftest.py` only shows that the smallest input still
builds. It is not validated, because most of what the rules ask for isn't in it.

## Running

```bash
# Everything, CORE included
pytest tests/usdm4/integration

# Only the slow (CORE) tests
pytest -m slow tests/usdm4/integration

# Without the slow tests
pytest -m "not slow" tests/usdm4/integration
```

## CDISC CORE prerequisites

The CORE tests are skipped if the cache for USDM v4-0 isn't
populated. To populate it once:

```python
from usdm4 import USDM4

USDM4().prepare_core(version="4-0")
```

CI should do this in a setup step. Setting `USDM4_SKIP_CORE=1` skips them
unconditionally (use this on a developer laptop where you don't want
to wait for CORE).

## Where the corpus harness lives

`validate/eval_corpus.py` runs the same pipeline against a real protocol
corpus. That's a research / triage tool, not a test. It writes a structured
YAML report and is the right place to evaluate the assembler at scale.
