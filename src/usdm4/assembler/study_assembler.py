import re
from uuid import uuid4
from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.identification_assembler import IdentificationAssembler
from usdm4.assembler.study_design_assembler import StudyDesignAssembler
from usdm4.assembler.document_assembler import DocumentAssembler
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.amendments_assembler import AmendmentsAssembler
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.assembler.design_assemblers import DesignAssemblers
from usdm4.builder.builder import Builder
from usdm4.api.study import Study
from usdm4.api.study_version import (
    StudyVersion,
    CS_EXT_URL,
    OV_EXT_URL,
    CC_EXT_URL,
    CN_EXT_URL,
    MECDL_EXT_URL,
    SSL_EXT_URL,
    SAL_EXT_URL,
    PADL_EXT_URL,
)
from usdm4.api.geographic_scope import GeographicScope
from usdm4.api.governance_date import GovernanceDate
from usdm4.api.extension import ExtensionAttribute, ExtensionClass
from usdm4.api.extensions_d4k import (
    SER_EXT_URL,
    SERC_EXT_URL,
    SERT_EXT_URL,
    SER_TEXT_URLS,
)


class StudyAssembler(BaseAssembler):
    """
    Assembler responsible for creating the top-level Study object and its associated StudyVersion.

    This assembler coordinates data from multiple other assemblers to create the complete study
    structure, including study metadata, versions, governance dates, and cross-references to
    study designs, documents, and identification information.
    """

    MODULE = "usdm4.assembler.study_assembler.StudyAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the StudyAssembler.

        Args:
            builder (Builder): The builder instance for creating USDM objects
            errors (Errors): Error handling instance for logging issues
        """
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self.clear()

    def clear(self):
        self._study = None
        self._dates = []

    def execute(
        self,
        data: dict,
        identification_assembler: IdentificationAssembler,
        study_design_assembler: StudyDesignAssembler,
        document_assembler: DocumentAssembler,
        population_assembler: PopulationAssembler,
        amendments_assembler: AmendmentsAssembler,
        timeline_assembler: TimelineAssembler,
        designs: list[DesignAssemblers] | None = None,
    ) -> None:
        """
        Creates the top-level Study object and its associated StudyVersion from study data.

        Args:
            data (dict): A dictionary containing core study information.
                        The data parameter must have the following structure:

                        {
                            "name": str,               # Internal name/identifier for the study
                            "label": str,              # Human-readable display label for the study
                            "version": str,            # Version identifier for this study version
                            "rationale": str,          # Rationale or reason for this study version
                            # Additional optional fields may include:
                            # "description": str,       # Detailed study description
                            # "objectives": list,       # List of study objectives
                            # "indications": list,      # List of study indications
                            # "interventions": list,    # List of study interventions
                            # "sponsor_approval_date": str,  # Date of sponsor approval (ISO format)
                            # "safety_event_reporting": list,  # M11 9.2 reporting table rows
                        }

                        Required fields:
                        - "name": Internal identifier/name for the study
                        - "label": Display label for the study
                        - "version": Version identifier (e.g., "1.0", "2.1", etc.)
                        - "rationale": Explanation for this version of the study

            identification_assembler (IdentificationAssembler): Assembler containing study
                identifiers, titles, and organization information
            study_design_assembler (StudyDesignAssembler): Assembler containing the complete
                study design structure (arms, epochs, activities, etc.)
            document_assembler (DocumentAssembler): Assembler containing protocol documents
                and governance dates
            designs (list[DesignAssemblers] | None): For a study with several
                designs (GitHub 108), the assemblers of each. ``None`` is the
                single design given by ``study_design_assembler``,
                ``population_assembler`` and ``timeline_assembler``. What a
                design builds that lives on the StudyVersion (criterion
                items, interventions, products, devices, conditions, BCs,
                roles) is gathered from every design, in design order.

        Returns:
            None: The created study is stored in self._study property

        Note:
            This method creates both a StudyVersion object (containing version-specific data)
            and a top-level Study object (containing the study container and metadata).
            The StudyVersion aggregates data from all other assemblers, while the Study
            object serves as the root container.
        """
        try:
            if designs is None:
                designs = [
                    DesignAssemblers(
                        population_assembler,
                        timeline_assembler,
                        study_design_assembler,
                        None,
                    )
                ]

            def gather(read) -> list:
                return [x for d in designs for x in read(d)]

            # Create the dates
            valid_date = self._create_date(data)

            # Extensions
            extensions = []
            if not valid_date and data.get("sponsor_approval_date"):
                # Create where approval infomration is extension
                self._create_extension(
                    extensions, SAL_EXT_URL, data["sponsor_approval_date"]
                )
            if data.get("confidentiality"):
                # Create confidentiality extension
                self._create_extension(extensions, CS_EXT_URL, data["confidentiality"])
            if data.get("original_protocol"):
                # Create original protocol
                extensions.append(
                    self._builder.create(
                        ExtensionAttribute,
                        {
                            "url": OV_EXT_URL,
                            "valueBoolean": self._encoder.to_boolean(
                                data["original_protocol"]
                            ),
                        },
                    )
                )
            if identification_assembler.compound_codes:
                # Compound codes
                self._create_extension(
                    extensions, CC_EXT_URL, identification_assembler.compound_codes
                )
            if identification_assembler.compound_names:
                # compound names
                self._create_extension(
                    extensions, CN_EXT_URL, identification_assembler.compound_names
                )
            if identification_assembler.sponsor_signatory_location:
                # Sponsor signatory location (GitHub 113)
                self._create_extension(
                    extensions,
                    SSL_EXT_URL,
                    identification_assembler.sponsor_signatory_location,
                )
            if identification_assembler.medical_expert_contact_details_location:
                # Medical expert contact details location
                self._create_extension(
                    extensions,
                    MECDL_EXT_URL,
                    identification_assembler.medical_expert_contact_details_location,
                )
            if amendments_assembler.prior_amendments_location:
                # Prior amendments details location (GitHub 114)
                self._create_extension(
                    extensions,
                    PADL_EXT_URL,
                    amendments_assembler.prior_amendments_location,
                )
            extensions += self._safety_event_reporting_extensions(
                data.get("safety_event_reporting")
            )

            # Create StudyVersion parameters by combining data from all assemblers.
            #
            # ``StudyVersion.dateValues`` holds dates *about the study version*
            # (e.g. sponsor approval); ``StudyDefinitionDocumentVersion.dateValues``
            # holds dates *about the document version* (when the document was
            # signed off). They are different scopes — document_assembler's
            # dates stay on the document version and are not re-attached here.
            params = {
                "versionIdentifier": data["version"],  # Version ID from input data
                "rationale": data["rationale"],  # Version rationale from input data
                "titles": identification_assembler.titles,  # Study titles from identification
                "dateValues": self._dates,  # Study-version-scoped governance dates
                "studyDesigns": [
                    d.study_design.study_design for d in designs
                ],  # Study design structure, one per design
                "documentVersionIds": [document_assembler.document_version.id]
                if document_assembler.document_version
                else [],  # Document references
                "studyIdentifiers": identification_assembler.identifiers,  # Study identifiers
                "organizations": identification_assembler.organizations,  # Sponsor/organization info
                "eligibilityCriterionItems": gather(
                    lambda d: d.population.criteria_items
                ),
                "narrativeContentItems": document_assembler.contents,
                "amendments": amendments_assembler.amendments,
                "conditions": gather(lambda d: d.timeline.conditions),
                "biomedicalConcepts": gather(lambda d: d.timeline.biomedical_concepts),
                "bcSurrogates": gather(
                    lambda d: d.timeline.biomedical_concept_surrogates
                ),
                "roles": self._merge_roles(
                    identification_assembler.roles,
                    gather(lambda d: d.study_design.roles),
                ),
                "extensionAttributes": extensions,
                # Interventions live on StudyVersion, not StudyDesign —
                # StudyDesign only holds the id references in
                # studyInterventionIds.
                "studyInterventions": gather(
                    lambda d: d.study_design.study_interventions
                ),
                # Products likewise live on StudyVersion; administrations
                # reference them via administrableProductId.
                "administrableProducts": gather(
                    lambda d: d.study_design.administrable_products
                ),
                # Devices likewise; administrations reference them via
                # medicalDeviceId.
                "medicalDevices": gather(lambda d: d.study_design.medical_devices),
            }
            study_version = self._builder.create(StudyVersion, params)

            # Wire each StudyRole back to the StudyVersion it lives under.
            # ``StudyRole.appliesToIds`` is required by DDF00189 ("every role
            # must apply to a version or to one-or-more designs") and, for
            # the sponsor role specifically, by DDF00203 ("the sponsor role
            # must be applicable to a study version"). It can only be set
            # here — the StudyVersion id isn't known at the point the role
            # is created in IdentificationAssembler.
            #
            # The version:design relationship is 1:1 today, so applying every
            # role to the version is the correct choice. When multiple
            # designs land per version, IdentificationAssembler should tag
            # each role at creation time with whether it applies to the
            # version or to specific designs, and this loop should resolve
            # the right ids accordingly.
            #
            # With several designs (GitHub 108), a role a design's input
            # stated (blinded roles, committees) applies to that design;
            # the identification roles still apply to the version.
            if study_version is not None:
                design_of = {}
                if len(designs) > 1:
                    # Every design was built: a failed one would have
                    # failed the StudyVersion above.
                    for d in designs:
                        for role in d.study_design.roles:
                            design_of[id(role)] = d.study_design.study_design.id
                for role in study_version.roles or []:
                    role.appliesToIds = [design_of.get(id(role), study_version.id)]

            # Create the top-level Study container object
            study_name, study_label = self._get_study_name_label(data["name"])
            self._study = self._builder.create(
                Study,
                {
                    "id": uuid4(),  # Generate unique study ID
                    "name": study_name,  # Internal study name
                    "label": study_label,  # Display study label
                    "description": "The top-level study container",  # Default description
                    "versions": [study_version],  # Include the created version
                    "documentedBy": [document_assembler.document]
                    if document_assembler.document
                    else [],  # Reference to protocol document
                },
            )
        except Exception as e:
            location = KlassMethodLocation(self.MODULE, "execute")
            self._errors.exception("Failed during creation of study", e, location)

    @property
    def study(self) -> Study:
        return self._study

    def _create_extension(
        self, extensions: list[ExtensionAttribute], url: str, value: str
    ) -> None:
        try:
            extensions.append(
                self._builder.create(
                    ExtensionAttribute, {"url": url, "valueString": value}
                )
            )
        except Exception as e:
            self._errors.exception(
                "Failed during creation of extesnion",
                e,
                KlassMethodLocation(self.MODULE, "_create_extension"),
            )

    def _safety_event_reporting_extensions(
        self, rows: list[dict] | None
    ) -> list[ExtensionAttribute]:
        """The M11 9.2 reporting table as one SER_EXT_URL extension per row, or
        none when there are no rows (GitHub 109)."""
        try:
            result = [self._safety_event_row(row) for row in rows or []]
            return [extension for extension in result if extension]
        except Exception as e:
            self._errors.exception(
                "Failed during creation of safety event reporting",
                e,
                KlassMethodLocation(self.MODULE, "_safety_event_reporting_extensions"),
            )
            return []

    def _safety_event_row(self, row: dict) -> ExtensionAttribute | None:
        """One row as a SER_EXT_URL extension whose value is a SERC_EXT_URL
        extension class holding the event type and an attribute per stated
        column. A row with a blank event type is warned and dropped: the event
        type is required."""
        location = KlassMethodLocation(self.MODULE, "_safety_event_row")
        texts = {name: (row.get(name) or "").strip() for name in SER_TEXT_URLS}
        event_type = (row.get("event_type") or "").strip()
        if not event_type:
            self._errors.warning(
                f"Safety event reporting row has no event type; not recorded: {texts}",
                location=location,
            )
            return None
        code, other = self._encoder.safety_event_type(event_type)
        given = texts["other_event_type"]
        if given and (other or code.code != "C17649"):
            self._errors.warning(
                f"Other event type '{given}' stated but the event type "
                f"'{event_type}' is not Other; not recorded",
                location=location,
            )
            texts["other_event_type"] = ""
        if other:
            texts["other_event_type"] = other
        values = [(SERT_EXT_URL, "valueCode", self._base_code(code))]
        values += [
            (url, "valueString", texts[name])
            for name, url in SER_TEXT_URLS.items()
            if texts[name]
        ]
        attributes = [
            self._builder.create(ExtensionAttribute, {"url": url, name: value})
            for url, name, value in values
        ]
        row_class = self._builder.create(
            ExtensionClass,
            {
                "url": SERC_EXT_URL,
                "extensionAttributes": [x for x in attributes if x],
            },
        )
        return self._builder.create(
            ExtensionAttribute,
            {"url": SER_EXT_URL, "valueExtensionClass": row_class},
        )

    def _create_date(self, data: dict) -> bool:
        result = False
        try:
            if actual_date := self._encoder.to_date(data["sponsor_approval_date"]):
                sponsor_approval_date_code = self._builder.cdisc_code(
                    "C71476", "Approval Date"
                )
                global_code = self._builder.cdisc_code("C68846", "Global")
                global_scope = self._builder.create(
                    GeographicScope, {"type": global_code}
                )
                approval_date = self._builder.create(
                    GovernanceDate,
                    {
                        "name": "SPONSOR-APPROVAL-DATE",  # Human-readable name
                        "type": sponsor_approval_date_code,  # CDISC code for date type
                        "dateValue": actual_date,
                        "geographicScopes": [global_scope],  # Global scope application
                    },
                )
                if approval_date:
                    self._dates.append(approval_date)
                    result = True
            else:
                self._errors.warning(
                    "No sponsor approval date detected",
                    KlassMethodLocation(self.MODULE, "_create_date"),
                )
            return result
        except Exception as e:
            self._errors.exception(
                "Failed during creation of governance date",
                e,
                KlassMethodLocation(self.MODULE, "_create_date"),
            )
            return False

    SPONSOR_ROLE = "C70793"

    def _merge_roles(self, identification_roles: list, design_roles: list) -> list:
        """Identification roles plus the M11 1.1.2 design roles.

        A blinded design role whose code matches an identification role
        with no masking (e.g. the sponsor) puts its masking on that role
        instead of adding a second role with the same code. A blinded
        sponsor with no sponsor role to mask is dropped with a warning: the
        sponsor role belongs to the sponsor organisation (DDF00201 /
        DDF00202), which only the identification input creates.
        """
        roles = list(identification_roles or [])
        for role in design_roles or []:
            if role.masking is not None:
                existing = next(
                    (
                        r
                        for r in roles
                        if r.masking is None
                        and r.code
                        and r.code.code == role.code.code
                    ),
                    None,
                )
                if existing is not None:
                    existing.masking = role.masking
                    continue
                if role.code.code == self.SPONSOR_ROLE:
                    self._errors.warning(
                        "Blinded role 'Sponsor' supplied but there is no sponsor "
                        "role to mask; not recorded",
                        KlassMethodLocation(self.MODULE, "_merge_roles"),
                    )
                    continue
            roles.append(role)
        return roles

    def _get_study_name_label(self, options: dict) -> tuple[str, str]:
        items = ["identifier", "acronym", "compound"]
        for item in items:
            if item in options and options[item]:
                name = re.sub(r"[\W_]+", "", options[item].upper())
                self._errors.info(
                    f"Study name set to '{name}'",
                    location=KlassMethodLocation(self.MODULE, "_get_study_name_label"),
                )
                return name, options[item]
        return "", ""
