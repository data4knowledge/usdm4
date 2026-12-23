from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.schema.identification_schema import (
    Address as AddressInput,
    IdentificationInput,
    MedicalExpert,
    NonStandardOrganization,
    RoleOrganization,
    SponsorSignatory,
    StudyIdentifier as StudyIdentifierInput,
    Titles,
)
from usdm4.builder.builder import Builder
from usdm4.api.address import Address
from usdm4.api.organization import Organization
from usdm4.api.identifier import StudyIdentifier, SIT_EXT_URL, ExtensionAttribute
from usdm4.api.study_title import StudyTitle
from usdm4.api.study_role import StudyRole
from usdm4.api.code import Code
from usdm4.api.assigned_person import AssignedPerson
from usdm4.api.person_name import PersonName
from usdm4.api.extensions_d4k import APCD_EXT_URL
from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation


class IdentificationAssembler(BaseAssembler):
    """
    Builds the study titles, identifiers, organizations and roles from a
    validated ``IdentificationInput``. An identifier's organization is either
    a predefined one (``STANDARD_ORGS``) or described in the input.
    """

    MODULE = "usdm4.assembler.identification_assembler.IdentificationAssembler"

    TITLE_TYPES = [
        "brief",
        "official",
        "public",
        "scientific",
        "acronym",
    ]

    ROLE_CODES = {
        "co-sponsor": {"code": "C215669", "decode": "Co-Sponsor"},
        "manufacturer": {"code": "C25392", "decode": "Manufacturer"},
        "investigator": {"code": "C25936", "decode": "Investigator"},
        "pharmacovigilance": {"code": "C215673", "decode": "Pharmacovigilance"},
        "project manager": {"code": "C51851", "decode": "Project Manager"},
        "local sponsor": {"code": "C215670", "decode": "Local Sponsor"},
        "laboratory": {"code": "C37984", "decode": "Laboratory"},
        "study subject": {"code": "C41189", "decode": "Study Subject"},
        "medical expert": {"code": "C51876", "decode": "Medical Expert"},
        # An extra code in the extensible study role codelist, NCIt "Signed
        # By" (tools/extra_ct.yaml), until a signatory role term is
        # published (GitHub 113).
        "sponsor signatory": {"code": "C125891", "decode": "Signed By"},
        "statistician": {"code": "C51877", "decode": "Statistician"},
        "idmc": {"code": "C142578", "decode": "Independent Data Monitoring Committee"},
        "care provider": {"code": "C17445", "decode": "Care Provider"},
        "principal investigator": {
            "code": "C19924",
            "decode": "Principal Investigator",
        },
        "outcomes assessor": {"code": "C207599", "decode": "Outcomes Assessor"},
        "dec": {"code": "C215671", "decode": "Dose Escalation Committee"},
        "clinical trial physician": {
            "code": "C215672",
            "decode": "Clinical Trial Physician",
        },
        "sponsor": {"code": "C70793", "decode": "Sponsor"},
        "adjudication committee": {
            "code": "C78726",
            "decode": "Adjudication Committee",
        },
        "study site": {"code": "C80403", "decode": "Study Site"},
        "dsmb": {"code": "C142489", "decode": "Data Safety Monitoring Board"},
        "regulatory agency": {"code": "C188863", "decode": "Regulatory Agency"},
        "contract research": {"code": "C215662", "decode": "Contract Research"},
    }

    # Templates: the party's name (as the label) and address are filled in.
    ROLE_ORGS: dict[str, NonStandardOrganization] = {
        "co_sponsor": NonStandardOrganization(
            type="pharma",
            role="co-sponsor",
            description="The co-sponsor organization",
            identifier="Not known",
            identifierScheme="Not known",
        ),
        "local_sponsor": NonStandardOrganization(
            type="pharma",
            role="local sponsor",
            description="The local sponsor organization",
            identifier="Not known",
            identifierScheme="Not known",
        ),
        "device_manufacturer": NonStandardOrganization(
            type="medical_device",
            role="manufacturer",
            description="The medical device manufacturer",
            identifier="Not known",
            identifierScheme="Not known",
        ),
    }

    TITLE_CODES = {
        "brief": {"code": "C207615", "decode": "Brief Study Title"},
        "official": {"code": "C207616", "decode": "Official Study Title"},
        "public": {"code": "C207617", "decode": "Public Study Title"},
        "scientific": {"code": "C207618", "decode": "Scientific Study Title"},
        "acronym": {"code": "C207646", "decode": "Study Acronym"},
    }

    ORG_CODES = {
        "registry": {"code": "C93453", "decode": "Clinical Study Registry"},
        "regulator": {"code": "C188863", "decode": "Regulatory Agency"},
        "healthcare": {"code": "C21541", "decode": "Healthcare Facility"},
        "pharma": {"code": "C54149", "decode": "Pharmaceutical Company"},
        "lab": {"code": "C37984", "decode": "Laboratory"},
        "cro": {"code": "C54148", "decode": "Contract Research Organization"},
        "gov": {"code": "C199144", "decode": "Government Institute"},
        "academic": {"code": "C18240", "decode": "Academic Institution"},
        "medical_device": {"code": "C215661", "decode": "Medical Device Company"},
        "unknown": {"code": "C17998", "decode": "Unknown"},
    }

    IDENTIFIER_CODES = {
        "nct": {"code": "C172240", "decode": "Clinicaltrials.gov Identifier"},
        "jrct": {
            "code": "C218687",
            "decode": "Japan Registry for Clinical Trials Number",
        },
        "nmpa": {"code": "C218688", "decode": "NMPA IND Number"},
        "other": {
            "code": "C218690",
            "decode": "Other Regulatory or Clinical Trial Identifier",
        },
        "who": {"code": "C218689", "decode": "WHO/UTN Number"},
        "ema": {"code": "C218684", "decode": "EU Clinical Trial Register Number"},
        "fda-ind": {
            "code": "C218685",
            "decode": "US FDA Investigational New Drug Application Number",
        },
        "fda-ide": {
            "code": "C218686",
            "decode": "US FDA Investigational Device Exemption Application Number",
        },
    }

    FDA = NonStandardOrganization(
        type="regulator",
        role="regulatory agency",
        name="FDA",
        label="Food and Drug Administration",
        identifier="FDA",
        description="The US medicines regulator",
        identifierScheme="Health and Human Services, US Government",
        legalAddress=AddressInput(
            lines=["10903 New Hampshire Ave"],
            city="Silver Spring",
            state="MD",
            postalCode="20903",
            country="USA",
        ),
    )

    STANDARD_ORGS: dict[str, NonStandardOrganization] = {
        "nct": NonStandardOrganization(
            type="registry",
            name="CT.GOV",
            label="ClinicalTrials.gov",
            description="The US clinical trials registry",
            identifier="ClinicalTrials.gov",
            identifierScheme="National Institute of Health, US Government",
            legalAddress=AddressInput(
                lines=["National Library of Medicine", "8600 Rockville Pike"],
                city="Bethesda",
                state="MD",
                postalCode="20894",
                country="USA",
            ),
        ),
        "ema": NonStandardOrganization(
            type="regulator",
            role="regulatory agency",
            name="EMA",
            label="European Medicines Agency",
            description="The European medicines regulator",
            identifier="EMA",
            identifierScheme="European Union",
            legalAddress=AddressInput(
                lines=["Domenico Scarlattilaan 6"],
                city="Amsterdam",
                postalCode="1083 HS",
                country="NL",
            ),
        ),
        "fda-ind": FDA,
        "fda-ide": FDA,
        "jrct": NonStandardOrganization(
            type="registry",
            name="jRCT",
            label="Japan Registry of Clinical Trials",
            identifier="JRCT",
            description="The Japanese clinical trial registry",
            identifierScheme="Ministry of Health, Labour and Welfare of Japan",
            legalAddress=AddressInput(
                lines=["1-2-2 Kasumigaseki"],
                city="Tokyo",
                district="Chiyoda",
                country="JPN",
            ),
        ),
        "nmpa": NonStandardOrganization(
            type="regulator",
            role="regulatory agency",
            name="NMPA",
            label="National Medical Products Administration",
            identifier="NMPA",
            description="The Chinese medicines regulator",
            identifierScheme="People's Republic of China Government",
            legalAddress=AddressInput(
                lines=["No. 1 Beiluyuan", "Zhanlan Road"],
                city="Beijing",
                district="Xicheng District",
                postalCode="100037",
                country="CHN",
            ),
        ),
        "who": NonStandardOrganization(
            type="registry",
            name="WHO UTN",
            label="WHO Registry of Clinical Trials",
            identifier="WHO UTN",
            description="The WHO clinical trial registry",
            identifierScheme="United Nations",
            legalAddress=AddressInput(
                lines=["20 Avenue Appia"],
                city="Geneva",
                district="27",
                postalCode="CH-1211",
                country="CHE",
            ),
        ),
        # Fallback organisation for identifiers the upstream extractor
        # couldn't classify into a known registry/regulator. Lets the
        # assembler preserve the identifier value without fabricating an
        # address. Keyed on "other" so it matches the sentinel used by
        # the extractor and the scope key of a non-standard organisation.
        "other": NonStandardOrganization(
            type="unknown",
            name="Unknown",
            label="Unknown Organization",
            identifier="Unknown",
            description="Unclassified identifier; source organisation unknown",
            identifierScheme="Unknown",
        ),
    }

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the IdentificationAssembler.

        Args:
            builder (Builder): The builder instance for creating USDM objects
            errors (Errors): Error handling instance for logging issues
        """
        super().__init__(builder, errors)
        self.clear()

    def clear(self):
        self._titles: list[StudyTitle] = []
        self._organizations: list[Organization] = []
        self._identifiers: list[StudyIdentifier] = []
        self._roles: list[StudyRole] = []
        self._sponsor_signatory_location: str | None = None
        self._compound_names: str | None = None
        self._compound_codes: str | None = None
        self._medical_expert_contact_details_location: str | None = None

    def execute(self, data: IdentificationInput) -> None:
        """
        Build everything that identifies the study.

        The identifiers come before the roles and the sponsor signatory: the
        organization of the protocol identifier is the sponsor.

        Args:
            data (IdentificationInput): The validated identification.
        """
        self._create_titles(data.titles)
        self._create_identifiers(data.identifiers)
        self._create_role_organizations(data.roles)
        self._medical_expert(data.other.medical_expert)
        self._sponsor_signatory(data.other.sponsor_signatory)
        self._compound_names = data.other.compound_names
        self._compound_codes = data.other.compound_codes

    @property
    def titles(self) -> list[StudyTitle]:
        return self._titles

    @property
    def organizations(self) -> list[Organization]:
        return self._organizations

    @property
    def identifiers(self) -> list[StudyIdentifier]:
        return self._identifiers

    @property
    def roles(self) -> list[StudyRole]:
        return self._roles

    @property
    def sponsor_signatory_location(self) -> str | None:
        return self._sponsor_signatory_location

    @property
    def compound_names(self) -> str | None:
        return self._compound_names

    @property
    def medical_expert_contact_details_location(self) -> str | None:
        return self._medical_expert_contact_details_location

    @property
    def compound_codes(self) -> str | None:
        return self._compound_codes

    def _create_titles(self, titles: Titles) -> None:
        """One ``StudyTitle`` per title with text. An empty title is not
        created: placeholder instances put unusable content into every USDM
        file, and cannot survive an Excel round trip (the importer rightly
        refuses to create a title from an empty cell)."""
        for type in self.TITLE_TYPES:
            text = getattr(titles, type)
            if not text.strip():
                self._errors.warning(
                    f"Title '{text}' of type '{type}' is not valid, ignored."
                )
                continue
            title = self._create_title(type, text)
            if title:
                self._titles.append(title)

    def _create_identifiers(self, identifiers: list[StudyIdentifierInput]) -> None:
        """One ``StudyIdentifier`` per entry, scoped by its organization.

        Entries whose organizations have the same name share it (two "other"
        identifiers, or fda-ind and fda-ide): the builder rejects a second
        one with that name.
        """
        by_name: dict[str, Organization] = {}
        for entry in identifiers:
            location = KlassMethodLocation(self.MODULE, "_create_identifiers")
            # A non-standard organization has the "other" identifier type
            scope = entry.scope.standard or "other"
            source = (
                self.STANDARD_ORGS.get(scope)
                if entry.scope.standard
                else entry.scope.non_standard
            )
            if source is None:
                self._errors.error(
                    f"No organization for identifier {entry.identifier} "
                    f"with scope '{scope}'",
                    location,
                )
                continue
            org = by_name.get(source.name)
            if org is None:
                org = self._create_organization(source)
                if org is None:
                    self._errors.error(
                        f"Failed to create organization for scope '{scope}'",
                        location,
                    )
                    continue
                self._organizations.append(org)
                by_name[source.name] = org
            identifier = self._create_identifier(scope, entry.identifier, org)
            if identifier:
                self._identifiers.append(identifier)
            else:
                self._errors.error(
                    f"Failed to create identifier {entry.identifier} "
                    f"with scope '{scope}'",
                    location,
                )

    def _create_role_organizations(
        self, roles: dict[str, RoleOrganization | list[RoleOrganization] | None]
    ) -> None:
        """The organizations of each role. A role with several shares one
        ``StudyRole`` (GitHub 100).

        The sponsor is not one of them, its organization comes from the
        protocol identifier. A role without a template in ``ROLE_ORGS`` is
        skipped with a warning.
        """
        for role, info in roles.items():
            location = KlassMethodLocation(self.MODULE, "_create_role_organizations")
            self._errors.debug(f"Processing {role}, {info}", location)
            if info is None:
                continue
            template = self.ROLE_ORGS.get(role.replace("-", "_"))
            if template is None:
                self._errors.warning(
                    f"Skipping role '{role}' — no template in ROLE_ORGS "
                    f"(sponsor is wired through the identifier scope)",
                    location,
                )
                continue
            study_role: StudyRole | None = None
            for party in info if isinstance(info, list) else [info]:
                source = template.model_copy(
                    update={
                        "label": party.name,
                        "legalAddress": party.address,
                        "role": None if study_role else template.role,
                    }
                )
                org = self._create_organization(source)
                if org is None:
                    self._errors.error(
                        f"Failed to create organization in {role}, {source}", location
                    )
                    continue
                self._errors.debug(f"Organization {org} in {role} created", location)
                self._organizations.append(org)
                if study_role:
                    study_role.organizationIds.append(org.id)
                else:
                    study_role = self._role_of(org)

    def _medical_expert(self, data: MedicalExpert | None) -> None:
        """M11 Title Page Medical Expert. A name: a Medical Expert role holding
        one AssignedPerson, the reference lines being that person's contact
        details (GitHub 119). Otherwise the reference lines are the location of
        the contact details."""
        if data is None:
            return
        if data.name:
            person = self._create_assigned_person(data.name, "Medical Expert")
            if person:
                self._add_contact_details(person, data.reference)
                self._assign_role("medical expert", person)
        elif data.reference:
            self._medical_expert_contact_details_location = "\n".join(data.reference)
        else:
            self._errors.warning(
                "No medical expert contact information detected",
                KlassMethodLocation(self.MODULE, "_medical_expert"),
            )

    def _create_address(self, address: AddressInput | None) -> Address | None:
        """The address, or ``None`` when it holds nothing."""
        if address is None:
            return None
        try:
            self._errors.debug(
                f"Creating address, source data: {address}",
                KlassMethodLocation(self.MODULE, "_create_address"),
            )
            params = address.model_dump()
            params["country"] = (
                self._builder.iso3166_code_or_decode(address.country)
                if address.country
                else None
            )
            if not any({**params, "lines": any(params["lines"])}.values()):
                return None
            addr: Address = self._builder.create(Address, params)
            addr.set_text()
            self._errors.info(
                f"Address set to {addr.text}",
                KlassMethodLocation(self.MODULE, "_create_address"),
            )
            return addr
        except Exception as e:
            self._errors.exception(
                "Failed to create address object",
                e,
                KlassMethodLocation(self.MODULE, "_create_address"),
            )
            return None

    def _create_organization(
        self, source: NonStandardOrganization
    ) -> Organization | None:
        """The organization, with its role when it has one. One without a name
        is named from its label."""
        try:
            address = self._create_address(source.legalAddress)
            role = self._create_role(source.role) if source.role else None
            org_type = self.ORG_CODES[source.type]
            org = self._builder.create(
                Organization,
                {
                    "name": source.name or self._label_to_name(source.label),
                    "label": source.label,
                    "type": self._builder.cdisc_code(
                        org_type["code"], org_type["decode"]
                    ),
                    "identifier": source.identifier,
                    "identifierScheme": source.identifierScheme,
                    "legalAddress": address,
                },
            )
            if role:
                role.organizationIds = [org.id]
            return org
        except Exception as e:
            self._errors.exception(
                "Failed during creation of organization",
                e,
                KlassMethodLocation(self.MODULE, "_create_organization"),
            )
            return None

    def _create_identifier(
        self, scope: str, identifier: str, org: Organization
    ) -> StudyIdentifier | None:
        try:
            type_code = self._identifier_type(scope)
            identifier = self._builder.create(
                StudyIdentifier,
                {
                    "text": identifier,
                    "scopeId": org.id,
                    "extensionAttributes": [type_code],
                },
            )
            return identifier
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of identifier '{identifier}' with scope "
                f"type '{scope}' and organisation {org}",
                e,
                KlassMethodLocation(self.MODULE, "_create_identifier"),
            )
            return None

    def _identifier_type(self, scope: str) -> ExtensionAttribute:
        entry = self.IDENTIFIER_CODES.get(scope, self.IDENTIFIER_CODES["other"])
        code: Code = self._builder.create(
            Code,
            {
                "code": entry["code"],
                "decode": entry["decode"],
                "codeSystem": "http://ncicb.nci.nih.gov/xml/owl/EVS/Thesaurus.owl",
                "codeSystemVersion": "25.12e",
            },
        )
        return self._builder.create(
            ExtensionAttribute,
            {
                "url": SIT_EXT_URL,
                "valueCode": self._base_code(code),
            },
        )

    def _create_title(self, type: str, text: str) -> StudyTitle | None:
        try:
            title_type = self._builder.cdisc_code(
                self.TITLE_CODES[type]["code"], self.TITLE_CODES[type]["decode"]
            )
            return self._builder.create(StudyTitle, {"text": text, "type": title_type})
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of title '{text}' of type '{type}'",
                e,
                KlassMethodLocation(self.MODULE, "_create_title"),
            )
            return None

    def _role_of(self, organization: Organization) -> StudyRole | None:
        return next(
            (x for x in self._roles if organization.id in x.organizationIds), None
        )

    def _create_role(self, type: str) -> StudyRole | None:
        try:
            role_type = self._builder.cdisc_code(
                self.ROLE_CODES[type]["code"], self.ROLE_CODES[type]["decode"]
            )
            index = len(self._roles)
            study_role: StudyRole = self._builder.create(
                StudyRole, {"name": f"ROLE_{index + 1}", "code": role_type}
            )
            if study_role:
                self._roles.append(study_role)
            return study_role
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of role of type '{type}'",
                e,
                KlassMethodLocation(self.MODULE, "_create_role"),
            )
            return None

    def _sponsor_signatory(self, data: SponsorSignatory | None) -> None:
        """M11 Title Page Sponsor Signatory (GitHub 113). A name: a Sponsor
        Signatory role holding one AssignedPerson whose organisation is the
        sponsor. The role names no organisation: a role references persons or
        organisations, not both (DDF00190). Otherwise the reference lines: the
        Sponsor Signatory Location. Never both."""
        if data is None:
            return
        if data.name:
            sponsor_id = self._sponsor_organization_id()
            if sponsor_id is None:
                self._errors.warning(
                    "No sponsor organization for the sponsor signatory",
                    KlassMethodLocation(self.MODULE, "_sponsor_signatory"),
                )
            person = self._create_assigned_person(
                data.name, data.job_title or "", sponsor_id
            )
            if person:
                self._assign_role("sponsor signatory", person)
        elif data.reference:
            self._sponsor_signatory_location = "\n".join(data.reference)
        else:
            self._errors.warning(
                "No sponsor signatory information detected",
                KlassMethodLocation(self.MODULE, "_sponsor_signatory"),
            )

    def _assign_role(self, type: str, person: AssignedPerson) -> None:
        role = self._create_role(type)
        if role:
            role.assignedPersons = [person]

    def _add_contact_details(
        self, person: AssignedPerson, lines: list[str] | None
    ) -> None:
        """The lines given after a person's name (address, phone, email), one per
        line, read back by ``AssignedPerson.contact_details()``."""
        if not lines:
            return
        ext: ExtensionAttribute = self._builder.create(
            ExtensionAttribute,
            {"url": APCD_EXT_URL, "valueString": "\n".join(lines)},
        )
        if ext:
            person.extensionAttributes.append(ext)

    def _sponsor_organization_id(self) -> str | None:
        role = next(
            (
                x
                for x in self._roles
                if x.code.code == self.ROLE_CODES["sponsor"]["code"]
            ),
            None,
        )
        return role.organizationIds[0] if role and role.organizationIds else None

    def _create_assigned_person(
        self, name: str, job_title: str, organization_id: str | None = None
    ) -> AssignedPerson | None:
        try:
            person_name: PersonName = self._builder.create(PersonName, {"text": name})
            ap: AssignedPerson = self._builder.create(
                AssignedPerson,
                {
                    "name": name,
                    "personName": person_name,
                    "jobTitle": job_title,
                    "organizationId": organization_id,
                },
            )
            return ap
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of assigned person '{name}'",
                e,
                KlassMethodLocation(self.MODULE, "_create_assigned_person"),
            )
            return None
