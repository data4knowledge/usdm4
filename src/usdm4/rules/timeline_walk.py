"""The two orders that the encounter and epoch order rules compare, DDF00087 and
DDF00088 (issue 89): the chain of next ids and the main timeline walked in its
default order.

The timeline walk starts at the timeline's entry and follows
``defaultConditionId`` through activity AND decision instances. A decision whose
default leads back to an instance already walked is a loop (a repeating visit):
the walk leaves it by its first condition assignment not yet walked, so the
visits after the loop are reached. Revisiting an instance any other way is a
cycle.
"""

from usdm4.rules.primitives import children


def walk_chain(items: list[dict], first_id: str) -> tuple[list[str], bool]:
    """The ids met from the first item along ``nextId``, in order, and whether a
    cycle was found."""
    next_ids = {item["id"]: item.get("nextId") for item in items}
    order: list[str] = []
    current = first_id
    while current:
        if current in order:
            return order, True
        order.append(current)
        current = next_ids.get(current)
    return order, False


def walk_main_timeline(timeline: dict) -> tuple[list[dict], bool]:
    """The ScheduledActivityInstances met on the walk, in order, and whether
    a cycle was found."""
    by_id = {instance["id"]: instance for instance in children(timeline, "instances")}
    visited: set = set()
    walked: list[dict] = []
    current = timeline.get("entryId")
    while current in by_id:
        if current in visited:
            return walked, True
        visited.add(current)
        node = by_id[current]
        following = node.get("defaultConditionId")
        if node.get("instanceType") == "ScheduledDecisionInstance":
            if following is None or following in visited:
                forward = [
                    assignment["conditionTargetId"]
                    for assignment in children(node, "conditionAssignments")
                    if assignment["conditionTargetId"] not in visited
                ]
                following = forward[0] if forward else None
        else:
            walked.append(node)
        current = following
    return walked, False
