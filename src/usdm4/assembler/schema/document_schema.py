from usdm4.assembler.schema.input_model import InputModel


class DocumentMetadata(InputModel):
    """Maps to usdm4.api.study_definition_document.StudyDefinitionDocument
    and its version. ``language`` is an ISO 639-1 code or language name
    ("fr", "French")."""

    label: str = ""
    version: str = ""
    status: str = "Draft"
    template: str = ""
    version_date: str = ""
    language: str = "en"


class Section(InputModel):
    section_number: str
    section_title: str = ""
    text: str = ""


class DocumentInput(InputModel):
    document: DocumentMetadata = DocumentMetadata()
    sections: list[Section] = []
