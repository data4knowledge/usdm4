from simple_error_log.error_location import ErrorLocation
from simple_error_log.errors import Errors

from usdm4.ct.cdisc.library import Library as CTLibrary
from usdm4.rules.primitives import (
    STUDY_DESIGN_KLASSES,
    children,
    code_of,
    duplicate_values,
    ids_of,
)
from usdm4.rules.usdm_ref import unresolved_references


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

    def _add_failure(self, message: str, klass: str, attribute: str, path: str):
        location = ValidationLocation(
            self._rule, self._rule_text, klass, attribute, path
        )
        self._errors.add(message, location, self._rule, self._level)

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
            scope = data.parent_by_klass(instance["id"], scope_klasses)
            for attribute in attributes:
                for target_id in ids_of(instance, attribute):
                    target = data.instance_by_id(target_id) or {}
                    if (
                        target.get("instanceType") not in target_klasses
                        or data.parent_by_klass(target_id, scope_klasses) is not scope
                    ):
                        self._add_failure(
                            f"{attribute} {target_id!r} is not a {' or '.join(target_klasses)} within the same {' or '.join(scope_klasses)}",
                            klass,
                            attribute,
                            data.path_by_id(instance["id"]),
                        )
        return self._result()

    def _design_intervention_check(
        self, config: dict, klass: str, attribute: str
    ) -> bool:
        """Every intervention id in the attribute must be one that the study
        design around the instance refers to."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            design = data.parent_by_klass(instance["id"], STUDY_DESIGN_KLASSES)
            allowed = ids_of(design, "studyInterventionIds")
            for intervention_id in ids_of(instance, attribute):
                if intervention_id not in allowed:
                    self._add_failure(
                        f"Study intervention {intervention_id!r} is not referenced by the study design",
                        klass,
                        attribute,
                        data.path_by_id(instance["id"]),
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
                    data.path_by_id(instance["id"]),
                )
        return self._result()

    def _distinct_ids_check(self, config: dict, klass: str, attribute: str) -> bool:
        """The attribute must not hold the same id twice."""
        return self._distinct_check(
            config, klass, attribute, lambda instance: ids_of(instance, attribute)
        )

    def _distinct_codes_check(self, config: dict, klass: str, attribute: str) -> bool:
        """The attribute must not hold the same code twice. Codes are compared
        within a code system and version."""
        return self._distinct_check(
            config,
            klass,
            attribute,
            lambda instance: [
                (code.get("codeSystem"), code.get("codeSystemVersion"), code["code"])
                for code in children(instance, attribute)
                if code_of(code)
            ],
        )

    def _distinct_dates_check(self, config: dict, klass: str) -> bool:
        """No two ``dateValues`` may have the same type and share a scope."""
        data = config["data"]
        for instance in data.instances_by_klass(klass):
            keys = {
                date["id"]: _date_keys(date)
                for date in children(instance, "dateValues")
                if code_of(date.get("type"))
            }
            repeated = set(duplicate_values(k for ks in keys.values() for k in ks))
            for date_id, date_keys in keys.items():
                if date_keys & repeated:
                    self._add_failure(
                        f"{klass} has another date with the same type and geographic scope",
                        "GovernanceDate",
                        "type, geographicScopes",
                        data.path_by_id(date_id),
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
                        data.path_by_id(design["id"]),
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
                        data.path_by_id(design["id"]),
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
                    data.path_by_id(instance["id"]),
                )
        return self._result()

    def _ct_check(self, config: dict, klass: str, attribute: str) -> bool:
        """Validate that every ``klass.attribute`` value conforms to its codelist.

        Resolves the codelist via ``ct.klass_and_attribute`` (a None return
        → :class:`CTException`, which is the "rule registered against an
        unmapped attribute" config flaw), then delegates the per-value
        match to :meth:`Library.find_in_terms` — the single matching
        primitive that all CT-checking rules use. (``find_in_codelist``
        uses the same primitive after resolving a codelist_id.) Both
        entry points share matching semantics so there's no drift.

        Behaviour on empty terms: the resolved codelist with no terms is
        a config flaw, same shape as "codelist not loaded". Raise
        :class:`CTException` (the engine surfaces it as a per-rule
        EXCEPTION outcome). See ``feedback_missing_codelist_must_raise``.
        """
        data = config["data"]
        ct = config["ct"]
        codelist = ct.klass_and_attribute(klass, attribute)
        if codelist is None:
            raise self.CTException(
                f"Failed to find code list for '{klass}' and '{attribute}'"
            )
        terms = codelist.get("terms") or []
        if not terms:
            raise self.CTException(
                f"Codelist for '{klass}.{attribute}' is loaded but has no terms"
            )
        # Use the shared matching primitive directly with the resolved
        # terms — no need to round-trip through find_in_codelist (which
        # would re-resolve the codelist_id we already have).
        for instance in data.instances_by_klass(klass):
            if attribute not in instance:
                self._add_failure(
                    "Missing attribute",
                    klass,
                    attribute,
                    data.path_by_id(instance["id"]),
                )
                continue
            items = (
                instance[attribute]
                if isinstance(instance[attribute], list)
                else [instance[attribute]]
            )
            for item in items:
                # Skip null / non-dict entries — an optional Code attribute
                # that is absent or set to None is a legitimate empty value,
                # not an "invalid code". Also protects `"code" in item` from
                # TypeError when item isn't iterable.
                if not isinstance(item, dict):
                    continue
                # AliasCode-shaped attributes (blindingSchema, studyPhase,
                # etc.) carry the code/decode on `standardCode`, not
                # directly on the item. Dive into standardCode when
                # present; fall back to the item itself for plain Code.
                target = item
                if "standardCode" in item and isinstance(item["standardCode"], dict):
                    target = item["standardCode"]
                code = target.get("code")
                decode = target.get("decode")
                # Call the matching primitive via the Library class
                # (it's a @staticmethod, so no instance access needed).
                # Going through the class rather than ct lets existing
                # rule unit tests stub `ct` with a plain MagicMock —
                # they don't need to also stub find_in_terms.
                code_term, _ = (
                    CTLibrary.find_in_terms(terms, code, by="concept_id")
                    if code is not None
                    else (None, None)
                )
                decode_term, _ = (
                    CTLibrary.find_in_terms(terms, decode, by="any")
                    if decode is not None
                    else (None, None)
                )
                if decode_term is None and CTLibrary.is_former_name(
                    code_term or {}, decode, target.get("codeSystemVersion")
                ):
                    decode_term = code_term
                if code_term is None and decode_term is not None:
                    self._add_failure(
                        f"Invalid code '{code}', the code is not in the codelist",
                        klass,
                        attribute,
                        data.path_by_id(instance["id"]),
                    )
                elif code_term is not None and decode_term is None:
                    self._add_failure(
                        f"Invalid decode '{decode}', the decode is not in the codelist",
                        klass,
                        attribute,
                        data.path_by_id(instance["id"]),
                    )
                elif code_term is None and decode_term is None:
                    self._add_failure(
                        f"Invalid code and decode '{code}' and '{decode}', neither the code and decode are in the codelist",
                        klass,
                        attribute,
                        data.path_by_id(instance["id"]),
                    )
                elif code_term.get("conceptId") != decode_term.get("conceptId"):
                    # Pair mismatch — the code resolves to term A and the
                    # decode resolves to term B. The original index-based
                    # comparison is preserved as a conceptId comparison
                    # because find_in_terms returns the full term dict.
                    self._add_failure(
                        f"Invalid code and decode pair '{code}' and '{decode}', the code and decode do not match",
                        klass,
                        attribute,
                        data.path_by_id(instance["id"]),
                    )
        return self._result()
