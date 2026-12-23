from usdm4.assembler.schema.input_model import InputModel


class Titles(InputModel):
    brief: str = ""
    official: str = ""
    public: str = ""
    scientific: str = ""
    acronym: str = ""


class Address(InputModel):
    lines: list[str] = []
    city: str = ""
    district: str = ""
    state: str = ""
    postalCode: str = ""
    country: str = ""


class NonStandardOrganization(InputModel):
    type: str
    role: str | None = None
    name: str = ""
    description: str = ""
    label: str = ""
    identifier: str = ""
    identifierScheme: str = ""
    legalAddress: Address | None = None


class IdentifierScope(InputModel):
    standard: str | None = None
    non_standard: NonStandardOrganization | None = None


class StudyIdentifier(InputModel):
    identifier: str
    scope: IdentifierScope


class RoleOrganization(InputModel):
    name: str = ""
    address: Address | None = None


class MedicalExpert(InputModel):
    name: str | None = None
    reference: list[str] | None = None


class SponsorSignatory(InputModel):
    """The M11 Title Page Sponsor Signatory entry, decoded: a signatory (name,
    optional job title) or the location where the signatory information can be
    found (GitHub 113). Never both."""

    name: str | None = None
    job_title: str | None = None
    reference: list[str] | None = None


class OtherIdentification(InputModel):
    medical_expert: MedicalExpert | None = None
    sponsor_signatory: SponsorSignatory | None = None
    compound_names: str | None = None
    compound_codes: str | None = None


class IdentificationInput(InputModel):
    titles: Titles = Titles()
    identifiers: list[StudyIdentifier] = []
    # One organization, or a list when the role repeats (GitHub 100).
    roles: dict[str, RoleOrganization | list[RoleOrganization] | None] = {}
    other: OtherIdentification = OtherIdentification()
