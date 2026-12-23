"""Branches of StudyDesignAssembler the scenario tests do not reach.

- An element naming an intervention that does not exist
- A cell naming an arm, epoch or element that does not exist or was not built
- A cohort naming an arm that does not exist, and a cohort that was not built
- Administrations from the flat dose / route / frequency fields
- An object of each kind that fails to build
"""

import os
import pathlib

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.create_fails import create_fails
from usdm4.api.duration import Duration
from usdm4.api.study_arm import StudyArm
from usdm4.api.study_cell import StudyCell
from usdm4.api.study_element import StudyElement
from usdm4.api.study_epoch import StudyEpoch
from usdm4.api.study_intervention import StudyIntervention
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.population_schema import PopulationInput
from usdm4.assembler.schema.study_design_schema import StudyDesignInput
from usdm4.assembler.study_design_assembler import StudyDesignAssembler
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.builder.builder import Builder


def _root_path():
    base = pathlib.Path(__file__).parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


ARM = {"name": "Active", "type": "Experimental"}
CELL = {"arm": "Active", "epoch": "Treatment"}


def _data(**values) -> StudyDesignInput:
    return StudyDesignInput(
        label="Design", rationale="r", trial_phase="Phase II", **values
    )


def _warnings(errors: Errors) -> str:
    return str(errors.to_dict(Errors.WARNING))


@pytest.fixture(scope="module")
def shared_builder():
    # Module-scoped: first CT lookup on a fresh Builder is expensive.
    return Builder(_root_path(), Errors())


@pytest.fixture
def builder(shared_builder):
    shared_builder.clear()
    return shared_builder


@pytest.fixture
def errors():
    return Errors()


@pytest.fixture
def population_assembler(builder, errors):
    pa = PopulationAssembler(builder, errors)
    pa.execute(PopulationInput(label="Pop"))
    return pa


@pytest.fixture
def timeline_with_epoch(builder, errors):
    ta = TimelineAssembler(builder, errors)
    ta._epochs = [
        builder.create(
            StudyEpoch,
            {
                "name": "EPOCH-TREATMENT",
                "label": "Treatment",
                "description": "Epoch Treatment",
                "type": builder.klass_and_attribute_value(
                    StudyEpoch, "type", "Treatment Epoch"
                ),
            },
        )
    ]
    return ta


@pytest.fixture
def assembler(builder, errors):
    return StudyDesignAssembler(builder, errors)


class TestReferences:
    """A reference to something that is not there is warned and left out."""

    def test_element_names_an_unknown_intervention(
        self, assembler, population_assembler, timeline_with_epoch, errors
    ):
        data = _data(
            interventions=[{"name": "DrugX"}],
            elements=[{"name": "ElemX", "intervention_names": ["DrugX", "Phantom"]}],
        )
        assembler.execute(data, population_assembler, timeline_with_epoch)
        assert assembler.study_design.elements[0].studyInterventionIds == [
            assembler.study_interventions[0].id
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
        assembler,
        population_assembler,
        timeline_with_epoch,
        errors,
        cell,
        message,
    ):
        data = _data(arms=[ARM], cells=[CELL, cell])
        assembler.execute(data, population_assembler, timeline_with_epoch)
        cells = assembler.study_design.studyCells
        assert len(cells) == 1
        assert cells[0].armId == assembler.study_design.arms[0].id
        assert message in _warnings(errors)

    def test_cell_names_an_element_that_was_not_built(
        self, assembler, population_assembler, timeline_with_epoch, builder, errors
    ):
        data = _data(
            arms=[ARM],
            elements=[{"name": "Built"}, {"name": "Failed"}],
            cells=[{**CELL, "elements": ["Built", "Failed"]}],
        )
        with create_fails(builder, StudyElement, "FAILED", raises=False):
            assembler.execute(data, population_assembler, timeline_with_epoch)
        design = assembler.study_design
        assert design.studyCells[0].elementIds == [design.elements[0].id]
        assert (
            "Cell (Active, Treatment) references element 'Failed', which was not "
            "built; skipping reference."
        ) in _warnings(errors)

    def test_cohort_names_an_unknown_arm(
        self, assembler, builder, errors, timeline_with_epoch
    ):
        pa = PopulationAssembler(builder, errors)
        pa.execute(
            PopulationInput(
                label="Pop",
                cohorts=[{"name": "CohortA", "arm_names": ["Active", "Phantom"]}],
            )
        )
        assembler.execute(_data(arms=[ARM]), pa, timeline_with_epoch)
        assert assembler.study_design.arms[0].populationIds == [pa.cohorts[0].id]
        assert (
            "Cohort 'CohortA' references unknown arm 'Phantom'; skipping reference."
        ) in _warnings(errors)

    def test_cohort_that_was_not_built_is_skipped(
        self, assembler, builder, errors, timeline_with_epoch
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
        assembler.execute(_data(arms=[ARM]), pa, timeline_with_epoch)
        assert [c.name for c in pa.cohorts] == ["REAL"]
        assert assembler.study_design.arms[0].populationIds == [pa.cohorts[0].id]


class TestFlatAdministration:
    """dose / route / frequency on the intervention make one administration."""

    def test_dose_route_and_frequency(
        self, assembler, population_assembler, timeline_with_epoch
    ):
        intervention = {
            "name": "DrugX",
            "dose": "10 mg",
            "route": "Oral",
            "frequency": "Daily",
        }
        assembler.execute(
            _data(interventions=[intervention]),
            population_assembler,
            timeline_with_epoch,
        )
        (administration,) = assembler.study_interventions[0].administrations
        assert administration.dose.value == 10
        assert administration.route is not None
        assert administration.frequency is not None
        assert administration.duration is not None

    def test_route_only(self, assembler, population_assembler, timeline_with_epoch):
        assembler.execute(
            _data(interventions=[{"name": "DrugX", "route": "Oral"}]),
            population_assembler,
            timeline_with_epoch,
        )
        (administration,) = assembler.study_interventions[0].administrations
        assert administration.dose is None
        assert administration.route is not None
        assert administration.frequency is None

    def test_failure_logged(
        self, assembler, population_assembler, timeline_with_epoch, builder, errors
    ):
        with create_fails(builder, Duration):
            assembler.execute(
                _data(interventions=[{"name": "DrugX", "route": "Oral"}]),
                population_assembler,
                timeline_with_epoch,
            )
        assert assembler.study_interventions[0].administrations == []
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
    assembler,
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
        assembler.execute(_data(**values), population_assembler, timeline_with_epoch)
    assert getattr(assembler.study_design, attribute) == []
    assert any(e["message"].startswith(message) for e in errors.to_dict(Errors.ERROR))


def test_a_default_cell_that_fails_is_left_out(
    assembler, population_assembler, timeline_with_epoch, builder
):
    with create_fails(builder, StudyCell, raises=False):
        assembler.execute(_data(arms=[ARM]), population_assembler, timeline_with_epoch)
    assert assembler.study_design.studyCells == []
