"""
Assembler for creating StudyAmendment objects from input data.

This module processes amendment data and constructs USDM4-compliant StudyAmendment
objects including reasons, enrollment information, and geographic scopes.
"""

import re
from collections.abc import Sequence
from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.schema.amendments_schema import (
    AmendmentChange,
    AmendmentEnrollment,
    AmendmentImpact,
    AmendmentReasons,
    AmendmentScope,
    AmendmentsInput,
    PriorAmendmentInput,
    SubstantialChange,
)
from usdm4.builder.builder import Builder
from usdm4.api.quantity_range import Quantity
from usdm4.api.population_definition import StudyCohort
from usdm4.api.geographic_scope import GeographicScope
from usdm4.api.subject_enrollment import SubjectEnrollment
from usdm4.api.study_amendment_reason import StudyAmendmentReason
from usdm4.api.study_amendment import StudyAmendment, SI_EXT_URL
from usdm4.api.study_amendment_impact import StudyAmendmentImpact
from usdm4.api.study_change import StudyChange
from usdm4.api.document_content_reference import DocumentContentReference
from usdm4.api.study_definition_document import StudyDefinitionDocument
from usdm4.api.extension import ExtensionAttribute
from usdm4.api.governance_date import GovernanceDate


class AmendmentsAssembler(BaseAssembler):
    """
    Assembler that creates StudyAmendment objects from structured input data.

    Handles the creation of amendments including their reasons, enrollment data,
    and geographic scope information. Supports global, country-specific, and
    region-specific scopes.
    """

    MODULE = "usdm4.assembler.amendments_assembler.AmendmentsAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the AmendmentsAssembler.

        Args:
            builder: The Builder instance for creating USDM4 objects.
            errors: The Errors instance for logging errors and information.
        """
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self.clear()

    def clear(self):
        """Reset the assembler state by clearing the amendments."""
        self._amendment = None
        self._prior_amendments = []
        self._prior_amendments_location = None
        self._section_titles = None
        self._document = None
        self._cohorts: Sequence[StudyCohort] = ()

    def execute(
        self,
        data: AmendmentsInput,
        document: StudyDefinitionDocument | None,
        cohorts: Sequence[StudyCohort] = (),
    ) -> None:
        """
        Create the current amendment and the prior amendments.

        Any exceptions during processing are caught and logged.

        Args:
            data: The validated amendments input.
            document: The protocol document that the changed sections refer to.
            cohorts: The study's cohorts, which an enrollment may be for.
        """
        try:
            self._document = document
            self._cohorts = cohorts
            self._prior_amendments_location = (
                data.prior_amendments_location.strip() or None
            )
            self._prior_amendments = self._create_prior_amendments(
                data.prior_amendments
            )
            previous = self._prior_amendments[0] if self._prior_amendments else None
            self._amendment = self._create_amendment(
                data, previous.id if previous else None
            )
        except Exception as e:
            location = KlassMethodLocation(self.MODULE, "execute")
            self._errors.exception("Failed during creation of amendments", e, location)

    @property
    def amendment(self) -> StudyAmendment:
        """
        Get the created StudyAmendment object.

        Returns:
            The StudyAmendment object created by the last execute() call,
            or None if no amendment was created.
        """
        return self._amendment

    @property
    def prior_amendments_location(self) -> str | None:
        """Where the prior amendments' Overview of Changes can be found, or
        None (M11 12.3 "specify alternative location", GitHub 114)."""
        return self._prior_amendments_location

    @property
    def amendments(self) -> list[StudyAmendment]:
        """The current amendment then the prior amendments, most recent first
        (GitHub 112); the current amendment's previousId is the most recent
        prior one, each prior one's the next older."""
        return ([self._amendment] if self._amendment else []) + self._prior_amendments

    @staticmethod
    def _created(items: list) -> list:
        """The objects that were built: the builder gives None for one that
        failed, and logs why."""
        return [item for item in items if item is not None]

    def _create_amendment(
        self, data: AmendmentsInput, previous_id: str | None = None
    ) -> StudyAmendment | None:
        """
        Create the current StudyAmendment.

        Args:
            data: The validated amendments input.
            previous_id: The id of the most recent prior amendment, if any.

        Returns:
            A StudyAmendment object, or None if creation fails.
        """
        try:
            self._errors.info(f"Amendment assembler source data {data}")
            primary, secondary = self._create_reasons(data.reasons)
            geo_scopes, site_scopes = self._create_scopes(data.scope)
            params = {
                "name": "AMENDMENT 1",
                "number": data.identifier,
                "summary": data.summary,
                "impacts": self._create_impacts(data.impact),
                "primaryReason": primary,
                "secondaryReasons": secondary,
                # No enrollment stated: no SubjectEnrollment (GitHub 105).
                "enrollments": self._create_enrollments(data.enrollment, data.scope),
                "geographicScopes": geo_scopes,
                "changes": self._create_changes(data.changes),
                "extensionAttributes": self._created([site_scopes]),
                "previousId": previous_id,
            }
            return self._builder.create(StudyAmendment, params)
        except Exception as e:
            location = KlassMethodLocation(self.MODULE, "execute")
            self._errors.exception("Failed during creation of amendments", e, location)
            return None

    # M11 12.3 states no reason or scope for a prior amendment; USDM requires
    # both (Dave, 2026-12-03, GitHub 112).
    PRIOR_REASON = "Other: Not in source document"

    def _create_prior_amendments(
        self, prior: list[PriorAmendmentInput]
    ) -> list[StudyAmendment]:
        """One StudyAmendment per prior amendment (M11 12.3, GitHub 112), most
        recent first, each pointing at the next older one by previousId. An
        item with no identifier is left out with a warning."""
        items = [item for item in prior if self._has_identifier(item)]
        results = []
        previous = None
        for index, item in reversed(list(enumerate(items))):
            amendment = self._create_prior_amendment(
                item, index, previous.id if previous else None
            )
            if amendment is None:
                continue
            results.insert(0, amendment)
            previous = amendment
        return results

    def _has_identifier(self, item: PriorAmendmentInput) -> bool:
        if item.identifier.strip():
            return True
        self._errors.warning(
            f"Prior amendment with no identifier left out: {item}",
            KlassMethodLocation(self.MODULE, "_create_prior_amendments"),
        )
        return False

    def _create_prior_amendment(
        self, item: PriorAmendmentInput, index: int, previous_id: str | None
    ) -> StudyAmendment | None:
        try:
            scope = self._global_scope()
            # M11 12.3 gives no scope, so an enrollment for no cohort is global.
            enrollments = self._create_enrollments(
                item.enrollment, None, f"PRIOR-{index + 1}-"
            )
            date = self._prior_approval_date(item.approval_date, index)
            params = {
                "name": f"PRIOR AMENDMENT {index + 1}",
                "number": item.identifier.strip(),
                "summary": "",
                "primaryReason": self._create_reason(self.PRIOR_REASON),
                "secondaryReasons": [],
                "impacts": [],
                "enrollments": enrollments,
                "geographicScopes": self._created([scope]),
                "dateValues": self._created([date]),
                "changes": self._create_changes(item.changes, f"PRIOR_{index + 1}_"),
                "previousId": previous_id,
            }
            return self._builder.create(StudyAmendment, params)
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of prior amendment '{item.identifier}'",
                e,
                KlassMethodLocation(self.MODULE, "_create_prior_amendment"),
            )
            return None

    def _prior_approval_date(self, text: str, index: int) -> GovernanceDate | None:
        """The sponsor approval date as a GovernanceDate, type Approval Date,
        global, as the version's sponsor approval date; none when it does not
        parse (the encoder warns)."""
        value = self._encoder.to_date(text)
        if value is None:
            return None
        scope = self._global_scope()
        return self._builder.create(
            GovernanceDate,
            {
                "name": f"PRIOR-AMENDMENT-{index + 1}-APPROVAL-DATE",
                "type": self._builder.cdisc_code("C71476", "Approval Date"),
                "dateValue": value,
                "geographicScopes": self._created([scope]),
            },
        )

    def _create_reason(self, text: str) -> StudyAmendmentReason | None:
        a_reason = self._encoder.amendment_reason(text)
        a_reason["otherReason"] = a_reason.pop("other_reason")
        return self._builder.create(StudyAmendmentReason, a_reason)

    def _create_reasons(
        self, reasons: AmendmentReasons
    ) -> tuple[StudyAmendmentReason | None, list[StudyAmendmentReason]]:
        """The primary reason and the secondary reasons.

        The primary is always built, because USDM requires it: with none
        stated the encoder gives "Other". A secondary is optional and may
        repeat (GitHub 99): one for each value stated, in order. None is made
        up, because an "Other" beside a primary "Other" breaks DDF00256.
        """
        primary = self._create_reason(reasons.primary)
        secondary = reasons.secondary
        texts = [secondary] if isinstance(secondary, str) else secondary
        return primary, self._created(
            [self._create_reason(text) for text in texts if text]
        )

    def _create_changes(
        self, changes: list[AmendmentChange], prefix: str = ""
    ) -> list[StudyChange]:
        return self._created(
            [
                self._create_change(change, f"{prefix}CHANGE_{index + 1}")
                for index, change in enumerate(changes)
            ]
        )

    def _create_change(self, change: AmendmentChange, name: str) -> StudyChange | None:
        sections = self._extract_section_number_and_title(change.section)
        return self._builder.create(
            StudyChange,
            {
                "name": name,
                "summary": change.description.strip(),
                "rationale": change.rationale.strip(),
                "changedSections": sections,
            },
        )

    # The C217272 section value set has two members with no section
    # number: the Title Page and the Amendment Details section. An
    # amendment change may legitimately point at either, so recognise
    # them by name and store them with an empty sectionNumber rather
    # than discarding the reference.
    NAMED_SECTIONS = {
        "title page": "Title Page",
        "amendment details": "Amendment Details",
    }

    def _extract_section_number_and_title(
        self, text: str
    ) -> list[DocumentContentReference]:
        results = []
        for line in text.strip().split("\n"):
            for number, title in self._parse_section_line(line):
                title = self._section_title(number, title)
                params = {
                    "sectionNumber": number,
                    "sectionTitle": title,
                    "appliesToId": self._document.id,
                }
                ref = self._builder.create(DocumentContentReference, params)
                if ref:
                    results.append(ref)
                    self._errors.info(
                        f"Extracted section ref from '{line}' -> {params}",
                        KlassMethodLocation(
                            self.MODULE, "_extract_section_number_and_title"
                        ),
                    )
        return results

    # ICH M11 section codelist: Section # and Name of Change takes its value
    # from it, so a section's title is the codelist's title for its number.
    SECTION_CODELIST = "C217272"

    def _section_title(self, number: str, title: str) -> str:
        """The C217272 title for a section number, correcting the title the
        document wrote ("Synopsis" -> "Protocol Synopsis"). A number not in
        the codelist keeps the document's title and is logged: it has no
        conformant value. Named sections (no number) are already the
        codelist's names."""
        if not number:
            return title
        titles = self._codelist_section_titles()
        if number in titles:
            return titles[number]
        self._errors.warning(
            f"Section {number} is not in the ICH M11 section codelist {self.SECTION_CODELIST}; "
            f"title kept as written ('{title}')",
            KlassMethodLocation(self.MODULE, "_section_title"),
        )
        return title

    def _codelist_section_titles(self) -> dict[str, str]:
        """``{section number: title}`` from the C217272 preferred terms
        ("1.1 Protocol Synopsis"), read once per assembler. Empty, with an
        error logged, when the codelist is not loaded."""
        if self._section_titles is None:
            self._section_titles = {}
            codelist = self._builder.codelist(self.SECTION_CODELIST)
            if not codelist:
                self._errors.error(
                    f"ICH M11 section codelist {self.SECTION_CODELIST} not loaded; "
                    "changed-section titles kept as written",
                    KlassMethodLocation(self.MODULE, "_codelist_section_titles"),
                )
            for term in (codelist or {}).get("terms") or []:
                match = re.match(
                    r"^(\d+(?:\.\d+)*)\s+(.+)$", term.get("preferredTerm") or ""
                )
                if match:
                    self._section_titles[match.group(1)] = match.group(2).strip()
        return self._section_titles

    def _parse_section_line(self, line) -> list[tuple[str, str]]:
        """Parse one section-reference line into (number, title) pairs.

        A change row may cite several sections at once, written either on
        separate lines or as a single plural list ("Sections 3.1, 4.1 and
        6.1"). A plural list with no per-section titles expands to one
        reference per number. A singular line keeps its trailing title.
        The two non-numbered C217272 members (Title Page, Amendment
        Details) are matched by name. Unparseable lines are logged and
        dropped.
        """
        stripped = line.strip()
        if not stripped:
            return []
        plural = re.match(r"(?i)^sections\b", stripped)
        body = re.sub(r"(?i)^(?:new\s+)?sections?\b[\s:]*", "", stripped).strip()
        parts = [p for p in re.split(r"\s*(?:,|\band\b)\s*", body) if p]
        if (
            (plural or len(parts) > 1)
            and parts
            and all(re.fullmatch(r"\d+(?:\.\d+)*", p) for p in parts)
        ):
            return [(p, "") for p in parts]
        match = re.match(r"^(?:Section\s+)?(\d+(?:\.\d+)*),?\s*(.*)$", stripped)
        if match:
            return [(match.group(1), match.group(2))]
        if stripped.lower() in self.NAMED_SECTIONS:
            return [("", self.NAMED_SECTIONS[stripped.lower()])]
        self._errors.error(
            f"Failed to extract section ref from '{line}'",
            KlassMethodLocation(self.MODULE, "_extract_section_number_and_title"),
        )
        return []

    def _create_impacts(self, impact: AmendmentImpact) -> list[StudyAmendmentImpact]:
        """One StudyAmendmentImpact for each of the four M11 impact areas."""
        subject = impact.safety_and_rights
        data = impact.reliability_and_robustness
        return self._created(
            [
                self._create_impact("C215665", "Study Subject Safety", subject.safety),
                self._create_impact("C215666", "Study Subject Rights", subject.rights),
                self._create_impact(
                    "C215667", "Study Data Reliability", data.reliability
                ),
                self._create_impact(
                    "C215668", "Study Data Robustness", data.robustness
                ),
            ]
        )

    def _create_impact(
        self, code: str, decode: str, change: SubstantialChange
    ) -> StudyAmendmentImpact | None:
        return self._builder.create(
            StudyAmendmentImpact,
            {
                "text": change.reason,
                "isSubstantial": change.substantial,
                "type": self._builder.cdisc_code(code, decode),
            },
        )

    # The ways an enrollment's unit says that it is a percentage.
    PERCENTAGE_UNITS = ("%", "percent", "percentage")

    def _create_enrollments(
        self,
        enrollments: list[AmendmentEnrollment],
        scope: AmendmentScope | None,
        prefix: str = "",
    ) -> list[SubjectEnrollment]:
        """One SubjectEnrollment per enrollment stated: a single one, or one
        for each cohort."""
        return self._created(
            [
                self._create_enrollment(
                    enrollment,
                    scope,
                    f"{prefix}ENROLLMENT" + (f"-{index + 1}" if index else ""),
                )
                for index, enrollment in enumerate(enrollments)
            ]
        )

    def _create_enrollment(
        self,
        enrollment: AmendmentEnrollment,
        scope: AmendmentScope | None,
        name: str = "ENROLLMENT",
    ) -> SubjectEnrollment | None:
        """
        Create the SubjectEnrollment of an amendment.

        Args:
            enrollment: The enrollment stated.
            scope: The amendment's scope, which the enrollment follows
                when it is not for a cohort.
            name: The name for the SubjectEnrollment.

        Returns:
            A SubjectEnrollment object, or None when its value is not a number
            (with a warning) or creation fails: never a quantity of 0 the
            protocol did not state (GitHub 105, 115).
        """
        try:
            percentage = enrollment.unit in self.PERCENTAGE_UNITS
            value = self._enrollment_value(enrollment.value, percentage)
            if value is None:
                self._errors.warning(
                    f"{name} '{enrollment.value}' is not a number; "
                    "no enrollment recorded",
                    KlassMethodLocation(self.MODULE, "_create_enrollment"),
                )
                return None
            enrolled_in = self._enrolled_in(enrollment, scope)
            unit = None
            if percentage:
                unit = self._builder.alias_code(
                    self._builder.cdisc_code("C25613", "Percentage")
                )
            quantity = self._builder.create(Quantity, {"value": value, "unit": unit})
            params = {
                "name": name,
                **enrolled_in,
                "quantity": quantity,
            }
            return self._builder.create(SubjectEnrollment, params)
        except Exception as e:
            location = KlassMethodLocation(self.MODULE, "_create_enrollment")
            self._errors.exception("Failed during creation of enrollments", e, location)
            return None

    def _enrolled_in(
        self, enrollment: AmendmentEnrollment, scope: AmendmentScope | None
    ) -> dict:
        """What the enrollment is for: exactly one of a cohort and a
        geographic scope (DDF00195). A cohort that is not found falls back to
        the scope, with a warning."""
        cohort = self._enrolled_cohort(enrollment.cohort)
        if cohort is not None:
            return {"forStudyCohortId": cohort.id}
        return {"forGeographicScope": self._enrollment_geographic_scope(scope)}

    def _enrolled_cohort(self, text: str) -> StudyCohort | None:
        """The cohort of that name. Designs may each have a cohort of the same
        name, and then it says nothing about which is meant."""
        if not text.strip():
            return None
        name = self._label_to_name(text)
        found = [cohort for cohort in self._cohorts if cohort.name == name]
        if len(found) == 1:
            return found[0]
        self._errors.warning(
            f"Enrollment cohort '{text}' matches {len(found)} of the study's "
            f"cohorts, not one; recorded for the amendment's scope instead.",
            KlassMethodLocation(self.MODULE, "_enrolled_cohort"),
        )
        return None

    def _enrollment_geographic_scope(
        self, scope: AmendmentScope | None
    ) -> GeographicScope | None:
        """Build the single GeographicScope for an amendment enrollment.

        Of the ICH M11 enrollment scope descriptions (Globally / Locally /
        By Cohort, codelist C217275) the first two are not authored
        independently: they are determined by the amendment scope, so they
        are derived from that. Country and region both render as "Locally";
        the rendering layer applies that wording from this type, it is not
        stored here.

        A non-global scope needs an area code (DDF00261), so it is the first
        country that resolves, else the first region. The unparsed ``unknown``
        names are tried as well, because a bare "France" arrives there.

        Known gap: a purely site-scoped amendment has no area code, so it
        falls back to global with a warning.
        """
        if scope is None or scope.global_:
            return self._global_scope()
        for area_scope, texts in (
            (self._country_scope, scope.countries + scope.unknown),
            (self._region_scope, scope.regions + scope.unknown),
        ):
            for text in texts:
                if found := area_scope(text):
                    return found
        self._errors.warning(
            "Non-global amendment scope had no resolvable country/region "
            f"for enrollment scope; defaulting to global. scope={scope}",
            KlassMethodLocation(self.MODULE, "_enrollment_geographic_scope"),
        )
        return self._global_scope()

    @staticmethod
    def _enrollment_value(
        item: int | float | str, percentage: bool
    ) -> int | float | None:
        """The enrollment as a number (GitHub 115): M11 gives an integer for a
        number and one decimal place for a percentage. A whole number is an
        int; a percentage keeps its decimal. None for no value, text that is
        not a number, or a count with a fraction."""
        try:
            value = float(str(item).strip())
        except ValueError:
            return None
        if value.is_integer():
            return int(value)
        return value if percentage else None

    def _create_scopes(
        self, scope: AmendmentScope | None
    ) -> tuple[list[GeographicScope], ExtensionAttribute | None]:
        """The amendment's geographic scopes, and the extension that holds its
        sites. No scope given is global, with an error."""
        if scope is None:
            self._errors.error(
                "Empty scope found",
                KlassMethodLocation(self.MODULE, "_create_scopes"),
            )
        if scope is None or scope.global_:
            return self._created([self._global_scope()]), None
        areas = []
        sites = []
        for text in filter(None, map(str.strip, scope.unknown)):
            area = self._country_scope(text) or self._region_scope(text)
            if area:
                areas.append(area)
            else:
                sites.append(text)
        areas += [self._country_scope(text) for text in scope.countries]
        areas += [self._region_scope(text) for text in scope.regions]
        return self._created(areas), self._create_site_scopes(sites + scope.sites)

    def _create_site_scopes(self, sites: list[str]) -> ExtensionAttribute | None:
        """The extension that holds one site identifier per site, or None."""
        extensions = self._created(
            [
                self._builder.create(
                    ExtensionAttribute,
                    {"url": "site-identifier", "valueString": site},
                )
                for site in sites
            ]
        )
        if not extensions:
            return None
        return self._builder.create(
            ExtensionAttribute,
            {"url": SI_EXT_URL, "extensionAttributes": extensions},
        )

    def _global_scope(self) -> GeographicScope | None:
        return self._create_scope("GLOBAL")

    def _country_scope(self, text: str) -> GeographicScope | None:
        """The scope for a country's name or code, None when it is neither."""
        code, _ = self._builder.iso3166_library.code_or_decode(text)
        return self._create_scope("COUNTRY", code) if code else None

    def _region_scope(self, text: str) -> GeographicScope | None:
        """The scope for a region's name or code, None when it is neither."""
        code, _ = self._builder.iso3166_library.region_code(text)
        return self._create_scope("REGION", code) if code else None

    def _create_scope(self, kind: str, code: str = "") -> GeographicScope | None:
        """
        Create a GeographicScope.

        Args:
            kind: The type of scope: GLOBAL, COUNTRY or REGION.
            code: The ISO 3166 code of the country or region ("USA", "150").
        """
        location = KlassMethodLocation(self.MODULE, "_create_scope")
        scope_type = self._encoder.geographic_scope(kind)
        alias_code = None
        if code:
            standard_code = (
                self._builder.iso3166_code(code)
                if kind == "COUNTRY"
                else self._builder.iso3166_region_code(code)
            )
            if standard_code:
                alias_code = self._builder.alias_code(standard_code)
            else:
                self._errors.error(
                    f"Failed to create standard code for '{code}'", location
                )
        scope = self._builder.create(
            GeographicScope, {"type": scope_type, "code": alias_code}
        )
        label = f"{kind} scope '{code}'" if code else f"{kind} scope"
        if scope:
            self._errors.info(f"Created {label}", location)
        else:
            self._errors.error(f"Failed to create {label}", location)
        return scope
