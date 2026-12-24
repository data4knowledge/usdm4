"""An identifier or a role can refer to an organization that is not in the study
version. The queries skip it."""

import pytest

from tests.usdm4.rules.study_file import study
from usdm4.api.study_version import StudyVersion
from usdm4.ct import codes


@pytest.fixture
def version() -> StudyVersion:
    """A study version with an organization in every sponsor and manufacturer
    role, before an organization that is not in the study version."""
    content = study()["study"]["versions"][0]
    role = content["roles"][0]
    organization = content["organizations"][0]
    content["roles"] = [
        {
            **role,
            "id": f"role_{name}",
            "code": {**role["code"], "code": codes.ROLE[name]},
            "organizationIds": ["missing", organization["id"]],
        }
        for name in ("sponsor", "co-sponsor", "local sponsor", "manufacturer")
    ]
    identifier = content["studyIdentifiers"][0]
    content["studyIdentifiers"] = [
        {**identifier, "id": "id_missing", "scopeId": "missing"},
        {**identifier, "id": "id_present", "scopeId": organization["id"]},
    ]
    return StudyVersion.model_validate(content)


def test_roles_skip_a_missing_organization(version):
    present = version.organizations[0]
    assert version.sponsor_organization() is present
    assert version.manufacturer_organization() is present
    assert version.co_sponsor_organizations() == [present]
    assert version.local_sponsor_organizations() == [present]

    present.type.code = codes.ORGANIZATION["medical_device"]
    assert version.device_manufacturer_organizations() == [present]


@pytest.mark.parametrize(
    "query, scope",
    [("nct_identifier", "CT.gov"), ("fda_ind_identifier", "FDA")],
)
def test_identifiers_skip_a_missing_organization(version, query, scope):
    for identifier in version.studyIdentifiers:
        identifier.extensionAttributes = []
    version.organizations[0].name = scope
    assert getattr(version, query)().id == "id_present"

    version.organizations = []
    assert getattr(version, query)() is None
