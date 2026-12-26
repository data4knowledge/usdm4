from typing import ClassVar

from simple_error_log.error_location import KlassMethodLocation
from simple_error_log.errors import Errors

from usdm4.api.alias_code import AliasCode
from usdm4.api.code import Code
from usdm4.builder.builder import Builder
from usdm4.ct import codes


class Encoder:
    """Turns the text of the input into codes: the labels in ``ct/codes.py``
    give the C-code, and the C-code gives the term."""

    MODULE = "usdm4.assembler.encoder.Encoder"

    # The labels the input may use, as (labels, C-code) pairs, for a caller
    # that has to put its own text into these terms.
    ARM_TYPE_MAP = codes.ARM_TYPE
    FREQUENCY_MAP = codes.FREQUENCY
    INTERVENTION_ROLE_MAP = codes.INTERVENTION_ROLE
    ROUTE_MAP = codes.ROUTE

    # Values that mean "nothing stated" for every 1.1.2 lookup.
    NOT_APPLICABLE: ClassVar[list] = ["NOT APPLICABLE", "N/A", "NA", "NONE"]

    def __init__(self, builder: Builder, errors: Errors):
        self._builder: Builder = builder
        self._errors: Errors = errors

    @staticmethod
    def phase_text_for_code(code: str) -> str | None:
        """The text that ``phase()`` reads as the trial phase ``code``, for a
        caller that holds the C-code and not the text; None when the code is
        not a trial phase."""
        return next((labels[0] for labels, c in codes.PHASE if c == code), None)

    def phase(self, text: str) -> AliasCode:
        phase = text
        for word in ["PHASE", "TRIAL"]:
            phase = phase.upper().replace(word, "").strip() if phase else ""
        location = KlassMethodLocation(self.MODULE, "phase")
        code = codes.code_for(codes.PHASE, phase)
        if code is None:
            self._errors.warning(f"Trial phase '{phase}' not decoded", location)
            code = codes.NOT_APPLICABLE
        else:
            self._errors.info(f"Trial phase '{phase}' decoded as '{code}'", location)
            if code not in codes.M11_TRIAL_PHASE_PTS:
                self._errors.warning(
                    f"Trial phase '{phase}' is not an M11 trial phase", location
                )
        return self._builder.alias_code(self._builder.cdisc_code(code))

    def document_status(self, text: str) -> Code:
        """Decode a document status label to a CDISC Code (codelist C188723)."""
        return self._lookup_code(
            text,
            codes.DOCUMENT_STATUS,
            codes.DRAFT,
            "document_status",
            "Document status",
        )

    def amendment_reason(self, reason_str: str):
        """Encode an amendment reason given as the bare value: a C217276
        term ("Change In Strategy"), "Other: <text>", or free text, which
        becomes Other with the text kept (GitHub 102)."""
        location = KlassMethodLocation(self.MODULE, "amendment_reason")
        text = reason_str.strip() if reason_str else ""
        code, other_reason = codes.code_for(codes.AMENDMENT_REASON, text.upper()), ""
        if code is None:
            code = codes.OTHER
            label, _, other_text = text.partition(":")
            if label.strip().upper() == "OTHER":
                other_reason = other_text.strip()
            elif text:
                other_reason = text
                self._errors.warning(
                    f"Unable to decode amendment reason '{text}'", location
                )
            else:
                other_reason = "No reason text found"
                self._errors.warning(
                    "Amendment reason not decoded, missing text", location
                )
        self._errors.info(f"Amendment reason '{text}' decoded as '{code}'", location)
        return {"code": self._builder.cdisc_code(code), "other_reason": other_reason}

    def intervention_model(self, text: str) -> Code:
        """Decode an intervention model label to a CDISC Code (codelist C99076).

        Accepts human-readable labels (Parallel, Crossover, Sequential,
        Factorial, Single Group). Empty or unknown input defaults to Parallel
        with a warning, matching how ``phase()`` degrades.
        """
        return self._lookup_code(
            text,
            codes.INTERVENTION_MODEL,
            codes.INTERVENTION_MODEL_DEFAULT,
            "intervention_model",
            "Intervention model",
        )

    def decodes_intervention_model(self, text: str) -> bool:
        """True when ``text`` resolves to a C99076 term.

        ``intervention_model()`` returns the default code for input it cannot
        decode, so a caller holding its return value cannot tell a decoded
        model from a defaulted one. This reads the same table and normalises
        the same way as ``_lookup_code``, so the two answers cannot drift.
        """
        value = text.upper().strip() if text else ""
        return codes.code_for(codes.INTERVENTION_MODEL, value) is not None

    def arm_type(self, text: str) -> Code:
        """Decode an arm type label to a CDISC Code (codelist C174222)."""
        return self._lookup_code(
            text,
            codes.ARM_TYPE,
            codes.ARM_TYPE_DEFAULT,
            "arm_type",
            "Arm type",
        )

    def intervention_type(self, text: str) -> Code:
        """Decode an intervention type label to a CDISC Code (codelist C99078)."""
        return self._lookup_code(
            text,
            codes.INTERVENTION_TYPE,
            codes.INTERVENTION_TYPE_DEFAULT,
            "intervention_type",
            "Intervention type",
        )

    def intervention_role(self, text: str) -> Code:
        """Decode an intervention role label to a CDISC Code (codelist C207417)."""
        return self._lookup_code(
            text,
            codes.INTERVENTION_ROLE,
            codes.INTERVENTION_ROLE_DEFAULT,
            "intervention_role",
            "Intervention role",
        )

    def objective_level(self, text: str) -> Code:
        """Decode an objective level label to a CDISC Code (codelist C188725).

        Accepts short labels (Primary / Secondary / Exploratory) and full
        decodes (e.g. "Trial Primary Objective"). Empty or unknown input
        defaults to the primary level with a warning, matching how the
        other MAP-based lookups degrade.
        """
        return self._lookup_code(
            text,
            codes.OBJECTIVE_LEVEL,
            codes.OBJECTIVE_LEVEL_DEFAULT,
            "objective_level",
            "Objective level",
        )

    def endpoint_level(self, text: str) -> Code:
        """Decode an endpoint level label to a CDISC Code (codelist C188726)."""
        return self._lookup_code(
            text,
            codes.ENDPOINT_LEVEL,
            codes.ENDPOINT_LEVEL_DEFAULT,
            "endpoint_level",
            "Endpoint level",
        )

    def age_unit(self, text: str) -> Code:
        """Decode an age unit label to a CDISC Code (codelist C66781)."""
        return self._lookup_code(
            text,
            codes.AGE_UNIT,
            codes.AGE_UNIT_DEFAULT,
            "age_unit",
            "Age unit",
        )

    def sex(self, text: str) -> Code:
        """Decode a sex label to a CDISC Code (codelist C66732).

        Accepts ``"MALE"`` / ``"FEMALE"`` (or ``"M"``/``"F"``). The encoder
        does not handle the composite ``"ALL"`` value — callers that need
        both sex codes should invoke this method twice.
        """
        return self._lookup_code(
            text,
            codes.SEX,
            codes.SEX_DEFAULT,
            "sex",
            "Sex",
        )

    def sourcing(self, text: str) -> Code | None:
        """Decode a product sourcing label to a Code (codelist C215483).

        ``codes.SOURCING`` (printed short forms such as Central, Local) first,
        then the full code list. Text that matches neither stores no
        sourcing, with a warning (GitHub 96).
        """
        if not text:
            return None
        return self._lookup_ct(
            text, codes.SOURCING, "C215483", "Indicator", "sourcing", "Sourcing"
        )

    def route(self, text: str) -> AliasCode | None:
        """Decode a route-of-administration label to an AliasCode (codelist C66729).

        ``codes.ROUTE`` (abbreviations such as PO, IV) first, then the full code
        list. Text that matches neither stores no route, with a warning: a
        route the protocol does not state is never recorded (GitHub 96).
        """
        code = self._lookup_ct(
            text,
            codes.ROUTE,
            "C66729",
            "Route of Administration",
            "route",
            "Route of administration",
        )
        return self._builder.alias_code(code) if code is not None else None

    def frequency(self, text: str) -> AliasCode | None:
        """Decode a frequency label to an AliasCode (codelist C71113), as
        ``route`` (GitHub 96): no default."""
        code = self._lookup_ct(
            text, codes.FREQUENCY, "C71113", "", "frequency", "Frequency"
        )
        return self._builder.alias_code(code) if code is not None else None

    def ct_term(self, codelist_id: str, text: str, suffix: str = "") -> Code | None:
        """The ``codelist_id`` term ``text`` names, ignoring case and spacing:
        its concept id, preferred term, submission value, a synonym, or the
        preferred term without its class ``suffix`` ("Transdermal" for
        "Transdermal Route of Administration"). None when no term matches."""
        value = self._normalise_ct(text)
        if not value:
            return None
        codelist = self._builder.codelist(codelist_id) or {}
        suffix_key = self._normalise_ct(suffix)
        for term in codelist.get("terms", []):
            names = [
                term.get("conceptId"),
                term.get("preferredTerm"),
                term.get("submissionValue"),
            ]
            names += list(term.get("synonyms") or [])
            preferred = self._normalise_ct(term.get("preferredTerm"))
            if suffix_key and preferred.endswith(" " + suffix_key):
                names.append(preferred[: -len(suffix_key) - 1])
            if value in {self._normalise_ct(n) for n in names if n}:
                return self._builder.cdisc_code(term["conceptId"])
        return None

    @staticmethod
    def _normalise_ct(text) -> str:
        return " ".join(str(text).upper().split()) if text else ""

    def _lookup_ct(
        self,
        text: str,
        table: codes.LabelTable,
        codelist_id: str,
        suffix: str,
        method_name: str,
        label: str,
    ) -> Code | None:
        """``table`` first, then the full code list; no default."""
        code = self._decode(self._normalise(text), table, method_name, label)
        if code is not None:
            return code
        location = KlassMethodLocation(self.MODULE, method_name)
        code = self.ct_term(codelist_id, text, suffix)
        if code is not None:
            self._errors.info(
                f"{label} '{text}' decoded from {codelist_id} as '{code.code}'",
                location=location,
            )
            return code
        self._errors.warning(
            f"{label} '{text}' not decoded; none recorded", location=location
        )
        return None

    def site_distribution(self, text: str | None) -> Code | None:
        """M11 Site Distribution -> StudyDesign characteristic (C207416)."""
        return self._lookup_optional(
            text, codes.SITE_DISTRIBUTION, "site_distribution", "Site distribution"
        )

    def site_geographic_scope(self, text: str | None) -> Code | None:
        """M11 Site Geographic Scope -> StudyDesign characteristic (C207416)."""
        return self._lookup_optional(
            text,
            codes.SITE_GEOGRAPHIC_SCOPE,
            "site_geographic_scope",
            "Site geographic scope",
        )

    def intervention_assignment_term(self, text: str | None) -> Code | None:
        """M11 Intervention Assignment Method -> its C217280 term (GitHub 98).

        ``None`` for anything else, silently:
        ``intervention_assignment_method`` warns on the same text.
        """
        code = codes.code_for(
            codes.INTERVENTION_ASSIGNMENT_TERM, self._normalise_label(text)
        )
        return self._builder.cdisc_code(code) if code else None

    def assignment_is_stratified(self, text: str | None) -> bool:
        """True when the method text itself says stratified."""
        return self._normalise_label(text) in codes.STRATIFIED_ASSIGNMENT

    def intervention_assignment_method(
        self, text: str | None, stratified: bool = False
    ) -> Code | None:
        """M11 Intervention Assignment Method -> StudyDesign characteristic.

        Randomisation has a characteristic (C46079, or C147145 when
        stratified, by the text or by ``stratified``). M11's other terms have
        none and return ``None`` with an info message, not a warning: the
        caller stated them correctly.
        """
        if self._normalise_label(text) in codes.INTERVENTION_ASSIGNMENT_NO_CODE:
            self._errors.info(
                f"Intervention assignment method '{text}' has no USDM characteristic",
                location=KlassMethodLocation(
                    self.MODULE, "intervention_assignment_method"
                ),
            )
            return None
        code = self._lookup_optional(
            text,
            codes.INTERVENTION_ASSIGNMENT_METHOD,
            "intervention_assignment_method",
            "Intervention assignment method",
        )
        if stratified and code is not None and code.code == codes.RANDOMISED:
            return self._builder.cdisc_code(codes.STRATIFIED_RANDOMISATION)
        return code

    def control_type(self, text: str | None) -> Code | None:
        """M11 Control Type (C217279) -> StudyDesign extension CT_EXT_URL."""
        return self._lookup_optional(
            text, codes.CONTROL_TYPE, "control_type", "Control type"
        )

    def safety_event_type(self, text: str) -> tuple[Code, str]:
        """M11 9.2 Event Type -> its C217287 term and the other event type.

        A term matches ignoring case and a trailing full stop and has no other
        event type. Any other text is Other (C17649) with the text as the
        other event type (GitHub 109).
        """
        value = text.strip()
        code = self.ct_term("C217287", value.rstrip(".").strip())
        if code is not None:
            return code, ""
        return self._builder.cdisc_code(codes.OTHER), value

    def blinding_schema(self, text: str | None) -> AliasCode | None:
        """M11 Trial Blind Schema -> InterventionalStudyDesign.blindingSchema."""
        code = self._lookup_optional(
            text, codes.BLINDING_SCHEMA, "blinding_schema", "Blinding schema"
        )
        return self._builder.alias_code(code) if code else None

    def blinded_role(self, text: str | None) -> Code | None:
        """M11 Blinded Role -> StudyRole.code (C215480)."""
        return self._lookup_optional(
            text, codes.BLINDED_ROLE, "blinded_role", "Blinded role"
        )

    def independent_committee(self, text: str | None) -> Code | None:
        """M11 Independent Committee Name -> StudyRole.code (C215480)."""
        return self._lookup_optional(
            text,
            codes.INDEPENDENT_COMMITTEE,
            "independent_committee",
            "Independent committee",
        )

    @staticmethod
    def _normalise(text: str | None) -> str:
        return text.upper().strip() if text else ""

    @staticmethod
    def _normalise_label(text: str | None) -> str:
        if not text:
            return ""
        value = str(text).upper().replace("-", " ").replace("_", " ")
        value = " ".join(value.split())
        return value.rstrip(".").strip()

    def not_applicable(self, text: str | None) -> bool:
        """True when the text says that there is nothing to state."""
        return self._normalise_label(text) in self.NOT_APPLICABLE

    def _decode(
        self, value: str, table: codes.LabelTable, method_name: str, label: str
    ) -> Code | None:
        """The code ``table`` has for ``value``, or None."""
        code = codes.code_for(table, value)
        if code is None:
            return None
        self._errors.info(
            f"{label} '{value}' decoded as '{code}'",
            location=KlassMethodLocation(self.MODULE, method_name),
        )
        return self._builder.cdisc_code(code)

    def _lookup_optional(
        self,
        text: str | None,
        table: codes.LabelTable,
        method_name: str,
        label: str,
    ) -> Code | None:
        """Lookup with no default: empty or "not applicable" input returns
        ``None`` silently; input the table does not know returns ``None``
        with a warning."""
        value = self._normalise_label(text)
        if not value or self.not_applicable(value):
            return None
        code = self._decode(value, table, method_name, label)
        if code is None:
            self._errors.warning(
                f"{label} '{text}' not decoded; no code recorded",
                location=KlassMethodLocation(self.MODULE, method_name),
            )
        return code

    def _lookup_code(
        self,
        text: str,
        table: codes.LabelTable,
        default: str,
        method_name: str,
        label: str,
    ) -> Code:
        """Lookup with a default: empty input, or input the table does not
        know, takes the C-code ``default``, with a warning."""
        value = self._normalise(text)
        code = self._decode(value, table, method_name, label)
        if code is None:
            code = self._builder.cdisc_code(default)
            self._errors.warning(
                f"{label} '{value}' not decoded; defaulting to '{code.decode}'",
                location=KlassMethodLocation(self.MODULE, method_name),
            )
        return code
