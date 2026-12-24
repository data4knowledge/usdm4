from typing import List, Literal
from .api_base_model import ApiBaseModelWithId
from .code import Code
from .governance_date import GovernanceDate, HasApprovalDate
from .narrative_content import NarrativeContent, NarrativeContentItem
from .comment_annotation import CommentAnnotation
from .chain import first_in_chain, in_chain_order


class StudyDefinitionDocumentVersion(HasApprovalDate, ApiBaseModelWithId):
    version: str
    status: Code
    dateValues: List[GovernanceDate] = []
    contents: List[NarrativeContent] = []
    notes: List[CommentAnnotation] = []
    instanceType: Literal["StudyDefinitionDocumentVersion"]

    def narrative_content_in_order(self) -> list[NarrativeContent]:
        return in_chain_order(self.contents)

    def find_narrative_content(self, id: str) -> NarrativeContent | None:
        map = self.narrative_content_map()
        return map[id] if id in map else None

    def find_narrative_content_by_number(
        self, section_number: str
    ) -> NarrativeContent | None:
        return next(
            (x for x in self.contents if x.sectionNumber == section_number), None
        )

    def find_narrative_content_by_title(
        self, section_title: str
    ) -> NarrativeContent | None:
        return next(
            (
                x
                for x in self.contents
                if (x.sectionTitle or "").upper() == section_title.upper()
            ),
            None,
        )

    def to_html(
        self, narrative_content_item_map: dict[str, NarrativeContentItem]
    ) -> str:
        result = ""
        narrative_contents = self.narrative_content_in_order()
        narrative_content: NarrativeContent
        for narrative_content in narrative_contents:
            content = narrative_content.content(narrative_content_item_map)
            if content:
                result += content
        return result

    def narrative_content_map(self) -> dict[NarrativeContent]:
        return {x.id: x for x in self.contents}

    def _first_narrative_content(self) -> NarrativeContent | None:
        return first_in_chain(self.contents)
