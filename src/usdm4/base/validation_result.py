"""What the results of the two validation engines have in common."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import ClassVar

from simple_error_log.errors import Errors


class RuleStatus(str, Enum):
    SUCCESS = "Success"
    FAILURE = "Failure"
    EXCEPTION = "Exception"
    NOT_IMPLEMENTED = "Not Implemented"


class ValidationResult(ABC):
    """
    The result of one validation run, whichever engine made it.

    A file is valid if rules ran and nothing worse than a warning was found.
    ``to_dict`` is not part of this interface: what it returns differs per
    engine. ``report`` has the same layout for both.
    """

    ENGINE: ClassVar[str]
    NO_RULES: ClassVar[str] = "Not validated: no rules ran"

    file_path: str

    @property
    @abstractmethod
    def is_valid(self) -> bool:
        """True if rules ran and nothing worse than a warning was found."""

    @property
    @abstractmethod
    def rules_executed(self) -> int:
        """The number of rules that ran to the end."""

    @property
    @abstractmethod
    def finding_count(self) -> int:
        """The number of errors and warnings found by all rules."""

    @abstractmethod
    def status_count(self, status: RuleStatus) -> int:
        """The number of rules with this status."""

    @abstractmethod
    def outcome_rows(self) -> list[dict]:
        """One row per rule outcome: ``rule_id``, ``status``, ``error_count``
        and the detail that the engine gives."""

    @abstractmethod
    def to_errors(self) -> Errors:
        """Everything found, as one ``Errors``."""

    @abstractmethod
    def format_text(self) -> str:
        """Everything found, as a report to read."""

    def report(self) -> dict:
        """The result as plain types, ready for YAML or JSON."""
        return {
            "file": self.file_path,
            "engine": self.ENGINE,
            "is_valid": self.is_valid,
            "rules_executed": self.rules_executed,
            "finding_count": self.finding_count,
            "counts": {
                status.value.lower().replace(" ", "_"): self.status_count(status)
                for status in RuleStatus
            },
            "outcomes": self.outcome_rows(),
        }
