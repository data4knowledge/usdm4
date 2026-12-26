from typing import Literal

from .api_base_model import ApiBaseModelWithIdAndName


class NarrativeContentItem(ApiBaseModelWithIdAndName):
    text: str
    instanceType: Literal["NarrativeContentItem"]


class NarrativeContent(ApiBaseModelWithIdAndName):
    sectionNumber: str | None = None
    sectionTitle: str | None = None
    displaySectionNumber: bool
    displaySectionTitle: bool
    childIds: list[str] = []
    previousId: str | None = None
    nextId: str | None = None
    contentItemId: str | None = None
    instanceType: Literal["NarrativeContent"]

    def content(self, narrative_content_item_map: dict) -> str | None:
        content: NarrativeContentItem = self.content_item(narrative_content_item_map)
        return self.format_heading() + content.text if content else None

    def content_item(
        self, narrative_content_item_map: dict
    ) -> NarrativeContentItem | None:
        return narrative_content_item_map.get(self.contentItemId, None)

    def level(self) -> int:
        if self.sectionNumber is None or self.sectionNumber.lower().startswith(
            "appendix"
        ):
            result = 1
        else:
            text = self.sectionNumber.removesuffix(".")
            result = len(text.split("."))
        return result

    def format_heading(self) -> str:
        level = self.level()
        number = self.sectionNumber
        title = self.sectionTitle
        if number and number == "0":
            return ""
        elif number and title:
            return f"<h{level}>{number} {title}</h{level}>"
        elif number:
            return f"<h{level}>{number}</h{level}>"
        elif title:
            return f"<h{level}>{title}</h{level}>"
        else:
            return ""
