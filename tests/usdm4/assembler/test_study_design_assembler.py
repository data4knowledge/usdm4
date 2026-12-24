import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.files import PACKAGE_ROOT
from tests.usdm4.helpers.create_fails import create_fails
from usdm4.api.duration import Duration
from usdm4.api.study_arm import StudyArm
from usdm4.api.study_cell import StudyCell
from usdm4.api.study_element import StudyElement
from usdm4.api.study_epoch import StudyEpoch
from usdm4.api.study_intervention import StudyIntervention
from usdm4.assembler.study_design_assembler import StudyDesignAssembler
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.population_schema import PopulationInput
from usdm4.assembler.schema.study_design_schema import StudyDesignInput
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.builder.builder import Builder


def _data(**values) -> StudyDesignInput:
    """A study design input: a label, a rationale and a phase, then ``values``."""
    return StudyDesignInput.model_validate(
        {
            "label": "Test Study",
            "rationale": "Test rationale",
            "trial_phase": "Phase II",
            **values,
        }
    )


ARM = {"name": "Active", "type": "Experimental"}
CELL = {"arm": "Active", "epoch": "Treatment"}


def _warnings(errors: Errors) -> str:
    return str(errors.to_dict(Errors.WARNING))


@pytest.fixture(scope="module")
def builder():
    """Create a Builder instance for testing."""
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def errors():
    """Create an Errors instance for testing."""
    return Errors()


@pytest.fixture
def study_design_assembler(builder, errors):
    """Create a StudyDesignAssembler instance for testing."""
    # Clear the builder to avoid cross-reference conflicts
    builder.clear()
    return StudyDesignAssembler(builder, errors)


@pytest.fixture
def population_assembler(builder, errors):
    """A population assembler holding a population with four criteria."""
    assembler = PopulationAssembler(builder, errors)
    assembler.execute(
        PopulationInput(
            label="Test Population",
            inclusion_exclusion={
                "inclusion": ["Age >= 18 years", "Signed informed consent"],
                "exclusion": ["Pregnancy", "Severe medical condition"],
            },
        )
    )
    return assembler


@pytest.fixture
def timeline_assembler(builder, errors):
    """A timeline assembler that has built nothing."""
    return TimelineAssembler(builder, errors)


class TestStudyDesign:
    """The design built from a label, a rationale and a phase."""

    def test_nothing_built_before_execute(self, study_design_assembler):
        assert study_design_assembler.study_design is None
        assert study_design_assembler.study_interventions == []

    def test_minimal_input(
        self, study_design_assembler, population_assembler, timeline_assembler
    ):
        study_design_assembler.execute(
            _data(), population_assembler, timeline_assembler
        )
        design = study_design_assembler.study_design
        assert design.name == "TEST-STUDY"
        assert design.label == "Test Study"
        assert design.description == "A study design"
        assert design.rationale == "Test rationale"
        assert design.studyType.code == "C98388"
        assert design.studyPhase.standardCode.code == "C15601"
        assert design.arms == []
        assert design.studyCells == []
        assert design.elements == []
        assert design.objectives == []
        assert design.estimands == []
        assert design.analysisPopulations == []
        assert design.studyInterventionIds == []
        assert study_design_assembler.study_interventions == []

    def test_population_and_criteria_placed(
        self, study_design_assembler, population_assembler, timeline_assembler
    ):
        study_design_assembler.execute(
            _data(), population_assembler, timeline_assembler
        )
        design = study_design_assembler.study_design
        assert design.population == population_assembler.population
        assert design.eligibilityCriteria == population_assembler.criteria
        assert len(design.eligibilityCriteria) == 4

    def test_epochs_placed(
        self, study_design_assembler, population_assembler, timeline_with_epochs
    ):
        study_design_assembler.execute(
            _data(), population_assembler, timeline_with_epochs
        )
        design = study_design_assembler.study_design
        assert design.epochs == timeline_with_epochs.epochs
        assert design.encounters == []
        assert design.activities == []
        assert design.scheduleTimelines == []

    @pytest.mark.parametrize(
        "phase, code",
        [
            ("Phase I", "C15600"),
            ("Phase II", "C15601"),
            ("Phase III", "C15602"),
            ("Phase IV", "C15603"),
            ("Phase 1", "C15600"),
            ("Phase 2", "C15601"),
            ("Phase 3", "C15602"),
            ("Phase 4", "C15603"),
            ("I", "C15600"),
            ("II", "C15601"),
            ("III", "C15602"),
            ("IV", "C15603"),
            ("pHaSe Ii", "C15601"),
        ],
    )
    def test_phase(
        self,
        study_design_assembler,
        population_assembler,
        timeline_assembler,
        phase,
        code,
    ):
        study_design_assembler.execute(
            _data(trial_phase=phase), population_assembler, timeline_assembler
        )
        phase = study_design_assembler.study_design.studyPhase
        assert phase.standardCode.code == code

    @pytest.mark.parametrize("phase", ["Phase X", ""])
    def test_unknown_phase_is_not_applicable_with_a_warning(
        self,
        study_design_assembler,
        population_assembler,
        timeline_assembler,
        errors,
        phase,
    ):
        study_design_assembler.execute(
            _data(trial_phase=phase), population_assembler, timeline_assembler
        )
        design = study_design_assembler.study_design
        assert design.studyPhase.standardCode.code == "C48660"
        assert "Trial phase" in str(errors.to_dict(Errors.WARNING))

    @pytest.mark.parametrize(
        "text",
        [
            "Étude de Phase II avec caractères spéciaux 🇫🇷",
            "Special !@#$%^&*()_+-=[]{}|;':\",./<>?",
            "Line one\nline two\ttabbed",
            "12345",
            "A" * 10000,
        ],
    )
    def test_text_kept_as_given(
        self, study_design_assembler, population_assembler, timeline_assembler, text
    ):
        study_design_assembler.execute(
            _data(label=text, rationale=text), population_assembler, timeline_assembler
        )
        design = study_design_assembler.study_design
        assert design.label == text
        assert design.rationale == text

    def test_no_label_takes_a_default_name(
        self, study_design_assembler, population_assembler, timeline_assembler, errors
    ):
        """The name comes from the label, and a design must have one."""
        study_design_assembler.execute(
            _data(label=""), population_assembler, timeline_assembler
        )
        design = study_design_assembler.study_design
        assert (design.name, design.label) == ("STUDY-DESIGN", None)
        assert "No label stated; the name 'STUDY-DESIGN' is used" in [
            e["message"] for e in errors.to_dict(Errors.WARNING)
        ]

    def test_second_study_replaces_the_first(
        self, study_design_assembler, population_assembler, timeline_assembler
    ):
        study_design_assembler.execute(
            _data(label="First"), population_assembler, timeline_assembler
        )
        study_design_assembler.execute(
            _data(label="Second"), population_assembler, timeline_assembler
        )
        assert study_design_assembler.study_design.label == "Second"

    def test_clear(
        self, study_design_assembler, population_assembler, timeline_assembler
    ):
        study_design_assembler.execute(
            _data(
                interventions=[{"name": "DrugX"}],
                products=[{"name": "Tablet"}],
                devices=[{"name": "Pen"}],
                blinded_roles=["Participant"],
            ),
            population_assembler,
            timeline_assembler,
        )
        assert len(study_design_assembler.roles) == 1
        study_design_assembler.clear()
        assert study_design_assembler.study_design is None
        assert study_design_assembler.study_interventions == []
        assert study_design_assembler.administrable_products == []
        assert study_design_assembler.medical_devices == []
        assert study_design_assembler.roles == []


class TestNoStudyDesign:
    """Input or parts a design cannot be built from."""

    def test_population_not_built(
        self, study_design_assembler, builder, errors, timeline_assembler
    ):
        study_design_assembler.execute(
            _data(), PopulationAssembler(builder, errors), timeline_assembler
        )
        assert study_design_assembler.study_design is None

    def test_failure_logged(self, study_design_assembler, timeline_assembler, errors):
        study_design_assembler.execute(_data(), None, timeline_assembler)
        assert study_design_assembler.study_design is None
        assert "Failed during creation of study design" in str(
            errors.to_dict(Errors.ERROR)
        )


# ---------------------------------------------------------------------------
# Wiring: arms / interventions / elements / cells / cohorts
# ---------------------------------------------------------------------------


def _make_epoch(builder, label):
    """Build a StudyEpoch with the given label.

    TimelineAssembler's real epochs carry a 'Treatment Epoch' type; mirror
    that here without spinning up the full timeline so the test focuses on
    the study-design wiring, not on timeline assembly internals.
    """
    return builder.create(
        StudyEpoch,
        {
            "name": f"EPOCH-{label.upper()}",
            "label": label,
            "description": f"Epoch {label}",
            "type": builder.klass_and_attribute_value(
                StudyEpoch, "type", "Treatment Epoch"
            ),
        },
    )


@pytest.fixture
def timeline_with_epochs(builder, errors):
    """Timeline assembler with two real StudyEpoch objects for cell tests."""
    assembler = TimelineAssembler(builder, errors)
    assembler._epochs = [
        _make_epoch(builder, "Screening"),
        _make_epoch(builder, "Treatment"),
    ]
    assembler._encounters = []
    assembler._activities = []
    assembler._timelines = []
    return assembler


@pytest.fixture
def timeline_with_epoch(builder, errors):
    """Timeline assembler with one epoch, "Treatment"."""
    assembler = TimelineAssembler(builder, errors)
    assembler._epochs = [_make_epoch(builder, "Treatment")]
    return assembler


class TestStudyDesignAssemblerWiring:
    """Arms, interventions, elements and cells resolve to each other."""

    def test_multi_arm_multi_intervention(
        self, study_design_assembler, population_assembler, timeline_with_epochs
    ):
        """2 arms × 2 interventions × 2 cells resolve into the expected shape.

        Verifies: arms populated, interventions populated on the assembler
        (not on the design — they live on StudyVersion), studyInterventionIds
        reflect the built interventions, and the cells resolve arm / epoch /
        element references correctly.
        """
        data = StudyDesignInput.model_validate(
            {
                "label": "Multi-arm Study",
                "rationale": "Evaluate two interventions",
                "trial_phase": "Phase II",
                "intervention_model": "Parallel",
                "interventions": [
                    {
                        "name": "DrugX",
                        "type": "Drug",
                        "role": "Investigational Treatment",
                    },
                    {"name": "Placebo", "type": "Drug", "role": "Placebo Comparator"},
                ],
                "elements": [
                    {"name": "ElemX", "intervention_names": ["DrugX"]},
                    {"name": "ElemP", "intervention_names": ["Placebo"]},
                ],
                "arms": [
                    {"name": "Active", "type": "Experimental"},
                    {"name": "Control", "type": "Placebo Comparator"},
                ],
                "cells": [
                    {"arm": "Active", "epoch": "Treatment", "elements": ["ElemX"]},
                    {"arm": "Control", "epoch": "Treatment", "elements": ["ElemP"]},
                ],
            }
        )

        study_design_assembler.execute(data, population_assembler, timeline_with_epochs)

        study_design = study_design_assembler.study_design
        assert study_design is not None

        # Arms built and ordered as specified.
        assert len(study_design.arms) == 2
        assert [a.label for a in study_design.arms] == ["Active", "Control"]

        # Interventions live on the assembler (destined for StudyVersion),
        # and their ids appear on the design's studyInterventionIds.
        interventions = study_design_assembler.study_interventions
        assert len(interventions) == 2
        assert set(study_design.studyInterventionIds) == {i.id for i in interventions}

        # Role code for the Investigational Treatment intervention uses the
        # CDISC code pulled in through encoder.intervention_role().
        drug_x = next(i for i in interventions if i.label == "DrugX")
        assert drug_x.role.code == "C41161"  # Protocol Agent

        # Cells resolve arm + epoch + element references.
        assert len(study_design.studyCells) == 2
        active_cell = next(
            c for c in study_design.studyCells if c.armId == study_design.arms[0].id
        )
        assert active_cell.epochId == timeline_with_epochs.epochs[1].id  # Treatment
        assert len(active_cell.elementIds) == 1

    def test_intervention_model_from_input(
        self, study_design_assembler, population_assembler, timeline_with_epochs
    ):
        """intervention_model in the input overrides the default C82639."""
        data = StudyDesignInput.model_validate(
            {
                "label": "Crossover Study",
                "rationale": "rationale",
                "trial_phase": "Phase II",
                "intervention_model": "Crossover",
            }
        )

        study_design_assembler.execute(data, population_assembler, timeline_with_epochs)

        study_design = study_design_assembler.study_design
        # Encoder maps Crossover → C82637 (per CDISC CT C99076).
        assert study_design.model.code == "C82637"


class TestStudyDesignAssemblerModelProvenance:
    """``model`` is required and validated against C99076, so a design whose
    model was never stated still carries a real term. These cover the
    attribute that says which designs those are.

    Weighted to must-not-fire: a design whose model the caller DID state must
    carry no attribute at all, or every consumer reading it is misinformed in
    the damaging direction.
    """

    def _design(self, assembler, population, timeline, **extra):
        assembler.execute(_data(**extra), population, timeline)
        return assembler.study_design

    def _provenance(self, study_design):
        # The literal URL, not the constant: this asserts the value that goes
        # on the wire, so a renumbered extension fails here rather than
        # silently agreeing with itself.
        return [
            e
            for e in study_design.extensionAttributes
            if e.url == "www.d4k.dk/usdm/extensions/015"
        ]

    # ---- must not fire -------------------------------------------------

    @pytest.mark.parametrize(
        "stated, expected_code",
        [
            ("Crossover", "C82637"),
            ("Parallel", "C82639"),
            ("Single Group", "C82640"),
            ("Factorial", "C82638"),
            ("Sequential", "C142568"),
            ("parallel", "C82639"),
            ("  Crossover  ", "C82637"),
        ],
    )
    def test_a_decoded_model_carries_no_provenance(
        self,
        study_design_assembler,
        population_assembler,
        timeline_with_epochs,
        stated,
        expected_code,
    ):
        study_design = self._design(
            study_design_assembler,
            population_assembler,
            timeline_with_epochs,
            intervention_model=stated,
        )

        assert study_design.model.code == expected_code
        assert self._provenance(study_design) == []

    # ---- fires ---------------------------------------------------------

    def test_key_absent_is_recorded_as_not_supplied(
        self, study_design_assembler, population_assembler, timeline_with_epochs
    ):
        study_design = self._design(
            study_design_assembler, population_assembler, timeline_with_epochs
        )

        # The default itself is unchanged — the design stays valid against
        # DDF00216, which checks membership of C99076.
        assert study_design.model.code == "C82639"
        provenance = self._provenance(study_design)
        assert len(provenance) == 1
        assert provenance[0].valueString == StudyDesignAssembler.MODEL_NOT_SUPPLIED

    @pytest.mark.parametrize("stated", [None, "", "   "])
    def test_nothing_stated_is_recorded_as_not_supplied(
        self,
        study_design_assembler,
        population_assembler,
        timeline_with_epochs,
        stated,
    ):
        study_design = self._design(
            study_design_assembler,
            population_assembler,
            timeline_with_epochs,
            intervention_model=stated,
        )

        assert study_design.model.code == "C82639"
        provenance = self._provenance(study_design)
        assert len(provenance) == 1
        assert provenance[0].valueString == StudyDesignAssembler.MODEL_NOT_SUPPLIED

    @pytest.mark.parametrize("stated", ["Parallel Group", "SINGLE_GROUP", "Adaptive"])
    def test_a_stated_label_that_does_not_decode_carries_the_label(
        self,
        study_design_assembler,
        population_assembler,
        timeline_with_epochs,
        stated,
    ):
        """ "Said something we could not read" is not "said nothing"."""
        study_design = self._design(
            study_design_assembler,
            population_assembler,
            timeline_with_epochs,
            intervention_model=stated,
        )

        assert study_design.model.code == "C82639"
        provenance = self._provenance(study_design)
        assert len(provenance) == 1
        assert provenance[0].valueString == (
            StudyDesignAssembler.MODEL_NOT_DECODED + stated.strip()
        )
        assert stated.strip() in provenance[0].valueString

    def test_empty_cells_synthesises_arm_epoch_grid(
        self, study_design_assembler, population_assembler, timeline_with_epochs
    ):
        """When cells=[] but arms and epochs exist, build the full grid."""
        data = StudyDesignInput.model_validate(
            {
                "label": "Grid Synthesis",
                "rationale": "rationale",
                "trial_phase": "Phase II",
                "arms": [
                    {"name": "A1", "type": "Experimental"},
                    {"name": "A2", "type": "Experimental"},
                ],
                # cells omitted → synthesis kicks in
            }
        )

        study_design_assembler.execute(data, population_assembler, timeline_with_epochs)

        study_design = study_design_assembler.study_design
        # 2 arms × 2 epochs = 4 synthesised cells.
        assert len(study_design.studyCells) == 4
        # Every cell has an empty element list (synthesis has no element input).
        assert all(c.elementIds == [] for c in study_design.studyCells)
        # Every arm is paired with every epoch.
        arm_epoch_pairs = {(c.armId, c.epochId) for c in study_design.studyCells}
        expected = {
            (arm.id, epoch.id)
            for arm in study_design.arms
            for epoch in timeline_with_epochs.epochs
        }
        assert arm_epoch_pairs == expected

    def test_cohort_to_arm_wiring(
        self,
        study_design_assembler,
        builder,
        errors,
        timeline_with_epochs,
    ):
        """cohort.arm_names entries are resolved onto StudyArm.populationIds.

        Builds a population assembler with a cohort that references an arm
        by name, then runs StudyDesignAssembler and confirms the arm picks
        up the cohort's id in populationIds.
        """
        population_assembler = PopulationAssembler(builder, errors)
        population_data = {
            "label": "Pop",
            "inclusion_exclusion": {"inclusion": [], "exclusion": []},
            "cohorts": [
                {"name": "CohortA", "arm_names": ["Active"]},
            ],
        }
        population_assembler.execute(PopulationInput.model_validate(population_data))

        data = StudyDesignInput.model_validate(
            {
                "label": "Cohort Wiring Study",
                "rationale": "rationale",
                "trial_phase": "Phase II",
                "arms": [
                    {"name": "Active", "type": "Experimental"},
                    {"name": "Control", "type": "Placebo Comparator"},
                ],
            }
        )

        study_design_assembler.execute(data, population_assembler, timeline_with_epochs)

        study_design = study_design_assembler.study_design
        active = next(a for a in study_design.arms if a.label == "Active")
        control = next(a for a in study_design.arms if a.label == "Control")

        cohort = population_assembler.cohorts[0]
        assert active.populationIds == [cohort.id]
        assert control.populationIds == []

    def test_legacy_empty_payload_degrades_gracefully(
        self, study_design_assembler, population_assembler, timeline_with_epochs
    ):
        """Minimal input (no arms/interventions/cells) still produces a
        valid design — this is the back-compat contract with PR-31 callers.
        """
        data = StudyDesignInput.model_validate(
            {
                "label": "Legacy",
                "rationale": "rationale",
                "trial_phase": "Phase II",
            }
        )

        study_design_assembler.execute(data, population_assembler, timeline_with_epochs)

        study_design = study_design_assembler.study_design
        assert study_design is not None
        assert study_design.arms == []
        assert study_design.studyCells == []
        assert study_design.elements == []
        assert study_design.studyInterventionIds == []
        assert study_design_assembler.study_interventions == []


class TestReferences:
    """A reference to something that is not there is warned and left out."""

    def test_element_names_an_unknown_intervention(
        self, study_design_assembler, population_assembler, timeline_with_epoch, errors
    ):
        data = _data(
            interventions=[{"name": "DrugX"}],
            elements=[{"name": "ElemX", "intervention_names": ["DrugX", "Phantom"]}],
        )
        study_design_assembler.execute(data, population_assembler, timeline_with_epoch)
        assert study_design_assembler.study_design.elements[0].studyInterventionIds == [
            study_design_assembler.study_interventions[0].id
        ]
        assert (
            "Element 'ElemX' references intervention 'Phantom', which was not built; "
            "skipping reference."
        ) in _warnings(errors)

    @pytest.mark.parametrize(
        "cell, message",
        [
            (
                {"arm": "Phantom", "epoch": "Treatment"},
                "Cell references unknown arm 'Phantom'; skipping.",
            ),
            (
                {"arm": "Active", "epoch": "Phantom"},
                "Cell (Active, Phantom) references unknown epoch 'Phantom'; skipping.",
            ),
        ],
    )
    def test_cell_names_an_unknown_arm_or_epoch(
        self,
        study_design_assembler,
        population_assembler,
        timeline_with_epoch,
        errors,
        cell,
        message,
    ):
        data = _data(arms=[ARM], cells=[CELL, cell])
        study_design_assembler.execute(data, population_assembler, timeline_with_epoch)
        cells = study_design_assembler.study_design.studyCells
        assert len(cells) == 1
        assert cells[0].armId == study_design_assembler.study_design.arms[0].id
        assert message in _warnings(errors)

    def test_cell_names_an_element_that_was_not_built(
        self,
        study_design_assembler,
        population_assembler,
        timeline_with_epoch,
        builder,
        errors,
    ):
        data = _data(
            arms=[ARM],
            elements=[{"name": "Built"}, {"name": "Failed"}],
            cells=[{**CELL, "elements": ["Built", "Failed"]}],
        )
        with create_fails(builder, StudyElement, "FAILED", raises=False):
            study_design_assembler.execute(
                data, population_assembler, timeline_with_epoch
            )
        design = study_design_assembler.study_design
        assert design.studyCells[0].elementIds == [design.elements[0].id]
        assert (
            "Cell (Active, Treatment) references element 'Failed', which was not "
            "built; skipping reference."
        ) in _warnings(errors)

    def test_cohort_names_an_unknown_arm(
        self, study_design_assembler, builder, errors, timeline_with_epoch
    ):
        pa = PopulationAssembler(builder, errors)
        pa.execute(
            PopulationInput(
                label="Pop",
                cohorts=[{"name": "CohortA", "arm_names": ["Active", "Phantom"]}],
            )
        )
        study_design_assembler.execute(_data(arms=[ARM]), pa, timeline_with_epoch)
        assert study_design_assembler.study_design.arms[0].populationIds == [
            pa.cohorts[0].id
        ]
        assert (
            "Cohort 'CohortA' references unknown arm 'Phantom'; skipping reference."
        ) in _warnings(errors)

    def test_cohort_that_was_not_built_is_skipped(
        self, study_design_assembler, builder, errors, timeline_with_epoch
    ):
        """No cohort is built for an empty name."""
        pa = PopulationAssembler(builder, errors)
        pa.execute(
            PopulationInput(
                label="Pop",
                cohorts=[
                    {"name": "", "arm_names": ["Active"]},
                    {"name": "Real", "arm_names": ["Active"]},
                ],
            )
        )
        study_design_assembler.execute(_data(arms=[ARM]), pa, timeline_with_epoch)
        assert [c.name for c in pa.cohorts] == ["REAL"]
        assert study_design_assembler.study_design.arms[0].populationIds == [
            pa.cohorts[0].id
        ]


class TestArmEnrollment:
    """USDM has no enrollment on an arm."""

    WARNING = (
        "Arm 'Active' states a planned enrollment of 50, which a USDM arm cannot "
        "hold; not recorded. State it on the arm's cohort."
    )

    @pytest.mark.parametrize(
        "stated, warned", [({"planned_enrollment": 50}, True), ({}, False)]
    )
    def test_warned_when_stated(
        self,
        study_design_assembler,
        population_assembler,
        timeline_with_epoch,
        errors,
        stated,
        warned,
    ):
        errors.clear()
        study_design_assembler.execute(
            _data(arms=[{**ARM, **stated}]), population_assembler, timeline_with_epoch
        )
        assert len(study_design_assembler.study_design.arms) == 1
        assert (self.WARNING in _warnings(errors)) is warned


class TestFlatAdministration:
    """dose / route / frequency on the intervention make one administration."""

    def test_dose_route_and_frequency(
        self, study_design_assembler, population_assembler, timeline_with_epoch
    ):
        intervention = {
            "name": "DrugX",
            "dose": "10 mg",
            "route": "Oral",
            "frequency": "Daily",
        }
        study_design_assembler.execute(
            _data(interventions=[intervention]),
            population_assembler,
            timeline_with_epoch,
        )
        (administration,) = study_design_assembler.study_interventions[
            0
        ].administrations
        assert administration.dose.value == 10
        assert administration.route is not None
        assert administration.frequency is not None
        assert administration.duration is not None

    def test_route_only(
        self, study_design_assembler, population_assembler, timeline_with_epoch
    ):
        study_design_assembler.execute(
            _data(interventions=[{"name": "DrugX", "route": "Oral"}]),
            population_assembler,
            timeline_with_epoch,
        )
        (administration,) = study_design_assembler.study_interventions[
            0
        ].administrations
        assert administration.dose is None
        assert administration.route is not None
        assert administration.frequency is None

    def test_failure_logged(
        self,
        study_design_assembler,
        population_assembler,
        timeline_with_epoch,
        builder,
        errors,
    ):
        with create_fails(builder, Duration):
            study_design_assembler.execute(
                _data(interventions=[{"name": "DrugX", "route": "Oral"}]),
                population_assembler,
                timeline_with_epoch,
            )
        assert study_design_assembler.study_interventions[0].administrations == []
        assert "forced" in str(errors.to_dict(Errors.ERROR))


@pytest.mark.parametrize(
    "klass, values, attribute, message",
    [
        (
            StudyIntervention,
            {"interventions": [{"name": "DrugX"}]},
            "studyInterventionIds",
            "Failed during creation of intervention 'DrugX'",
        ),
        (
            StudyElement,
            {"elements": [{"name": "El1"}]},
            "elements",
            "Failed during creation of element 'El1'",
        ),
        (
            StudyArm,
            {"arms": [ARM]},
            "arms",
            "Failed during creation of arm 'Active'",
        ),
        (
            StudyCell,
            {"arms": [ARM], "cells": [CELL]},
            "studyCells",
            "Failed during creation of cell (Active, Treatment)",
        ),
    ],
)
def test_object_that_fails_is_logged_and_left_out(
    study_design_assembler,
    population_assembler,
    timeline_with_epoch,
    builder,
    errors,
    klass,
    values,
    attribute,
    message,
):
    with create_fails(builder, klass):
        study_design_assembler.execute(
            _data(**values), population_assembler, timeline_with_epoch
        )
    assert getattr(study_design_assembler.study_design, attribute) == []
    assert any(e["message"].startswith(message) for e in errors.to_dict(Errors.ERROR))


def test_a_default_cell_that_fails_is_left_out(
    study_design_assembler, population_assembler, timeline_with_epoch, builder
):
    with create_fails(builder, StudyCell, raises=False):
        study_design_assembler.execute(
            _data(arms=[ARM]), population_assembler, timeline_with_epoch
        )
    assert study_design_assembler.study_design.studyCells == []
