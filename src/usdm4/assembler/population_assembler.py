from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.schema.population_schema import (
    CohortInput,
    CriterionInput,
    DemographicsInput,
    EnrollmentRange,
    InclusionExclusion,
    PlannedEnrollment,
    PopulationInput,
)
from usdm4.builder.builder import Builder
from usdm4.api.population_definition import StudyDesignPopulation, StudyCohort
from usdm4.api.eligibility_criterion import (
    EligibilityCriterion,
    EligibilityCriterionItem,
)
from usdm4.api.quantity_range import Quantity, Range
from usdm4.api.characteristic import Characteristic
from usdm4.api.code import Code


class PopulationAssembler(BaseAssembler):
    """
    Builds the ``StudyDesignPopulation``, its cohorts and the eligibility
    criteria from a validated ``PopulationInput``.
    """

    MODULE = "usdm4.assembler.population_assembler.PopulationAssembler"
    # Open-ended age bounds, in years, for a Range missing one side (the
    # model requires both). Interim until the model allows an open Range.
    AGE_MIN_DEFAULT = 0
    AGE_MAX_DEFAULT = 200
    # ``plannedSex`` entries for each ``DemographicsInput.sex`` value.
    PLANNED_SEX = {
        "ALL": ("FEMALE", "MALE"),
        "MALE": ("MALE",),
        "FEMALE": ("FEMALE",),
    }

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the PopulationAssembler.

        Args:
            builder (Builder): The builder instance for creating USDM objects
            errors (Errors): Error handling instance for logging issues
        """
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self.clear()

    def clear(self):
        self._population = None
        self._cohorts: list[StudyCohort] = []
        self._ec_items: list[EligibilityCriterion] = []
        self._eci_items: list[EligibilityCriterionItem] = []
        self._raw_cohorts: list[CohortInput] = []
        # The items built for the population-level criteria, per category
        # ("INC" / "EXC") in input order, so another design's population can
        # share them (GitHub 108).
        self._shared_items: dict[str, list[EligibilityCriterionItem | None]] = {}

    def execute(
        self,
        data: PopulationInput,
        shared: "PopulationAssembler | None" = None,
        design_criteria: InclusionExclusion | None = None,
        design_prefix: str = "",
    ) -> None:
        """
        Processes population data and creates a StudyDesignPopulation object.

        Args:
            data (PopulationInput): The validated population.
            shared (PopulationAssembler | None): For a study with several
                designs (GitHub 108), another design's population assembler
                whose population-level criteria this one shares: the
                criteria here reference that assembler's criterion items
                instead of building new ones, so the text is held once at
                StudyVersion level. ``None`` builds the items.
            design_criteria (InclusionExclusion | None): Criteria for this
                design only, added after the shared ones in each category's
                chain.
            design_prefix (str): Prefix for the names of the design-only
                criteria, so they cannot collide with the shared ones.

        Returns:
            None: The created population is stored in ``self._population``;
            cohort objects and the input cohorts are additionally exposed so
            ``StudyDesignAssembler`` can complete the cohort→arm wiring.
        """
        try:
            population_criteria = self._ie(
                data.inclusion_exclusion,
                reuse=shared.shared_items if shared else None,
                record=True,
                extra=design_criteria,
                extra_prefix=design_prefix,
            )

            demographics = data.demographics
            includes_healthy = demographics.healthy_volunteers
            planned_sex = self._build_planned_sex(demographics)
            planned_age = self._build_planned_age(demographics)
            planned_enrollment = self._build_planned_enrollment(data)

            # Cohorts — keep the input so cohort→arm wiring (which needs
            # ``arm_names``, a field that does not survive onto the API
            # StudyCohort) can happen later in StudyDesignAssembler.
            self._raw_cohorts = data.cohorts
            self._cohorts = self._build_cohorts(data.cohorts, includes_healthy)

            params = {
                "name": self._label_to_name(data.label),
                "label": data.label,
                "description": "The study population, currently blank",
                "includesHealthySubjects": includes_healthy,
                "criterionIds": [x.id for x in population_criteria],
                "plannedSex": planned_sex,
                "plannedAge": planned_age,
                "plannedEnrollmentNumber": planned_enrollment,
                "cohorts": self._cohorts,
            }

            self._population = self._builder.create(StudyDesignPopulation, params)
        except Exception as e:
            self._errors.exception(
                "Failed during creation of population",
                e,
                KlassMethodLocation(self.MODULE, "execute"),
            )

    @property
    def population(self) -> StudyDesignPopulation:
        return self._population

    @property
    def criteria(self) -> list[EligibilityCriterion]:
        return self._ec_items

    @property
    def criteria_items(self) -> list[EligibilityCriterionItem]:
        """The items built here; items shared from another assembler are
        not repeated."""
        return self._eci_items

    @property
    def shared_items(self) -> dict[str, list[EligibilityCriterionItem | None]]:
        """The population-level criteria's items, per category, for
        another design to share."""
        return self._shared_items

    @property
    def cohorts(self) -> list[StudyCohort]:
        return self._cohorts

    @property
    def raw_cohorts(self) -> list[CohortInput]:
        """The input cohorts (preserving ``arm_names``).

        ``StudyCohort`` has no back-reference to arms, so cohort→arm wiring
        has to read the original input. ``StudyDesignAssembler`` consumes
        this to populate ``StudyArm.populationIds``.
        """
        return self._raw_cohorts

    # ------------------------------------------------------------------
    # Demographics → population fields
    # ------------------------------------------------------------------

    def _build_planned_sex(self, demographics: DemographicsInput) -> list[Code]:
        """Build the ``plannedSex`` list: both codes for ``"ALL"``, one for
        ``"MALE"`` / ``"FEMALE"``."""
        return [self._encoder.sex(sex) for sex in self.PLANNED_SEX[demographics.sex]]

    def _build_planned_age(self, demographics: DemographicsInput) -> Range | None:
        """Build ``plannedAge`` (``Range``) from ``age_min`` / ``age_max``.

        Returns ``None`` when neither bound is supplied. The model requires
        both ``minValue`` and ``maxValue`` on a ``Range``, so a missing bound
        is filled with an open-ended default and a warning is logged: no
        lower bound -> 0 years, no upper bound -> 200 years. Copying the
        supplied bound across (the old behaviour) turned "18 or over" into
        "exactly 18". Interim until the model allows an open-ended Range.
        """
        age_min, age_max = demographics.age_min, demographics.age_max
        if age_min is None and age_max is None:
            return None
        if age_min is None or age_max is None:
            default = self.AGE_MIN_DEFAULT if age_min is None else self.AGE_MAX_DEFAULT
            self._errors.warning(
                f"Planned age range partially supplied (min={age_min}, "
                f"max={age_max}); missing bound set to {default} years.",
                KlassMethodLocation(self.MODULE, "_build_planned_age"),
            )
        unit = demographics.age_unit
        min_qty = self._age_quantity(age_min, unit, self.AGE_MIN_DEFAULT)
        max_qty = self._age_quantity(age_max, unit, self.AGE_MAX_DEFAULT)
        if min_qty is None or max_qty is None:
            return None
        return self._builder.create(
            Range,
            {
                "minValue": min_qty,
                "maxValue": max_qty,
                "isApproximate": False,
            },
        )

    def _age_quantity(
        self, value: float | None, unit: str, default: int
    ) -> Quantity | None:
        """One age bound; a missing one is ``default``, in years.

        Each bound gets its own unit Code + AliasCode. Sharing one between
        min and max produces the same ``id`` at both paths, which DDF00083 /
        CORE-001015 flag as a uniqueness violation.
        """
        if value is None:
            value, unit = default, "Years"
        unit_alias = self._builder.alias_code(self._encoder.age_unit(unit))
        return self._builder.create(
            Quantity, {"value": float(value), "unit": unit_alias}
        )

    def _build_planned_enrollment(
        self, data: PopulationInput
    ) -> Quantity | Range | None:
        """Build the overall ``plannedEnrollmentNumber``.

        Explicit ``planned_enrollment`` wins; otherwise sum the per-cohort
        planned enrollment values. ``None`` is returned if neither source
        has a number so the field degrades rather than emitting a bogus
        zero.
        """
        total = data.planned_enrollment
        if total is None:
            total = self._total_enrollment(
                [
                    cohort.planned_enrollment
                    for cohort in data.cohorts
                    if cohort.planned_enrollment is not None
                ]
            )
        return self._planned_enrollment(total)

    @staticmethod
    def _total_enrollment(
        planned: list[PlannedEnrollment],
    ) -> PlannedEnrollment | None:
        """The sum: a range when any of them is one, a target then counting
        towards both limits."""
        if not planned:
            return None
        minimum = maximum = 0
        for item in planned:
            limits = isinstance(item, EnrollmentRange)
            minimum += item.minimum if limits else item
            maximum += item.maximum if limits else item
        if any(isinstance(item, EnrollmentRange) for item in planned):
            return EnrollmentRange(minimum=minimum, maximum=maximum)
        return maximum

    def _planned_enrollment(
        self, planned: PlannedEnrollment | None
    ) -> Quantity | Range | None:
        """A target is a ``Quantity``, an enrollment with an upper limit a
        ``Range``; neither has a unit (DDF00234)."""
        if planned is None:
            return None
        if isinstance(planned, EnrollmentRange):
            return self._builder.create(
                Range,
                {
                    "minValue": self._enrollment_quantity(planned.minimum),
                    "maxValue": self._enrollment_quantity(planned.maximum),
                    "isApproximate": False,
                },
            )
        return self._enrollment_quantity(planned)

    def _enrollment_quantity(self, value: int) -> Quantity | None:
        return self._builder.create(Quantity, {"value": float(value), "unit": None})

    # ------------------------------------------------------------------
    # Cohorts
    # ------------------------------------------------------------------

    def _build_cohorts(
        self, cohorts: list[CohortInput], parent_includes_healthy: bool
    ) -> list[StudyCohort]:
        result: list[StudyCohort] = []
        for c in cohorts:
            name = c.name
            try:
                if not name:
                    self._errors.warning(
                        "Cohort is missing 'name'; skipping.",
                        KlassMethodLocation(self.MODULE, "_build_cohorts"),
                    )
                    continue
                characteristics = self._build_characteristics(name, c.characteristics)
                # Cohort-level criteria (M11 maps criteria to population OR
                # cohort level). Names are prefixed with the cohort name;
                # the objects join the design-wide registry, the ids attach
                # here only.
                cohort_criteria: list[EligibilityCriterion] = []
                if c.inclusion_exclusion is not None:
                    cohort_criteria = self._ie(
                        c.inclusion_exclusion,
                        prefix=f"{self._label_to_name(name)}-",
                    )
                cohort = self._builder.create(
                    StudyCohort,
                    {
                        "name": self._label_to_name(name),
                        "label": c.label or name,
                        "description": c.description,
                        "includesHealthySubjects": parent_includes_healthy,
                        "plannedEnrollmentNumber": self._planned_enrollment(
                            c.planned_enrollment
                        ),
                        "characteristics": characteristics,
                        "criterionIds": [x.id for x in cohort_criteria],
                    },
                )
                if cohort is not None:
                    result.append(cohort)
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of cohort '{name}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_cohorts"),
                )
        return result

    def _build_characteristics(
        self, cohort_name: str, texts: list[str]
    ) -> list[Characteristic]:
        result: list[Characteristic] = []
        for idx, text in enumerate(texts):
            try:
                ch = self._builder.create(
                    Characteristic,
                    {
                        "name": f"{self._label_to_name(cohort_name)}-CHAR-{idx + 1}",
                        "label": f"{cohort_name} characteristic {idx + 1}",
                        "description": "",
                        "text": text,
                    },
                )
                if ch is not None:
                    result.append(ch)
            except Exception as e:
                self._errors.exception(
                    "Failed during creation of characteristic for cohort "
                    f"'{cohort_name}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_characteristics"),
                )
        return result

    # ------------------------------------------------------------------
    # Inclusion / Exclusion
    # ------------------------------------------------------------------

    CATEGORIES = (
        ("inclusion", "C25532", "INCLUSION", "INC", "Inclusion"),
        ("exclusion", "C25370", "EXCLUSION", "EXC", "Exclusion"),
    )

    def _ie(
        self,
        criteria: InclusionExclusion,
        prefix: str = "",
        reuse: dict[str, list[EligibilityCriterionItem | None]] | None = None,
        record: bool = False,
        extra: InclusionExclusion | None = None,
        extra_prefix: str = "",
    ) -> list[EligibilityCriterion]:
        """Build both criteria categories; return the created criteria.

        ``prefix`` namespaces the generated names for cohort-level criteria
        (e.g. "COHORT-A-INC1") so they cannot collide with the population's
        "INC1"-style names. The return value lets callers wire
        ``criterionIds`` from exactly the criteria built here — the shared
        ``_ec_items`` registry holds population AND cohort criteria and
        must not be used for that.

        For a study with several designs (GitHub 108): ``reuse`` holds
        another design's items per category, which the criteria here
        reference instead of building their own; ``record`` keeps this
        call's items for another design to reuse; ``extra`` adds this
        design's own criteria (names prefixed ``extra_prefix``) after each
        category's shared ones, in one chain.
        """
        result: list[EligibilityCriterion] = []
        for key, code, decode, tag, label in self.CATEGORIES:
            items: list[EligibilityCriterionItem | None] = []
            batch = self._collection(
                getattr(criteria, key),
                code,
                decode,
                f"{prefix}{tag}",
                label,
                reuse=(reuse or {}).get(tag),
                items_out=items,
                link=extra is None,
            )
            if record:
                self._shared_items[tag] = items
            if extra is not None:
                batch += self._collection(
                    getattr(extra, key),
                    code,
                    decode,
                    f"{extra_prefix}{tag}",
                    label,
                    link=False,
                )
                self._builder.double_link(batch, "previousId", "nextId")
            result += batch
        return result

    def _collection(
        self,
        criteria: list[CriterionInput | str],
        code: str,
        decode: str,
        prefix: str,
        label: str,
        reuse: list[EligibilityCriterionItem | None] | None = None,
        items_out: list[EligibilityCriterionItem | None] | None = None,
        link: bool = True,
    ) -> list[EligibilityCriterion]:
        """Build criterion + item pairs from plain-string or structured input.

        Each entry is either the criterion text (legacy form — names,
        labels and identifiers are generated exactly as before) or a
        ``CriterionInput`` whose ``identifier`` / ``name`` /
        ``label`` / ``description`` override the generated defaults.
        Source identifiers are honoured verbatim — M11 numbering gaps
        (deleted criteria are not reused) must survive assembly.

        Criteria within the category are chained via ``previousId`` /
        ``nextId`` in input order (inclusion and exclusion form separate
        chains — they are independent ordered lists). ``link=False`` leaves
        the chaining to the caller.

        ``reuse`` (GitHub 108) holds items, by input position, to reference
        instead of building new ones; ``items_out`` receives each entry's
        item, ``None`` where none was made.
        """
        batch: list[EligibilityCriterion] = []
        for index, entry in enumerate(criteria):
            item = CriterionInput(text=entry) if isinstance(entry, str) else entry
            eci_item = None
            try:
                category = self._builder.cdisc_code(code, decode)
                custom_name = item.name.strip()
                ec_name = (
                    self._label_to_name(custom_name)
                    if custom_name
                    else f"{prefix}{index + 1}"
                )
                params = {
                    "name": f"{ec_name}-I" if custom_name else f"{prefix}-I{index + 1}",
                    "label": item.label or f"{label} item {index + 1} ",
                    "description": item.description,
                    "text": item.text,
                }
                reused = reuse[index] if reuse and index < len(reuse) else None
                if reused is not None:
                    eci_item = reused
                else:
                    eci_item = self._builder.create(EligibilityCriterionItem, params)
                    self._eci_items.append(eci_item)
                params = {
                    "name": ec_name,
                    "label": item.label or f"{label} criterion {index + 1} ",
                    "description": item.description,
                    "criterionItemId": eci_item.id,
                    "category": category,
                    "identifier": item.identifier or f"{index + 1}",
                }
                criterion = self._builder.create(EligibilityCriterion, params)
                self._ec_items.append(criterion)
                if criterion is not None:
                    batch.append(criterion)
            except Exception as e:
                location = KlassMethodLocation(self.MODULE, "_collection")
                self._errors.exception(
                    f"Failed during creation of criterion '{item.text}'", e, location
                )
            if items_out is not None:
                items_out.append(eci_item)
        # Chain the category's criteria in input order; a single criterion
        # ends up with both ends null, matching double_link semantics.
        if link:
            self._builder.double_link(batch, "previousId", "nextId")
        return batch
