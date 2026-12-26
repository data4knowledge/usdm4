from typing import Annotated

from pydantic import BeforeValidator, ConfigDict, Field

from usdm4.assembler.schema.input_model import InputModel, as_list


class AmendmentReasons(InputModel):
    primary: str = ""
    # One reason as a string, or a list when there are several (GitHub 99).
    secondary: str | list[str] = ""


class SubstantialChange(InputModel):
    substantial: bool = False
    reason: str = ""


class SafetyAndRights(InputModel):
    safety: SubstantialChange = SubstantialChange()
    rights: SubstantialChange = SubstantialChange()


class ReliabilityAndRobustness(InputModel):
    reliability: SubstantialChange = SubstantialChange()
    robustness: SubstantialChange = SubstantialChange()


class AmendmentImpact(InputModel):
    safety_and_rights: SafetyAndRights = SafetyAndRights()
    reliability_and_robustness: ReliabilityAndRobustness = ReliabilityAndRobustness()


class AmendmentEnrollment(InputModel):
    """The participants enrolled when the amendment was made.

    ``cohort`` names the cohort enrolled, as given in the population's
    ``cohorts``. Without it the enrollment is for the amendment's scope.
    """

    value: int | float | str = ""  # one decimal place for a percentage (GitHub 115)
    unit: str = ""
    cohort: str = ""


# One enrollment, or a list when it is stated by cohort.
Enrollments = Annotated[list[AmendmentEnrollment], BeforeValidator(as_list)]


class AmendmentScope(InputModel):
    model_config = ConfigDict(populate_by_name=True)

    global_: bool = Field(False, alias="global")
    unknown: list[str] = []
    countries: list[str] = []
    regions: list[str] = []
    sites: list[str] = []


class AmendmentChange(InputModel):
    section: str = ""
    description: str = ""
    rationale: str = ""


class PriorAmendmentInput(InputModel):
    """A prior amendment as M11 section 12.3 lists it (GitHub 112): its
    identifier, sponsor approval date, optional enrollment and its Overview
    of Changes rows. 12.3 states no reason, impact or scope for it."""

    identifier: str = ""
    approval_date: str = ""
    enrollment: Enrollments = []
    changes: list[AmendmentChange] = []


class AmendmentsInput(InputModel):
    identifier: str = ""
    summary: str = ""
    reasons: AmendmentReasons = AmendmentReasons()
    impact: AmendmentImpact = AmendmentImpact()
    enrollment: Enrollments = []
    scope: AmendmentScope | None = None
    changes: list[AmendmentChange] = []
    # The prior amendments, most recent first (M11 12.3, GitHub 112).
    prior_amendments: list[PriorAmendmentInput] = []
    # Where the prior amendments' Overview of Changes can be found, when 12.3
    # gives a location in place of the tables (GitHub 114).
    prior_amendments_location: str = ""
