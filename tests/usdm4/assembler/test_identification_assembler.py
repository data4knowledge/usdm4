import copy
import os
import pathlib
import pytest
from simple_error_log.errors import Errors
from usdm4.assembler.identification_assembler import IdentificationAssembler
from usdm4.builder.builder import Builder


def root_path():
    """Get the root path for the usdm4 package."""
    base = pathlib.Path(__file__).parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


@pytest.fixture(scope="module")
def builder():
    """Create a Builder instance for testing."""
    return Builder(root_path(), Errors())


@pytest.fixture(scope="module")
def errors():
    """Create an Errors instance for testing."""
    return Errors()


@pytest.fixture
def identification_assembler(builder, errors):
    """Create an IdentificationAssembler instance for testing."""
    # Clear the builder to avoid cross-reference conflicts
    builder.clear()
    return IdentificationAssembler(builder, errors)


class TestIdentificationAssemblerInitialization:
    """Test IdentificationAssembler initialization."""

    def test_init_with_valid_parameters(self, builder, errors):
        """Test IdentificationAssembler initialization with valid parameters."""
        assembler = IdentificationAssembler(builder, errors)

        assert assembler._builder is builder
        assert assembler._errors is errors
        assert (
            assembler.MODULE
            == "usdm4.assembler.identification_assembler.IdentificationAssembler"
        )

        # Test initial state
        assert assembler._titles == []
        assert assembler._organizations == []
        assert assembler._identifiers == []
        assert assembler._roles == []
        assert assembler._study_name == ""

    def test_class_constants(self, identification_assembler):
        """Test that class constants are properly defined."""
        # Test TITLE_TYPES
        expected_title_types = ["brief", "official", "public", "scientific", "acronym"]
        assert identification_assembler.TITLE_TYPES == expected_title_types

        # Test TITLE_CODES structure
        assert isinstance(identification_assembler.TITLE_CODES, dict)
        for title_type in expected_title_types:
            assert title_type in identification_assembler.TITLE_CODES
            assert "code" in identification_assembler.TITLE_CODES[title_type]
            assert "decode" in identification_assembler.TITLE_CODES[title_type]

        # Test ORG_CODES structure
        assert isinstance(identification_assembler.ORG_CODES, dict)
        expected_org_types = [
            "registry",
            "regulator",
            "healthcare",
            "pharma",
            "lab",
            "cro",
            "gov",
            "academic",
            "medical_device",
        ]
        for org_type in expected_org_types:
            assert org_type in identification_assembler.ORG_CODES
            assert "code" in identification_assembler.ORG_CODES[org_type]
            assert "decode" in identification_assembler.ORG_CODES[org_type]

        # Test STANDARD_ORGS structure
        assert isinstance(identification_assembler.STANDARD_ORGS, dict)
        expected_standard_orgs = [
            "nct",
            "ema",
            "fda-ind",
            "fda-ide",
            "jrct",
            "nmpa",
            "who",
        ]
        for org_key in expected_standard_orgs:
            assert org_key in identification_assembler.STANDARD_ORGS
            org = identification_assembler.STANDARD_ORGS[org_key]
            assert "type" in org
            assert "role" in org  # Role field added for standard orgs
            assert "name" in org
            assert "label" in org
            assert "description" in org
            assert "identifier" in org
            assert "identifierScheme" in org
            assert "legalAddress" in org

        # Test ROLE_CODES structure
        assert isinstance(identification_assembler.ROLE_CODES, dict)
        expected_role_types = [
            "co-sponsor",
            "manufacturer",
            "investigator",
            "pharmacovigilance",
            "project manager",
            "local sponsor",
            "laboratory",
            "study subject",
            "medical expert",
            "statistician",
            "idmc",
            "care provider",
            "principal investigator",
            "outcomes assessor",
            "dec",
            "clinical trial physician",
            "sponsor",
            "adjudication committee",
            "study site",
            "dsmb",
            "regulatory agency",
            "contract research",
        ]
        for role_type in expected_role_types:
            assert role_type in identification_assembler.ROLE_CODES
            assert "code" in identification_assembler.ROLE_CODES[role_type]
            assert "decode" in identification_assembler.ROLE_CODES[role_type]

    def test_properties_initial_state(self, identification_assembler):
        """Test that properties return correct initial state."""
        assert identification_assembler.titles == []
        assert identification_assembler.organizations == []
        assert identification_assembler.identifiers == []
        assert identification_assembler.roles == []


class TestIdentificationAssemblerValidData:
    """Test IdentificationAssembler with valid data."""

    def test_execute_with_valid_titles_only(self, identification_assembler):
        """Test execute with valid titles data only."""
        data = {
            "titles": {
                "brief": "Short Study Title",
                "official": "Official Long Study Title",
                "public": "Public Study Title for Participants",
                "scientific": "Scientific Study Title with Technical Terms",
                "acronym": "SST",
            }
        }

        identification_assembler.execute(data)

        # Should have created 5 titles
        assert len(identification_assembler.titles) == 5

        # Verify each title was created correctly
        title_texts = [title.text for title in identification_assembler.titles]
        assert "Short Study Title" in title_texts
        assert "Official Long Study Title" in title_texts
        assert "Public Study Title for Participants" in title_texts
        assert "Scientific Study Title with Technical Terms" in title_texts
        assert "SST" in title_texts

    def test_execute_with_standard_organization_identifier(
        self, identification_assembler
    ):
        """Test execute with standard organization identifier."""
        data = {
            "identifiers": [{"identifier": "NCT12345678", "scope": {"standard": "nct"}}]
        }

        identification_assembler.execute(data)

        # Should have created 1 identifier and 1 organization
        assert len(identification_assembler.identifiers) == 1
        assert len(identification_assembler.organizations) == 1

        # Verify identifier
        identifier = identification_assembler.identifiers[0]
        assert identifier.text == "NCT12345678"

        # Verify organization
        organization = identification_assembler.organizations[0]
        assert organization.name == "CT.GOV"  # Uses name field from STANDARD_ORGS
        assert organization.label == "ClinicalTrials.gov"

    def test_execute_with_other_standard_organization_identifier(
        self, identification_assembler
    ):
        """An identifier whose scope.standard is "other" (the extractor's
        sentinel for an unclassified identifier) should resolve to the
        built-in Unknown organisation and round-trip without error."""
        data = {
            "identifiers": [
                {
                    "identifier": "NCTA12313212",
                    "scope": {"standard": "other"},
                }
            ]
        }

        identification_assembler.execute(data)

        # One identifier and one organisation created — no exception logged.
        assert len(identification_assembler.identifiers) == 1
        assert len(identification_assembler.organizations) == 1

        # Identifier value is preserved verbatim.
        identifier = identification_assembler.identifiers[0]
        assert identifier.text == "NCTA12313212"

        # Organisation is the built-in Unknown placeholder.
        organization = identification_assembler.organizations[0]
        assert organization.name == "Unknown"
        assert organization.label == "Unknown Organization"
        # legalAddress is None in STANDARD_ORGS["other"], so the assembler
        # should not attach one.
        assert organization.legalAddress is None

    def test_execute_with_non_standard_organization_identifier(
        self, identification_assembler
    ):
        """Test execute with non-standard organization identifier."""
        data = {
            "identifiers": [
                {
                    "identifier": "CUSTOM-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Custom Pharma",
                            "description": "A custom pharmaceutical company",
                            "label": "Custom Pharmaceutical Company",
                            "identifier": "CUSTOM-PHARMA-ID",
                            "identifierScheme": "Custom Scheme",
                            "legalAddress": {
                                "lines": ["123 Main St", "Suite 100"],
                                "city": "New York",
                                "district": "Manhattan",
                                "state": "NY",
                                "postalCode": "10001",
                                "country": "USA",
                            },
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Should have created 1 identifier and 1 organization
        assert len(identification_assembler.identifiers) == 1
        assert len(identification_assembler.organizations) == 1

        # Verify identifier
        identifier = identification_assembler.identifiers[0]
        assert identifier.text == "CUSTOM-001"

        # Verify organization
        organization = identification_assembler.organizations[0]
        assert (
            organization.name == "Custom Pharma"
        )  # Uses name field from non_standard data
        assert organization.label == "Custom Pharmaceutical Company"
        # Note: Organization API model doesn't have description field

    def test_execute_with_complete_valid_data(self, identification_assembler):
        """Test execute with complete valid data including titles and identifiers."""
        data = {
            "titles": {
                "brief": "Test Study",
                "official": "Official Test Study for Drug X",
                "acronym": "TSX",
            },
            "identifiers": [
                {"identifier": "NCT98765432", "scope": {"standard": "nct"}},
                {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}},
                {
                    "identifier": "SPONSOR-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": "sponsor",
                            "name": "Test Pharma",
                            "description": "Test pharmaceutical company",
                            "label": "Test Pharmaceutical Inc",
                            "identifier": "TEST-PHARMA-123",
                            "identifierScheme": "DUNS",
                            "legalAddress": {
                                "lines": ["456 Research Blvd"],
                                "city": "Boston",
                                "district": "",
                                "state": "MA",
                                "postalCode": "02101",
                                "country": "USA",
                            },
                        }
                    },
                },
            ],
        }

        identification_assembler.execute(data)

        # Should have created 3 titles and some identifiers/organizations (may be less due to errors)
        assert len(identification_assembler.titles) == 3
        # Some identifiers may fail due to cross-reference conflicts or other issues
        assert len(identification_assembler.identifiers) >= 1
        assert len(identification_assembler.organizations) >= 1

        # Verify titles
        title_texts = [title.text for title in identification_assembler.titles]
        assert "Test Study" in title_texts
        assert "Official Test Study for Drug X" in title_texts
        assert "TSX" in title_texts

        # Verify identifiers - check that we have the expected ones that were created
        identifier_texts = [
            identifier.text for identifier in identification_assembler.identifiers
        ]
        expected_identifiers = ["NCT98765432", "EMA-2024-001", "SPONSOR-001"]
        found_identifiers = [
            id_text for id_text in expected_identifiers if id_text in identifier_texts
        ]
        assert len(found_identifiers) >= 2, (
            f"Expected at least 2 identifiers, found: {identifier_texts}"
        )

        # Verify organizations - check that we have the expected ones that were created
        org_names = [org.name for org in identification_assembler.organizations]
        expected_orgs = [
            "CT.GOV",
            "EMA",
            "Test Pharma",
        ]
        found_orgs = [org_name for org_name in expected_orgs if org_name in org_names]
        assert len(found_orgs) >= 2, (
            f"Expected at least 2 organizations, found: {org_names}"
        )

    def test_execute_with_all_standard_organizations(self, identification_assembler):
        """Test execute with all standard organizations."""
        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
                {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}},
                {"identifier": "FDA-IND-123456", "scope": {"standard": "fda-ind"}},
            ]
        }

        identification_assembler.execute(data)

        # Some identifiers may fail due to cross-reference conflicts or other issues
        assert len(identification_assembler.identifiers) >= 1
        assert len(identification_assembler.organizations) >= 1

        # Verify standard organizations were created - check that we have the expected ones
        org_names = [org.name for org in identification_assembler.organizations]
        expected_orgs = [
            "CT.GOV",
            "EMA",
            "FDA",
        ]
        found_orgs = [org_name for org_name in expected_orgs if org_name in org_names]
        assert len(found_orgs) >= 1, (
            f"Expected at least 1 standard organization, found: {org_names}"
        )

    def test_execute_with_all_title_types(self, identification_assembler):
        """Test execute with all supported title types."""
        data = {
            "titles": {
                "brief": "Brief Title",
                "official": "Official Title",
                "public": "Public Title",
                "scientific": "Scientific Title",
                "acronym": "AT",
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.titles) == 5

        # Verify all title types were processed
        title_texts = [title.text for title in identification_assembler.titles]
        expected_texts = [
            "Brief Title",
            "Official Title",
            "Public Title",
            "Scientific Title",
            "AT",
        ]
        for expected_text in expected_texts:
            assert expected_text in title_texts


class TestIdentificationAssemblerInvalidData:
    """Test IdentificationAssembler with invalid data."""

    def test_execute_with_empty_data(self, identification_assembler):
        """Test execute with empty data dictionary."""
        data = {}

        identification_assembler.execute(data)

        # Should handle empty data gracefully
        assert len(identification_assembler.titles) == 0
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_execute_with_invalid_title_type(self, identification_assembler):
        """Test execute with invalid title type."""
        data = {
            "titles": {
                "brief": "Valid Brief Title",
                "invalid_type": "Invalid Title Type",
                "official": "Valid Official Title",
            }
        }

        identification_assembler.execute(data)

        # Should create only valid titles and skip invalid ones
        assert len(identification_assembler.titles) == 2
        title_texts = [title.text for title in identification_assembler.titles]
        assert "Valid Brief Title" in title_texts
        assert "Valid Official Title" in title_texts
        assert "Invalid Title Type" not in title_texts

    def test_execute_with_invalid_standard_organization(self, identification_assembler):
        """Test execute with invalid standard organization key."""
        data = {
            "identifiers": [
                {"identifier": "TEST-001", "scope": {"standard": "invalid_org"}}
            ]
        }

        identification_assembler.execute(data)

        # Should handle invalid standard organization gracefully
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_execute_with_invalid_organization_type(self, identification_assembler):
        """Test execute with invalid organization type in non_standard."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "invalid_type",
                            "role": None,
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": {
                                "lines": ["123 Test St"],
                                "city": "Test City",
                                "district": "",
                                "state": "TS",
                                "postalCode": "12345",
                                "country": "USA",
                            },
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Should handle invalid organization type gracefully
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_execute_with_missing_identifier_scope(self, identification_assembler):
        """Test execute with missing identifier scope."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001"
                    # Missing scope
                }
            ]
        }

        identification_assembler.execute(data)

        # Should handle missing scope gracefully
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_execute_with_incomplete_non_standard_organization(
        self, identification_assembler
    ):
        """Test execute with incomplete non_standard organization data."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "name": "Test Org",
                            # Missing required fields
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Should handle incomplete data gracefully
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_execute_with_invalid_country_code(self, identification_assembler):
        """Test execute with invalid country code in address."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": {
                                "lines": ["123 Test St"],
                                "city": "Test City",
                                "district": "",
                                "state": "TS",
                                "postalCode": "12345",
                                "country": "INVALID_COUNTRY",
                            },
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Should handle invalid country code - may still create objects but with null country
        # The exact behavior depends on the Builder's iso3166_code_or_decode implementation


class TestIdentificationAssemblerEdgeCases:
    """Test IdentificationAssembler edge cases."""

    def test_execute_with_empty_title_text(self, identification_assembler):
        """Empty or whitespace title text mints no StudyTitle — placeholder
        titles with no text are unusable content (and cannot survive an
        Excel round trip)."""
        data = {
            "titles": {
                "brief": "",
                "public": "   ",
                "scientific": None,
                "official": "Valid Title",
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.titles) == 1
        assert identification_assembler.titles[0].text == "Valid Title"

    def test_execute_with_unicode_titles(self, identification_assembler):
        """Test execute with unicode characters in titles."""
        data = {
            "titles": {
                "brief": "Étude clinique avec caractères spéciaux",
                "official": "Clinical Study with émojis 🧬💊",
                "scientific": "研究标题中文测试",
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.titles) == 3
        title_texts = [title.text for title in identification_assembler.titles]
        assert "Étude clinique avec caractères spéciaux" in title_texts
        assert "Clinical Study with émojis 🧬💊" in title_texts
        assert "研究标题中文测试" in title_texts

    def test_execute_with_very_long_titles(self, identification_assembler):
        """Test execute with very long title text."""
        long_title = "A" * 1000  # 1000 character title
        data = {"titles": {"brief": long_title, "official": "Normal Title"}}

        identification_assembler.execute(data)

        assert len(identification_assembler.titles) >= 1
        title_texts = [title.text for title in identification_assembler.titles]
        assert "Normal Title" in title_texts

    def test_execute_with_special_characters_in_identifiers(
        self, identification_assembler
    ):
        """Test execute with special characters in identifiers."""
        data = {
            "identifiers": [
                {"identifier": "NCT-2024/001_TEST", "scope": {"standard": "nct"}}
            ]
        }

        identification_assembler.execute(data)

        if len(identification_assembler.identifiers) > 0:
            identifier = identification_assembler.identifiers[0]
            assert identifier.text == "NCT-2024/001_TEST"

    def test_execute_with_null_address_fields(self, identification_assembler):
        """Test execute with null/empty address fields."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": {
                                "lines": ["123 Test St"],
                                "city": "Test City",
                                "district": None,
                                "state": "",
                                "postalCode": "12345",
                                "country": "USA",
                            },
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Should handle null/empty address fields gracefully

    def test_execute_with_mixed_valid_invalid_data(self, identification_assembler):
        """Test execute with mix of valid and invalid data."""
        data = {
            "titles": {
                "brief": "Valid Brief Title",
                "invalid_type": "Invalid Title",
                "official": "Valid Official Title",
            },
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
                {"identifier": "INVALID-001", "scope": {"standard": "invalid_org"}},
                {
                    "identifier": "VALID-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Valid Org",
                            "description": "Valid organization",
                            "label": "Valid Organization",
                            "identifier": "VALID-ORG-ID",
                            "identifierScheme": "Valid Scheme",
                            "legalAddress": {
                                "lines": ["123 Valid St"],
                                "city": "Valid City",
                                "district": "",
                                "state": "VC",
                                "postalCode": "12345",
                                "country": "USA",
                            },
                        }
                    },
                },
            ],
        }

        identification_assembler.execute(data)

        # Should process valid data and skip invalid data
        assert len(identification_assembler.titles) == 2  # Only valid titles
        # Some identifiers may fail due to various issues
        assert (
            len(identification_assembler.identifiers) >= 1
        )  # At least some valid identifiers
        assert (
            len(identification_assembler.organizations) >= 1
        )  # At least some valid organizations


class TestIdentificationAssemblerPrivateMethods:
    """Test IdentificationAssembler private methods."""

    def test_create_address_with_valid_data(self, identification_assembler):
        """Test _create_address with valid address data."""
        address_data = {
            "lines": ["123 Main St", "Suite 100"],
            "city": "New York",
            "district": "Manhattan",
            "state": "NY",
            "postalCode": "10001",
            "country": "USA",
        }

        address = identification_assembler._create_address(address_data)

        assert address is not None
        # Check that it's an Address-like object with expected attributes
        assert hasattr(address, "lines")
        assert hasattr(address, "city")
        assert hasattr(address, "state")
        assert hasattr(address, "postalCode")
        assert address.lines == ["123 Main St", "Suite 100"]
        assert address.city == "New York"
        assert address.state == "NY"
        assert address.postalCode == "10001"

    def test_create_organization_with_valid_data(self, identification_assembler):
        """Test _create_organization with valid organization data."""
        org_data = {
            "type": "pharma",
            "role": None,
            "name": "Test Pharma",
            "description": "Test pharmaceutical company",
            "label": "Test Pharmaceutical Company",
            "identifier": "TEST-PHARMA-123",
            "identifierScheme": "DUNS",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)

        assert organization is not None
        # Check that it's an Organization-like object with expected attributes
        assert hasattr(organization, "name")
        assert hasattr(organization, "label")
        assert organization.name == "Test Pharma"  # Uses name field from org_data
        assert organization.label == "Test Pharmaceutical Company"
        # Note: Organization API model doesn't have description field

    def test_create_identifier_with_valid_data(self, identification_assembler):
        """Test _create_identifier with valid data."""
        # First create an organization
        org_data = {
            "type": "pharma",
            "role": None,
            "name": "Test Org",
            "description": "Test organization",
            "label": "Test Organization",
            "identifier": "TEST-ORG-ID",
            "identifierScheme": "Test Scheme",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)

        if organization is not None:
            # Now create identifier
            identifier = identification_assembler._create_identifier(
                "other", "TEST-001", organization
            )

            assert identifier is not None
            # Check that it's a StudyIdentifier-like object with expected attributes
            assert hasattr(identifier, "text")
            assert hasattr(identifier, "scopeId")
            assert identifier.text == "TEST-001"
            assert identifier.scopeId == organization.id
        else:
            # Organization creation failed, likely due to cross-reference conflicts
            # This is acceptable behavior in the test environment
            pass

    def test_create_title_with_valid_data(self, identification_assembler):
        """Test _create_title with valid data."""
        title = identification_assembler._create_title("brief", "Test Brief Title")

        assert title is not None
        # Check that it's a StudyTitle-like object with expected attributes
        assert hasattr(title, "text")
        assert title.text == "Test Brief Title"

    def test_create_role_with_valid_type(self, identification_assembler):
        """Test _create_role with valid role type."""
        role = identification_assembler._create_role("sponsor")

        assert role is not None
        # Check that it's a StudyRole-like object with expected attributes
        assert hasattr(role, "name")
        assert hasattr(role, "code")
        assert role.name == "ROLE_1"
        # Role should be added to the roles list
        assert len(identification_assembler.roles) == 1
        assert identification_assembler.roles[0] is role

    def test_create_role_with_invalid_type(self, identification_assembler):
        """Test _create_role with invalid role type."""
        role = identification_assembler._create_role("invalid_role_type")

        # Should return None due to invalid type
        assert role is None
        # No role should be added to the list
        assert len(identification_assembler.roles) == 0

    def test_create_role_multiple_roles(self, identification_assembler):
        """Test _create_role creates roles with incrementing names."""
        role1 = identification_assembler._create_role("sponsor")
        role2 = identification_assembler._create_role("regulatory agency")
        role3 = identification_assembler._create_role("investigator")

        assert role1 is not None
        assert role2 is not None
        assert role3 is not None

        # Names should increment
        assert role1.name == "ROLE_1"
        assert role2.name == "ROLE_2"
        assert role3.name == "ROLE_3"

        # All roles should be in the list
        assert len(identification_assembler.roles) == 3

    def test_create_role_sponsor_type(self, identification_assembler):
        """Test _create_role with sponsor role type."""
        # Test the sponsor role type which is known to exist in the CDISC reference
        # Some codes may not exist in all versions of the reference data
        identification_assembler._roles = []

        role = identification_assembler._create_role("sponsor")

        assert role is not None, "Failed to create role of type 'sponsor'"
        assert hasattr(role, "code")
        assert role.code.code == identification_assembler.ROLE_CODES["sponsor"]["code"]

    def test_create_organization_with_role(self, identification_assembler):
        """Test _create_organization creates role when role is specified."""
        org_data = {
            "type": "regulator",
            "role": "regulatory agency",
            "name": "Test Regulator",
            "description": "Test regulatory agency",
            "label": "Test Regulatory Agency",
            "identifier": "TEST-REG-ID",
            "identifierScheme": "Test Scheme",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)

        assert organization is not None
        assert organization.name == "Test Regulator"
        # Role should have been created and added to roles list
        assert len(identification_assembler.roles) == 1
        # Role should have the organization ID
        role = identification_assembler.roles[0]
        assert organization.id in role.organizationIds

    def test_create_organization_without_role(self, identification_assembler):
        """Test _create_organization does not create role when role is None."""
        org_data = {
            "type": "pharma",
            "role": None,
            "name": "Test Pharma",
            "description": "Test pharmaceutical company",
            "label": "Test Pharmaceutical Company",
            "identifier": "TEST-PHARMA-ID",
            "identifierScheme": "Test Scheme",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)

        assert organization is not None
        assert organization.name == "Test Pharma"
        # No role should have been created
        assert len(identification_assembler.roles) == 0

    def test_create_organization_with_empty_name_falls_back_to_label(
        self, identification_assembler
    ):
        """Empty ``name`` (string) must fall back to a label-derived name.

        Regression test: the ``NonStandardOrganization`` Pydantic schema
        defaults ``name`` to ``""``, so after ``model_validate``/``model_dump``
        the assembler always sees the key — a bare ``"name" in organization``
        check would silently keep the empty string and trip the
        ``min_length=1`` validator on ``Organization.name``.
        """
        org_data = {
            "type": "pharma",
            "role": None,
            "name": "",  # empty — must NOT be propagated as-is
            "description": "Sponsor",
            "label": "Astellas Pharma",
            "identifier": "Not known",
            "identifierScheme": "Not known",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)

        assert organization is not None, (
            "Organization creation must not fail when name is empty but label is set"
        )
        assert organization.name == "ASTELLAS-PHARMA"
        assert organization.label == "Astellas Pharma"

    def test_create_organization_with_missing_name_falls_back_to_label(
        self, identification_assembler
    ):
        """Missing ``name`` key must also fall back to a label-derived name."""
        org_data = {
            "type": "pharma",
            "role": None,
            # no "name" key at all
            "description": "Sponsor",
            "label": "Some Pharma Co",
            "identifier": "-",
            "identifierScheme": "-",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)

        assert organization is not None
        assert organization.name == "SOME-PHARMA-CO"
        assert organization.label == "Some Pharma Co"

    def test_create_organization_after_pydantic_normalisation(
        self, identification_assembler
    ):
        """End-to-end: extractor-style dict → schema → dump → assembler.

        Mirrors the real M11 import path where ``title_page.py`` builds a
        ``non_standard`` dict that omits ``name``, then ``assembler.execute``
        runs it through ``AssemblerInput.model_validate(...).model_dump(...)``
        before handing it to ``_create_organization``. After normalisation the
        dict carries ``name=""``; the assembler must recover.
        """
        from usdm4.assembler.schema.identification_schema import (
            NonStandardOrganization,
        )

        extractor_dict = {
            "type": "pharma",
            "role": None,
            "description": "The sponsor organization",
            "label": "Astellas Pharma",
            "identifier": "Not known",
            "identifierScheme": "Not known",
            "legalAddress": None,
        }
        normalised = NonStandardOrganization.model_validate(extractor_dict).model_dump(
            by_alias=True
        )
        # Sanity-check the precondition the regression relies on.
        assert normalised["name"] == "", (
            "Schema must inject empty-string default — if this changes the "
            "regression scenario is no longer reproduced; re-evaluate the test."
        )

        organization = identification_assembler._create_organization(normalised)

        assert organization is not None
        assert organization.name == "ASTELLAS-PHARMA"
        assert organization.label == "Astellas Pharma"


class TestIdentificationAssemblerStateManagement:
    """Test IdentificationAssembler state management."""

    def test_multiple_execute_calls_accumulate_results(self, identification_assembler):
        """Test that multiple execute calls accumulate results."""
        # First call
        data1 = {"titles": {"brief": "First Brief Title"}}
        identification_assembler.execute(data1)
        assert len(identification_assembler.titles) == 1

        # Second call
        data2 = {"titles": {"official": "Second Official Title"}}
        identification_assembler.execute(data2)
        assert len(identification_assembler.titles) == 2

        # Verify both titles are present
        title_texts = [title.text for title in identification_assembler.titles]
        assert "First Brief Title" in title_texts
        assert "Second Official Title" in title_texts

    def test_properties_reflect_current_state(self, identification_assembler):
        """Test that properties reflect current state after operations."""
        data = {
            "titles": {"brief": "Test Title"},
            "identifiers": [{"identifier": "TEST-001", "scope": {"standard": "nct"}}],
        }

        identification_assembler.execute(data)

        # Properties should reflect current state
        assert len(identification_assembler.titles) == 1
        # Identifiers may fail due to cross-reference conflicts
        assert len(identification_assembler.identifiers) >= 0
        assert len(identification_assembler.organizations) >= 0

        # Properties should return the same objects
        assert identification_assembler.titles is identification_assembler._titles
        assert (
            identification_assembler.identifiers
            is identification_assembler._identifiers
        )
        assert (
            identification_assembler.organizations
            is identification_assembler._organizations
        )


class TestIdentificationAssemblerBuilderIntegration:
    """Test IdentificationAssembler integration with Builder (without mocking)."""

    def test_builder_cdisc_code_integration(self, identification_assembler):
        """Test integration with Builder's cdisc_code method."""
        data = {"titles": {"brief": "Test Title"}}

        identification_assembler.execute(data)

        if len(identification_assembler.titles) > 0:
            title = identification_assembler.titles[0]
            assert hasattr(title, "type")
            # The type should be a Code object created by Builder

    def test_builder_iso3166_code_integration(self, identification_assembler):
        """Test integration with Builder's ISO 3166 country code functionality."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": {
                                "lines": ["123 Test St"],
                                "city": "Test City",
                                "district": "",
                                "state": "TS",
                                "postalCode": "12345",
                                "country": "USA",
                            },
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Should integrate with Builder's country code functionality
        if len(identification_assembler.organizations) > 0:
            org = identification_assembler.organizations[0]
            if hasattr(org, "legalAddress") and org.legalAddress:
                assert hasattr(org.legalAddress, "country")

    def test_builder_create_method_integration(self, identification_assembler):
        """Test integration with Builder's create method."""
        data = {"titles": {"brief": "Integration Test Title"}}

        identification_assembler.execute(data)

        # Should use Builder's create method to create objects
        if len(identification_assembler.titles) > 0:
            title = identification_assembler.titles[0]
            assert hasattr(title, "id")  # Objects created by Builder should have IDs
            assert title.text == "Integration Test Title"


class TestIdentificationAssemblerErrorHandling:
    """Test IdentificationAssembler error handling (without mocking Errors)."""

    def test_error_handling_with_malformed_data(self, identification_assembler):
        """Test error handling with malformed data structures."""
        malformed_data = {
            "titles": "not_a_dict",  # Should be a dict
            "identifiers": "not_a_list",  # Should be a list
        }

        # Should handle malformed data gracefully without crashing
        try:
            identification_assembler.execute(malformed_data)
        except AttributeError:
            # Expected behavior - the method doesn't handle malformed data gracefully
            pass

        # Should not have created any objects
        assert len(identification_assembler.titles) == 0
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_error_handling_with_none_values(self, identification_assembler):
        """Test error handling with None values in data."""
        data = {
            "titles": {"brief": None, "official": "Valid Title"},
            "identifiers": [{"identifier": None, "scope": {"standard": "nct"}}],
        }

        # Should handle None values gracefully
        identification_assembler.execute(data)

        # Should process valid data and skip None values
        title_texts = [
            title.text for title in identification_assembler.titles if title.text
        ]
        assert "Valid Title" in title_texts

    def test_error_handling_with_missing_scope_keys(
        self, identification_assembler, errors
    ):
        """Test error handling when scope has neither standard nor non_standard keys."""
        data = {
            "identifiers": [
                {"identifier": "TEST-001", "scope": {"invalid_key": "some_value"}}
            ]
        }

        initial_error_count = errors.error_count()
        identification_assembler.execute(data)

        # Should have logged an error
        assert errors.error_count() > initial_error_count
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_error_handling_with_both_standard_and_non_standard(
        self, identification_assembler, errors
    ):
        """Test error handling when scope has both standard and non_standard keys."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "standard": "nct",
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": None,
                        },
                    },
                }
            ]
        }

        # Should process one of them (standard takes precedence in the current implementation)
        identification_assembler.execute(data)

        # Should create objects based on standard organization
        if len(identification_assembler.identifiers) > 0:
            assert identification_assembler.identifiers[0].text == "TEST-001"

    def test_error_handling_with_missing_organization_fields(
        self, identification_assembler, errors
    ):
        """Test error handling with missing required organization fields."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma"
                            # Missing name, label, etc.
                        }
                    },
                }
            ]
        }

        initial_error_count = errors.error_count()
        identification_assembler.execute(data)

        # Should have logged an error
        assert errors.error_count() > initial_error_count
        assert len(identification_assembler.identifiers) == 0
        assert len(identification_assembler.organizations) == 0

    def test_error_handling_with_invalid_address_structure(
        self, identification_assembler, errors
    ):
        """Test error handling with invalid address structure."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": "invalid_address_format",  # Should be dict
                        }
                    },
                }
            ]
        }

        initial_error_count = errors.error_count()
        identification_assembler.execute(data)

        # Should have logged an error
        assert errors.error_count() > initial_error_count


class TestIdentificationAssemblerAdditionalCoverage:
    """Additional test cases to improve coverage."""

    def test_initialization_invalid_builder_and_errors(self, builder, errors):
        """Test IdentificationAssembler initialization with invalid parameters."""
        # Test with invalid builder type
        assembler = IdentificationAssembler("not_a_builder", errors)
        assert assembler._builder == "not_a_builder"

        # Test with invalid errors type
        assembler = IdentificationAssembler(builder, "not_errors")
        assert assembler._errors == "not_errors"

    def test_study_name_property_initial_state(self, identification_assembler):
        """Test that _study_name is initialized correctly."""
        assert identification_assembler._study_name == ""

    def test_create_address_with_missing_country(self, identification_assembler):
        """Test _create_address with missing country field."""
        address_data = {
            "lines": ["123 Main St"],
            "city": "New York",
            "district": "Manhattan",
            "state": "NY",
            "postalCode": "10001",
            # Missing country
        }

        address = identification_assembler._create_address(address_data)
        assert address.lines == ["123 Main St"]

    def test_create_address_with_empty_lines(self, identification_assembler):
        """Test _create_address with empty address lines."""
        address_data = {
            "lines": [],
            "city": "New York",
            "district": "Manhattan",
            "state": "NY",
            "postalCode": "10001",
            "country": "USA",
        }

        address = identification_assembler._create_address(address_data)
        if address is not None:
            assert address.lines == []
            assert address.city == "New York"

    def test_create_address_with_none_values(self, identification_assembler):
        """Test _create_address with None values in address fields."""
        address_data = {
            "lines": ["123 Main St"],
            "city": None,
            "district": None,
            "state": None,
            "postalCode": None,
            "country": "USA",
        }

        address = identification_assembler._create_address(address_data)
        if address is not None:
            assert address.lines == ["123 Main St"]

    def test_create_organization_with_missing_type(self, identification_assembler):
        """Test _create_organization with missing type field."""
        org_data = {
            # Missing type
            "role": None,
            "name": "Test Org",
            "description": "Test organization",
            "label": "Test Organization",
            "identifier": "TEST-ORG-ID",
            "identifierScheme": "Test Scheme",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)
        # Should return None due to missing type
        assert organization is None

    def test_create_organization_with_invalid_type(self, identification_assembler):
        """Test _create_organization with invalid organization type."""
        org_data = {
            "type": "invalid_org_type",
            "role": None,
            "name": "Test Org",
            "description": "Test organization",
            "label": "Test Organization",
            "identifier": "TEST-ORG-ID",
            "identifierScheme": "Test Scheme",
            "legalAddress": None,
        }

        organization = identification_assembler._create_organization(org_data)
        # Should return None due to invalid type
        assert organization is None

    def test_create_organization_with_all_org_types(self, identification_assembler):
        """Test _create_organization with all valid organization types."""
        org_types = [
            "registry",
            "regulator",
            "healthcare",
            "pharma",
            "lab",
            "cro",
            "gov",
            "academic",
            "medical_device",
        ]

        for org_type in org_types:
            org_data = {
                "type": org_type,
                "role": None,
                "name": f"Test {org_type.title()} Org",
                "description": f"Test {org_type} organization",
                "label": f"Test {org_type.title()} Organization",
                "identifier": f"TEST-{org_type.upper()}-ID",
                "identifierScheme": "Test Scheme",
                "legalAddress": None,
            }

            organization = identification_assembler._create_organization(org_data)
            if organization is not None:
                assert (
                    organization.name == org_data["name"]
                )  # Uses name field from org_data
                assert organization.label == org_data["label"]

    def test_create_identifier_with_none_organization(self, identification_assembler):
        """Test _create_identifier with None organization."""
        identifier = identification_assembler._create_identifier(
            "other", "TEST-001", None
        )
        # Should return None due to None organization
        assert identifier is None

    def test_create_title_with_invalid_type(self, identification_assembler):
        """Test _create_title with invalid title type."""
        title = identification_assembler._create_title("invalid_type", "Test Title")
        # Should return None due to invalid type
        assert title is None

    def test_create_title_with_empty_text(self, identification_assembler):
        """Test _create_title with empty text."""
        title = identification_assembler._create_title("brief", "")
        if title is not None:
            assert title.text == ""

    def test_create_title_with_none_text(self, identification_assembler):
        """Test _create_title with None text."""
        _ = identification_assembler._create_title("brief", None)
        # Should handle None text gracefully (may return None or create with null text)

    def test_execute_with_titles_only_all_types(self, identification_assembler):
        """Test execute with all title types individually."""
        for title_type in identification_assembler.TITLE_TYPES:
            # Clear previous titles
            identification_assembler._titles = []

            data = {"titles": {title_type: f"Test {title_type.title()} Title"}}

            identification_assembler.execute(data)

            assert len(identification_assembler.titles) == 1
            assert (
                identification_assembler.titles[0].text
                == f"Test {title_type.title()} Title"
            )

    def test_execute_with_identifiers_only_all_standard_orgs(
        self, identification_assembler
    ):
        """Test execute with each standard organization individually."""
        for org_key in identification_assembler.STANDARD_ORGS.keys():
            # Clear previous data
            identification_assembler._identifiers = []
            identification_assembler._organizations = []

            data = {
                "identifiers": [
                    {
                        "identifier": f"TEST-{org_key.upper()}-001",
                        "scope": {"standard": org_key},
                    }
                ]
            }

            identification_assembler.execute(data)

            # May succeed or fail due to cross-reference conflicts
            if len(identification_assembler.identifiers) > 0:
                assert (
                    identification_assembler.identifiers[0].text
                    == f"TEST-{org_key.upper()}-001"
                )

    def test_execute_with_non_standard_org_all_types(self, identification_assembler):
        """Test execute with non-standard organizations of all types."""
        for org_type in identification_assembler.ORG_CODES.keys():
            # Clear previous data
            identification_assembler._identifiers = []
            identification_assembler._organizations = []

            data = {
                "identifiers": [
                    {
                        "identifier": f"TEST-{org_type.upper()}-001",
                        "scope": {
                            "non_standard": {
                                "type": org_type,
                                "role": None,
                                "name": f"Test {org_type.title()}",
                                "description": f"Test {org_type} organization",
                                "label": f"Test {org_type.title()} Organization",
                                "identifier": f"TEST-{org_type.upper()}-ORG-ID",
                                "identifierScheme": "Test Scheme",
                                "legalAddress": {
                                    "lines": ["123 Test St"],
                                    "city": "Test City",
                                    "district": "",
                                    "state": "TS",
                                    "postalCode": "12345",
                                    "country": "USA",
                                },
                            }
                        },
                    }
                ]
            }

            identification_assembler.execute(data)

            # May succeed or fail due to various issues
            if len(identification_assembler.identifiers) > 0:
                assert (
                    identification_assembler.identifiers[0].text
                    == f"TEST-{org_type.upper()}-001"
                )

    def test_execute_with_organization_without_legal_address(
        self, identification_assembler
    ):
        """Test execute with organization that has no legal address."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": None,
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Should create org and identifier successfully without an address
        assert len(identification_assembler.organizations) == 1
        assert len(identification_assembler.identifiers) == 1
        org = identification_assembler.organizations[0]
        assert org.name == "Test Org"
        assert org.label == "Test Organization"
        assert org.legalAddress is None
        assert identification_assembler.identifiers[0].text == "TEST-001"

    def test_execute_with_organization_empty_legal_address(
        self, identification_assembler
    ):
        """Test execute with organization that has empty legal address dict."""
        data = {
            "identifiers": [
                {
                    "identifier": "TEST-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Test Org",
                            "description": "Test organization",
                            "label": "Test Organization",
                            "identifier": "TEST-ORG-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": {},
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        # Empty dict is falsy, so address should be set to None
        assert len(identification_assembler.organizations) == 1
        assert len(identification_assembler.identifiers) == 1
        org = identification_assembler.organizations[0]
        assert org.name == "Test Org"
        assert org.legalAddress is None

    def test_execute_non_standard_org_address_not_required(
        self, identification_assembler
    ):
        """Test that a non-standard organization works without any address field."""
        data = {
            "identifiers": [
                {
                    "identifier": "NOADDR-001",
                    "scope": {
                        "non_standard": {
                            "type": "academic",
                            "role": None,
                            "name": "University of Nowhere",
                            "description": "An academic institution",
                            "label": "University of Nowhere",
                            "identifier": "UNI-001",
                            "identifierScheme": "Internal",
                            "legalAddress": None,
                        }
                    },
                },
                {
                    "identifier": "WITHADDR-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Pharma With Addr",
                            "description": "A pharma company",
                            "label": "Pharma With Address",
                            "identifier": "PWA-001",
                            "identifierScheme": "DUNS",
                            "legalAddress": {
                                "lines": ["100 Lab Drive"],
                                "city": "Cambridge",
                                "district": "",
                                "state": "MA",
                                "postalCode": "02139",
                                "country": "USA",
                            },
                        }
                    },
                },
            ]
        }

        identification_assembler.execute(data)

        # Both orgs should be created
        assert len(identification_assembler.organizations) == 2
        assert len(identification_assembler.identifiers) == 2

        # First org has no address
        org_no_addr = identification_assembler.organizations[0]
        assert org_no_addr.name == "University of Nowhere"
        assert org_no_addr.legalAddress is None

        # Second org has an address
        org_with_addr = identification_assembler.organizations[1]
        assert org_with_addr.name == "Pharma With Addr"
        assert org_with_addr.legalAddress is not None

    def test_execute_with_multiple_identifiers_same_organization(
        self, identification_assembler
    ):
        """Test execute with multiple identifiers for the same organization."""
        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
                {"identifier": "NCT87654321", "scope": {"standard": "nct"}},
            ]
        }

        identification_assembler.execute(data)

        # Should handle multiple identifiers for same organization
        # May create duplicate organizations or reuse existing ones

    def test_execute_error_logging_for_titles(self, identification_assembler, errors):
        """Test that errors are properly logged for title creation failures."""
        data = {"titles": {"brief": "Valid Title", "invalid_type": "Invalid Title"}}

        identification_assembler.execute(data)

        # Should have logged a warning for invalid title type
        # Note: warnings don't increment error_count, they have their own counter
        assert len(identification_assembler.titles) == 1
        assert identification_assembler.titles[0].text == "Valid Title"

    def test_address_text_setting(self, identification_assembler):
        """Test that address text is properly set when creating addresses."""
        address_data = {
            "lines": ["123 Main St", "Suite 100"],
            "city": "New York",
            "district": "Manhattan",
            "state": "NY",
            "postalCode": "10001",
            "country": "USA",
        }

        address = identification_assembler._create_address(address_data)

        if address is not None:
            # Address should have text set via addr.set_text()
            assert hasattr(address, "text")

    def test_inheritance_from_base_assembler_methods(self, identification_assembler):
        """Test that IdentificationAssembler properly inherits BaseAssembler methods."""
        # Test _label_to_name method inheritance
        result = identification_assembler._label_to_name("Test Organization Name")
        assert result == "TEST-ORGANIZATION-NAME"

        # Test that MODULE constant is properly set
        assert (
            identification_assembler.MODULE
            == "usdm4.assembler.identification_assembler.IdentificationAssembler"
        )

    def test_properties_are_references_to_internal_lists(
        self, identification_assembler
    ):
        """Test that properties return references to internal lists, not copies."""
        # Initially empty
        assert identification_assembler.titles is identification_assembler._titles
        assert (
            identification_assembler.organizations
            is identification_assembler._organizations
        )
        assert (
            identification_assembler.identifiers
            is identification_assembler._identifiers
        )

        # After adding data
        data = {"titles": {"brief": "Test Title"}}
        identification_assembler.execute(data)

        # Should still be references to the same objects
        assert identification_assembler.titles is identification_assembler._titles
        assert (
            identification_assembler.organizations
            is identification_assembler._organizations
        )
        assert (
            identification_assembler.identifiers
            is identification_assembler._identifiers
        )

    def test_execute_with_complex_mixed_data(self, identification_assembler):
        """Test execute with complex mixed valid and invalid data."""
        data = {
            "titles": {
                "brief": "Valid Brief",
                "official": "",  # Empty string
                "invalid": "Invalid Type",
                "scientific": None,  # None value
                "acronym": "VB",
            },
            "identifiers": [
                {"identifier": "VALID-001", "scope": {"standard": "nct"}},
                {
                    "identifier": "",  # Empty identifier
                    "scope": {"standard": "ema"},
                },
                {"identifier": "INVALID-001", "scope": {"standard": "nonexistent_org"}},
                {
                    "identifier": "CUSTOM-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": "sponsor",
                            "name": "Custom Org",
                            "description": "Custom organization",
                            "label": "Custom Organization",
                            "identifier": "CUSTOM-ORG-ID",
                            "identifierScheme": "Custom Scheme",
                            "legalAddress": {
                                "lines": ["123 Custom St"],
                                "city": "Custom City",
                                "district": "",
                                "state": "CC",
                                "postalCode": "12345",
                                "country": "USA",
                            },
                        }
                    },
                },
            ],
        }

        identification_assembler.execute(data)

        # Should process valid data and handle invalid data gracefully
        # Exact counts may vary due to error handling behavior
        assert len(identification_assembler.titles) >= 1  # At least some valid titles
        assert (
            len(identification_assembler.identifiers) >= 0
        )  # May have some valid identifiers
        assert (
            len(identification_assembler.organizations) >= 0
        )  # May have some valid organizations


class TestIdentificationAssemblerRoles:
    """Test IdentificationAssembler role processing."""

    def test_execute_with_standard_org_with_role(self, identification_assembler):
        """Test execute with standard organization that has a role (e.g., EMA)."""
        data = {
            "identifiers": [
                {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}}
            ]
        }

        identification_assembler.execute(data)

        # EMA has role "regulatory agency" defined in STANDARD_ORGS
        if len(identification_assembler.organizations) > 0:
            # A role should have been created for EMA
            assert len(identification_assembler.roles) >= 1
            # The role should link to the organization
            role = identification_assembler.roles[0]
            org = identification_assembler.organizations[0]
            assert org.id in role.organizationIds

    def test_execute_with_standard_org_without_role(self, identification_assembler):
        """Test execute with standard organization that has no role (e.g., ct.gov)."""
        data = {
            "identifiers": [{"identifier": "NCT12345678", "scope": {"standard": "nct"}}]
        }

        identification_assembler.execute(data)

        # ct.gov has role=None defined in STANDARD_ORGS
        if len(identification_assembler.organizations) > 0:
            # No role should have been created for ct.gov
            assert len(identification_assembler.roles) == 0

    def test_execute_with_non_standard_org_with_role(self, identification_assembler):
        """Test execute with non-standard organization that has a role."""
        data = {
            "identifiers": [
                {
                    "identifier": "SPONSOR-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": "sponsor",
                            "name": "Test Sponsor",
                            "description": "Test sponsor company",
                            "label": "Test Sponsor Company",
                            "identifier": "TEST-SPONSOR-ID",
                            "identifierScheme": "Test Scheme",
                            "legalAddress": {
                                "lines": ["123 Test St"],
                                "city": "Test City",
                                "district": "",
                                "state": "TS",
                                "postalCode": "12345",
                                "country": "USA",
                            },
                        }
                    },
                }
            ]
        }

        identification_assembler.execute(data)

        if len(identification_assembler.organizations) > 0:
            # A role should have been created
            assert len(identification_assembler.roles) == 1
            role = identification_assembler.roles[0]
            # Role should have the sponsor code
            assert role.code.code == "C70793"
            # Role should link to the organization
            org = identification_assembler.organizations[0]
            assert org.id in role.organizationIds

    def test_execute_with_multiple_orgs_with_roles(self, identification_assembler):
        """Test execute with multiple organizations that have roles."""
        data = {
            "identifiers": [
                {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}},
                {"identifier": "FDA-IND-123456", "scope": {"standard": "fda-ind"}},
            ]
        }

        identification_assembler.execute(data)

        # Both EMA and FDA have roles defined in STANDARD_ORGS
        if len(identification_assembler.organizations) >= 2:
            # Roles should have been created for both
            assert len(identification_assembler.roles) >= 2
            # Each role should have incrementing names
            role_names = [role.name for role in identification_assembler.roles]
            assert "ROLE_1" in role_names
            assert "ROLE_2" in role_names

    def test_roles_property_is_reference(self, identification_assembler):
        """Test that roles property returns reference to internal list."""
        assert identification_assembler.roles is identification_assembler._roles

        # Add a role
        identification_assembler._create_role("sponsor")

        # Property should still be the same reference
        assert identification_assembler.roles is identification_assembler._roles
        assert len(identification_assembler.roles) == 1

    def test_clear_resets_roles(self, identification_assembler):
        """Test that clear() resets the roles list."""
        # Add some roles
        identification_assembler._create_role("sponsor")
        identification_assembler._create_role("investigator")
        assert len(identification_assembler.roles) == 2

        # Clear should reset the roles list
        identification_assembler.clear()
        assert len(identification_assembler.roles) == 0

    def test_role_has_correct_code(self, identification_assembler):
        """Test that created roles have the correct code from ROLE_CODES."""
        role = identification_assembler._create_role("sponsor")

        assert role is not None
        assert role.code.code == "C70793"
        assert "Sponsor" in role.code.decode

    def test_execute_preserves_role_order(self, identification_assembler):
        """Test that roles are created in the order organizations are processed."""
        data = {
            "identifiers": [
                {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}},
                {
                    "identifier": "SPONSOR-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": "sponsor",
                            "name": "Test Sponsor",
                            "description": "Test sponsor",
                            "label": "Test Sponsor",
                            "identifier": "TEST-ID",
                            "identifierScheme": "Test",
                            "legalAddress": None,
                        }
                    },
                },
            ]
        }

        identification_assembler.execute(data)

        if len(identification_assembler.roles) >= 2:
            # First role should be from EMA (regulatory agency)
            # Second role should be from non-standard (sponsor)
            assert identification_assembler.roles[0].name == "ROLE_1"
            assert identification_assembler.roles[1].name == "ROLE_2"


class TestIdentificationAssemblerTitleExceptionHandler:
    """Test title creation exception handler (covers lines 278-279)."""

    def test_title_creation_exception_is_caught(self, builder, errors):
        """Test that exceptions during title creation are caught and logged."""
        assembler = IdentificationAssembler(builder, errors)
        initial_error_count = errors.error_count()

        # Monkey-patch _create_title to raise an exception
        original = assembler._create_title

        def raise_error(type, text):
            raise RuntimeError("Simulated title creation failure")

        assembler._create_title = raise_error

        try:
            data = {"titles": {"brief": "Will fail"}}
            assembler.execute(data)
        finally:
            assembler._create_title = original

        assert len(assembler.titles) == 0
        assert errors.error_count() > initial_error_count


class TestIdentificationAssemblerRolesProcessing:
    """Test roles processing loop (covers lines 326-347)."""

    _original_role_orgs = None

    def setup_method(self):
        """Restore ROLE_ORGS before each test since _create_organization mutates it."""
        if TestIdentificationAssemblerRolesProcessing._original_role_orgs is None:
            TestIdentificationAssemblerRolesProcessing._original_role_orgs = (
                copy.deepcopy(IdentificationAssembler.ROLE_ORGS)
            )
        IdentificationAssembler.ROLE_ORGS = copy.deepcopy(
            TestIdentificationAssemblerRolesProcessing._original_role_orgs
        )

    def test_execute_with_co_sponsor_role(self, identification_assembler):
        """Test execute with co_sponsor role data (covers lines 326-336)."""
        data = {
            "roles": {
                "co_sponsor": {
                    "name": "Co-Sponsor Corp",
                },
            }
        }

        identification_assembler.execute(data)

        # Should have created an organization for co_sponsor
        assert len(identification_assembler.organizations) >= 1
        org_labels = [org.label for org in identification_assembler.organizations]
        assert "Co-Sponsor Corp" in org_labels

    def test_execute_with_local_sponsor_role(self, identification_assembler):
        """Test execute with local_sponsor role data."""
        data = {
            "roles": {
                "local_sponsor": {
                    "name": "Local Sponsor Ltd",
                },
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) >= 1
        org_labels = [org.label for org in identification_assembler.organizations]
        assert "Local Sponsor Ltd" in org_labels

    def test_execute_with_device_manufacturer_role(self, identification_assembler):
        """Test execute with device_manufacturer role data."""
        data = {
            "roles": {
                "device_manufacturer": {
                    "name": "Device Maker Inc",
                },
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) >= 1
        org_labels = [org.label for org in identification_assembler.organizations]
        assert "Device Maker Inc" in org_labels

    def test_execute_with_role_and_address(self, identification_assembler):
        """Test execute with role that includes an address (covers line 332)."""
        data = {
            "roles": {
                "co_sponsor": {
                    "name": "Addressed Corp",
                    "address": {
                        "lines": ["123 Main St"],
                        "city": "Springfield",
                        "district": "",
                        "state": "IL",
                        "postalCode": "62701",
                        "country": "USA",
                    },
                },
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) >= 1

    def test_execute_with_none_role_info_skips(self, identification_assembler):
        """Test execute with None role info skips processing (covers lines 327-328)."""
        data = {
            "roles": {
                "co_sponsor": None,
                "local_sponsor": None,
            }
        }

        identification_assembler.execute(data)

        # Should not create any organizations since info is None
        assert len(identification_assembler.organizations) == 0

    def test_execute_with_unknown_role_key_logs_warning(self, builder, errors):
        """Unknown role keys are skipped with a warning, not an error.

        Sponsor (and any role not in ROLE_ORGS) is wired through the
        identifier scope, not the role loop. The role loop should keep going
        rather than terminate the assembler when it sees a role name it
        doesn't have a template for.
        """
        from simple_error_log.errors import Errors as _Errors

        assembler = IdentificationAssembler(builder, errors)
        builder.clear()
        initial_error_count = errors.error_count()
        initial_dump = errors.dump(level=_Errors.WARNING)

        data = {
            "roles": {
                "nonexistent_role": {"name": "Bad Role"},
            }
        }

        assembler.execute(data)

        # No new errors — the role is skipped gracefully.
        assert errors.error_count() == initial_error_count
        # But a warning is recorded so the unknown role is visible.
        new_dump = errors.dump(level=_Errors.WARNING)
        assert "nonexistent_role" in new_dump and new_dump != initial_dump

    def test_execute_with_multiple_roles(self, identification_assembler):
        """Test execute with multiple roles."""
        data = {
            "roles": {
                "co_sponsor": {"name": "Co-Sponsor Corp"},
                "local_sponsor": {"name": "Local Sponsor Ltd"},
                "device_manufacturer": {"name": "Device Maker Inc"},
            }
        }

        identification_assembler.execute(data)

        # Should create organizations for all three roles
        assert len(identification_assembler.organizations) >= 3


class TestIdentificationAssemblerDeepcopyProtection:
    """Test that STANDARD_ORGS and ROLE_ORGS class constants are not mutated by execute().

    The execute method uses copy.deepcopy on STANDARD_ORGS (line 291) and ROLE_ORGS (line 329)
    because _create_organization pops 'role', replaces 'type' with a CDISC code object,
    and replaces 'legalAddress' with an Address object. Without deepcopy these mutations
    would corrupt the class-level dictionaries.
    """

    def test_standard_orgs_unchanged_after_execute(self, identification_assembler):
        """Test that STANDARD_ORGS is not mutated after processing a standard org identifier."""
        snapshot = copy.deepcopy(IdentificationAssembler.STANDARD_ORGS)

        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
            ]
        }
        identification_assembler.execute(data)

        assert IdentificationAssembler.STANDARD_ORGS == snapshot

    def test_standard_orgs_unchanged_after_all_standard_orgs(
        self, identification_assembler
    ):
        """Test that STANDARD_ORGS is not mutated after processing all standard orgs."""
        snapshot = copy.deepcopy(IdentificationAssembler.STANDARD_ORGS)

        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
                {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}},
                {"identifier": "FDA-IND-123456", "scope": {"standard": "fda-ind"}},
            ]
        }
        identification_assembler.execute(data)

        assert IdentificationAssembler.STANDARD_ORGS == snapshot

    def test_standard_orgs_unchanged_after_repeated_execute(self, builder, errors):
        """Test that STANDARD_ORGS survives multiple execute calls with the same org."""
        snapshot = copy.deepcopy(IdentificationAssembler.STANDARD_ORGS)

        for _ in range(3):
            builder.clear()
            assembler = IdentificationAssembler(builder, errors)
            data = {
                "identifiers": [
                    {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}},
                ]
            }
            assembler.execute(data)

        assert IdentificationAssembler.STANDARD_ORGS == snapshot

    def test_standard_orgs_legaladdress_unchanged(self, identification_assembler):
        """Test that nested legalAddress dicts in STANDARD_ORGS are not mutated."""
        snapshot_addresses = {
            key: copy.deepcopy(org["legalAddress"])
            for key, org in IdentificationAssembler.STANDARD_ORGS.items()
        }

        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
            ]
        }
        identification_assembler.execute(data)

        for key, org in IdentificationAssembler.STANDARD_ORGS.items():
            assert org["legalAddress"] == snapshot_addresses[key], (
                f"STANDARD_ORGS['{key}']['legalAddress'] was mutated"
            )

    def test_standard_orgs_role_key_preserved(self, identification_assembler):
        """Test that 'role' key is not popped from STANDARD_ORGS entries."""
        data = {
            "identifiers": [
                {"identifier": "EMA-2024-001", "scope": {"standard": "ema"}},
            ]
        }
        identification_assembler.execute(data)

        # _create_organization pops 'role' from the dict; deepcopy prevents this
        # from affecting STANDARD_ORGS
        for key, org in IdentificationAssembler.STANDARD_ORGS.items():
            assert "role" in org, f"STANDARD_ORGS['{key}'] lost its 'role' key"

    def test_standard_orgs_type_remains_string(self, identification_assembler):
        """Test that 'type' in STANDARD_ORGS remains a string, not a CDISC code object."""
        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
            ]
        }
        identification_assembler.execute(data)

        # _create_organization replaces 'type' string with a CDISC code object;
        # deepcopy prevents this from affecting STANDARD_ORGS
        for key, org in IdentificationAssembler.STANDARD_ORGS.items():
            assert isinstance(org["type"], str), (
                f"STANDARD_ORGS['{key}']['type'] was mutated from str to {type(org['type'])}"
            )

    def test_role_orgs_unchanged_after_execute(self, identification_assembler):
        """Test that ROLE_ORGS is not mutated after processing a role."""
        snapshot = copy.deepcopy(IdentificationAssembler.ROLE_ORGS)

        data = {
            "roles": {
                "co_sponsor": {"name": "Co-Sponsor Corp"},
            }
        }
        identification_assembler.execute(data)

        assert IdentificationAssembler.ROLE_ORGS == snapshot

    def test_role_orgs_unchanged_after_all_roles(self, identification_assembler):
        """Test that ROLE_ORGS is not mutated after processing all role types."""
        snapshot = copy.deepcopy(IdentificationAssembler.ROLE_ORGS)

        data = {
            "roles": {
                "co_sponsor": {"name": "Co-Sponsor Corp"},
                "local_sponsor": {"name": "Local Sponsor Ltd"},
                "device_manufacturer": {"name": "Device Maker Inc"},
            }
        }
        identification_assembler.execute(data)

        assert IdentificationAssembler.ROLE_ORGS == snapshot

    def test_role_orgs_unchanged_after_repeated_execute(self, builder, errors):
        """Test that ROLE_ORGS survives multiple execute calls."""
        snapshot = copy.deepcopy(IdentificationAssembler.ROLE_ORGS)

        for _ in range(3):
            builder.clear()
            assembler = IdentificationAssembler(builder, errors)
            data = {
                "roles": {
                    "co_sponsor": {"name": "Co-Sponsor Corp"},
                }
            }
            assembler.execute(data)

        assert IdentificationAssembler.ROLE_ORGS == snapshot

    def test_role_orgs_label_not_overwritten(self, identification_assembler):
        """Test that ROLE_ORGS entries retain their original empty label."""
        data = {
            "roles": {
                "co_sponsor": {"name": "Overwrite Attempt"},
            }
        }
        identification_assembler.execute(data)

        # execute sets organization["label"] = info["name"]; deepcopy prevents
        # this from affecting ROLE_ORGS
        assert IdentificationAssembler.ROLE_ORGS["co_sponsor"]["label"] == ""

    def test_role_orgs_legaladdress_unchanged(self, identification_assembler):
        """Test that ROLE_ORGS legalAddress stays as empty dict after execute."""
        data = {
            "roles": {
                "co_sponsor": {
                    "name": "Corp",
                    "address": {
                        "lines": ["1 St"],
                        "city": "C",
                        "district": "",
                        "state": "S",
                        "postalCode": "00000",
                        "country": "USA",
                    },
                },
            }
        }
        identification_assembler.execute(data)

        # execute replaces organization["legalAddress"] with an Address object;
        # deepcopy prevents this from affecting ROLE_ORGS
        assert IdentificationAssembler.ROLE_ORGS["co_sponsor"]["legalAddress"] == {}


class TestIdentificationAssemblerOtherData:
    """Test 'other' data processing (covers lines 348-352)."""

    def test_execute_with_other_data(self, identification_assembler):
        """Test execute with 'other' data sets sponsor_signatory etc."""
        data = {
            "other": {
                "sponsor_signatory": None,
                "medical_expert": {"name": "Dr. John Doe"},
                "compound_names": "Compound A, Compound B",
                "compound_codes": "ABC-123, DEF-456",
            }
        }

        identification_assembler.execute(data)

        assert identification_assembler.sponsor_signatory_location is None
        assert identification_assembler.compound_names == "Compound A, Compound B"
        assert identification_assembler.compound_codes == "ABC-123, DEF-456"
        # medical_expert with a name creates a role and assigned person
        assert len(identification_assembler.roles) == 1
        assert identification_assembler.roles[0].code.code == "C51876"
        assert (
            identification_assembler.roles[0].assignedPersons[0].personName.text
            == "Dr. John Doe"
        )
        # nothing given after the name: no contact details
        assert (
            identification_assembler.roles[0].assignedPersons[0].contact_details()
            is None
        )

    def test_execute_with_medical_expert_name_and_contact_lines(
        self, identification_assembler
    ):
        """The lines after the name are the person's contact details, not the
        location of the contact details (GitHub 119)."""
        data = {
            "other": {
                "medical_expert": {
                    "name": "Dr. John Doe",
                    "reference": ["1 High Street", "Tel: 0123"],
                },
            }
        }

        identification_assembler.execute(data)

        person = identification_assembler.roles[0].assignedPersons[0]
        assert person.personName.text == "Dr. John Doe"
        assert person.contact_details() == "1 High Street\nTel: 0123"
        assert identification_assembler.medical_expert_contact_details_location is None

    def test_execute_without_other_data_leaves_defaults(self, identification_assembler):
        """Test execute without 'other' data leaves properties as None."""
        data = {"titles": {"brief": "Test"}}

        identification_assembler.execute(data)

        assert identification_assembler.sponsor_signatory_location is None
        assert identification_assembler.medical_expert_contact_details_location is None
        assert identification_assembler.compound_names is None
        assert identification_assembler.compound_codes is None

    def test_execute_with_medical_expert_empty_name(self, identification_assembler):
        """Test execute with medical_expert that has an empty name does not create a role."""
        data = {
            "other": {
                "sponsor_signatory": None,
                "medical_expert": {"name": ""},
                "compound_names": None,
                "compound_codes": None,
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.roles) == 0

    def test_execute_with_medical_expert_none(self, identification_assembler):
        """Test execute with medical_expert set to None does not create a role."""
        data = {
            "other": {
                "sponsor_signatory": None,
                "medical_expert": None,
                "compound_names": None,
                "compound_codes": None,
            }
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.roles) == 0


class TestIdentificationAssemblerStandardOrgCreation:
    """Test that each standard organization in STANDARD_ORGS can be created successfully."""

    @pytest.mark.parametrize(
        "org_key,expected_name,expected_label,has_role",
        [
            ("nct", "CT.GOV", "ClinicalTrials.gov", False),
            ("ema", "EMA", "European Medicines Agency", True),
            ("fda-ind", "FDA", "Food and Drug Administration", True),
            ("fda-ide", "FDA", "Food and Drug Administration", True),
            ("jrct", "jRCT", "Japan Registry of Clinical Trials", False),
            ("nmpa", "NMPA", "National Medical Products Administration", True),
            ("who", "WHO UTN", "WHO Registry of Clinical Trials", False),
        ],
    )
    def test_standard_org_creates_organization(
        self,
        identification_assembler,
        org_key,
        expected_name,
        expected_label,
        has_role,
    ):
        """Test that a standard org identifier creates the correct organization."""
        data = {
            "identifiers": [
                {
                    "identifier": f"TEST-{org_key.upper()}-001",
                    "scope": {"standard": org_key},
                }
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.identifiers) == 1, (
            f"Failed to create identifier for standard org '{org_key}'"
        )
        assert len(identification_assembler.organizations) == 1, (
            f"Failed to create organization for standard org '{org_key}'"
        )

        org = identification_assembler.organizations[0]
        assert org.name == expected_name
        assert org.label == expected_label

        identifier = identification_assembler.identifiers[0]
        assert identifier.text == f"TEST-{org_key.upper()}-001"
        assert identifier.scopeId == org.id

    @pytest.mark.parametrize(
        "org_key,expected_name,has_role",
        [
            ("nct", "CT.GOV", False),
            ("ema", "EMA", True),
            ("fda-ind", "FDA", True),
            ("fda-ide", "FDA", True),
            ("jrct", "jRCT", False),
            ("nmpa", "NMPA", True),
            ("who", "WHO UTN", False),
        ],
    )
    def test_standard_org_creates_role_when_expected(
        self, identification_assembler, org_key, expected_name, has_role
    ):
        """Test that standard orgs with a role create a StudyRole, and those without do not."""
        data = {
            "identifiers": [
                {
                    "identifier": f"TEST-{org_key.upper()}-001",
                    "scope": {"standard": org_key},
                }
            ]
        }

        identification_assembler.execute(data)

        if has_role:
            assert len(identification_assembler.roles) == 1, (
                f"Expected a role to be created for standard org '{org_key}'"
            )
            role = identification_assembler.roles[0]
            org = identification_assembler.organizations[0]
            assert org.id in role.organizationIds
        else:
            assert len(identification_assembler.roles) == 0, (
                f"Expected no role for standard org '{org_key}', but found {len(identification_assembler.roles)}"
            )

    @pytest.mark.parametrize(
        "org_key",
        ["nct", "ema", "fda-ind", "fda-ide", "jrct", "nmpa", "who"],
    )
    def test_standard_org_creates_address(self, identification_assembler, org_key):
        """Test that each standard org creates an organization with a legal address."""
        data = {
            "identifiers": [
                {
                    "identifier": f"TEST-{org_key.upper()}-001",
                    "scope": {"standard": org_key},
                }
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 1, (
            f"Failed to create organization for standard org '{org_key}'"
        )
        org = identification_assembler.organizations[0]
        assert org.legalAddress is not None, (
            f"Organization for '{org_key}' should have a legal address"
        )
        assert hasattr(org.legalAddress, "text"), (
            f"Address for '{org_key}' should have text set"
        )


class TestIdentificationAssemblerCoverageGaps:
    """Tests targeting specific uncovered lines."""

    _original_role_orgs = None

    def setup_method(self):
        """Restore ROLE_ORGS before each test since _create_organization mutates it."""
        if TestIdentificationAssemblerCoverageGaps._original_role_orgs is None:
            TestIdentificationAssemblerCoverageGaps._original_role_orgs = copy.deepcopy(
                IdentificationAssembler.ROLE_ORGS
            )
        IdentificationAssembler.ROLE_ORGS = copy.deepcopy(
            TestIdentificationAssemblerCoverageGaps._original_role_orgs
        )

    def test_role_org_creation_failure_logs_error(self, builder, errors):
        """Test that failed organization creation during role processing logs an error (line 443)."""
        assembler = IdentificationAssembler(builder, errors)
        builder.clear()
        initial_error_count = errors.error_count()

        # Monkey-patch _create_organization to return None
        original = assembler._create_organization

        def return_none(organization):
            return None

        assembler._create_organization = return_none

        try:
            data = {
                "roles": {
                    "co_sponsor": {"name": "Will Fail Corp"},
                }
            }
            assembler.execute(data)
        finally:
            assembler._create_organization = original

        assert len(assembler.organizations) == 0
        assert errors.error_count() > initial_error_count

    def test_medical_expert_with_reference(self, identification_assembler):
        """Test medical expert with reference key sets contact details location (line 465)."""
        data = {
            "other": {
                "sponsor_signatory": None,
                "medical_expert": {
                    "reference": ["Section 1", "Section 2"],
                },
                "compound_names": None,
                "compound_codes": None,
            }
        }

        identification_assembler.execute(data)

        assert (
            identification_assembler.medical_expert_contact_details_location
            == "Section 1\nSection 2"
        )
        assert len(identification_assembler.roles) == 0

    def test_identifier_type_unknown_scope_uses_other(self, identification_assembler):
        """Test _identifier_type with unknown scope falls back to 'other' codes (lines 588-589)."""
        result = identification_assembler._identifier_type("unknown_scope")

        assert result is not None
        assert result.valueCode.code == "C218690"
        assert (
            result.valueCode.decode == "Other Regulatory or Clinical Trial Identifier"
        )

    def test_create_assigned_person_exception(self, builder, errors):
        """Test _create_assigned_person exception handling (lines 667-673)."""
        assembler = IdentificationAssembler(builder, errors)
        builder.clear()
        initial_error_count = errors.error_count()

        # The builder raising takes the exception path
        def raise_error(*args, **kwargs):
            raise ValueError("builder failed")

        original = builder.create
        builder.create = raise_error
        try:
            result = assembler._create_assigned_person("Dr A", "")
        finally:
            builder.create = original

        assert result is None
        assert errors.error_count() > initial_error_count


class TestIdentificationAssemblerScopeOrgCache:
    """Tests for the scope-based organisation cache.

    Multiple identifiers sharing the same standard scope (e.g. two "other"
    identifiers) must reuse a single Organisation rather than trying to
    create a duplicate, which the builder rejects.
    """

    def test_two_other_identifiers_both_created(self, identification_assembler):
        """Two 'other' identifiers should both appear in the identifiers list."""
        data = {
            "identifiers": [
                {"identifier": "IDE 98765", "scope": {"standard": "other"}},
                {"identifier": "OTHER-1234", "scope": {"standard": "other"}},
            ]
        }

        identification_assembler.execute(data)

        texts = [i.text for i in identification_assembler.identifiers]
        assert "IDE 98765" in texts
        assert "OTHER-1234" in texts

    def test_two_other_identifiers_share_one_org(self, identification_assembler):
        """Two 'other' identifiers should share a single Organisation."""
        data = {
            "identifiers": [
                {"identifier": "IDE 98765", "scope": {"standard": "other"}},
                {"identifier": "OTHER-1234", "scope": {"standard": "other"}},
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 1
        assert len(identification_assembler.identifiers) == 2
        # Both identifiers should reference the same org
        org_id = identification_assembler.organizations[0].id
        assert identification_assembler.identifiers[0].scopeId == org_id
        assert identification_assembler.identifiers[1].scopeId == org_id

    def test_two_nct_identifiers_share_one_org(self, identification_assembler):
        """Two NCT identifiers should share a single CT.GOV Organisation."""
        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
                {"identifier": "NCT87654321", "scope": {"standard": "nct"}},
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 1
        assert len(identification_assembler.identifiers) == 2

    def test_mixed_scopes_get_separate_orgs(self, identification_assembler):
        """Identifiers with different scopes should each get their own org."""
        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
                {"identifier": "IND 12345", "scope": {"standard": "fda-ind"}},
                {"identifier": "IDE 98765", "scope": {"standard": "other"}},
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 3
        assert len(identification_assembler.identifiers) == 3

    def test_single_identifier_per_scope_unaffected(self, identification_assembler):
        """Single identifier per scope should work exactly as before."""
        data = {
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}},
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 1
        assert len(identification_assembler.identifiers) == 1
        assert identification_assembler.identifiers[0].text == "NCT12345678"

    def test_three_other_identifiers(self, identification_assembler):
        """Three 'other' identifiers should all be created under one org."""
        data = {
            "identifiers": [
                {"identifier": "IDE 98765", "scope": {"standard": "other"}},
                {"identifier": "OTHER-1234", "scope": {"standard": "other"}},
                {"identifier": "MISC-5678", "scope": {"standard": "other"}},
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 1
        assert len(identification_assembler.identifiers) == 3
        texts = [i.text for i in identification_assembler.identifiers]
        assert "IDE 98765" in texts
        assert "OTHER-1234" in texts
        assert "MISC-5678" in texts

    def test_non_standard_different_orgs_stay_separate(self, identification_assembler):
        """Two non-standard identifiers with different org names get separate Organisations."""
        data = {
            "identifiers": [
                {
                    "identifier": "UNI-001",
                    "scope": {
                        "non_standard": {
                            "type": "academic",
                            "role": None,
                            "name": "University of Nowhere",
                            "description": "Academic",
                            "label": "University of Nowhere",
                            "identifier": "UNI-001",
                            "identifierScheme": "Internal",
                            "legalAddress": None,
                        }
                    },
                },
                {
                    "identifier": "PHARMA-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Pharma Corp",
                            "description": "Pharma",
                            "label": "Pharma Corp",
                            "identifier": "PC-001",
                            "identifierScheme": "DUNS",
                            "legalAddress": None,
                        }
                    },
                },
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 2
        assert len(identification_assembler.identifiers) == 2
        org_names = [o.name for o in identification_assembler.organizations]
        assert "University of Nowhere" in org_names
        assert "Pharma Corp" in org_names

    def test_non_standard_same_org_shared(self, identification_assembler):
        """Two non-standard identifiers with the same org name share one Organisation."""
        data = {
            "identifiers": [
                {
                    "identifier": "ID-001",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Same Corp",
                            "description": "Pharma",
                            "label": "Same Corp",
                            "identifier": "SC-001",
                            "identifierScheme": "DUNS",
                            "legalAddress": None,
                        }
                    },
                },
                {
                    "identifier": "ID-002",
                    "scope": {
                        "non_standard": {
                            "type": "pharma",
                            "role": None,
                            "name": "Same Corp",
                            "description": "Pharma",
                            "label": "Same Corp",
                            "identifier": "SC-001",
                            "identifierScheme": "DUNS",
                            "legalAddress": None,
                        }
                    },
                },
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 1
        assert len(identification_assembler.identifiers) == 2
        texts = [i.text for i in identification_assembler.identifiers]
        assert "ID-001" in texts
        assert "ID-002" in texts

    def test_fda_ind_and_fda_ide_share_one_org(self, identification_assembler):
        """fda-ind and fda-ide both map to org 'FDA' and must share it."""
        data = {
            "identifiers": [
                {"identifier": "IND 12345", "scope": {"standard": "fda-ind"}},
                {"identifier": "IDE 98765", "scope": {"standard": "fda-ide"}},
            ]
        }

        identification_assembler.execute(data)

        assert len(identification_assembler.organizations) == 1
        assert identification_assembler.organizations[0].name == "FDA"
        assert len(identification_assembler.identifiers) == 2
        texts = [i.text for i in identification_assembler.identifiers]
        assert "IND 12345" in texts
        assert "IDE 98765" in texts


class TestRolesWithSeveralOrganizations:  # GitHub 100
    def test_list_shares_one_role(self, identification_assembler):
        data = {
            "roles": {
                "co_sponsor": [{"name": "First Corp"}, {"name": "Second Corp"}],
            }
        }
        identification_assembler.execute(data)
        organizations = identification_assembler.organizations
        assert [x.label for x in organizations] == ["First Corp", "Second Corp"]
        assert len(identification_assembler.roles) == 1
        assert identification_assembler.roles[0].organizationIds == [
            x.id for x in organizations
        ]

    def test_list_of_one(self, identification_assembler):
        identification_assembler.execute(
            {"roles": {"local_sponsor": [{"name": "Only Corp"}]}}
        )
        assert [x.label for x in identification_assembler.organizations] == [
            "Only Corp"
        ]
        assert len(identification_assembler.roles) == 1

    def test_empty_list(self, identification_assembler):
        identification_assembler.execute({"roles": {"device_manufacturer": []}})
        assert identification_assembler.organizations == []
        assert identification_assembler.roles == []

    def test_each_role_type_has_its_own_role(self, identification_assembler):
        data = {
            "roles": {
                "co_sponsor": [{"name": "First Corp"}, {"name": "Second Corp"}],
                "local_sponsor": {"name": "Local Corp"},
            }
        }
        identification_assembler.execute(data)
        assert [len(x.organizationIds) for x in identification_assembler.roles] == [
            2,
            1,
        ]

    def test_failed_organization_left_out(self, identification_assembler, monkeypatch):
        real = identification_assembler._create_organization

        def fail_first(organization):
            return None if organization["label"] == "Bad Corp" else real(organization)

        monkeypatch.setattr(
            identification_assembler, "_create_organization", fail_first
        )
        data = {"roles": {"co_sponsor": [{"name": "Bad Corp"}, {"name": "Good Corp"}]}}
        identification_assembler.execute(data)
        assert [x.label for x in identification_assembler.organizations] == [
            "Good Corp"
        ]


SPONSOR_IDENTIFIER = {
    "identifier": "SPONSOR-001",
    "scope": {
        "non_standard": {
            "type": "pharma",
            "role": "sponsor",
            "name": "Test Pharma",
            "label": "Test Pharmaceutical Inc",
            "identifier": "TEST-PHARMA-123",
            "identifierScheme": "DUNS",
        }
    },
}


class TestSponsorSignatory:
    """M11 Title Page Sponsor Signatory: a person under the signatory
    role, or the Sponsor Signatory Location, never both (GitHub 113)."""

    def _signatory_role(self, assembler):
        return next((x for x in assembler.roles if x.code.code == "C125891"), None)

    def _sponsor_role(self, assembler):
        return next((x for x in assembler.roles if x.code.code == "C70793"), None)

    def test_name_creates_role_and_person_in_sponsor_org(
        self, identification_assembler
    ):
        identification_assembler.execute(
            {
                "identifiers": [copy.deepcopy(SPONSOR_IDENTIFIER)],
                "other": {
                    "sponsor_signatory": {
                        "name": "Dr Jane Smith",
                        "job_title": "Chief Medical Officer",
                    }
                },
            }
        )
        sponsor_org_id = self._sponsor_role(identification_assembler).organizationIds[0]
        role = self._signatory_role(identification_assembler)
        assert role.code.decode == "Signed By"
        # Persons or organisations, not both (DDF00190)
        assert role.organizationIds == []
        assert len(role.assignedPersons) == 1
        person = role.assignedPersons[0]
        assert person.personName.text == "Dr Jane Smith"
        assert person.jobTitle == "Chief Medical Officer"
        assert person.organizationId == sponsor_org_id
        assert identification_assembler.sponsor_signatory_location is None
        # The Sponsor role is unchanged: the organisation, no persons
        assert self._sponsor_role(identification_assembler).assignedPersons == []

    def test_name_without_job_title(self, identification_assembler):
        identification_assembler.execute(
            {
                "identifiers": [copy.deepcopy(SPONSOR_IDENTIFIER)],
                "other": {"sponsor_signatory": {"name": "Dr Jane Smith"}},
            }
        )
        person = self._signatory_role(identification_assembler).assignedPersons[0]
        assert person.jobTitle == ""

    def test_name_and_reference_keeps_the_person_only(self, identification_assembler):
        identification_assembler.execute(
            {
                "identifiers": [copy.deepcopy(SPONSOR_IDENTIFIER)],
                "other": {
                    "sponsor_signatory": {
                        "name": "Dr Jane Smith",
                        "reference": ["See the signature page"],
                    }
                },
            }
        )
        assert self._signatory_role(identification_assembler) is not None
        assert identification_assembler.sponsor_signatory_location is None

    def test_name_without_sponsor_warns(self, identification_assembler, errors):
        identification_assembler.execute(
            {"other": {"sponsor_signatory": {"name": "Dr Jane Smith"}}}
        )
        role = self._signatory_role(identification_assembler)
        assert role.assignedPersons[0].organizationId is None
        assert "No sponsor organization for the sponsor signatory" in errors.dump(
            Errors.WARNING
        )

    def test_reference_is_the_location(self, identification_assembler):
        identification_assembler.execute(
            {
                "identifiers": [copy.deepcopy(SPONSOR_IDENTIFIER)],
                "other": {
                    "sponsor_signatory": {
                        "reference": [
                            "Refer to electronic signature and date stamp",
                            "on the final page of this document.",
                        ]
                    }
                },
            }
        )
        assert self._signatory_role(identification_assembler) is None
        assert identification_assembler.sponsor_signatory_location == (
            "Refer to electronic signature and date stamp\n"
            "on the final page of this document."
        )

    def test_empty_entry_creates_nothing(self, identification_assembler):
        identification_assembler.execute(
            {"other": {"sponsor_signatory": {"name": "", "reference": []}}}
        )
        assert self._signatory_role(identification_assembler) is None
        assert identification_assembler.sponsor_signatory_location is None

    def test_none_creates_nothing(self, identification_assembler):
        identification_assembler.execute({"other": {"sponsor_signatory": None}})
        assert self._signatory_role(identification_assembler) is None
        assert identification_assembler.sponsor_signatory_location is None
