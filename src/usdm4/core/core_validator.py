"""
CDISC CORE validation for USDM JSON files.

Wraps the cdisc-rules-engine to validate USDM files against the full set
of CDISC CORE conformance rules, with a configurable persistent cache for
rules, CT packages, and schema resources.

Usage:
    from usdm4.core import CoreValidator

    validator = CoreValidator()
    result = validator.validate("study.json")
    print(result.format_text())
"""

import io
import json
import logging
import os
from contextlib import contextmanager, nullcontext, redirect_stderr, redirect_stdout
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
from usdm4.rules.rules_validation import RulesValidation4
from usdm4.utility.cdisc_library import cdisc_api_key

logger = logging.getLogger(__name__)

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

# Reasons recorded when the rules or the CT cannot be loaded
_NO_KEY = "not in the cache and no CDISC Library API key"
_EMPTY = "the CDISC Library returned nothing"


@contextmanager
def _engine_silenced() -> Iterator[None]:
    """Hide the engine's log and console output, restoring both on exit."""
    log_level = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            yield
    finally:
        logging.disable(log_level)


class CoreValidator:
    """
    Validates USDM JSON files using the CDISC Rules Engine (CORE).

    Args:
        cache_dir: Path to the persistent cache directory for downloaded
            resources (rules, CT packages, schemas). If None, defaults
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
        self._load_errors: list[dict] = []  # rule and CT load failures, per run
        self._api_key = cdisc_api_key(api_key) or ""
        # Ensure the API key env var is set for the rules engine
        if self._api_key and "CDISC_LIBRARY_API_KEY" not in os.environ:
            os.environ["CDISC_LIBRARY_API_KEY"] = self._api_key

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
        return self._execute_validation(file_path, version, verbose)

    # ------------------------------------------------------------------
    # Internal implementation
    # ------------------------------------------------------------------

    def _execute_validation(
        self,
        file_path: str,
        version: str,
        verbose: bool = False,
    ) -> CoreValidationResult:
        """Prepare the resources and run the engine from its own directory."""
        abs_path = os.path.abspath(file_path)

        # Validate the file can be loaded
        self._validate_file(abs_path)

        # Import cdisc-rules-engine components (deferred to avoid import-time
        # side effects until actually needed)
        engine_imports = self._import_engine()

        # Ensure resource files are available (JSONata, XSD)
        self._cache_manager.ensure_resources()

        # Pre-populate rules and CT index if not already cached.
        # This avoids first-run downloads during the validation loop.
        self._cache_manager.prepare(version=version, api_key=self._api_key)

        # The CDISC Rules Engine expects a resources/ dir in CWD.
        # We need to set CWD to a location that has the resources.
        # Strategy: symlink our cached resources into the engine's package dir
        # or chdir to the cache dir.
        cdisc_package_dir = engine_imports["package_dir"]
        self._ensure_engine_resources(cdisc_package_dir)

        original_cwd = os.getcwd()
        os.chdir(cdisc_package_dir)
        try:
            return self._run_validation(abs_path, version, engine_imports, verbose)
        finally:
            os.chdir(original_cwd)

    def _validate_file(self, abs_path: str) -> None:
        """Check that the file exists and is valid USDM JSON."""
        path = Path(abs_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {abs_path}")
        if not path.suffix.lower() == ".json":
            raise ValueError(f"Expected a JSON file, got: {path.suffix}")
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "study" not in data:
            raise ValueError(
                "Invalid USDM file: missing 'study' key. "
                "USDM JSON files must contain a 'study' object."
            )

    def _import_engine(self) -> dict:
        """
        Import cdisc-rules-engine components.

        Returns a dict of the needed classes/functions to avoid keeping
        them as module-level imports (which cause side effects on import).
        """
        import cdisc_rules_engine
        from cdisc_rules_engine.config import config
        from cdisc_rules_engine.constants.cache_constants import PUBLISHED_CT_PACKAGES
        from cdisc_rules_engine.models.library_metadata_container import (
            LibraryMetadataContainer,
        )
        from cdisc_rules_engine.rules_engine import RulesEngine
        from cdisc_rules_engine.services.cache import CacheServiceFactory
        from cdisc_rules_engine.services.cdisc_library_service import (
            CDISCLibraryService,
        )
        from cdisc_rules_engine.utilities.utils import get_rules_cache_key

        return {
            "package_dir": Path(cdisc_rules_engine.__file__).parent.parent,
            "config": config,
            "CacheServiceFactory": CacheServiceFactory,
            "RulesEngine": RulesEngine,
            "get_rules_cache_key": get_rules_cache_key,
            "CDISCLibraryService": CDISCLibraryService,
            "PUBLISHED_CT_PACKAGES": PUBLISHED_CT_PACKAGES,
            "LibraryMetadataContainer": LibraryMetadataContainer,
        }

    def _ensure_engine_resources(self, cdisc_package_dir: Path) -> None:
        """
        Copy or symlink cached resources into the engine's package directory
        so that the engine can find them at ``resources/`` relative to CWD.

        The engine resolves resource paths relative to os.getcwd(), which we
        set to cdisc_package_dir. We need our cached JSONata and XSD files
        to appear under cdisc_package_dir/resources/.
        """
        engine_resources = cdisc_package_dir / "resources"

        # Copy JSONata files
        src_jsonata = self._cache_manager.jsonata_dir
        dst_jsonata = engine_resources / "jsonata"
        if src_jsonata.exists():
            dst_jsonata.mkdir(parents=True, exist_ok=True)
            for f in src_jsonata.iterdir():
                dst = dst_jsonata / f.name
                if not dst.exists():
                    import shutil

                    shutil.copy2(f, dst)

        # Copy XSD schema files
        src_schema = self._cache_manager.schema_dir
        dst_schema = engine_resources / "schema" / "xml"
        if src_schema.exists():
            for subdir_name in ["cdisc-usdm-xhtml-1.0", "xhtml-1.1"]:
                src_subdir = src_schema / subdir_name
                dst_subdir = dst_schema / subdir_name
                if src_subdir.exists():
                    dst_subdir.mkdir(parents=True, exist_ok=True)
                    for f in src_subdir.iterdir():
                        dst = dst_subdir / f.name
                        if not dst.exists():
                            import shutil

                            shutil.copy2(f, dst)

    def _run_validation(
        self,
        abs_path: str,
        version: str,
        engine: dict,
        verbose: bool = False,
    ) -> CoreValidationResult:
        """Run the validation, with the engine's output hidden unless verbose."""
        with nullcontext() if verbose else _engine_silenced():
            return self._run_validation_inner(abs_path, version, engine)

    def _run_validation_inner(
        self,
        abs_path: str,
        version: str,
        engine: dict,
    ) -> CoreValidationResult:
        """The actual validation pipeline."""
        CacheServiceFactory = engine["CacheServiceFactory"]
        config = engine["config"]
        RulesEngine = engine["RulesEngine"]
        get_rules_cache_key = engine["get_rules_cache_key"]
        CDISCLibraryService = engine["CDISCLibraryService"]
        PUBLISHED_CT_PACKAGES = engine["PUBLISHED_CT_PACKAGES"]
        LibraryMetadataContainer = engine["LibraryMetadataContainer"]

        # The CDISC Rules Engine uses class-level singletons for both the
        # in-memory cache and the USDMDataService. These retain data from
        # previous validation runs, so we must reset them to ensure each
        # file is validated independently.
        #
        # Two distinct stores must be cleared (see docs/cre_issues.md §1):
        #
        #  * dataset_cache — dataset CONTENTS / VARIABLES_METADATA cached
        #    by the @cached_dataset decorator, keyed by dataset *name*.
        #  * the main cache dict — per-file data the engine and its
        #    operations cache here, also keyed by dataset name rather than
        #    by file path. Clearing only dataset_cache is NOT enough: the
        #    first file validated in a process leaves entries in the main
        #    cache that are then reused for any later file with a
        #    same-named dataset, silently changing that file's rule scope
        #    and results (e.g. sample 7 yields 3 / 13 / 24 findings
        #    depending on which file ran first). A full clear makes every
        #    file behave as if it were validated first — i.e.
        #    deterministically. The shared resources we genuinely want to
        #    reuse (rules, CT packages) are re-loaded from the disk cache
        #    later in this method, so wiping the in-memory cache is safe.
        cache = CacheServiceFactory(config).get_cache_service()
        with cache.dataset_cache_lock:
            cache.dataset_cache.clear()
        cache.clear_all()

        # Reset the USDMDataService singleton so it loads the new file
        from cdisc_rules_engine.services.data_services import USDMDataService

        USDMDataService._instance = None

        # Load USDM data
        with open(abs_path, "r", encoding="utf-8") as f:
            usdm_data = json.load(f)

        self._load_errors = []

        # --- CT Package Setup ---
        ct_packages = self._load_ct_packages(
            cache, CDISCLibraryService, PUBLISHED_CT_PACKAGES
        )
        ct_versions_needed = self._extract_ct_versions(usdm_data)
        ct_package_metadata, loaded_packages = self._load_ct_data(
            cache, CDISCLibraryService, ct_packages, ct_versions_needed
        )

        library_metadata = LibraryMetadataContainer(
            published_ct_packages=ct_packages,
            ct_package_metadata=ct_package_metadata,
            standard_schema_definition=self._load_standard_schema(version),
        )

        # --- Rules Engine Setup ---
        rules_engine = RulesEngine(
            cache=cache,
            standard="usdm",
            standard_version=version,
            dataset_paths=[abs_path],
            library_metadata=library_metadata,
        )

        # --- Load Rules ---
        rules = self._load_rules(
            cache, CDISCLibraryService, get_rules_cache_key, version
        )

        # --- Execute Rules ---
        result = CoreValidationResult(
            file_path=abs_path,
            version=version,
            ct_packages_available=len(ct_packages),
            ct_packages_loaded=loaded_packages,
            execution_errors=list(self._load_errors),
        )

        if not rules:
            return result

        levels = RulesValidation4(_PACKAGE_ROOT).levels()
        crashed = 0
        for rule in rules:
            rule_id = rule.get("core_id", "unknown")

            description = rule.get("description", "")
            action_message = ""
            actions = rule.get("actions", [])
            if actions and isinstance(actions, list):
                params = actions[0].get("params", {})
                action_message = params.get("message", "")

            try:
                rule_results = rules_engine.validate_single_rule(rule)
                real_errors, exec_errors = self._classify_errors(rule_results)

                if real_errors:
                    ddf_id = self._ddf_id(rule, version)
                    result.findings.append(
                        CoreRuleFinding(
                            rule_id=rule_id,
                            description=description,
                            message=action_message,
                            errors=real_errors,
                            ddf_id=ddf_id,
                            level=levels.get(ddf_id, Errors.ERROR),
                        )
                    )
                result.execution_errors.extend(exec_errors)

            except Exception as exc:
                # Rule crashed - an execution error, and not a rule that ran
                crashed += 1
                result.execution_errors.append(
                    {
                        "rule_id": rule_id,
                        "error": RULE_CRASHED,
                        "detail": repr(exc),
                    }
                )

        result.rules_executed = len(rules) - crashed
        return result

    # ------------------------------------------------------------------
    # Helper methods
    # ------------------------------------------------------------------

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

    def _load_error(self, error: str, detail: str) -> None:
        """Record a rule or CT load failure for this run's result."""
        self._load_errors.append({"rule_id": "", "error": error, "detail": detail})

    def _load_ct_packages(
        self, cache, CDISCLibraryService, PUBLISHED_CT_PACKAGES
    ) -> list:
        """Load the list of published CT packages, using disk cache if available."""
        # Try disk cache first
        cached = self._cache_manager.load_cached_ct_packages()
        if cached:
            cache.add(PUBLISHED_CT_PACKAGES, cached)
            return cached

        # Try in-memory cache
        cached = cache.get(PUBLISHED_CT_PACKAGES)
        if cached:
            return cached

        if not self._api_key:
            self._load_error(CT_NOT_LOADED, f"CT package list: {_NO_KEY}")
            return []

        try:
            library_service = CDISCLibraryService(self._api_key, cache)
            packages = library_service.get_all_ct_packages()
            ct_packages = [
                package.get("href", "").split("/")[-1] for package in packages
            ]
            cache.add(PUBLISHED_CT_PACKAGES, ct_packages)
            # Persist to disk
            if ct_packages:
                self._cache_manager.cache_ct_packages(ct_packages)
            else:
                self._load_error(CT_NOT_LOADED, f"CT package list: {_EMPTY}")
            return ct_packages
        except Exception as exc:
            self._load_error(CT_NOT_LOADED, f"CT package list: {exc!r}")
            return []

    def _load_ct_data(
        self, cache, CDISCLibraryService, ct_packages: list, ct_versions: set
    ) -> tuple[dict, list]:
        """
        Load CT package codelist data for the versions used in the USDM file.

        Returns (ct_package_metadata dict, list of loaded package names).
        """
        ct_package_metadata = {}
        loaded_packages = []

        if not ct_versions:
            return ct_package_metadata, loaded_packages

        library_service = None

        for ct_version in ct_versions:
            for ct_type in ["sdtmct", "ddfct"]:
                package_name = f"{ct_type}-{ct_version}"
                if package_name not in ct_packages:
                    continue

                # Try disk cache first
                cached_data = self._cache_manager.load_cached_ct_package_data(
                    package_name
                )
                if cached_data:
                    ct_package_metadata[package_name] = cached_data
                    loaded_packages.append(package_name)
                    continue

                # Download from CDISC Library
                if library_service is None:
                    if not self._api_key:
                        self._load_error(CT_NOT_LOADED, f"{package_name}: {_NO_KEY}")
                        continue
                    library_service = CDISCLibraryService(self._api_key, cache)

                try:
                    ct_data = library_service.get_codelist_terms_map(package_name)
                    if ct_data:
                        ct_package_metadata[package_name] = ct_data
                        loaded_packages.append(package_name)
                        # Persist to disk
                        self._cache_manager.cache_ct_package_data(package_name, ct_data)
                    else:
                        self._load_error(CT_NOT_LOADED, f"{package_name}: {_EMPTY}")
                except Exception as exc:
                    self._load_error(CT_NOT_LOADED, f"{package_name}: {exc!r}")

        return ct_package_metadata, loaded_packages

    def _load_rules(
        self, cache, CDISCLibraryService, get_rules_cache_key, version: str
    ) -> list:
        """Load validation rules, using disk cache → in-memory cache → CDISC Library."""
        cache_key = get_rules_cache_key("usdm", version)

        # Try disk cache first
        disk_rules = self._cache_manager.load_cached_rules("usdm", version)
        if disk_rules:
            # Also populate the in-memory cache for the engine
            for rule in disk_rules:
                rule_id = rule.get("core_id", "unknown")
                cache.add(f"{cache_key}/{rule_id}", rule)
            return disk_rules

        # Try in-memory cache
        rules = cache.get_all_by_prefix(cache_key)
        if rules:
            return rules

        # Download from CDISC Library
        if not self._api_key:
            self._load_error(RULES_NOT_LOADED, _NO_KEY)
            return []

        try:
            library_service = CDISCLibraryService(self._api_key, cache)
            result = library_service.get_rules_by_catalog("usdm", version)
            rules = result.get("rules", []) if isinstance(result, dict) else result
            actual_key = (
                result.get("key_prefix", cache_key)
                if isinstance(result, dict)
                else cache_key
            )

            for rule in rules:
                rule_id = rule.get("core_id", "unknown")
                cache.add(f"{actual_key}/{rule_id}", rule)

            if rules:
                self._cache_manager.cache_rules("usdm", version, rules)
            else:
                self._load_error(RULES_NOT_LOADED, _EMPTY)
            return rules
        except Exception as exc:
            self._load_error(RULES_NOT_LOADED, repr(exc))
            return []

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
