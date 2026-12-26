"""Checks of an assembled study, as JSON, that no validation rule makes."""

import html
import re
from collections import defaultdict
from collections.abc import Iterator
from importlib import import_module
from pkgutil import iter_modules

import usdm4.api
from usdm4.api.api_base_model import ApiBaseModel
from usdm4.fixer.walk import instances, reference_attributes

# Text that stands where a value should be.
PLACEHOLDERS = {
    "",
    "12345",
    "n/a",
    "none",
    "none set",
    "not in source document",
    "not known",
    "not set",
    "not stated",
    "null",
    "tbd",
    "unknown",
}

# The input fields whose value must be held by an instance of one class. Any
# other value may be anywhere in the study.
HELD_BY = {
    "document.sections[].section_title": "NarrativeContent",
    "objectives.estimands[].population_text": "AnalysisPopulation",
    "objectives.objectives[].endpoints[].text": "Endpoint",
    "objectives.objectives[].text": "Objective",
    "population.inclusion_exclusion.exclusion[].text": "EligibilityCriterionItem",
    "population.inclusion_exclusion.inclusion[].text": "EligibilityCriterionItem",
    "soa[].activities[].name": "Activity",
    "soa[].columns[].epoch.text": "StudyEpoch",
    "soa[].columns[].visit.text": "Encounter",
    "soa[].footnotes[].text": "Condition",
    "study_design.arms[].name": "StudyArm",
    "study_design.interventions[].name": "StudyIntervention",
    "study_design.products[].name": "AdministrableProduct",
}

# The input fields held as a USDM name ("Ace Drug" as "ACE-DRUG") and not as
# printed: a product's label is its proprietary name (GitHub 126).
HELD_AS_NAME = {
    "study_design.interventions[].administrations[].product_name",
    "study_design.products[].name",
}


def broken_references(study: dict) -> list[str]:
    """Each reference to an object that is not there, or is of a class the
    model does not allow."""
    found = instances(study)
    klass_of = {instance.node["id"]: instance.klass for instance in found}
    broken = []
    for instance in found:
        for attribute, targets in reference_attributes(instance.klass).items():
            value = instance.node.get(attribute) or []
            for target in [value] if isinstance(value, str) else value:
                if klass_of.get(target) not in targets:
                    broken.append(f"{instance.path}.{attribute}: {target}")
    return broken


def broken_chains(study: dict) -> list[str]:
    """Each list whose previous and next ids do not run through every item, in
    the order of the list. Inclusion and exclusion criteria are two chains."""
    chains = defaultdict(list)
    for instance in instances(study):
        if "nextId" in instance.node:
            category = (instance.node.get("category") or {}).get("code")
            holder = instance.path.rpartition("[")[0]
            chains[holder, instance.klass, category].append(instance.node)
    broken = []
    for (holder, _, _), items in chains.items():
        ids = [None, *(item["id"] for item in items), None]
        linked = [(item["previousId"], item["nextId"]) for item in items]
        if linked != list(zip(ids, ids[2:])):
            broken.append(holder)
    return broken


def placeholders(study: dict) -> set[tuple[str, str]]:
    """The required text attributes with a placeholder, and its value."""
    required = _required_text()
    return {
        (f"{instance.klass}.{attribute}", value)
        for instance in instances(study)
        for attribute, value in instance.node.items()
        if (instance.klass, attribute) in required
        and isinstance(value, str)
        and value.strip().lower() in PLACEHOLDERS
    }


def lost_fields(source: dict, study: dict) -> dict[str, list[str]]:
    """The input fields with a value that the study does not have, and the
    values. Case, spacing and HTML tags are ignored."""
    by_class = defaultdict(list)
    for instance in instances(study):
        for value in instance.node.values():
            if not isinstance(value, (dict, list)):
                by_class[instance.klass].append(_plain(value))
    held = {klass: "\n".join(values) for klass, values in by_class.items()}
    anywhere = "\n".join(held.values())
    lost = defaultdict(list)
    for field, value in _values(source):
        where = held.get(HELD_BY[field], "") if field in HELD_BY else anywhere
        text = _plain(value)
        if field in HELD_AS_NAME:
            text = text.replace(" ", "-")
        if not re.search(rf"(?<!\w){re.escape(text)}(?!\w)", where):
            lost[field].append(str(value))
    return dict(lost)


def model_classes() -> dict[str, type[ApiBaseModel]]:
    """Each class of the model that has instances in a file, or subclasses that do."""
    return {
        name: klass
        for module in iter_modules(usdm4.api.__path__, "usdm4.api.")
        for name, klass in vars(import_module(module.name)).items()
        if isinstance(klass, type)
        and issubclass(klass, ApiBaseModel)
        and "instanceType" in klass.model_fields
    }


def _required_text() -> set[tuple[str, str]]:
    return {
        (name, attribute)
        for name, klass in model_classes().items()
        for attribute, info in klass.model_fields.items()
        if info.is_required() and info.annotation is str
    }


def _values(source, field: str = "") -> Iterator[tuple[str, object]]:
    """Every value in the input, with its field: ``soa[].columns[].id``."""
    if isinstance(source, dict):
        for key, value in source.items():
            yield from _values(value, f"{field}.{key}" if field else key)
    elif isinstance(source, list):
        for value in source:
            yield from _values(value, f"{field}[]")
    elif source not in (None, "", False):
        yield field, source


def _plain(value) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value)))
    return " ".join(text.split()).lower()
