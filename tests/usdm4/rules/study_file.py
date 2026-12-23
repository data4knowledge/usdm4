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
SPONSOR = "C70793"
INVESTIGATOR = "C25936"
FEMALE = "C16576"
MALE = "C20197"
PRIMARY_OBJECTIVE = "C85826"
SECONDARY_OBJECTIVE = "C85827"
PRIMARY_ENDPOINT = "C94496"
SECONDARY_ENDPOINT = "C139173"
APPROVAL_DATE = "C71476"
SINGLE_BLIND = "C28233"
NOT_APPLICABLE = "C48660"
YEAR = "C29848"
MILLIGRAM = "C28253"
DAY = "C25301"
STUDY_ID = "11111111-1111-4111-8111-111111111111"

# The names of the CDISC terms used in the study
TERMS = {
    GLOBAL: "Global",
    COUNTRY: "Country",
    FIXED_REFERENCE: "Fixed Reference Timing Type",
    AFTER: "After Timing Type",
    START_TO_START: "Start to Start",
    INTERVENTIONAL: "Interventional Study",
    OBSERVATIONAL: "Observational Study",
    SINGLE_CENTRE: "Single-Center Study",
    SPONSOR: "Sponsor",
    INVESTIGATOR: "Investigator",
    FEMALE: "Female",
    MALE: "Male",
    PRIMARY_OBJECTIVE: "Trial Primary Objective",
    SECONDARY_OBJECTIVE: "Trial Secondary Objective",
    PRIMARY_ENDPOINT: "Primary Endpoint",
    SECONDARY_ENDPOINT: "Secondary Endpoint",
    APPROVAL_DATE: "Approval Date",
    SINGLE_BLIND: "Single Blind Study",
    NOT_APPLICABLE: "Not Applicable",
    YEAR: "Year",
    MILLIGRAM: "Milligram",
    DAY: "Day",
    "C15208": "Cohort Study",
    "C15273": "Longitudinal Study",
    "C15601": "Phase II Trial",
    "C1909": "Pharmacologic Substance",
    "C202487": "Screening Epoch",
    "C202579": "Investigational Medicinal Product",
    "C207600": "Change In Standard Of Care",
    "C207601": "Change In Strategy",
    "C207615": "Brief Study Title",
    "C207616": "Official Study Title",
    "C101526": "Treatment Epoch",
    "C104504": "Batch Number",
    "C142424": "Clinical Development Plan",
    "C174266": "Investigational Arm",
    "C175574": "In Person",
    "C188866": "Data Generated Within Study",
    "C211570": "Clinic",
    "C215653": "Disease Incidence Study",
    "C215659": "Centrally Sourced Indicator",
    "C215665": "Study Subject Safety",
    "C25392": "Manufacturer",
    "C25473": "Daily",
    "C25508": "Final",
    "C25532": "Inclusion Criteria",
    "C25716": "Visit",
    "C38288": "Oral Route of Administration",
    "C41161": "Protocol Agent",
    "C42998": "Tablet Dosage Form",
    "C45997": "pH",
    "C49656": "Treatment Study",
    "C49666": "Efficacy Study",
    "C54149": "Drug Company",
    "C70817": "Study Protocol",
    "C71517": "Equal Probability Sampling Method",
    "C82640": "Single Group Study",
    "C93453": "Study Registry",
}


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
        "decode": TERMS.get(value, f"Decode {value}"),
    }
    return make("Code", id, code=value, **(defaults | fields))


def alias(id: str, value: str = "C1") -> ApiBaseModel:
    return make("AliasCode", id, standardCode=code(f"{id}_Code", value))


def quantity(id: str, value: float = 1, unit: str | None = None) -> ApiBaseModel:
    return make(
        "Quantity", id, value=value, unit=alias(f"{id}_Unit", unit) if unit else None
    )


def span(id: str, low: float, high: float, unit: str | None = None) -> ApiBaseModel:
    return make(
        "Range",
        id,
        minValue=quantity(f"{id}_Min", low, unit),
        maxValue=quantity(f"{id}_Max", high, unit),
        isApproximate=False,
    )


def strength(id: str) -> ApiBaseModel:
    return make(
        "Strength",
        id,
        numerator=quantity(f"{id}_Numerator", 5, MILLIGRAM),
        denominator=quantity(f"{id}_Denominator", 1, MILLIGRAM),
    )


def duration(id: str) -> ApiBaseModel:
    return make(
        "Duration",
        id,
        text="2 days",
        quantity=quantity(f"{id}_Quantity", 2, DAY),
        durationWillVary=False,
    )


def template(klass: str, id: str, **fields) -> ApiBaseModel:
    """A syntax template: text with a tag that is in the dictionary."""
    return make(
        klass,
        id,
        text='<p>A <usdm:tag name="dose"/> text</p>',
        dictionaryId="Dictionary",
        **fields,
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


def timing(
    id: str, kind: str, from_id: str, to_id: str | None, **fields
) -> ApiBaseModel:
    return make(
        "Timing",
        id,
        type=code(f"{id}_Type", kind),
        value="P1D",
        valueLabel="1 day",
        relativeToFrom=code(f"{id}_ToFrom", START_TO_START),
        relativeFromScheduledInstanceId=from_id,
        relativeToScheduledInstanceId=to_id,
        **fields,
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
            timing(
                f"{p}_Timing",
                AFTER,
                f"{p}_Visit_2",
                f"{p}_Visit_1",
                windowLabel="-1 to 1 day",
                windowLower="P1D",
                windowUpper="P1D",
            ),
        ],
        plannedDuration=duration(f"{p}_Duration"),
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
                conditionAssignments=[
                    make(
                        "ConditionAssignment",
                        f"{p}_Assignment",
                        condition="Withdrawn",
                        conditionTargetId=f"{p}_Visit_2",
                    )
                ],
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
    klass: str, p: str, study_type: str, model: str, phase: str, **fields
) -> ApiBaseModel:
    """A study design, with every id in it starting with ``p``."""
    return make(
        klass,
        p,
        rationale="Rationale",
        studyType=code(f"{p}_StudyType", study_type),
        studyPhase=alias(f"{p}_Phase", phase),
        model=code(f"{p}_Model", model),
        characteristics=[code(f"{p}_Characteristic", SINGLE_CENTRE)],
        therapeuticAreas=[code(f"{p}_Area")],
        objectives=[
            template(
                "Objective",
                f"{p}_Objective_{n}",
                level=code(f"{p}_Objective_{n}_Level", objective),
                endpoints=[
                    template(
                        "Endpoint",
                        f"{p}_Endpoint_{n}",
                        purpose="Efficacy",
                        level=code(f"{p}_Endpoint_{n}_Level", endpoint),
                    )
                ],
            )
            for n, objective, endpoint in [
                (1, PRIMARY_OBJECTIVE, PRIMARY_ENDPOINT),
                (2, SECONDARY_OBJECTIVE, SECONDARY_ENDPOINT),
            ]
        ],
        estimands=[
            make(
                "Estimand",
                f"{p}_Estimand",
                populationSummary="Summary",
                analysisPopulationId=f"{p}_Analysis",
                interventionIds=[f"{p}_Intervention"],
                variableOfInterestId=f"{p}_Endpoint_1",
                intercurrentEvents=[
                    template("IntercurrentEvent", f"{p}_Event", strategy="Policy")
                ],
            )
        ],
        analysisPopulations=[
            make("AnalysisPopulation", f"{p}_Analysis", text="All subjects")
        ],
        biospecimenRetentions=[
            make(
                "BiospecimenRetention",
                f"{p}_Retention",
                isRetained=True,
                includesDNA=False,
            )
        ],
        arms=[
            make(
                "StudyArm",
                f"{p}_Arm",
                type=code(f"{p}_Arm_Type", "C174266"),
                dataOriginDescription="Collected",
                dataOriginType=code(f"{p}_Arm_Origin", "C188866"),
                populationIds=[f"{p}_Population", f"{p}_Cohort"],
            )
        ],
        epochs=[
            make(
                "StudyEpoch",
                f"{p}_Epoch_1",
                type=code(f"{p}_Epoch_1_Type", "C202487"),
                nextId=f"{p}_Epoch_2",
            ),
            make(
                "StudyEpoch",
                f"{p}_Epoch_2",
                type=code(f"{p}_Epoch_2_Type", "C101526"),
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
                type=code(f"{p}_Encounter_1_Type", "C25716"),
                nextId=f"{p}_Encounter_2",
                scheduledAtId=f"{p}_Anchor",
                contactModes=[code(f"{p}_Contact", "C175574")],
                environmentalSettings=[code(f"{p}_Setting", "C211570")],
            ),
            make(
                "Encounter",
                f"{p}_Encounter_2",
                type=code(f"{p}_Encounter_2_Type", "C25716"),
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
                category=code(f"{p}_Criterion_{n}_Category", "C25532"),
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
            plannedAge=span(f"{p}_Age", 18, 65, YEAR),
            plannedSex=[
                code(f"{p}_Female", FEMALE),
                code(f"{p}_Male", MALE),
            ],
            plannedEnrollmentNumber=quantity(f"{p}_Enrollment", 100),
            plannedCompletionNumber=span(f"{p}_Completion", 80, 90),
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
        role=code(f"{id}_Role", "C41161"),
        type=code(f"{id}_Type", "C1909"),
        codes=[code(f"{id}_Code")],
        administrations=[
            make(
                "Administration",
                f"{id}_Administration",
                duration=duration(f"{id}_Duration"),
                dose=quantity(f"{id}_Dose", 5, MILLIGRAM),
                route=alias(f"{id}_Route", "C38288"),
                frequency=alias(f"{id}_Frequency", "C25473"),
                administrableProductId="Product",
                medicalDeviceId="Device",
            )
        ],
    )


def _version() -> ApiBaseModel:
    return make(
        "StudyVersion",
        "Version",
        versionIdentifier="1",
        rationale="Rationale",
        documentVersionIds=["DocumentVersion"],
        studyIdentifiers=[
            make("StudyIdentifier", "Identifier", text="ABC-1", scopeId="Organization"),
            make("StudyIdentifier", "Identifier_2", text="NCT01", scopeId="Registry"),
        ],
        referenceIdentifiers=[
            make(
                "ReferenceIdentifier",
                "ReferenceIdentifier",
                text="Plan-1",
                scopeId="Organization",
                type=code("ReferenceIdentifier_Type", "C142424"),
            )
        ],
        titles=[
            make(
                "StudyTitle",
                f"Title_{n}",
                text="Title",
                type=code(f"Title_{n}_Type", kind),
            )
            for n, kind in [(1, "C207616"), (2, "C207615")]
        ],
        businessTherapeuticAreas=[code("Area")],
        abbreviations=[
            make(
                "Abbreviation", "Abbr_1", abbreviatedText="AE", expandedText="Adverse"
            ),
            make("Abbreviation", "Abbr_2", abbreviatedText="BP", expandedText="Blood"),
        ],
        dateValues=[date("Date_1", APPROVAL_DATE, scope("Date_1_Scope"))],
        organizations=[
            make(
                "Organization",
                "Organization",
                type=code("Organization_Type", "C54149"),
                identifierScheme="DUNS",
                identifier="1",
                legalAddress=make("Address", "Address", city="Copenhagen"),
                managedSites=[make("StudySite", "Site", country=code("Site_Country"))],
            ),
            make(
                "Organization",
                "Registry",
                type=code("Registry_Type", "C93453"),
                identifierScheme="USGOV",
                identifier="2",
            ),
        ],
        roles=[
            make(
                "StudyRole",
                "Role",
                code=code("Role_Code", INVESTIGATOR),
                masking=make("Masking", "Masking", text="Masked", isMasked=True),
                appliesToIds=["Version"],
                assignedPersons=[
                    make(
                        "AssignedPerson",
                        "Person",
                        jobTitle="Investigator",
                        personName=make("PersonName", "PersonName", text="A Person"),
                    )
                ],
            ),
            make(
                "StudyRole",
                "SponsorRole",
                code=code("SponsorRole_Code", SPONSOR),
                appliesToIds=["Version"],
                organizationIds=["Organization"],
            ),
        ],
        amendments=[
            make(
                "StudyAmendment",
                "Amendment",
                number="1",
                summary="Summary",
                primaryReason=make(
                    "StudyAmendmentReason",
                    "Reason",
                    code=code("Reason_Code", "C207600"),
                ),
                secondaryReasons=[
                    make(
                        "StudyAmendmentReason",
                        "Reason_2",
                        code=code("Reason_2_Code", "C207601"),
                    )
                ],
                changes=[
                    make(
                        "StudyChange",
                        "Change",
                        summary="Summary",
                        rationale="Rationale",
                        changedSections=[
                            make(
                                "DocumentContentReference",
                                f"Section_{n}",
                                sectionNumber=str(n),
                                sectionTitle=f"Section {n}",
                                appliesToId="Document",
                            )
                            for n in (1, 2)
                        ],
                    )
                ],
                impacts=[
                    make(
                        "StudyAmendmentImpact",
                        "Impact",
                        type=code("Impact_Type", "C215665"),
                        text="Impact",
                        isSubstantial=True,
                    )
                ],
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
                administrableDoseForm=alias("Product_Form", "C42998"),
                productDesignation=code("Product_Designation", "C202579"),
                sourcing=code("Product_Sourcing", "C215659"),
                properties=[
                    make(
                        "AdministrableProductProperty",
                        "Property",
                        text="7",
                        type=code("Property_Type", "C45997"),
                    )
                ],
                identifiers=[
                    make(
                        "AdministrableProductIdentifier",
                        "ProductIdentifier",
                        text="P-1",
                        scopeId="Organization",
                    )
                ],
                ingredients=[
                    make(
                        "Ingredient",
                        "Ingredient",
                        role=code("Ingredient_Role"),
                        substance=make(
                            "Substance",
                            "Substance",
                            strengths=[strength("Strength")],
                            referenceSubstance=make(
                                "Substance",
                                "Reference",
                                strengths=[strength("ReferenceStrength")],
                            ),
                        ),
                    )
                ],
            )
        ],
        medicalDevices=[
            make(
                "MedicalDevice",
                "Device",
                sourcing=code("Device_Sourcing", "C215659"),
                identifiers=[
                    make(
                        "MedicalDeviceIdentifier",
                        "DeviceIdentifier",
                        text="D-1",
                        scopeId="Organization",
                        type=code("DeviceIdentifier_Type", "C104504"),
                    )
                ],
            )
        ],
        productOrganizationRoles=[
            make(
                "ProductOrganizationRole",
                "ProductRole",
                code=code("ProductRole_Code", "C25392"),
                organizationId="Organization",
                appliesToIds=["Product"],
            )
        ],
        biomedicalConcepts=[
            make(
                "BiomedicalConcept",
                f"Concept_{n}",
                label=f"Concept {n}",
                synonyms=[f"Synonym {n}"],
                reference="Reference",
                code=alias(f"Concept_{n}_Code"),
                properties=[
                    make(
                        "BiomedicalConceptProperty",
                        f"Concept_{n}_Property",
                        isRequired=True,
                        isEnabled=True,
                        datatype="string",
                        code=alias(f"Concept_{n}_Property_Code"),
                    )
                ],
            )
            for n in (1, 2)
        ],
        bcSurrogates=[make("BiomedicalConceptSurrogate", "Surrogate")],
        conditions=[
            template(
                "Condition",
                "Condition",
                contextIds=["SDI_Activity_1", "SDI_Visit_1"],
                appliesToIds=["SDI_Procedure", "Concept_1", "Category_1", "Surrogate"],
            )
        ],
        bcCategories=[
            make("BiomedicalConceptCategory", "Category_1", childIds=["Category_2"]),
            make("BiomedicalConceptCategory", "Category_2", memberIds=["Concept_2"]),
        ],
        eligibilityCriterionItems=[
            template("EligibilityCriterionItem", f"Item_{n}") for n in (1, 2)
        ],
        narrativeContentItems=[
            make("NarrativeContentItem", "Text", text="<p>Text</p>")
        ],
        dictionaries=[
            make(
                "SyntaxTemplateDictionary",
                "Dictionary",
                parameterMaps=[
                    make("ParameterMap", "Parameter", tag="dose", reference="5 mg")
                ],
            )
        ],
        studyDesigns=[
            _design(
                "InterventionalStudyDesign",
                "SDI",
                INTERVENTIONAL,
                "C82640",
                "C15601",
                subTypes=[code("SDI_SubType", "C49666")],
                intentTypes=[code("SDI_Intent", "C49656")],
                blindingSchema=alias("SDI_Blinding", SINGLE_BLIND),
            ),
            _design(
                "ObservationalStudyDesign",
                "SDO",
                OBSERVATIONAL,
                "C15208",
                NOT_APPLICABLE,
                subTypes=[code("SDO_SubType", "C215653")],
                timePerspective=code("SDO_Perspective", "C15273"),
                samplingMethod=code("SDO_Sampling", "C71517"),
            ),
        ],
    )


def study() -> dict:
    """The content of a USDM file that passes every rule tested with it."""
    document = make(
        "StudyDefinitionDocument",
        "Document",
        language=code("Document_Language"),
        type=code("Document_Type", "C70817"),
        templateName="Template",
        versions=[
            make(
                "StudyDefinitionDocumentVersion",
                "DocumentVersion",
                version="1",
                status=code("Document_Status", "C25508"),
                dateValues=[date("Date_2", APPROVAL_DATE, scope("Date_2_Scope"))],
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
