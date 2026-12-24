# prev/next on Activity defines the display walk (preorder) of the
# activity tree — a parent row is followed by its whole subtree, then
# the next parent, etc. Three sub-checks mirror CORE's three Issue
# predicates:
#
#   1. If an Activity has childIds, its own nextId must be one of
#      those childIds (stepping into the first child of the subtree).
#   2. If an Activity is a child (some parent has it in childIds),
#      its previousId must be within { parent.id, OTHER children of
#      that parent, and their deep descendants } for at least one of
#      its parents. Multi-parent activities satisfy the check if the
#      previousId is allowed under ANY parent's context (matches the
#      flattening CORE's JSONata does via `$pacts[...].[id,...].*`).
#   3. If an Activity's previousId resolves to an Activity with
#      childIds, this Activity must be one of those childIds.
#      (Reverse of Issue 1: caught from the child's perspective.)
from collections import defaultdict

from usdm4.rules.primitives import children, ids_of, study_designs
from usdm4.rules.rule_template import RuleTemplate


def _descendants(activity_id: str, children_map: dict, found: set | None = None) -> set:
    """All ids in the subtree under the activity. The activity itself is in it only
    when it is its own descendant."""
    found = set() if found is None else found
    for child in children_map.get(activity_id, []):
        if child not in found:
            found.add(child)
            _descendants(child, children_map, found)
    return found


class RuleDDF00161(RuleTemplate):
    """
    DDF00161: The ordering of activities (using the previous and next attributes) must include the parents (e.g. activities referring to children) preceding their children.

    Applies to: Activity
    Attributes: previousId, nextId
    """

    def __init__(self):
        super().__init__(
            "DDF00161",
            RuleTemplate.ERROR,
            "The ordering of activities (using the previous and next attributes) must include the parents (e.g. activities referring to children) preceding their children.",
        )

    def validate(self, config: dict) -> bool:
        for design in study_designs(config["data"]):
            self._check_design(config["data"], children(design, "activities"))
        return self._result()

    def _check_design(self, data, activities: list[dict]) -> None:
        children_map = {a["id"]: ids_of(a, "childIds") for a in activities}
        # An Activity can be a child of several parents, e.g. one shared by
        # different branches.
        parents_of: dict = defaultdict(list)
        for parent_id, child_ids in children_map.items():
            for child_id in child_ids:
                parents_of[child_id].append(parent_id)

        for activity in activities:
            aid = activity["id"]
            path = data.path_of(activity)
            child_ids = children_map[aid]
            prev_id = activity.get("previousId")
            next_id = activity.get("nextId")

            # Issue 1 — parent must step into a child via nextId
            if child_ids and next_id not in child_ids:
                self._add_failure(
                    f"Activity {aid!r} has childIds but its nextId {next_id!r} is not one of them",
                    "Activity",
                    "nextId, childIds",
                    path,
                )

            # Issue 2 — child's previousId must be in the allowed set for AT
            # LEAST one of its parents: the parent, or a descendant of it other
            # than the child itself.
            parents = parents_of.get(aid, [])
            allowed = set(parents).union(
                *(_descendants(parent_id, children_map) for parent_id in parents)
            ) - {aid}
            if parents and prev_id not in allowed:
                self._add_failure(
                    f"Activity {aid!r} is a child of {', '.join(parents)} "
                    f"but its previousId {prev_id!r} is neither a "
                    f"parent nor another descendant of a parent",
                    "Activity",
                    "previousId",
                    path,
                )

            # Issue 3 — if previousId is a parent (has children), we must be one
            # of them.
            prev_children = children_map.get(prev_id)
            if prev_children and aid not in prev_children:
                self._add_failure(
                    f"Activity {aid!r} has previousId {prev_id!r} which has its own childIds, but {aid!r} is not one of them",
                    "Activity",
                    "previousId",
                    path,
                )
