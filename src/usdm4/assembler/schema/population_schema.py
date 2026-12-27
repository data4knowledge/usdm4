from typing import Literal

from usdm4.assembler.schema.input_model import InputModel


class CriterionInput(InputModel):
    """Structured eligibility criterion.

    Maps to ``EligibilityCriterion`` / ``EligibilityCriterionItem``:
    ``text`` is the criterion wording (required); ``identifier`` is the
    source numbering (e.g. "01", "5" — honoured verbatim so gaps in M11
    numbering, where deleted criteria are not reused, survive assembly);
    ``name`` / ``label`` / ``description`` override the generated
    defaults when supplied.
    """

    text: str
    identifier: str = ""
    name: str = ""
    label: str = ""
    description: str = ""


class InclusionExclusion(InputModel):
    """Criteria lists accepting either form per entry:

    - plain string — the criterion text, everything else generated
      (back-compat with the original ``list[str]`` shape);
    - ``CriterionInput`` dict — structured, with source identifiers.
    """

    inclusion: list[CriterionInput | str] = []
    exclusion: list[CriterionInput | str] = []


class DemographicsInput(InputModel):
    """Maps to PopulationDefinition fields: plannedAge (Range),
    plannedSex (list[Code]), includesHealthySubjects.

    ``sex`` drives ``plannedSex`` composition: ``"ALL"`` yields the two-entry
    list, ``"MALE"`` / ``"FEMALE"`` yield single-entry lists.

    ``age_min_unit`` / ``age_max_unit`` give a bound a unit of its own;
    without one, ``age_unit`` applies to it.
    """

    age_min: float | None = None
    age_max: float | None = None
    age_unit: str = "Years"
    age_min_unit: str = ""
    age_max_unit: str = ""
    sex: Literal["ALL", "MALE", "FEMALE"] = "ALL"
    healthy_volunteers: bool = False


class EnrollmentRange(InputModel):
    """A planned enrollment with an upper limit: "Maximum 300 participants" is
    ``{"maximum": 300}``, "200 to 300" has both. The model requires a lower
    limit, 0 when none is stated."""

    minimum: int = 0
    maximum: int


# A number is the target enrollment.
PlannedEnrollment = int | EnrollmentRange


class CohortInput(InputModel):
    """Maps to usdm4.api.population_definition.StudyCohort.

    Each free-text ``characteristic`` becomes a ``Characteristic``
    (``SyntaxTemplate``) object at assembly time, mirroring how
    ``EligibilityCriterion`` wraps inclusion/exclusion text.

    ``arm_names`` expresses cohort -> arm linkage by label-based reference into
    ``StudyDesignInput.arms[*].name``. The subset invariant is enforced at the
    ``AssemblerInput`` level (cohorts and arms live on sibling models).
    """

    name: str
    label: str = ""
    description: str = ""
    planned_enrollment: PlannedEnrollment | None = None
    characteristics: list[str] = []
    arm_names: list[str] = []
    # Cohort-level eligibility criteria (M11 maps criteria to population OR
    # cohort level). ``None`` means no cohort criteria — the cohort relies
    # on the population-level criteria alone.
    inclusion_exclusion: InclusionExclusion | None = None


class PopulationInput(InputModel):
    label: str = ""
    inclusion_exclusion: InclusionExclusion = InclusionExclusion()
    demographics: DemographicsInput = DemographicsInput()
    cohorts: list[CohortInput] = []
    planned_enrollment: PlannedEnrollment | None = None
