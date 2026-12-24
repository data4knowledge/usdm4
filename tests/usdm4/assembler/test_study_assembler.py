"""Tests for StudyAssembler.

Covers:
- The Study: its name and label, from the identifier, acronym or compound
- The StudyVersion: version, rationale, sponsor approval date and roles
- The extensions on the StudyVersion, one for each value there is
- Input a study cannot be built from, and objects that fail to build

The M11 9.2 reporting table is in test_study_assembler_safety_event_reporting.py
and a study with several designs in test_assembler_study_designs.py.
"""

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.files import PACKAGE_ROOT
from tests.usdm4.helpers.create_fails import create_fails
from usdm4.api.extension import ExtensionAttribute
from usdm4.api.extensions_d4k import OV_EXT_URL
from usdm4.api.governance_date import GovernanceDate
from usdm4.api.study_version import StudyVersion
from usdm4.assembler.amendments_assembler import AmendmentsAssembler
from usdm4.assembler.design_assemblers import DesignAssemblers
from usdm4.assembler.document_assembler import DocumentAssembler
from usdm4.assembler.identification_assembler import IdentificationAssembler
from usdm4.assembler.schema.amendments_schema import AmendmentsInput
from usdm4.assembler.schema.document_schema import DocumentInput
from usdm4.assembler.schema.identification_schema import IdentificationInput
from usdm4.assembler.schema.population_schema import PopulationInput
from usdm4.assembler.schema.study_design_schema import StudyDesignInput
from usdm4.assembler.schema.study_schema import StudyInput
from usdm4.assembler.study_assembler import StudyAssembler
from usdm4.builder.builder import Builder


@pytest.fixture(scope="module")
def shared_builder():
    # Module-scoped: first CT lookup on a fresh Builder is expensive.
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def builder(shared_builder):
    shared_builder.clear()
    return shared_builder


@pytest.fixture
def errors():
    return Errors()


@pytest.fixture
def identification(builder, errors):
    return IdentificationAssembler(builder, errors)


@pytest.fixture
def document(builder, errors):
    assembler = DocumentAssembler(builder, errors)
    assembler.execute(
        DocumentInput.model_validate(
            {
                "document": {
                    "label": "Test Protocol Document",
                    "version": "1.0",
                    "status": "final",
                    "template": "Protocol Template",
                    "version_date": "2024-01-01",
                },
                "sections": [
                    {
                        "section_number": "1",
                        "section_title": "Introduction",
                        "text": "This is the introduction section.",
                    }
                ],
            }
        )
    )
    return assembler


@pytest.fixture
def amendments(builder, errors):
    return AmendmentsAssembler(builder, errors)


@pytest.fixture
def design(builder, errors):
    assemblers = DesignAssemblers.create(builder, errors)
    assemblers.population.execute(
        PopulationInput(
            label="Test Population",
            inclusion_exclusion={"inclusion": ["Age >= 18"], "exclusion": ["Pregnant"]},
        )
    )
    assemblers.study_design.execute(
        StudyDesignInput(
            label="Design",
            rationale="Rationale",
            trial_phase="phase-1",
            interventions=[{"name": "Drug A"}],
        ),
        assemblers.population,
        assemblers.timeline,
    )
    return assemblers


@pytest.fixture
def study_assembler(builder, errors):
    return StudyAssembler(builder, errors)


@pytest.fixture
def assemble(study_assembler, identification, document, amendments, design):
    """Builds the study from its input values and the values of the other
    identification input. Returns the Study, or None when it was not built."""

    def run(other: dict | None = None, **study):
        identification.execute(
            IdentificationInput.model_validate(
                {
                    "titles": {"brief": "Test Study"},
                    "identifiers": [
                        {"identifier": "NCT12345678", "scope": {"standard": "nct"}}
                    ],
                    "other": other or {},
                }
            )
        )
        data = {
            "name": {"acronym": "TST"},
            "version": "1.0",
            "rationale": "Test rationale",
            **study,
        }
        study_assembler.execute(
            StudyInput.model_validate(data),
            identification,
            document,
            amendments,
            [design],
        )
        return study_assembler.study

    return run


def _messages(errors: Errors, level: int) -> list[str]:
    return [e["message"] for e in errors.to_dict(level)]


class TestStudy:
    def test_nothing_built_before_execute(self, study_assembler):
        assert study_assembler.study is None

    def test_minimal_input(self, assemble, identification, document, design):
        study = assemble()
        assert study.name == "TST"
        assert study.label == "TST"
        assert study.description == "The top-level study container"
        assert study.documentedBy == [document.document]
        (version,) = study.versions
        assert version.versionIdentifier == "1.0"
        assert version.rationale == "Test rationale"
        assert version.titles == identification.titles
        assert version.studyIdentifiers == identification.identifiers
        assert version.organizations == identification.organizations
        assert version.documentVersionIds == [document.document_version.id]
        assert version.narrativeContentItems == document.contents
        assert version.studyDesigns == [design.study_design.study_design]
        assert version.eligibilityCriterionItems == design.population.criteria_items
        assert version.studyInterventions == design.study_design.study_interventions
        assert len(version.eligibilityCriterionItems) == 2
        assert len(version.studyInterventions) == 1
        assert version.amendments == []
        assert version.dateValues == []
        assert version.extensionAttributes == []

    @pytest.mark.parametrize(
        "stated, name, label",
        [
            ({"identifier": "STUDY_ID-001"}, "STUDYID001", "STUDY_ID-001"),
            ({"acronym": "TST-123_@#$"}, "TST123", "TST-123_@#$"),
            ({"acronym": "Étude"}, "ÉTUDE", "Étude"),
            (
                {"compound_code": "Test-Compound-123"},
                "TESTCOMPOUND123",
                "Test-Compound-123",
            ),
            # Identifier first, then acronym, then compound code.
            (
                {"compound_code": "COMP", "acronym": "ACR", "identifier": "ID-1"},
                "ID1",
                "ID-1",
            ),
            ({"compound_code": "COMP", "acronym": "ACR"}, "ACR", "ACR"),
            ({"identifier": "", "acronym": "ACR"}, "ACR", "ACR"),
        ],
    )
    def test_name_and_label(self, assemble, stated, name, label):
        study = assemble(name=stated)
        assert study.name == name
        assert study.label == label

    @pytest.mark.parametrize("stated", [{}, {"acronym": ""}, {"acronym": "   "}])
    def test_named_from_the_label(self, assemble, stated):
        study = assemble(name=stated, label="My Study")
        assert study.name == "MYSTUDY"
        assert study.label == "My Study"

    def test_a_name_is_used_before_the_label(self, assemble):
        assert assemble(name={"compound_code": "COMP"}, label="My Study").name == "COMP"

    def test_nothing_to_name_it_from(self, assemble, errors):
        study = assemble(name={})
        assert study.name == "STUDY"
        assert study.label is None
        assert "No label stated; the name 'STUDY' is used" in _messages(
            errors, Errors.WARNING
        )

    def test_amendments_placed(self, assemble, amendments, document):
        amendments.execute(
            AmendmentsInput.model_validate(
                {
                    "summary": "First amendment to the protocol",
                    "reasons": {"primary": "Safety update", "secondary": ""},
                    "enrollment": {"value": 100, "unit": "subjects"},
                }
            ),
            document.document,
        )
        version = assemble().versions[0]
        assert len(version.amendments) == 1
        assert version.amendments == amendments.amendments

    def test_no_document(
        self, study_assembler, builder, errors, identification, amendments, design
    ):
        study_assembler.execute(
            StudyInput(name={"acronym": "TST"}, version="1", rationale="r"),
            identification,
            DocumentAssembler(builder, errors),
            amendments,
            [design],
        )
        assert study_assembler.study.documentedBy == []
        assert study_assembler.study.versions[0].documentVersionIds == []

    def test_clear(self, assemble, study_assembler):
        assert assemble() is not None
        study_assembler.clear()
        assert study_assembler.study is None


class TestSponsorApprovalDate:
    def test_date(self, assemble):
        version = assemble(sponsor_approval_date="2024-03-15").versions[0]
        (date,) = version.dateValues
        assert date.name == "SPONSOR-APPROVAL-DATE"
        assert date.type.code == "C71476"
        assert date.dateValue.isoformat().startswith("2024-03-15")
        assert date.geographicScopes[0].type.code == "C68846"
        assert version.sponsor_approval_location() == ""

    @pytest.mark.parametrize("text", ["", "   ", "See signature page"])
    def test_not_a_date_warned(self, assemble, errors, text):
        assert assemble(sponsor_approval_date=text).versions[0].dateValues == []
        assert "No sponsor approval date detected" in _messages(errors, Errors.WARNING)

    def test_not_built_text_kept(self, assemble, builder):
        with create_fails(builder, GovernanceDate, raises=False):
            version = assemble(sponsor_approval_date="2024-03-15").versions[0]
        assert version.dateValues == []
        assert version.sponsor_approval_location() == "2024-03-15"


class TestExtensions:
    def test_empty_values_create_none(self, assemble):
        """Empty text is what the schema gives a value that was not sent: it is
        not written (GitHub 119)."""
        version = assemble(
            sponsor_approval_date="", confidentiality="", original_protocol=""
        ).versions[0]
        assert version.extensionAttributes == []

    def test_study_values(self, assemble):
        """An approval text that is not a date, and an original protocol answer
        of "No", are values: both are written (GitHub 119)."""
        version = assemble(
            sponsor_approval_date="See signature page",
            confidentiality="Top Secret",
            original_protocol="No",
        ).versions[0]
        assert version.sponsor_approval_location() == "See signature page"
        assert version.confidentiality_statement() == "Top Secret"
        assert version.get_extension(OV_EXT_URL).valueBoolean is False

    def test_original_protocol(self, assemble):
        version = assemble(original_protocol="true").versions[0]
        assert version.get_extension(OV_EXT_URL).valueBoolean is True

    def test_compounds_and_named_people(self, assemble):
        """A named signatory or medical expert is a role, not an extension
        (GitHub 113)."""
        version = assemble(
            other={
                "sponsor_signatory": {"name": "Dr. Smith", "job_title": "VP Clinical"},
                "medical_expert": {"name": "Dr. Jones"},
                "compound_names": "CompoundA",
                "compound_codes": "CODE-123",
            }
        ).versions[0]
        assert {e.url: e.valueString for e in version.extensionAttributes} == {
            "www.d4k.dk/usdm/extensions/004": "CODE-123",
            "www.d4k.dk/usdm/extensions/005": "CompoundA",
        }
        signatory = version.sponsor_signatory()
        assert signatory.personName.text == "Dr. Smith"
        assert signatory.jobTitle == "VP Clinical"
        assert version.sponsor_signatory_location() is None
        assert version.roles
        assert all(role.appliesToIds == [version.id] for role in version.roles)

    def test_locations(self, assemble, amendments):
        """Where to find the signatory, the medical expert (GitHub 113) and the
        prior amendments (GitHub 114), when the protocol says only that."""
        amendments._prior_amendments_location = "In the Clinical Study Report"
        version = assemble(
            other={
                "sponsor_signatory": {"reference": ["See the signature page"]},
                "medical_expert": {
                    "reference": ["Protocol Section 1.2", "Contact info page"]
                },
            }
        ).versions[0]
        assert [e.url for e in version.extensionAttributes] == [
            "www.d4k.dk/usdm/extensions/034",
            "www.d4k.dk/usdm/extensions/006",
            "www.d4k.dk/usdm/extensions/035",
        ]
        assert version.sponsor_signatory_location() == "See the signature page"
        assert version.sponsor_signatory() is None
        assert version.prior_amendments_location() == "In the Clinical Study Report"

    def test_not_built_left_out(self, assemble, builder):
        with create_fails(builder, ExtensionAttribute, raises=False):
            version = assemble(confidentiality="Top Secret").versions[0]
        assert version.extensionAttributes == []
        # The identifier's type is an extension too.
        assert version.studyIdentifiers[0].extensionAttributes == []


class TestFailures:
    def test_version_not_built_no_study(self, assemble, builder):
        with create_fails(builder, StudyVersion, raises=False):
            assert assemble() is None

    def test_design_not_built_study_kept(self, assemble, design):
        design.study_design.clear()
        version = assemble().versions[0]
        assert version.studyDesigns == []
        assert len(version.eligibilityCriterionItems) == 2

    def test_failure_logged(self, assemble, builder, errors):
        with create_fails(builder, StudyVersion):
            assert assemble() is None
        assert _messages(errors, Errors.ERROR)[0].startswith(
            "Failed during creation of study"
        )

    def test_a_failed_second_study_does_not_leave_the_first(self, assemble, builder):
        assert assemble() is not None
        builder.clear()
        with create_fails(builder, StudyVersion):
            assert assemble() is None
