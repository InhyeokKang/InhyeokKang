"""엔진 단위 테스트 — 데모(demo.html) 로직과의 일치성 검증.

실행: python -m pytest burner-phone-detection/tests -q
   또는: python burner-phone-detection/tests/test_engine.py
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bp_detect.config import AnalysisConfig
from bp_detect.engine import analyze_calls
from bp_detect.loader import CallRecord, clean_phone

T0 = datetime(2017, 11, 22)
FAMILY = ["010111111111", "010222222222", "010333333333"]
OLD = ["010999000001"]


def _cfg(**kw) -> AnalysisConfig:
    return AnalysisConfig(
        intervention_date=T0,
        family_nodes=frozenset(FAMILY),
        old_suspect_nodes=frozenset(OLD),
        **kw,
    )


def _call(caller, callee, dt) -> CallRecord:
    return CallRecord(caller=caller, callee=callee, start=dt)


def test_clean_phone_restores_leading_zero():
    assert clean_phone("10661604861") == "010661604861"
    assert clean_phone("010-1234-5678") == "01012345678"
    assert clean_phone(None) == ""


def test_f1_family_coverage():
    node = "010444444444"
    calls = [
        _call(node, FAMILY[0], T0 + timedelta(hours=100)),
        _call(FAMILY[1], node, T0 + timedelta(hours=101)),
    ]
    result = analyze_calls(calls, _cfg())
    row = next(r for r in result.ranking if r.node == node)
    assert row.f1_family_contacts == 2
    assert abs(row.f1_score - (2 / 3) * 20.0) < 1e-9


def test_f2_post_event_ratio():
    node = "010444444444"
    other = "010555555555"
    calls = [
        _call(node, other, T0 - timedelta(days=1)),
        _call(node, other, T0 + timedelta(days=1)),
        _call(node, other, T0 + timedelta(days=2)),
    ]
    row = next(r for r in analyze_calls(calls, _cfg()).ranking if r.node == node)
    assert abs(row.f2_ratio - 2 / 3) < 1e-9


def test_f3_migration_of_old_network():
    node = "010444444444"
    contact = "010555555555"
    calls = [
        # 기존폰이 잠적 전에 contact 와 교신 → 기존 연락망 = {contact}
        _call(OLD[0], contact, T0 - timedelta(days=10)),
        # 신규 번호가 잠적 후 같은 contact 와 교신 → 전이율 1.0
        _call(node, contact, T0 + timedelta(days=1)),
    ]
    row = next(r for r in analyze_calls(calls, _cfg()).ranking if r.node == node)
    assert abs(row.f3_ratio - 1.0) < 1e-9
    assert abs(row.f3_score - 15.0) < 1e-9


def test_f4_f7_reconnection_within_72h():
    node = "010444444444"
    calls = [_call(node, FAMILY[0], T0 + timedelta(hours=36))]
    row = next(r for r in analyze_calls(calls, _cfg()).ranking if r.node == node)
    assert abs(row.f4_delay_hours - 36.0) < 1e-9
    assert abs(row.f4_score - (72 - 36) / 72 * 15.0) < 1e-9
    assert row.f7_score == 10.0

    # 72시간 초과 접촉 → F4/F7 모두 0
    late = [_call(node, FAMILY[0], T0 + timedelta(hours=100))]
    row = next(r for r in analyze_calls(late, _cfg()).ranking if r.node == node)
    assert row.f4_score == 0.0 and row.f7_score == 0.0


def test_f5_burst_capped_at_5x():
    node = "010444444444"
    other = "010555555555"
    calls = [_call(node, other, T0 + timedelta(minutes=i)) for i in range(9)]
    row = next(r for r in analyze_calls(calls, _cfg()).ranking if r.node == node)
    # (9+1)/(0+1) = 10배 → cap 5배 → 만점
    assert abs(row.f5_burst_multiple - 10.0) < 1e-9
    assert abs(row.f5_score - 15.0) < 1e-9


def test_f6_trigger_chain_within_1h():
    node = "010444444444"
    relay = "010555555555"
    third = "010666666666"
    calls = [
        _call(node, relay, T0 + timedelta(hours=1)),          # 발신 1: 연쇄 유발됨
        _call(relay, third, T0 + timedelta(hours=1, minutes=30)),
        _call(node, relay, T0 + timedelta(hours=10)),         # 발신 2: 연쇄 없음
    ]
    row = next(r for r in analyze_calls(calls, _cfg()).ranking if r.node == node)
    assert abs(row.f6_ratio - 0.5) < 1e-9


def test_known_and_invalid_nodes_excluded():
    calls = [
        _call(FAMILY[0], OLD[0], T0 + timedelta(hours=1)),
        _call("99912345678", "010444444444", T0 + timedelta(hours=1)),
        _call("12345", "010444444444", T0 + timedelta(hours=2)),
    ]
    nodes = {r.node for r in analyze_calls(calls, _cfg()).ranking}
    assert FAMILY[0] not in nodes and OLD[0] not in nodes
    assert "99912345678" not in nodes  # 무효 프리픽스
    assert "12345" not in nodes        # 최소 길이 미달
    assert "010444444444" in nodes


def test_verdict_thresholds():
    node = "010444444444"
    calls = [
        _call(node, FAMILY[0], T0 + timedelta(hours=1)),
        _call(node, FAMILY[1], T0 + timedelta(hours=2)),
        _call(node, FAMILY[2], T0 + timedelta(hours=3)),
    ]
    result = analyze_calls(calls, _cfg())
    top = result.ranking[0]
    assert top.node == node
    assert top.total_score >= 60.0
    assert top.verdict == "Target"


def _run_all():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")


if __name__ == "__main__":
    _run_all()
