"""
Data classes for CDISC CORE validation results.
"""

from dataclasses import dataclass, field
from typing import Any, ClassVar

from simple_error_log.error import Error
from simple_error_log.errors import Errors

from usdm4.base.validation_result import RuleStatus, ValidationResult


@dataclass
class CoreRuleFinding:
    """
    One CORE rule that reported errors.

    ``ddf_id`` is the CDISC DDF rule that the CORE rule implements, empty if it
    names none. ``level`` is the level of that DDF rule: CORE gives none itself.
    """

    rule_id: str
    description: str
    message: str
    errors: list[dict[str, Any]]
    ddf_id: str = ""
    level: int = Errors.ERROR

    @property
    def error_count(self) -> int:
        return len(self.errors)

    @property
    def level_text(self) -> str:
        return Error.LABEL[self.level].capitalize()

    @property
    def formatted_errors(self) -> list[dict[str, Any]]:
        return [self._format_error(error) for error in self.errors]

    def to_dict(self) -> dict:
        """The finding as plain types."""
        return {
            "rule_id": self.rule_id,
            "description": self.description,
            "message": self.message,
            "error_count": self.error_count,
            "errors": self.formatted_errors,
        }

    @staticmethod
    def _sanitise_value(obj: Any) -> Any:
        """
        Recursively convert non-standard types (e.g. jsonata JList) to
        plain Python types so the result is safe for JSON/YAML serialisation.
        """
        if obj is None or isinstance(obj, (bool, int, float, str)):
            return obj
        if isinstance(obj, dict):
            return {str(k): CoreRuleFinding._sanitise_value(v) for k, v in obj.items()}
        # Catch list, tuple, and list-like objects (e.g. jsonata.utils.JList)
        try:
            return [CoreRuleFinding._sanitise_value(item) for item in obj]
        except TypeError:
            return str(obj)

    @staticmethod
    def _format_error(error: dict[str, Any]) -> dict[str, Any]:
        """
        Extract the useful fields from a raw CORE engine error dict
        into a concise, readable form.
        """
        if not isinstance(error, dict):
            return {"detail": str(error)}

        formatted: dict[str, Any] = {}

        # Instance identity
        if "instance_id" in error:
            formatted["instance_id"] = error["instance_id"]
        if "entity" in error:
            formatted["entity"] = error["entity"]
        if "path" in error:
            formatted["path"] = error["path"]

        # Pull useful fields out of the value sub-dict
        value = error.get("value")
        if isinstance(value, dict):
            for key in ("name", "sectionNumber", "sectionTitle"):
                if key in value:
                    formatted[key] = value[key]
            # Include any check-related or domain-specific fields
            # (exclude the redundant identity keys already captured)
            skip = {
                "instanceType",
                "id",
                "path",
                "name",
                "sectionNumber",
                "sectionTitle",
            }
            extras = {
                k: CoreRuleFinding._sanitise_value(v)
                for k, v in value.items()
                if k not in skip
                and not k.endswith(".id")
                and not k.endswith(".name")
                and not k.endswith(".version")
            }
            if extras:
                formatted["details"] = extras
        elif value is not None:
            formatted["value"] = CoreRuleFinding._sanitise_value(value)

        # Any top-level error message from the engine
        if "error" in error and error["error"]:
            formatted["error"] = error["error"]
        if "message" in error and error["message"]:
            formatted["message"] = error["message"]

        return formatted if formatted else {"raw": error}


# ``error`` values of the execution errors that this package records itself
RULES_NOT_LOADED = "Rules not loaded"
CT_NOT_LOADED = "CT not loaded"
RULE_CRASHED = "Rule execution crashed"


@dataclass
class CoreValidationResult(ValidationResult):
    """
    Complete results from a CDISC CORE validation run.

    Attributes:
        findings: List of validation findings (real data issues).
        execution_errors: List of rule execution errors
            (rules that don't apply to this file's structure), and of
            failures to load the rules or the CT (see ``load_errors``).
        rules_executed: Total number of rules that ran. A rule that crashed
            is not counted; it is in ``execution_errors``.
        ct_packages_available: Number of CT packages known to CDISC Library.
        ct_packages_loaded: List of CT package names actually loaded.
        file_path: Path to the validated file.
        version: USDM version used for validation.
    """

    ENGINE: ClassVar[str] = "CORE"

    findings: list[CoreRuleFinding] = field(default_factory=list)
    execution_errors: list[dict[str, Any]] = field(default_factory=list)
    rules_executed: int = 0
    ct_packages_available: int = 0
    ct_packages_loaded: list[str] = field(default_factory=list)
    file_path: str = ""
    version: str = "4-0"

    @property
    def is_valid(self) -> bool:
        """True if rules ran and nothing worse than a warning was found."""
        return self.rules_executed > 0 and all(
            finding.level < Errors.ERROR for finding in self.findings
        )

    @property
    def finding_count(self) -> int:
        """Total number of individual validation errors across all findings."""
        return sum(f.error_count for f in self.findings)

    def status_count(self, status: RuleStatus) -> int:
        """A rule with an execution error that did not crash it counts as a
        success, if it found nothing: CORE logs one when a rule does not apply."""
        match status:
            case RuleStatus.SUCCESS:
                return self.rules_executed - len(self.findings)
            case RuleStatus.FAILURE:
                return len(self.findings)
            case RuleStatus.EXCEPTION:
                return sum(
                    e.get("error") == RULE_CRASHED for e in self.execution_errors
                )
            case RuleStatus.NOT_IMPLEMENTED:
                return 0

    @property
    def execution_error_count(self) -> int:
        return len(self.execution_errors)

    @property
    def load_errors(self) -> list[str]:
        """The execution errors that record a failure to load the rules or the CT."""
        return [
            f"{e['error']}: {e['detail']}"
            for e in self.execution_errors
            if e.get("error") in (RULES_NOT_LOADED, CT_NOT_LOADED)
        ]

    def format_text(self) -> str:
        """Format results as a human-readable text report."""
        lines = []
        lines.append("=" * 60)
        lines.append("USDM CORE Validation Report")
        lines.append("=" * 60)
        lines.append(f"File: {self.file_path}")
        lines.append(f"USDM Version: {self.version}")
        lines.append(f"Rules executed: {self.rules_executed}")
        lines.append(f"CT packages available: {self.ct_packages_available}")
        loaded = (
            ", ".join(self.ct_packages_loaded) if self.ct_packages_loaded else "None"
        )
        lines.append(f"CT packages loaded: {loaded}")
        lines.extend(self.load_errors)
        lines.append("")

        rule_errors = self.execution_error_count - len(self.load_errors)
        if self.rules_executed == 0:
            lines.append("NOT VALIDATED - No rules ran.")
            if rule_errors > 0:
                lines.append(f"({rule_errors} rule execution errors)")
            return "\n".join(lines)

        if not self.findings and rule_errors == 0:
            lines.append("Validation PASSED - No issues found.")
            return "\n".join(lines)

        if not self.findings:
            lines.append("Validation PASSED - No data issues found.")
            lines.append(
                f"(Note: {rule_errors} rule execution errors - "
                "these rules may not apply to all entity types)"
            )
            return "\n".join(lines)

        if self.is_valid:
            lines.append(f"Validation PASSED - {self.finding_count} warning(s):")
        else:
            lines.append(f"Found {self.finding_count} validation issue(s):")
        if rule_errors > 0:
            lines.append(f"(Plus {rule_errors} rule execution errors)")
        lines.append("-" * 60)

        for finding in self.findings:
            lines.append(f"\nRule: {finding.rule_id}")
            if finding.ddf_id:
                lines.append(f"DDF rule: {finding.ddf_id}")
            lines.append(f"Level: {finding.level_text}")
            if finding.description:
                lines.append(f"Description: {finding.description}")
            if finding.message:
                lines.append(f"Message: {finding.message}")
            lines.append(f"Errors ({finding.error_count}):")
            for error in finding.errors[:10]:
                fe = CoreRuleFinding._format_error(error)
                entity = fe.get("entity", "")
                iid = fe.get("instance_id", "")
                path = fe.get("path", "")
                parts = []
                if entity and iid:
                    parts.append(f"{entity} ({iid})")
                if path:
                    parts.append(path)
                details = fe.get("details")
                if details:
                    extras = ", ".join(f"{k}={v}" for k, v in details.items())
                    parts.append(extras)
                lines.append(f"  - {' | '.join(parts) if parts else error}")
            if finding.error_count > 10:
                lines.append(f"  ... and {finding.error_count - 10} more")

        lines.append("")
        lines.append("=" * 60)
        return "\n".join(lines)

    def to_dict(self) -> dict:
        """Convert to a JSON-serialisable dictionary."""
        return {
            "file": self.file_path,
            "version": self.version,
            "is_valid": self.is_valid,
            "rules_executed": self.rules_executed,
            "finding_count": self.finding_count,
            "execution_error_count": self.execution_error_count,
            "load_errors": self.load_errors,
            "ct_packages_available": self.ct_packages_available,
            "ct_packages_loaded": self.ct_packages_loaded,
            "findings": [finding.to_dict() for finding in self.findings],
        }

    def outcome_rows(self) -> list[dict]:
        """Only the rules that found something: CORE does not say which of the
        others applied to the file."""
        return [
            {
                **finding.to_dict(),
                "ddf_id": finding.ddf_id,
                "status": RuleStatus.FAILURE.value,
                "level": finding.level_text,
            }
            for finding in self.findings
        ]

    def report(self) -> dict:
        """As the base report, with what only CORE has at the end."""
        return {
            **super().report(),
            "version": self.version,
            "execution_error_count": self.execution_error_count,
            "load_errors": self.load_errors,
            "ct_packages_available": self.ct_packages_available,
            "ct_packages_loaded": self.ct_packages_loaded,
        }

    def to_errors(self) -> Errors:
        """Convert findings, and any failure to load the rules or the CT, to an
        :class:`~simple_error_log.errors.Errors` instance."""
        errors = Errors()
        if self.rules_executed == 0:
            errors.error(self.NO_RULES)
        for message in self.load_errors:
            errors.error(message)
        for finding in self.findings:
            for formatted in finding.formatted_errors:
                # Build a concise, human-readable message
                parts = []
                entity = formatted.get("entity", "")
                instance_id = formatted.get("instance_id", "")
                path = formatted.get("path", "")
                if entity and instance_id:
                    parts.append(f"{entity} ({instance_id})")
                elif instance_id:
                    parts.append(instance_id)
                if path:
                    parts.append(f"at {path}")
                location = " ".join(parts)

                detail = formatted.get("detail", "")
                description = finding.message or finding.description
                if detail:
                    description = f"{description}: {detail}"
                if location:
                    message = f"{description} [{location}]"
                else:
                    message = description
                errors.add(message, error_type=finding.rule_id, level=finding.level)
        return errors
