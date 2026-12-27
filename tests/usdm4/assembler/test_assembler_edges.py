"""Assembler branches the scenario tests do not reach: an empty section
reference line, a male-only population, a participation duration with nothing to
record, and objects that fail to build. An object that fails is left out and
everything else is still built."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.create_fails import create_fails
from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.api.extension import ExtensionAttribute
from usdm4.api.governance_date import GovernanceDate
from usdm4.api.indication import Indication
from usdm4.api.narrative_content import NarrativeContent, NarrativeContentItem
from usdm4.api.schedule_timeline import ScheduleTimeline
from usdm4.api.schedule_timeline_exit import ScheduleTimelineExit
from usdm4.api.scheduled_instance import ScheduledActivityInstance
from usdm4.api.study_definition_document import StudyDefinitionDocument
from usdm4.api.study_definition_document_version import (
    StudyDefinitionDocumentVersion,
)
from usdm4.api.timing import Timing
from usdm4.assembler.amendments_assembler import AmendmentsAssembler
from usdm4.assembler.document_assembler import DocumentAssembler
from usdm4.assembler.identification_assembler import IdentificationAssembler
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.amendments_schema import AmendmentEnrollment
from usdm4.assembler.schema.document_schema import DocumentInput, DocumentMetadata
from usdm4.assembler.schema.identification_schema import IdentificationInput
from usdm4.assembler.schema.population_schema import DemographicsInput
from usdm4.assembler.schema.study_design_schema import AdministrationDurationInput
from usdm4.assembler.study_design_assembler import StudyDesignAssembler
from usdm4.assembler.timeline.blank import blank_main_timeline
from usdm4.builder.builder import Builder

WEEKS = AdministrationDurationInput(quantity="26 weeks")


@pytest.fixture(scope="module")
def builder():
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def errors():
    return Errors()


def _messages(errors: Errors, level=Errors.DEBUG) -> list[str]:
    return [e["message"] for e in errors.to_dict(level=level)]


class TestAmendments:
    def test_empty_section_line(self, builder, errors):
        builder.clear()
        assert AmendmentsAssembler(builder, errors)._parse_section_line("   ") == []

    def test_enrollment_failure_logged(self, builder, errors):
        builder.clear()
        assembler = AmendmentsAssembler(builder, errors)
        with patch.object(
            assembler, "_enrollment_geographic_scope", side_effect=RuntimeError("x")
        ):
            assert (
                assembler._create_enrollment(
                    AmendmentEnrollment(value=5, unit="%"), None
                )
                is None
            )
        assert any(
            m.startswith("Failed during creation of enrollment 'ENROLLMENT'")
            for m in _messages(errors)
        )


class TestDocument:
    @pytest.fixture
    def assembler(self, builder, errors):
        builder.clear()
        return DocumentAssembler(builder, errors)

    DATA = DocumentInput(
        document=DocumentMetadata(label="Protocol", version_date="2024-01-01"),
        sections=[
            {"section_number": "1", "section_title": "One", "text": "First"},
            {"section_number": "2", "section_title": "Two", "text": "Second"},
            {"section_number": "3", "section_title": "Three", "text": "Third"},
        ],
    )

    def test_failure_logged(self, assembler, builder, errors):
        with create_fails(builder, StudyDefinitionDocument):
            assembler.execute(self.DATA)
        assert any(
            m.startswith("Failed during creation of document")
            for m in _messages(errors)
        )

    @pytest.mark.parametrize(
        "klass", [StudyDefinitionDocument, StudyDefinitionDocumentVersion]
    )
    def test_no_document_no_content(self, assembler, builder, errors, klass):
        with create_fails(builder, klass, raises=False):
            assembler.execute(self.DATA)
        assert assembler.document_version is None
        assert assembler.contents == []
        assert _messages(errors, Errors.ERROR) == []

    def test_date_left_out(self, assembler, builder):
        with create_fails(builder, GovernanceDate, raises=False):
            assembler.execute(self.DATA)
        assert assembler.document_version.dateValues == []
        assert len(assembler.document_version.contents) == 3

    def test_text_not_built(self, assembler, builder):
        """The section keeps its place in the document, with no text."""
        with create_fails(builder, NarrativeContentItem, "NCI-1", raises=False):
            assembler.execute(self.DATA)
        contents = assembler.document_version.contents
        assert [c.sectionNumber for c in contents] == ["1", "2", "3"]
        assert contents[1].contentItemId is None
        assert [i.name for i in assembler.contents] == ["NCI-0", "NCI-2"]

    def test_section_not_built(self, assembler, builder):
        """The sections either side of it are linked."""
        with create_fails(builder, NarrativeContent, "NC-1", raises=False):
            assembler.execute(self.DATA)
        first, third = assembler.document_version.contents
        assert (first.sectionNumber, third.sectionNumber) == ("1", "3")
        assert first.nextId == third.id


class TestIdentification:
    def test_role_party_without_name_logged(self, builder, errors):
        builder.clear()
        assembler = IdentificationAssembler(builder, errors)
        assembler.execute(IdentificationInput(roles={"co_sponsor": {}}))
        assert assembler.organizations == []
        assert any(
            m.startswith("Failed to create organization in co_sponsor")
            for m in _messages(errors)
        )

    def test_party_not_created_is_an_error(self, builder, errors):
        builder.clear()
        assembler = IdentificationAssembler(builder, errors)
        with patch.object(assembler, "_create_organization", return_value=None):
            assembler.execute(
                IdentificationInput(roles={"co_sponsor": {"name": "Co Ltd"}})
            )
        found = [
            e
            for e in errors.to_dict(level=Errors.DEBUG)
            if e["message"].startswith("Failed to create organization in co_sponsor")
        ]
        assert found and found[0]["level"] == "Error"
        assert found[0]["location"]["method_name"] == "_create_role_organizations"

    @pytest.mark.parametrize(
        "method, message",
        [
            (
                "_create_identifier",
                "Failed to create identifier NCT01234567 with scope 'nct'",
            ),
            (
                "_create_organization",
                "Failed to create organization for scope 'nct'",
            ),
        ],
    )
    def test_identifier_not_created_is_an_error(self, builder, errors, method, message):
        builder.clear()
        assembler = IdentificationAssembler(builder, errors)
        data = IdentificationInput(
            identifiers=[{"identifier": "NCT01234567", "scope": {"standard": "nct"}}]
        )
        with patch.object(assembler, method, return_value=None):
            assembler.execute(data)
        found = [e for e in errors.to_dict() if e["message"] == message]
        assert len(found) == 1
        assert found[0]["location"]["method_name"] == "_add_identifier"


class TestPopulation:
    def test_male_only(self, builder, errors):
        builder.clear()
        assembler = PopulationAssembler(builder, errors)
        sex = assembler._build_planned_sex(DemographicsInput(sex="MALE"))
        assert [s.decode for s in sex] == ["Male"]


class TestStudyDesign:
    @pytest.fixture
    def assembler(self, builder, errors):
        builder.clear()
        return StudyDesignAssembler(builder, errors)

    def test_indication_left_out(self, assembler, builder):
        with create_fails(builder, Indication, "INDICATION_1", raises=False):
            result = assembler._build_indications(["Asthma", "COPD"])
        assert [i.label for i in result] == ["COPD"]

    def test_control_type_left_out(self, assembler, builder):
        with create_fails(builder, ExtensionAttribute, raises=False):
            assert assembler._control_type_extensions("Placebo") == []

    def test_participation_duration_with_nothing_to_record(self, assembler, errors):
        design = SimpleNamespace(scheduleTimelines=[])
        assembler._set_participation_duration(
            AdministrationDurationInput(description="Some text"), design
        )
        assert design.scheduleTimelines == []
        assert _messages(errors, Errors.WARNING) == []

    def test_participation_duration_with_no_design(self, assembler, errors):
        assembler._set_participation_duration(WEEKS, None)
        assert _messages(errors, Errors.WARNING) == []

    def test_participation_duration_with_no_main_timeline(self, assembler, errors):
        profile = SimpleNamespace(mainTimeline=False)
        design = SimpleNamespace(
            scheduleTimelines=[profile], main_timeline=lambda: None
        )
        assembler._set_participation_duration(WEEKS, design)
        assert design.scheduleTimelines == [profile]
        assert "no main timeline" in _messages(errors, Errors.WARNING)[0]

    @pytest.mark.parametrize(
        "klass",
        [
            ExtensionAttribute,
            ScheduleTimelineExit,
            ScheduledActivityInstance,
            Timing,
            ScheduleTimeline,
        ],
    )
    def test_blank_timeline_left_out(self, assembler, builder, errors, klass):
        design = SimpleNamespace(
            scheduleTimelines=[], epochs=[], main_timeline=lambda: None
        )
        with create_fails(builder, klass, raises=False):
            assembler._set_participation_duration(WEEKS, design)
        assert design.scheduleTimelines == []
        assert "no main timeline" in _messages(errors, Errors.WARNING)[0]

    def test_two_blank_timelines_have_their_own_names(self, assembler, builder):
        made = [
            blank_main_timeline(builder, [], assembler._unique_name) for _ in range(2)
        ]
        for part in (lambda t: t, lambda t: t.instances[0], lambda t: t.timings[0]):
            assert part(made[0]).name != part(made[1]).name

    def test_model_provenance_left_out(self, assembler, builder):
        with create_fails(builder, ExtensionAttribute, raises=False):
            assert assembler._model_extensions(None) == []
