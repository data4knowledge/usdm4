# MANUAL: do not regenerate
#
# A category refers to the concepts of its child categories too, at any depth.
from usdm4.rules.primitives import ids_of
from usdm4.rules.rule_template import RuleTemplate


def _members(data, category_ids: list[str]) -> set[str]:
    """The concepts in these categories and in the categories below them."""
    members: set[str] = set()
    visited: set[str] = set()
    pending = list(category_ids)
    while pending:
        category_id = pending.pop()
        if category_id in visited:
            continue
        visited.add(category_id)
        category = data.instance_by_id(category_id) or {}
        members.update(ids_of(category, "memberIds"))
        pending.extend(ids_of(category, "childIds"))
    return members


class RuleDDF00076(RuleTemplate):
    """
    DDF00076: If a biomedical concept is referenced from an activity then it is not expected to be referenced as well by a biomedical concept category that is referenced from the same activity.

    Applies to: Activity, BiomedicalConceptCategory
    Attributes: biomedicalConceptIds, bcCategoryIds, childIds, memberIds
    """

    def __init__(self):
        super().__init__(
            "DDF00076",
            RuleTemplate.WARNING,
            "If a biomedical concept is referenced from an activity then it is not expected to be referenced as well by a biomedical concept category that is referenced from the same activity.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for activity in data.instances_by_klass("Activity"):
            direct = ids_of(activity, "biomedicalConceptIds")
            in_category = _members(data, ids_of(activity, "bcCategoryIds"))
            for concept_id in direct:
                if concept_id in in_category:
                    self._add_failure(
                        f"Biomedical concept {concept_id!r} is also referenced through a category",
                        "Activity",
                        "biomedicalConceptIds, bcCategoryIds",
                        data.path_by_id(activity["id"]),
                    )
        return self._result()
