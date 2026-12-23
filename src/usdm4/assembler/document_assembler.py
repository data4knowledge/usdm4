from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.builder.builder import Builder
from usdm4.api.code import Code
from usdm4.api.narrative_content import NarrativeContent, NarrativeContentItem
from usdm4.api.study_definition_document import StudyDefinitionDocument
from usdm4.api.study_definition_document_version import StudyDefinitionDocumentVersion
from usdm4.api.geographic_scope import GeographicScope
from usdm4.api.governance_date import GovernanceDate
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.schema.document_schema import (
    DocumentInput,
    DocumentMetadata,
    Section,
)


class DocumentAssembler(BaseAssembler):
    """
    Assembler responsible for creating StudyDefinitionDocument and StudyDefinitionDocumentVersion objects
    from document data and structured content sections.

    This assembler processes protocol documents, their versions, and hierarchical content sections,
    creating narrative content structures with proper cross-references and governance dates.
    It handles the conversion of structured document data into USDM-compliant document objects.
    """

    MODULE = "usdm4.assembler.document_assembler.DocumentAssembler"
    DIV_OPEN_NS = '<div xmlns="http://www.w3.org/1999/xhtml">'
    DIV_CLOSE = "</div>"

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the DocumentAssembler.

        Args:
            builder (Builder): The builder instance for creating USDM objects
            errors (Errors): Error handling instance for logging issues
        """
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self.clear()

    def clear(self):
        self._document: StudyDefinitionDocument = None
        self._document_version: StudyDefinitionDocumentVersion = None
        self._contents = []
        self._dates = []

    def execute(self, data: DocumentInput) -> None:
        """
        Builds the document, its version and its narrative content.

        Sections are nested by the depth of their section number (``1`` is level
        1, ``1.1`` level 2), then linked in order (previousId/nextId).

        Args:
            data: The document's metadata and its sections, in document order.
        """
        try:
            document = data.document
            self._create_date(document)
            self._document_version = self._builder.create(
                StudyDefinitionDocumentVersion,
                {
                    "version": document.version,
                    "status": self._encoder.document_status(document.status),
                    "dateValues": self._dates,
                },
            )
            self._document = self._builder.create(
                StudyDefinitionDocument,
                {
                    "name": self._label_to_name(document.label),
                    "label": document.label,
                    "description": "Protocol Document",
                    "language": self._language(document.language),
                    "type": self._builder.cdisc_code("C70817", "Protocol"),
                    "templateName": document.template,
                    "versions": [self._document_version],
                },
            )
            self._section_to_narrative(None, data.sections, 0, 1)
            self._builder.double_link(
                self._document_version.contents, "previousId", "nextId"
            )
        except Exception as e:
            self._errors.exception(
                "Failed during creation of document",
                e,
                KlassMethodLocation(self.MODULE, "execute"),
            )

    @property
    def document(self) -> StudyDefinitionDocument:
        return self._document

    @property
    def document_version(self) -> StudyDefinitionDocumentVersion:
        return self._document_version

    @property
    def contents(self) -> list[NarrativeContentItem]:
        return self._contents

    @property
    def dates(self) -> list[GovernanceDate]:
        return self._dates

    def _language(self, text: str) -> Code | None:
        """Language code or name → Code, with a warned English default."""
        code = self._builder.iso639_code_or_decode(text)
        if code is None:
            self._errors.warning(
                f"Document language '{text}' not decoded; defaulting to 'English'.",
                KlassMethodLocation(self.MODULE, "_language"),
            )
            code = self._builder.iso639_code("en")
        return code

    def _section_to_narrative(
        self, parent: NarrativeContent, sections: list[Section], index: int, level: int
    ) -> int:
        # Guard against empty input — the schema permits ``sections: []`` and
        # the corpus exercises that branch on protocols with no extracted
        # narrative content. Without this check, the ``sections[local_index]``
        # below IndexErrors before the loop's existing length check kicks in.
        if not sections or index >= len(sections):
            return index
        process = True
        previous = None
        local_index = index
        location = KlassMethodLocation(self.MODULE, "_section_to_narrative")
        while process:
            section = sections[local_index]
            section_level = self._section_level(section)
            if section_level == level:
                nc_text = f"{self.DIV_OPEN_NS}{section.text}{self.DIV_CLOSE}"
                nci = self._builder.create(
                    NarrativeContentItem,
                    {"name": f"NCI-{local_index}", "text": nc_text},
                )
                nc = self._builder.create(
                    NarrativeContent,
                    {
                        "name": f"NC-{local_index}",
                        "sectionNumber": section.section_number,
                        "displaySectionNumber": bool(section.section_number),
                        "sectionTitle": section.section_title,
                        "displaySectionTitle": bool(section.section_title),
                        "contentItemId": nci.id,
                        "childIds": [],
                        "previousId": None,
                        "nextId": None,
                    },
                )
                self._document_version.contents.append(nc)
                self._contents.append(nci)
                if parent:
                    parent.childIds.append(nc.id)
                previous = nc
                local_index += 1
            elif section_level > level:
                if previous:
                    local_index = self._section_to_narrative(
                        previous, sections, local_index, level + 1
                    )
                else:
                    # A heading level is skipped (9.2 then 9.2.1.1): keep the
                    # section under the nearest section above it (issue 97).
                    sn = section.section_number
                    missing = ".".join(sn.rstrip(".").split(".")[:level])
                    above = parent.sectionNumber if parent else "the top level"
                    self._errors.warning(
                        f"Section {sn} skips a heading level (no {missing}); placed under {above}",
                        location,
                    )
                    local_index = self._section_to_narrative(
                        parent, sections, local_index, level + 1
                    )
            elif section_level < level:
                return local_index
            if local_index >= len(sections):
                process = False
        return local_index

    @staticmethod
    def _section_level(section: Section) -> int:
        return len(section.section_number.removesuffix(".").split("."))

    def _create_date(self, document: DocumentMetadata) -> None:
        """Creates the protocol's approval date, of global scope, from the
        version date. The study assembler adds it to the study version."""
        try:
            if actual_date := self._encoder.to_date(document.version_date):
                protocol_date_code = self._builder.cdisc_code(
                    "C71476",
                    "Approval Date",
                )
                global_code = self._builder.cdisc_code("C68846", "Global")
                global_scope = self._builder.create(
                    GeographicScope, {"type": global_code}
                )
                protocol_date = self._builder.create(
                    GovernanceDate,
                    {
                        "name": "PROTOCOL-DATE",  # Internal name for the date
                        "type": protocol_date_code,  # CDISC code for date type
                        "dateValue": actual_date,
                        "geographicScopes": [global_scope],  # Global scope application
                    },
                )
                if protocol_date:
                    self._dates.append(protocol_date)
            else:
                self._errors.warning(
                    "No document approval date detected",
                    KlassMethodLocation(self.MODULE, "_create_date"),
                )
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of governance date '{document.version_date}'",
                e,
                KlassMethodLocation(self.MODULE, "_create_date"),
            )
