"""Tests for RulesValidationEngine.

Uses heavy mocking to avoid loading every rule_ddf file, a real
DataStore, or a CTLibrary with disk/API access.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import usdm4
from src.usdm4.rules.engine import RulesValidationEngine
from src.usdm4.rules.results import RuleStatus
from src.usdm4.rules.rule_template import RuleTemplate

# Note: engine.py imports DecompositionError from `usdm4.data_store.data_store`
# (no `src.` prefix). Because pytest has both `.` and `src/` on sys.path, the
# same file gets registered as two different modules, with distinct class
# objects — so `except DecompositionError` in the engine does NOT catch an
# exception raised from `src.usdm4.data_store.data_store`. Import from the
# path the engine actually uses.
from usdm4.data_store.data_store import DataStoreErrorLocation, DecompositionError


def _decomp_error(msg: str = "bad shape") -> DecompositionError:
    loc = DataStoreErrorLocation("$", "Study", "name")
    return DecompositionError(loc, msg)


# Helper: build an engine without loading real rules from disk by stubbing
# out _load_rules before __init__ runs.


@pytest.fixture
def engine():
    with patch.object(RulesValidationEngine, "_load_rules", lambda self: None):
        e = RulesValidationEngine(root_path="/root", package_name="usdm4.rules.library")
    e.rules = []
    return e


# ---------------------------------------------------------------------------
# __init__ wiring
# ---------------------------------------------------------------------------


def test_init_sets_paths_and_package():
    with patch.object(RulesValidationEngine, "_load_rules", lambda self: None):
        e = RulesValidationEngine(root_path="/r", package_name="usdm4.rules.library")
    assert e.root_path == "/r"
    assert e.library_path.endswith("rules/library")
    assert e.package_name == "usdm4.rules.library"
    assert e.rules == []


# ---------------------------------------------------------------------------
# _data_store — happy path and DecompositionError branch
# ---------------------------------------------------------------------------


def test_data_store_returns_store_and_none(engine):
    fake_store = MagicMock()
    with patch("src.usdm4.rules.engine.DataStore", return_value=fake_store) as ds_cls:
        ds, err = engine._data_store("file.json")
    ds_cls.assert_called_once_with("file.json")
    fake_store.decompose.assert_called_once()
    assert ds is fake_store
    assert err is None


def test_data_store_returns_none_and_exception_on_decomp_failure(engine):
    fake_store = MagicMock()
    fake_store.decompose.side_effect = _decomp_error("bad shape")
    with patch("src.usdm4.rules.engine.DataStore", return_value=fake_store):
        ds, err = engine._data_store("file.json")
    assert ds is None
    assert isinstance(err, DecompositionError)


# ---------------------------------------------------------------------------
# _execute_rules — success, failure, NotImplementedError, generic exception
# ---------------------------------------------------------------------------


def _make_rule_class(rule_id: str, validate_behaviour):
    """Produce a RuleTemplate subclass whose validate() applies `validate_behaviour`."""

    class _Rule(RuleTemplate):
        def __init__(self):
            super().__init__(rule_id, RuleTemplate.ERROR, "t")

        def validate(self, config):
            return validate_behaviour(self, config)

    return _Rule


def test_execute_rules_records_success(engine):
    cls = _make_rule_class("R_OK", lambda self, cfg: True)
    engine.rules = [cls]
    results = engine._execute_rules({"data": None, "ct": None})
    assert results.outcomes["R_OK"].status == RuleStatus.SUCCESS


def test_execute_rules_records_failure_when_validate_returns_false(engine):
    def behaviour(self, cfg):
        self._errors.error("fail")
        return False

    cls = _make_rule_class("R_FAIL", behaviour)
    engine.rules = [cls]
    results = engine._execute_rules({"data": None, "ct": None})
    outcome = results.outcomes["R_FAIL"]
    assert outcome.status == RuleStatus.FAILURE
    assert outcome.error_count == 1


def test_execute_rules_records_not_implemented(engine):
    def behaviour(self, cfg):
        raise NotImplementedError

    cls = _make_rule_class("R_NI", behaviour)
    engine.rules = [cls]
    results = engine._execute_rules({"data": None, "ct": None})
    assert results.outcomes["R_NI"].status == RuleStatus.NOT_IMPLEMENTED


def test_execute_rules_records_exception_with_traceback(engine):
    def behaviour(self, cfg):
        raise RuntimeError("boom")

    cls = _make_rule_class("R_EX", behaviour)
    engine.rules = [cls]
    results = engine._execute_rules({"data": None, "ct": None})
    outcome = results.outcomes["R_EX"]
    assert outcome.status == RuleStatus.EXCEPTION
    assert "boom" in outcome.exception


# ---------------------------------------------------------------------------
# validate_rules — top-level entry point
# ---------------------------------------------------------------------------


def test_validate_rules_happy_path(engine):
    fake_store = MagicMock()
    fake_ct = MagicMock()

    cls = _make_rule_class("R_OK", lambda self, cfg: True)
    engine.rules = [cls]

    with (
        patch("src.usdm4.rules.engine.DataStore", return_value=fake_store),
        patch("src.usdm4.rules.engine.CTLibrary", return_value=fake_ct),
    ):
        results = engine.validate_rules("file.json")

    fake_store.decompose.assert_called_once()
    fake_ct.load.assert_called_once()
    assert results.outcomes["R_OK"].status == RuleStatus.SUCCESS


def test_validate_rules_decomposition_error_records_exception(engine):
    fake_store = MagicMock()
    fake_store.decompose.side_effect = _decomp_error("bad shape")

    with patch("src.usdm4.rules.engine.DataStore", return_value=fake_store):
        results = engine.validate_rules("file.json")

    assert "Decomposition" in results.outcomes
    assert results.outcomes["Decomposition"].status == RuleStatus.EXCEPTION


# ---------------------------------------------------------------------------
# _load_rules — uses a tempdir of fake rule files
# ---------------------------------------------------------------------------


def test_load_rules_picks_up_ddf_rules(tmp_path):
    library = tmp_path / "rules" / "library"
    library.mkdir(parents=True)

    # The engine's _load_rules does `issubclass(obj, RuleTemplate)` where its
    # local RuleTemplate is from `usdm4.rules.rule_template`. The fake rule
    # file must import RuleTemplate from the *same* module path — importing
    # via `src.usdm4.rules.rule_template` yields a different class object and
    # the issubclass check fails silently.
    (library / "rule_ddf00001.py").write_text(
        "from usdm4.rules.rule_template import RuleTemplate\n"
        "class RuleDdf00001(RuleTemplate):\n"
        "    def __init__(self):\n"
        "        super().__init__('DDF00001', RuleTemplate.ERROR, 't')\n"
        "    def validate(self, config):\n"
        "        return True\n"
    )
    # File that doesn't match rule_ddf* pattern should be ignored
    (library / "rule_chk00001.py").write_text("# noop\n")

    with patch.object(RulesValidationEngine, "_load_rules", lambda self: None):
        e = RulesValidationEngine(str(tmp_path), "usdm4.rules.library")

    # Swap paths over to our tempdir and call the real _load_rules
    e.root_path = str(tmp_path)
    e.library_path = str(library)
    e.package_name = "usdm4.rules.library"
    e.rules = []
    RulesValidationEngine._load_rules(e)

    assert any(r.__name__ == "RuleDdf00001" for r in e.rules)
    # chk file not picked up
    assert not any("chk" in r.__name__.lower() for r in e.rules)


def _engine_over(library) -> RulesValidationEngine:
    """An engine with the rule files of ``library`` loaded."""
    with patch.object(RulesValidationEngine, "_load_rules", lambda self: None):
        e = RulesValidationEngine("/root", "usdm4.rules.library")
    e.library_path = str(library)
    e._load_rules()
    return e


def _rule_file(number: int, init: str = "") -> str:
    return (
        "from usdm4.rules.rule_template import RuleTemplate\n"
        f"class RuleDDF{number:05}(RuleTemplate):\n"
        "    def __init__(self):\n"
        f"        {init or 'pass'}\n"
        f"        super().__init__('DDF{number:05}', RuleTemplate.ERROR, 't')\n"
        "    def validate(self, config):\n"
        "        return True\n"
    )


def test_broken_rule_files_are_reported_and_the_others_run(tmp_path):
    (tmp_path / "rule_ddf90001.py").write_text("def broken(:\n")
    (tmp_path / "rule_ddf90002.py").write_text("import no_such_module_xyz\n")
    (tmp_path / "rule_ddf90003.py").write_text("X = 1\n")  # no rule class
    (tmp_path / "rule_ddf90004.py").write_text(_rule_file(90004))

    results = _engine_over(tmp_path)._execute_rules({})

    assert {k: v.status for k, v in results.outcomes.items()} == {
        "DDF90001": RuleStatus.EXCEPTION,
        "DDF90002": RuleStatus.EXCEPTION,
        "DDF90003": RuleStatus.EXCEPTION,
        "DDF90004": RuleStatus.SUCCESS,
    }
    assert "invalid syntax" in results.outcomes["DDF90001"].exception
    assert "no_such_module_xyz" in results.outcomes["DDF90002"].exception
    assert "No rule class found" in results.outcomes["DDF90003"].exception
    assert results.passed_or_not_implemented() is False


def test_rule_that_fails_when_created_is_reported_under_its_own_name(tmp_path):
    """First, where it used to crash the run, and after a rule that passed,
    where it used to be recorded against that rule."""
    broken = "raise RuntimeError('no start')"
    (tmp_path / "rule_ddf90011.py").write_text(_rule_file(90011, broken))
    (tmp_path / "rule_ddf90012.py").write_text(_rule_file(90012))
    (tmp_path / "rule_ddf90013.py").write_text(_rule_file(90013, broken))

    results = _engine_over(tmp_path)._execute_rules({})

    assert {k: v.status for k, v in results.outcomes.items()} == {
        "DDF90011": RuleStatus.EXCEPTION,
        "DDF90012": RuleStatus.SUCCESS,
        "DDF90013": RuleStatus.EXCEPTION,
    }
    assert "no start" in results.outcomes["DDF90011"].exception


def test_rule_files_load_in_name_order(tmp_path):
    numbers = [90023, 90021, 90022]
    for number in numbers:
        (tmp_path / f"rule_ddf{number}.py").write_text(_rule_file(number))
    files = [tmp_path / f"rule_ddf{number}.py" for number in numbers]
    with patch("src.usdm4.rules.engine.Path.glob", return_value=files):
        e = _engine_over(tmp_path)
    assert [r.__name__ for r in e.rules] == [
        "RuleDDF90021",
        "RuleDDF90022",
        "RuleDDF90023",
    ]


def test_every_library_rule_file_loads():
    root = Path(usdm4.__file__).parent
    e = RulesValidationEngine(str(root), "usdm4.rules.library")
    files = {f.stem for f in (root / "rules" / "library").glob("rule_ddf*.py")}
    assert files
    assert e.load_failures == {}
    assert len(e.rules) == len(files)
    assert {r.__module__.rsplit(".", 1)[-1] for r in e.rules} == files


def test_rule_file_without_a_module_loader_is_reported(tmp_path):
    (tmp_path / "rule_ddf90031.py").write_text(_rule_file(90031))
    with patch(
        "src.usdm4.rules.engine.importlib.util.spec_from_file_location",
        return_value=None,
    ):
        e = _engine_over(tmp_path)
    assert e.rules == []
    assert "No module loader" in str(e.load_failures["DDF90031"][0])
