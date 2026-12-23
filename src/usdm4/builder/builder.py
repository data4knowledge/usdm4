from uuid import uuid4
from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.api.wrapper import Wrapper
from usdm4.api.code import Code
from usdm4.api.alias_code import AliasCode
from usdm4.api.geographic_scope import GeographicScope
from usdm4.api.governance_date import GovernanceDate
from usdm4.api.organization import Organization
from usdm4.api.study import Study
from usdm4.api.study_definition_document import StudyDefinitionDocument
from usdm4.api.study_definition_document_version import StudyDefinitionDocumentVersion
from usdm4.api.identifier import StudyIdentifier
from usdm4.api.study_title import StudyTitle
from usdm4.api.study_version import StudyVersion
from usdm4.api.biomedical_concept import BiomedicalConcept
from usdm4.api import __all__ as v4_classes
from usdm4.__info__ import __model_version__, __package_version__
from usdm4.base.id_manager import IdManager
from usdm4.base.api_instance import APIInstance
from usdm4.ct import codes
from usdm4.ct.cdisc.library import Library as CdiscCTLibrary
from usdm4.bc.cdisc.library import Library as CdiscBCLibrary
from usdm4.data_store.data_store import DataStore
from usdm4.ct.iso.iso3166.library import Library as Iso3166Library
from usdm4.ct.iso.iso639.library import Library as Iso639Library
from usdm4.builder.cross_reference import CrossReference
from usdm4.api.api_base_model import ApiBaseModelWithId
from usdm4.builder.other_ct_version_manager import OtherCTVersionManager


class Builder:
    MODULE = "usdm4.builder.builder.Builder"

    def __init__(self, root_path: str, errors: Errors):
        self._id_manager: IdManager = IdManager(v4_classes)
        self.errors = errors
        self.api_instance: APIInstance = APIInstance(self._id_manager)
        self._cdisc_ct_library = CdiscCTLibrary(root_path)
        self._cdisc_bc_library = CdiscBCLibrary(root_path, self._cdisc_ct_library)
        self._iso3166_library = Iso3166Library(root_path)
        self._iso639_library = Iso639Library(root_path)
        self.cross_reference = CrossReference()
        self.other_ct_version_manager = OtherCTVersionManager()
        self._data_store = None

        # Lazy loading: Track if CT libraries have been loaded
        self._ct_loaded = False
        self._cdisc_code_system = None
        self._cdisc_code_system_version = None

    def _ensure_ct_loaded(self):
        """Lazy load CT libraries only when first needed."""
        if not self._ct_loaded:
            self._cdisc_ct_library.load()
            self._cdisc_bc_library.load()
            self._iso3166_library.load()
            self._iso639_library.load()
            self._cdisc_code_system = self._cdisc_ct_library.system
            self._cdisc_code_system_version = self._cdisc_ct_library.version
            self._ct_loaded = True

    # The CT libraries load on first access, so a caller reading one directly
    # (e.g. the amendments assembler's ISO 3166 lookups) never gets an
    # unloaded library (GitHub 107).

    @property
    def cdisc_ct_library(self) -> CdiscCTLibrary:
        self._ensure_ct_loaded()
        return self._cdisc_ct_library

    @property
    def cdisc_bc_library(self) -> CdiscBCLibrary:
        self._ensure_ct_loaded()
        return self._cdisc_bc_library

    @property
    def iso3166_library(self) -> Iso3166Library:
        self._ensure_ct_loaded()
        return self._iso3166_library

    @property
    def iso639_library(self) -> Iso639Library:
        self._ensure_ct_loaded()
        return self._iso639_library

    def clear(self):
        self._id_manager.clear()
        self.errors.clear()
        self.cross_reference.clear()
        self._data_store = None

    @property
    def data_store(self) -> DataStore | None:
        """The DataStore created by seed(), or None if not seeded. Public
        accessor so callers (e.g. TagResolver users) need not touch
        _data_store."""
        return self._data_store

    def seed(self, file_path: str):
        self._data_store = DataStore(file_path)
        self._data_store.decompose()
        for klass in v4_classes:
            for instance in self._data_store.instances_by_klass(klass):
                if "id" in instance:
                    self._id_manager.add_id(klass, instance["id"])

    def create(
        self, klass: str, params: dict, cross_reference: bool = True
    ) -> ApiBaseModelWithId | None:
        try:
            object: ApiBaseModelWithId = self.api_instance.create(klass, params)
            if self._check_object(object) and cross_reference:
                name = self._set_name(object, params)
                self.cross_reference.add(object, name)
            return object
        except Exception as e:
            # print(f"EXCEPTION ON CREATE: {e}")
            location = KlassMethodLocation(self.MODULE, "create")
            self.errors.exception(
                f"Failed to create instance of klass '{klass}' with params {params}, reason: {e}",
                e,
                location,
            )
            return None

    def duplicate(self, instance: ApiBaseModelWithId) -> ApiBaseModelWithId | None:
        """Return a deep copy of ``instance`` with fresh ids throughout.

        Use when the same logical content (e.g. an approval ``GovernanceDate``,
        a default ``dataOriginType`` ``Code``) needs to live at more than one
        path in the assembled study. Sharing the same Python instance produces
        the same ``id`` at multiple paths after ``model_dump`` serialisation,
        which DDF00083 (and CORE-001015) flag as a uniqueness violation.

        The returned model is fully validated and has been registered with
        the cross-reference index, so it can be used anywhere the original
        could be.
        """
        if instance is None:
            return None
        klass = instance.__class__
        params = instance.model_dump(by_alias=True)
        # Walk the dict assigning a fresh id to every dict that carries an
        # ``instanceType``. ``_set_ids`` already does this — same mechanism
        # used by ``bc()`` for biomedical-concept loading.
        self._set_ids(params)
        # Skip the cross-reference index — the duplicate shares its
        # ``name`` with the original, which the index rejects as a
        # collision. ``bc()`` does the same for the same reason.
        return self.create(klass, params, cross_reference=False)

    def _check_object(self, object) -> bool:
        return True if object and hasattr(object, "id") else False

    def _set_name(self, object, params: dict) -> str | None:
        if hasattr(object, "name"):
            return object.name
        elif "name" in params:
            return params["name"]
        return None

    def minimum(self, title: str, identifier: str, version: str) -> "Wrapper":
        """
        Create a minimum study with the given title, identifier, and version.
        """
        self._ensure_ct_loaded()
        # Define the codes to be used in the study
        english_code = self.iso639_code("en")
        title_type = self.cdisc_code(codes.OFFICIAL_TITLE)
        organization_type_code = self.cdisc_code(codes.PHARMACEUTICAL_COMPANY)
        doc_status_code = self.cdisc_code(codes.APPROVED)
        protocol_code = self.cdisc_code(codes.PROTOCOL)
        global_code = self.cdisc_code(codes.GLOBAL)
        global_scope = self.create(GeographicScope, {"type": global_code})
        approval_date_code = self.cdisc_code(codes.APPROVAL_DATE)

        # Study Title
        study_title = self.create(StudyTitle, {"text": title, "type": title_type})

        # Governance dates
        approval_date = self.create(
            GovernanceDate,
            {
                "name": "D_APPROVE",
                "label": "Design Approval",
                "description": "Design approval date",
                "type": approval_date_code,
                "dateValue": "2006-06-01",
                "geographicScopes": [global_scope],
            },
        )
        # Define the organization and the study identifier
        organization = self.create(
            Organization,
            {
                "name": "Sponsor",
                "type": organization_type_code,
                "identifier": "To be provided",
                "identifierScheme": "To be provided",
                "legalAddress": None,
            },
        )
        study_identifier = self.create(
            StudyIdentifier,
            {"text": identifier, "scopeId": organization.id},
        )

        # Documenta
        study_definition_document_version = self.create(
            StudyDefinitionDocumentVersion,
            {"version": "1", "status": doc_status_code, "dateValues": [approval_date]},
        )
        study_definition_document = self.create(
            StudyDefinitionDocument,
            {
                "name": "PROTOCOL DOCUMENT",
                "label": "Protocol Document",
                "description": "The entire protocol document",
                "language": english_code,
                "type": protocol_code,
                "templateName": "Sponsor",
                "versions": [study_definition_document_version],
            },
        )

        study_version = self.create(
            StudyVersion,
            {
                "versionIdentifier": "1",
                "rationale": "To be provided",
                "titles": [study_title],
                "studyDesigns": [],
                "documentVersionIds": [study_definition_document_version.id],
                "studyIdentifiers": [study_identifier],
                "studyPhase": None,
                "dateValues": [approval_date],
                "amendments": [],
                "organizations": [organization],
            },
        )
        study = self.create(
            Study,
            {
                "id": str(uuid4()),
                "name": "Study",
                "label": title,
                "description": title,
                "versions": [study_version],
                "documentedBy": [study_definition_document],
            },
        )

        # Return the wrapper for the study
        result = self.api_instance.create(
            Wrapper,
            {
                "study": study,
                "usdmVersion": __model_version__,
                "systemName": "Python USDM4 Package",
                "systemVersion": __package_version__,
            },
        )
        return result

    def klass_and_attribute(self, klass: str, attribute: str) -> dict:
        self._ensure_ct_loaded()
        return self.cdisc_ct_library.klass_and_attribute(klass, attribute)

    def klass_and_attribute_value(self, klass: str, attribute: str, value: str) -> Code:
        self._ensure_ct_loaded()
        code_item, version = self.cdisc_ct_library.klass_and_attribute_value(
            klass, attribute, value
        )
        return (
            self.create(
                Code,
                {
                    "code": code_item["conceptId"],
                    "codeSystem": self._cdisc_code_system,
                    "codeSystemVersion": version,
                    "decode": code_item["preferredTerm"],
                },
            )
            if code_item
            else None
        )

    def codelist(self, codelist_id: str) -> dict | None:
        """A copy of the codelist ``codelist_id`` with its terms from the CT
        library (CDISC and the ICH M11 codelists), or None when not loaded."""
        self._ensure_ct_loaded()
        return self.cdisc_ct_library.codelist(codelist_id)

    def cdisc_code(self, code: str, decode: str = "") -> Code:
        """Build a CDISC ``Code`` from a concept id.

        The canonical ``preferredTerm`` for the concept is always read from
        the loaded CT library and used as the ``decode``. The ``decode``
        parameter is kept on the signature for backward compatibility with
        existing call sites but is no longer consulted — passing a stale
        decode (e.g. ``"Pharmaceutical Company"`` for ``C54149`` whose
        current preferredTerm is ``"Drug Company"``) used to produce
        DDF-rule decode-mismatch failures (DDF00200 / DDF00259).

        If the concept is not in the CT library the method returns ``None``
        — same behaviour as before.
        """
        self._ensure_ct_loaded()
        cl = self.cdisc_ct_library.cl_by_term(code)
        if not cl:
            return None
        # Look up the canonical preferredTerm by conceptId within the
        # codelist's terms array. Fall back to the passed-in decode only
        # if the term isn't present in the codelist's terms list (which
        # would be unexpected — cl_by_term resolved the codelist via this
        # code — but keep the fallback so a misshapen CT entry doesn't
        # silently emit Code(decode="").
        preferred = next(
            (
                term["preferredTerm"]
                for term in cl.get("terms", [])
                if term.get("conceptId") == code
            ),
            decode,
        )
        return self.create(
            Code,
            {
                "code": code,
                "codeSystem": self._cdisc_code_system,
                "codeSystemVersion": cl["source"]["effective_date"],
                "decode": preferred,
            },
        )

    def cdisc_unit_code(self, unit: str) -> Code:
        self._ensure_ct_loaded()
        unit = self.cdisc_ct_library.unit(unit)
        unit_cl = self.cdisc_ct_library.unit_code_list()
        return (
            self.create(
                Code,
                {
                    "code": unit["conceptId"],
                    "codeSystem": self._cdisc_code_system,
                    "codeSystemVersion": unit_cl["source"]["effective_date"],
                    "decode": unit["preferredTerm"],
                },
            )
            if unit
            else None
        )

    def alias_code(self, standard_code: Code) -> AliasCode:
        return self.create(AliasCode, {"standardCode": standard_code})

    def bc(self, name) -> BiomedicalConcept | None:
        """The CDISC library's biomedical concept, by its name or a synonym.
        A synonym that only repeats the label is left out (DDF00236)."""
        self._ensure_ct_loaded()
        if self.cdisc_bc_library.exists(name):
            bc_params = self.cdisc_bc_library.usdm(name)
            self._set_ids(bc_params)
            label = (bc_params.get("label") or "").lower()
            synonyms = [s for s in bc_params.get("synonyms", []) if s.lower() != label]
            return self.create(
                BiomedicalConcept, {**bc_params, "synonyms": synonyms}, False
            )  # No cross reference for BCs
        else:
            return None

    def iso3166_code_or_decode(self, text: str) -> Code:
        self._ensure_ct_loaded()
        code, decode = self.iso3166_library.code_or_decode(text)
        if code:
            return self.create(
                Code,
                {
                    "code": code,
                    "codeSystem": self.iso3166_library.system,
                    "codeSystemVersion": self.iso3166_library.version,
                    "decode": decode,
                },
            )
        else:
            return None

    def iso3166_code(self, code: str) -> Code:
        self._ensure_ct_loaded()
        code, decode = self.iso3166_library.decode(code)
        if code:
            return self.create(
                Code,
                {
                    "code": code,
                    "codeSystem": self.iso3166_library.system,
                    "codeSystemVersion": self.iso3166_library.version,
                    "decode": decode,
                },
            )
        else:
            return None

    def iso639_code_or_decode(self, text: str) -> Code:
        self._ensure_ct_loaded()
        code, decode = self.iso639_library.code_or_decode(text)
        # print(f"ISO639: {text} = [{code} {decode}]")
        if code:
            return self.create(
                Code,
                {
                    "code": code,
                    "codeSystem": self.iso639_library.system,
                    "codeSystemVersion": self.iso639_library.version,
                    "decode": decode,
                },
            )
        else:
            return None

    def iso639_code(self, code: str) -> Code:
        self._ensure_ct_loaded()
        code, decode = self.iso639_library.decode(code)
        if code:
            return self.create(
                Code,
                {
                    "code": code,
                    "codeSystem": self.iso639_library.system,
                    "codeSystemVersion": self.iso639_library.version,
                    "decode": decode,
                },
            )
        else:
            return None

    def iso3166_region_code(self, code: str) -> Code:
        self._ensure_ct_loaded()
        code, decode = self.iso3166_library.region_code(code)
        return self.create(
            Code,
            {
                "code": code,
                "codeSystem": self.iso3166_library.system,
                "codeSystemVersion": self.iso3166_library.version,
                "decode": decode,
            },
        )

    def other_code(self, code: str, system: str, version: str, decode: str) -> Code:
        return self.create(
            Code,
            {
                "code": code,
                "codeSystem": system,
                "codeSystemVersion": version,
                "decode": decode,
            },
        )

    def ncit_code(self, code: str, decode: str) -> Code:
        """The ``Code`` for an NCIt concept that is in no loaded codelist."""
        return self.other_code(code, codes.NCIT_SYSTEM, codes.NCIT_VERSION, decode)

    def sponsor(self, sponsor_name: str) -> Organization:
        self._ensure_ct_loaded()
        sponsor_code = self.cdisc_code(codes.PHARMACEUTICAL_COMPANY)
        return self.create(
            Organization,
            {
                "name": sponsor_name,
                "label": sponsor_name,
                "type": sponsor_code,
                "identifier": "---------",
                "identifierScheme": "DUNS",
                # "legalAddress": address
            },
        )

    def double_link(self, items, prev_attribute, next_attribute):
        for idx, item in enumerate(items):
            if idx == 0:
                setattr(item, prev_attribute, None)
            else:
                the_id = getattr(items[idx - 1], "id")
                setattr(item, prev_attribute, the_id)
            if idx == len(items) - 1:
                setattr(item, next_attribute, None)
            else:
                the_id = getattr(items[idx + 1], "id")
                setattr(item, next_attribute, the_id)

    def load(self, data: dict):
        self._decompose(data)

    def _decompose(self, data) -> None:
        if isinstance(data, dict):
            self._add_id(data)
            for _, value in data.items():
                if isinstance(value, dict):
                    self._decompose(value)
                elif isinstance(value, list):
                    for item in value:
                        self._decompose(item)

    def _add_id(self, data: dict):
        self._id_manager.add_id(data["instanceType"], data["id"])

    def _set_ids(self, parent):
        # Walk an instance-shaped dict, assigning a fresh ``id`` to every
        # nested dict that has an ``instanceType``. Anything that isn't an
        # instance dict (scalars, datetime values, plain configuration
        # dicts) is treated as a leaf — we don't mint ids for non-USDM
        # entities and we don't fail on field types like ``datetime.date``
        # that turn up inside Pydantic dumps.
        if not isinstance(parent, dict) or "instanceType" not in parent:
            return
        parent["id"] = self._id_manager.build_id(parent["instanceType"])
        for _, value in parent.items():
            if isinstance(value, list):
                for child in value:
                    self._set_ids(child)
            elif isinstance(value, dict):
                self._set_ids(value)
