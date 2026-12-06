from pydantic import BaseModel, ConfigDict


class Titles(BaseModel):
    model_config = ConfigDict(strict=False)

    brief: str = ""
    official: str = ""
    public: str = ""
    scientific: str = ""
    acronym: str = ""


class Address(BaseModel):
    model_config = ConfigDict(strict=False)

    lines: list[str] = []
    city: str = ""
    district: str = ""
    state: str = ""
    postalCode: str = ""
    country: str = ""


class NonStandardOrganization(BaseModel):
    model_config = ConfigDict(strict=False)

    type: str
    role: str | None = None
    name: str = ""
    description: str = ""
    label: str = ""
    identifier: str = ""
    identifierScheme: str = ""
    legalAddress: Address | None = None


class IdentifierScope(BaseModel):
    model_config = ConfigDict(strict=False)

    standard: str | None = None
    non_standard: NonStandardOrganization | None = None


class StudyIdentifier(BaseModel):
    model_config = ConfigDict(strict=False)

    identifier: str
    scope: IdentifierScope


class RoleOrganization(BaseModel):
    model_config = ConfigDict(strict=False)

    name: str = ""
    address: Address | None = None


class MedicalExpert(BaseModel):
    model_config = ConfigDict(strict=False)

    name: str | None = None
    reference: list[str] | None = None


class SponsorSignatory(BaseModel):
    """The M11 Title Page Sponsor Signatory entry, decoded: a signatory (name,
    optional job title) or the location where the signatory information can be
    found (GitHub 113). Never both."""

    model_config = ConfigDict(strict=False)

    name: str | None = None
    job_title: str | None = None
    reference: list[str] | None = None


class OtherIdentification(BaseModel):
    model_config = ConfigDict(strict=False)

    medical_expert: MedicalExpert | None = None
    sponsor_signatory: SponsorSignatory | None = None
    compound_names: str | None = None
    compound_codes: str | None = None


class IdentificationInput(BaseModel):
    model_config = ConfigDict(strict=False)

    titles: Titles = Titles()
    identifiers: list[StudyIdentifier] = []
    # One organization, or a list when the role repeats (GitHub 100).
    roles: dict[str, RoleOrganization | list[RoleOrganization] | None] = {}
    other: OtherIdentification = OtherIdentification()
