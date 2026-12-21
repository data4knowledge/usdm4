from pydantic import BaseModel, ConfigDict, Field


class AmendmentReasons(BaseModel):
    model_config = ConfigDict(strict=False)

    primary: str = ""
    # One reason as a string, or a list when there are several (GitHub 99).
    secondary: str | list[str] = ""


class SubstantialChange(BaseModel):
    model_config = ConfigDict(strict=False)

    substantial: bool = False
    reason: str = ""


class SafetyAndRights(BaseModel):
    model_config = ConfigDict(strict=False)

    safety: SubstantialChange = SubstantialChange()
    rights: SubstantialChange = SubstantialChange()


class ReliabilityAndRobustness(BaseModel):
    model_config = ConfigDict(strict=False)

    reliability: SubstantialChange = SubstantialChange()
    robustness: SubstantialChange = SubstantialChange()


class AmendmentImpact(BaseModel):
    model_config = ConfigDict(strict=False)

    safety_and_rights: SafetyAndRights = SafetyAndRights()
    reliability_and_robustness: ReliabilityAndRobustness = ReliabilityAndRobustness()


class AmendmentEnrollment(BaseModel):
    model_config = ConfigDict(strict=False)

    value: int | float | str = ""  # one decimal place for a percentage (GitHub 115)
    unit: str = ""


class AmendmentScope(BaseModel):
    model_config = ConfigDict(
        strict=False,
        populate_by_name=True,
    )

    global_: bool = Field(False, alias="global")
    unknown: list[str] = []
    countries: list[str] = []
    regions: list[str] = []
    sites: list[str] = []


class AmendmentChange(BaseModel):
    model_config = ConfigDict(strict=False)

    section: str = ""
    description: str = ""
    rationale: str = ""


class PriorAmendmentInput(BaseModel):
    """A prior amendment as M11 section 12.3 lists it (GitHub 112): its
    identifier, sponsor approval date, optional enrollment and its Overview
    of Changes rows. 12.3 states no reason, impact or scope for it."""

    model_config = ConfigDict(strict=False)

    identifier: str = ""
    approval_date: str = ""
    enrollment: AmendmentEnrollment | None = None
    changes: list[AmendmentChange] = []


class AmendmentsInput(BaseModel):
    model_config = ConfigDict(strict=False)

    identifier: str = ""
    summary: str = ""
    reasons: AmendmentReasons = AmendmentReasons()
    impact: AmendmentImpact = AmendmentImpact()
    enrollment: AmendmentEnrollment | None = None
    scope: AmendmentScope | None = None
    changes: list[AmendmentChange] = []
    # The prior amendments, most recent first (M11 12.3, GitHub 112).
    prior_amendments: list[PriorAmendmentInput] = []
    # Where the prior amendments' Overview of Changes can be found, when 12.3
    # gives a location in place of the tables (GitHub 114).
    prior_amendments_location: str = ""
