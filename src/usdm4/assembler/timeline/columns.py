"""Parse — issue 63, part 63.4; structured input, issue 73 (U4-35).

Turns one ``ScheduleTimelineInput`` into a ``ParsedTimeline``: one ``Column``
record per column. Pure: no builder, no USDM objects.

Every header value arrives structured (U4-35); parse copies it across. Printed
text is never read: it is kept only as the value's label, and when the caller
sent none the label is rendered from the structure. A value sent as text only
(the caller could not structure it) is carried as its label and not read —
a warning naming the timeline, column and field. A redacted value
(``redacted: true``) is recorded in ``Column.redacted`` and its text kept as
the label (issue 64). Footnote markers are carried per value
(``Column.markers``); the timeline's header row labels are carried as
``ParsedTimeline.rows`` and never read.

Issue 84. A column's ``repeat`` is read into ``Column.repeat``. A repeat of
explicit visits (both ends printed, ``2-17``) is expanded here, before the
plan: one column per visit number, named by it, each with the column's
activities. With a period each is timed at the column's start plus that many
periods; without one each keeps the column's timing, and its range as the
window, with a warning — nothing is invented between printed bounds. An open
repeat stays one column; the plan adds its loop.
"""

from dataclasses import dataclass, field, replace

from simple_error_log.error_location import KlassMethodLocation
from simple_error_log.errors import Errors

from usdm4.assembler.schema.schedule_timeline_schema import (
    VALUE_FIELDS,
    ActivityInput,
    ColumnInput,
    CycleValue,
    DelayValue,
    FootnoteInput,
    HeaderNote,
    LabelValue,
    QuantityValue,
    RepeatValue,
    ScheduleTimelineInput,
    TimelineClassification,
    TimingValue,
    WindowValue,
)
from usdm4.assembler.timeline.values import (
    CycleLength,
    CycleNumber,
    CycleRange,
    Delay,
    Repeat,
    TimeRange,
    TimingPoint,
    Window,
    convert,
    render_cycle,
    render_cycle_length,
    render_delay,
    render_time_range,
    render_timing,
    render_window,
    singular,
)

MODULE = "usdm4.assembler.timeline.columns"


@dataclass
class Column:
    """One column, parsed."""

    index: int
    id: str
    # (timeline id, column id) of the column this one repeats (issue 75).
    copy_of: tuple[str, str] | None = None
    epoch_label: str | None = None
    visit_label: str | None = None
    timing_label: str | None = None
    timing: TimingPoint | None = None
    # Issue 91: a delay from another column (``timing_from``, its id), not a
    # point on the study clock; ``timing`` stays None.
    timing_delay: TimingPoint | None = None
    timing_from: str | None = None
    # A scheduled time that is a range; ``timing`` is then its start.
    time_range: TimeRange | None = None
    window_label: str | None = None
    window: Window | None = None
    # Where ``window`` came from: ``"window"`` (the window field) or, set by
    # the plan, ``"range"`` (a time range's span, U4-4).
    window_from: str | None = None
    cycle_label: str | None = None
    cycle_length_label: str | None = None
    cycle: CycleNumber | CycleRange | None = None
    cycle_length: CycleLength | None = None
    # The day within the cycle, kept when the plan replaces ``timing`` with
    # the timing from the start of the timeline (issue 66).
    cycle_day: TimingPoint | None = None
    delay_label: str | None = None
    delay: Delay | None = None
    # A visit that repeats (issue 84); an explicit one is expanded by parse.
    repeat: Repeat | None = None
    repeat_label: str | None = None
    notes: list[HeaderNote] = field(default_factory=list)
    # Value field name, or "repeat" -> footnote markers printed on that value.
    markers: dict[str, list[str]] = field(default_factory=dict)
    # Value field names whose value the sponsor redacted.
    redacted: set[str] = field(default_factory=set)

    @property
    def all_markers(self) -> list[str]:
        """Every marker on this column's header, each once: those on its values,
        in field order, on its repeat and on its notes (issue 94)."""
        values = [m for markers in self.markers.values() for m in markers]
        notes = [m for note in self.notes for m in note.markers]
        return list(dict.fromkeys(values + notes))

    def is_redacted(self, name: str) -> bool:
        return name in self.redacted


@dataclass
class ParsedTimeline:
    """One timeline, parsed. Activities and footnotes are carried as
    they were sent."""

    type: str
    family: str
    title: str | None
    description: str | None
    classification: TimelineClassification
    columns: list[Column]
    activities: list[ActivityInput]
    footnotes: list[FootnoteInput]
    rows: dict[str, str] = field(default_factory=dict)
    # Printed text; the schema accepts it for conditional timelines only (R6).
    entry_condition: str | None = None
    # The name of the activity a profile hangs off; the schema accepts it for
    # profile timelines only (R7). Resolved once every timeline is built.
    attaches_to: str | None = None
    # (timeline id, column id) of each instance a profile is run from
    # (GitHub 111). Resolved once every timeline is built.
    attaches_at: list[tuple[str, str]] = field(default_factory=list)
    # Whether the protocol numbers a Day 0 (U4-35); default Day 1.
    day_zero: bool = False
    # The caller's id, for references across timelines (issue 75, U4-37).
    id: str | None = None

    @property
    def column_index(self) -> dict[str, int]:
        return {column.id: column.index for column in self.columns}


# Every value a column can carry, and a repeat.
HeaderValue = (
    LabelValue
    | TimingValue
    | WindowValue
    | CycleValue
    | QuantityValue
    | DelayValue
    | RepeatValue
)


def _text(value: HeaderValue) -> str:
    return value.text.strip()


class _Reader:
    """Reads one column's values, raising the warnings."""

    def __init__(self, column_id: str, errors: Errors | None, t: int | None):
        self._errors = errors
        self._where = (
            f"Timeline {t}, column '{column_id}'" if t else f"Column '{column_id}'"
        )

    def warn(self, name: str, message: str) -> None:
        if self._errors is not None:
            self._errors.warning(
                f"{self._where}, {name}: {message}",
                KlassMethodLocation(MODULE, "parse_column"),
            )

    def text_only(self, name: str, value: HeaderValue) -> None:
        self.warn(name, f"sent as text only ({_text(value)!r}); not read")


def _read_timing(column: Column, value: TimingValue, reader: _Reader) -> None:
    if not value.structured:
        # Text only: no readable timing; the plan gives it a zero timing (U4-3).
        column.timing_label = _text(value)
        return
    unit = singular(value.unit)
    if value.is_range:
        column.time_range = TimeRange(unit, value.start, value.end)
        column.timing = TimingPoint(unit, value.start)
        rendered = render_time_range(column.time_range)
    elif value.from_:
        # Issue 91: measured from another column, not from the anchor.
        column.timing_delay = TimingPoint(unit, value.value)
        column.timing_from = value.from_
        rendered = f"{render_timing(column.timing_delay)} after {column.timing_from}"
    else:
        column.timing = TimingPoint(unit, value.value)
        rendered = render_timing(column.timing)
    column.timing_label = _text(value) or rendered


def _read_window(column: Column, value: WindowValue, reader: _Reader) -> None:
    if value.structured:
        column.window = Window(value.before, value.after, singular(value.unit))
        column.window_from = "window"
        column.window_label = _text(value) or render_window(column.window)
    else:
        column.window_label = _text(value)
        reader.text_only("window", value)


def _read_cycle(column: Column, value: CycleValue, reader: _Reader) -> None:
    if value.structured:
        column.cycle = (
            CycleRange(value.first, value.last)
            if value.is_range
            else CycleNumber(value.first)
        )
        column.cycle_label = _text(value) or render_cycle(column.cycle)
    else:
        column.cycle_label = _text(value)
        reader.text_only("cycle", value)


def _read_cycle_length(column: Column, value: QuantityValue, reader: _Reader) -> None:
    if value.structured:
        column.cycle_length = CycleLength(value.value, singular(value.unit))
        column.cycle_length_label = _text(value) or render_cycle_length(
            column.cycle_length
        )
    else:
        column.cycle_length_label = _text(value)
        reader.text_only("cycle_length", value)


def _read_delay(column: Column, value: DelayValue, reader: _Reader) -> None:
    if value.structured:
        column.delay = Delay(value.min, value.max, singular(value.unit))
        column.delay_label = _text(value) or render_delay(column.delay)
    else:
        column.delay_label = _text(value)
        reader.text_only("delay", value)


_READERS = {
    "timing": _read_timing,
    "window": _read_window,
    "cycle": _read_cycle,
    "cycle_length": _read_cycle_length,
    "delay": _read_delay,
}


def parse_column(
    index: int,
    data: ColumnInput,
    errors: Errors | None = None,
    t: int | None = None,
) -> Column:
    """Copy one column's structured values across. Problems are warnings on
    ``errors``; nothing here stops the timeline (U4-17)."""
    column = Column(index=index, id=data.id)
    reader = _Reader(data.id, errors, t)

    for name in VALUE_FIELDS:
        value = getattr(data, name)
        if value is None:
            continue
        if value.markers:
            column.markers[name] = list(value.markers)
        if value.redacted:
            column.redacted.add(name)
            setattr(column, f"{name}_label", _text(value))
            continue
        if name in ("epoch", "visit"):
            setattr(column, f"{name}_label", _text(value))
            continue
        _READERS[name](column, value, reader)

    if data.repeat is not None:
        _read_repeat(column, data.repeat, reader)
    column.notes = list(data.notes)
    if data.copy_of is not None:
        column.copy_of = (data.copy_of.timeline, data.copy_of.column)
    return column


def _read_repeat(column: Column, value: RepeatValue, reader: _Reader) -> None:
    """Issue 84: a repeat's visit numbers, period and printed bound. A repeat
    sent as text only, or redacted, is carried as its label and not read."""
    column.repeat_label = _text(value) or None
    visits, period, end = value.visits, value.period, value.end
    markers = [m for part in (value, period, end) if part for m in part.markers]
    if markers:
        column.markers["repeat"] = markers
    if value.redacted or (visits is None and period is None):
        reader.text_only("repeat", value)
        return
    length = None
    if period is not None and period.structured:
        length = CycleLength(period.value, singular(period.unit))
    column.repeat = Repeat(
        first=visits.first if visits else None,
        last=visits.last if visits else None,
        period=length,
        end=(_text(end) or None) if end else None,
    )


def _expand_repeats(
    columns: list[Column],
    activities: list[ActivityInput],
    errors: Errors | None,
    t: int | None,
) -> tuple[list[Column], list[ActivityInput]]:
    """Issue 84: each repeat of explicit visits becomes one column per visit
    number, its cells copied to each. Columns are renumbered in order."""
    if not any(c.repeat is not None and c.repeat.explicit for c in columns):
        return columns, activities
    where = f"Timeline {t}" if t else "Timeline"
    out: list[Column] = []
    copies: dict[str, list[str]] = {}
    for column in columns:
        repeat = column.repeat
        if repeat is None or not repeat.explicit:
            out.append(column)
            continue
        expanded = _expand(column, repeat, errors, where)
        copies[column.id] = [c.id for c in expanded]
        out.extend(expanded)
    for index, column in enumerate(out):
        column.index = index
    rows = []
    for row in activities:
        cells = [
            cell.model_copy(update={"column": new_id})
            for cell in row.cells
            for new_id in copies.get(cell.column, [cell.column])
        ]
        rows.append(row.model_copy(update={"cells": cells}))
    return out, rows


def _expand(
    column: Column, repeat: Repeat, errors: Errors | None, where: str
) -> list[Column]:
    """One column per visit number in ``repeat``."""
    numbers = range(repeat.first, repeat.last + 1)
    step = None
    if repeat.period is not None and column.timing is not None:
        step = convert(repeat.period.n, repeat.period.unit, column.timing.unit)
    if step is None and errors is not None:
        reason = (
            "no period is given"
            if repeat.period is None or column.timing is None
            else f"its period ({render_cycle_length(repeat.period)}) does not "
            f"convert exactly to {column.timing.unit}s"
        )
        errors.warning(
            f"{where}, column '{column.id}': repeat of visits {repeat.first}-"
            f"{repeat.last}: {reason}; every visit takes the column's timing",
            KlassMethodLocation(MODULE, "parse_timeline"),
        )
    result = []
    for k, number in enumerate(numbers):
        visit = replace(
            column,
            id=f"{column.id}.{number}",
            visit_label=str(number),
            repeat=None,
            markers={name: list(m) for name, m in column.markers.items()},
            redacted=set(column.redacted),
            notes=list(column.notes),
        )
        if step is not None:
            visit.timing = TimingPoint(
                column.timing.unit, column.timing.value + k * step
            )
            visit.time_range = None
            visit.timing_label = render_timing(visit.timing)
        result.append(visit)
    return result


def parse_timeline(
    data: ScheduleTimelineInput, errors: Errors | None = None, t: int | None = None
) -> ParsedTimeline:
    """Read one timeline. Never raises for a bad value: problems are
    warnings on ``errors`` (U4-17). Explicit repeats are expanded (issue 84)."""
    columns, activities = _expand_repeats(
        [parse_column(i, c, errors, t) for i, c in enumerate(data.columns)],
        data.activities,
        errors,
        t,
    )
    return ParsedTimeline(
        type=data.type,
        family=data.family,
        id=data.id,
        title=data.title,
        description=data.description,
        classification=data.classification,
        columns=columns,
        activities=activities,
        footnotes=data.footnotes,
        rows=data.rows,
        entry_condition=data.entry_condition,
        attaches_to=data.attaches_to,
        attaches_at=[(r.timeline, r.column) for r in data.attaches_at],
        day_zero=data.day_zero,
    )
