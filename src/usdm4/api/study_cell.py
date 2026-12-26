from typing import Literal

from .api_base_model import ApiBaseModelWithId


class StudyCell(ApiBaseModelWithId):
    armId: str
    epochId: str
    elementIds: list[str]
    instanceType: Literal["StudyCell"]
