"""Items of a list that are linked by ``previousId`` and ``nextId``."""

from .api_base_model import ApiBaseModelWithId


def first_in_chain(items: list[ApiBaseModelWithId]) -> ApiBaseModelWithId | None:
    """The item the chain starts at. An item on its own has no links and is
    the whole chain."""
    if len(items) == 1:
        return items[0]
    return next((x for x in items if not x.previousId and x.nextId), None)


def in_chain_order(items: list[ApiBaseModelWithId]) -> list[ApiBaseModelWithId]:
    """The items from the first to the last. The walk ends at a link that leads
    nowhere, or back to an item already met."""
    by_id = {x.id: x for x in items}
    ordered = {}
    item = first_in_chain(items)
    while item and item.id not in ordered:
        ordered[item.id] = item
        item = by_id.get(item.nextId)
    return list(ordered.values())
