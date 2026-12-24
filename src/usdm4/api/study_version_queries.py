"""The questions that can be asked of a study version."""

from datetime import date

from typing_extensions import deprecated

from usdm4.ct import codes

from .api_base_model import ApiBaseModelWithId
from .assigned_person import AssignedPerson
from .condition import Condition
from .eligibility_criterion import EligibilityCriterionItem
from .extension import BaseCode
from .extensions_d4k import (
    CC_EXT_URL,
    CN_EXT_URL,
    CS_EXT_URL,
    MECDL_EXT_URL,
    OV_EXT_URL,
    PADL_EXT_URL,
    SAL_EXT_URL,
    SER_EXT_URL,
    SER_TEXT_URLS,
    SERT_EXT_URL,
    SSL_EXT_URL,
)
from .governance_date import GovernanceDate, HasApprovalDate
from .identifier import StudyIdentifier
from .narrative_content import NarrativeContentItem
from .organization import Organization
from .study_amendment import StudyAmendment
from .study_definition_document import (
    DocumentInfo,
    DocumentMap,
    StudyDefinitionDocumentVersion,
)
from .study_design import StudyDesign
from .study_intervention import StudyIntervention
from .study_role import StudyRole
from .study_title import StudyTitle


class StudyVersionQueries(HasApprovalDate, ApiBaseModelWithId):
    """
    The queries of ``StudyVersion``, which holds the fields that they read.

    An identifier or a role can refer to an organization that is not in the
    study version. The queries skip such a reference.
    """

    # ---- version ------------------------------------------------------------

    def confidentiality_statement(self) -> str | None:
        return self._extension_text(CS_EXT_URL, "")

    def original_version(self) -> bool | None:
        ext = self.get_extension(OV_EXT_URL)
        return ext.valueBoolean if ext else False

    def first_amendment(self) -> StudyAmendment | None:
        previous_ids = {x.previousId for x in self.amendments}
        return next((x for x in self.amendments if x.id not in previous_ids), None)

    def prior_amendments_location(self) -> str | None:
        """Where the prior amendments' Overview of Changes can be found, or
        None (M11 12.3 "specify alternative location", GitHub 114)."""
        return self._extension_text(PADL_EXT_URL)

    def compound_codes(self) -> str | None:
        return self._extension_text(CC_EXT_URL, "")

    def compound_names(self) -> str | None:
        return self._extension_text(CN_EXT_URL, "")

    def phases(self) -> str:
        """Distinct study design phases as text, first-occurrence order
        preserved. Deduplicated: a six-design study where every design
        is Phase III reads "Phase III", not the phase repeated six
        times."""
        return ", ".join(
            dict.fromkeys([sd.phase_as_text() for sd in self.studyDesigns])
        )

    # ---- titles -------------------------------------------------------------

    def get_title(self, title_type: str) -> StudyTitle | None:
        """The title whose type has this decode."""
        return next((x for x in self.titles if x.type.decode == title_type), None)

    def official_title(self) -> StudyTitle | None:
        return next((x for x in self.titles if x.is_official()), None)

    def short_title(self) -> StudyTitle | None:
        return next((x for x in self.titles if x.is_short()), None)

    def acronym(self) -> StudyTitle | None:
        return next((x for x in self.titles if x.is_acronym()), None)

    def official_title_text(self) -> str:
        return self._text(self.official_title())

    def short_title_text(self) -> str:
        return self._text(self.short_title())

    def acronym_text(self) -> str:
        return self._text(self.acronym())

    # ---- dates --------------------------------------------------------------

    @deprecated("Use the method relating to the document")
    def protocol_date(self) -> GovernanceDate | str:
        return self.approval_date() or ""

    @deprecated("Use the method relating to the document")
    def protocol_date_value(self) -> date | str:
        return self.approval_date_value() or ""

    # ---- organizations ------------------------------------------------------

    def sponsor_organization(self) -> Organization | None:
        org = self._first_organization_with_role("sponsor")
        if org is None:
            # Fallback, find a sponsor organization, temporary
            org = next(
                (
                    x
                    for x in self.organizations
                    if x.type.code == codes.PHARMACEUTICAL_COMPANY
                ),
                None,
            )
        return org

    @deprecated("Use sponsor_organization method")
    def sponsor(self) -> Organization | None:
        map = self.organization_map()
        for x in self.studyIdentifiers:
            if x.is_sponsor(map):
                return map[x.scopeId]
        return None

    def sponsor_name(self) -> str:
        return self._name(self.sponsor_organization())

    def sponsor_label(self) -> str | None:
        return self._label(self.sponsor_organization())

    def sponsor_label_name(self) -> str:
        return self._label_name(self.sponsor_organization())

    def sponsor_address(self) -> str | None:
        return self._address(self.sponsor_organization())

    def sponsor_approval_location(self) -> str | None:
        return self._extension_text(SAL_EXT_URL, "")

    def co_sponsor_organization(self) -> Organization | None:
        return self._first_organization_with_role("co-sponsor")

    def co_sponsor_organizations(self) -> list[Organization]:
        return self._organizations_with_role("co-sponsor")

    def co_sponsor_name(self) -> str:
        return self._name(self.co_sponsor_organization())

    def co_sponsor_label(self) -> str | None:
        return self._label(self.co_sponsor_organization())

    def co_sponsor_label_name(self) -> str:
        return self._label_name(self.co_sponsor_organization())

    def co_sponsor_address(self) -> str | None:
        return self._address(self.co_sponsor_organization())

    def local_sponsor_organization(self) -> Organization | None:
        return self._first_organization_with_role("local sponsor")

    def local_sponsor_organizations(self) -> list[Organization]:
        return self._organizations_with_role("local sponsor")

    def local_sponsor_name(self) -> str:
        return self._name(self.local_sponsor_organization())

    def local_sponsor_label(self) -> str | None:
        return self._label(self.local_sponsor_organization())

    def local_sponsor_label_name(self) -> str:
        return self._label_name(self.local_sponsor_organization())

    def local_sponsor_address(self) -> str | None:
        return self._address(self.local_sponsor_organization())

    def manufacturer_organization(self) -> Organization | None:
        return self._first_organization_with_role("manufacturer")

    def device_manufacturer_organization(self) -> Organization | None:
        return next(iter(self.device_manufacturer_organizations()), None)

    def device_manufacturer_organizations(self) -> list[Organization]:
        return [
            x
            for x in self._organizations_with_role("manufacturer")
            if x.type.code == codes.ORGANIZATION["medical_device"]
        ]

    def device_manufacturer_name(self) -> str:
        return self._name(self.device_manufacturer_organization())

    def device_manufacturer_label(self) -> str | None:
        return self._label(self.device_manufacturer_organization())

    def device_manufacturer_label_name(self) -> str:
        return self._label_name(self.device_manufacturer_organization())

    def device_manufacturer_address(self) -> str | None:
        return self._address(self.device_manufacturer_organization())

    # ---- people -------------------------------------------------------------

    def medical_expert(self) -> AssignedPerson | None:
        return self._first_person_with_role("medical expert")

    def medical_expert_contact_details_location(self) -> str | None:
        return self._extension_text(MECDL_EXT_URL)

    def sponsor_signatory(self) -> AssignedPerson | None:
        """The M11 Sponsor Signatory: the person under the signatory role,
        NCIt "Signed By" (GitHub 113), or None."""
        return self._first_person_with_role("sponsor signatory")

    def sponsor_signatory_location(self) -> str | None:
        """The M11 Sponsor Signatory Location: where the signatory information
        can be found, held when the entry names no signatory (GitHub 113)."""
        return self._extension_text(SSL_EXT_URL)

    # ---- identifiers --------------------------------------------------------

    def sponsor_identifier(self) -> StudyIdentifier | None:
        org = self.sponsor_organization()
        return org and next(
            (x for x in self.studyIdentifiers if x.scopeId == org.id), None
        )

    def sponsor_identifier_text(self) -> str:
        return self._text(self.sponsor_identifier())

    def nct_identifier(self) -> StudyIdentifier | None:
        return self._identifier_of_type("nct") or self._identifier_scoped_by("CT.GOV")

    def nct_identifier_text(self) -> str:
        return self._text(self.nct_identifier())

    def nmpa_identifier(self) -> StudyIdentifier | None:
        return self._identifier_of_type("nmpa")

    def who_identifier(self) -> StudyIdentifier | None:
        return self._identifier_of_type("who") or self._identifier_scoped_by("WHO UTN")

    def ema_identifier(self) -> StudyIdentifier | None:
        return self._identifier_of_type("ema")

    def ema_identifier_text(self) -> str:
        return self._text(self.ema_identifier())

    def fda_ind_identifier(self) -> StudyIdentifier | None:
        return self._identifier_of_type("fda-ind") or self._identifier_scoped_by("FDA")

    def fda_ind_identifier_text(self) -> str:
        return self._text(self.fda_ind_identifier())

    def fda_ide_identifier(self) -> StudyIdentifier | None:
        return self._identifier_of_type("fda-ide")

    def jrct_identifier(self) -> StudyIdentifier | None:
        return self._identifier_of_type("jrct")

    def other_identifiers(self) -> list[StudyIdentifier]:
        sponsor = self.sponsor_identifier()
        return [x for x in self._identifiers_of_type("other") if x is not sponsor]

    def regulatory_identifiers(self) -> list[StudyIdentifier]:
        return self._identifiers_scoped_by_type("regulator")

    def registry_identifiers(self) -> list[StudyIdentifier]:
        return self._identifiers_scoped_by_type("registry")

    # ---- documents ----------------------------------------------------------

    def documents(self, document_map: DocumentMap) -> list[DocumentInfo]:
        return [document_map[x] for x in self.documentVersionIds]

    def study_document_version(
        self, template: str, document_map: DocumentMap
    ) -> StudyDefinitionDocumentVersion | None:
        for info in self.documents(document_map):
            if info["document"].templateName.upper() == template.upper():
                return info["version"]
        return None

    def to_html(self, template: str, document_map: DocumentMap) -> str | None:
        version = self.study_document_version(template, document_map)
        return version and version.to_html(self.narrative_content_item_map())

    # ---- safety reporting ---------------------------------------------------

    def safety_event_reporting(self) -> list[dict[str, BaseCode | str | None]]:
        """The M11 9.2 reporting table rows, in order (GitHub 109). Each row is
        a dict with the assembler input's names: ``event_type`` is the code,
        the rest are text, "" when not stated."""
        rows = []
        for ext in self.extensionAttributes:
            if ext.url != SER_EXT_URL or ext.valueExtensionClass is None:
                continue
            columns = {x.url: x for x in ext.valueExtensionClass.extensionAttributes}
            event_type = columns.get(SERT_EXT_URL)
            result = {"event_type": event_type.valueCode if event_type else None}
            for name, url in SER_TEXT_URLS.items():
                column = columns.get(url)
                result[name] = (column.valueString if column else None) or ""
            rows.append(result)
        return rows

    # ---- by id --------------------------------------------------------------

    def organization(self, id: str) -> Organization | None:
        return next((x for x in self.organizations if x.id == id), None)

    def criterion_item(self, id: str) -> EligibilityCriterionItem | None:
        return next((x for x in self.eligibilityCriterionItems if x.id == id), None)

    def intervention(self, id: str) -> StudyIntervention | None:
        return next((x for x in self.studyInterventions if x.id == id), None)

    def condition(self, id: str) -> Condition | None:
        return next((x for x in self.conditions if x.id == id), None)

    def find_study_design(self, id: str) -> StudyDesign | None:
        return next((x for x in self.studyDesigns if x.id == id), None)

    def role_map(self) -> dict[str, StudyRole]:
        return {x.id: x for x in self.roles}

    def organization_map(self) -> dict[str, Organization]:
        return {x.id: x for x in self.organizations}

    def eligibility_critieria_item_map(self) -> dict[str, EligibilityCriterionItem]:
        return {x.id: x for x in self.eligibilityCriterionItems}

    def narrative_content_item_map(self) -> dict[str, NarrativeContentItem]:
        return {x.id: x for x in self.narrativeContentItems}

    # ---- internals ----------------------------------------------------------

    def _extension_text(self, url: str, default: str | None = None) -> str | None:
        ext = self.get_extension(url)
        return ext.valueString if ext else default

    @staticmethod
    def _text(item: StudyIdentifier | StudyTitle | None) -> str:
        return item.text if item else ""

    @staticmethod
    def _name(org: Organization | None) -> str:
        return org.name if org else ""

    @staticmethod
    def _label(org: Organization | None) -> str | None:
        return org.label if org else ""

    @staticmethod
    def _label_name(org: Organization | None) -> str:
        return org.label_name() if org else ""

    @staticmethod
    def _address(org: Organization | None) -> str | None:
        return org.legalAddress.text if org and org.legalAddress else ""

    def _role(self, name: str) -> StudyRole | None:
        """The first role with this name in ``codes.ROLE``."""
        return next((x for x in self.roles if x.code.code == codes.ROLE[name]), None)

    def _organizations_with_role(self, name: str) -> list[Organization]:
        role = self._role(name)
        orgs = [self.organization(x) for x in role.organizationIds] if role else []
        return [org for org in orgs if org]

    def _first_organization_with_role(self, name: str) -> Organization | None:
        return next(iter(self._organizations_with_role(name)), None)

    def _first_person_with_role(self, name: str) -> AssignedPerson | None:
        role = self._role(name)
        return next(iter(role.assignedPersons), None) if role else None

    def _identifiers_of_type(self, name: str) -> list[StudyIdentifier]:
        """The identifiers with this type in ``codes.IDENTIFIER_TYPE``. The type
        is optional, so ``of_type`` can be None."""
        code, _ = codes.IDENTIFIER_TYPE[name]
        return [
            x
            for x in self.studyIdentifiers
            if (type_code := x.of_type()) and type_code.code == code
        ]

    def _identifier_of_type(self, name: str) -> StudyIdentifier | None:
        return next(iter(self._identifiers_of_type(name)), None)

    def _identifier_scoped_by(self, org_name: str) -> StudyIdentifier | None:
        for identifier in self.studyIdentifiers:
            org = self.organization(identifier.scopeId)
            if org and org.name.upper() == org_name:
                return identifier
        return None

    def _identifiers_scoped_by_type(self, name: str) -> list[StudyIdentifier]:
        """The identifiers given by an organization of this type in
        ``codes.ORGANIZATION``."""
        results = []
        for identifier in self.studyIdentifiers:
            org = self.organization(identifier.scopeId)
            if org and org.type.code == codes.ORGANIZATION[name]:
                results.append(identifier)
        return results
