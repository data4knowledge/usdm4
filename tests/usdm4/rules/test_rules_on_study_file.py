"""Rules run on a study read through the real DataStore (see study_file.py).

One row per behaviour: the rule, the change made to a study that passes it,
and how many findings are expected. The expected results are those of the
matching CDISC CORE rule unless the rule's source says otherwise.
"""

import importlib
from pathlib import Path

import pytest

import usdm4
from tests.usdm4.rules.study_file import (
    AFTER,
    COUNTRY,
    INTERVENTIONAL,
    OBSERVATIONAL,
    SINGLE_CENTRE,
    as_json,
    code,
    data_store,
    date,
    find,
    make,
    quantity,
    scope,
    study,
)
from usdm4.ct.cdisc.library import Library

MULTICENTRE = "C217005"
SINGLE_COUNTRY = "C217006"
MULTIPLE_COUNTRIES = "C217007"


def put(id: str, **fields):
    """A change: set these attributes of the instance with this id."""

    def change(file: dict) -> None:
        instance = find(file, id)
        assert set(fields) <= set(instance), f"{id} has no {set(fields)}"
        instance.update({name: as_json(value) for name, value in fields.items()})

    return change


def add(id: str, attribute: str, *values):
    """A change: add these values to a list of the instance with this id."""

    def change(file: dict) -> None:
        find(file, id)[attribute].extend(as_json(list(values)))

    return change


def drop(id: str, attribute: str):
    """A change: leave this attribute out of the instance with this id."""

    def change(file: dict) -> None:
        del find(file, id)[attribute]

    return change


def substance(id: str, reference=None):
    return make("Substance", id, referenceSubstance=reference)


def reference(value: str):
    return put("Parameter", reference=value)


def text(value: str):
    return put("Text", text=value)


CASES = [
    # Anchor timings
    ("DDF00009", put("SDI_Anchor", relativeFromScheduledInstanceId="SDO_Visit_1"), 1),
    ("DDF00009", put("SDI_Anchor", relativeFromScheduledInstanceId="SDI_Decision"), 1),
    ("DDF00009", put("SDI_Anchor", type=code("T", AFTER)), 1),
    ("DDF00009", put("SDI_Timeline", instances=[]), 1),
    ("DDF00011", put("SDI_Anchor", relativeFromScheduledInstanceId=None), 1),
    ("DDF00011", drop("SDI_Anchor", "relativeFromScheduledInstanceId"), 1),
    ("DDF00011", put("SDI_Anchor", relativeFromScheduledInstanceId="SDI_Decision"), 1),
    ("DDF00031", put("SDI_Timing", relativeFromScheduledInstanceId=None), 1),
    ("DDF00031", put("SDI_Timing", relativeToScheduledInstanceId=None), 1),
    ("DDF00031", drop("SDI_Timing", "relativeToScheduledInstanceId"), 1),
    ("DDF00031", put("SDI_Timing", relativeToScheduledInstanceId="SDI_Visit_2"), 1),
    ("DDF00036", put("SDI_Anchor", relativeToFrom=code("T", "C201353")), 1),
    ("DDF00036", put("SDI_Anchor", relativeToFrom=None), 1),
    ("DDF00036", put("SDI_Timing", relativeToFrom=code("T", "C201353")), 0),
    # Exits and default conditions
    ("DDF00037", put("SDI_Visit_2", timelineExitId=None), 1),
    ("DDF00037", put("SDI_Timeline", instances=[]), 1),
    ("DDF00038", put("SDI_Decision", defaultConditionId=None), 1),
    ("DDF00038", drop("SDI_Decision", "defaultConditionId"), 1),
    ("DDF00102", put("SDI_Visit_2", timelineExitId="SDO_Exit"), 1),
    ("DDF00102", put("SDI_Visit_2", timelineExitId="Unknown"), 1),
    ("DDF00108", put("SDI_Timeline", exits=[]), 1),
    ("DDF00108", drop("SDI_Timeline", "exits"), 1),
    # References that must stay inside one study design
    ("DDF00024", put("SDI_Epoch_1", nextId="SDO_Epoch_1"), 1),
    ("DDF00024", put("SDI_Epoch_2", previousId="SDI_Arm"), 1),
    ("DDF00024", put("SDI_Epoch_2", previousId="Unknown"), 1),
    ("DDF00028", put("SDI_Activity_1", nextId="SDO_Activity_1"), 1),
    ("DDF00028", put("SDI_Activity_2", previousId="Unknown"), 1),
    ("DDF00029", put("SDI_Encounter_1", nextId="SDO_Encounter_1"), 1),
    ("DDF00029", put("SDI_Encounter_2", previousId="Unknown"), 1),
    ("DDF00050", put("SDI_Arm", populationIds=["SDO_Population", "SDO_Cohort"]), 2),
    ("DDF00050", put("SDI_Arm", populationIds=["SDI_Epoch_1"]), 1),
    ("DDF00050", put("SDI_Arm", populationIds=["Unknown"]), 1),
    ("DDF00071", put("SDI_Cell_1", armId="SDO_Arm"), 1),
    ("DDF00071", put("SDI_Cell_1", armId="Unknown"), 1),
    ("DDF00072", put("SDI_Cell_1", epochId="SDO_Epoch_1"), 1),
    ("DDF00072", put("SDI_Cell_1", epochId="Unknown"), 1),
    ("DDF00105", put("SDI_Visit_1", epochId="SDO_Epoch_1"), 1),
    ("DDF00105", put("SDI_Decision", epochId="Unknown"), 1),
    ("DDF00106", put("SDI_Visit_1", encounterId="SDO_Encounter_1"), 1),
    ("DDF00106", put("SDI_Visit_1", encounterId="Unknown"), 1),
    ("DDF00107", put("SDI_Visit_1", timelineId="SDO_Timeline"), 1),
    ("DDF00107", put("SDI_Visit_1", timelineId="Unknown"), 1),
    ("DDF00127", put("SDI_Encounter_1", scheduledAtId="SDO_Anchor"), 1),
    ("DDF00127", put("SDI_Encounter_1", scheduledAtId="Unknown"), 1),
    ("DDF00152", put("SDI_Activity_1", timelineId="SDO_Timeline"), 1),
    ("DDF00152", put("SDI_Activity_1", timelineId="Unknown"), 1),
    ("DDF00251", put("SDI_Cohort", indicationIds=["SDO_Indication"]), 1),
    ("DDF00251", put("SDI_Cohort", indicationIds=["Unknown"]), 1),
    # Interventions the study design refers to
    ("DDF00101", put("SDI_Procedure", studyInterventionId=None), 1),
    ("DDF00101", put("SDI_Procedure", studyInterventionId="SDO_Intervention"), 1),
    ("DDF00101", put("SDI", studyInterventionIds=["Unknown"]), 1),
    ("DDF00101", put("SDO_Procedure", studyInterventionId=None), 0),
    ("DDF00240", put("SDI_Procedure", studyInterventionId="SDO_Intervention"), 1),
    ("DDF00240", put("SDI_Procedure", studyInterventionId=None), 0),
    ("DDF00252", put("SDI_Element", studyInterventionIds=["SDO_Intervention"]), 1),
    ("DDF00252", put("SDI", studyInterventionIds=[]), 1),
    # References inside a document, and from it
    ("DDF00168", put("Content_1", contentItemId="Unknown"), 1),
    ("DDF00168", put("Content_1", contentItemId="Item_1"), 1),
    ("DDF00168", put("Content_1", contentItemId=None), 0),
    ("DDF00204", put("Content_1", nextId="Unknown"), 1),
    ("DDF00204", put("Content_2", previousId="Text"), 1),
    ("DDF00204", put("Content_1", childIds=["Content_2", "Unknown"]), 1),
    ("DDF00245", put("Content_2", sectionNumber="1"), 2),
    ("DDF00245", put("Content_2", sectionNumber="1", displaySectionNumber=False), 0),
    ("DDF00245", put("Content_2", sectionNumber=None), 0),
    # The same thing given twice
    ("DDF00090", put("SDI_Activity_2", bcCategoryIds=["Category_1"] * 2), 1),
    ("DDF00100", put("Title_2", type=code("T", "C1")), 1),
    ("DDF00167", put("Version", documentVersionIds=["DocumentVersion"] * 2), 1),
    ("DDF00197", put("SDI", documentVersionIds=["DocumentVersion"] * 2), 1),
    ("DDF00197", put("SDO", documentVersionIds=["DocumentVersion"] * 2), 1),
    ("DDF00171", put("Abbr_2", expandedText="ADVERSE"), 2),
    ("DDF00171", put("Abbr_2", expandedText=""), 0),
    *(
        (rule, add(id, attribute, code("New", **fields)), findings)
        for rule, id, attribute in [
            ("DDF00032", "Version", "businessTherapeuticAreas"),
            ("DDF00054", "SDI_Encounter_1", "contactModes"),
            ("DDF00058", "SDI_Indication", "codes"),
            ("DDF00059", "SDI_Intervention", "codes"),
            ("DDF00156", "SDI_Encounter_1", "environmentalSettings"),
        ]
        for fields, findings in [
            ({}, 1),
            ({"codeSystem": "http://snomed.info/sct"}, 0),
            ({"codeSystemVersion": "2024-09-27"}, 0),
        ]
    ),
    ("DDF00052", add("Concept_1_Code", "standardCodeAliases", code("A"), code("B")), 1),
    (
        "DDF00052",
        add(
            "Concept_1_Code",
            "standardCodeAliases",
            code("A"),
            code("B", codeSystem="http://snomed.info/sct"),
        ),
        0,
    ),
    # Dates
    *(
        (rule, add(owner, "dateValues", *dates), findings)
        for rule, owner in [("DDF00093", "Version"), ("DDF00181", "DocumentVersion")]
        for dates, findings in [
            ([date("New", "C1", scope("S"))], 2),
            ([date("New", "C2", scope("S"))], 0),
            (
                [
                    date("New_1", "C2", scope("S1", COUNTRY, "FRA")),
                    date("New_2", "C2", scope("S2", COUNTRY, "DEU")),
                ],
                0,
            ),
            (
                [
                    date("New_1", "C2", scope("S1", COUNTRY, "FRA")),
                    date(
                        "New_2",
                        "C2",
                        scope("S2", COUNTRY, "DEU"),
                        scope("S3", COUNTRY, "FRA"),
                    ),
                ],
                2,
            ),
        ]
    ),
    # Values
    ("DDF00030", put("PersonName", text=None, familyName="Person"), 0),
    ("DDF00030", put("PersonName", text=None), 1),
    ("DDF00030", put("PersonName", text="", familyName=""), 1),
    ("DDF00242", put("SDI_Age", maxValue=quantity("Q", 65)), 1),
    ("DDF00242", put("SDI_Age", minValue=quantity("Q", 18)), 1),
    (
        "DDF00242",
        put("SDI_Age", minValue=quantity("Q1", 18), maxValue=quantity("Q2", 65)),
        0,
    ),
    # Biomedical concepts and eligibility criteria
    ("DDF00076", put("SDI_Activity_2", biomedicalConceptIds=["Concept_2"]), 1),
    ("DDF00076", put("Category_1", memberIds=["Concept_1"]), 2),
    ("DDF00076", put("Category_2", childIds=["Category_1"]), 0),
    ("DDF00158", put("SDI_Cohort", criterionIds=[]), 1),
    ("DDF00158", put("SDO_Population", criterionIds=[]), 1),
    ("DDF00158", put("SDI_Population", criterionIds=["SDO_Criterion_1"]), 1),
    # Study design class and characteristics
    ("DDF00227", put("SDO", studyType=code("T", INTERVENTIONAL)), 1),
    ("DDF00227", put("SDI", studyType=None), 0),
    ("DDF00228", put("SDI", studyType=code("T", OBSERVATIONAL)), 1),
    ("DDF00228", put("SDI", studyType=code("T", "C129000")), 1),
    ("DDF00228", put("SDO", studyType=None), 0),
    *(
        (rule, put(design, characteristics=[code(c, c) for c in codes]), findings)
        for rule, pair in [
            ("DDF00154", [SINGLE_CENTRE, MULTICENTRE]),
            ("DDF00257", [SINGLE_COUNTRY, MULTIPLE_COUNTRIES]),
        ]
        for design in ("SDI", "SDO")
        for codes, findings in [(pair, 1), (pair[:1], 0)]
    ),
    # Terminology
    ("DDF00209", put("Device", sourcing=code("T", "C1")), 1),
    *(
        (rule, put(design, **{attribute: value}), 1)
        for rule, attribute, value in [
            ("DDF00218", "characteristics", [code("T", "C1")]),
            ("DDF00230", "studyType", code("T", "C1")),
        ]
        for design in ("SDI", "SDO")
    ),
    # Products and sites
    ("DDF00184", put("Substance", referenceSubstance=substance("Substance")), 1),
    (
        "DDF00184",
        put("Reference", referenceSubstance=substance("Reference")),
        1,
    ),
    ("DDF00253", put("Reference", referenceSubstance=substance("Third")), 1),
    ("DDF00195", put("Enrollment", forStudySiteId="Unknown"), 1),
    ("DDF00195", put("Enrollment", forStudySiteId=None), 1),
    ("DDF00195", put("Enrollment", forStudyCohortId="SDI_Cohort"), 1),
    (
        "DDF00195",
        put("Enrollment", forStudySiteId=None, forStudyCohortId="SDI_Cohort"),
        0,
    ),
    (
        "DDF00195",
        put("Enrollment", forStudySiteId=None, forStudyCohortId="Unknown"),
        1,
    ),
    ("DDF00211", put("ProductRole", appliesToIds=[]), 1),
    ("DDF00211", put("ProductRole", appliesToIds=["Unknown"]), 1),
    ("DDF00211", put("ProductRole", appliesToIds=["Device", "Unknown"]), 0),
    # <usdm:ref> tags
    *(
        (rule, change(value), findings)
        for rule, change in [("DDF00137", reference), ("DDF00162", text)]
        for value, findings in [
            ('<usdm:ref klass="Activity" id="SDI_Activity_1" attribute="name"/>', 0),
            ('<usdm:ref id="a-b.c" attribute="name" klass="X"></usdm:ref>', 0),
            ('<usdm:ref klass="Activity" id="SDI_Activity_1"/>', 1),
            ('<usdm:ref klass="A1" id="SDI_Activity_1" attribute="name"/>', 1),
            ('<usdm:ref klass="X" id="Y" attribute="name">text', 1),
            ('<usdm:ref klass="X"', 1),
        ]
    ),
    ("DDF00137", reference('Dose <usdm:ref klass="X" id="Y" attribute="name"/>'), 1),
    ("DDF00162", text('Dose <usdm:ref klass="X" id="Y" attribute="name"/>'), 0),
    *(
        (rule, change(value), findings)
        for rule, change in [("DDF00124", reference), ("DDF00244", text)]
        for value, findings in [
            ('<usdm:ref klass="Activity" id="SDI_Activity_1" attribute="name"/>', 0),
            ('<usdm:ref klass="Encounter" id="SDI_Activity_1" attribute="name"/>', 1),
            ('<usdm:ref klass="Activity" id="SDI_Activity_1" attribute="size"/>', 1),
            ('<usdm:ref klass="Activity" id="Unknown" attribute="name"/>', 1),
            ('<usdm:ref klass="Activity" id="SDI_Activity_1"/>', 1),
        ]
    ),
]


@pytest.fixture(scope="module")
def ct():
    library = Library(str(Path(usdm4.__file__).parent))
    library.load()
    return library


def test_product_and_device_sourcing_have_their_own_codelists(ct):
    device = ct.klass_and_attribute("MedicalDevice", "sourcing")
    product = ct.klass_and_attribute("AdministrableProduct", "sourcing")
    assert (device["conceptId"], product["conceptId"]) == ("C215482", "C215483")


def findings(rule_id: str, file: dict, folder, ct) -> int:
    module = importlib.import_module(f"usdm4.rules.library.rule_{rule_id.lower()}")
    rule = getattr(module, f"Rule{rule_id}")()
    passed = rule.validate({"data": data_store(file, folder), "ct": ct})
    count = rule.errors().count()
    assert rule._rule == rule_id
    assert passed is (count == 0)
    return count


@pytest.mark.parametrize("rule_id", sorted({rule_id for rule_id, _, _ in CASES}))
def test_unchanged_study_passes(rule_id, tmp_path, ct):
    assert findings(rule_id, study(), tmp_path, ct) == 0


@pytest.mark.parametrize("rule_id, change, expected", CASES)
def test_changed_study(rule_id, change, expected, tmp_path, ct):
    file = study()
    change(file)
    assert findings(rule_id, file, tmp_path, ct) == expected
