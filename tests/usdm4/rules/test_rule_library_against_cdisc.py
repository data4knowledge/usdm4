"""The rule library holds the USDM v4.0 rules CDISC publishes, and no others.

``cdisc_v4_0_rules.json`` is every rule marked "Version 4.0 = Y" in
``Deliverables/RULES/USDM_CORE_Rules.xlsx`` of CDISC-org/DDF-RA, tag v4.0.0.
"""

import json
from pathlib import Path

import pytest

import usdm4
from usdm4.rules.engine import RulesValidationEngine
from usdm4.rules.rule_template import RuleTemplate

RULES_FILE = (
    Path(__file__).resolve().parent.parent / "test_files/rules/cdisc_v4_0_rules.json"
)
CDISC_RULES = json.loads(RULES_FILE.read_text(encoding="utf-8"))
LEVELS = {"ERROR": RuleTemplate.ERROR, "WARNING": RuleTemplate.WARNING}

# The check of the wrapper's usdmVersion, which CDISC has no rule for.
D4K_RULES = {"DDFSDW001"}


@pytest.fixture(scope="module")
def library():
    engine = RulesValidationEngine(
        str(Path(usdm4.__file__).parent), "usdm4.rules.library"
    )
    rules = [rule_class() for rule_class in engine.rules]
    return {rule._rule: rule for rule in rules}


def test_same_rules(library):
    assert set(library) - D4K_RULES == set(CDISC_RULES)


@pytest.mark.parametrize("rule_id", CDISC_RULES)
def test_same_text_and_level(rule_id, library):
    expected = CDISC_RULES[rule_id]
    assert library[rule_id]._rule_text == expected["text"]
    assert library[rule_id]._level == LEVELS[expected["level"]]
