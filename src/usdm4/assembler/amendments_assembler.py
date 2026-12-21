"""
Assembler for creating StudyAmendment objects from input data.

This module processes amendment data and constructs USDM4-compliant StudyAmendment
objects including reasons, enrollment information, and geographic scopes.
"""

import re
from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.document_assembler import DocumentAssembler
from usdm4.builder.builder import Builder
from usdm4.api.quantity_range import Quantity
from usdm4.api.geographic_scope import GeographicScope
from usdm4.api.subject_enrollment import SubjectEnrollment
from usdm4.api.study_amendment_reason import StudyAmendmentReason
from usdm4.api.study_amendment import StudyAmendment, SI_EXT_URL
from usdm4.api.study_amendment_impact import StudyAmendmentImpact
from usdm4.api.study_change import StudyChange
from usdm4.api.document_content_reference import DocumentContentReference
from usdm4.api.code import Code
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

    def execute(self, data: dict, document_assembler: DocumentAssembler) -> None:
        """
        Execute the amendment assembly process.

        Processes the input data dictionary and creates a StudyAmendment object.
        Any exceptions during processing are caught and logged.

        Args:
            data: Dictionary containing amendment data with keys like 'identifier',
                  'summary', 'reasons', 'impact', 'enrollment', and 'scope'.
        """
        try:
            self._document_assembler = document_assembler
            if data:
                location = (data.get("prior_amendments_location") or "").strip()
                self._prior_amendments_location = location or None
                self._prior_amendments = self._create_prior_amendments(data)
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

    def _create_amendment(
        self, data: dict, previous_id: str | None = None
    ) -> StudyAmendment:
        """
        Create a StudyAmendment from the provided data.

        Constructs the amendment with primary and secondary reasons, impact flags,
        enrollment information, and geographic scopes.

        Args:
            data: Dictionary containing amendment details.

        Returns:
            A StudyAmendment object, or None if creation fails.
        """
        try:
            self._errors.info(f"Amendment assembler source data {data}")
            reasons = self._create_primary_secondary_reasons(data)
            geo_scopes, site_scopes = self._create_scopes(data)
            params = {
                "name": "AMENDMENT 1",
                "number": data["identifier"],
                "summary": data["summary"],
                "impacts": self._create_amendment_impact(data),
                "primaryReason": reasons["primary"],
                # secondaryReasons stays empty when the corpus didn't
                # supply a secondary reason — synthesising an "Other" code
                # whenever the input is empty produces a primary == secondary
                # pair that DDF00256 (correctly) flags.
                "secondaryReasons": reasons.get("secondary", []),
                # No enrollment stated: no SubjectEnrollment (GitHub 105).
                "enrollments": [
                    e for e in [self._create_enrollment(data)] if e is not None
                ],
                "geographicScopes": geo_scopes,
                "changes": self._create_changes(data),
                "extensionAttributes": [site_scopes] if site_scopes else [],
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

    def _create_prior_amendments(self, data: dict) -> list[StudyAmendment]:
        """One StudyAmendment per prior amendment (M11 12.3, GitHub 112), most
        recent first, each pointing at the next older one by previousId. An
        item with no identifier is left out with a warning."""
        items = [
            item
            for item in data.get("prior_amendments") or []
            if self._has_identifier(item)
        ]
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

    def _has_identifier(self, item: dict) -> bool:
        if (item.get("identifier") or "").strip():
            return True
        self._errors.warning(
            f"Prior amendment with no identifier left out: {item}",
            KlassMethodLocation(self.MODULE, "_create_prior_amendments"),
        )
        return False

    def _create_prior_amendment(
        self, item: dict, index: int, previous_id: str | None
    ) -> StudyAmendment | None:
        try:
            scopes: list[GeographicScope] = []
            self._global_scope(scopes)
            enrollment = self._prior_enrollment(item, index)
            date = self._prior_approval_date(item, index)
            params = {
                "name": f"PRIOR AMENDMENT {index + 1}",
                "number": item["identifier"].strip(),
                "summary": "",
                "primaryReason": self._create_reason(self.PRIOR_REASON),
                "secondaryReasons": [],
                "impacts": [],
                "enrollments": [enrollment] if enrollment else [],
                "geographicScopes": scopes,
                "dateValues": [date] if date else [],
                "changes": self._create_changes(item, f"PRIOR_{index + 1}_"),
                "previousId": previous_id,
            }
            return self._builder.create(StudyAmendment, params)
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of prior amendment '{item.get('identifier')}'",
                e,
                KlassMethodLocation(self.MODULE, "_create_prior_amendment"),
            )
            return None

    def _prior_enrollment(self, item: dict, index: int) -> SubjectEnrollment | None:
        """The stated enrollment, global; none when not given or not a
        number, with a warning, never defaulted (GitHub 105, 115)."""
        enrollment = item.get("enrollment")
        if not enrollment:
            return None
        return self._create_enrollment(
            {"enrollment": enrollment, "scope": None}, f"PRIOR-{index + 1}-ENROLLMENT"
        )

    def _prior_approval_date(self, item: dict, index: int) -> GovernanceDate | None:
        """The sponsor approval date as a GovernanceDate, type Approval Date,
        global, as the version's sponsor approval date; none when it does not
        parse (the encoder warns)."""
        value = self._encoder.to_date(item.get("approval_date") or "")
        if value is None:
            return None
        scopes: list[GeographicScope] = []
        self._global_scope(scopes)
        return self._builder.create(
            GovernanceDate,
            {
                "name": f"PRIOR-AMENDMENT-{index + 1}-APPROVAL-DATE",
                "type": self._builder.cdisc_code("C71476", "Approval Date"),
                "dateValue": value,
                "geographicScopes": scopes,
            },
        )

    def _create_reason(self, text: str) -> StudyAmendmentReason | None:
        a_reason = self._encoder.amendment_reason(text)
        a_reason["otherReason"] = a_reason.pop("other_reason")
        return self._builder.create(StudyAmendmentReason, a_reason)

    def _create_primary_secondary_reasons(self, data: dict) -> dict:
        # Build the primary reason unconditionally — primaryReason is
        # required on StudyAmendment and the encoder falls back to "Other"
        # when no real reason was supplied. The secondary, however, is
        # optional and may repeat (GitHub 99): one reason for each value the
        # corpus actually supplied, in order, under ``secondary`` as a list.
        reasons: dict = {}
        raw = data.get("reasons") or {}
        for k, item in raw.items():
            if k == "secondary":
                values = [item] if isinstance(item, str) else item or []
                created = [self._create_reason(value) for value in values if value]
                reasons[k] = [reason for reason in created if reason]
            else:
                reasons[k] = self._create_reason(item)
        return reasons

    def _create_changes(self, data: dict, prefix: str = "") -> list[StudyChange]:
        results = []
        for index, item in enumerate(data["changes"]):
            refs = self._extract_section_number_and_title(item["section"])
            params = {
                "name": f"{prefix}CHANGE_{index + 1}",
                "summary": item["description"].strip(),
                "rationale": item["rationale"].strip(),
                "changedSections": refs,
            }
            change = self._builder.create(StudyChange, params)
            if change:
                results.append(change)
        return results

    # The C217272 section value set has two members with no section
    # number: the Title Page and the Amendment Details section. An
    # amendment change may legitimately point at either, so recognise
    # them by name and store them with an empty sectionNumber rather
    # than discarding the reference.
    NAMED_SECTIONS = {
        "title page": "Title Page",
        "amendment details": "Amendment Details",
    }

    def _extract_section_number_and_title(self, text) -> list[DocumentContentReference]:
        results = []
        for line in text.strip().split("\n"):
            for number, title in self._parse_section_line(line):
                title = self._section_title(number, title)
                params = {
                    "sectionNumber": number,
                    "sectionTitle": title,
                    "appliesToId": self._document_assembler.document.id,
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

    def _create_amendment_impact(self, data: dict) -> list[StudyAmendmentImpact]:
        try:
            results = []
            self._errors.info(
                f"Creating amendment impacts using {data['impact']}",
                KlassMethodLocation(self.MODULE, "_create_amendment_impact"),
            )
            impact = data["impact"]
            s_and_r = impact["safety_and_rights"]
            r_and_r = impact["reliability_and_robustness"]
            # print(f"\nR-R1: {r_and_r}")
            # print(f"R-R2: {r_and_r["reliability"]}")
            self._create_impact(
                results,
                "C215665",
                "Study Subject Safety",
                s_and_r["safety"]["substantial"],
                s_and_r["safety"]["reason"],
            )
            self._create_impact(
                results,
                "C215666",
                "Study Subject Rights",
                s_and_r["rights"]["substantial"],
                s_and_r["rights"]["reason"],
            )
            self._create_impact(
                results,
                "C215667",
                "Study Data Reliability",
                r_and_r["reliability"]["substantial"],
                r_and_r["reliability"]["reason"],
            )
            self._create_impact(
                results,
                "C215668",
                "Study Data Robustness",
                r_and_r["robustness"]["substantial"],
                r_and_r["robustness"]["reason"],
            )
            return results
        except Exception as e:
            self._errors.exception(
                "Failed during creation of amendment impacts",
                e,
                KlassMethodLocation(self.MODULE, "_create_amendment_impact"),
            )
            return []

    def _create_impact(
        self,
        results: list[StudyAmendmentImpact],
        code: str,
        decode: str,
        is_substantial: bool,
        text: str,
    ) -> None:
        type_code = self._builder.cdisc_code(code, decode)
        params = {
            "text": text,
            "isSubstantial": is_substantial,
            "type": type_code,
        }
        item = self._builder.create(StudyAmendmentImpact, params)
        if item:
            results.append(item)

    def _create_enrollment(
        self, data: dict, name: str = "ENROLLMENT"
    ) -> SubjectEnrollment | None:
        """
        Create a SubjectEnrollment object from the provided data.

        If enrollment data is present, creates a quantity with the specified value
        and unit (percentage if '%'). With no enrollment data, or a value that
        is not a number, there is no enrollment: None, never a quantity of 0
        the protocol did not state (GitHub 105, 115).

        Args:
            data: Dictionary that may contain an 'enrollment' key with 'value' and 'unit'.

        Returns:
            A SubjectEnrollment object, or None when no enrollment is given or
            creation fails.
        """
        if not data.get("enrollment"):
            return None
        try:
            percentage = data["enrollment"].get("unit") in (
                "%",
                "percent",
                "percentage",
            )
            value = self._enrollment_value(data["enrollment"].get("value"), percentage)
            if value is None:
                self._errors.warning(
                    f"{name} '{data['enrollment'].get('value')}' is not a number; "
                    "no enrollment recorded",
                    KlassMethodLocation(self.MODULE, "_create_enrollment"),
                )
                return None
            # Derive the enrollment geographic scope from the amendment scope
            # (the Amendment Scope title-page field, carried in data["scope"])
            # rather than defaulting to global. Per ICH M11 the enrollment
            # scope description is a deterministic function of the amendment
            # scope, not authored independently: a global amendment enrolls
            # "Globally"; a country/regional amendment enrolls "Locally".
            geo_scope = self._enrollment_geographic_scope(data)
            unit_alias = None
            if percentage:
                unit_code = self._builder.cdisc_code("C25613", "Percentage")
                unit_alias = self._builder.alias_code(unit_code) if unit_code else None
            quantity = self._builder.create(
                Quantity,
                {"value": value, "unit": unit_alias},
            )
            params = {
                "name": name,
                "forGeographicScope": geo_scope,
                "quantity": quantity,
            }
            return self._builder.create(SubjectEnrollment, params)
        except Exception as e:
            location = KlassMethodLocation(self.MODULE, "_create_enrollment")
            self._errors.exception("Failed during creation of enrollments", e, location)
            return None

    def _enrollment_geographic_scope(self, data: dict) -> GeographicScope:
        """Build the single GeographicScope for an amendment enrollment.

        Per ICH M11 the enrollment scope description (Globally / Locally /
        By Cohort, codelist C217275) is not authored independently — it is
        determined by the amendment scope. So we derive ``forGeographicScope``
        from ``data["scope"]`` (the Amendment Scope field: {global, countries,
        regions, sites, unknown}) rather than always emitting a global scope.

        The returned scope uses a CT-valid ``GeographicScope.type`` (codelist
        C207412 — Global / Country / Region) so DDF00144 passes, and carries
        the area code when non-global so DDF00261 passes. Country and region
        both render as "Locally"; that wording is applied by the rendering
        layer from this type, not stored here.

        Known gap: a purely site- or cohort-scoped amendment has no C207412
        area code to anchor a non-global scope, so it falls back to global
        and is logged. Country/regional amendments (the M11 case this serves)
        derive correctly.
        """
        scope = data.get("scope") or {}
        results: list[GeographicScope] = []
        if not scope or scope.get("global", True):
            self._global_scope(results)
            return results[0] if results else None
        # Non-global: find the first resolvable area to anchor the scope.
        # Mirror _create_scopes' precedence and, critically, also try the
        # unparsed "unknown" tokens — the M11 extractor (step 1) drops a bare
        # country/region name (e.g. "France") into scope["unknown"], whereas
        # the FHIR import (step 3) populates scope["countries"]. Try countries
        # (explicit + unknown) as ISO countries first, then regions (explicit +
        # unknown). DDF00261 requires a code on a non-global scope.
        unknown = scope.get("unknown", [])
        for part in list(scope.get("countries", [])) + unknown:
            code, decode = self._builder.iso3166_library.code_or_decode(part)
            if code:
                self._create_scope(
                    results, self._encoder.geographic_scope("COUNTRY"), code, decode
                )
                break
        if not results:
            for part in list(scope.get("regions", [])) + unknown:
                code, decode = self._builder.iso3166_library.region_code(part)
                if code:
                    self._create_scope(
                        results, self._encoder.geographic_scope("REGION"), code, decode
                    )
                    break
        if not results:
            # Non-global but no resolvable country/region (e.g. site/cohort or
            # unparsable text). No C207412 area code is available, so fall back
            # to a global scope and log — the enrollment definition cannot be
            # expressed as "Locally" without an area code.
            self._errors.warning(
                "Non-global amendment scope had no resolvable country/region "
                f"for enrollment scope; defaulting to global. scope={scope}",
                KlassMethodLocation(self.MODULE, "_enrollment_geographic_scope"),
            )
            self._global_scope(results)
        return results[0] if results else None

    @staticmethod
    def _enrollment_value(item, percentage: bool) -> int | float | None:
        """The enrollment as a number (GitHub 115): M11 gives an integer for a
        number and one decimal place for a percentage. A whole number is an
        int; a percentage keeps its decimal. None for no value, text that is
        not a number, or a count with a fraction."""
        if isinstance(item, bool):
            return None
        try:
            value = float(str(item).strip())
        except ValueError:
            return None
        if value.is_integer():
            return int(value)
        return value if percentage else None

    def _create_scopes(
        self, data: dict
    ) -> tuple[list[GeographicScope], ExtensionAttribute]:
        extension = None
        results = []
        extensions = []
        if "scope" in data and data["scope"]:
            scope = data["scope"]
            # {"global": True/False, "countries": [], "regions": [], "sites": [], "unknown": []}
            if scope["global"]:
                self._global_scope(results)
            else:
                for part in scope["unknown"]:
                    text = part.strip()
                    if not text:
                        continue
                    # Try to find as a country code first
                    code, decode = self._builder.iso3166_library.code_or_decode(text)
                    if code:
                        country_code = self._encoder.geographic_scope("COUNTRY")
                        self._create_scope(results, country_code, code, decode)
                    else:
                        # If not a country, try as a region code
                        code, decode = self._builder.iso3166_library.region_code(text)
                        if code:
                            region_code = self._encoder.geographic_scope("REGION")
                            self._create_scope(results, region_code, code, decode)
                        else:
                            self._create_site_scope(extensions, text)
                for part in scope["countries"]:
                    code, decode = self._builder.iso3166_library.code_or_decode(part)
                    if code:
                        country_code = self._encoder.geographic_scope("COUNTRY")
                        self._create_scope(results, country_code, code, decode)
                for part in scope["regions"]:
                    code, decode = self._builder.iso3166_library.region_code(part)
                    if code:
                        region_code = self._encoder.geographic_scope("REGION")
                        self._create_scope(results, region_code, code, decode)
                for part in scope["sites"]:
                    self._create_site_scope(extensions, part)
        else:
            # Empty scope string - default to global and log error
            self._global_scope(results)
            self._errors.error(
                "Empty scope found",
                KlassMethodLocation(self.MODULE, "_create_scopes"),
            )
        if extensions:
            extension = self._builder.create(
                ExtensionAttribute,
                {
                    "url": SI_EXT_URL,
                    "extensionAttributes": extensions,
                },
            )
        self._errors.info(
            f"Scopes created in assembler, geo: {results}, sites: {extension}"
        )
        return results, extension

    def _global_scope(self, results: list[GeographicScope]) -> None:
        """
        Add a global geographic scope to the results list.

        Args:
            results: List to append the global scope to.
        """
        global_code = self._encoder.geographic_scope("GLOBAL")
        self._create_scope(results, global_code)

    def _create_site_scope(self, extensions: list, text: str):
        extension = self._builder.create(
            ExtensionAttribute,
            {
                "url": "site-identifier",
                "valueString": text,
            },
        )
        if extension:
            extensions.append(extension)

    def _create_scope(
        self,
        results: list[GeographicScope],
        type: Code,
        code: str = None,
        decode: str = None,
    ) -> None:
        """
        Create a GeographicScope and add it to the results list.

        For country scopes (C25464), looks up the ISO3166 country code.
        For region scopes, looks up the ISO3166 region code.
        Creates an alias code from the standard code if found.

        Args:
            results: List to append the created scope to.
            type: The Code object indicating the scope type (Country, Global, Region).
            code: Optional ISO code string (e.g., 'US', '150').
            decode: Optional human-readable decode for the code.
        """
        alias_code = None
        if code and decode:
            # Look up the standard code based on scope type
            std_code = (
                self._builder.iso3166_code(code)
                if type.code == "C25464"
                else self._builder.iso3166_region_code(code)
            )
            if std_code:
                alias_code = self._builder.alias_code(std_code)
            else:
                self._errors.error(
                    f"Failed to create standard code for '{code}', '{decode}'",
                    KlassMethodLocation(self.MODULE, "_create_scope"),
                )
        gs = self._builder.create(GeographicScope, {"type": type, "code": alias_code})
        if gs:
            self._errors.info(
                f"Created scope of type {type.decode}{f' -> [{code}, {decode}]' if code else ''}",
                KlassMethodLocation(self.MODULE, "_create_scope"),
            )
            results.append(gs)
        else:
            self._errors.error(
                f"Failed to create geographic scope for {type}, {code}, {decode}",
                KlassMethodLocation(self.MODULE, "_create_scope"),
            )
