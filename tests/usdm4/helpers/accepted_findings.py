"""What the checks report on the saved studies, and why each finding is
accepted. Anything else they report is a fault."""

from typing import NamedTuple


class Accepted(NamedTuple):
    """``d4k`` is None for a rule that d4k passes and CORE does not."""

    d4k: str | None
    core: str
    reason: str


FULL_STUDY = (
    Accepted(
        "DDF00035",
        "CORE-000427",
        "The control type C49648 and the intervention role C753 are both named "
        "'Placebo' in the ICH M11 terminology.",
    ),
    Accepted(
        "DDF00101",
        "CORE-001065",
        "It wants a procedure that refers to an intervention. The input has no "
        "code for a procedure, so none is built.",
    ),
    Accepted(
        None,
        "CORE-000961",
        "CORE wants every encounter of the design on the main timeline, and the "
        "sampling timeline has its own. d4k's DDF00087 compares only those on the "
        "main timeline (docs/cre_issues.md, Policy).",
    ),
)

_POLICY = "docs/cre_issues.md, Policy"
_STRICTER = "docs/cre_issues.md, Defensibly d4k-stricter"
_OLD_CT = (
    f"CORE does not have the code list in the release the file states ({_STRICTER})."
)

# Rules for which d4k and CORE do not report the same number of findings on the
# files of ``test_samples.py`` -> why, and on which files: the number of the sample,
# or the made-up study.
ENGINE_DIFFERENCES: dict[str, tuple[str, set[str]]] = {
    "D4K00001": ("The check of the wrapper's version is not a CDISC rule.", {"7"}),
    "DDF00075": (
        (
            "CDISC's v4.0 rules have DDF00075. CORE has DDF00263 in its place, which "
            "a child activity or a timeline satisfies too."
        ),
        {"2", "3", "4", "5", "8"},
    ),
    "DDF00084": (
        "CORE finds nothing in a design with no objectives (docs/cre_issues.md, 7).",
        {"1"},
    ),
    "DDF00087": (f"The order of the encounters ({_POLICY}).", {"2", "3"}),
    "DDF00088": (f"The order of the epochs ({_POLICY}).", {"2", "3"}),
    "DDF00098": (f"One finding for a population ({_STRICTER}).", {"3"}),
    "DDF00125": (f"CORE leaves out two attributes ({_STRICTER}).", {"1"}),
    "DDF00142": (_OLD_CT, {"1"}),
    "DDF00143": (_OLD_CT, {"1"}),
    "DDF00144": (_OLD_CT, {"1"}),
    "DDF00146": (_OLD_CT, {"1"}),
    "DDF00161": (
        "CORE reports activities that have two parents (docs/cre_issues.md, 10).",
        {"3"},
    ),
    "DDF00164": (f"'0' as a section number ({_POLICY}).", {"2", "4", "5", "8"}),
    "DDF00165": (f"'0' as a section number ({_POLICY}).", {"2", "4", "5", "8"}),
    "DDF00166": (_OLD_CT, {"1", "8"}),
    "DDF00187": (f"Text with a namespace of its own ({_POLICY}).", {"2"}),
    "DDF00194": (
        "CORE reports an absent address as an empty one (docs/cre_issues.md, 9).",
        {"3", "7", "whole_model"},
    ),
    "DDF00199": (_OLD_CT, {"8"}),
    "DDF00218": (f"CORE wants the case of the code list ({_STRICTER}).", {"8"}),
    "DDF00263": ("CDISC's v4.0 rules do not have it; see DDF00075.", {"8"}),
}

_IG = "IG_Example_Source_CPT"
_TCBCPT = "TCBCPT_02"

# d4k rule -> why it is accepted, and on which saved studies. They hold only
# part of a study; the full study has its own list, above.
PART_STUDIES: dict[str, tuple[str, set[str]]] = {
    "DDF00012": ("The input has no schedule.", {_IG, "medical_devices"}),
    "DDF00039": (
        "The input does not say how long the administration lasts.",
        {_TCBCPT, "arms_and_cohorts", "medical_devices"},
    ),
    "DDF00041": (
        "The input has no endpoint.",
        {"arms_and_cohorts", "medical_devices", "minimum"},
    ),
    "DDF00075": (
        "The input names no biomedical concept for the activity.",
        {_TCBCPT, "minimum", "two_designs"},
    ),
    "DDF00084": (
        "The input has no objective.",
        {"arms_and_cohorts", "medical_devices", "minimum"},
    ),
    "DDF00097": (
        "The input has no age range.",
        {"medical_devices", "minimum", "two_designs"},
    ),
    "DDF00101": (
        "The input has no code for a procedure, so none is built.",
        {
            _IG,
            _TCBCPT,
            "arms_and_cohorts",
            "medical_devices",
            "minimum",
            "two_designs",
        },
    ),
    "DDF00126": (
        "The input has no arm, epoch, estimand treatment or amendment change.",
        {_IG, "arms_and_cohorts", "medical_devices", "minimum", "two_designs"},
    ),
    "DDF00153": (
        "The input has no planned duration.",
        {"arms_and_cohorts", "minimum", "two_designs"},
    ),
    "DDF00172": (
        "The input has no sponsor identifier.",
        {"arms_and_cohorts", "medical_devices", "minimum", "two_designs"},
    ),
    "DDF00174": (
        "The input does not name the organization of two of the identifiers.",
        {_IG},
    ),
    "DDF00177": (
        "The input has a dose or a route, not both.",
        {"arms_and_cohorts", "medical_devices"},
    ),
    "DDF00178": ("The input has a dose and no frequency.", {"medical_devices"}),
    "DDF00179": ("The input has no dose form.", {"medical_devices"}),
    "DDF00187": (
        "The input's section text has HTML that USDM does not allow.",
        {_IG, _TCBCPT},
    ),
    "DDF00200": ("The input does not name the identifier's organization.", {_IG}),
    "DDF00201": (
        "The input has no sponsor.",
        {"arms_and_cohorts", "medical_devices", "minimum", "two_designs"},
    ),
    "DDF00213": (
        "The input has fewer interventions than its model needs.",
        {_IG, _TCBCPT, "medical_devices", "minimum", "two_designs"},
    ),
    "DDF00243": ("The input gives cells for one epoch only.", {"arms_and_cohorts"}),
    "DDF00256": (
        "Both reasons are text that is not a CDISC term, so both are Other.",
        {_IG},
    ),
}

# Required text that has no real value: (attribute, value) -> why. An empty
# value is one the input does not have, unless this says otherwise.
PLACEHOLDERS: dict[tuple[str, str], str] = {
    ("BiomedicalConceptProperty.datatype", ""): "The CDISC library has none.",
    ("Code.decode", "Unknown"): "The term for a value the input does not have.",
    ("Endpoint.purpose", ""): "Not in the input.",
    ("InterventionalStudyDesign.rationale", "Not set"): "Sent as such.",
    ("Organization.identifier", "Not known"): "Sent as such.",
    ("Organization.identifier", "Unknown"): "An identifier of scope 'other'.",
    ("Organization.identifierScheme", "Not known"): "Sent as such.",
    ("Organization.identifierScheme", "Unknown"): "An identifier of scope 'other'.",
    ("Organization.name", "Unknown"): "An identifier of scope 'other'.",
    ("StudyAmendment.number", ""): "Not in the input.",
    ("StudyAmendment.summary", ""): "Not in the input, for a prior amendment.",
    ("StudyAmendmentImpact.text", ""): "Not in the input.",
    ("StudyArm.dataOriginDescription", ""): "Not in the input.",
    ("StudyDefinitionDocumentVersion.version", ""): "Not in the input.",
    ("StudyVersion.rationale", "Not set"): "Sent as such.",
    ("Timing.valueLabel", ""): "The column has no timing text.",
}

_CODE = "Held as a code, with the CDISC or ISO name."
_VALUE = "Held as a number and unit, an ISO 8601 value or a boolean."
_KEY = "Only links parts of the input."

# Input field -> why its text is not in the study.
NOT_HELD_AS_TEXT: dict[str, str] = {
    "amendments.changes[].section": "Held as a section number and title.",
    "amendments.enrollment.unit": "A count has no unit in USDM.",
    "amendments.prior_amendments[].changes[].section": "Held as a section number and "
    "title.",
    "document.document.version_date": _VALUE,
    "identification.identifiers[].scope.non_standard.description": "USDM has no "
    "description of an organization.",
    "identification.identifiers[].scope.non_standard.legalAddress.country": _CODE,
    "identification.identifiers[].scope.non_standard.type": _CODE,
    "identification.identifiers[].scope.standard": "Held as the organization.",
    "identification.roles.device_manufacturer.address.country": _CODE,
    "soa[].activities[].cells[].column": _KEY,
    "soa[].activities[].cells[].text": "Held as the activity on the instance.",
    "soa[].columns[].id": _KEY,
    "soa[].columns[].timing.end": _VALUE,
    "soa[].columns[].timing.from": _KEY,
    "soa[].columns[].timing.value": _VALUE,
    "soa[].id": _KEY,
    "study.original_protocol": _VALUE,
    "study_design.arms[].type": _CODE,
    "study_design.interventions[].administrations[].dose": _VALUE,
    "study_design.interventions[].administrations[].duration.quantity": _VALUE,
    "study_design.interventions[].administrations[].frequency": _CODE,
    "study_design.interventions[].role": _CODE,
    "study_design.participation_duration.quantity": _VALUE,
    "study_design.products[].product_designation": _CODE,
    "study_design.site_distribution": _CODE,
    "study_design.trial_phase": _CODE,
}
