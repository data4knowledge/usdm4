from typing import ClassVar
from unittest.mock import Mock

import pytest
from simple_error_log.errors import Errors

from usdm4.api.alias_code import AliasCode
from usdm4.api.code import Code
from usdm4.assembler.encoder import Encoder
from usdm4.builder.builder import Builder
from usdm4.ct import codes


class TestEncoderInitialization:
    """Test Encoder initialization"""

    def test_init_with_valid_parameters(self):
        """Test initialization with valid builder and errors"""
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        encoder = Encoder(builder, errors)

        assert encoder._builder == builder
        assert encoder._errors == errors


class TestEncoderPhase:
    """Test phase encoding method"""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_phase_0(self, encoder):
        """Test Phase 0 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase 0")

        encoder._builder.cdisc_code.assert_called_with("C54721")
        assert result == mock_alias

    def test_phase_preclinical(self, encoder):
        """Test Pre-clinical phase decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("PRE-CLINICAL")

        encoder._builder.cdisc_code.assert_called_with("C54721")
        assert result == mock_alias

    def test_phase_1(self, encoder):
        """Test Phase 1 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase I")

        encoder._builder.cdisc_code.assert_called_with("C15600")
        assert result == mock_alias

    def test_phase_1_numeric(self, encoder):
        """Test Phase 1 numeric decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("1")

        encoder._builder.cdisc_code.assert_called_with("C15600")
        assert result == mock_alias

    def test_phase_1_2(self, encoder):
        """Test Phase 1-2 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase 1-2")

        encoder._builder.cdisc_code.assert_called_with("C15693")
        assert result == mock_alias

    def test_phase_1_slash_2(self, encoder):
        """Test Phase 1/2 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("1/2")

        encoder._builder.cdisc_code.assert_called_with("C15693")
        assert result == mock_alias

    def test_phase_1_2_3(self, encoder):
        """Test Phase 1/2/3 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("1/2/3")

        encoder._builder.cdisc_code.assert_called_with("C198366")
        assert result == mock_alias

    def test_phase_1_3(self, encoder):
        """Test Phase 1/3 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("1/3")

        encoder._builder.cdisc_code.assert_called_with("C198367")
        assert result == mock_alias

    def test_phase_1a(self, encoder):
        """Test Phase 1A decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase 1A")

        encoder._builder.cdisc_code.assert_called_with("C199990")
        assert result == mock_alias

    def test_phase_1b(self, encoder):
        """Test Phase 1B decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("IB")

        encoder._builder.cdisc_code.assert_called_with("C199989")
        assert result == mock_alias

    def test_phase_2(self, encoder):
        """Test Phase 2 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase II")

        encoder._builder.cdisc_code.assert_called_with("C15601")
        assert result == mock_alias

    def test_phase_2_3(self, encoder):
        """Test Phase 2-3 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("2-3")

        encoder._builder.cdisc_code.assert_called_with("C15694")
        assert result == mock_alias

    def test_phase_2a(self, encoder):
        """Test Phase 2A decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("2A")

        encoder._builder.cdisc_code.assert_called_with("C49686")
        assert result == mock_alias

    def test_phase_2b(self, encoder):
        """Test Phase 2B decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("IIB")

        encoder._builder.cdisc_code.assert_called_with("C49688")
        assert result == mock_alias

    def test_phase_3(self, encoder):
        """Test Phase 3 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase III")

        encoder._builder.cdisc_code.assert_called_with("C15602")
        assert result == mock_alias

    def test_phase_3a(self, encoder):
        """Test Phase 3A decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("IIIA")

        encoder._builder.cdisc_code.assert_called_with("C49687")
        assert result == mock_alias

    def test_phase_3b(self, encoder):
        """Test Phase 3B decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("3B")

        encoder._builder.cdisc_code.assert_called_with("C49689")
        assert result == mock_alias

    def test_phase_4(self, encoder):
        """Test Phase 4 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("4")

        encoder._builder.cdisc_code.assert_called_with("C15603")
        assert result == mock_alias

    def test_phase_5(self, encoder):
        """Test Phase 5 decoding"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("V")

        encoder._builder.cdisc_code.assert_called_with("C47865")
        assert result == mock_alias

    def test_phase_unknown(self, encoder):
        """Test unknown phase decoding defaults to Not Applicable"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase Unknown")

        encoder._builder.cdisc_code.assert_called_with("C48660")
        encoder._errors.warning.assert_called()
        assert result == mock_alias

    def test_phase_empty_string(self, encoder):
        """Test empty phase string"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("")

        encoder._builder.cdisc_code.assert_called_with("C48660")
        encoder._errors.warning.assert_called()
        assert result == mock_alias

    @pytest.mark.parametrize(
        "alias",
        [
            "1-2",
            "1/2",
            "I-II",
            "I/II",
            "1/2/3",
            "1-2-3",
            "I/II/III",
            "I-II-III",
            "1/3",
            "1-3",
            "I/III",
            "I-III",
            "2-3",
            "2/3",
            "II-III",
            "II/III",
            "2/3/4",
            "2-3-4",
            "II/III/IV",
            "II-III-IV",
            "3/4",
            "3-4",
            "III/IV",
            "III-IV",
        ],
    )
    def test_phase_compound_aliases_resolve(self, encoder, alias):
        """Every compound-phase alias maps to a CDISC code (not the
        Not-Applicable fallback). Guards against the slash/Roman
        synonyms regressing — the FHIR round-trip lands a Roman-numeral
        form like ``"I/II"`` back in the encoder, and the assembler
        must keep round-tripping it to the correct CDISC concept.
        """
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        encoder.phase(alias)

        # Must NOT have fallen through to the Not-Applicable default.
        call = encoder._builder.cdisc_code.call_args
        assert call is not None, f"phase({alias!r}) made no cdisc_code call"
        assert call[0][0] != "C48660", (
            f"phase({alias!r}) fell through to Not-Applicable — "
            "expected a compound-phase concept ID."
        )


class TestEncoderPhaseTextForCode:
    """Encoder.phase_text_for_code — classmethod for code-first round-trip."""

    @pytest.mark.parametrize(
        "code,expected_first_alias",
        [
            ("C54721", "0"),
            ("C15600", "1"),
            ("C15601", "2"),
            ("C15602", "3"),
            ("C15603", "4"),
            ("C15693", "1-2"),
            ("C15694", "2-3"),
            ("C198366", "1/2/3"),
            ("C198367", "1/3"),
            ("C217024", "2/3/4"),
            ("C217025", "3/4"),
            ("C199990", "1A"),
            ("C49689", "3B"),
        ],
    )
    def test_known_codes_resolve(self, code, expected_first_alias):
        """Returns the first alias from the matching labels of ``codes.PHASE``."""
        assert Encoder.phase_text_for_code(code) == expected_first_alias

    def test_unknown_code_returns_none(self):
        """Unknown concept ID → None so the caller can fall back."""
        assert Encoder.phase_text_for_code("C99999999") is None

    def test_empty_code_returns_none(self):
        assert Encoder.phase_text_for_code("") is None


class TestEncoderDocumentStatus:
    """Test document_status encoding method"""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_document_status_approved(self, encoder):
        """Test APPROVED status decoding"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("APPROVED")

        encoder._builder.cdisc_code.assert_called_with("C25425")
        assert result == mock_code

    def test_document_status_draft(self, encoder):
        """Test DRAFT status decoding"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("DRAFT")

        encoder._builder.cdisc_code.assert_called_with("C85255")
        assert result == mock_code

    def test_document_status_dft(self, encoder):
        """Test DFT status decoding"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("DFT")

        encoder._builder.cdisc_code.assert_called_with("C85255")
        assert result == mock_code

    def test_document_status_final(self, encoder):
        """Test FINAL status decoding"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("FINAL")

        encoder._builder.cdisc_code.assert_called_with("C25508")
        assert result == mock_code

    def test_document_status_obsolete(self, encoder):
        """Test OBSOLETE status decoding"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("OBSOLETE")

        encoder._builder.cdisc_code.assert_called_with("C63553")
        assert result == mock_code

    def test_document_status_pending(self, encoder):
        """Test PENDING status decoding"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("PENDING")

        encoder._builder.cdisc_code.assert_called_with("C188862")
        assert result == mock_code

    def test_document_status_pending_review(self, encoder):
        """Test PENDING REVIEW status decoding"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("PENDING REVIEW")

        encoder._builder.cdisc_code.assert_called_with("C188862")
        assert result == mock_code

    def test_document_status_unknown(self, encoder):
        """Test unknown status defaults to Draft"""
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("UNKNOWN")

        encoder._builder.cdisc_code.assert_called_with("C85255")
        encoder._errors.warning.assert_called()
        assert result == mock_code

    def test_document_status_empty_string(self, encoder):
        """Test empty status string"""
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("")

        encoder._builder.cdisc_code.assert_called_with("C85255")
        encoder._errors.warning.assert_called()
        assert result == mock_code

    def test_document_status_lowercase(self, encoder):
        """Test lowercase status is normalized"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("approved")

        encoder._builder.cdisc_code.assert_called_with("C25425")
        assert result == mock_code


class TestEncoderAmendmentReason:
    """Test amendment_reason encoding method"""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_amendment_reason_regulatory_request(self, encoder):
        """Test Regulatory Agency Request To Amend"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Regulatory Agency Request To Amend")

        encoder._builder.cdisc_code.assert_called_with("C207612")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_new_guidance(self, encoder):
        """Test New Regulatory Guidance"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("New Regulatory Guidance")

        encoder._builder.cdisc_code.assert_called_with("C207608")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_irb_feedback(self, encoder):
        """Test IRB/IEC Feedback"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("IRB/IEC Feedback")

        encoder._builder.cdisc_code.assert_called_with("C207605")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_new_safety_info(self, encoder):
        """Test New Safety Information Available"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("New Safety Information Available")

        encoder._builder.cdisc_code.assert_called_with("C207609")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_manufacturing_change(self, encoder):
        """Test Manufacturing Change"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Manufacturing Change")

        encoder._builder.cdisc_code.assert_called_with("C207606")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_imp_addition(self, encoder):
        """Test IMP Addition"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("IMP Addition")

        encoder._builder.cdisc_code.assert_called_with("C207602")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_change_in_strategy(self, encoder):
        """Test Change In Strategy"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Change In Strategy")

        encoder._builder.cdisc_code.assert_called_with("C207601")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_change_in_standard_of_care(self, encoder):
        """Test Change In Standard Of Care"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Change In Standard Of Care")

        encoder._builder.cdisc_code.assert_called_with("C207600")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_new_data_available(self, encoder):
        """Test New Data Available (Other Than Safety Data)"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("New Data Available (Other Than Safety Data)")

        encoder._builder.cdisc_code.assert_called_with("C207607")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_investigator_feedback(self, encoder):
        """Test Investigator/Site Feedback"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Investigator/Site Feedback")

        encoder._builder.cdisc_code.assert_called_with("C207604")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_recruitment_difficulty(self, encoder):
        """Test Recruitment Difficulty"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Recruitment Difficulty")

        encoder._builder.cdisc_code.assert_called_with("C207611")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_inconsistency_error(self, encoder):
        """Test Inconsistency And/Or Error In The Protocol"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Inconsistency And/Or Error In The Protocol")

        encoder._builder.cdisc_code.assert_called_with("C207603")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_protocol_design_error(self, encoder):
        """Test Protocol Design Error"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Protocol Design Error")

        encoder._builder.cdisc_code.assert_called_with("C207610")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_other(self, encoder):
        """Test Other reason code with exact matching"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Other")

        # With exact matching, "Other" matches the "Other" entry in AMENDMENT_REASON
        encoder._builder.cdisc_code.assert_called_with("C17649")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_not_applicable(self, encoder):
        """Test Not Applicable"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Not Applicable")

        encoder._builder.cdisc_code.assert_called_with("C48660")
        assert result["code"] == mock_code
        assert result["other_reason"] == ""

    def test_amendment_reason_unknown_with_text(self, encoder):
        """Test unknown reason with custom text"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Custom reason text")

        encoder._builder.cdisc_code.assert_called_with("C17649")
        encoder._errors.warning.assert_called()
        assert result["code"] == mock_code
        assert result["other_reason"] == "Custom reason text"

    def test_amendment_reason_other_with_text(self, encoder):
        """Other with its text keeps the text (GitHub 102)"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Other: Regulatory agency request")

        encoder._builder.cdisc_code.assert_called_with("C17649")
        encoder._errors.warning.assert_not_called()
        assert result["code"] == mock_code
        assert result["other_reason"] == "Regulatory agency request"

    def test_amendment_reason_other_text_with_colon(self, encoder):
        """Other text containing a colon is kept whole"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("other: Site change: Paris")

        encoder._builder.cdisc_code.assert_called_with("C17649")
        assert result["other_reason"] == "Site change: Paris"

    def test_amendment_reason_other_no_text(self, encoder):
        """Other: with no text gives Other and empty text"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Other:")

        encoder._builder.cdisc_code.assert_called_with("C17649")
        assert result["other_reason"] == ""

    def test_amendment_reason_empty_string(self, encoder):
        """Test empty reason string"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("")

        encoder._builder.cdisc_code.assert_called_with("C17649")
        encoder._errors.warning.assert_called()
        assert result["code"] == mock_code
        assert result["other_reason"] == "No reason text found"

    def test_amendment_reason_none(self, encoder):
        """Test None reason"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason(None)

        encoder._builder.cdisc_code.assert_called_with("C17649")
        encoder._errors.warning.assert_called()
        assert result["code"] == mock_code
        assert result["other_reason"] == "No reason text found"


class TestEncoderEdgeCases:
    """Test edge cases and special scenarios"""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_phase_with_trial_keyword(self, encoder):
        """Test phase extraction removes TRIAL keyword"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("Phase I Trial")

        encoder._builder.cdisc_code.assert_called_with("C15600")
        assert result == mock_alias

    def test_phase_mixed_case(self, encoder):
        """Test phase with mixed case"""
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.phase("pHaSe Ii")

        encoder._builder.cdisc_code.assert_called_with("C15601")
        assert result == mock_alias

    def test_document_status_with_spaces(self, encoder):
        """Test document status with extra spaces"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.document_status("  DRAFT  ")

        encoder._builder.cdisc_code.assert_called_with("C85255")
        assert result == mock_code

    def test_amendment_reason_with_multiple_colons(self, encoder):
        """Unmatched text with colons is kept whole as the Other text"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason("Text:With:Multiple:Colons")

        encoder._builder.cdisc_code.assert_called_with("C17649")
        encoder._errors.warning.assert_called()
        assert result["other_reason"] == "Text:With:Multiple:Colons"

    def test_amendment_reason_only_colon(self, encoder):
        """A lone colon is unmatched text, kept as the Other text"""
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.amendment_reason(":")

        encoder._builder.cdisc_code.assert_called_with("C17649")
        encoder._errors.warning.assert_called()
        assert result["code"] == mock_code
        assert result["other_reason"] == ":"


class TestEncoderInterventionModel:
    """Test intervention_model encoding method (CDISC CT C99076)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_intervention_model_parallel(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_model("Parallel")

        encoder._builder.cdisc_code.assert_called_with("C82639")
        encoder._errors.info.assert_called()
        assert result == mock_code

    def test_intervention_model_crossover(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_model("Crossover")

        encoder._builder.cdisc_code.assert_called_with("C82637")
        assert result == mock_code

    def test_intervention_model_sequential(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_model("Sequential")

        encoder._builder.cdisc_code.assert_called_with("C142568")
        assert result == mock_code

    def test_intervention_model_factorial(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_model("Factorial")

        encoder._builder.cdisc_code.assert_called_with("C82638")
        assert result == mock_code

    def test_intervention_model_single_group(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_model("Single Group")

        encoder._builder.cdisc_code.assert_called_with("C82640")
        assert result == mock_code

    def test_intervention_model_empty_still_defaults_to_parallel(self, encoder):
        """The default is unchanged; what changes is that it is reportable."""
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_model("")

        encoder._builder.cdisc_code.assert_called_with("C82639")
        encoder._errors.warning.assert_called()
        assert result == mock_code
        # The returned Code cannot say it was defaulted; this can.
        assert encoder.decodes_intervention_model("") is False

    def test_intervention_model_unknown_still_defaults_to_parallel(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_model("NoSuchModel")

        encoder._builder.cdisc_code.assert_called_with("C82639")
        encoder._errors.warning.assert_called()
        assert result == mock_code
        assert encoder.decodes_intervention_model("NoSuchModel") is False


class TestEncoderDecodesInterventionModel:
    """``decodes_intervention_model`` — does this label reach C99076?

    Weighted to the cases that must answer True, because a False answer makes
    the assembler record a design as defaulted when the caller did state a
    model, which is the damaging direction.
    """

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    @pytest.mark.parametrize(
        "text",
        [
            "Parallel",
            "Crossover",
            "Cross-over",
            "Cross over",
            "Sequential",
            "Group Sequential",
            "Factorial",
            "Single Group",
            "Single-Group",
            "SingleGroup",
        ],
    )
    def test_every_mapped_label_decodes(self, encoder, text):
        assert encoder.decodes_intervention_model(text) is True

    @pytest.mark.parametrize("text", ["PARALLEL", "parallel", "  Parallel  "])
    def test_normalisation_matches_the_lookup(self, encoder, text):
        """Same casing and stripping as ``_lookup_code``, or the two drift."""
        assert encoder.decodes_intervention_model(text) is True

    @pytest.mark.parametrize("text", ["", "   ", None, "NoSuchModel"])
    def test_nothing_and_nonsense_do_not_decode(self, encoder, text):
        assert encoder.decodes_intervention_model(text) is False

    def test_a_near_miss_does_not_decode(self, encoder):
        """The map is exact-match: a label that reads right still misses.

        Recorded deliberately. ``intervention_model()`` returns Parallel for
        this input, and the point of the predicate is that the caller can see
        that it was not decoded.
        """
        assert encoder.decodes_intervention_model("Parallel Group") is False
        assert encoder.decodes_intervention_model("SINGLE_GROUP") is False

    def test_agrees_with_the_encoder_on_every_mapped_key(self, encoder):
        """One table, two readers — assert they cannot disagree."""
        encoder._builder.cdisc_code.return_value = Mock(spec=Code)
        for keys, _ in codes.INTERVENTION_MODEL:
            for key in keys:
                assert encoder.decodes_intervention_model(key) is True


class TestEncoderArmType:
    """Test arm_type encoding method (CDISC CT C174222)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_arm_type_experimental(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.arm_type("Experimental")

        encoder._builder.cdisc_code.assert_called_with("C174266")
        assert result == mock_code

    def test_arm_type_placebo_comparator(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.arm_type("Placebo Comparator")

        encoder._builder.cdisc_code.assert_called_with("C174268")
        assert result == mock_code

    def test_arm_type_active_comparator(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.arm_type("Active Comparator")

        encoder._builder.cdisc_code.assert_called_with("C174267")
        assert result == mock_code

    def test_arm_type_sham_comparator(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.arm_type("Sham Comparator")

        encoder._builder.cdisc_code.assert_called_with("C174269")
        assert result == mock_code

    def test_arm_type_no_intervention(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.arm_type("No Intervention")

        encoder._builder.cdisc_code.assert_called_with("C174270")
        assert result == mock_code

    def test_arm_type_empty_defaults_to_experimental(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.arm_type("")

        encoder._builder.cdisc_code.assert_called_with("C174266")
        encoder._errors.warning.assert_called()
        assert result == mock_code

    def test_arm_type_unknown_defaults_to_experimental(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.arm_type("WeirdArm")

        encoder._builder.cdisc_code.assert_called_with("C174266")
        encoder._errors.warning.assert_called()
        assert result == mock_code


class TestEncoderInterventionType:
    """Test intervention_type encoding method (CDISC CT C99078)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_intervention_type_drug(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type("Drug")

        encoder._builder.cdisc_code.assert_called_with("C1909")
        assert result == mock_code

    def test_intervention_type_device(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type("Device")

        encoder._builder.cdisc_code.assert_called_with("C16830")
        assert result == mock_code

    def test_intervention_type_behavioral(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type("Behavioral")

        encoder._builder.cdisc_code.assert_called_with("C15184")
        assert result == mock_code

    def test_intervention_type_procedure(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type("Procedure")

        encoder._builder.cdisc_code.assert_called_with("C98769")
        assert result == mock_code

    def test_intervention_type_biological(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type("Biological")

        encoder._builder.cdisc_code.assert_called_with("C307")
        assert result == mock_code

    @pytest.mark.parametrize(
        "text, code",
        [
            ("Combination Product", "C54696"),
            ("Diagnostic", "C18020"),
            ("Dietary Supplement", "C1505"),
            ("Non-Surgical Procedure", "C218507"),
            ("Surgery", "C15329"),
        ],
    )
    def test_intervention_type_m11_types(self, encoder, text, code):
        # GitHub 103: M11 intervention types C99078 holds.
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type(text)

        encoder._builder.cdisc_code.assert_called_with(code)
        encoder._errors.warning.assert_not_called()
        assert result == mock_code

    def test_intervention_type_empty_defaults_to_drug(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type("")

        encoder._builder.cdisc_code.assert_called_with("C1909")
        encoder._errors.warning.assert_called()
        assert result == mock_code

    def test_intervention_type_unknown_defaults_to_drug(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_type("NoSuchThing")

        encoder._builder.cdisc_code.assert_called_with("C1909")
        encoder._errors.warning.assert_called()
        assert result == mock_code


class TestEncoderInterventionRole:
    """Test intervention_role encoding method (CDISC CT C207417)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_intervention_role_investigational(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_role("Investigational Treatment")

        encoder._builder.cdisc_code.assert_called_with("C41161")
        assert result == mock_code

    def test_intervention_role_placebo_comparator(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_role("Placebo Comparator")

        encoder._builder.cdisc_code.assert_called_with("C753")
        assert result == mock_code

    def test_intervention_role_background(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_role("Background Treatment")

        encoder._builder.cdisc_code.assert_called_with("C165822")
        assert result == mock_code

    def test_intervention_role_empty_defaults_to_investigational(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_role("")

        encoder._builder.cdisc_code.assert_called_with("C41161")
        encoder._errors.warning.assert_called()
        assert result == mock_code

    def test_intervention_role_unknown_defaults_to_investigational(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.intervention_role("Mystery Role")

        encoder._builder.cdisc_code.assert_called_with("C41161")
        encoder._errors.warning.assert_called()
        assert result == mock_code


class TestEncoderAgeUnit:
    """Test age_unit encoding method (CDISC CT C66781)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_age_unit_years(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.age_unit("Years")

        encoder._builder.cdisc_code.assert_called_with("C29848")
        assert result == mock_code

    def test_age_unit_months(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.age_unit("Months")

        encoder._builder.cdisc_code.assert_called_with("C29846")
        assert result == mock_code

    def test_age_unit_weeks(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.age_unit("Weeks")

        encoder._builder.cdisc_code.assert_called_with("C29844")
        assert result == mock_code

    def test_age_unit_days(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.age_unit("Days")

        encoder._builder.cdisc_code.assert_called_with("C25301")
        assert result == mock_code

    def test_age_unit_empty_defaults_to_years(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.age_unit("")

        encoder._builder.cdisc_code.assert_called_with("C29848")
        encoder._errors.warning.assert_called()
        assert result == mock_code

    def test_age_unit_unknown_defaults_to_years(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.age_unit("Millennia")

        encoder._builder.cdisc_code.assert_called_with("C29848")
        encoder._errors.warning.assert_called()
        assert result == mock_code


class TestEncoderSex:
    """Test sex encoding method (CDISC CT C66732)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_sex_male(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.sex("Male")

        encoder._builder.cdisc_code.assert_called_with("C20197")
        assert result == mock_code

    def test_sex_female(self, encoder):
        mock_code = Mock(spec=Code)
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.sex("Female")

        encoder._builder.cdisc_code.assert_called_with("C16576")
        assert result == mock_code

    def test_sex_empty_defaults_to_female(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.sex("")

        encoder._builder.cdisc_code.assert_called_with("C16576")
        encoder._errors.warning.assert_called()
        assert result == mock_code

    def test_sex_unknown_defaults_to_female(self, encoder):
        mock_code = Mock(spec=Code, decode="The default")
        encoder._builder.cdisc_code.return_value = mock_code

        result = encoder.sex("Unknown")

        encoder._builder.cdisc_code.assert_called_with("C16576")
        encoder._errors.warning.assert_called()
        assert result == mock_code


class TestEncoderRoute:
    """Test route encoding method (CDISC CT C66729, returns AliasCode)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_route_oral(self, encoder):
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.route("Oral")

        encoder._builder.cdisc_code.assert_called_with("C38288")
        encoder._builder.alias_code.assert_called_with(mock_code)
        assert result == mock_alias

    def test_route_intravenous(self, encoder):
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.route("Intravenous")

        encoder._builder.cdisc_code.assert_called_with("C38276")
        assert result == mock_alias

    def test_route_empty_records_none(self, encoder):  # GitHub 96
        encoder._builder.codelist.return_value = {"terms": []}
        assert encoder.route("") is None
        encoder._errors.warning.assert_called()
        encoder._builder.cdisc_code.assert_not_called()

    def test_route_unknown_records_none(self, encoder):  # GitHub 96
        encoder._builder.codelist.return_value = {"terms": []}
        assert encoder.route("Telepathic") is None
        encoder._errors.warning.assert_called()
        encoder._builder.cdisc_code.assert_not_called()

    def test_route_from_the_code_list(self, encoder):  # GitHub 96
        mock_code = Mock(
            spec=Code, code="C38305", decode="Transdermal Route of Administration"
        )
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias
        encoder._builder.codelist.return_value = {
            "terms": [
                {
                    "conceptId": "C38305",
                    "preferredTerm": "Transdermal Route of Administration",
                    "submissionValue": "TRANSDERMAL",
                }
            ]
        }

        result = encoder.route("Transdermal")

        encoder._builder.codelist.assert_called_with("C66729")
        encoder._builder.cdisc_code.assert_called_with("C38305")
        assert result == mock_alias


class TestEncoderFrequency:
    """Test frequency encoding method (CDISC CT C71113, returns AliasCode)."""

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        errors = Mock(spec=Errors)
        return Encoder(builder, errors)

    def test_frequency_once_daily(self, encoder):
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.frequency("Once Daily")

        encoder._builder.cdisc_code.assert_called_with("C25473")
        encoder._builder.alias_code.assert_called_with(mock_code)
        assert result == mock_alias

    def test_frequency_twice_daily(self, encoder):
        mock_code = Mock(spec=Code)
        mock_alias = Mock(spec=AliasCode)
        encoder._builder.cdisc_code.return_value = mock_code
        encoder._builder.alias_code.return_value = mock_alias

        result = encoder.frequency("BID")

        encoder._builder.cdisc_code.assert_called_with("C64496")
        assert result == mock_alias

    def test_frequency_empty_records_none(self, encoder):  # GitHub 96
        encoder._builder.codelist.return_value = {"terms": []}
        assert encoder.frequency("") is None
        encoder._errors.warning.assert_called()

    def test_frequency_unknown_records_none(self, encoder):  # GitHub 96
        encoder._builder.codelist.return_value = {"terms": []}
        assert encoder.frequency("V2 to Vn") is None
        encoder._errors.warning.assert_called()
        encoder._builder.cdisc_code.assert_not_called()


class TestEncoderCtTerm:  # GitHub 96
    TERMS: ClassVar[dict] = {
        "terms": [
            {
                "conceptId": "C87541",
                "preferredTerm": "Lyophilized Powder Dosage Form",
                "submissionValue": "POWDER, LYOPHILIZED",
                "synonyms": ["Freeze-dried powder"],
            }
        ]
    }

    @pytest.fixture
    def encoder(self):
        builder = Mock(spec=Builder)
        builder.codelist.return_value = self.TERMS
        builder.cdisc_code.side_effect = lambda code, decode="": Mock(
            spec=Code, code=code, decode=decode
        )
        return Encoder(builder, Mock(spec=Errors))

    @pytest.mark.parametrize(
        "text",
        [
            "Lyophilized Powder",
            "lyophilized  powder",
            "POWDER, LYOPHILIZED",
            "Lyophilized Powder Dosage Form",
            "C87541",
            "freeze-dried powder",
        ],
    )
    def test_matches(self, encoder, text):
        assert encoder.ct_term("C66726", text, "Dosage Form").code == "C87541"

    def test_suffix_only_when_given(self, encoder):
        assert encoder.ct_term("C66726", "Lyophilized Powder") is None

    def test_no_match_or_no_text(self, encoder):
        assert encoder.ct_term("C66726", "Sterile Solution", "Dosage Form") is None
        assert encoder.ct_term("C66726", "", "Dosage Form") is None

    def test_codelist_not_loaded(self, encoder):
        encoder._builder.codelist.return_value = None
        assert encoder.ct_term("C66726", "Lyophilized Powder", "Dosage Form") is None
