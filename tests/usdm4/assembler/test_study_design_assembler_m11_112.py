"""M11 1.1.2 (Overall Design) inputs on the study design assembler (issue 83).

Each field goes from assembler input to the USDM path DDF-RA's
m11_mapping.xlsx names (and the usdm4_protocol 1.1.2 view reads).
"""

import copy

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.api.extensions_d4k import TLP_EXT_URL
from usdm4.assembler.assembler import Assembler
from usdm4.assembler.encoder import Encoder
from usdm4.builder.builder import Builder

BASE = {
    "identification": {
        "titles": {"brief": "Test Study", "official": "Official Test Study"},
        "identifiers": [{"identifier": "NCT12345678", "scope": {"standard": "nct"}}],
    },
    "document": {
        "document": {
            "label": "Test Protocol",
            "version": "1.0",
            "status": "final",
            "template": "M11",
            "version_date": "2024-01-01",
        },
        "sections": [],
    },
    "population": {"label": "Test Population"},
    "study_design": {
        "label": "Test Study Design",
        "rationale": "Test rationale",
        "trial_phase": "phase-2",
    },
    "study": {
        "name": {"acronym": "TST"},
        "label": "Test Study",
        "version": "1.0",
        "rationale": "Test study rationale",
    },
}

SOA = [
    {
        "type": "main",
        "columns": [
            {
                "id": "c1",
                "epoch": {"text": "Screening"},
                "visit": {"text": "Visit 1"},
                "timing": {"text": "Day 1", "value": 1, "unit": "days"},
                "window": {"before": 0, "after": 0, "unit": "days"},
            },
        ],
        "activities": [{"name": "Consent", "cells": [{"column": "c1", "text": "X"}]}],
    }
]


SPONSOR_IDENTIFIER = {
    "identifier": "SPONSOR-001",
    "scope": {
        "non_standard": {
            "type": "pharma",
            "role": "sponsor",
            "name": "Test Pharma",
            "label": "Test Pharma",
            "identifier": "TP",
            "identifierScheme": "DUNS",
            "legalAddress": {
                "lines": ["1 Main St"],
                "city": "Copenhagen",
                "district": "",
                "state": "",
                "postalCode": "1000",
                "country": "DNK",
            },
        }
    },
}


def assemble(design: dict, soa: list | None = None, sponsor: bool = False):
    errors = Errors()
    assembler = Assembler(PACKAGE_ROOT, errors)
    data = copy.deepcopy(BASE)
    if sponsor:
        data["identification"]["identifiers"].append(copy.deepcopy(SPONSOR_IDENTIFIER))
    data["study_design"].update(design)
    if soa is not None:
        data["soa"] = copy.deepcopy(soa)
    assembler.execute(data)
    assert assembler.study is not None, errors.dump(0)
    version = assembler.study.versions[0]
    return version, version.studyDesigns[0], errors


def codes(items) -> list[str]:
    return [c.code for c in items]


class TestIndications:
    def test_one_indication_per_condition(self):
        _, design, _ = assemble({"indications": ["Type 3 VWD", " Thrombosis "]})
        assert [i.label for i in design.indications] == ["Type 3 VWD", "Thrombosis"]
        assert all(i.isRareDisease is False for i in design.indications)
        assert all(i.codes == [] for i in design.indications)

    def test_condition_with_its_codes(self):  # GitHub 126
        snomed = {
            "code": "195967001",
            "system": "http://snomed.info/sct",
            "version": "2026-01-01",
            "decode": "Asthma",
        }
        _, design, _ = assemble(
            {"indications": [{"text": "Asthma in adults", "codes": [snomed]}, "COPD"]}
        )
        assert [i.label for i in design.indications] == ["Asthma in adults", "COPD"]
        [code] = design.indications[0].codes
        assert code.code == "195967001"
        assert code.codeSystem == "http://snomed.info/sct"
        assert code.codeSystemVersion == "2026-01-01"
        assert code.decode == "Asthma"
        assert design.indications[1].codes == []

    def test_blank_entries_dropped(self):
        _, design, _ = assemble({"indications": ["", "  "]})
        assert design.indications == []

    def test_none_stated(self):
        _, design, _ = assemble({})
        assert design.indications == []


class TestCharacteristics:
    def test_site_distribution(self):
        _, design, _ = assemble({"site_distribution": "Multicentre"})
        assert codes(design.characteristics) == ["C217005"]
        _, design, _ = assemble({"site_distribution": "Single-Centre"})
        assert codes(design.characteristics) == ["C217004"]

    def test_site_geographic_scope(self):
        _, design, _ = assemble({"site_geographic_scope": "Multiple Countries"})
        assert codes(design.characteristics) == ["C217007"]
        _, design, _ = assemble({"site_geographic_scope": "single country"})
        assert codes(design.characteristics) == ["C217006"]

    def test_assignment_randomisation(self):
        _, design, _ = assemble({"intervention_assignment_method": "Randomisation"})
        assert codes(design.characteristics) == ["C46079"]

    def test_assignment_stratified(self):
        _, design, _ = assemble(
            {"intervention_assignment_method": "Stratified Randomization"}
        )
        assert codes(design.characteristics) == ["C147145"]

    def test_assignment_without_usdm_home(self):
        _, design, _ = assemble(
            {"intervention_assignment_method": "No Intervention Assignment Method"}
        )
        assert design.characteristics == []

    def test_all_three(self):
        _, design, _ = assemble(
            {
                "site_distribution": "Multicentre",
                "site_geographic_scope": "Multiple Countries",
                "intervention_assignment_method": "Randomisation",
            }
        )
        assert codes(design.characteristics) == ["C217005", "C217007", "C46079"]

    def test_unknown_value_not_defaulted(self):
        _, design, errors = assemble({"site_distribution": "Approximately 25 centers"})
        assert design.characteristics == []
        assert "not decoded" in str(errors.dump(0))

    def test_adaptive_design(self):  # GitHub 90
        _, design, _ = assemble({"adaptive_design": True})
        assert codes(design.characteristics) == ["C98704"]
        assert design.characteristics[0].decode == "Adaptive Design"

    @pytest.mark.parametrize("value", [False, None])
    def test_adaptive_design_not_set(self, value):
        _, design, _ = assemble({"adaptive_design": value})
        assert design.characteristics == []

    def test_adaptive_design_beside_others(self):
        _, design, _ = assemble(
            {
                "site_distribution": "Multicentre",
                "site_geographic_scope": "Multiple Countries",
                "intervention_assignment_method": "Randomisation",
                "adaptive_design": True,
            }
        )
        assert codes(design.characteristics) == [
            "C217005",
            "C217007",
            "C46079",
            "C98704",
        ]


class TestControlType:  # GitHub 86
    @staticmethod
    def control_codes(design) -> list[str]:
        from usdm4.api.extensions_d4k import CT_EXT_URL

        return [
            e.valueCode.code for e in design.extensionAttributes if e.url == CT_EXT_URL
        ]

    def test_each_term_decoded(self):
        terms = {
            "Placebo": "C49648",
            "Active Comparator": "C49649",
            "Dose Response": "C120841",
            "Different Dose or Regimen": "C218505",
            "External": "C218506",
            "Sham Procedure": "C184727",
            "No Control": "C28280",
        }
        for text, code in terms.items():
            _, design, _ = assemble({"control_type": text})
            assert self.control_codes(design) == [code], text

    def test_case_and_hyphens_ignored(self):
        _, design, _ = assemble({"control_type": "active-comparator"})
        assert self.control_codes(design) == ["C49649"]

    def test_unknown_warned_and_dropped(self):
        _, design, errors = assemble({"control_type": "SOC plus placebo"})
        assert self.control_codes(design) == []
        assert "not decoded" in str(errors.dump(0))

    def test_not_stated(self):
        for value in (None, "", "N/A"):
            _, design, _ = assemble(
                {"control_type": value} if value is not None else {}
            )
            assert self.control_codes(design) == [], value


class TestInterventionAssignment:  # GitHub 98
    @staticmethod
    def values(design) -> dict:
        from usdm4.api import extensions_d4k as d4k

        parents = [e for e in design.extensionAttributes if e.url == d4k.IA_EXT_URL]
        if not parents:
            return {}
        assert len(parents) == 1
        children = {e.url: e for e in parents[0].extensionAttributes}
        result = {}
        if d4k.IAM_EXT_URL in children:
            result["method"] = children[d4k.IAM_EXT_URL].valueCode.code
        if d4k.IAS_EXT_URL in children:
            result["stratified"] = children[d4k.IAS_EXT_URL].valueBoolean
        if d4k.IAO_EXT_URL in children:
            result["other"] = children[d4k.IAO_EXT_URL].valueString
        if d4k.IAR_EXT_URL in children:
            result["randomisation"] = children[d4k.IAR_EXT_URL].valueString
        return result

    def test_each_term(self):
        terms = {
            "Randomisation": "C25196",
            "randomized": "C25196",
            "No Intervention Assignment Method": "C222801",
            "Other": "C17649",
        }
        for text, code in terms.items():
            _, design, _ = assemble({"intervention_assignment_method": text})
            assert self.values(design) == {"method": code}, text

    def test_nothing_stated(self):
        for value in (None, "", "N/A"):
            input = {"intervention_assignment_method": value} if value else {}
            _, design, _ = assemble(input)
            assert self.values(design) == {}, value

    def test_unknown_method_warned_once(self):
        _, design, errors = assemble({"intervention_assignment_method": "Lottery"})
        assert self.values(design) == {}
        message = "Intervention assignment method 'Lottery' not decoded"
        assert str(errors.dump(0)).count(message) == 1

    def test_all_values(self):
        _, design, _ = assemble(
            {
                "intervention_assignment_method": "Randomisation",
                "randomisation_type": " block randomisation ",
                "stratified": True,
            }
        )
        assert self.values(design) == {
            "method": "C25196",
            "stratified": True,
            "randomisation": "block randomisation",
        }

    def test_stated_not_stratified(self):
        _, design, _ = assemble(
            {"intervention_assignment_method": "Randomisation", "stratified": False}
        )
        assert self.values(design) == {"method": "C25196", "stratified": False}
        assert codes(design.characteristics) == ["C46079"]

    def test_stratified_not_defaulted(self):
        _, design, _ = assemble({"intervention_assignment_method": "Randomisation"})
        assert "stratified" not in self.values(design)

    def test_stratified_stated_alone(self):
        _, design, _ = assemble({"stratified": False})
        assert self.values(design) == {"stratified": False}

    def test_other_method(self):
        _, design, _ = assemble(
            {
                "intervention_assignment_method": "Other",
                "other_assignment_method": "Minimisation",
            }
        )
        assert self.values(design) == {"method": "C17649", "other": "Minimisation"}

    def test_randomisation_type_needs_randomisation(self):
        _, design, errors = assemble(
            {
                "intervention_assignment_method": "Other",
                "randomisation_type": "block randomisation",
            }
        )
        assert self.values(design) == {"method": "C17649"}
        assert "Randomisation type 'block randomisation' stated" in str(errors.dump(0))

    def test_other_method_needs_other(self):
        _, design, errors = assemble(
            {
                "intervention_assignment_method": "Randomisation",
                "other_assignment_method": "Minimisation",
            }
        )
        assert self.values(design) == {"method": "C25196"}
        assert "Other method 'Minimisation' stated" in str(errors.dump(0))

    def test_text_with_no_method_dropped(self):
        _, design, errors = assemble({"randomisation_type": "block randomisation"})
        assert self.values(design) == {}
        assert "not recorded" in str(errors.dump(0))

    def test_characteristic_stratified_by_flag(self):
        _, design, _ = assemble(
            {"intervention_assignment_method": "Randomisation", "stratified": True}
        )
        assert codes(design.characteristics) == ["C147145"]

    def test_stratified_label_still_accepted(self):
        _, design, _ = assemble(
            {"intervention_assignment_method": "Stratified Randomisation"}
        )
        assert self.values(design) == {"method": "C25196", "stratified": True}
        assert codes(design.characteristics) == ["C147145"]

    def test_control_type_kept_beside(self):
        from usdm4.api.extensions_d4k import CT_EXT_URL

        _, design, _ = assemble(
            {
                "control_type": "Placebo",
                "intervention_assignment_method": "Randomisation",
            }
        )
        urls = [e.url for e in design.extensionAttributes]
        assert CT_EXT_URL in urls
        assert self.values(design) == {"method": "C25196"}


class TestBlindingSchema:
    @pytest.mark.parametrize(
        "text, code",
        [
            ("Double Blind", "C15228"),
            ("double-blind", "C15228"),
            ("Open Label", "C49659"),
            ("Open-label.", "C49659"),
            ("Single Blind", "C28233"),
            ("Observer Blind", "C187674"),
        ],
    )
    def test_decoded(self, text, code):
        _, design, _ = assemble({"blinding_schema": text})
        assert design.blindingSchema.standardCode.code == code

    @pytest.mark.parametrize("text", [None, "", "Not applicable", "N/A"])
    def test_not_stated(self, text):
        _, design, _ = assemble({"blinding_schema": text})
        assert design.blindingSchema is None


class TestRoles:
    def test_blinded_roles_masked(self):
        version, _, _ = assemble({"blinded_roles": ["Participant", "Investigator"]})
        masked = [r for r in version.roles if r.masking and r.masking.isMasked]
        assert sorted(r.code.code for r in masked) == ["C25936", "C41189"]
        assert all(r.appliesToIds == [version.id] for r in masked)

    def test_blinded_sponsor_reuses_sponsor_role(self):
        version, _, _ = assemble({"blinded_roles": ["Sponsor"]}, sponsor=True)
        sponsors = [r for r in version.roles if r.code.code == "C70793"]
        assert len(sponsors) == 1
        assert sponsors[0].masking.isMasked is True
        assert sponsors[0].organizationIds

    def test_blinded_sponsor_without_sponsor_role_dropped(self):
        version, _, errors = assemble({"blinded_roles": ["Sponsor"]})
        assert not [r for r in version.roles if r.code.code == "C70793"]
        assert "no sponsor role to mask" in str(errors.dump(0))

    def test_blinded_not_applicable(self):
        version, _, _ = assemble({"blinded_roles": ["Not Applicable"]})
        assert not [r for r in version.roles if r.masking]

    def test_independent_committees(self):
        version, _, _ = assemble(
            {
                "independent_committees": [
                    "Independent Data Monitoring Committee",
                    "Endpoint Adjudication Committee",
                ]
            }
        )
        found = {r.code.code: r.label for r in version.roles}
        assert found["C142578"] == "Independent Data Monitoring Committee"
        assert found["C78726"] == "Endpoint Adjudication Committee"

    def test_unknown_independent_committee_dropped(self):
        version, _, errors = assemble(
            {"independent_committees": ["Steering Committee"]}
        )
        assert not [r for r in version.roles if r.label == "Steering Committee"]
        assert "not decoded" in str(errors.dump(0))

    def test_other_committees(self):
        version, _, _ = assemble(
            {"other_committees": ["Executive Oversight Committee", "N/A"]}
        )
        other = [r for r in version.roles if r.code.code == "C142489"]
        assert [r.label for r in other] == ["Executive Oversight Committee"]
        assert other[0].appliesToIds == [version.id]

    def test_role_names_unique(self):
        version, _, _ = assemble(
            {
                "blinded_roles": ["Participant"],
                "independent_committees": ["IDMC"],
                "other_committees": ["Steering Committee"],
            }
        )
        names = [r.name for r in version.roles]
        assert len(names) == len(set(names))


class TestParticipationDuration:
    def test_quantity_on_main_timeline(self):
        _, design, _ = assemble(
            {"participation_duration": {"quantity": "26 weeks"}}, soa=SOA
        )
        duration = design.main_timeline().plannedDuration
        assert duration.quantity.value == 26
        assert duration.durationWillVary is False

    def test_will_vary_reason(self):
        reason = "Duration will vary by participant based on continued benefit"
        _, design, _ = assemble(
            {"participation_duration": {"will_vary": True, "will_vary_reason": reason}},
            soa=SOA,
        )
        duration = design.main_timeline().plannedDuration
        assert duration.durationWillVary is True
        assert duration.reasonDurationWillVary == reason

    def test_no_timeline_makes_a_blank_one(self):  # GitHub 126
        _, design, errors = assemble(
            {
                "participation_duration": {"quantity": "26 weeks"},
                "arms": [{"name": "A", "intervention_names": ["Drug"]}],
                "interventions": [{"name": "Drug"}],
            }
        )
        [timeline] = design.scheduleTimelines
        assert timeline is design.main_timeline()
        assert timeline.plannedDuration.quantity.value == 26
        assert timeline.get_extension(TLP_EXT_URL) is not None
        [instance] = timeline.instances
        assert timeline.entryId == instance.id
        assert instance.activityIds == []
        assert instance.epochId == design.epochs[0].id
        assert instance.timelineExitId == timeline.exits[0].id
        [timing] = timeline.timings
        assert timing.type.decode == "Fixed Reference Timing Type"
        assert timing.relativeFromScheduledInstanceId == instance.id
        assert "synthesised a blank main timeline" in str(errors.dump(0))

    def test_blank_timeline_with_no_epoch(self):
        _, design, _ = assemble({"participation_duration": {"quantity": "26 weeks"}})
        assert design.epochs == []
        assert design.main_timeline().instances[0].epochId is None

    def test_a_stated_timeline_is_not_marked(self):
        _, design, _ = assemble(
            {"participation_duration": {"quantity": "26 weeks"}}, soa=SOA
        )
        assert design.main_timeline().get_extension(TLP_EXT_URL) is None

    def test_not_stated(self):
        _, design, _ = assemble({}, soa=SOA)
        assert design.main_timeline().plannedDuration is None

    def test_not_stated_makes_no_timeline(self):
        _, design, _ = assemble({})
        assert design.scheduleTimelines == []


@pytest.fixture(scope="module")
def encoder():
    return Encoder(Builder(PACKAGE_ROOT, Errors()), Errors())


class TestEncoderNormalisation:
    @pytest.mark.parametrize(
        "text, expected",
        [
            ("Double-blind.", "DOUBLE BLIND"),
            ("  open_label ", "OPEN LABEL"),
            ("Multi  Centre", "MULTI CENTRE"),
            (None, ""),
        ],
    )
    def test_normalise_label(self, encoder, text, expected):
        assert encoder._normalise_label(text) == expected

    def test_blinded_role_participant_is_study_subject(self, encoder):
        assert encoder.blinded_role("Participant").code == "C41189"

    def test_care_provider(self, encoder):
        assert encoder.blinded_role("Care Provider").code == "C17445"
