"""The timeline assembler's input — issue 63; structured in issue 73 (U4-35).

One ``ScheduleTimelineInput`` per timeline. ``usdm4`` is algorithm only and
never reads printed text: the caller (``usdm4_protocol``, which may use AI;
``protocol_corpus``'s ground truth; or any algorithmic source) turns the
printed schedule into structure, and hands every header value over as a
structured object. Specification: ``docs/spec/timeline_assembler.md`` § 2
and § 6 U4-35.

Every value object carries:

- ``text`` — the source as printed, for debug and after-the-event analysis.
  Never read or interpreted. Its one use is as a label, copied verbatim into
  USDM; when it is empty the label is rendered from the structure. Empty when
  the caller structured the value from an algorithmic source.
- ``markers`` — the footnote markers printed on THIS value
  (``Visit 3^1,2`` → ``["1", "2"]``, issue 64).
- ``redacted`` — the sponsor printed ``CCI`` in place of the value. The
  structured fields must then be empty.

A value whose structured fields are all empty and that is not redacted is
*text only*: the caller states the value is printed but could not be
structured. It is carried as a label and never read (U4-3: a text-only timing
is a zero timing plus a warning).

Day numbers (timing, time ranges) are the numbers as printed; ``usdm4``
applies the Day 0 rule using the timeline's ``day_zero`` flag.

This module checks STRUCTURE only — required fields, types, value ranges and
references inside one timeline (column ids, cell columns, activity parents,
footnote markers). References ACROSS timelines — a column copied from another
timeline (``copy_of``, issue 75, U4-37) — are checked by ``check_copies``, and
the instances a profile is run from (``attaches_at``, GitHub 111) by
``check_attachments``; ``AssemblerInput`` calls both on its ``soa``.

Unknown keys are refused (``extra="forbid"``). An input that dropped them
silently once hid a classification field from the assembler for some time; a
contract other programs generate should say when it is misused.
"""

from typing import ClassVar, Literal

from pydantic import ConfigDict, Field, model_validator

from usdm4.assembler.schema.input_model import InputModel

TimelineType = Literal[
    "main",
    "extension_study",
    "continued_access",
    "follow_up",
    "arm",
    "cohort",
    "unscheduled",
    "early_termination",
    "adverse_event",
    "profile",
    "unclassified",
]

TimelineFamily = Literal["planned", "variant", "conditional", "profile", "unclassified"]

FAMILY: dict[str, str] = {
    "main": "planned",
    "extension_study": "planned",
    "continued_access": "planned",
    "follow_up": "planned",
    "arm": "variant",
    "cohort": "variant",
    "unscheduled": "conditional",
    "early_termination": "conditional",
    "adverse_event": "conditional",
    "profile": "profile",
    "unclassified": "unclassified",
}

# The only units accepted (U4-35). The caller normalises; nothing else is read.
Unit = Literal["minutes", "hours", "days", "weeks", "months", "years"]

# The printed header rows of a column, in the order they are read. Also the
# only keys ``ScheduleTimelineInput.rows`` accepts.
HEADER_FIELDS: tuple[str, ...] = (
    "epoch",
    "visit",
    "cycle",
    "cycle_length",
    "timing",
    "window",
)

# Every value a column can carry: the header rows plus ``delay`` (R8), which
# is printed in whichever row the protocol uses.
VALUE_FIELDS: tuple[str, ...] = HEADER_FIELDS + ("delay",)


def family_of(timeline_type: str) -> str:
    """The family a timeline type belongs to. Derived, never supplied."""
    return FAMILY[timeline_type]


class _Value(InputModel):
    """What every header value carries besides its structure."""

    text: str = ""
    markers: list[str] = []
    redacted: bool = False

    # The structured fields of the subclass; all set, or all empty.
    _STRUCTURE: ClassVar[tuple[str, ...]] = ()
    # The fields that must be set for the value to be structured (a subclass
    # may have optional ones, e.g. a cycle's ``last``).
    _REQUIRED: ClassVar[tuple[str, ...]] = ()

    def _set(self) -> list[str]:
        return [name for name in self._STRUCTURE if getattr(self, name) is not None]

    @property
    def structured(self) -> bool:
        """True when the value carries its structure (not text only, not
        redacted)."""
        return not self.redacted and all(
            getattr(self, name) is not None for name in self._REQUIRED
        )

    def _check_value(self) -> None:
        """Shared rules: a redacted value carries no structure; a value with
        no structure is text only and needs its text; a structured value has
        every required field."""
        name = type(self).__name__
        set_fields = self._set()
        if self.redacted:
            if set_fields:
                raise ValueError(
                    f"a redacted {name} carries no structure; set: {set_fields}"
                )
            return
        if not set_fields:
            if not self.text.strip():
                raise ValueError(
                    f"a {name} needs its structure, printed text, or redacted; "
                    "use null for a value that is not there"
                )
            return
        missing = [f for f in self._REQUIRED if getattr(self, f) is None]
        if missing:
            raise ValueError(f"a {name} is missing {missing}")


class LabelValue(_Value):
    """An epoch or visit: free text. The text is the value."""

    @model_validator(mode="after")
    def _check(self) -> "LabelValue":
        if not self.redacted and not self.text.strip():
            raise ValueError(
                "an epoch or visit needs its text, or redacted; use null for a "
                "value that is not there"
            )
        return self


# Issue 92: a timing's ``from`` naming the timeline's start, not a column.
TIMELINE_START = "start"


def _from_start(column: "ColumnInput") -> bool:
    """The column's timing is a delay from the timeline's start."""
    return column.timing is not None and column.timing.from_ == TIMELINE_START


class TimingValue(_Value):
    """A scheduled time, in printed day (week, hour …) numbers.

    - a point: ``{value: 1, unit: "days"}`` (``Day 1``);
    - a range: ``{start: -28, end: -1, unit: "days"}`` (``Day -28 to Day -1``)
      — the visit falls anywhere in the span; how that is stored in USDM is
      ``usdm4``'s business (U4-35);
    - a delay from another column of the same timeline: ``{value: 30, unit:
      "days", from: "C7"}`` (``30 days after last dose``, the last dose given
      at column ``C7``) — not on the study clock (issue 91);
    - a delay from the timeline's start: ``{value: 30, unit: "days", from:
      "start"}`` (a follow-up entered when the last dose is taken at home;
      issue 92). The first column may use it; a later column only when the
      first column does too, every such delay counting from the one start
      (`4 and 20 weeks after surgery`, Dave 2026-12-27).
    """

    model_config = ConfigDict(populate_by_name=True)

    value: int | None = None
    start: int | None = None
    end: int | None = None
    unit: Unit | None = None
    # Issue 91: the id of the column the value is measured from; issue 92:
    # ``TIMELINE_START`` for the timeline's start.
    from_: str | None = Field(default=None, alias="from")

    _STRUCTURE: ClassVar[tuple[str, ...]] = ("value", "start", "end", "unit")

    @property
    def structured(self) -> bool:
        if self.redacted or self.unit is None:
            return False
        return self.value is not None or self.start is not None

    @property
    def is_range(self) -> bool:
        return self.start is not None

    @model_validator(mode="after")
    def _check(self) -> "TimingValue":
        if self.redacted or not self._set():
            if self.from_ is not None:
                raise ValueError(
                    "a timing from another column needs its value and unit"
                )
            self._check_value()
            return self
        if self.unit is None:
            raise ValueError("a timing needs its unit")
        point = self.value is not None
        range_ = self.start is not None or self.end is not None
        if point and range_:
            raise ValueError(
                "a timing is a point (value) or a range (start, end), not both"
            )
        if self.from_ is not None:
            if not self.from_.strip():
                raise ValueError("a timing's from names a column id, not blank")
            if not point:
                raise ValueError("a timing from another column is a value, not a range")
            if self.value < 0:
                raise ValueError(
                    f"a timing from another column is a delay after it, never "
                    f"negative ({self.value})"
                )
        if not point and not range_:
            raise ValueError("a timing needs a value, or a start and an end")
        if range_:
            if self.start is None or self.end is None:
                raise ValueError("a time range needs both its start and its end")
            if self.end < self.start:
                raise ValueError(
                    f"a time range's end ({self.end}) is before its start "
                    f"({self.start})"
                )
        return self


class WindowValue(_Value):
    """A window: ``{before: 3, after: 3, unit: "days"}`` (``±3 days``), both
    distances from the scheduled time, never negative."""

    before: int | None = None
    after: int | None = None
    unit: Unit | None = None

    _STRUCTURE: ClassVar[tuple[str, ...]] = ("before", "after", "unit")
    _REQUIRED: ClassVar[tuple[str, ...]] = ("before", "after", "unit")

    @model_validator(mode="after")
    def _check(self) -> "WindowValue":
        self._check_value()
        for name in ("before", "after"):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"a window's {name} may not be negative ({value})")
        return self


class CycleValue(_Value):
    """A cycle: ``{first: 2, last: 2}`` a single cycle, ``{first: 1, last: 6}``
    a range, ``{first: 3, last: null}`` open-ended (``Cycle 3+``)."""

    first: int | None = None
    last: int | None = None

    _STRUCTURE: ClassVar[tuple[str, ...]] = ("first", "last")
    _REQUIRED: ClassVar[tuple[str, ...]] = ("first",)

    @property
    def is_range(self) -> bool:
        return self.last is None or self.last != self.first

    @model_validator(mode="after")
    def _check(self) -> "CycleValue":
        self._check_value()
        if self.first is not None and self.first < 0:
            raise ValueError(f"a cycle number may not be negative ({self.first})")
        if self.first is not None and self.last is not None and self.last < self.first:
            raise ValueError(
                f"a cycle range's last ({self.last}) is before its first ({self.first})"
            )
        return self


class QuantityValue(_Value):
    """A cycle length: ``{value: 21, unit: "days"}``. Never zero."""

    value: int | None = None
    unit: Unit | None = None

    _STRUCTURE: ClassVar[tuple[str, ...]] = ("value", "unit")
    _REQUIRED: ClassVar[tuple[str, ...]] = ("value", "unit")

    @model_validator(mode="after")
    def _check(self) -> "QuantityValue":
        self._check_value()
        if self.value is not None and self.value <= 0:
            raise ValueError(f"a cycle length must be more than 0 ({self.value})")
        return self


class DelayValue(_Value):
    """A variable delay (R8, U4-10): ``{min: 2, max: 10, unit: "days"}``
    (``Washout 2-10 days``). ``max`` null: no printed maximum. Accepted and
    carried; built by R8."""

    min: int | None = None
    max: int | None = None
    unit: Unit | None = None

    _STRUCTURE: ClassVar[tuple[str, ...]] = ("min", "max", "unit")
    _REQUIRED: ClassVar[tuple[str, ...]] = ("min", "unit")

    @model_validator(mode="after")
    def _check(self) -> "DelayValue":
        self._check_value()
        if self.min is not None and self.min < 0:
            raise ValueError(f"a delay's min may not be negative ({self.min})")
        if self.min is not None and self.max is not None and self.max < self.min:
            raise ValueError(
                f"a delay's max ({self.max}) is less than its min ({self.min})"
            )
        return self


class VisitRange(InputModel):
    """The visit numbers a repeat prints (issue 84): ``2-17`` →
    ``{first: 2, last: 17}``; a series run on, ``V2, V3 … VX`` →
    ``{first: 2, last: null}``."""

    first: int
    last: int | None = None

    @model_validator(mode="after")
    def _check(self) -> "VisitRange":
        if self.last is not None and self.last < self.first:
            raise ValueError(
                f"a visit range's last ({self.last}) is before its first ({self.first})"
            )
        return self


class RepeatValue(_Value):
    """A visit that repeats (issue 84). ``visits`` with both ends is a set of
    explicit visits (``2-17`` over ``Week 3-11``), expanded into one visit
    each; with no ``last`` — or no ``visits`` — an open repeat (``Q12 Wks``,
    ``Every 6 months``), never expanded: one visit and a loop. ``period`` is
    how often, when printed; ``end`` a printed bound (``until Day 60``),
    carried as the loop's exit text."""

    visits: VisitRange | None = None
    period: QuantityValue | None = None
    end: TimingValue | None = None

    _STRUCTURE: ClassVar[tuple[str, ...]] = ("visits", "period", "end")

    @model_validator(mode="after")
    def _check(self) -> "RepeatValue":
        self._check_value()
        return self


class HeaderNote(InputModel):
    """A further header row kept as text only — a second timing row, a timing
    clarification, an unassigned row. Its text is never read; its footnote
    markers link to the column like a header value's (issue 94)."""

    role: str
    text: str
    markers: list[str] = []


class CopyOf(InputModel):
    """The column a copied column repeats (issue 75, U4-37): the id of the
    timeline it is printed in first and its column id there. The two share
    one ``Encounter``."""

    timeline: str
    column: str


class InstanceRef(InputModel):
    """A column of another timeline, by that timeline's id and the column's
    id there (GitHub 111): the instance a profile is run from."""

    timeline: str
    column: str


class ColumnInput(InputModel):
    """One column of the schedule, in document order. Footnote markers sit
    on the value they are printed on, not on the column (issue 64).
    ``copy_of`` marks a column printed in two timelines — the same visit —
    and names the original (issue 75)."""

    id: str
    copy_of: CopyOf | None = None
    epoch: LabelValue | None = None
    visit: LabelValue | None = None
    cycle: CycleValue | None = None
    cycle_length: QuantityValue | None = None
    timing: TimingValue | None = None
    window: WindowValue | None = None
    delay: DelayValue | None = None
    repeat: RepeatValue | None = None
    notes: list[HeaderNote] = []

    @model_validator(mode="after")
    def _check(self) -> "ColumnInput":
        if not self.id.strip():
            raise ValueError("a column id may not be blank")
        if self.repeat is not None and self.cycle is not None:
            raise ValueError(
                f"column {self.id!r}: a repeat is not a cycle; send one or the other"
            )
        if self.repeat is not None and self.delay is not None:
            raise ValueError(
                f"column {self.id!r}: a gate is not a visit, so it cannot repeat"
            )
        if self.delay is not None and self.copy_of is not None:
            raise ValueError(
                f"column {self.id!r}: a gate is not a visit, so it cannot be a copy"
            )
        if self.delay is not None and (
            self.timing is not None or self.window is not None
        ):
            raise ValueError(
                f"column {self.id!r}: a delay has no anchored time, so no timing "
                "or window on the same column"
            )
        return self


class CellInput(InputModel):
    """One non-empty body cell: the column it sits in, its printed text
    (``X``, ``(X)``, ``Predose`` …) and any footnote markers on it."""

    column: str
    text: str = ""
    markers: list[str] = []


class ActivityInput(InputModel):
    """One body row. ``name`` is as printed; ``parent`` is the name of the
    grouping row it sits under, if any."""

    name: str
    parent: str | None = None
    markers: list[str] = []
    bcs: list[str] = []
    cells: list[CellInput] = []

    @model_validator(mode="after")
    def _name_not_blank(self) -> "ActivityInput":
        if not self.name.strip():
            raise ValueError("an activity name may not be blank")
        return self


class FootnoteInput(InputModel):
    """A footnote in the timeline's legend, marker to text, verbatim."""

    marker: str
    text: str


class TimelineClassification(InputModel):
    """How the source table was printed. Emitted as d4k extension
    attributes; the family is not here because it is derived from the type."""

    orientation: str | None = None
    unit: str | None = None
    placement: str | None = None


class ScheduleTimelineInput(InputModel):
    """One timeline — ``AssemblerInput.soa`` is a list of these. Replaced
    ``TimelineInput`` in issue 63; structured in issue 73."""

    type: TimelineType
    # Names the timeline for references across timelines (``copy_of``,
    # U4-37). Unique across the assembly when given.
    id: str | None = None
    title: str | None = None
    description: str | None = None
    # Any type may carry one (#77); with none, a default from the type.
    entry_condition: str | None = None
    # A profile hangs off an activity (R7, ``Activity.timelineId``) or is run
    # from the instances of other timelines' columns (GitHub 111,
    # ``ScheduledActivityInstance.timelineId``) — one or the other.
    attaches_to: str | None = None
    attaches_at: list[InstanceRef] = []
    # Whether the protocol numbers a Day 0 (U4-35). Default: Day 1, no Day 0
    # — ``Day -1`` is the day before ``Day 1``.
    day_zero: bool = False
    classification: TimelineClassification = TimelineClassification()
    # Header field -> the row's printed label ("Days from randomization").
    # Carried for analysis; never read.
    rows: dict[str, str] = {}
    columns: list[ColumnInput] = []
    activities: list[ActivityInput] = []
    footnotes: list[FootnoteInput] = []

    @property
    def family(self) -> str:
        return family_of(self.type)

    @model_validator(mode="after")
    def _check_references(self) -> "ScheduleTimelineInput":
        unknown_rows = sorted(set(self.rows) - set(HEADER_FIELDS))
        if unknown_rows:
            raise ValueError(
                f"rows keys must be header fields {list(HEADER_FIELDS)}; "
                f"unknown: {unknown_rows}"
            )

        column_ids = [c.id for c in self.columns]
        duplicates = sorted({x for x in column_ids if column_ids.count(x) > 1})
        if duplicates:
            raise ValueError(f"column ids must be unique; repeated: {duplicates}")
        known_columns = set(column_ids)
        first_from_start = bool(self.columns) and _from_start(self.columns[0])
        for position, column in enumerate(self.columns):
            source = column.timing.from_ if column.timing is not None else None
            if source is None:
                continue
            if source == TIMELINE_START:
                if TIMELINE_START in known_columns:
                    raise ValueError(
                        f"column {column.id!r}: timing from {TIMELINE_START!r} is "
                        f"ambiguous, a column has the id {TIMELINE_START!r}"
                    )
                if position != 0 and not first_from_start:
                    raise ValueError(
                        f"column {column.id!r}: a later column may be timed from "
                        f"the timeline's start only when the first column is"
                    )
                continue
            if source == column.id:
                raise ValueError(
                    f"column {column.id!r}: a timing cannot be from its own column"
                )
            if source not in known_columns:
                raise ValueError(
                    f"column {column.id!r}: timing from {source!r}, which is not a column here"
                )

        names = [a.name for a in self.activities]
        for activity in self.activities:
            if activity.parent is not None and activity.parent not in names:
                raise ValueError(
                    f"activity {activity.name!r} names parent "
                    f"{activity.parent!r}, which is not an activity here"
                )
            seen: set[str] = set()
            for cell in activity.cells:
                if cell.column not in known_columns:
                    raise ValueError(
                        f"activity {activity.name!r} has a cell in column "
                        f"{cell.column!r}, which is not a column here"
                    )
                if cell.column in seen:
                    raise ValueError(
                        f"activity {activity.name!r} has two cells in "
                        f"column {cell.column!r}"
                    )
                seen.add(cell.column)

        markers = [f.marker for f in self.footnotes]
        repeated = sorted({x for x in markers if markers.count(x) > 1})
        if repeated:
            raise ValueError(f"footnote markers must be unique; repeated: {repeated}")

        # The activity a profile attaches to usually sits on ANOTHER timeline
        # (the main one), so only the type can be checked here.
        if self.attaches_to is not None and self.type != "profile":
            raise ValueError(
                f"attaches_to is for profile timelines; this one is {self.type!r}"
            )
        if self.attaches_at and self.type != "profile":
            raise ValueError(
                f"attaches_at is for profile timelines; this one is {self.type!r}"
            )
        if self.attaches_at and self.attaches_to is not None:
            raise ValueError("a profile gives attaches_to or attaches_at, not both")
        refs = [(r.timeline, r.column) for r in self.attaches_at]
        repeated = sorted({r for r in refs if refs.count(r) > 1})
        if repeated:
            raise ValueError(
                "attaches_at names an instance more than once: "
                + ", ".join(f"timeline {t!r} column {c!r}" for t, c in repeated)
            )
        return self


def check_copies(timelines: list[ScheduleTimelineInput]) -> None:
    """References across timelines (issue 75, U4-37). Raises ``ValueError``.

    - A timeline ``id`` is unique across the assembly and may not be blank.
    - ``copy_of`` names the id of an EARLIER timeline — the original's
      ``Encounter`` exists when the copy is built — and a column in it.
    - The original is not itself a copy, and not a gate (a gate has no
      ``Encounter``).
    """
    position: dict[str, int] = {}
    for index, timeline in enumerate(timelines):
        if timeline.id is None:
            continue
        if not timeline.id.strip():
            raise ValueError(f"timeline {index + 1}: an id may not be blank")
        if timeline.id in position:
            raise ValueError(f"timeline ids must be unique; repeated: {timeline.id!r}")
        position[timeline.id] = index
    for index, timeline in enumerate(timelines):
        for column in timeline.columns:
            ref = column.copy_of
            if ref is None:
                continue
            where = f"timeline {index + 1}, column {column.id!r}"
            if ref.timeline not in position:
                raise ValueError(
                    f"{where}: copy_of names timeline {ref.timeline!r}, which is "
                    f"not a timeline id"
                )
            if position[ref.timeline] >= index:
                raise ValueError(
                    f"{where}: copy_of names timeline {ref.timeline!r}, which is "
                    f"not earlier in the input"
                )
            source = timelines[position[ref.timeline]]
            original = next((c for c in source.columns if c.id == ref.column), None)
            if original is None:
                raise ValueError(
                    f"{where}: copy_of names column {ref.column!r}, which is not "
                    f"a column of timeline {ref.timeline!r}"
                )
            if original.copy_of is not None:
                raise ValueError(
                    f"{where}: copy_of names {ref.timeline!r} column "
                    f"{ref.column!r}, which is itself a copy; name its original"
                )
            if original.delay is not None:
                raise ValueError(
                    f"{where}: copy_of names {ref.timeline!r} column "
                    f"{ref.column!r}, which is a gate, not a visit"
                )


def check_attachments(timelines: list[ScheduleTimelineInput]) -> None:
    """The instances a profile is run from (GitHub 111). Raises
    ``ValueError``. Each ``attaches_at`` entry names a timeline id in the
    assembly — not the profile itself — and a column of that timeline. Run
    after ``check_copies``, which checks the ids are unique."""
    by_id = {tl.id: tl for tl in timelines if tl.id is not None}
    for index, timeline in enumerate(timelines):
        for ref in timeline.attaches_at:
            where = f"timeline {index + 1}"
            target = by_id.get(ref.timeline)
            if target is None:
                raise ValueError(
                    f"{where}: attaches_at names timeline {ref.timeline!r}, which "
                    f"is not a timeline id"
                )
            if target is timeline:
                raise ValueError(
                    f"{where}: attaches_at names its own timeline {ref.timeline!r}"
                )
            if not any(c.id == ref.column for c in target.columns):
                raise ValueError(
                    f"{where}: attaches_at names column {ref.column!r}, which is "
                    f"not a column of timeline {ref.timeline!r}"
                )
