"""Rules run on a study read through the real DataStore (see study_file.py).

One row per behaviour: the rule, the change made to a study that passes it,
and how many findings are expected. The expected results are those of the
matching CDISC CORE rule unless the rule's source says otherwise.
"""

import importlib
from pathlib import Path

import pytest
from simple_error_log.errors import Errors

import usdm4
from tests.usdm4.rules.study_file import (
    AFTER,
    APPROVAL_DATE,
    COUNTRY,
    DAY,
    FEMALE,
    INTERVENTIONAL,
    MILLIGRAM,
    NOT_APPLICABLE,
    OBSERVATIONAL,
    SECONDARY_OBJECTIVE,
    SINGLE_CENTRE,
    YEAR,
    alias,
    as_json,
    code,
    data_store,
    date,
    find,
    make,
    quantity,
    scope,
    span,
    study,
    template,
)
from usdm4.ct.cdisc.library import Library

MULTICENTRE = "C217005"
SINGLE_COUNTRY = "C217006"
OFFICIAL_TITLE = "C207616"
OPEN_LABEL = "C49659"
DOUBLE_BLIND = "C15228"
MULTIPLE_COUNTRIES = "C217007"
OTHER = "C17649"
IDENTIFIERS = ("Identifier", "Identifier_2")


def put(id: str, /, **fields):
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


def both(*changes):
    """A change made of several changes."""

    def change(file: dict) -> None:
        for each in changes:
            each(file)

    return change


def substance(id: str, reference=None):
    return make("Substance", id, referenceSubstance=reference)


def reference(value: str):
    return put("Parameter", reference=value)


def text(value: str):
    return put("Text", text=value)


OLD_OBJECTIVE = {"decode": "Study Primary Objective"}
OLD_SETTING = {"code": "C51282"}
EMBEDDED_PRODUCT = make(
    "AdministrableProduct",
    "Embedded",
    administrableDoseForm=alias("Form", "C42998"),
    productDesignation=code("Designation", "C202579"),
    sourcing=code("Sourcing", "C215659"),
)
COHORT = make("StudyCohort", "New", includesHealthySubjects=False)

# A code for each rule that compares an attribute with its codelist
CODES = [
    ("DDF00051", "SDI_Timing_Type"),
    ("DDF00104", "SDI_Timing_ToFrom"),
    ("DDF00110", "SDI_Criterion_1_Category"),
    ("DDF00112", "SDI_Intervention_Role"),
    ("DDF00128", "SDI_Intervention_Type"),
    ("DDF00136", "SDI_Contact"),
    ("DDF00141", "SDI_Female"),
    ("DDF00142", "Date_1_Type"),
    ("DDF00143", "Reason_Code"),
    ("DDF00144", "Date_1_Scope_Type"),
    ("DDF00146", "Title_1_Type"),
    ("DDF00147", "SDI_Objective_1_Level"),
    ("DDF00148", "SDI_Endpoint_1_Level"),
    ("DDF00149", "SDI_Arm_Origin"),
    ("DDF00150", "SDI_Encounter_1_Type"),
    ("DDF00157", "SDI_Setting"),
    ("DDF00166", "Document_Type"),
    ("DDF00169", "Document_Status"),
    ("DDF00175", "SDI_Intervention_Frequency_Code"),
    ("DDF00176", "SDI_Intervention_Route_Code"),
    ("DDF00179", "Product_Form_Code"),
    ("DDF00180", "Property_Type"),
    ("DDF00183", "ReferenceIdentifier_Type"),
    ("DDF00199", "Impact_Type"),
    ("DDF00200", "Organization_Type"),
    ("DDF00207", "DeviceIdentifier_Type"),
    ("DDF00208", "Product_Sourcing"),
    ("DDF00209", "Device_Sourcing"),
    ("DDF00210", "Product_Designation"),
    ("DDF00214", "SDI_Intent"),
    ("DDF00215", "SDI_SubType"),
    ("DDF00216", "SDI_Model"),
    ("DDF00217", "SDI_Blinding_Code"),
    ("DDF00218", "SDI_Characteristic"),
    ("DDF00223", "SDO_Model"),
    ("DDF00224", "SDO_Perspective"),
    ("DDF00225", "SDO_Sampling"),
    ("DDF00226", "SDO_SubType"),
    ("DDF00229", "SDI_Phase_Code"),
    ("DDF00230", "SDI_StudyType"),
    ("DDF00233", "SDI_Age_Min_Unit_Code"),
    ("DDF00237", "SDI_Age_Max_Unit_Code"),
    ("DDF00259", "Role_Code"),
]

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
    ("DDF00100", put("Title_2", type=code("T", OFFICIAL_TITLE)), 1),
    ("DDF00167", put("Version", documentVersionIds=["DocumentVersion"] * 2), 1),
    ("DDF00197", put("SDI", documentVersionIds=["DocumentVersion"] * 2), 1),
    ("DDF00197", put("SDO", documentVersionIds=["DocumentVersion"] * 2), 1),
    ("DDF00171", put("Abbr_2", expandedText="ADVERSE"), 2),
    ("DDF00171", put("Abbr_2", expandedText=""), 0),
    *(
        (rule, add(id, attribute, code("New", value, **fields)), findings)
        for rule, id, attribute, value in [
            ("DDF00032", "Version", "businessTherapeuticAreas", "C1"),
            ("DDF00054", "SDI_Encounter_1", "contactModes", "C175574"),
            ("DDF00058", "SDI_Indication", "codes", "C1"),
            ("DDF00059", "SDI_Intervention", "codes", "C1"),
            ("DDF00156", "SDI_Encounter_1", "environmentalSettings", "C211570"),
            ("DDF00221", "SDI", "therapeuticAreas", "C1"),
        ]
        for fields, findings in [
            ({}, 1),
            ({"codeSystem": "http://snomed.info/sct"}, 0),
            ({"codeSystemVersion": "2024-09-27"}, 0),
        ]
    ),
    *(
        (rule, add(id, attribute, code("New", value, codeSystem="Other")), findings)
        for rule, id, attribute, repeated in [
            ("DDF00219", "SDI", "characteristics", SINGLE_CENTRE),
            ("DDF00220", "SDI", "subTypes", "C49666"),
            ("DDF00220", "SDO", "subTypes", "C215653"),
            ("DDF00222", "SDI", "intentTypes", "C49656"),
        ]
        for value, findings in [(repeated, 1), ("C1", 0)]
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
            ([date("New", APPROVAL_DATE, scope("S"))], 2),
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
    *(
        (rule, put(id, **fields), findings)
        for rule, id in CODES
        for fields, findings in [
            ({"code": "C99999"}, 1),
            ({"decode": "Wrong name"}, 1),
            ({"code": "C99999", "decode": "Wrong name"}, 1),
            ({"codeSystem": "http://other.org"}, 1),
            ({"codeSystemVersion": "2000-01-01"}, 1),
            ({"codeSystemVersion": "2026-03-27"}, 0),
        ]
    ),
    # A name may be the preferred term or the submission value, in any case, and
    # must be a name of the code. A replaced code or name is right in an earlier
    # release.
    *(
        (rule, put(id, **fields), findings)
        for rule, id, fields, findings in [
            ("DDF00200", "Organization_Type", {"decode": "drug company"}, 0),
            ("DDF00200", "Organization_Type", {"decode": "Pharmaceutical Company"}, 0),
            ("DDF00200", "Organization_Type", {"decode": "Study Registry"}, 1),
            ("DDF00147", "SDI_Objective_1_Level", OLD_OBJECTIVE, 1),
            (
                "DDF00147",
                "SDI_Objective_1_Level",
                OLD_OBJECTIVE | {"codeSystemVersion": "2026-03-27"},
                0,
            ),
            ("DDF00157", "SDI_Setting", OLD_SETTING, 1),
            (
                "DDF00157",
                "SDI_Setting",
                OLD_SETTING | {"codeSystemVersion": "2024-09-27"},
                0,
            ),
        ]
    ),
    ("DDF00141", put("SDI_Cohort", plannedSex=[code("T", "C1")]), 1),
    ("DDF00175", put("SDI_Intervention_Frequency", standardCode=None), 0),
    ("DDF00229", drop("SDI", "studyPhase"), 0),
    ("DDF00229", put("SDO_Phase_Code", code="C1"), 1),
    ("DDF00237", put("SDI_Cohort", plannedAge=quantity("Q", 18, DAY)), 0),
    ("DDF00237", put("SDI_Cohort", plannedAge=quantity("Q", 18, MILLIGRAM)), 1),
    ("DDF00035", put("SDI_Encounter_1_Type", decode="Other"), 4),
    ("DDF00035", put("SDI_Encounter_1_Type", decode="Other", codeSystem="Other"), 0),
    ("DDF00035", put("SDI_Encounter_1_Type", code="C2"), 4),
    ("DDF00063", add("SDI_Phase", "standardCodeAliases", code("A", "C15601")), 1),
    ("DDF00063", add("SDI_Phase", "standardCodeAliases", code("A", "C1")), 0),
    *(
        (
            "DDF00063",
            add("SDI_Phase", "standardCodeAliases", code("A", "C15601", **other)),
            0,
        )
        for other in ({"codeSystem": "Other"}, {"codeSystemVersion": "2026-03-27"})
    ),
    (
        "DDF00063",
        add("SDI_Phase", "standardCodeAliases", code("A", decode="PHASE II TRIAL")),
        1,
    ),
    ("DDF00073", put("SDI_Encounter_1_Type", codeSystemVersion="2026-03-27"), 2),
    ("DDF00073", put("Document_Type", codeSystemVersion="2026-03-27"), 2),
    ("DDF00073", put("Document_Type", codeSystem="Other", codeSystemVersion="1"), 0),
    ("DDF00073", put("Document_Type", codeSystemVersion=""), 0),
    ("DDF00155", put("SDI_Encounter_1_Type", codeSystemVersion="2026-01-01"), 1),
    ("DDF00155", put("SDI_Encounter_1_Type", codeSystemVersion=None), 1),
    ("DDF00155", put("SDI_Encounter_1_Type", codeSystemVersion="2019-12-20"), 0),
    ("DDF00155", put("Area", codeSystem="Other", codeSystemVersion="1"), 0),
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
    # The file and its ids
    ("D4K00001", lambda file: file.update(usdmVersion="3.0.0"), 1),
    ("DDF00010", put("SDI_Epoch_2", name="SDI_Epoch_1"), 2),
    ("DDF00010", put("SDO_Arm", name="SDI_Arm"), 2),
    ("DDF00010", put("SDI_Epoch_2", name="SDI_Arm"), 0),
    ("DDF00083", put("Abbr_2", id="Abbr_1"), 2),
    # An id used in both designs belongs to each of them
    ("DDF00047", put("SDO_Element", id="SDI_Element"), 0),
    (
        "DDF00254",
        both(
            put("SDI_Activity_1", childIds=["SDI_Activity_2"]),
            put("SDO_Activity_2", id="SDI_Activity_2"),
        ),
        0,
    ),
    (
        "DDF00069",
        both(
            put("SDO_Cell_1", armId="SDI_Arm", epochId="SDI_Epoch_1"),
            put("SDO", id="SDI"),
        ),
        0,
    ),
    ("DDF00260", put("Abbr_1", id="Abbr 1"), 1),
    ("DDF00081", put("SDI_Arm", instanceType="StudyEpoch"), 1),
    ("DDF00082", put("SDI", rationale=1), 1),
    ("DDF00082", put("SDI", rationale=None), 1),
    ("DDF00082", put("SDI", arms=None), 1),
    ("DDF00082", put("SDI_Population", plannedAge=None), 0),
    ("DDF00125", drop("SDI", "rationale"), 1),
    ("DDF00125", drop("SDI_Age", "maxValue"), 1),
    ("DDF00125", drop("SDI_Population", "plannedAge"), 0),
    ("DDF00125", lambda file: find(file, "SDI").update(extra=1), 1),
    ("DDF00126", put("SDI", name=""), 1),
    ("DDF00126", put("SDI", epochs=[]), 1),
    ("DDF00126", add("SDI_Population", "plannedSex", code("New")), 1),
    # Timings, windows and durations
    ("DDF00006", put("SDI_Timing", windowLower=None), 1),
    (
        "DDF00006",
        put("SDI_Timing", windowLabel=None, windowLower=None, windowUpper=None),
        0,
    ),
    ("DDF00007", put("SDI_Anchor", relativeToScheduledInstanceId="SDI_Visit_2"), 1),
    ("DDF00007", put("SDI_Anchor", relativeToScheduledInstanceId="SDI_Visit_1"), 0),
    ("DDF00025", put("SDI_Anchor", windowUpper="P1D"), 1),
    ("DDF00046", put("SDI_Timing", relativeToScheduledInstanceId="SDO_Visit_1"), 1),
    ("DDF00046", put("SDI_Timing", relativeToScheduledInstanceId="Unknown"), 0),
    *(
        (rule, put("SDI_Timing", **{attribute: value}), findings)
        for rule, attribute in [
            ("DDF00060", "value"),
            ("DDF00061", "windowLower"),
            ("DDF00062", "windowUpper"),
        ]
        for value, findings in [
            ("P1Y2M3DT4H", 0),
            ("P2W", 0),
            ("P1,5D", 0),
            ("-P1D", 1),
            ("P1W2D", 1),
            ("P1.5Y2M", 1),
            ("PT", 1),
            ("1 day", 1),
        ]
    ),
    ("DDF00033", put("SDI_Duration", text=None, quantity=None), 1),
    ("DDF00033", put("SDI_Duration", quantity=None), 0),
    ("DDF00034", put("SDI_Duration", durationWillVary=True), 1),
    ("DDF00034", put("SDI_Duration", reasonDurationWillVary="Reason"), 1),
    ("DDF00034", put("SDI_Duration", durationWillVary=None), 1),
    (
        "DDF00034",
        put("SDI_Duration", durationWillVary=True, reasonDurationWillVary="Reason"),
        0,
    ),
    ("DDF00039", put("SDI_Duration", quantity=None), 1),
    ("DDF00039", put("SDI_Duration", durationWillVary=True), 1),
    ("DDF00039", put("SDI_Duration", durationWillVary=True, quantity=None), 0),
    ("DDF00153", put("SDI_Timeline", plannedDuration=None), 1),
    ("DDF00153", put("SDI_Timeline", plannedDuration=None, mainTimeline=False), 0),
    # The timeline
    ("DDF00008", put("SDI_Visit_2", timelineExitId=None), 1),
    ("DDF00008", put("SDI_Visit_1", timelineExitId="SDI_Exit"), 1),
    ("DDF00012", put("SDI_Timeline", mainTimeline=False), 1),
    ("DDF00019", put("SDI_Visit_1", defaultConditionId="SDI_Visit_1"), 1),
    ("DDF00026", put("SDI_Visit_1", timelineId="SDI_Timeline"), 1),
    ("DDF00044", put("SDI_Assignment", conditionTargetId="SDI_Decision"), 1),
    ("DDF00080", put("SDI_Visit_1", epochId=None), 1),
    (
        "DDF00080",
        both(put("SDI_Visit_1", epochId=None), put("SDI_Timeline", mainTimeline=False)),
        0,
    ),
    ("DDF00099", put("SDI_Visit_1", epochId=None), 1),
    ("DDF00087", put("SDI_Encounter_1", nextId=None), 1),
    ("DDF00088", put("SDI_Epoch_1", nextId=None), 1),
    *(
        (rule, change, findings)
        for rule, item, reference_id in [
            ("DDF00087", "SDI_Encounter", "encounterId"),
            ("DDF00088", "SDI_Epoch", "epochId"),
        ]
        for change, findings in [
            # The chain runs against the timeline
            (
                both(
                    put(f"{item}_1", previousId=f"{item}_2", nextId=None),
                    put(f"{item}_2", previousId=None, nextId=f"{item}_1"),
                ),
                1,
            ),
            # Two heads, no head, a cycle, and an end that is not in the file
            (put(f"{item}_2", previousId=None), 1),
            (put(f"{item}_1", previousId=f"{item}_2"), 0),
            (put(f"{item}_2", nextId=f"{item}_1"), 1),
            (put(f"{item}_2", nextId="Unknown"), 0),
            # One that the main timeline does not meet, or meets twice
            (put("SDI_Visit_2", **{reference_id: None}), 0),
            (put("SDI_Visit_2", **{reference_id: f"{item}_1"}), 0),
            # A cycle in the timeline
            (put("SDI_Visit_2", defaultConditionId="SDI_Visit_1"), 1),
            # A loop that the decision leaves by its condition, or cannot leave
            (put("SDI_Decision", defaultConditionId="SDI_Visit_1"), 0),
            (
                both(
                    put("SDI_Decision", defaultConditionId="SDI_Visit_1"),
                    put("SDI_Assignment", conditionTargetId="SDI_Visit_1"),
                    put("SDI_Visit_2", **{reference_id: "Unknown"}),
                ),
                0,
            ),
            # Only the main timeline counts
            (
                both(
                    put(f"{item}_1", nextId=None),
                    put("SDI_Timeline", mainTimeline=False),
                ),
                0,
            ),
        ]
    ),
    # Previous, next and child instances
    ("DDF00018", put("Content_1", childIds=["Content_1"]), 1),
    ("DDF00021", put("SDI_Epoch_2", previousId="SDI_Epoch_2"), 1),
    ("DDF00022", put("SDI_Epoch_1", nextId="SDI_Epoch_1"), 1),
    ("DDF00023", put("SDI_Epoch_1", nextId=None), 1),
    ("DDF00023", put("SDI_Criterion_1", nextId="SDI_Criterion_2"), 1),
    ("DDF00027", put("SDI_Epoch_2", nextId="SDI_Epoch_2"), 2),
    ("DDF00160", put("SDI_Activity_1", childIds=["Unknown"]), 1),
    (
        "DDF00160",
        put(
            "SDI_Activity_1",
            childIds=["SDI_Activity_2"],
            timelineId=None,
            definedProcedures=[],
        ),
        0,
    ),
    ("DDF00161", put("SDI_Activity_1", childIds=["Unknown"]), 2),
    ("DDF00161", put("SDI_Activity_1", childIds=["SDI_Activity_2"]), 0),
    # A child that does not follow its parent, and one that is its own descendant
    (
        "DDF00161",
        both(
            put("SDI_Activity_1", childIds=["SDI_Activity_2"]),
            put("SDI_Activity_2", previousId=None),
        ),
        1,
    ),
    (
        "DDF00161",
        both(
            put("SDI_Activity_1", childIds=["SDI_Activity_2"]),
            put("SDI_Activity_2", childIds=["SDI_Activity_1"]),
        ),
        2,
    ),
    # A child of two parents may follow a descendant of either
    (
        "DDF00161",
        both(
            put("SDI_Activity_1", childIds=["SDI_Activity_2"]),
            add(
                "SDI",
                "activities",
                make(
                    "Activity",
                    "SDI_Activity_3",
                    childIds=["SDI_Activity_2"],
                    nextId="SDI_Activity_2",
                ),
            ),
        ),
        0,
    ),
    ("DDF00254", put("SDI_Activity_1", childIds=["SDO_Activity_2"]), 1),
    # Arms, epochs, elements and cells
    ("DDF00040", add("SDI", "elements", make("StudyElement", "New")), 1),
    ("DDF00047", put("SDI_Cell_1", elementIds=["SDO_Element"]), 1),
    ("DDF00047", put("SDI_Cell_1", elementIds=["Unknown"]), 0),
    ("DDF00069", put("SDI_Cell_2", epochId="SDI_Epoch_1"), 1),
    ("DDF00243", put("SDI_Cell_2", epochId="SDI_Epoch_1"), 1),
    ("DDF00243", put("SDI", studyCells=[]), 1),
    # Activities, conditions and biomedical concepts
    ("DDF00013", put("Concept_1_Property", isEnabled=False), 1),
    ("DDF00014", put("Category_2", memberIds=[]), 1),
    ("DDF00075", put("SDI_Activity_1", definedProcedures=[]), 1),
    (
        "DDF00075",
        put("SDI_Activity_1", definedProcedures=[], childIds=["SDI_Activity_2"]),
        0,
    ),
    ("DDF00091", put("Condition", appliesToIds=["Unknown"]), 1),
    ("DDF00091", put("Condition", appliesToIds=[""]), 1),
    ("DDF00114", put("Condition", contextIds=["Unknown"]), 1),
    ("DDF00236", put("Concept_1", synonyms=["CONCEPT 1"]), 1),
    ("DDF00236", put("Concept_1", label=None), 0),
    ("DDF00246", put("Parameter", tag="other"), 13),
    ("DDF00246", put("SDI_Endpoint_1", dictionaryId=None), 1),
    ("DDF00246", put("SDI_Endpoint_1", dictionaryId="Unknown"), 1),
    ("DDF00246", put("SDI_Endpoint_1", text="Text", dictionaryId=None), 0),
    ("DDF00247", put("SDI_Endpoint_1", text="A & B"), 1),
    ("DDF00247", put("SDI_Endpoint_1", text=" "), 0),
    # Objectives, population and eligibility criteria
    ("DDF00041", put("SDI_Objective_1", endpoints=[]), 1),
    ("DDF00084", put("SDI_Objective_1_Level", code=SECONDARY_OBJECTIVE), 1),
    ("DDF00096", put("SDI_Objective_1_Level", code=SECONDARY_OBJECTIVE), 1),
    ("DDF00042", put("SDI_Age", isApproximate=True), 1),
    # On the population, on all cohorts, or on neither, which is a finding only
    # for an attribute that is required. A second cohort is without it.
    *(
        (rule, change, findings)
        for rule, attribute, value, on_neither in [
            ("DDF00097", "plannedAge", span("Q", 18, 65, YEAR), 1),
            ("DDF00098", "plannedSex", [code("Q", FEMALE)], 1),
            ("DDF00132", "plannedCompletionNumber", quantity("Q"), 0),
            ("DDF00133", "plannedEnrollmentNumber", quantity("Q"), 0),
        ]
        for change, findings in [
            (put("SDI_Population", **{attribute: None}), on_neither),
            (put("SDI_Cohort", **{attribute: value}), 1),
            (
                both(
                    put("SDI_Population", **{attribute: None}),
                    put("SDI_Cohort", **{attribute: value}),
                ),
                0,
            ),
            (
                both(
                    put("SDI_Population", **{attribute: None}),
                    put("SDI_Cohort", **{attribute: value}),
                    add("SDI_Population", "cohorts", COHORT),
                ),
                1,
            ),
        ]
    ),
    ("DDF00188", put("SDI_Population", plannedSex=[code("A", FEMALE)] * 2), 1),
    ("DDF00188", put("SDI_Population", plannedSex=[code("A", FEMALE)]), 0),
    ("DDF00188", put("SDI_Population", plannedSex=[code("A", YEAR)]), 1),
    ("DDF00234", put("SDI_Enrollment", unit=alias("U", YEAR)), 1),
    ("DDF00235", put("SDI_Completion_Min", unit=alias("U", YEAR)), 1),
    ("DDF00235", put("SDI_Population", plannedCompletionNumber=None), 0),
    ("DDF00241", put("SDI_Age_Max", value=1), 1),
    ("DDF00241", put("SDI_Age_Max", value=1, unit=alias("U", DAY)), 0),
    ("DDF00241", put("SDI_Age_Max", value=1, unit=None), 0),
    ("DDF00241", put("SDI_Completion_Max", value=80), 1),
    *(
        (rule, add("SDI_Population", "criterionIds", "SDI_Criterion_2"), 1)
        for rule in ("DDF00159", "DDF00250")
    ),
    ("DDF00248", put("SDI_Criterion_2", criterionItemId="Item_1"), 1),
    (
        "DDF00248",
        both(*(put(f"SDI_Criterion_{n}", criterionItemId=None) for n in (1, 2))),
        0,
    ),
    (
        "DDF00249",
        add(
            "Version",
            "eligibilityCriterionItems",
            template("EligibilityCriterionItem", "New"),
        ),
        1,
    ),
    ("DDF00231", put("SDI_Retention", includesDNA=None), 1),
    ("DDF00231", put("SDI_Retention", includesDNA=None, isRetained=False), 0),
    # Study design
    ("DDF00213", put("SDI_Model", code="C82639"), 1),
    (
        "DDF00213",
        put(
            "SDI",
            model=code("M", "C82639"),
            studyInterventionIds=["SDI_Intervention", "SDO_Intervention"],
        ),
        0,
    ),
    ("DDF00232", put("SDO", studyPhase=alias("P", "C15601")), 1),
    ("DDF00232", put("SDO", studyPhase=None), 0),
    ("DDF00232", put("SDI", studyType=code("T", OBSERVATIONAL)), 1),
    ("DDF00258", add("SDI", "characteristics", code("A", "C46079")), 0),
    (
        "DDF00258",
        add("SDI", "characteristics", code("A", "C46079"), code("B", "C25689")),
        1,
    ),
    # Roles and masking
    ("DDF00172", put("Version", roles=[]), 1),
    ("DDF00201", put("Version", roles=[]), 1),
    ("DDF00202", put("SponsorRole", organizationIds=[]), 1),
    ("DDF00203", put("SponsorRole", appliesToIds=["SDI"]), 1),
    ("DDF00189", put("Role", appliesToIds=[]), 1),
    ("DDF00189", put("Role", appliesToIds=["SDI", "SDO"]), 0),
    ("DDF00189", put("Role", appliesToIds=["Version", "SDI"]), 1),
    ("DDF00190", put("Role", organizationIds=["Organization"]), 1),
    ("DDF00191", put("SDI_Blinding_Code", code=OPEN_LABEL), 1),
    (
        "DDF00191",
        both(
            put("SDI_Blinding_Code", code=OPEN_LABEL),
            put("Role", appliesToIds=["SDO"]),
        ),
        0,
    ),
    ("DDF00192", put("SDI_Blinding_Code", code=DOUBLE_BLIND), 1),
    (
        "DDF00192",
        both(
            put("SDI_Blinding_Code", code=DOUBLE_BLIND),
            put(
                "SponsorRole",
                masking=make("Masking", "M", text="Masked", isMasked=True),
                appliesToIds=["SDI"],
            ),
        ),
        0,
    ),
    ("DDF00193", put("Masking", isMasked=False), 1),
    ("DDF00193", put("Role", appliesToIds=["SDO"]), 1),
    ("DDF00193", put("Role", appliesToIds=["SDI"]), 0),
    # Identifiers, organizations and titles
    ("DDF00115", put("Title_1", type=code("T", "C207615")), 1),
    ("DDF00115", put("Title_1_Type", code="C1"), 0),
    ("DDF00115", put("Version", titles=[]), 1),
    ("DDF00170", put("Abbr_2", abbreviatedText="AE"), 1),
    *(
        (rule, put("Identifier_2", text="ABC-1", scopeId="Organization"), 2)
        for rule in ("DDF00173", "DDF00174")
    ),
    ("DDF00173", put("Identifier_2", text="ABC-1"), 0),
    *(
        (
            rule,
            both(*(put(id, text="A", scopeId=None) for id in IDENTIFIERS)),
            0,
        )
        for rule in ("DDF00173", "DDF00174")
    ),
    ("DDF00194", put("Address", city=None), 1),
    ("DDF00194", put("Address", city="", lines=[]), 1),
    ("DDF00194", put("Address", city=None, lines=["Main Street"]), 0),
    ("DDF00194", put("Address", city=None, country=code("A")), 0),
    # Dates and geographic scopes
    ("DDF00094", add("Version", "dateValues", date("D", APPROVAL_DATE)), 1),
    ("DDF00094", add("Date_1", "geographicScopes", scope("S", COUNTRY, "FRA")), 1),
    ("DDF00151", add("Date_1", "geographicScopes", scope("S", COUNTRY, "FRA")), 1),
    ("DDF00182", add("DocumentVersion", "dateValues", date("D", APPROVAL_DATE)), 2),
    (
        "DDF00182",
        both(
            add("DocumentVersion", "dateValues", date("D", APPROVAL_DATE)),
            put("D", type=None),
        ),
        0,
    ),
    ("DDF00261", put("Date_1_Scope", code=alias("A", "FRA")), 1),
    ("DDF00261", put("Date_1_Scope_Type", code=COUNTRY), 1),
    # The document and its amendments
    ("DDF00163", put("Content_1", contentItemId=None), 1),
    ("DDF00164", put("Content_1", sectionNumber=None), 1),
    ("DDF00164", put("Content_1", displaySectionNumber=False), 1),
    ("DDF00164", put("Content_1", displaySectionNumber=False, sectionNumber=None), 0),
    ("DDF00165", put("Content_1", sectionTitle=None), 1),
    ("DDF00165", put("Content_1", displaySectionTitle=False), 1),
    ("DDF00165", put("Content_1", displaySectionTitle=False, sectionTitle=None), 0),
    ("DDF00187", text("<p>Text"), 1),
    ("DDF00187", text("<ul><p>A</p></ul>" * 4), 1),  # Four errors, one finding
    (
        "DDF00198",
        add(
            "Document",
            "versions",
            make(
                "StudyDefinitionDocumentVersion",
                "New",
                version="1",
                status=code("S", "C25508"),
            ),
        ),
        1,
    ),
    ("DDF00196", put("Section_2", sectionNumber="1"), 2),
    ("DDF00196", put("Section_2", sectionNumber=""), 0),
    ("DDF00196", put("Section_2", sectionTitle="Section 1"), 2),
    ("DDF00196", put("Section_2", sectionTitle=""), 0),
    ("DDF00017", put("Enrollment_Quantity", unit=alias("U", YEAR)), 1),
    ("DDF00020", put("Reason", otherReason="Other"), 1),
    ("DDF00020", put("Reason_Code", code=OTHER), 1),
    ("DDF00255", put("Reason_Code", code=NOT_APPLICABLE), 1),
    ("DDF00256", put("Reason_2_Code", code="C207600"), 1),
    ("DDF00255", put("Amendment", primaryReason=None), 0),
    ("DDF00256", put("Amendment", primaryReason=None), 0),
    # Products and administrations
    ("DDF00177", put("SDI_Intervention_Administration", dose=None), 1),
    ("DDF00177", put("SDI_Intervention_Administration", route=None), 1),
    ("DDF00178", put("SDI_Intervention_Administration", frequency=None), 1),
    ("DDF00185", put("SDI_Intervention_Administration", dose=None), 1),
    ("DDF00186", put("Strength_Denominator", unit=None), 1),
    ("DDF00186", put("Strength", denominator=None), 0),
    ("DDF00238", put("Strength_Numerator", unit=None), 1),
    ("DDF00238", put("Strength", numerator=span("N", 1, 2)), 0),
    ("DDF00238", put("Strength", numerator=None), 0),
    ("DDF00239", put("Strength", numerator=None), 0),
    ("DDF00239", put("Strength", numerator=span("N", 1, 2)), 2),
    ("DDF00239", put("Strength", numerator=span("N", 1, 2, MILLIGRAM)), 0),
    ("DDF00205", put("Device", embeddedProductId="Product"), 2),
    (
        "DDF00205",
        put("SDI_Intervention_Administration", administrableProductId=None),
        0,
    ),
    ("DDF00205", put("SDI_Intervention_Administration", medicalDeviceId="Unknown"), 0),
    # An embedded product is enough for a dose
    (
        "DDF00185",
        both(
            put("Device", embeddedProductId="Product"),
            put("SDI_Intervention_Administration", administrableProductId=None),
        ),
        0,
    ),
    ("DDF00206", put("Device", embeddedProductId="Product"), 0),
    (
        "DDF00206",
        both(
            add("Version", "administrableProducts", EMBEDDED_PRODUCT),
            put("Device", embeddedProductId="Embedded"),
            put("Embedded", sourcing=None),
        ),
        0,
    ),
    (
        "DDF00206",
        lambda file: [
            add("Version", "administrableProducts", EMBEDDED_PRODUCT)(file),
            put("Device", embeddedProductId="Embedded")(file),
        ],
        1,
    ),
    ("DDF00212", put("ProductRole", appliesToIds=["Unknown"]), 1),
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


def findings(rule_id: str, file: dict, folder, ct) -> list[dict]:
    module = importlib.import_module(f"usdm4.rules.library.rule_{rule_id.lower()}")
    rule = getattr(module, f"Rule{rule_id}")()
    passed = rule.validate({"data": data_store(file, folder), "ct": ct})
    found = rule.errors().to_dict(level=Errors.DEBUG)
    assert rule._rule == rule_id
    assert passed is (not found)
    return found


@pytest.mark.parametrize("rule_id", sorted({rule_id for rule_id, _, _ in CASES}))
def test_unchanged_study_passes(rule_id, tmp_path, ct):
    assert findings(rule_id, study(), tmp_path, ct) == []


@pytest.mark.parametrize("rule_id, change, expected", CASES)
def test_changed_study(rule_id, change, expected, tmp_path, ct):
    file = study()
    change(file)
    assert len(findings(rule_id, file, tmp_path, ct)) == expected


# A new term is a warning when the codelist is extensible, if all else is right
NEW_TERM = {"code": "C99999", "decode": "Wrong name"}
# The ICH M11 name of the study phase, a warning on the same condition
M11_PHASE = {"decode": "Phase 2"}


@pytest.mark.parametrize(
    "rule_id, id, fields, level",
    [
        ("DDF00200", "Organization_Type", NEW_TERM, "Warning"),
        ("DDF00233", "SDI_Age_Min_Unit_Code", NEW_TERM, "Warning"),
        ("DDF00200", "Organization_Type", NEW_TERM | {"codeSystem": "Other"}, "Error"),
        ("DDF00200", "Organization_Type", {"code": "C99999"}, "Error"),
        ("DDF00200", "Organization_Type", {"decode": "Wrong name"}, "Error"),
        ("DDF00237", "SDI_Age_Max_Unit_Code", NEW_TERM, "Error"),
        ("DDF00229", "SDI_Phase_Code", M11_PHASE, "Warning"),
        ("DDF00229", "SDI_Phase_Code", {"decode": "Phase 1"}, "Error"),
        ("DDF00229", "SDI_Phase_Code", M11_PHASE | {"codeSystem": "Other"}, "Error"),
        (
            "DDF00229",
            "SDI_Phase_Code",
            M11_PHASE | {"codeSystemVersion": "2000-01-01"},
            "Error",
        ),
    ],
)
def test_level_of_a_code_finding(rule_id, id, fields, level, tmp_path, ct):
    file = study()
    put(id, **fields)(file)
    found = findings(rule_id, file, tmp_path, ct)
    assert [finding["level"] for finding in found] == [level]


def test_only_the_first_three_xhtml_errors_are_in_the_finding(tmp_path, ct):
    file = study()
    text("<ul><p>A</p></ul>" * 5)(file)
    (finding,) = findings("DDF00187", file, tmp_path, ct)
    assert finding["message"].count("line 1: ") == 3
    assert finding["message"].endswith("; ... and 2 more")
