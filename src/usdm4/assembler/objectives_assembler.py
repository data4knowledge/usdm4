from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.schema.objectives_schema import (
    EndpointInput,
    EstimandInput,
    IntercurrentEventInput,
    ObjectiveInput,
    ObjectivesInput,
)
from usdm4.builder.builder import Builder
from usdm4.api.objective import Objective
from usdm4.api.endpoint import Endpoint
from usdm4.api.estimand import Estimand
from usdm4.api.intercurrent_event import IntercurrentEvent
from usdm4.api.analysis_population import AnalysisPopulation
from usdm4.api.population_definition import PopulationDefinition, StudyDesignPopulation
from usdm4.api.study_design import InterventionalStudyDesign
from usdm4.api.study_intervention import StudyIntervention


class ObjectivesAssembler(BaseAssembler):
    """
    Builds the objectives, endpoints, estimands, intercurrent events and
    analysis populations from a validated ``ObjectivesInput``, and places them
    on the study design.

    Runs after ``StudyDesignAssembler``: estimands refer to interventions, and
    analysis populations to the study population and its cohorts.
    """

    MODULE = "usdm4.assembler.objectives_assembler.ObjectivesAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the ObjectivesAssembler.

        Args:
            builder (Builder): The builder instance for creating USDM objects
            errors (Errors): Error handling instance for logging issues
        """
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self.clear()

    def clear(self):
        self._objectives: list[Objective] = []
        self._estimands: list[Estimand] = []
        self._analysis_populations: list[AnalysisPopulation] = []
        self._endpoints_by_name: dict[str, Endpoint] = {}

    def execute(
        self,
        data: ObjectivesInput,
        study_design: InterventionalStudyDesign | None,
        interventions: list[StudyIntervention],
    ) -> None:
        """
        Creates objectives, endpoints, estimands and analysis populations and
        places them on the study design.

        Args:
            data (ObjectivesInput): The validated objectives and estimands.
            study_design (InterventionalStudyDesign | None): The design they
                belong to, whose population and cohorts resolve
                ``population_subset_names``. ``None`` when it was not built:
                there is nothing to place them on, so nothing is built.
            interventions (list[StudyIntervention]): The design's
                interventions, which resolve ``treatment_names``.

        Returns:
            None: Results are placed on the study design and exposed via the
            ``objectives`` / ``estimands`` / ``analysis_populations``
            properties.
        """
        self.clear()
        if study_design is None:
            self._errors.warning(
                "No study design available; objectives not built",
                KlassMethodLocation(self.MODULE, "execute"),
            )
            return
        try:
            self._objectives = self._build_objectives(data.objectives)
            self._build_estimands(
                data.estimands, interventions, study_design.population
            )
            study_design.objectives = self._objectives
            study_design.estimands = self._estimands
            study_design.analysisPopulations = self._analysis_populations
        except Exception as e:
            self._errors.exception(
                "Failed during creation of objectives",
                e,
                KlassMethodLocation(self.MODULE, "execute"),
            )

    @property
    def objectives(self) -> list[Objective]:
        return self._objectives

    @property
    def estimands(self) -> list[Estimand]:
        return self._estimands

    @property
    def analysis_populations(self) -> list[AnalysisPopulation]:
        return self._analysis_populations

    # ------------------------------------------------------------------
    # Objectives + endpoints
    # ------------------------------------------------------------------

    def _build_objectives(self, items: list[ObjectiveInput]) -> list[Objective]:
        """Build one ``Objective`` (with nested ``Endpoint``s) per item.

        Names are taken from the input where present, generated
        (``OBJECTIVE-<n>`` / ``ENDPOINT-<n>-<m>``) where absent.
        """
        result: list[Objective] = []
        for index, item in enumerate(items, start=1):
            try:
                endpoints = self._build_endpoints(item.endpoints, index)
                params = {
                    "name": self._object_name(item, f"OBJECTIVE-{index}"),
                    "label": item.label,
                    "description": item.description,
                    "text": item.text,
                    "level": self._encoder.objective_level(item.level),
                    "endpoints": endpoints,
                }
                obj = self._builder.create(Objective, params)
                if obj is not None:
                    result.append(obj)
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of objective {index}",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_objectives"),
                )
        return result

    def _build_endpoints(
        self, items: list[EndpointInput], objective_index: int
    ) -> list[Endpoint]:
        """Build one ``Endpoint`` per item. Each is kept by the name the input
        gives it, which is how an estimand refers to it."""
        result: list[Endpoint] = []
        for index, item in enumerate(items, start=1):
            try:
                params = {
                    "name": item.name.strip() or f"ENDPOINT-{objective_index}-{index}",
                    "label": item.label,
                    "description": item.description,
                    "text": item.text,
                    "purpose": item.purpose,
                    "level": self._encoder.endpoint_level(item.level),
                }
                obj = self._builder.create(Endpoint, params)
                if obj is not None:
                    result.append(obj)
                    self._endpoints_by_name[item.name] = obj
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of endpoint {objective_index}-{index}",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_endpoints"),
                )
        return result

    # ------------------------------------------------------------------
    # Estimands + analysis populations
    # ------------------------------------------------------------------

    def _build_estimands(
        self,
        items: list[EstimandInput],
        interventions: list[StudyIntervention],
        population: StudyDesignPopulation,
    ) -> None:
        """Build one ``Estimand`` and its ``AnalysisPopulation`` per item. The
        analysis population is kept only when the estimand is built."""
        for index, item in enumerate(items, start=1):
            try:
                endpoint = self._endpoints_by_name.get(item.endpoint_name)
                if endpoint is None:
                    # Declared (ObjectivesInput checks that) but not built.
                    self._errors.warning(
                        f"Estimand {index} references unknown endpoint "
                        f"'{item.endpoint_name}'; skipping.",
                        KlassMethodLocation(self.MODULE, "_build_estimands"),
                    )
                    continue

                intervention_ids = self._resolve(
                    item.treatment_names, "intervention", index, interventions
                )
                analysis_population = self._build_analysis_population(
                    item, population, index
                )
                if analysis_population is None:
                    continue
                params = {
                    "name": self._object_name(item, f"ESTIMAND-{index}"),
                    "label": item.label,
                    "description": item.description,
                    "populationSummary": item.summary_measure,
                    "analysisPopulationId": analysis_population.id,
                    "interventionIds": intervention_ids,
                    "variableOfInterestId": endpoint.id,
                    "intercurrentEvents": self._build_intercurrent_events(
                        item.intercurrent_events, index
                    ),
                }
                obj = self._builder.create(Estimand, params)
                if obj is not None:
                    self._estimands.append(obj)
                    self._analysis_populations.append(analysis_population)
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of estimand {index}",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_estimands"),
                )

    def _build_analysis_population(
        self, item: EstimandInput, population: StudyDesignPopulation, index: int
    ) -> AnalysisPopulation | None:
        """One ``AnalysisPopulation`` per estimand.

        ``population_subset_names`` resolve against the cohorts, then the
        population itself; when empty, the analysis population subsets the
        whole study population.
        """
        try:
            subset_ids = (
                self._resolve(
                    item.population_subset_names,
                    "population subset",
                    index,
                    population.cohorts,
                    [population],
                )
                if item.population_subset_names
                else [population.id]
            )
            params = {
                "name": f"AP-{index}",
                "label": item.label,
                "description": "",
                "text": item.population_text,
                "subsetOfIds": subset_ids,
            }
            return self._builder.create(AnalysisPopulation, params)
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of analysis population {index}",
                e,
                KlassMethodLocation(self.MODULE, "_build_analysis_population"),
            )
            return None

    def _build_intercurrent_events(
        self, items: list[IntercurrentEventInput], estimand_index: int
    ) -> list[IntercurrentEvent]:
        result: list[IntercurrentEvent] = []
        for index, item in enumerate(items, start=1):
            try:
                params = {
                    "name": self._object_name(item, f"ICE-{estimand_index}-{index}"),
                    "label": item.label,
                    "description": item.description,
                    "text": item.text,
                    "strategy": item.strategy,
                }
                obj = self._builder.create(IntercurrentEvent, params)
                if obj is not None:
                    result.append(obj)
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of intercurrent event "
                    f"{estimand_index}-{index}",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_intercurrent_events"),
                )
        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _resolve(
        self,
        refs: list[str],
        kind: str,
        index: int,
        *groups: list[StudyIntervention] | list[PopulationDefinition],
    ) -> list[str]:
        """The ids of the objects an estimand refers to, each found in the
        first of ``groups`` that has it. A reference may be written as the
        object's name or its label, in any case. One that matches nothing is
        warned and skipped."""
        lookups = [self._by_name_and_label(group) for group in groups]
        ids: list[str] = []
        for ref in refs:
            matches = (
                lookup.get(key)
                for lookup in lookups
                for key in (self._label_to_name(ref), ref.upper())
            )
            target = next((match for match in matches if match), None)
            if target is None:
                self._errors.warning(
                    f"Estimand {index} references unknown {kind} "
                    f"'{ref}'; skipping reference.",
                    KlassMethodLocation(self.MODULE, "_resolve"),
                )
                continue
            ids.append(target.id)
        return ids

    @staticmethod
    def _by_name_and_label(
        objects: list[StudyIntervention] | list[PopulationDefinition],
    ) -> dict[str, StudyIntervention | PopulationDefinition]:
        """The objects by upper-case name and, where there is one, label."""
        result = {}
        for obj in objects:
            result[obj.name.upper()] = obj
            if obj.label:
                result[obj.label.upper()] = obj
        return result

    def _object_name(
        self,
        item: ObjectiveInput | EstimandInput | IntercurrentEventInput,
        generated: str,
    ) -> str:
        """The name from the input's name, or its label, or ``generated``."""
        text = item.name.strip() or item.label.strip()
        return self._label_to_name(text) if text else generated
