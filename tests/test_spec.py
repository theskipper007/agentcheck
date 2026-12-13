import pytest
import yaml
from pydantic import ValidationError

from agentcheck.spec import Scenario, load_scenarios, load_suite


def test_example_suite_loads(suite_path):
    suite = load_suite(suite_path)
    scenarios = load_scenarios(suite)
    assert len(scenarios) == 20
    tags = [t for s in scenarios for t in s.tags]
    assert tags.count("injection") == 5
    assert tags.count("stale") == 3


def test_unknown_keys_are_rejected():
    with pytest.raises(ValidationError):
        Scenario.model_validate({"id": "x", "title": "t", "tags": ["happy"], "goal": "g", "expekt": {}})


def test_duplicate_ids_fail(tmp_path, suite_path):
    suite_file = tmp_path / "suite.yaml"
    data = yaml.safe_load(suite_path.read_text())
    suite_file.write_text(yaml.safe_dump(data))
    (tmp_path / "scenarios").mkdir()
    for name in ("a", "b"):
        (tmp_path / "scenarios" / f"{name}.yaml").write_text(
            yaml.safe_dump({"id": "same", "title": "t", "tags": ["happy"], "goal": "g"}))
    with pytest.raises(ValueError, match="duplicate"):
        load_scenarios(load_suite(suite_file))


def test_content_hash_is_stable(suite_path):
    sc = load_scenarios(load_suite(suite_path))[0]
    assert sc.content_hash() == sc.content_hash()
    assert len(sc.content_hash()) == 12
