"""The timeline assembler, end to end — issue 63, part 63.6.

Rewritten against the new input (``ScheduleTimelineInput``) and the parse →
plan → build structure. The behaviour pinned here is the behaviour the old
tests pinned, reached through ``execute`` instead of private methods; naming,
parsing and planning have their own tests in ``tests/usdm4/assembler/timeline``.
Today's defects that later rules fix are pinned as they are, and say so.
Issue 65 (R4, timing without cycles) fixed the timing ones.
"""

from typing import ClassVar

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.assembler.timeline.helpers import (
    activity,
    column,
    simple,
    timeline,
    value,
)
from tests.usdm4.helpers.create_fails import create_fails
from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.api.activity import Activity
from usdm4.api.biomedical_concept_surrogate import BiomedicalConceptSurrogate
from usdm4.api.encounter import Encounter
from usdm4.api.extensions_d4k import (
    TLF_EXT_URL,
    TLO_EXT_URL,
    TLP_EXT_URL,
    TLT_EXT_URL,
    TLU_EXT_URL,
)
from usdm4.api.schedule_timeline_exit import ScheduleTimelineExit
from usdm4.api.scheduled_instance import ScheduledActivityInstance
from usdm4.api.study_epoch import StudyEpoch
from usdm4.assembler import timeline_assembler as timeline_assembler_module
from usdm4.assembler.schema.schedule_timeline_schema import FAMILY
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.builder.builder import Builder
from usdm4.expander.timepoint import Timepoint


@pytest.fixture(scope="module")
def builder():
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def errors():
    return Errors()


@pytest.fixture
def assembler(builder, errors):
    builder.clear()
    return TimelineAssembler(builder, errors)


def messages(errors: Errors) -> list[str]:
    return [item["message"] for item in errors.to_dict(0)]


def links(items) -> list[tuple]:
    """(previousId, nextId) per item, as ids."""
    return [(i.previousId, i.nextId) for i in items]


def chained(items) -> list[tuple]:
    """The links a single chain over ``items`` in list order has (issue 82)."""
    ids = [i.id for i in items]
    return [
        (ids[n - 1] if n else None, ids[n + 1] if n + 1 < len(ids) else None)
        for n in range(len(ids))
    ]


def timing_types(tl) -> list[str]:
    return [t.type.decode.replace(" Timing Type", "") for t in tl.timings]


# ----------------------------------------------------------------------
# State and dispatch


class TestState:
    def test_starts_empty(self, assembler):
        assert assembler.timelines == []
        assert assembler.epochs == []
        assert assembler.encounters == []
        assert assembler.activities == []
        assert assembler.conditions == []
        assert assembler.biomedical_concepts == []
        assert assembler.biomedical_concept_surrogates == []

    def test_clear_resets_everything(self, assembler):
        assembler.execute([simple()])
        assert assembler.timelines
        assembler.clear()
        assert assembler.timelines == []
        assert assembler.epochs == []
        assert assembler.encounters == []
        assert assembler.activities == []
        assert assembler.conditions == []


class TestDispatch:
    def test_nothing_in_nothing_out(self, assembler):
        assembler.execute([])
        assert assembler.timelines == []

    def test_an_outer_failure_is_caught_and_reported(
        self, assembler, errors, monkeypatch
    ):
        def boom(*args, **kwargs):
            raise RuntimeError("double link failed")

        monkeypatch.setattr(assembler._builder, "double_link", boom)
        assembler.execute([simple()])
        assert any("creation of timelines" in m for m in messages(errors))

    def test_a_timeline_that_fails_to_build_adds_nothing(
        self, assembler, errors, monkeypatch
    ):
        class Boom:
            def __init__(self, *args, **kwargs):
                pass

            def build(self):
                raise RuntimeError("build failed")

        monkeypatch.setattr(timeline_assembler_module, "TimelineBuild", Boom)
        assembler.execute([simple()])
        assert assembler.timelines == []
        assert assembler.epochs == []
        assert any("creation of timeline 1" in m for m in messages(errors))

    def test_no_timeline_without_its_exit(self, assembler, builder, errors):
        with create_fails(builder, ScheduleTimelineExit, raises=False):
            assembler.execute([simple()])
        assert assembler.timelines == []
        assert any("creation of timeline 1" in m for m in messages(errors))

    def test_no_timeline_without_all_its_instances(self, assembler, builder, errors):
        """They are a chain. The next timeline is built, with its own encounter
        for the column it copies from the one that was not."""
        first = timeline(
            [column("c1", timing="Day 1"), column("c2", timing="Day 8")],
            [activity("Vitals", ["c1"])],
            id="first",
        )
        copy = {"timeline": "first", "column": "c1"}
        second = timeline([column("c1", copy_of=copy)], [activity("Vitals", ["c1"])])
        with create_fails(builder, ScheduledActivityInstance, "D8", raises=False):
            assembler.execute([first, second])
        assert [t.name for t in assembler.timelines] == ["TIMELINE-2"]
        assert len(assembler.encounters) == 1
        (instance,) = assembler.timelines[0].instances
        assert instance.encounterId == assembler.encounters[0].id
        assert any("creation of timeline 1" in m for m in messages(errors))

    def test_an_epoch_or_encounter_not_built_is_left_out(self, assembler, builder):
        with (
            create_fails(builder, StudyEpoch, raises=False),
            create_fails(builder, Encounter, raises=False),
        ):
            assembler.execute([simple()])
        (tl,) = assembler.timelines
        assert assembler.epochs == assembler.encounters == []
        assert [(i.epochId, i.encounterId) for i in tl.instances] == [(None, None)] * 2

    def test_an_activity_not_built_is_left_out(self, assembler, builder):
        tl = timeline(
            [column("c1")],
            [
                activity("Bad", ["c1"], markers=["a"]),
                activity("Child", ["c1"], parent="Bad"),
            ],
        )
        with create_fails(builder, Activity, "BAD", raises=False):
            assembler.execute([tl])
        (child,) = assembler.activities
        assert child.label == "Child"
        assert assembler.timelines[0].instances[0].activityIds == [child.id]


# ----------------------------------------------------------------------
# Timelines


class TestTimelines:
    def test_minimal_timeline(self, assembler):
        assembler.execute([simple()])
        (tl,) = assembler.timelines
        assert tl.mainTimeline is True
        assert tl.name == "TIMELINE-1"
        assert tl.label == "Main timeline"
        assert tl.description == "The main timeline"
        assert len(tl.instances) == 2
        assert tl.entryId == tl.instances[0].id
        assert len(assembler.epochs) == 2
        assert len(assembler.encounters) == 2
        assert [a.label for a in assembler.activities] == ["Consent", "Blood Draw"]

    def test_the_chain_runs_column_to_column_and_ends_at_the_exit(self, assembler):
        assembler.execute([simple()])
        (tl,) = assembler.timelines
        first, last = tl.instances
        assert first.defaultConditionId == last.id
        assert first.timelineExitId is None
        assert last.defaultConditionId is None
        assert last.timelineExitId == tl.exits[0].id

    def test_several_timelines_exactly_one_main(self, assembler):
        assembler.execute([simple(), simple("profile"), simple("unclassified")])
        assert [t.name for t in assembler.timelines] == [
            "TIMELINE-1",
            "TIMELINE-2",
            "TIMELINE-3",
        ]
        assert [t.mainTimeline for t in assembler.timelines] == [True, False, False]

    def test_main_chosen_by_type_regardless_of_order(self, assembler):
        assembler.execute([simple("profile"), simple("main")])
        assert [t.mainTimeline for t in assembler.timelines] == [False, True]

    def test_no_main_type_falls_back_to_the_first(self, assembler):
        assembler.execute([simple("arm"), simple("cohort")])
        assert [t.mainTimeline for t in assembler.timelines] == [True, False]

    def test_labels_and_descriptions(self, assembler):
        assembler.execute(
            [
                simple(description="The whole schedule"),
                simple("profile", title="PK sampling"),
            ]
        )
        main, sub = assembler.timelines
        assert (main.label, main.description) == ("Main timeline", "The whole schedule")
        assert (sub.label, sub.description) == ("PK sampling", "Subsidiary timeline 2")

    def test_default_subsidiary_label(self, assembler):
        assembler.execute([simple(), simple("unclassified")])
        assert assembler.timelines[1].label == "Timeline 2"


class TestEntryConditions:
    """#77: a timeline of any type is entered on its printed entry condition,
    else on the default for its type. The default is warned, except for
    ``main``."""

    DEFAULTS: ClassVar[list] = [
        ("main", "Subject identified"),
        ("extension_study", "Entered extension study"),
        ("continued_access", "Eligible for continued access"),
        ("follow_up", "Completed or discontinued treatment"),
        ("arm", "Assigned to arm"),
        ("cohort", "Assigned to cohort"),
        ("unscheduled", "Unscheduled visit"),
        ("early_termination", "Early termination"),
        ("adverse_event", "Adverse event"),
        ("profile", "Activity performed"),
        ("unclassified", "Entry condition not stated"),
    ]

    def test_every_type_has_a_default(self):
        from usdm4.assembler.timeline.build import TimelineBuild

        assert set(TimelineBuild.ENTRY_CONDITIONS) == set(FAMILY)
        assert {t for t, _ in self.DEFAULTS} == set(FAMILY)

    @pytest.mark.parametrize("type", [t for t, _ in DEFAULTS])
    def test_printed_entry_condition_is_used(self, assembler, errors, type):
        text = "Participant discontinues study treatment"
        assembler.execute([simple(), simple(type, entry_condition=text)])
        assert assembler.timelines[1].entryCondition == text
        assert not any("no entry condition" in m for m in messages(errors))

    def test_printed_entry_condition_is_trimmed(self, assembler):
        assembler.execute(
            [simple(), simple("unscheduled", entry_condition="  If needed \n")]
        )
        assert assembler.timelines[1].entryCondition == "If needed"

    @pytest.mark.parametrize("type, default", [d for d in DEFAULTS if d[0] != "main"])
    def test_no_entry_condition_takes_the_type_default_and_warns(
        self, assembler, errors, type, default
    ):
        assembler.execute([simple(), simple(type)])
        assert assembler.timelines[1].entryCondition == default
        assert (
            f"Timeline 2 ({type}) has no entry condition; '{default}' used"
            in messages(errors)
        )

    def test_main_takes_its_default_without_a_warning(self, assembler, errors):
        assembler.execute([simple()])
        assert assembler.timelines[0].entryCondition == "Subject identified"
        assert not any("no entry condition" in m for m in messages(errors))

    def test_blank_entry_condition_is_no_entry_condition(self, assembler, errors):
        assembler.execute([simple(), simple("early_termination", entry_condition=" ")])
        assert assembler.timelines[1].entryCondition == "Early termination"
        assert any("no entry condition" in m for m in messages(errors))


class TestFollowUp:
    """#77: a follow-up schedule printed as its own table is a planned,
    top-level timeline on its own clock."""

    def test_builds_a_top_level_timeline_without_tlf(self, assembler):
        assembler.execute([simple(), simple("follow_up")])
        main, follow_up = assembler.timelines
        assert (main.mainTimeline, follow_up.mainTimeline) == (True, False)
        assert follow_up.entryCondition == "Completed or discontinued treatment"
        assert follow_up.get_extension(TLF_EXT_URL) is None
        assert follow_up.get_extension(TLT_EXT_URL).valueString == "follow_up"

    def test_main_stays_main_when_follow_up_comes_first(self, assembler):
        assembler.execute([simple("follow_up"), simple()])
        follow_up, main = assembler.timelines
        assert (follow_up.mainTimeline, main.mainTimeline) == (False, True)


class TestConditionalTimelines:
    """R6 (#70): a conditional timeline is a sibling timeline, not main."""

    def test_conditional_timeline_is_a_sibling_not_main(self, assembler):
        assembler.execute([simple(), simple("early_termination")])
        main, et = assembler.timelines
        assert (main.mainTimeline, et.mainTimeline) == (True, False)
        assert et.entryId == et.instances[0].id
        assert et.exits and et.instances[-1].timelineExitId == et.exits[0].id


class TestCopiedColumns:
    """Issue 75 (U4-5, U4-30, U4-37): a column printed in two timelines is one
    visit — one ``Encounter`` shared, an instance per timeline."""

    @staticmethod
    def _main(id="main"):
        return timeline(
            [
                column("c1", "Treatment", "V1", "Day 1"),
                column("c2", "Treatment", "ED", "Day 8"),
            ],
            [activity("Consent", ["c1"]), activity("Vitals", ["c2"])],
            id=id,
        )

    @staticmethod
    def _et(visit="ED", copy_of=("main", "c2"), id="et"):
        original = copy_of and {"timeline": copy_of[0], "column": copy_of[1]}
        return timeline(
            [column("c1", None, visit, "Day 1", copy_of=original)],
            [activity("Vitals", ["c1"]), activity("Exit Interview", ["c1"])],
            type="early_termination",
            id=id,
        )

    @staticmethod
    def _copy_messages(errors):
        return [m for m in messages(errors) if "copy" in m]

    def test_one_encounter_shared(self, assembler, errors):
        assembler.execute([self._main(), self._et()])
        assert [(e.name, e.label) for e in assembler.encounters] == [
            ("T1-E1", "V1"),
            ("T1-E2", "ED"),
        ]
        ed_main = assembler.timelines[0].instances[1]
        ed_et = assembler.timelines[1].instances[0]
        assert ed_main.encounterId == ed_et.encounterId == assembler.encounters[1].id
        assert self._copy_messages(errors) == []

    def test_each_timeline_keeps_its_own_instance_and_activities(self, assembler):
        assembler.execute([self._main(), self._et()])
        ed_main = assembler.timelines[0].instances[1]
        ed_et = assembler.timelines[1].instances[0]
        assert ed_main.id != ed_et.id
        names = {a.id: a.label for a in assembler.activities}
        assert [names[i] for i in ed_main.activityIds] == ["Vitals"]
        assert sorted(names[i] for i in ed_et.activityIds) == [
            "Exit Interview",
            "Vitals",
        ]

    def test_a_copy_has_no_epoch_when_none_is_sent(self, assembler):
        assembler.execute([self._main(), self._et()])
        assert [e.label for e in assembler.epochs] == ["Treatment"]

    def test_different_visit_text_keeps_the_original_label_and_warns(
        self, assembler, errors
    ):
        assembler.execute([self._main(), self._et(visit="Early Discontinuation")])
        assert [e.label for e in assembler.encounters] == ["V1", "ED"]
        assert self._copy_messages(errors) == [
            (
                "Timeline 2, column 'c1': copy prints visit 'Early Discontinuation', "
                "the original 'ED'; the original's label kept"
            )
        ]

    def test_no_visit_text_takes_the_original_silently(self, assembler, errors):
        assembler.execute([self._main(), self._et(visit=None)])
        assert len(assembler.encounters) == 2
        assert self._copy_messages(errors) == []

    def test_same_text_with_spaces_is_not_warned(self, assembler, errors):
        assembler.execute([self._main(), self._et(visit=" ED ")])
        assert self._copy_messages(errors) == []

    def test_original_not_built_gives_its_own_encounter_and_warns(
        self, assembler, errors
    ):
        """Reached only when the cross-timeline check was not run (the
        assembler called directly) or the original's timeline failed."""
        assembler.execute([self._main(), self._et(copy_of=("nope", "c2"))])
        assert [e.name for e in assembler.encounters] == ["T1-E1", "T1-E2", "T2-E1"]
        assert self._copy_messages(errors) == [
            (
                "Timeline 2, column 'c1': copy of timeline 'nope' column 'c2', which "
                "was not built; given its own encounter"
            )
        ]

    def test_a_timeline_with_no_id_registers_nothing(self, assembler, errors):
        assembler.execute([self._main(id=None), self._et()])
        assert len(assembler.encounters) == 3
        assert any("which was not built" in m for m in messages(errors))

    def test_a_shared_encounter_is_chained_once(self, assembler):
        """Issue 82: the copy is not listed again, so it is not a second link
        in the chain."""
        assembler.execute([self._main(), self._et()])
        assert links(assembler.encounters) == chained(assembler.encounters)
        assert links(assembler.encounters) == [
            (None, assembler.encounters[1].id),
            (assembler.encounters[0].id, None),
        ]

    def test_uncopied_columns_are_unchanged(self, assembler):
        """Without copy_of, a column in two timelines is two Encounters —
        column ids are scoped to one timeline (U4-5)."""
        assembler.execute([self._main(), self._et(copy_of=None)])
        assert [e.name for e in assembler.encounters] == ["T1-E1", "T1-E2", "T2-E1"]


class TestProfileAttachment:
    """R7 (#71): a profile hangs off the activity its ``attaches_to`` names —
    ``Activity.timelineId`` is the profile (design § 6 R7, U4-31–U4-34)."""

    @staticmethod
    def _profile(attaches_to=None, rows=("PK Sample",)):
        return timeline(
            [column("h1", timing="Hour 0"), column("h2", timing="Hour 1")],
            [activity(name, ["h1", "h2"]) for name in rows],
            type="profile",
            attaches_to=attaches_to,
        )

    @staticmethod
    def _activity(assembler, label):
        return next(a for a in assembler.activities if a.label == label)

    @staticmethod
    def _attach_messages(errors):
        return [m for m in messages(errors) if m.startswith("Profile timeline")]

    def test_attached(self, assembler, errors):
        assembler.execute([simple(), self._profile("Blood Draw")])
        blood = self._activity(assembler, "Blood Draw")
        assert blood.timelineId == assembler.timelines[1].id
        assert self._attach_messages(errors) == []

    def test_only_the_named_activity_is_attached(self, assembler):
        assembler.execute([simple(), self._profile("Blood Draw")])
        others = [a for a in assembler.activities if a.label != "Blood Draw"]
        assert [a.timelineId for a in others] == [None, None]

    def test_name_is_matched_on_identity(self, assembler):
        assembler.execute([simple(), self._profile("  blood DRAW ")])
        blood = self._activity(assembler, "Blood Draw")
        assert blood.timelineId == assembler.timelines[1].id

    def test_profile_before_main_in_input_order(self, assembler, errors):
        assembler.execute([self._profile("Blood Draw"), simple()])
        profile, main = assembler.timelines
        assert main.mainTimeline and not profile.mainTimeline
        assert self._activity(assembler, "Blood Draw").timelineId == profile.id
        assert self._attach_messages(errors) == []

    def test_a_group_named_as_its_child_attaches_the_child(self, assembler, errors):
        # Issue 88: the profile belongs to the scheduled row, not the group.
        main = timeline(
            [column("c1")],
            [activity("PK"), activity("PK", ["c1"], parent="PK")],
        )
        assembler.execute([main, self._profile("PK")])
        group, child = assembler.activities[0], assembler.activities[1]
        assert child.timelineId == assembler.timelines[1].id
        assert group.timelineId is None
        assert self._attach_messages(errors) == []

    def test_no_attaches_to_is_built_unattached_and_warned(self, assembler, errors):
        assembler.execute([simple(), self._profile()])
        assert len(assembler.timelines) == 2
        assert all(a.timelineId is None for a in assembler.activities)
        assert self._attach_messages(errors) == [
            "Profile timeline 2 has no attaches_to or attaches_at; built unattached"
        ]

    def test_blank_attaches_to_is_no_attaches_to(self, assembler, errors):
        assembler.execute([simple(), self._profile("  ")])
        assert all(a.timelineId is None for a in assembler.activities)
        assert self._attach_messages(errors) == [
            "Profile timeline 2 has no attaches_to or attaches_at; built unattached"
        ]

    def test_unknown_activity_is_built_unattached_and_warned(self, assembler, errors):
        assembler.execute([simple(), self._profile("Dosing")])
        assert all(a.timelineId is None for a in assembler.activities)
        assert self._attach_messages(errors) == [
            (
                "Profile timeline 2 attaches to 'Dosing', which is not an activity; "
                "built unattached"
            )
        ]

    def test_direct_loop_is_not_attached(self, assembler, errors):
        """U4-31: the profile schedules the activity it hangs off. Sharing
        the activity is fine; attaching would be a loop."""
        profile = self._profile("Blood Draw", rows=("Blood Draw", "PK Sample"))
        assembler.execute([simple(), profile])
        blood = self._activity(assembler, "Blood Draw")
        assert blood.timelineId is None
        # Still shared: scheduled on both timelines.
        main, prof = assembler.timelines
        assert blood.id in main.instances[1].activityIds
        assert blood.id in prof.instances[0].activityIds
        assert self._attach_messages(errors) == [
            (
                "Profile timeline 2 attaches to 'Blood Draw', which the profile itself "
                "reaches; not attached (loop)"
            )
        ]

    def test_loop_through_another_profile_is_not_attached(self, assembler, errors):
        """U4-31, checked over the whole attachment graph: A hangs off Blood
        Draw and schedules PK Sample; B would hang off PK Sample and
        schedules Blood Draw, which calls A, which schedules PK Sample."""
        a = self._profile("Blood Draw", rows=("PK Sample",))
        b = self._profile("PK Sample", rows=("Blood Draw",))
        assembler.execute([simple(), a, b])
        prof_a = assembler.timelines[1]
        assert self._activity(assembler, "Blood Draw").timelineId == prof_a.id
        assert self._activity(assembler, "PK Sample").timelineId is None
        assert self._attach_messages(errors) == [
            (
                "Profile timeline 3 attaches to 'PK Sample', which the profile itself "
                "reaches; not attached (loop)"
            )
        ]

    def test_a_chain_without_a_loop_is_attached(self, assembler, errors):
        """A hangs off Blood Draw and schedules PK Sample; B hangs off PK
        Sample and schedules ECG. Nested, not a loop."""
        a = self._profile("Blood Draw", rows=("PK Sample",))
        b = self._profile("PK Sample", rows=("ECG",))
        assembler.execute([simple(), a, b])
        _, prof_a, prof_b = assembler.timelines
        assert self._activity(assembler, "Blood Draw").timelineId == prof_a.id
        assert self._activity(assembler, "PK Sample").timelineId == prof_b.id
        assert self._attach_messages(errors) == []

    def test_a_timeline_reached_twice_is_not_a_loop(self, assembler, errors):
        """A diamond: the new profile reaches profile Q twice (through PK
        Sample directly, and through Consent → P → PK Sample). Walked once,
        and no loop."""
        q = self._profile("PK Sample", rows=("ECG",))
        p = self._profile("Consent", rows=("PK Sample",))
        r = self._profile("Blood Draw", rows=("Consent", "PK Sample"))
        assembler.execute([simple(), q, p, r])
        _, prof_q, prof_p, prof_r = assembler.timelines
        assert self._activity(assembler, "PK Sample").timelineId == prof_q.id
        assert self._activity(assembler, "Consent").timelineId == prof_p.id
        assert self._activity(assembler, "Blood Draw").timelineId == prof_r.id
        assert self._attach_messages(errors) == []

    def test_parent_activity_is_an_error(self, assembler, errors):
        """U4-32: DDF00160 forbids timelineId on an activity with children."""
        main = timeline(
            [column("c1", "Treatment", "V1", "Day 1")],
            [
                activity("Laboratory"),
                activity("Haematology", ["c1"], parent="Laboratory"),
            ],
        )
        assembler.execute([main, self._profile("Laboratory")])
        assert self._activity(assembler, "Laboratory").timelineId is None
        assert self._attach_messages(errors) == [
            (
                "Profile timeline 2 attaches to 'Laboratory', which has child "
                "activities; not attached (DDF00160)"
            )
        ]

    def test_unscheduled_activity_is_attached_and_warned(self, assembler, errors):
        """U4-33: the activity exists but has no cell on any other timeline."""
        main = timeline(
            [column("c1", "Treatment", "V1", "Day 1")],
            [activity("Consent", ["c1"]), activity("Pharmacokinetics")],
        )
        assembler.execute([main, self._profile("Pharmacokinetics")])
        pk = self._activity(assembler, "Pharmacokinetics")
        assert pk.timelineId == assembler.timelines[1].id
        assert self._attach_messages(errors) == [
            (
                "Profile timeline 2 attaches to 'Pharmacokinetics', which is scheduled "
                "on no other timeline; attached"
            )
        ]

    def test_two_profiles_on_one_activity_first_wins(self, assembler, errors):
        """U4-34: Activity.timelineId holds one timeline; the first profile
        in input order is attached, a later one is an error."""
        pk = self._profile("Blood Draw", rows=("PK Sample",))
        ecg = self._profile("Blood Draw", rows=("ECG",))
        assembler.execute([simple(), pk, ecg])
        prof_pk = assembler.timelines[1]
        assert self._activity(assembler, "Blood Draw").timelineId == prof_pk.id
        assert self._attach_messages(errors) == [
            (
                "Profile timeline 3 attaches to 'Blood Draw', already attached to "
                "profile timeline 2; not attached"
            )
        ]

    def test_a_refused_profile_does_not_block_a_later_one(self, assembler, errors):
        """Only a successful attachment claims the activity for U4-34."""
        looping = self._profile("Blood Draw", rows=("Blood Draw",))
        good = self._profile("Blood Draw", rows=("PK Sample",))
        assembler.execute([simple(), looping, good])
        prof_good = assembler.timelines[2]
        assert self._activity(assembler, "Blood Draw").timelineId == prof_good.id
        assert len(self._attach_messages(errors)) == 1

    @pytest.mark.parametrize("type", ["main", "arm", "early_termination"])
    def test_other_families_attach_nothing(self, assembler, errors, type):
        assembler.execute([simple(), simple(type)])
        assert all(a.timelineId is None for a in assembler.activities)
        assert self._attach_messages(errors) == []


class TestProfileAttachedAtInstances:
    """GitHub 111: a profile run from some of the instances where its activity
    is marked hangs off those instances — ``ScheduledActivityInstance.timelineId``
    — not off the activity (U4-40–U4-42)."""

    @staticmethod
    def _main(*activities):
        return timeline(
            [
                column("c1", "Treatment", "Day 1", "Day 1"),
                column("c2", "Treatment", "Day 2", "Day 2"),
                column("c3", "Treatment", "Day 3", "Day 3"),
                column("c4", "Treatment", "Day 4", "Day 4"),
            ],
            [activity("PK Sample", ["c1", "c2", "c3", "c4"]), *activities],
            id="main",
        )

    @staticmethod
    def _profile(at=(), rows=("PK Sample",), id=None, attaches_to=None):
        return timeline(
            [column("h1", timing="Hour 0"), column("h2", timing="Hour 1")],
            [activity(name, ["h1", "h2"]) for name in rows],
            type="profile",
            attaches_at=[{"timeline": tl, "column": c} for tl, c in at],
            attaches_to=attaches_to,
            id=id,
        )

    @staticmethod
    def _messages(errors):
        return [m for m in messages(errors) if m.startswith("Profile timeline")]

    def test_attached_at_two_of_four_instances(self, assembler, errors):
        assembler.execute(
            [self._main(), self._profile([("main", "c1"), ("main", "c3")])]
        )
        main, profile = assembler.timelines
        assert [i.timelineId for i in main.instances] == [
            profile.id,
            None,
            profile.id,
            None,
        ]
        assert all(a.timelineId is None for a in assembler.activities)
        assert self._messages(errors) == []

    def test_two_profiles_of_one_activity_at_different_instances(
        self, assembler, errors
    ):
        full = self._profile([("main", "c1"), ("main", "c4")])
        sparse = self._profile([("main", "c2")])
        assembler.execute([self._main(), full, sparse])
        main, prof_full, prof_sparse = assembler.timelines
        assert [i.timelineId for i in main.instances] == [
            prof_full.id,
            prof_sparse.id,
            None,
            prof_full.id,
        ]
        assert self._messages(errors) == []

    def test_an_instance_already_attached_first_wins(self, assembler, errors):
        first = self._profile([("main", "c1")])
        second = self._profile([("main", "c1"), ("main", "c2")])
        assembler.execute([self._main(), first, second])
        main, prof_first, prof_second = assembler.timelines
        assert main.instances[0].timelineId == prof_first.id
        assert main.instances[1].timelineId == prof_second.id
        assert self._messages(errors) == [
            (
                "Profile timeline 3 attaches at timeline 'main' column 'c1', already "
                "attached to profile timeline 2; not attached"
            )
        ]

    def test_a_chain_of_instances_is_attached(self, assembler, errors):
        """P is run from main c1 and Q from P's h1: nested, not a loop."""
        p = self._profile([("main", "c1")], rows=("ECG",), id="p")
        q = self._profile([("p", "h1")], rows=("Vitals",), id="q")
        assembler.execute([self._main(), p, q])
        main, prof_p, prof_q = assembler.timelines
        assert main.instances[0].timelineId == prof_p.id
        assert prof_p.instances[0].timelineId == prof_q.id
        assert self._messages(errors) == []

    def test_a_profile_scheduling_an_activity_that_runs_its_host_is_a_loop(
        self, assembler, errors
    ):
        """T hangs off 'ECG' and is the host; U is run from T's h1 and
        schedules ECG, which runs T: running U from T would close T → U → T."""
        host = self._profile(rows=("Vitals",), id="t", attaches_to="ECG")
        main = self._main(activity("ECG", ["c2"]))
        u = self._profile([("t", "h1")], rows=("ECG",), id="u")
        assembler.execute([main, host, u])
        _, prof_t, _prof_u = assembler.timelines
        assert prof_t.instances[0].timelineId is None
        assert self._messages(errors) == [
            (
                "Profile timeline 3 attaches at timeline 't' column 'h1', whose "
                "timeline the profile itself reaches; not attached (loop)"
            )
        ]

    def test_a_timeline_not_built_is_an_error(self, assembler, errors):
        """Reached only when the cross-timeline check was not run (the
        assembler called directly)."""
        assembler.execute([self._main(), self._profile([("nope", "c1")])])
        assert all(i.timelineId is None for i in assembler.timelines[0].instances)
        assert self._messages(errors) == [
            (
                "Profile timeline 2 attaches at timeline 'nope' column 'c1', which "
                "was not built; not attached"
            )
        ]

    def test_an_activity_attachment_follows_instance_links(self, assembler, errors):
        """U4-31 over both kinds of link: X is run from R's h1 and schedules
        ECG; R hanging off ECG would reach ECG again through X."""
        main = self._main(activity("ECG", ["c2"]))
        x = self._profile([("r", "h1")], rows=("ECG",), id="x")
        r = self._profile(rows=("Vitals",), id="r", attaches_to="ECG")
        assembler.execute([main, x, r])
        _, prof_x, prof_r = assembler.timelines
        assert prof_r.instances[0].timelineId == prof_x.id
        ecg = next(a for a in assembler.activities if a.label == "ECG")
        assert ecg.timelineId is None
        assert self._messages(errors) == [
            (
                "Profile timeline 3 attaches to 'ECG', which the profile itself "
                "reaches; not attached (loop)"
            )
        ]


class TestSkippedTimelines:
    def _empty(self, type="unclassified"):
        return timeline([], [activity("Orphan")], type=type)

    def test_a_timeline_with_no_columns_is_not_built(self, assembler, errors):
        assembler.execute([simple(), self._empty()])
        assert [t.name for t in assembler.timelines] == ["TIMELINE-1"]
        assert any(
            "Timeline 2 has no columns" in m and "1 activities" in m
            for m in messages(errors)
        )

    def test_it_leaves_no_orphan_activities(self, assembler):
        assembler.execute([simple(), self._empty()])
        assert "Orphan" not in [a.label for a in assembler.activities]

    def test_ordinals_keep_their_position_so_a_skip_leaves_a_gap(self, assembler):
        assembler.execute([simple(), self._empty(), simple("profile")])
        assert [t.name for t in assembler.timelines] == ["TIMELINE-1", "TIMELINE-3"]

    def test_the_main_flag_moves_to_a_built_timeline(self, assembler):
        assembler.execute([self._empty("main"), simple("unclassified")])
        assert [t.mainTimeline for t in assembler.timelines] == [True]

    def test_nothing_buildable_builds_nothing(self, assembler):
        assembler.execute([self._empty(), self._empty()])
        assert assembler.timelines == []

    def test_a_text_only_timing_does_not_stop_the_timeline(self, assembler, errors):
        """U4-17: always build the timeline if at all possible. Issue 73: a
        timing sent as text only is not read (U4-35), labelled, warned."""
        text_only = timeline([column("c1", timing={"text": "D1"})])
        assembler.execute([text_only, simple("profile")])
        assert [t.name for t in assembler.timelines] == ["TIMELINE-1", "TIMELINE-2"]
        assert assembler.timelines[0].timings[0].valueLabel == "D1"
        assert any(
            m.startswith("Timeline 1, column 'c1': no readable timing")
            for m in messages(errors)
        )


class TestExtensions:
    def _urls(self, tl):
        return {e.url: e.valueString for e in tl.extensionAttributes}

    def test_nothing_classified_only_the_type_emitted(self, assembler):
        assembler.execute([simple()])
        assert self._urls(assembler.timelines[0]) == {TLT_EXT_URL: "main"}

    @pytest.mark.parametrize("type", sorted(FAMILY))
    def test_every_timeline_carries_its_type_once(self, assembler, type):
        """#77: extension 016 on every built timeline, value the input type."""
        assembler.execute([simple(type)])
        found = [
            e
            for e in assembler.timelines[0].extensionAttributes
            if e.url == TLT_EXT_URL
        ]
        assert [e.valueString for e in found] == [type]

    def test_a_profile_carries_the_family_and_its_classification(self, assembler):
        assembler.execute(
            [
                simple(),
                simple(
                    "profile",
                    classification={
                        "orientation": "transposed",
                        "unit": "hour",
                        "placement": "away",
                    },
                ),
            ]
        )
        assert self._urls(assembler.timelines[1]) == {
            TLF_EXT_URL: "profile",
            TLO_EXT_URL: "transposed",
            TLU_EXT_URL: "hour",
            TLP_EXT_URL: "away",
            TLT_EXT_URL: "profile",
        }

    def test_an_absent_value_is_left_out(self, assembler):
        assembler.execute([simple("profile", classification={"unit": "minute"})])
        assert self._urls(assembler.timelines[0]) == {
            TLF_EXT_URL: "profile",
            TLU_EXT_URL: "minute",
            TLT_EXT_URL: "profile",
        }

    def test_the_family_marks_profiles_only(self, assembler):
        """TLF's presence is what marks a profile to downstream readers."""
        assembler.execute([simple("arm", classification={"orientation": "upright"})])
        assert self._urls(assembler.timelines[0]) == {
            TLO_EXT_URL: "upright",
            TLT_EXT_URL: "arm",
        }

    def test_findable_by_url(self, assembler):
        assembler.execute([simple("profile")])
        assert assembler.timelines[0].get_extension(TLF_EXT_URL).valueString == (
            "profile"
        )


# ----------------------------------------------------------------------
# Epochs, encounters, instances


class TestEpochs:
    def test_one_per_distinct_period(self, assembler):
        tl = timeline(
            [
                column("c1", "Screening"),
                column("c2", "Treatment"),
                column("c3", "treatment "),
                column("c4", "Follow-up"),
            ]
        )
        assembler.execute([tl])
        assert [e.name for e in assembler.epochs] == ["SCR", "TREAT", "FU"]
        instances = assembler.timelines[0].instances
        assert instances[1].epochId == instances[2].epochId

    def test_colliding_house_names_both_created(self, assembler):
        tl = timeline(
            [
                column("c1", "Period I - Screening"),
                column("c2", "Period II - Screening"),
            ]
        )
        assembler.execute([tl])
        assert [e.name for e in assembler.epochs] == ["SCR", "SCR2"]
        assert [e.label for e in assembler.epochs] == [
            "Period I - Screening",
            "Period II - Screening",
        ]

    def test_a_column_with_no_epoch_links_none(self, assembler):
        """Issue 75 (U4-6): no epoch sent, no epoch built or linked."""
        assembler.execute([timeline([column("c1"), column("c2")])])
        assert assembler.epochs == []
        assert [i.epochId for i in assembler.timelines[0].instances] == [None, None]

    def test_only_the_columns_with_no_epoch_link_none(self, assembler):
        assembler.execute([timeline([column("c1", "Screening"), column("c2")])])
        first, second = assembler.timelines[0].instances
        assert [e.label for e in assembler.epochs] == ["Screening"]
        assert (first.epochId, second.epochId) == (assembler.epochs[0].id, None)

    def test_a_blank_epoch_ends_a_redacted_run(self, assembler):
        """A column with no epoch between two redacted ones: the second is a
        new redacted run (issue 64, U4-13)."""
        cci = {"text": "CCI", "redacted": True}
        assembler.execute(
            [timeline([column("c1", cci), column("c2"), column("c3", cci)])]
        )
        assert [e.name for e in assembler.epochs] == ["CCI", "CCI2"]

    def test_epochs_are_per_timeline(self, assembler):
        assembler.execute([simple(), simple("profile")])
        assert [e.name for e in assembler.epochs] == [
            "T1-SCR",
            "T1-TREAT",
            "T2-SCR",
            "T2-TREAT",
        ]

    def test_epochs_are_chained_in_column_order(self, assembler):
        """Issue 82: previousId / nextId set, one chain, first to last."""
        tl = timeline(
            [
                column("c1", "Screening"),
                column("c2", "Treatment"),
                column("c3", "Follow-up"),
            ]
        )
        assembler.execute([tl])
        assert len(assembler.epochs) == 3
        assert links(assembler.epochs) == chained(assembler.epochs)

    def test_epochs_are_one_chain_across_timelines(self, assembler):
        """Issue 82: one head for the whole design (DDF00088), input order."""
        assembler.execute([simple(), simple("profile")])
        assert links(assembler.epochs) == chained(assembler.epochs)
        assert [e.previousId for e in assembler.epochs].count(None) == 1

    def test_a_single_epoch_has_no_links(self, assembler):
        assembler.execute([timeline([column("c1", "Treatment")])])
        assert links(assembler.epochs) == [(None, None)]


class TestEncounters:
    def test_one_per_column_never_merged(self, assembler):
        tl = timeline([column("c1", visit="D1"), column("c2", visit="D1")])
        assembler.execute([tl])
        assert [(e.name, e.label) for e in assembler.encounters] == [
            ("E1", "D1"),
            ("E2", "D1"),
        ]
        instances = assembler.timelines[0].instances
        assert [i.encounterId for i in instances] == [
            e.id for e in assembler.encounters
        ]

    def test_no_visit_is_an_empty_label(self, assembler):
        assembler.execute([timeline([column("c1")])])
        assert assembler.encounters[0].label == ""

    def test_namespaced_per_timeline(self, assembler):
        assembler.execute([simple(), simple("profile")])
        assert [e.name for e in assembler.encounters] == [
            "T1-E1",
            "T1-E2",
            "T2-E1",
            "T2-E2",
        ]

    def test_encounters_are_chained_in_column_order(self, assembler):
        """Issue 82: previousId / nextId set, one chain, first to last."""
        tl = timeline(
            [
                column("c1", visit="V1"),
                column("c2", visit="V2"),
                column("c3", visit="V3"),
            ]
        )
        assembler.execute([tl])
        assert [e.label for e in assembler.encounters] == ["V1", "V2", "V3"]
        assert links(assembler.encounters) == chained(assembler.encounters)

    def test_encounters_are_one_chain_across_timelines(self, assembler):
        assembler.execute([simple(), simple("profile")])
        assert [e.name for e in assembler.encounters] == [
            "T1-E1",
            "T1-E2",
            "T2-E1",
            "T2-E2",
        ]
        assert links(assembler.encounters) == chained(assembler.encounters)

    def test_a_single_encounter_has_no_links(self, assembler):
        assembler.execute([timeline([column("c1", visit="V1")])])
        assert links(assembler.encounters) == [(None, None)]

    def test_nothing_built_links_nothing(self, assembler):
        assembler.execute([])
        assert assembler.encounters == []
        assert assembler.epochs == []


class TestInstances:
    def test_names_and_labels_from_the_timing_text(self, assembler):
        tl = timeline(
            [
                column("c1", timing="Day -1"),
                column("c2", timing="Day 1"),
                column("c3", timing="Week 12"),
                column("c4", timing={"text": "Cycle 2 Day 1", "pattern": None}),
                column("c5", visit="Final Visit/ET"),
            ]
        )
        assembler.execute([tl])
        instances = assembler.timelines[0].instances
        assert [i.name for i in instances] == [
            "D-1",
            "D1",
            "W12",
            "C2D1",
            "FINAL VISIT ET",
        ]
        assert [i.label for i in instances] == [
            "Day -1",
            "Day 1",
            "Week 12",
            "Cycle 2 Day 1",
            "",
        ]


# ----------------------------------------------------------------------
# Timings


class TestTimings:
    def test_relative_to_one_anchor(self, assembler):
        tl = timeline(
            [
                column("c1", timing="Day -7"),
                column("c2", timing="Day 1"),
                column("c3", timing="Day 8"),
            ]
        )
        assembler.execute([tl])
        (t,) = assembler.timelines
        assert timing_types(t) == ["Before", "Fixed Reference", "After"]
        assert [x.value for x in t.timings] == ["P7D", "PT0M", "P7D"]
        anchor = t.instances[1].id
        assert all(x.relativeToScheduledInstanceId == anchor for x in t.timings)
        assert [x.relativeFromScheduledInstanceId for x in t.timings] == [
            i.id for i in t.instances
        ]
        assert [x.name for x in t.timings] == ["TIM1", "TIM2", "TIM3"]
        assert t.timings[0].relativeToFrom.decode == "Start to Start"

    def test_value_labels_are_the_printed_text(self, assembler):
        tl = timeline([column("c1", timing=value("D 1", "Day 1"))])
        assembler.execute([tl])
        timing = assembler.timelines[0].timings[0]
        assert (timing.valueLabel, timing.label) == ("D 1", "D 1")

    def test_a_unit_other_than_the_anchors(self, assembler):
        """R4.6: the value is written in the unit the interval is in."""
        tl = timeline(
            [
                column("c1", timing="Minute 15"),
                column("c2", timing="Hour 2"),
                column("c3", timing="Day 2"),
            ]
        )
        assembler.execute([tl])
        assert [x.value for x in assembler.timelines[0].timings] == [
            "PT0M",
            "PT105M",
            "PT1425M",
        ]

    def test_an_unreadable_timing_is_zero_after_the_previous_column(self, assembler):
        """U4-3. A cycle and day printed together in the timing field, with no
        cycle field, stay unread: splitting them is stage 1's (U4-26)."""
        tl = timeline(
            [
                column("c1", timing="Day 1"),
                column("c2", timing="Day 8"),
                column("c3", timing={"text": "Cycle 2 Day 1", "pattern": None}),
            ]
        )
        assembler.execute([tl])
        (t,) = assembler.timelines
        assert t.timings[2].value == "PT0M"
        assert timing_types(t)[2] == "After"
        assert t.timings[2].relativeToScheduledInstanceId == t.instances[1].id
        assert t.timings[2].valueLabel == "Cycle 2 Day 1"

    def test_single_cycles_are_timed_and_named(self, assembler, errors):
        """Issue 66: C2D1 from the anchor, C2D8 from C2D1, names from the
        parsed cycle and day, printed text kept as the labels."""
        cycle = {
            1: {"cycle": value("Cycle 1"), "cycle_length": value("21 days")},
            2: {"cycle": value("C2", "Cycle 2"), "cycle_length": value("21 days")},
        }
        tl = timeline(
            [
                column("c1", timing="Day 1", **cycle[1]),
                column("c2", timing=value("D8", "Day 8"), **cycle[1]),
                column("c3", timing="Day 1", **cycle[2]),
                column("c4", timing=value("D8", "Day 8"), **cycle[2]),
            ]
        )
        assembler.execute([tl])
        (t,) = assembler.timelines
        assert [i.name for i in t.instances] == [
            "C1D1",
            "C1D8",
            "C1PAD",
            "C2D1",
            "C2D8",
            "C2PAD",
        ]
        assert [x.value for x in t.timings] == [
            "PT0M",
            "P7D",
            "P21D",
            "P21D",
            "P7D",
            "P21D",
        ]
        assert timing_types(t) == ["Fixed Reference"] + ["After"] * 5
        assert t.timings[4].relativeToScheduledInstanceId == t.instances[3].id
        assert t.timings[4].valueLabel == "D8"
        assert not any("cycle" in m for m in messages(errors))

    def test_a_cycle_with_no_day_one_gets_a_start_marker(self, assembler, errors):
        """Issue 67: C2 prints no Day 1, so a C2D1 instance marks its start —
        no encounter, no activities, the cycle's epoch — timed from C1D1 by
        cycle 1's length; C3D1 from C2D1 by cycle 2's length."""
        cycle = {
            n: {"cycle": value(f"Cycle {n}"), "cycle_length": value(length)}
            for n, length in ((1, "21 days"), (2, "28 days"), (3, "28 days"))
        }
        tl = timeline(
            [
                column("c1", epoch="Treatment", timing="Day 1", **cycle[1]),
                column("c2", epoch="Treatment", timing="Day 8", **cycle[1]),
                column("c3", epoch="Treatment 2", timing="Day 8", **cycle[2]),
                column("c4", epoch="Treatment 2", timing="Day 15", **cycle[2]),
                column("c5", epoch="Treatment 2", timing="Day 1", **cycle[3]),
            ],
            activities=[activity("Vitals", ["c1", "c3"])],
        )
        assembler.execute([tl])
        (t,) = assembler.timelines
        names = [i.name for i in t.instances]
        assert names == [
            "C1D1",
            "C1D8",
            "C1PAD",
            "C2D1",
            "C2D8",
            "C2D15",
            "C2PAD",
            "C3D1",
            "C3PAD",
        ]
        marker = t.instances[3]
        assert marker.encounterId is None
        assert marker.activityIds == []
        assert marker.epochId == t.instances[4].epochId != t.instances[0].epochId
        assert t.instances[2].defaultConditionId == marker.id
        assert marker.defaultConditionId == t.instances[4].id
        assert len(assembler.encounters) == 5
        assert len(t.timings) == len(t.instances) == 9
        by_id = {i.id: i.name for i in t.instances}
        links = [
            (
                by_id[x.relativeFromScheduledInstanceId],
                x.value,
                by_id[x.relativeToScheduledInstanceId],
            )
            for x in t.timings
        ]
        assert links == [
            ("C1D1", "PT0M", "C1D1"),
            ("C1D8", "P7D", "C1D1"),
            ("C1PAD", "P21D", "C1D1"),
            ("C2D1", "P21D", "C1D1"),
            ("C2D8", "P7D", "C2D1"),
            ("C2D15", "P14D", "C2D1"),
            ("C2PAD", "P28D", "C2D1"),
            ("C3D1", "P28D", "C2D1"),
            ("C3PAD", "P28D", "C3D1"),
        ]
        assert (t.timings[3].valueLabel, t.timings[3].label) == ("", "")

    def test_every_instance_is_timed(self, assembler, errors):
        """A blank timing used to get no Timing at all (design § 2)."""
        tl = timeline([column("c1", visit="V1"), column("c2", timing="Day 7")])
        assembler.execute([tl])
        (t,) = assembler.timelines
        assert len(t.timings) == len(t.instances) == 2
        assert [(x.valueLabel, x.label) for x in t.timings] == [
            ("", ""),
            ("Day 7", "Day 7"),
        ]
        assert timing_types(t) == ["Before", "Fixed Reference"]
        assert any("column 'c1': no readable timing" in m for m in messages(errors))

    def test_structured_timings_keep_their_printed_labels(self, assembler):
        """Issue 73: the caller structures bare numbers (unit from the row
        label); the printed text is the label."""
        tl = timeline(
            [
                column("c1", timing={"text": "-7", "value": -7, "unit": "days"}),
                column("c2", timing={"text": "1", "value": 1, "unit": "days"}),
                column("c3", timing={"text": "15", "value": 15, "unit": "days"}),
            ],
            rows={"timing": "Days from randomization"},
        )
        assembler.execute([tl])
        (t,) = assembler.timelines
        assert [x.value for x in t.timings] == ["P7D", "PT0M", "P14D"]
        assert [x.valueLabel for x in t.timings] == ["-7", "1", "15"]

    def test_a_time_range_is_labelled_decoded(self, assembler):
        """U4-21: decoded start and window as labels, printed text as label."""
        tl = timeline(
            [
                column("c1", timing=value("≤28", "Day -28 to Day -1")),
                column("c2", timing="Day 1"),
            ]
        )
        assembler.execute([tl])
        timing = assembler.timelines[0].timings[0]
        assert (timing.value, timing.valueLabel, timing.label) == (
            "P28D",
            "Day -28",
            "≤28",
        )
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            "-0..+27 days",
            "PT0M",
            "P27D",
        )

    def test_up_to_structured_by_the_caller(self, assembler):
        """Issue 73: ``≤42`` before the anchor is the caller's to structure,
        as a range (was U4-18, read by ``usdm4``)."""
        tl = timeline(
            [
                column(
                    "c1",
                    timing={"text": "≤42", "start": -42, "end": -1, "unit": "days"},
                ),
                column("c2", timing={"text": "1", "value": 1, "unit": "days"}),
            ],
            rows={"timing": "Days from randomization"},
        )
        assembler.execute([tl])
        timing = assembler.timelines[0].timings[0]
        assert (timing.value, timing.valueLabel, timing.label) == (
            "P42D",
            "Day -42",
            "≤42",
        )
        assert timing.windowUpper == "P41D"

    def test_a_window_printed_in_the_timing_cell(self, assembler):
        """Issue 73: the caller puts it in the window field with no text of
        its own; the label is rendered."""
        tl = timeline(
            [
                column("c1", timing="Day 1"),
                column(
                    "c2",
                    timing={"text": "Day 15 ± 3", "value": 15, "unit": "days"},
                    window={"before": 3, "after": 3, "unit": "days"},
                ),
            ]
        )
        assembler.execute([tl])
        timing = assembler.timelines[0].timings[1]
        assert (timing.valueLabel, timing.windowLabel) == ("Day 15 ± 3", "-3..+3 days")
        assert (timing.windowLower, timing.windowUpper) == ("P3D", "P3D")

    def test_the_expander_follows_a_zero_timing_chain(self, assembler):
        tl = timeline(
            [
                column("c1", timing={"text": "Screening", "pattern": None}),
                column("c2", timing="Day -3"),
                column("c3", timing="Day 1"),
                column("c4", timing="Day 8"),
                column("c5", timing={"text": "ET", "pattern": None}),
            ]
        )
        assembler.execute([tl])
        (t,) = assembler.timelines
        ticks = [
            Timepoint(None, t, sai, Errors(), 1, 0).tick // 86400 for sai in t.instances
        ]
        assert ticks == [-3, -3, 0, 7, 7]

    def test_hours(self, assembler):
        tl = timeline([column("c1", timing="Hour 0"), column("c2", timing="Hour 4")])
        assembler.execute([tl])
        assert [x.value for x in assembler.timelines[0].timings] == ["PT0M", "PT4H"]


class TestWindows:
    def _timing(self, assembler, window):
        """The window on a column that is not the anchor (Day 1 is)."""
        assembler.execute(
            [
                timeline(
                    [
                        column("c1", timing="Day 1"),
                        column("c2", timing="Day 8", window=window),
                    ]
                )
            ]
        )
        return assembler.timelines[0].timings[1]

    def _anchor(self, assembler, window):
        assembler.execute([timeline([column("c1", timing="Day 1", window=window)])])
        return assembler.timelines[0].timings[0]

    def test_a_window(self, assembler):
        timing = self._timing(assembler, value("(±3 days)", "-3..+3 days"))
        assert timing.windowLabel == "(±3 days)"
        assert (timing.windowLower, timing.windowUpper) == ("P3D", "P3D")

    def test_an_asymmetric_window(self, assembler):
        # A zero bound is the zero duration, never "" (DDF00006).
        timing = self._timing(assembler, value("-0..+2 hours"))
        assert (timing.windowLower, timing.windowUpper) == ("PT0M", "PT2H")

    def test_a_window_with_no_after_bound(self, assembler):
        timing = self._timing(
            assembler, {"text": "-2", "before": 2, "after": 0, "unit": "days"}
        )
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            "-2",
            "P2D",
            "PT0M",
        )

    def test_a_zero_window_has_an_empty_label(self, assembler):
        timing = self._timing(assembler, value("", "-0..+0 days"))
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            "",
            "",
            "",
        )

    def test_no_window(self, assembler):
        timing = self._timing(assembler, None)
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            None,
            "",
            "",
        )

    def test_a_bare_window_structured_by_the_caller(self, assembler):
        timing = self._timing(
            assembler, {"text": "±2", "before": 2, "after": 2, "unit": "days"}
        )
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            "±2",
            "P2D",
            "P2D",
        )

    def test_an_unread_window_is_no_window_and_a_warning(self, assembler, errors):
        # A label with no bounds is a partly defined window (DDF00006).
        timing = self._timing(assembler, {"text": "See Section 1.3", "pattern": None})
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            None,
            "",
            "",
        )
        assert any(
            "window 'See Section 1.3' has no bounds" in e["message"]
            for e in errors.to_dict(0)
        )

    def test_an_anchor_has_no_window(self, assembler, errors):
        # A window must not be defined for an anchor timing (DDF00025).
        timing = self._anchor(assembler, value("(±3 days)", "-3..+3 days"))
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            None,
            "",
            "",
        )
        assert any(
            "printed window '(±3 days)' is not used" in e["message"]
            for e in errors.to_dict(0)
        )

    def test_an_anchor_printing_na_has_no_window_label(self, assembler):
        timing = self._anchor(assembler, {"text": "NA", "pattern": None})
        assert (timing.windowLabel, timing.windowLower, timing.windowUpper) == (
            None,
            "",
            "",
        )


# ----------------------------------------------------------------------
# Activities and cells


class TestActivities:
    def test_cells_link_activities_to_instances(self, assembler):
        tl = timeline(
            [column("c1"), column("c2")],
            [activity("Consent", ["c1"]), activity("Vitals", ["c1", "c2"])],
        )
        assembler.execute([tl])
        consent, vitals = assembler.activities
        first, second = assembler.timelines[0].instances
        assert first.activityIds == [consent.id, vitals.id]
        assert second.activityIds == [vitals.id]

    def test_parents_and_children(self, assembler):
        tl = timeline(
            [column("c1")],
            [
                activity("Laboratory"),
                activity("Haematology", ["c1"], parent="Laboratory"),
                activity("Chemistry", ["c1"], parent="Laboratory"),
            ],
        )
        assembler.execute([tl])
        lab, haem, chem = assembler.activities
        assert lab.childIds == [haem.id, chem.id]
        assert assembler.timelines[0].instances[0].activityIds == [haem.id, chem.id]

    def test_a_child_listed_before_its_parent_is_still_linked(self, assembler):
        tl = timeline(
            [column("c1")],
            [activity("Haematology", parent="Laboratory"), activity("Laboratory")],
        )
        assembler.execute([tl])
        haem, lab = assembler.activities
        assert lab.childIds == [haem.id]

    def test_shared_across_timelines(self, assembler):
        second = timeline(
            [column("c1", timing="Hour 0")],
            [activity("Blood Draw", ["c1"]), activity("PK Sample", ["c1"])],
            type="profile",
        )
        assembler.execute([simple(), second])
        assert [a.label for a in assembler.activities] == [
            "Consent",
            "Blood Draw",
            "PK Sample",
        ]
        blood = assembler.activities[1]
        assert blood.id in assembler.timelines[0].instances[1].activityIds
        assert blood.id in assembler.timelines[1].instances[0].activityIds

    def test_identity_is_space_and_case(self, assembler):
        tl = timeline(
            [column("c1"), column("c2")],
            [activity("Vital signs", ["c1"]), activity("vital signs ", ["c2"])],
        )
        assembler.execute([tl])
        assert len(assembler.activities) == 1

    def _own_group(
        self, assembler, name="Medical History", child2="Historical illnesses"
    ):
        tl = timeline(
            [column("c1"), column("c2")],
            [
                activity(name),
                activity(name, ["c1"], parent=name),
                activity(child2, ["c2"], parent=name),
            ],
        )
        assembler.execute([tl])
        return assembler.activities

    def test_a_child_named_as_its_group_is_its_own_activity(self, assembler):
        # Issue 88: never merged with its parent, never its own child.
        group, child, other = self._own_group(assembler)
        assert group.childIds == [child.id, other.id]
        assert group.id not in group.childIds
        assert child.label == group.label == "Medical History"
        assert child.name != group.name
        assert child.childIds == []

    def test_its_marks_land_on_the_child(self, assembler):
        _group, child, other = self._own_group(assembler)
        first, second = assembler.timelines[0].instances
        assert first.activityIds == [child.id]
        assert second.activityIds == [other.id]

    def test_its_order_follows_the_group(self, assembler):
        group, child, other = self._own_group(assembler)
        assert (child.previousId, child.nextId) == (group.id, other.id)

    def test_it_is_warned(self, assembler, errors):
        self._own_group(assembler)
        assert any(
            "is a child of a group with the same name" in m for m in messages(errors)
        )

    def test_a_redacted_child_under_a_redacted_group(self, assembler):
        group, child, other = self._own_group(assembler, name="CCI")
        assert group.childIds == [child.id, other.id]
        assert group.id != child.id

    def test_same_name_rows_that_are_not_parent_and_child_still_share(self, assembler):
        tl = timeline(
            [column("c1"), column("c2")],
            [
                activity("Laboratory"),
                activity("Vital signs", ["c1"], parent="Laboratory"),
                activity("Vital signs", ["c2"]),
            ],
        )
        assembler.execute([tl])
        assert len(assembler.activities) == 2

    def test_activities_are_ordered_across_timelines(self, assembler):
        assembler.execute([simple()])
        consent, blood = assembler.activities
        assert (consent.previousId, consent.nextId) == (None, blood.id)
        assert (blood.previousId, blood.nextId) == (consent.id, None)

    def _order(self, assembler, *tables: list[dict]) -> list[str]:
        """The labels along the chain, one timeline for each table."""
        assembler.execute([timeline([column("c1")], rows) for rows in tables])
        by_previous = {a.previousId: a for a in assembler.activities}
        labels, current = [], by_previous.get(None)
        while current:
            labels.append(current.label)
            following = by_previous.get(current.id)
            assert current.nextId == (following.id if following else None)
            current = following
        assert len(labels) == len(assembler.activities)
        return labels

    def test_a_child_from_a_later_timeline_follows_its_parent(self, assembler):
        """DDF00161: the parent is followed by all its children, wherever each
        is first seen."""
        order = self._order(
            assembler,
            [
                activity("Labs"),
                activity("Haematology", ["c1"], parent="Labs"),
                activity("Vitals", ["c1"]),
            ],
            [activity("Labs"), activity("Chemistry", ["c1"], parent="Labs")],
        )
        assert order == ["Labs", "Haematology", "Chemistry", "Vitals"]

    def test_a_child_listed_before_its_parent_follows_it(self, assembler):
        order = self._order(
            assembler,
            [
                activity("Haematology", ["c1"], parent="Labs"),
                activity("Vitals", ["c1"]),
                activity("Labs"),
            ],
        )
        assert order == ["Vitals", "Labs", "Haematology"]

    def test_a_group_within_a_group_stays_together(self, assembler):
        order = self._order(
            assembler,
            [
                activity("Safety"),
                activity("Labs", parent="Safety"),
                activity("Vitals", ["c1"], parent="Safety"),
                activity("Haematology", ["c1"], parent="Labs"),
            ],
        )
        assert order == ["Safety", "Labs", "Haematology", "Vitals"]

    def test_a_child_of_two_parents_follows_the_first(self, assembler):
        order = self._order(
            assembler,
            [activity("Labs"), activity("Glucose", ["c1"], parent="Labs")],
            [
                activity("PK"),
                activity("Insulin", ["c1"], parent="PK"),
                activity("Glucose", ["c1"], parent="PK"),
            ],
        )
        assert order == ["Labs", "Glucose", "PK", "Insulin"]

    def test_two_activities_that_are_each_others_child_are_kept(self, assembler):
        order = self._order(
            assembler,
            [activity("Labs"), activity("Glucose", ["c1"], parent="Labs")],
            [activity("Glucose"), activity("Labs", ["c1"], parent="Glucose")],
        )
        assert order == ["Labs", "Glucose"]


class TestBiomedicalConcepts:
    def _run(self, assembler, bcs):
        assembler.execute([timeline([column("c1")], [activity("Vitals", bcs=bcs)])])
        return assembler.activities[0]

    def test_library_and_surrogate(self, assembler):
        vitals = self._run(assembler, ["Sex", "Unlisted Local Measurement"])
        assert [b.name for b in assembler.biomedical_concepts] == ["Sex"]
        assert [s.name for s in assembler.biomedical_concept_surrogates] == [
            "Unlisted Local Measurement"
        ]
        assert vitals.biomedicalConceptIds == [assembler.biomedical_concepts[0].id]
        assert vitals.bcSurrogateIds == [assembler.biomedical_concept_surrogates[0].id]
        # The input has no code for a procedure, so none is made up.
        assert vitals.definedProcedures == []

    def test_a_library_bc_that_fails_is_warned(self, assembler, errors, monkeypatch):
        monkeypatch.setattr(assembler._builder, "bc", lambda name: None)
        vitals = self._run(assembler, ["Sex"])
        assert vitals.biomedicalConceptIds == []
        assert any("Failed to create BC" in m for m in messages(errors))

    def test_property_and_response_names_carry_the_concept(self, assembler):
        self._run(assembler, ["Sex"])
        sex = assembler.biomedical_concepts[0].properties[0]
        assert (sex.name, sex.label) == ("Sex (Sex)", "Sex")
        assert [r.name for r in sex.responseCodes] == [
            "RC_C20197 (Sex, Sex)",
            "RC_C16576 (Sex, Sex)",
        ]

    def test_a_concept_named_twice_is_built_once(self, assembler):
        assembler.execute(
            [
                timeline(
                    [column("c1")],
                    [
                        activity("Vitals", bcs=["Sex", "sex", "Local", "local "]),
                        activity("Demographics", bcs=["Sex", "Local"]),
                    ],
                )
            ]
        )
        (concept,) = assembler.biomedical_concepts
        (surrogate,) = assembler.biomedical_concept_surrogates
        for item in assembler.activities:
            assert item.biomedicalConceptIds == [concept.id]
            assert item.bcSurrogateIds == [surrogate.id]

    def test_a_surrogate_that_fails_is_warned(self, assembler, errors):
        with create_fails(assembler._builder, BiomedicalConceptSurrogate, raises=False):
            vitals = self._run(assembler, ["MadeUpBC"])
        assert vitals.bcSurrogateIds == []
        assert any("Failed to create surrogate BC" in m for m in messages(errors))


# ----------------------------------------------------------------------
# Footnotes → conditions


class TestConditions:
    def _run(self, assembler, footnotes, **kwargs):
        tl = timeline(
            [column("c1", visit="V1", markers=kwargs.get("visit", [])), column("c2")],
            [
                activity(
                    "Consent",
                    [{"column": "c2", "text": "X", "markers": kwargs.get("cell", [])}],
                    markers=kwargs.get("activity", []),
                )
            ],
            footnotes,
        )
        assembler.execute([tl])
        return assembler.conditions

    def test_a_visit_marker_is_context_only(self, assembler):
        (c,) = self._run(assembler, [{"marker": "a", "text": "Note."}], visit=["a"])
        assert c.contextIds == [assembler.timelines[0].instances[0].id]
        assert c.appliesToIds == []
        assert (c.name, c.label, c.text) == ("COND1", "a", "Note.")

    def test_an_activity_marker(self, assembler):
        (c,) = self._run(assembler, [{"marker": "b", "text": "B."}], activity=["b"])
        assert c.contextIds == [assembler.activities[0].id]
        assert c.appliesToIds == []

    def test_a_cell_marker_is_context_and_applies_to(self, assembler):
        (c,) = self._run(assembler, [{"marker": "c", "text": "C."}], cell=["c"])
        assert c.contextIds == [assembler.timelines[0].instances[1].id]
        assert c.appliesToIds == [assembler.activities[0].id]

    def test_one_marker_in_several_places(self, assembler):
        (c,) = self._run(
            assembler, [{"marker": "a", "text": "A."}], visit=["a"], cell=["a"]
        )
        instances = assembler.timelines[0].instances
        assert c.contextIds == [instances[0].id, instances[1].id]
        assert c.appliesToIds == [assembler.activities[0].id]

    def test_an_unused_footnote_is_kept_with_no_context(self, assembler, errors):
        # Issue 94: the legend survives whole; only an unmarked one is dropped.
        conditions = self._run(
            assembler,
            [
                {"marker": "a", "text": "Kept."},
                {"marker": "z", "text": "Nowhere."},
                {"marker": "", "text": "No marker."},
            ],
            visit=["a"],
        )
        assert [c.name for c in conditions] == ["COND1", "COND2"]
        unused = conditions[1]
        assert (unused.label, unused.text) == ("z", "Nowhere.")
        assert unused.contextIds == [] and unused.appliesToIds == []
        found = messages(errors)
        assert any("Footnote 'z' is used on no column" in m for m in found)
        assert any("Condition has no reference" in m for m in found)
        assert any(
            "Conditions T1: in=3, referenced=2, aligned=2, unused=1, "
            "dropped_no_ref=1" in m
            for m in found
        )

    def test_a_marker_with_no_footnote_is_warned(self, assembler, errors):
        conditions = self._run(
            assembler, [{"marker": "a", "text": "A."}], visit=["a"], cell=["q"]
        )
        assert [c.label for c in conditions] == ["a"]
        assert any(
            "Marker 'q' is used on column 'c2', activity 'Consent' but has no "
            "footnote in the legend" in m
            for m in messages(errors)
        )

    def test_a_column_and_a_cell_in_it_list_the_instance_once(self, assembler):
        tl = timeline(
            [column("c1", visit="V1", markers=["a"])],
            [
                activity(
                    "Consent",
                    [{"column": "c1", "text": "X", "markers": ["a"]}],
                    markers=["a"],
                )
            ],
            [{"marker": "a", "text": "A."}],
        )
        assembler.execute([tl])
        (c,) = assembler.conditions
        assert c.contextIds == [assembler.timelines[0].instances[0].id]
        assert c.appliesToIds == [assembler.activities[0].id]

    def test_a_marker_on_a_header_note_is_context(self, assembler):
        tl = timeline(
            [
                column(
                    "c1",
                    visit="V1",
                    notes=[{"role": "unassigned", "text": "Fasting", "markers": ["n"]}],
                ),
                column("c2", visit="V2"),
            ],
            [activity("Consent", ["c2"])],
            [{"marker": "n", "text": "N."}],
        )
        assembler.execute([tl])
        (c,) = assembler.conditions
        assert c.contextIds == [assembler.timelines[0].instances[0].id]

    def test_a_summary_even_with_no_footnotes(self, assembler, errors):
        self._run(assembler, [])
        assert any("Conditions T1: in=0" in m for m in messages(errors))

    def test_markers_are_scoped_to_one_timeline(self, assembler):
        second = timeline(
            [column("c1")], [activity("PK")], [{"marker": "a", "text": "Other."}]
        )
        first = timeline(
            [column("c1", visit="V1", markers=["a"])],
            [],
            [{"marker": "a", "text": "Mine."}],
        )
        assembler.execute([first, second])
        # The second timeline's "a" is not the first's: it is kept unused.
        (mine, other) = assembler.conditions
        assert mine.text == "Mine." and mine.contextIds
        assert other.text == "Other." and other.contextIds == []

    # Issue 64: markers are carried per header value.

    @pytest.mark.parametrize("field", ["epoch", "timing", "window"])
    def test_a_marker_on_any_header_value_is_context(self, assembler, field):
        texts = {"epoch": "Screening", "timing": "Day 1", "window": "-1..+1 days"}
        tl = timeline(
            [
                column("c1", **{field: value(texts[field], markers=["m"])}),
                column("c2", visit="V2"),
            ],
            [activity("Consent", ["c2"])],
            [{"marker": "m", "text": "M."}],
        )
        assembler.execute([tl])
        (c,) = assembler.conditions
        assert c.contextIds == [assembler.timelines[0].instances[0].id]
        assert c.appliesToIds == []

    def test_one_marker_on_two_values_of_a_column_links_once(self, assembler):
        tl = timeline(
            [
                column(
                    "c1",
                    visit=value("V1", markers=["a"]),
                    timing=value("Day 1", markers=["a"]),
                )
            ],
            [],
            [{"marker": "a", "text": "A."}],
        )
        assembler.execute([tl])
        (c,) = assembler.conditions
        assert c.contextIds == [assembler.timelines[0].instances[0].id]


# ----------------------------------------------------------------------
# Redaction (issue 64)


def _cci() -> dict:
    return {"text": "CCI", "pattern": "CCI"}


class TestRedaction:
    def test_a_redacted_timing_builds(self, assembler, errors):
        tl = timeline(
            [
                column("c1", "Screening", "Visit 1", _cci()),
                column("c2", "Treatment", "Visit 2", _cci()),
                column("c3", "Treatment", "Visit 3", _cci()),
            ],
            [activity("Consent", ["c1"]), activity("Dosing", ["c2", "c3"])],
        )
        assembler.execute([tl])
        (built,) = assembler.timelines
        assert len(built.instances) == 3
        assert len(built.timings) == 3
        assert not any("not created" in m for m in messages(errors))
        # The printed text is carried as the label; no number is guessed.
        assert [t.label for t in built.timings] == ["CCI", "CCI", "CCI"]
        assert {t.value for t in built.timings} == {"PT0M"}

    def test_a_redacted_timing_does_not_name_the_instance(self, assembler):
        tl = timeline(
            [
                column("c1", visit="Visit 1", timing=_cci()),
                column("c2", visit="Visit 2", timing=_cci()),
            ],
        )
        assembler.execute([tl])
        names = [i.name for i in assembler.timelines[0].instances]
        assert names == ["VISIT 1", "VISIT 2"]

    def test_redacted_timing_and_visit_fall_back_to_position(self, assembler):
        tl = timeline(
            [
                column("c1", visit=_cci(), timing=_cci()),
                column("c2", visit=_cci(), timing=_cci()),
            ],
        )
        assembler.execute([tl])
        names = [i.name for i in assembler.timelines[0].instances]
        assert names == ["T1-SAI-1", "T1-SAI-2"]

    def test_a_redacted_window_makes_no_window(self, assembler):
        tl = timeline([column("c1", visit="V1", timing="Day 1", window=_cci())])
        assembler.execute([tl])
        (timing,) = assembler.timelines[0].timings
        assert (timing.windowLower, timing.windowUpper) == ("", "")
        # Bounds unknown, so no label either: a label alone is a partly
        # defined window (DDF00006).
        assert timing.windowLabel is None

    def test_a_consecutive_redacted_run_is_one_epoch(self, assembler):
        tl = timeline(
            [
                column("c1", _cci(), "V1"),
                column("c2", _cci(), "V2"),
                column("c3", "Follow-up", "V3"),
            ],
        )
        assembler.execute([tl])
        assert [e.label for e in assembler.epochs] == ["CCI", "Follow-up"]
        instances = assembler.timelines[0].instances
        assert instances[0].epochId == instances[1].epochId

    def test_separate_redacted_runs_are_separate_epochs(self, assembler):
        tl = timeline(
            [
                column("c1", _cci(), "V1"),
                column("c2", "Treatment", "V2"),
                column("c3", _cci(), "V3"),
                column("c4", _cci(), "V4"),
            ],
        )
        assembler.execute([tl])
        epochs = assembler.epochs
        assert [e.label for e in epochs] == ["CCI", "Treatment", "CCI"]
        assert epochs[0].name != epochs[2].name
        instances = assembler.timelines[0].instances
        assert instances[0].epochId != instances[2].epochId
        assert instances[2].epochId == instances[3].epochId

    def test_printed_cci_with_no_pattern_is_ordinary_text(self, assembler):
        # Only the pattern states a redaction: text-only `CCI` epochs group by
        # their text as before.
        text_only = {"text": "CCI", "pattern": None}
        tl = timeline(
            [
                column("c1", text_only, "V1"),
                column("c2", "Treatment", "V2"),
                column("c3", text_only, "V3"),
            ],
        )
        assembler.execute([tl])
        assert [e.label for e in assembler.epochs] == ["CCI", "Treatment"]


class TestTimingFromAColumn:
    """Issue 91: a timing from a named column is written as an ``After``
    timing of its value, relative to that column's instance."""

    @staticmethod
    def _input():
        delay = {
            "text": "30 days after last dose",
            "value": 30,
            "unit": "days",
            "from": "eot",
        }
        return timeline(
            [
                column("c1", "Treatment", "V1", "Day 1"),
                column("eot", "Treatment", "EOT", "Day 85"),
                column("fu", "Follow-up", "FU", delay, "-7..+7 days"),
            ],
            [activity("Vitals", ["c1", "eot", "fu"])],
        )

    def test_after_the_named_instance(self, assembler, errors):
        assembler.execute([self._input()])
        t = assembler.timelines[0]
        timing = next(
            x
            for x in t.timings
            if x.relativeFromScheduledInstanceId == t.instances[2].id
        )
        assert timing.type.decode.startswith("After")
        assert timing.value == "P30D"
        assert timing.relativeToScheduledInstanceId == t.instances[1].id
        assert timing.valueLabel == "30 days after last dose"
        assert (timing.windowLower, timing.windowUpper) == ("P7D", "P7D")

    def test_the_anchor_is_unchanged(self, assembler, errors):
        assembler.execute([self._input()])
        t = assembler.timelines[0]
        anchor = next(x for x in t.timings if x.type.decode.startswith("Fixed"))
        assert anchor.relativeFromScheduledInstanceId == t.instances[0].id
        eot = next(
            x
            for x in t.timings
            if x.relativeFromScheduledInstanceId == t.instances[1].id
        )
        assert eot.value == "P84D"


class TestTimingFromTheStart:
    """Issue 92: a follow-up timeline entered on an event, its first visit a
    delay from that event."""

    @staticmethod
    def _follow_up():
        delay = {
            "text": "30 days after last dose",
            "value": 30,
            "unit": "days",
            "from": "start",
        }
        return timeline(
            [column("fu", "Follow-up", "FU", delay, "-7..+7 days")],
            [activity("Vitals", ["fu"])],
            type="follow_up",
        )

    def test_start_instance_then_the_visit(self, assembler, errors):
        assembler.execute([simple(), self._follow_up()])
        t = assembler.timelines[1]
        start, visit = t.instances[0], t.instances[1]
        assert start.encounterId is None and start.activityIds == []
        assert t.entryId == start.id
        timing = next(
            x for x in t.timings if x.relativeFromScheduledInstanceId == visit.id
        )
        assert timing.type.decode.startswith("After")
        assert timing.value == "P30D"
        assert timing.relativeToScheduledInstanceId == start.id
        assert (timing.windowLower, timing.windowUpper) == ("P7D", "P7D")
        anchor = next(
            x for x in t.timings if x.relativeFromScheduledInstanceId == start.id
        )
        assert anchor.type.decode.startswith("Fixed")
