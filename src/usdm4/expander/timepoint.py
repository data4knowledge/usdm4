from simple_error_log import Errors

from usdm4.api.code import Code
from usdm4.api.schedule_timeline import ScheduleTimeline
from usdm4.api.scheduled_instance import ScheduledActivityInstance
from usdm4.api.study_design import StudyDesign

from .tick import Tick
from .timing_chain import time_from_anchor


class Timepoint:
    def __init__(
        self,
        study_design: StudyDesign,
        timeline: ScheduleTimeline,
        sai: ScheduledActivityInstance,
        errors: Errors,
        id: int,
        offset: int,
        pass_number: int = 1,
    ):
        self._sai: ScheduledActivityInstance = sai
        self._errors = errors
        self._timeline = timeline
        self._study_design = study_design
        hop = time_from_anchor(timeline, sai.id, errors)
        self._tick: int = (hop[0] if hop else 0) + offset
        self._id: str = f"TP_{id}"
        self._edges: list[str] = []
        self._pass: int = pass_number

    @property
    def tick(self) -> int:
        return self._tick

    @property
    def id(self) -> str:
        return self._id

    @property
    def pass_number(self) -> int:
        """How many times the walk has reached this instance, 1 outside a loop."""
        return self._pass

    @property
    def activities(self) -> bool:
        return len(self._sai.activityIds) > 0

    def add_edge(self, next: "Timepoint") -> None:
        self._edges.append(next.id)

    def activity_timelines(self) -> list[ScheduleTimeline]:
        activities = [
            self._study_design.find_activity(x) for x in self._sai.activityIds
        ]
        return [
            self._study_design.find_timeline(x.timelineId)
            for x in activities
            if x.timelineId
        ]

    def to_dict(self):
        parents = self._study_design.activity_parent()
        activities = [
            self._study_design.find_activity(x) for x in self._sai.activityIds
        ]
        return {
            "id": self._id,
            "tick": self._tick,
            "time": str(Tick(value=self._tick)),
            "label": self._sai.label,
            "encounter": self._study_design.find_encounter(self._sai.encounterId).label
            if self._sai.encounterId
            else None,
            "main_timeline": self._timeline.mainTimeline,
            "pass": self._pass,
            "activities": {
                "items": [
                    {
                        "label": x.label,
                        "parent": self._study_design.find_activity(parents[x.id]).label
                        if x.id in parents
                        else None,
                        "procedures": [p.label for p in x.definedProcedures],
                        "notes": [
                            {
                                "text": x.text,
                                "codes": [self._code_dict(c) for c in x.codes],
                            }
                            for x in x.notes
                        ],
                    }
                    for x in activities
                ]
            },
            "edges": self._edges,
        }

    def _code_dict(self, code: Code) -> dict:
        return {
            "code": code.code,
            "decode": code.decode,
            "system": code.codeSystem,
            "version": code.codeSystemVersion,
        }
