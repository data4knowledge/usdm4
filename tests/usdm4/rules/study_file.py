"""A small study for rule tests, read through the real DataStore.

Every instance is built with its API class, so a rule that reads a class or
an attribute the model does not have finds nothing here and its test fails.
A mocked data store cannot show that.

The study has one interventional and one observational design, so that a
reference can point into the other design.
"""

import json
from pathlib import Path

import usdm4.api as api
from usdm4.api.api_base_model import ApiBaseModel
from usdm4.data_store.data_store import DataStore

GLOBAL = "C68846"
COUNTRY = "C25464"
FIXED_REFERENCE = "C201358"
AFTER = "C201356"
START_TO_START = "C201355"
INTERVENTIONAL = "C98388"
OBSERVATIONAL = "C16084"
SINGLE_CENTRE = "C217004"
STUDY_ID = "11111111-1111-4111-8111-111111111111"


def make(klass: str, id: str, **fields) -> ApiBaseModel:
    """An instance of an API class. The name is the id unless one is given."""
    api_class = getattr(api, klass)
    if "name" in api_class.model_fields:
        fields.setdefault("name", id)
    return api_class(id=id, **fields)


def code(id: str, value: str = "C1", **fields) -> ApiBaseModel:
    defaults = {
        "codeSystem": "http://www.cdisc.org",
        "codeSystemVersion": "2026-09-25",
        "decode": f"Decode {value}",
    }
    return make("Code", id, code=value, **(defaults | fields))


def alias(id: str, value: str = "C1") -> ApiBaseModel:
    return make("AliasCode", id, standardCode=code(f"{id}_Code", value))


def quantity(id: str, value: float = 1, unit: str | None = None) -> ApiBaseModel:
    return make(
        "Quantity", id, value=value, unit=alias(f"{id}_Unit", unit) if unit else None
    )


def scope(id: str, kind: str = GLOBAL, country: str | None = None) -> ApiBaseModel:
    return make(
        "GeographicScope",
        id,
        type=code(f"{id}_Type", kind),
        code=alias(f"{id}_Alias", country) if country else None,
    )


def date(id: str, kind: str, *scopes: ApiBaseModel) -> ApiBaseModel:
    return make(
        "GovernanceDate",
        id,
        type=code(f"{id}_Type", kind),
        dateValue="2026-01-01",
        geographicScopes=list(scopes),
    )


def timing(id: str, kind: str, from_id: str, to_id: str | None) -> ApiBaseModel:
    return make(
        "Timing",
        id,
        type=code(f"{id}_Type", kind),
        value="P1D",
        valueLabel="1 day",
        relativeToFrom=code(f"{id}_ToFrom", START_TO_START),
        relativeFromScheduledInstanceId=from_id,
        relativeToScheduledInstanceId=to_id,
    )


def content(id: str, number: str, **fields) -> ApiBaseModel:
    return make(
        "NarrativeContent",
        id,
        displaySectionNumber=True,
        displaySectionTitle=True,
        sectionNumber=number,
        sectionTitle=f"Section {number}",
        **fields,
    )


def _timeline(p: str) -> ApiBaseModel:
    return make(
        "ScheduleTimeline",
        f"{p}_Timeline",
        mainTimeline=True,
        entryCondition="Consent",
        entryId=f"{p}_Visit_1",
        exits=[make("ScheduleTimelineExit", f"{p}_Exit")],
        timings=[
            timing(f"{p}_Anchor", FIXED_REFERENCE, f"{p}_Visit_1", None),
            timing(f"{p}_Timing", AFTER, f"{p}_Visit_2", f"{p}_Visit_1"),
        ],
        instances=[
            make(
                "ScheduledActivityInstance",
                f"{p}_Visit_1",
                defaultConditionId=f"{p}_Decision",
                epochId=f"{p}_Epoch_1",
                encounterId=f"{p}_Encounter_1",
                activityIds=[f"{p}_Activity_1"],
            ),
            make(
                "ScheduledDecisionInstance",
                f"{p}_Decision",
                conditionAssignments=[],
                defaultConditionId=f"{p}_Visit_2",
                epochId=f"{p}_Epoch_1",
            ),
            make(
                "ScheduledActivityInstance",
                f"{p}_Visit_2",
                timelineExitId=f"{p}_Exit",
                epochId=f"{p}_Epoch_2",
                encounterId=f"{p}_Encounter_2",
                activityIds=[f"{p}_Activity_2"],
            ),
        ],
    )


def _design(
    klass: str, p: str, study_type: str, study_type_decode: str, **fields
) -> ApiBaseModel:
    """A study design, with every id in it starting with ``p``."""
    return make(
        klass,
        p,
        rationale="Rationale",
        studyType=code(f"{p}_StudyType", study_type, decode=study_type_decode),
        model=code(f"{p}_Model"),
        characteristics=[
            code(f"{p}_Characteristic", SINGLE_CENTRE, decode="Single-Center Study")
        ],
        arms=[
            make(
                "StudyArm",
                f"{p}_Arm",
                type=code(f"{p}_Arm_Type"),
                dataOriginDescription="Collected",
                dataOriginType=code(f"{p}_Arm_Origin"),
                populationIds=[f"{p}_Population", f"{p}_Cohort"],
            )
        ],
        epochs=[
            make(
                "StudyEpoch",
                f"{p}_Epoch_1",
                type=code(f"{p}_Epoch_1_Type"),
                nextId=f"{p}_Epoch_2",
            ),
            make(
                "StudyEpoch",
                f"{p}_Epoch_2",
                type=code(f"{p}_Epoch_2_Type"),
                previousId=f"{p}_Epoch_1",
            ),
        ],
        elements=[
            make(
                "StudyElement",
                f"{p}_Element",
                studyInterventionIds=[f"{p}_Intervention"],
            )
        ],
        studyCells=[
            make(
                "StudyCell",
                f"{p}_Cell_{n}",
                armId=f"{p}_Arm",
                epochId=f"{p}_Epoch_{n}",
                elementIds=[f"{p}_Element"],
            )
            for n in (1, 2)
        ],
        encounters=[
            make(
                "Encounter",
                f"{p}_Encounter_1",
                type=code(f"{p}_Encounter_1_Type"),
                nextId=f"{p}_Encounter_2",
                scheduledAtId=f"{p}_Anchor",
                contactModes=[code(f"{p}_Contact")],
                environmentalSettings=[code(f"{p}_Setting")],
            ),
            make(
                "Encounter",
                f"{p}_Encounter_2",
                type=code(f"{p}_Encounter_2_Type"),
                previousId=f"{p}_Encounter_1",
            ),
        ],
        activities=[
            make(
                "Activity",
                f"{p}_Activity_1",
                nextId=f"{p}_Activity_2",
                timelineId=f"{p}_Timeline",
                definedProcedures=[
                    make(
                        "Procedure",
                        f"{p}_Procedure",
                        procedureType="Drug",
                        code=code(f"{p}_Procedure_Code"),
                        studyInterventionId=f"{p}_Intervention",
                    )
                ],
            ),
            make(
                "Activity",
                f"{p}_Activity_2",
                previousId=f"{p}_Activity_1",
                biomedicalConceptIds=["Concept_1"],
                bcCategoryIds=["Category_1"],
            ),
        ],
        indications=[
            make(
                "Indication",
                f"{p}_Indication",
                isRareDisease=False,
                codes=[code(f"{p}_Indication_Code")],
            )
        ],
        studyInterventionIds=[f"{p}_Intervention"],
        scheduleTimelines=[_timeline(p)],
        documentVersionIds=["DocumentVersion"],
        eligibilityCriteria=[
            make(
                "EligibilityCriterion",
                f"{p}_Criterion_{n}",
                category=code(f"{p}_Criterion_{n}_Category"),
                identifier=str(n),
                criterionItemId=f"Item_{n}",
            )
            for n in (1, 2)
        ],
        population=make(
            "StudyDesignPopulation",
            f"{p}_Population",
            includesHealthySubjects=False,
            criterionIds=[f"{p}_Criterion_1"],
            plannedAge=make(
                "Range",
                f"{p}_Age",
                minValue=quantity(f"{p}_Age_Min", 18, "C29848"),
                maxValue=quantity(f"{p}_Age_Max", 65, "C29848"),
                isApproximate=False,
            ),
            cohorts=[
                make(
                    "StudyCohort",
                    f"{p}_Cohort",
                    includesHealthySubjects=False,
                    criterionIds=[f"{p}_Criterion_2"],
                    indicationIds=[f"{p}_Indication"],
                )
            ],
        ),
        **fields,
    )


def _intervention(id: str) -> ApiBaseModel:
    return make(
        "StudyIntervention",
        id,
        role=code(f"{id}_Role"),
        type=code(f"{id}_Type"),
        codes=[code(f"{id}_Code")],
    )


def _version() -> ApiBaseModel:
    return make(
        "StudyVersion",
        "Version",
        versionIdentifier="1",
        rationale="Rationale",
        documentVersionIds=["DocumentVersion"],
        studyIdentifiers=[
            make("StudyIdentifier", "Identifier", text="ABC-1", scopeId="Organization")
        ],
        titles=[
            make("StudyTitle", "Title_1", text="Title", type=code("Title_1_T", "C1")),
            make("StudyTitle", "Title_2", text="Title", type=code("Title_2_T", "C2")),
        ],
        businessTherapeuticAreas=[code("Area")],
        abbreviations=[
            make(
                "Abbreviation", "Abbr_1", abbreviatedText="AE", expandedText="Adverse"
            ),
            make("Abbreviation", "Abbr_2", abbreviatedText="BP", expandedText="Blood"),
        ],
        dateValues=[date("Date_1", "C1", scope("Date_1_Scope"))],
        organizations=[
            make(
                "Organization",
                "Organization",
                type=code("Organization_Type"),
                identifierScheme="DUNS",
                identifier="1",
                managedSites=[make("StudySite", "Site", country=code("Site_Country"))],
            )
        ],
        roles=[
            make(
                "StudyRole",
                "Role",
                code=code("Role_Code"),
                appliesToIds=["Version"],
                assignedPersons=[
                    make(
                        "AssignedPerson",
                        "Person",
                        jobTitle="Investigator",
                        personName=make("PersonName", "PersonName", text="A Person"),
                    )
                ],
            )
        ],
        amendments=[
            make(
                "StudyAmendment",
                "Amendment",
                number="1",
                summary="Summary",
                primaryReason=make(
                    "StudyAmendmentReason", "Reason", code=code("Reason_Code")
                ),
                geographicScopes=[scope("Amendment_Scope")],
                enrollments=[
                    make(
                        "SubjectEnrollment",
                        "Enrollment",
                        quantity=quantity("Enrollment_Quantity"),
                        forStudySiteId="Site",
                    )
                ],
            )
        ],
        studyInterventions=[
            _intervention("SDI_Intervention"),
            _intervention("SDO_Intervention"),
        ],
        administrableProducts=[
            make(
                "AdministrableProduct",
                "Product",
                administrableDoseForm=alias("Product_Form"),
                productDesignation=code("Product_Designation"),
                ingredients=[
                    make(
                        "Ingredient",
                        "Ingredient",
                        role=code("Ingredient_Role"),
                        substance=make(
                            "Substance",
                            "Substance",
                            referenceSubstance=make("Substance", "Reference"),
                        ),
                    )
                ],
            )
        ],
        medicalDevices=[
            make(
                "MedicalDevice",
                "Device",
                sourcing=code(
                    "Device_Sourcing", "C215659", decode="Centrally Sourced Indicator"
                ),
            )
        ],
        productOrganizationRoles=[
            make(
                "ProductOrganizationRole",
                "ProductRole",
                code=code("ProductRole_Code"),
                organizationId="Organization",
                appliesToIds=["Product"],
            )
        ],
        biomedicalConcepts=[
            make(
                "BiomedicalConcept",
                f"Concept_{n}",
                reference="Reference",
                code=alias(f"Concept_{n}_Code"),
            )
            for n in (1, 2)
        ],
        bcCategories=[
            make("BiomedicalConceptCategory", "Category_1", childIds=["Category_2"]),
            make("BiomedicalConceptCategory", "Category_2", memberIds=["Concept_2"]),
        ],
        eligibilityCriterionItems=[
            make("EligibilityCriterionItem", f"Item_{n}", text="Text") for n in (1, 2)
        ],
        narrativeContentItems=[
            make("NarrativeContentItem", "Text", text="<p>Text</p>")
        ],
        dictionaries=[
            make(
                "SyntaxTemplateDictionary",
                "Dictionary",
                parameterMaps=[
                    make("ParameterMap", "Parameter", tag="tag", reference="5 mg")
                ],
            )
        ],
        studyDesigns=[
            _design(
                "InterventionalStudyDesign",
                "SDI",
                INTERVENTIONAL,
                "Interventional Study",
            ),
            _design(
                "ObservationalStudyDesign",
                "SDO",
                OBSERVATIONAL,
                "Observational Study",
                timePerspective=code("SDO_Perspective"),
            ),
        ],
    )


def study() -> dict:
    """The content of a USDM file that passes every rule tested with it."""
    document = make(
        "StudyDefinitionDocument",
        "Document",
        language=code("Document_Language"),
        type=code("Document_Type"),
        templateName="Template",
        versions=[
            make(
                "StudyDefinitionDocumentVersion",
                "DocumentVersion",
                version="1",
                status=code("Document_Status"),
                dateValues=[date("Date_2", "C1", scope("Date_2_Scope"))],
                contents=[
                    content("Content_1", "1", nextId="Content_2", contentItemId="Text"),
                    content(
                        "Content_2", "2", previousId="Content_1", contentItemId="Text"
                    ),
                ],
            )
        ],
    )
    return api.Wrapper(
        study=make("Study", STUDY_ID, versions=[_version()], documentedBy=[document]),
        usdmVersion="4.0.0",
    ).model_dump(mode="json")


def as_json(value):
    """The value as it is written to a USDM file."""
    if isinstance(value, ApiBaseModel):
        return value.model_dump(mode="json")
    return [as_json(item) for item in value] if isinstance(value, list) else value


def find(node, id: str) -> dict | None:
    """The instance with this id."""
    if isinstance(node, dict):
        if node.get("id") == id:
            return node
        node = list(node.values())
    if isinstance(node, list):
        return next((hit for child in node if (hit := find(child, id))), None)
    return None


def data_store(content: dict, folder: Path) -> DataStore:
    """The study read back from a file, as the rule engine reads it."""
    file = folder / "study.json"
    file.write_text(json.dumps(content))
    store = DataStore(str(file))
    store.decompose()
    return store
