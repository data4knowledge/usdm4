import re

from simple_error_log.error_location import ErrorLocation
from simple_error_log.errors import Errors

from usdm4.ct.cdisc.library import Library as CTLibrary
from usdm4.ct.cdisc.releases import CDISC
from usdm4.rules.primitives import (
    STUDY_DESIGN_KLASSES,
    children,
    code_of,
    duplicate_values,
    ids_of,
    is_specified,
    study_designs,
)
from usdm4.rules.schema.schema_validation import schema_errors
from usdm4.rules.timeline_walk import walk_chain, walk_main_timeline
from usdm4.rules.usdm_ref import unresolved_references
from usdm4.rules.xhtml_validation import get_validator


# An ISO 8601 duration. Only its last part may have a decimal.
_NUMBER = r"\d+(?:[.,]\d+)?"
DURATION = re.compile(
    rf"P(?=.)(?!.*[.,]\d+[A-Z]T?\d)"
    rf"(?:{_NUMBER}Y)?(?:{_NUMBER}M)?(?:{_NUMBER}D)?"
    rf"(?:T(?=.)(?:{_NUMBER}H)?(?:{_NUMBER}M)?(?:{_NUMBER}S)?)?"
    rf"|P{_NUMBER}W"
)


class ValidationLocation(ErrorLocation):
    def __init__(
        self, rule: str, rule_text: str, klass: str, attribute: str, path: str
    ):
        self.rule = rule
        self.rule_text = rule_text
        self.klass = klass
        self.attribute = attribute
        self.path = path

    def to_dict(self):
        return {
            "rule": self.rule,
            "rule_text": self.rule_text,
            "klass": self.klass,
            "attribute": self.attribute,
            "path": self.path,
        }

    @classmethod
    def headers(self):
        return ["rule", "rule_text", "klass", "attribute", "path"]

    def __str__(self):
        return f"{self.rule} [{self.rule_text}]: {self.klass}.{self.attribute} at {self.path}"


def _date_keys(date: dict) -> set[tuple]:
    """One key per geographic scope of a GovernanceDate: the type of the date, the
    type of the scope and the code of the country or region, if it has one."""
    return {
        (
            code_of(date["type"]),
            code_of(scope.get("type")),
            code_of((scope.get("code") or {}).get("standardCode")),
        )
        for scope in children(date, "geographicScopes") or [{}]
    }


def _codes(value: dict | list | None) -> list[dict]:
    """The codes in an attribute that holds a Code, an AliasCode or a list of
    them. An AliasCode carries its code in ``standardCode``."""
    codes = [
        item.get("standardCode") if item["instanceType"] == "AliasCode" else item
        for item in (value if isinstance(value, list) else [value])
        if item
    ]
    return [code for code in codes if code]


class RuleTemplate:
    """
    Base class for rule templates
    """

    ERROR = Errors.ERROR
    WARNING = Errors.WARNING

    class CTException(Exception):
        pass

    def __init__(self, rule: str, level: int, rule_text: str):
        self._errors = Errors()
        self._rule = rule
        self._level = level
        self._rule_text = rule_text

    def validate(self, config: dict) -> bool:
        raise NotImplementedError("rule is not implemented")

    def errors(self) -> Errors:
        return self._errors

    def _add_failure(
        self,
        message: str,
        klass: str,
        attribute: str,
        path: str,
        level: int | None = None,
    ):
        location = ValidationLocation(
            self._rule, self._rule_text, klass, attribute, path
        )
        self._errors.add(
            message, location, self._rule, self._level if level is None else level
        )

    def _result(self) -> bool:
        return self._errors.count() == 0

    def _same_scope_check(
        self,
        config: dict,
        klass: str,
        attributes: list[str],
        target_klasses: list[str],
        scope_klasses: list[str] = STUDY_DESIGN_KLASSES,
    ) -> bool:
        """Every id in the attributes must be an instance of one of the target
        classes, inside the same scope (by default the study design) as the
        instance that refers to it. An id that is not in the file fails."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            scope = data.nearest(instance, scope_klasses)
            for attribute in attributes:
                for target_id in ids_of(instance, attribute):
                    if not any(
                        target["instanceType"] in target_klasses
                        and data.nearest(target, scope_klasses) is scope
                        for target in data.instances_by_id(target_id)
                    ):
                        self._add_failure(
                            f"{attribute} {target_id!r} is not a {' or '.join(target_klasses)} within the same {' or '.join(scope_klasses)}",
                            klass,
                            attribute,
                            data.path_of(instance),
                        )
        return self._result()

    def _not_in_other_scope_check(
        self,
        config: dict,
        klass: str,
        attributes: list[str],
        scope_klasses: list[str],
    ) -> bool:
        """No id in the attributes may be an instance that is only inside another
        scope than the instance that refers to it. An id that is not in the file
        passes."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            scope = data.nearest(instance, scope_klasses)
            for attribute in attributes:
                for target_id in ids_of(instance, attribute):
                    scopes = [
                        data.nearest(target, scope_klasses)
                        for target in data.instances_by_id(target_id)
                    ]
                    if scopes and all(other is not scope for other in scopes):
                        self._add_failure(
                            f"{attribute} {target_id!r} is defined under a different {' or '.join(scope_klasses)}",
                            klass,
                            attribute,
                            data.path_of(instance),
                        )
        return self._result()

    def _unique_in_scope_check(
        self, config: dict, klass: str, attributes: list[str], scope_klasses: list[str]
    ) -> bool:
        """No two instances inside the same scope may have the same values in the
        attributes. Each one after the first is a finding."""
        data = config["data"]
        seen: set = set()
        for instance in data.instances_by_klass(klass):
            values = tuple(instance.get(attribute) for attribute in attributes)
            # By identity, since a faulty file may use the id of the scope twice
            key = (id(data.nearest(instance, scope_klasses)), values)
            if key in seen:
                self._add_failure(
                    f"Duplicate {', '.join(repr(value) for value in values)} within scope",
                    klass,
                    ", ".join(attributes),
                    data.path_of(instance),
                )
            seen.add(key)
        return self._result()

    def _target_klass_check(
        self, config: dict, klass: str, attribute: str, target_klasses: list[str]
    ) -> bool:
        """Every id in the attribute must be an instance of one of the target
        classes, anywhere in the file."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            for target_id in ids_of(instance, attribute):
                target = data.instance_by_id(target_id) or {}
                if target.get("instanceType") not in target_klasses:
                    self._add_failure(
                        f"{attribute} {target_id!r} is not a {' or '.join(target_klasses)}",
                        klass,
                        attribute,
                        data.path_of(instance),
                    )
        return self._result()

    def _design_intervention_check(
        self, config: dict, klass: str, attribute: str
    ) -> bool:
        """Every intervention id in the attribute must be one that the study
        design around the instance refers to."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            design = data.nearest(instance, STUDY_DESIGN_KLASSES)
            allowed = ids_of(design, "studyInterventionIds")
            for intervention_id in ids_of(instance, attribute):
                if intervention_id not in allowed:
                    self._add_failure(
                        f"Study intervention {intervention_id!r} is not referenced by the study design",
                        klass,
                        attribute,
                        data.path_of(instance),
                    )
        return self._result()

    def _distinct_check(self, config: dict, klass: str, attribute: str, key) -> bool:
        """No two entries of the attribute may have the same key. ``key`` returns
        the keys of an instance; the finding is on the instance."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            duplicates = duplicate_values(key(instance))
            if duplicates:
                self._add_failure(
                    f"Duplicate {attribute} entries: {duplicates!r}",
                    klass,
                    attribute,
                    data.path_of(instance),
                )
        return self._result()

    def _distinct_ids_check(self, config: dict, klass: str, attribute: str) -> bool:
        """The attribute must not hold the same id twice."""
        return self._distinct_check(
            config, klass, attribute, lambda instance: ids_of(instance, attribute)
        )

    def _distinct_codes_check(
        self, config: dict, klass: str, attribute: str, any_system: bool = False
    ) -> bool:
        """The attribute must not hold the same code twice. Codes are compared
        within a code system and version, unless any system will do."""
        identity = (
            ["code"] if any_system else ["codeSystem", "codeSystemVersion", "code"]
        )
        return self._distinct_check(
            config,
            klass,
            attribute,
            lambda instance: [
                tuple(code.get(name) for name in identity)
                for code in children(instance, attribute)
                if code_of(code)
            ],
        )

    def _distinct_dates_check(self, config: dict, klass: str) -> bool:
        """No two ``dateValues`` may have the same type and share a scope."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            dates = [
                (date, _date_keys(date))
                for date in children(instance, "dateValues")
                if code_of(date.get("type"))
            ]
            repeated = set(duplicate_values(key for _, keys in dates for key in keys))
            for date, keys in dates:
                if keys & repeated:
                    self._add_failure(
                        f"{klass} has another date with the same type and geographic scope",
                        "GovernanceDate",
                        "type, geographicScopes",
                        data.path_of(date),
                    )
        return self._result()

    def _exclusive_characteristics_check(
        self, config: dict, first: str, second: str
    ) -> bool:
        """A study design must not have both characteristics."""
        data = config["data"]
        for klass in STUDY_DESIGN_KLASSES:
            for design in data.instances_by_klass(klass):
                codes = {code_of(c) for c in children(design, "characteristics")}
                if {first, second} <= codes:
                    self._add_failure(
                        f"Incompatible codes {first} and {second} both present in characteristics",
                        klass,
                        "characteristics",
                        data.path_of(design),
                    )
        return self._result()

    def _design_klass_check(
        self, config: dict, study_types: list[str], expected: str
    ) -> bool:
        """A study design with one of the study types must be of the expected
        class."""
        data = config["data"]
        for klass in STUDY_DESIGN_KLASSES:
            for design in data.instances_by_klass(klass):
                study_type = code_of(design.get("studyType"))
                if klass != expected and study_type in study_types:
                    self._add_failure(
                        f"Study type {study_type} must use {expected}, not {klass}",
                        klass,
                        "studyType",
                        data.path_of(design),
                    )
        return self._result()

    def _reference_target_check(self, config: dict, klass: str, attribute: str) -> bool:
        """Every <usdm:ref> tag in the attribute must point at something."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            for problem in unresolved_references(instance.get(attribute), data):
                self._add_failure(
                    f"{klass} reference problem: {problem}",
                    klass,
                    attribute,
                    data.path_of(instance),
                )
        return self._result()

    def _schema_check(self, config: dict, keywords: set[str]) -> bool:
        """The file must match the USDM schema, as far as these JSON schema
        keywords go."""
        for error in schema_errors(config["data"].data):
            if error.keyword in keywords:
                self._add_failure(
                    error.message, error.klass, error.attribute, error.path
                )
        return self._result()

    def _duration_check(self, config: dict, klass: str, attribute: str) -> bool:
        """The attribute, when it has a value, must be an ISO 8601 duration that
        is not negative."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            value = instance.get(attribute)
            if value and not DURATION.fullmatch(str(value)):
                self._add_failure(
                    f"{value!r} is not a non-negative ISO 8601 duration",
                    klass,
                    attribute,
                    data.path_of(instance),
                )
        return self._result()

    def _population_or_cohorts_check(
        self, config: dict, attribute: str, required: bool
    ) -> bool:
        """The attribute must be on the study population or on all of its cohorts,
        and not on both. When it is on neither, that is a finding only if it is
        required."""
        data = config["data"]
        for population in data.instances_by_klass("StudyDesignPopulation"):
            cohorts = children(population, "cohorts")
            total = len(cohorts)
            count = sum(is_specified(cohort.get(attribute)) for cohort in cohorts)
            if is_specified(population.get(attribute)):
                problem = count > 0 and (
                    f"{attribute} is specified on the study population and on "
                    f"{count} of {total} cohort(s); specify it in one place only"
                )
            elif count == 0:
                problem = required and (
                    f"{attribute} is not specified on the study population and "
                    f"not specified on any of the {total} cohort(s); specify it "
                    f"on the study population or on all cohorts"
                )
            else:
                problem = count < total and (
                    f"{attribute} is specified on only {count} of {total} "
                    f"cohort(s); specify it on all cohorts or on the study "
                    f"population"
                )
            if problem:
                self._add_failure(
                    problem,
                    "StudyDesignPopulation",
                    attribute,
                    data.path_of(population),
                )
        return self._result()

    def _no_unit_check(self, config: dict, attribute: str, what: str) -> bool:
        """The planned number of a population or a cohort, a Quantity or a Range,
        must have no unit."""
        data = config["data"]
        for klass in ("StudyDesignPopulation", "StudyCohort"):
            for instance in data.instances_by_klass(klass):
                number = instance.get(attribute) or {}
                quantities = {
                    attribute: number,
                    f"{attribute}.minValue": number.get("minValue"),
                    f"{attribute}.maxValue": number.get("maxValue"),
                }
                for name, quantity in quantities.items():
                    if quantity and quantity.get("unit"):
                        self._add_failure(
                            f"{klass}.{name} has a unit; none expected for a {what}",
                            klass,
                            attribute,
                            data.path_of(instance),
                        )
        return self._result()

    def _section_display_check(
        self, config: dict, display: str, attribute: str
    ) -> bool:
        """A narrative content section displays the attribute if, and only if, it
        has a value."""
        data = config["data"]
        for item in data.instances_by_klass("NarrativeContent"):
            displayed = item.get(display) is True
            if displayed == bool(item.get(attribute)):
                continue
            present, missing = (
                (display, attribute) if displayed else (attribute, display)
            )
            self._add_failure(
                f"{present} is set but {missing} is missing",
                "NarrativeContent",
                f"{display}, {attribute}",
                data.path_of(item),
            )
        return self._result()

    def _xhtml_check(self, config: dict, klasses: list[str]) -> bool:
        """The text must be valid USDM-XHTML. One finding for each instance, with
        the first three errors."""
        data = config["data"]
        validator = get_validator()
        for klass in klasses:
            for instance in data.instances_by_klass(klass):
                errors = validator.validate(instance.get("text"))
                if not errors:
                    continue
                summary = "; ".join(
                    f"line {error.line}: {error.message[:160]}" for error in errors[:3]
                )
                if len(errors) > 3:
                    summary += f"; ... and {len(errors) - 3} more"
                self._add_failure(
                    f"{klass}.text is not valid USDM-XHTML — {summary}",
                    klass,
                    "text",
                    data.path_of(instance),
                )
        return self._result()

    def _timeline_order_check(
        self, config: dict, attribute: str, klass: str, reference: str
    ) -> bool:
        """The chain of next ids of the epochs or encounters of a study design
        must be in the order that the main timeline meets them. ``reference`` is
        the attribute of a scheduled activity instance that names one.

        Only those that the walk meets are compared, because one used only by
        another timeline cannot be on it. Several chain heads and a cycle in
        either walk are also findings."""
        data = config["data"]
        for design in study_designs(data):
            items = children(design, attribute)
            heads = [item["id"] for item in items if not item.get("previousId")]
            if not heads:
                continue
            path = data.path_of(design)
            if len(heads) > 1:
                self._add_failure(
                    f"StudyDesign has {len(heads)} {klass} chain heads (no previousId), expected 1",
                    klass,
                    "previousId",
                    path,
                )
            chain, has_cycle = walk_chain(items, heads[0])
            if has_cycle:
                self._add_failure(
                    f"Cycle detected while walking the {klass} nextId chain",
                    klass,
                    "nextId",
                    path,
                )
            ids = {item["id"] for item in items}
            for timeline in children(design, "scheduleTimelines"):
                if not timeline.get("mainTimeline"):
                    continue
                path = data.path_of(timeline)
                walked, has_cycle = walk_main_timeline(timeline)
                if has_cycle:
                    self._add_failure(
                        "Cycle detected while walking ScheduledActivityInstance defaultConditionId chain",
                        "ScheduledActivityInstance",
                        "defaultConditionId",
                        path,
                    )
                # Each one once, in the order first met
                met = list(dict.fromkeys(i.get(reference) for i in walked))
                met = [id for id in met if id in ids]
                expected = [id for id in chain if id in met]
                if expected != met:
                    self._add_failure(
                        f"{klass} prev/next order {expected} does not match order derived from SAI flow {met}",
                        klass,
                        "previousId, nextId",
                        path,
                    )
        return self._result()

    def _ct_check(self, config: dict, klass: str, attribute: str) -> bool:
        """Every code in the attribute must be a term of the codelist that the CT
        configuration gives it.

        An attribute with no codelist, or a codelist with no terms, is a fault in
        the configuration and raises :class:`CTException`, so it cannot pass
        unseen. An absent attribute is left to DDF00125.
        """
        data = config["data"]
        ct = config["ct"]
        codelist = ct.klass_and_attribute(klass, attribute)
        if codelist is None:
            raise self.CTException(
                f"Failed to find code list for '{klass}' and '{attribute}'"
            )
        if not codelist.get("terms"):
            raise self.CTException(
                f"Codelist for '{klass}.{attribute}' is loaded but has no terms"
            )
        for instance in data.instances_by_klass(klass):
            self._codes_check(
                config, instance, attribute, instance.get(attribute), codelist
            )
        return self._result()

    def _codes_check(
        self, config: dict, instance: dict, attribute: str, value, codelist: dict
    ) -> None:
        """The codes in the value must come from the codelist. A finding is on the
        attribute of the instance."""
        releases = config["ct"].release_dates()
        for code in _codes(value):
            problem = self._ct_problem(code, codelist, releases)
            if problem:
                message, level = problem
                self._add_failure(
                    message,
                    instance["instanceType"],
                    attribute,
                    config["data"].path_of(instance),
                    level,
                )

    def _ct_problem(
        self, code: dict, codelist: dict, releases: set[str]
    ) -> tuple[str, int] | None:
        """What is wrong with a code that must come from the codelist, and the level
        of the finding. A new term in an extensible codelist is allowed, so it is a
        warning."""
        value, decode = code.get("code"), code.get("decode")
        system, version = code.get("codeSystem"), code.get("codeSystemVersion")
        if system != CDISC:
            return f"Invalid code system '{system}', it must be {CDISC}", self._level
        if version not in releases:
            return (
                f"Invalid code system version '{version}', it is not a CDISC release",
                self._level,
            )
        terms = codelist["terms"]
        code_term, _ = CTLibrary.find_in_terms(terms, value, by="concept_id")
        decode_term, _ = CTLibrary.find_in_terms(terms, decode)
        if code_term and CTLibrary.is_former_name(code_term, decode, version):
            decode_term = code_term
        if not code_term and not decode_term:
            return (
                f"Invalid code and decode '{value}' and '{decode}', neither the code nor the decode is in the codelist",
                self.WARNING if CTLibrary.is_extensible(codelist) else self._level,
            )
        if not code_term:
            return (
                f"Invalid code '{value}', the code is not in the codelist",
                self._level,
            )
        if not decode_term:
            return (
                f"Invalid decode '{decode}', the decode is not in the codelist",
                self._unknown_name_level(value, decode),
            )
        if code_term["conceptId"] != decode_term["conceptId"]:
            return (
                f"Invalid code and decode pair '{value}' and '{decode}', the code and decode do not match",
                self._level,
            )
        return None

    def _unknown_name_level(self, value: str, decode: str | None) -> int:
        """The level of a finding on a code of the codelist with a name that is not
        in the codelist."""
        return self._level
