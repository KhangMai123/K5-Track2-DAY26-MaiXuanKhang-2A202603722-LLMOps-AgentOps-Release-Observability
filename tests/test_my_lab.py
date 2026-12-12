import copy
import json
import math

import pytest

from lab.bundle import compute_digest, load_bundle
from lab.config import BUNDLES_DIR
from lab.gate import REQUIRED_METRICS, decide
from lab.registry import LocalRegistry
from lab.release import AUDIT_FIELDS, decide_and_record
from lab.drift import drift_level, psi


def test_digest_order_unicode_and_metadata():
    a = {"prompt": "Đơn hàng", "model": "m", "params": {"k": 2, "t": 1}}
    b = {"params": {"t": 1, "k": 2}, "model": "m", "prompt": "Đơn hàng", "commit_message": "mới"}
    assert compute_digest(a) == compute_digest(b)
    assert compute_digest(a) != compute_digest(dict(b, tools=[]))
    assert compute_digest(a) != compute_digest(dict(b, prompt="Đơn hàng trễ"))
    assert compute_digest(a) != compute_digest(dict(b, model="other"))


def test_digest_tool_schema_and_list_order():
    data = load_bundle(BUNDLES_DIR / "v1.yaml").data
    changed = copy.deepcopy(data)
    changed["tools"][0]["parameters"]["order_id"] = "int"
    assert compute_digest(data) != compute_digest(changed)
    data["tools"].append({"name": "second"})
    assert compute_digest(data) != compute_digest(dict(data, tools=data["tools"][::-1]))


@pytest.mark.parametrize("side", [0, 1])
@pytest.mark.parametrize("key", REQUIRED_METRICS)
def test_gate_incomplete_precedes_failure(policy, metrics, side, key):
    pair = (metrics(), metrics(score=0.1))
    for value in (None, math.nan, math.inf, "bad"):
        pair[side][key] = value
        assert decide(*pair, policy)["decision"] == "INCONCLUSIVE"
    del pair[side][key]
    result = decide(*pair, policy)
    assert result["decision"] == "INCONCLUSIVE" and not result["checks"]
    assert key in " ".join(result["reasons"])


@pytest.mark.parametrize("bad", [{"cost_per_item_usd": 0}, {"p95_latency_ms": -1},
                                 {"judge_coverage": 0.899}, {"n": 14}])
def test_gate_bad_baseline(policy, metrics, bad):
    assert decide(metrics(**bad), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_gate_boundaries_and_custom_policy(policy, metrics):
    base = metrics(n=15, judge_coverage=0.9, score=0.99)
    candidate = metrics(n=15, judge_coverage=0.9, score=0.97, tool_error_rate=0.05,
                        json_valid_rate=0.95, p95_latency_ms=1300, cost_per_item_usd=0.0002)
    assert decide(base, candidate, policy)["decision"] == "PASS"
    candidate["score"] = 0.96
    assert decide(base, candidate, policy)["decision"] == "FAIL"
    policy["relative"]["score_drop_max"] = 0.03
    assert decide(base, candidate, policy)["decision"] == "PASS"


def test_gate_all_failures(policy, metrics):
    bad = metrics(score=0.5, json_valid_rate=0.9, tool_error_rate=0.1,
                  p95_latency_ms=1310, cost_per_item_usd=0.00021)
    result = decide(metrics(), bad, policy)
    assert result["decision"] == "FAIL"
    assert len(result["reasons"]) == len(result["checks"]) == 5
    assert not any(item["ok"] for item in result["checks"])


@pytest.fixture
def release_args(tmp_path, policy):
    registry = LocalRegistry(tmp_path / "registry.json")
    first = registry.register(load_bundle(BUNDLES_DIR / "v1.yaml"))
    registry.set_label(first["version"])
    candidate = tmp_path / "test.yaml"
    candidate.write_text("model: logix-mini\nprompt: Test", encoding="utf-8")
    return dict(release_id="r1", candidate=load_bundle(candidate), baseline_entry=first,
                registry=registry, audit_path=tmp_path / "audit.jsonl", policy=policy,
                dataset_version="ds-test", evidence={"gate": "g.json"}, actor="qa")


@pytest.mark.parametrize("bad", [{"name": "other"}, {"ticket": " "}, {"reason": None},
                                  {"reason": "\t"}, {"ticket": 123}])
def test_release_invalid_override(release_args, bad):
    override = {"name": "emergency-promotion-v1", "reason": "urgent", "ticket": "INC-1", **bad}
    with pytest.raises(ValueError):
        decide_and_record(**release_args, gate_result={"decision": "FAIL"}, override=override)
    assert not release_args["audit_path"].exists()
    assert release_args["registry"].by_label()["version"] == 1


def test_release_pause_and_override_reuse(release_args):
    override = {"name": "emergency-promotion-v1", "reason": "urgent", "ticket": "INC-1"}
    gate = {"decision": "INCONCLUSIVE"}
    first = decide_and_record(**release_args, gate_result=gate)
    assert first["action"] == "paused" and first["production_version_after"] == 1
    release_args["release_id"] = "r2"
    second = decide_and_record(**release_args, gate_result=gate, override=override)
    assert second["action"] == "override-promoted" and second["override"] == override
    assert first["candidate_version"] == second["production_version_after"] == 2
    assert set(first) == set(second) == set(AUDIT_FIELDS)
    assert second["decision"] == "INCONCLUSIVE" and second["evidence"] == {"gate": "g.json"}
    assert len(release_args["registry"].state["versions"]) == 2
    assert [json.loads(line) for line in release_args["audit_path"].read_text(encoding="utf-8").splitlines()] == [first, second]


def test_drift_zero_missing_and_custom_epsilon():
    assert psi({}, {}) == psi({"a": 1}, {"a": 1}) == 0
    assert psi({"a": 1}, {"a": 0, "b": 1}, eps=0.01) == pytest.approx(1.98 * math.log(100))
    assert psi({}, {"b": 1}) == pytest.approx(0.9999 * math.log(10000))
    assert psi({"a": 0.4, "b": 0.6}, {"a": 0.6, "b": 0.4}) > 0
    assert [drift_level(v) for v in (0.099, 0.1, 0.2, 0.201)] == ["stable", "watch", "watch", "drift"]
