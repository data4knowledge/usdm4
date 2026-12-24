import os
import sys
import inspect
import importlib
import traceback
from pathlib import Path
from typing import List, Type
from usdm4.rules.rule_template import RuleTemplate
from usdm4.data_store.data_store import DataStore, DecompositionError
from usdm4.ct.cdisc.library import Library as CTLibrary
from usdm4.rules.results import RulesValidationResults


class RulesValidationEngine:
    def __init__(self, root_path: str, package_name: str):
        self.root_path = root_path
        # print(f"LIBRARY: {root_path}, {package_name}")
        self.library_path = os.path.join(self.root_path, "rules/library")
        # print(f"PATHS: {self.root_path}, {self.library_path}, {self.ct_path}")
        self.package_name = package_name
        self.rules: List[Type[RuleTemplate]] = []
        # Rule files that could not be loaded: rule id -> (exception, traceback)
        self.load_failures: dict[str, tuple[Exception, str]] = {}
        self._load_rules()

    def validate_rules(self, filename: str) -> RulesValidationResults:
        data_store, e = self._data_store(filename)
        if data_store:
            ct = CTLibrary(self.root_path)
            ct.load()
            config = {"data": data_store, "ct": ct}
            results = self._execute_rules(config)
        else:
            results = RulesValidationResults()
            results.add_exception("Decomposition", e)
        results.file_path = filename
        return results

    def levels(self) -> dict[str, int]:
        """The level of each rule in the library, by rule id."""
        rules = [rule_class() for rule_class in self.rules]
        return {rule._rule: rule._level for rule in rules}

    def _data_store(self, filename: str) -> DataStore:
        try:
            data_store = DataStore(filename)
            data_store.decompose()
            return data_store, None
        except DecompositionError as e:
            return None, e

    def _load_rules(self) -> None:
        """Load every rule file, in name order. A file that cannot be loaded is
        kept in ``load_failures`` and reported by ``_execute_rules``."""
        for file in sorted(Path(self.library_path).glob("rule_*.py")):
            try:
                self.rules.extend(self._load_rule_file(file))
            except Exception as e:
                self.load_failures[self._rule_id(file.stem)] = (
                    e,
                    traceback.format_exc(),
                )

    def _load_rule_file(self, file: Path) -> List[Type[RuleTemplate]]:
        # Create module name from file name, load using absolute path
        module_name = f"{self.package_name}.{file.stem}"
        spec = importlib.util.spec_from_file_location(module_name, str(file))
        if spec is None or spec.loader is None:
            raise ImportError(f"No module loader for '{file.name}'")

        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        rules = [
            obj
            for _, obj in inspect.getmembers(module, inspect.isclass)
            if issubclass(obj, RuleTemplate)
            and obj != RuleTemplate
            and obj.__module__.startswith(self.package_name)
        ]
        if not rules:
            raise ImportError(f"No rule class found in '{file.name}'")
        return rules

    @staticmethod
    def _rule_id(module_name: str) -> str:
        """The rule id from a rule's module name: ``rule_ddf00001`` -> ``DDF00001``."""
        return module_name.rsplit(".", 1)[-1].removeprefix("rule_").upper()

    def _execute_rules(self, config: dict) -> RulesValidationResults:
        results = RulesValidationResults()
        for rule_id, (e, trace) in self.load_failures.items():
            results.add_exception(rule_id, e, trace)
        for rule_class in self.rules:
            try:
                rule: RuleTemplate = rule_class()
            except Exception as e:
                results.add_exception(
                    self._rule_id(rule_class.__module__), e, traceback.format_exc()
                )
                continue
            try:
                # Execute the rule
                passed = rule.validate(config)
                if passed:
                    results.add_success(rule._rule)
                else:
                    results.add_failure(rule._rule, rule.errors())
            except NotImplementedError:
                # Rule not implemented yet
                results.add_not_implemented(rule._rule)
            except Exception as e:
                results.add_exception(rule._rule, e, f"{traceback.format_exc()}")
        return results
