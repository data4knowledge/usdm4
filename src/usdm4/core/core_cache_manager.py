"""
Cache manager for CDISC CORE validation resources.

Manages a configurable cache directory for what CORE validation needs from the
CDISC Library (rules, CT packages), so it persists across validation runs and
package upgrades. Nothing else in ``usdm4.core`` downloads.

The default cache location is platform-appropriate:
- macOS:   ~/Library/Caches/usdm4/core/
- Windows: %LOCALAPPDATA%/usdm4/Cache/core/
- Linux:   ~/.cache/usdm4/core/
"""

import json
import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from platformdirs import user_cache_dir

from usdm4.utility.cdisc_library import (
    CDISCLibraryError,
    cdisc_api_key,
    require_api_key,
)

logger = logging.getLogger(__name__)


def default_cache_dir() -> Path:
    """Return the platform-appropriate default cache directory.

    - macOS:   ~/Library/Caches/usdm4/core/
    - Windows: %LOCALAPPDATA%/usdm4/Cache/core/
    - Linux:   ~/.cache/usdm4/core/  (respects $XDG_CACHE_HOME)
    """
    return Path(user_cache_dir("usdm4")) / "core"


@dataclass
class CacheStatus:
    """Result of a cache readiness check.

    Attributes:
        ready: ``True`` when all pre-fetchable resources are present.
        has_rules: Validation rules for the requested version are cached.
        has_ct_index: The CT package index is cached.
        cache_dir: The resolved cache directory path.
        details: Human-readable list of what is missing (empty when ready).
    """

    ready: bool = False
    has_rules: bool = False
    has_ct_index: bool = False
    cache_dir: str = ""
    details: list[str] = field(default_factory=list)


class CoreCacheManager:
    """
    Manages the local cache directory for CDISC CORE validation resources.

    Resources cached, all from the CDISC Library API (API key required):

    - Validation rules
    - CT package index and codelist data

    The cache directory is configurable.  The default location is
    platform-appropriate (see :func:`default_cache_dir`).

    Args:
        cache_dir: Path to the cache directory.  If ``None``, uses the
            platform default.
    """

    def __init__(self, cache_dir: Optional[str] = None):
        if cache_dir is not None:
            # Absolute, because the working directory changes during a run
            self._cache_dir = Path(cache_dir).absolute()
        else:
            self._cache_dir = default_cache_dir()
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Directory layout
    # ------------------------------------------------------------------

    @property
    def cache_dir(self) -> Path:
        """The root cache directory path."""
        return self._cache_dir

    # ------------------------------------------------------------------
    # Readiness check
    # ------------------------------------------------------------------

    def is_populated(self, version: str = "4-0") -> CacheStatus:
        """Check whether all pre-fetchable resources are present.

        This looks only at local files — no network calls, no API key
        needed.  A rule list or CT package index that is empty or cannot be
        read counts as missing.

        Args:
            version: USDM version string (e.g. ``"4-0"``).

        Returns:
            A :class:`CacheStatus` describing what is present and what is
            missing.
        """
        missing: list[str] = []

        has_rules = self._has_rules(version)
        if not has_rules:
            missing.append(f"USDM validation rules (version {version})")

        has_ct_index = self._has_ct_index()
        if not has_ct_index:
            missing.append("CT package index")

        return CacheStatus(
            ready=len(missing) == 0,
            has_rules=has_rules,
            has_ct_index=has_ct_index,
            cache_dir=str(self._cache_dir),
            details=missing,
        )

    def _has_rules(self, version: str) -> bool:
        return bool(self.load_cached_rules("usdm", version))

    def _has_ct_index(self) -> bool:
        return bool(self.load_cached_ct_packages())

    # ------------------------------------------------------------------
    # Prepare / update
    # ------------------------------------------------------------------

    def prepare(
        self,
        version: str = "4-0",
        api_key: Optional[str] = None,
    ) -> CacheStatus:
        """Download the rules and the CT package index.

        Returns immediately if the cache is already fully populated.
        Otherwise downloads only what is missing.

        CT codelist data for specific ``codeSystemVersion`` values used
        in a file is *not* pre-fetched here — it is downloaded on demand
        during validation because the required versions vary per file.

        Args:
            version: USDM version string (e.g. ``"4-0"``).
            api_key: CDISC Library API key.  If ``None``, falls back to
                the ``CDISC_LIBRARY_API_KEY`` environment variable.

        Returns:
            A :class:`CacheStatus` reflecting the state of the cache
            after the operation.
        """
        status = self.is_populated(version)
        if status.ready:
            logger.info("CORE cache is already populated at %s", self._cache_dir)
            return status

        for fetch in (
            lambda: self.rules(version, api_key),
            lambda: self.ct_packages(api_key),
        ):
            try:
                fetch()
            except CDISCLibraryError as e:
                logger.warning("CORE cache: %s", e)
        return self.is_populated(version)

    def refresh(
        self,
        version: str = "4-0",
        api_key: Optional[str] = None,
    ) -> CacheStatus:
        """Download everything again and replace the cache.

        The download goes into a new folder beside the cache, which takes the
        place of the cache only when everything was received.  Otherwise the
        cache is left as it was.

        CT codelist data is not part of the download (see :meth:`prepare`),
        so after a refresh it is fetched again on demand.

        Args:
            version: USDM version string (e.g. ``"4-0"``).
            api_key: CDISC Library API key.  If ``None``, falls back to
                the ``CDISC_LIBRARY_API_KEY`` environment variable.

        Returns:
            A :class:`CacheStatus`: ready when the cache was replaced,
            otherwise not ready with ``details`` naming what was not received.

        Raises:
            CDISCLibraryError: If there is no API key.
        """
        key = cdisc_api_key(api_key)
        require_api_key(key)
        current = self._cache_dir.resolve()
        new_dir = current.with_name(f"{current.name}.new")
        shutil.rmtree(new_dir, ignore_errors=True)
        try:
            new = CoreCacheManager(str(new_dir))
            status = new.prepare(version, key)
            status.cache_dir = str(self._cache_dir)
            if status.ready:
                self._swap(current, new_dir)
            return status
        finally:
            shutil.rmtree(new_dir, ignore_errors=True)

    @staticmethod
    def _swap(current: Path, new_dir: Path) -> None:
        """Put the new folder in place of the current one, or change nothing."""
        old_dir = current.with_name(f"{current.name}.old")
        shutil.rmtree(old_dir, ignore_errors=True)
        current.rename(old_dir)
        try:
            new_dir.rename(current)
        except OSError:
            old_dir.rename(current)
            raise
        shutil.rmtree(old_dir, ignore_errors=True)

    # ------------------------------------------------------------------
    # From the cache, or else from the CDISC Library
    # ------------------------------------------------------------------

    def rules(self, version: str = "4-0", api_key: Optional[str] = None) -> list[dict]:
        """
        The CORE rules for a USDM version.

        Raises:
            CDISCLibraryError: If they are not in the cache and not received.
        """
        if cached := self.load_cached_rules("usdm", version):
            return cached
        rules = self._fetch(
            f"rules for USDM {version}",
            lambda library: library.get_rules_by_catalog("usdm", version)["rules"],
            api_key,
        )
        self.cache_rules("usdm", version, rules)
        return rules

    def ct_packages(self, api_key: Optional[str] = None) -> list[str]:
        """
        The names of the published CT packages.

        Raises:
            CDISCLibraryError: If they are not in the cache and not received.
        """
        if cached := self.load_cached_ct_packages():
            return cached
        packages = self._fetch(
            "CT package list",
            lambda library: [
                package["href"].split("/")[-1]
                for package in library.get_all_ct_packages()
            ],
            api_key,
        )
        self.cache_ct_packages(packages)
        return packages

    def ct_package_data(self, package: str, api_key: Optional[str] = None) -> dict:
        """
        The codelists of a CT package, such as ``sdtmct-2025-09-26``.

        Raises:
            CDISCLibraryError: If they are not in the cache and not received.
        """
        if cached := self.load_cached_ct_package_data(package):
            return cached
        data = self._fetch(
            package, lambda library: library.get_codelist_terms_map(package), api_key
        )
        self.cache_ct_package_data(package, data)
        return data

    @staticmethod
    def _fetch(name: str, ask: Callable[[Any], Any], api_key: Optional[str]) -> Any:
        """What the CDISC Library answers, through the engine's client. It is
        never empty: that, and any failure, is a ``CDISCLibraryError``."""
        # Deferred import to avoid import-time side effects
        from cdisc_rules_engine.config import config
        from cdisc_rules_engine.services.cache import CacheServiceFactory
        from cdisc_rules_engine.services.cdisc_library_service import (
            CDISCLibraryService,
        )

        logger.info("Downloading %s ...", name)
        try:
            key = cdisc_api_key(api_key)
            require_api_key(key)
            cache = CacheServiceFactory(config).get_cache_service()
            answer = ask(CDISCLibraryService(key, cache))
        except Exception as e:
            reason = e if isinstance(e, CDISCLibraryError) else repr(e)
            raise CDISCLibraryError(f"{name}: {reason}") from e
        if not answer:
            raise CDISCLibraryError(f"{name}: the CDISC Library returned nothing")
        return answer

    # ------------------------------------------------------------------
    # Clear
    # ------------------------------------------------------------------

    def clear(self) -> None:
        """Remove all cached resources. They will be re-downloaded on next use."""
        if self._cache_dir.exists():
            shutil.rmtree(self._cache_dir)
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Disk cache: rules
    # ------------------------------------------------------------------

    def cache_rules(self, standard: str, version: str, rules: list) -> None:
        """
        Persist downloaded rules to disk cache so they survive process restarts.

        Args:
            standard: The standard name (e.g. "usdm")
            version: The version (e.g. "4-0")
            rules: List of rule dicts from CDISC Library
        """
        rules_dir = self._cache_dir / "rules" / standard
        rules_dir.mkdir(parents=True, exist_ok=True)
        rules_file = rules_dir / f"{version}.json"
        with open(rules_file, "w", encoding="utf-8") as f:
            json.dump(rules, f)

    def load_cached_rules(self, standard: str, version: str) -> Optional[list]:
        """
        Load rules from the disk cache.

        Args:
            standard: The standard name (e.g. "usdm")
            version: The version (e.g. "4-0")

        Returns:
            List of rule dicts, or None if not cached.
        """
        rules_file = self._cache_dir / "rules" / standard / f"{version}.json"
        if not rules_file.exists():
            return None
        try:
            with open(rules_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None

    # ------------------------------------------------------------------
    # Disk cache: CT packages
    # ------------------------------------------------------------------

    def cache_ct_packages(self, packages: list) -> None:
        """
        Persist the list of published CT package names to disk.

        Args:
            packages: List of CT package name strings
        """
        ct_dir = self._cache_dir / "ct"
        ct_dir.mkdir(parents=True, exist_ok=True)
        ct_file = ct_dir / "published_packages.json"
        with open(ct_file, "w", encoding="utf-8") as f:
            json.dump(packages, f)

    def load_cached_ct_packages(self) -> Optional[list]:
        """
        Load the list of published CT packages from disk cache.

        Returns:
            List of package name strings, or None if not cached.
        """
        ct_file = self._cache_dir / "ct" / "published_packages.json"
        if not ct_file.exists():
            return None
        try:
            with open(ct_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None

    def cache_ct_package_data(self, package_name: str, data: dict) -> None:
        """
        Persist CT package codelist data to disk.

        Args:
            package_name: Package name (e.g. "sdtmct-2025-09-26")
            data: The codelist terms map data
        """
        ct_data_dir = self._cache_dir / "ct" / "data"
        ct_data_dir.mkdir(parents=True, exist_ok=True)
        # Use a safe filename
        safe_name = package_name.replace("/", "_")
        ct_file = ct_data_dir / f"{safe_name}.json"
        with open(ct_file, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def load_cached_ct_package_data(self, package_name: str) -> Optional[dict]:
        """
        Load CT package codelist data from disk cache.

        Args:
            package_name: Package name (e.g. "sdtmct-2025-09-26")

        Returns:
            The codelist terms map data, or None if not cached.
        """
        safe_name = package_name.replace("/", "_")
        ct_file = self._cache_dir / "ct" / "data" / f"{safe_name}.json"
        if not ct_file.exists():
            return None
        try:
            with open(ct_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None
