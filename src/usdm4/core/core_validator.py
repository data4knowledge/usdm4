"""
CDISC CORE validation for USDM JSON files.

Wraps the cdisc-rules-engine to validate USDM files against the full set
of CDISC CORE conformance rules, with a configurable persistent cache for
rules and CT packages.

Usage:
    from usdm4.core import CoreValidator

    validator = CoreValidator()
    result = validator.validate("study.json")
    print(result.format_text())
"""

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from simple_error_log.errors import Errors

from usdm4.core.core_cache_manager import CoreCacheManager
from usdm4.core.core_validation_result import (
    CT_NOT_LOADED,
    RULE_CRASHED,
    RULES_NOT_LOADED,
    CoreRuleFinding,
    CoreValidationResult,
)
from usdm4.core.engine_environment import engine_environment
from usdm4.rules.rules_validation import RulesValidation4
from usdm4.utility.cdisc_library import CDISCLibraryError

_PACKAGE_ROOT = str(Path(__file__).parents[1])

# Sentinel for execution errors (not real data issues).
# The CDISC Rules Engine reports these when a rule doesn't apply to a
# particular entity type — they are not validation findings.
#
# "Error occurred during operation execution" was added after a corpus run
# (validate/corpus.py against protocol_corpus) showed 6792 such errors
# across rules that produced zero real findings — most originating from a
# pandas merge bug inside the engine ("merge on object and float64 columns
# for key 'codeSystemVersion'"). These were being miscounted as findings
# and surfacing as false "d4k under-reporting" cases against rules where
# d4k was actually correct (e.g. DDF00141, DDF00114, DDF00237, DDF00152).
#
# "Domain not found" and "Empty dataset" were added when CRE 0.16.0 surfaced
# them via the codelist_extensible fix (the 0.15 pandas merge bug previously
# masked these). A 234-file corpus run showed 6336 "Domain not found" entries
# (CORE-000840/871/878 — rules querying a domain like Condition that has no
# instances in the protocol) and 235 "Empty dataset" entries (CORE-000857
# /001068 — datasets emptied by preprocessing). Without filtering, these
# inflate finding counts on DDF00114/141/152 and appear as spurious
# `d4k_under_reporting`. See docs/cre_issues.md §5.
_EXECUTION_ERROR_TYPES = {
    "Column not found in data",
    "Error occurred during dataset preprocessing",
    "Error occurred during operation execution",
    "Outside scope",
    "Domain not found",
    "Empty dataset",
}

# Engine executionStatus values (cdisc_rules_engine.enums.execution_status).
# Classification follows these, matching the CORE CLI report: "skipped"
# results are the engine saying a rule does not apply to an entity — the CLI
# drops them, and so do we. The legacy _EXECUTION_ERROR_TYPES string set
# above is retained only as a fallback for items without an executionStatus;
# note SkippedReason in the engine lists those same strings, which is why
# string-matching them ever worked at all.
_STATUS_SKIPPED = "skipped"
_STATUS_ISSUE_REPORTED = "issue reported"
_STATUS_EXECUTION_ERROR = "execution error"


class CoreValidator:
    """
    Validates USDM JSON files using the CDISC Rules Engine (CORE).

    Args:
        cache_dir: Path to the persistent cache directory for downloaded
            resources (rules, CT packages). If None, defaults
            to a platform-appropriate location (see
            :func:`~usdm4.core.core_cache_manager.default_cache_dir`).
        api_key: CDISC Library API key. If None, reads from the
            ``CDISC_LIBRARY_API_KEY`` environment variable.

    Example::

        validator = CoreValidator(cache_dir="/tmp/my_cache")
        result = validator.validate("study.json", version="4-0")
        if not result.is_valid:
            print(result.format_text())
    """

    def __init__(
        self,
        cache_dir: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        self._cache_manager = CoreCacheManager(cache_dir)
        self._api_key = api_key

    @property
    def cache_manager(self) -> CoreCacheManager:
        """Access the underlying cache manager (e.g. to clear the cache)."""
        return self._cache_manager

    def validate(
        self,
        file_path: str,
        version: str = "4-0",
        verbose: bool = False,
    ) -> CoreValidationResult:
        """
        Validate a USDM JSON file.

        This may take several minutes depending on file size and whether
        resources need to be downloaded.

        Args:
            file_path: Path to the USDM JSON file.
            version: USDM version string (``"3-0"`` or ``"4-0"``).
            verbose: Show the engine's own log and console output, which is
                hidden by default. For diagnosing a run; it is long.

        Returns:
            A :class:`CoreValidationResult` with findings and metadata.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If the file is not valid JSON or not a USDM file.
        """
        path = Path(file_path).absolute()
        study = self._read(path)
        with engine_environment(verbose):
            return self._run(path, study, version)

    @staticmethod
    def _read(path: Path) -> dict:
        """The content of a USDM JSON file."""
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        if path.suffix.lower() != ".json":
            raise ValueError(f"Expected a JSON file, got: {path.suffix}")
        content = json.loads(path.read_text(encoding="utf-8"))
        if "study" not in content:
            raise ValueError(
                "Invalid USDM file: missing 'study' key. "
                "USDM JSON files must contain a 'study' object."
            )
        return content

    # ------------------------------------------------------------------
    # The run
    # ------------------------------------------------------------------

    def _run(self, path: Path, study: dict, version: str) -> CoreValidationResult:
        """Load the CT and the rules, and run each rule."""
        result = CoreValidationResult(file_path=str(path), version=version)
        engine = self._engine(path, study, version, result)
        rules: list[dict] = []
        with self._load_errors(result, RULES_NOT_LOADED):
            rules = self._cache_manager.rules(version, self._api_key)
        for rule in rules:
            self._run_rule(engine, rule, result)
        return result

    def _engine(
        self, path: Path, study: dict, version: str, result: CoreValidationResult
    ):
        """The engine, with the study and the CT that the study uses."""
        # Deferred imports to avoid import-time side effects
        from cdisc_rules_engine.models.library_metadata_container import (
            LibraryMetadataContainer,
        )
        from cdisc_rules_engine.rules_engine import RulesEngine

        cache = self._cleared_engine_cache()
        packages: list[str] = []
        with self._load_errors(result, CT_NOT_LOADED):
            packages = self._cache_manager.ct_packages(self._api_key)
        ct = self._ct(packages, study, result)
        result.ct_packages_available = len(packages)
        result.ct_packages_loaded = list(ct)
        return RulesEngine(
            cache=cache,
            standard="usdm",
            standard_version=version,
            dataset_paths=[str(path)],
            library_metadata=LibraryMetadataContainer(
                published_ct_packages=packages,
                ct_package_metadata=ct,
                standard_schema_definition=self._load_standard_schema(version),
            ),
        )

    @staticmethod
    def _cleared_engine_cache():
        """
        The in-memory cache of the engine, with nothing in it.

        The cache and the ``USDMDataService`` are single instances that keep
        data from the last run, so both are cleared for each file to be
        validated on its own (docs/cre_issues.md §1):

        * ``dataset_cache`` holds the content of datasets, by dataset *name*.
        * the main cache holds more data per file, also by dataset name. If it
          is not cleared, a later file gets the data of an earlier one with a
          dataset of the same name, which changes its findings.
        """
        from cdisc_rules_engine.config import config
        from cdisc_rules_engine.services.cache import CacheServiceFactory
        from cdisc_rules_engine.services.data_services import USDMDataService

        cache = CacheServiceFactory(config).get_cache_service()
        with cache.dataset_cache_lock:
            cache.dataset_cache.clear()
        cache.clear_all()
        USDMDataService._instance = None
        return cache

    def _ct(
        self, packages: list[str], study: dict, result: CoreValidationResult
    ) -> dict[str, dict]:
        """The published CT packages of the versions that the study uses."""
        used = {
            f"{kind}-{ct_version}"
            for kind in ("sdtmct", "ddfct")
            for ct_version in self._extract_ct_versions(study)
        }
        ct = {}
        for package in sorted(used.intersection(packages)):
            with self._load_errors(result, CT_NOT_LOADED):
                ct[package] = self._cache_manager.ct_package_data(
                    package, self._api_key
                )
        return ct

    @staticmethod
    @contextmanager
    def _load_errors(result: CoreValidationResult, error: str) -> Iterator[None]:
        """Record in the result what the cache manager could not give."""
        try:
            yield
        except CDISCLibraryError as e:
            result.execution_errors.append(
                {"rule_id": "", "error": error, "detail": str(e)}
            )

    def _run_rule(self, engine, rule: dict, result: CoreValidationResult) -> None:
        """Run one rule and add what it found to the result."""
        rule_id = rule.get("core_id", "unknown")
        try:
            real_errors, exec_errors = self._classify_errors(
                engine.validate_single_rule(rule)
            )
        except Exception as e:
            # An execution error, and not a rule that ran
            result.execution_errors.append(
                {"rule_id": rule_id, "error": RULE_CRASHED, "detail": repr(e)}
            )
            return
        result.rules_executed += 1
        result.execution_errors.extend(exec_errors)
        if real_errors:
            ddf_id = self._ddf_id(rule, result.version)
            result.findings.append(
                CoreRuleFinding(
                    rule_id=rule_id,
                    description=rule.get("description", ""),
                    message=self._message(rule),
                    errors=real_errors,
                    ddf_id=ddf_id,
                    level=self._level(ddf_id),
                )
            )

    # ------------------------------------------------------------------
    # Helper methods
    # ------------------------------------------------------------------

    @staticmethod
    def _message(rule: dict) -> str:
        """The message of the rule's first action."""
        actions = rule.get("actions") or [{}]
        return actions[0].get("params", {}).get("message", "")

    @staticmethod
    def _level(ddf_id: str) -> int:
        """The level of a DDF rule in the d4k library, else an error."""
        levels = RulesValidation4(_PACKAGE_ROOT).levels()
        return levels.get(ddf_id, Errors.ERROR)

    @staticmethod
    def _ddf_id(rule: dict, version: str) -> str:
        """The CDISC DDF rule that a CORE rule implements in this USDM version,
        e.g. ``DDF00010``. Empty if the rule names none."""
        ids = (
            reference.get("Rule_Identifier", {}).get("Id", "")
            for authority in rule.get("authorities") or []
            for standard in authority.get("Standards") or []
            if standard.get("Version") == version.replace("-", ".")
            for reference in standard.get("References") or []
        )
        return next((id for id in ids if id.startswith("DDF")), "")

    @staticmethod
    def _extract_ct_versions(usdm_data: dict) -> set:
        """Extract unique codeSystemVersion values from USDM data."""
        versions = set()

        def walk(obj):
            if isinstance(obj, dict):
                if "codeSystemVersion" in obj:
                    versions.add(obj["codeSystemVersion"])
                for value in obj.values():
                    walk(value)
            elif isinstance(obj, list):
                for item in obj:
                    walk(item)

        walk(usdm_data)
        return versions

    @staticmethod
    def _load_standard_schema(version: str) -> dict:
        """
        Load the bundled USDM JSON Schema for schema-conformance rules.

        The CORE engine's cardinality rules (e.g. CORE-000938 / DDF00126)
        validate the file against a JSON Schema of the USDM API ``Wrapper``
        via ``JsonSchemaCheckDatasetBuilder``. The CLI distribution ships
        this as ``usdm-<version>-schema.pkl``; we vendor the same schemas as
        JSON (``core/data/usdm-<version>-schema.json``, taken from
        cdisc-rules-engine v1.0.0). Without it those rules silently report
        nothing (issue #54).

        Returns an empty dict if no schema is bundled for the version.
        """
        path = Path(__file__).parent / "data" / f"usdm-{version}-schema.json"
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    @staticmethod
    def _classify_errors(rule_results) -> tuple[list, list]:
        """
        Separate real validation findings from execution errors.

        Classification follows the engine's own ``executionStatus`` on each
        result item — the same scheme the CORE CLI report uses:

        * ``"skipped"`` — the rule does not apply to this entity; ignored
          entirely (previously these flooded execution_errors — issue #54).
        * ``"issue reported"`` — real validation findings.
        * ``"execution error"`` — genuine rule execution failures.

        Items carrying no ``executionStatus`` fall back to the legacy
        error-text classification against ``_EXECUTION_ERROR_TYPES``.

        Returns (real_errors, execution_errors).
        """
        real_errors = []
        exec_errors = []

        for val in (rule_results or {}).values():
            items = val if isinstance(val, list) else [val]
            for item in items:
                if not isinstance(item, dict):
                    continue
                status = item.get("executionStatus")
                if status == _STATUS_SKIPPED:
                    continue
                errors = item.get("errors", [])
                if status == _STATUS_ISSUE_REPORTED:
                    real_errors.extend(errors)
                elif status == _STATUS_EXECUTION_ERROR:
                    exec_errors.extend(errors)
                else:
                    for error in errors:
                        if (
                            isinstance(error, dict)
                            and error.get("error", "") in _EXECUTION_ERROR_TYPES
                        ):
                            exec_errors.append(error)
                        else:
                            real_errors.append(error)

        return real_errors, exec_errors
