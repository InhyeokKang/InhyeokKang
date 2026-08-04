"""7대 지표(F1~F7) 분석 엔진.

발표 데모(demo.html)의 run7FeaturesEngine 을 그대로 이식한 코어 로직.
결과 수치는 데모와 동일하며, F6(연쇄성)만 정렬+이진탐색으로 O(n log n)
최적화되어 대용량 통화내역에서도 동작한다.

지표 정의:
  F1 목적성   (Family Contact Ratio) : 교신에 성공한 가족 수 / 전체 가족 수
  F2 은신성   (Post Event Call Ratio): 잠적일 이후 통화 건수 / 전체 통화 건수
  F3 전이율   (Migration)            : 기존폰 연락망과 겹치는 잠적 후 연락처 수 / 기존폰 전체 연락망 수
  F4 재연결   (Reconnection Delay)   : MAX(0, (72h - 잠적 후 가족과 첫 통화까지 지연) / 72h)
  F5 폭발성   (Burst)                : MIN(((잠적후+1)/(잠적전+1)) / 5, 1.0)
  F6 연쇄성   (Trigger Ratio)        : 1시간 내 수신자의 2차 발신을 유발한 발신 건수 / 전체 발신 건수
  F7 긴급성   (Immediacy)            : 잠적 후 72시간 내 가족 접촉 여부 (이진)
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .config import AnalysisConfig
from .loader import CallRecord, load_call_records


@dataclass
class NodeScore:
    """분석 대상 번호 1개의 지표별 점수와 원자료 값."""

    node: str
    label: Optional[str] = None  # manifest 인물 라벨 (있을 경우)

    f1_score: float = 0.0
    f1_family_contacts: int = 0
    f1_ratio: float = 0.0

    f2_score: float = 0.0
    f2_ratio: float = 0.0

    f3_score: float = 0.0
    f3_ratio: float = 0.0

    f4_score: float = 0.0
    f4_delay_hours: Optional[float] = None

    f5_score: float = 0.0
    f5_burst_multiple: float = 0.0

    f6_score: float = 0.0
    f6_ratio: float = 0.0

    f7_score: float = 0.0
    f7_contacted_within_window: bool = False

    total_score: float = 0.0
    rank: int = 0
    verdict: str = "Unknown_Contact"  # Target | Accomplice | Unknown_Contact

    def to_dict(self) -> dict:
        return {
            "rank": self.rank,
            "node": self.node,
            "label": self.label,
            "features": {
                "f1_family_contact": {
                    "score": round(self.f1_score, 2),
                    "family_contacts": self.f1_family_contacts,
                    "ratio": round(self.f1_ratio, 4),
                },
                "f2_post_event_call": {
                    "score": round(self.f2_score, 2),
                    "ratio": round(self.f2_ratio, 4),
                },
                "f3_migration": {
                    "score": round(self.f3_score, 2),
                    "ratio": round(self.f3_ratio, 4),
                },
                "f4_reconnection_delay": {
                    "score": round(self.f4_score, 2),
                    "delay_hours": round(self.f4_delay_hours, 2) if self.f4_delay_hours is not None else None,
                },
                "f5_burst": {
                    "score": round(self.f5_score, 2),
                    "burst_multiple": round(self.f5_burst_multiple, 2),
                },
                "f6_trigger": {
                    "score": round(self.f6_score, 2),
                    "ratio": round(self.f6_ratio, 4),
                },
                "f7_immediacy": {
                    "score": round(self.f7_score, 2),
                    "contacted_within_window": self.f7_contacted_within_window,
                },
            },
            "total_score": round(self.total_score, 2),
            "verdict": self.verdict,
        }


@dataclass
class AnalysisResult:
    ranking: list[NodeScore]
    total_calls: int
    unique_nodes: int
    analyzed_nodes: int
    config: AnalysisConfig
    old_suspect_contact_count: int = 0
    labels: dict[str, str] = field(default_factory=dict)

    def to_dict(self, top_n: Optional[int] = None) -> dict:
        rows = self.ranking[:top_n] if top_n else self.ranking
        return {
            "summary": {
                "total_calls": self.total_calls,
                "unique_nodes": self.unique_nodes,
                "analyzed_nodes": self.analyzed_nodes,
                "intervention_date": self.config.intervention_date.isoformat(),
                "family_nodes": sorted(self.config.family_nodes),
                "old_suspect_nodes": sorted(self.config.old_suspect_nodes),
                "old_suspect_contact_count": self.old_suspect_contact_count,
                "suspect_threshold": self.config.suspect_threshold,
            },
            "ranking": [r.to_dict() for r in rows],
        }


def analyze_file(
    path: str | Path,
    config: AnalysisConfig,
    labels: Optional[dict[str, str]] = None,
) -> AnalysisResult:
    """엑셀/CSV 통화내역 파일을 로드하여 분석한다."""
    return analyze_calls(load_call_records(path), config, labels=labels)


def analyze_calls(
    calls: list[CallRecord],
    config: AnalysisConfig,
    labels: Optional[dict[str, str]] = None,
) -> AnalysisResult:
    """통화내역 전체에 대해 7대 지표 스코어링을 수행한다."""
    labels = labels or {}
    t0 = config.intervention_date
    known = config.known_nodes

    unique_nodes: set[str] = set()
    for c in calls:
        unique_nodes.add(c.caller)
        unique_nodes.add(c.callee)

    # F3 기준점: 기존폰이 잠적일 이전에 교신하던 연락망
    old_suspect_contacts: set[str] = set()
    for c in calls:
        if c.start < t0:
            if c.caller in config.old_suspect_nodes and c.callee not in config.old_suspect_nodes:
                old_suspect_contacts.add(c.callee)
            if c.callee in config.old_suspect_nodes and c.caller not in config.old_suspect_nodes:
                old_suspect_contacts.add(c.caller)

    # 인덱스 구축 (노드별 관련 통화 / 발신자별 발신 시각)
    calls_by_node: dict[str, list[CallRecord]] = {}
    outgoing_times: dict[str, list[float]] = {}
    for c in calls:
        calls_by_node.setdefault(c.caller, []).append(c)
        if c.callee != c.caller:
            calls_by_node.setdefault(c.callee, []).append(c)
        outgoing_times.setdefault(c.caller, []).append(c.start.timestamp())
    for times in outgoing_times.values():
        times.sort()

    chain_window_sec = config.chain_window_minutes * 60.0
    delay_window = config.delay_window_hours
    w = config.weights
    family_count = max(len(config.family_nodes), 1)

    results: list[NodeScore] = []
    for node in unique_nodes:
        if node in known or len(node) < config.min_phone_length:
            continue
        if any(node.startswith(p) for p in config.invalid_prefixes):
            continue
        node_calls = calls_by_node.get(node, [])
        if not node_calls:
            continue

        pre_calls = [c for c in node_calls if c.start < t0]
        post_calls = [c for c in node_calls if c.start >= t0]

        # F1. 목적성: 가족 연락 커버리지
        family_contacts: set[str] = set()
        for c in node_calls:
            if c.caller == node and c.callee in config.family_nodes:
                family_contacts.add(c.callee)
            if c.callee == node and c.caller in config.family_nodes:
                family_contacts.add(c.caller)
        f1_ratio = len(family_contacts) / float(family_count)
        f1 = min(f1_ratio, 1.0) * w.f1_family_contact

        # F2. 은신성: 잠적 후 통화 집중도
        f2_ratio = len(post_calls) / len(node_calls)
        f2 = min(f2_ratio, 1.0) * w.f2_post_event_call

        # F3. 연락망 전이율: 기존폰 연락망 계승
        post_contacts = {c.callee if c.caller == node else c.caller for c in post_calls}
        intersection = sum(1 for p in post_contacts if p in old_suspect_contacts)
        f3_ratio = intersection / len(old_suspect_contacts) if old_suspect_contacts else 0.0
        f3 = min(f3_ratio, 1.0) * w.f3_migration

        # F4/F7. 재연결 지연 + 긴급성
        post_family_starts = sorted(
            c.start
            for c in node_calls
            if c.start >= t0 and (c.callee if c.caller == node else c.caller) in family_contacts
        )
        delay_hours: Optional[float] = None
        f4 = 0.0
        f7 = 0.0
        contacted = False
        if post_family_starts:
            delay_hours = (post_family_starts[0] - t0).total_seconds() / 3600.0
            if 0 <= delay_hours <= delay_window:
                f4 = max(0.0, (delay_window - delay_hours) / delay_window) * w.f4_reconnection_delay
                f7 = w.f7_immediacy
                contacted = True

        # F5. 폭발성: 잠적 전후 통화량 배율 (라플라스 보정)
        burst = (len(post_calls) + 1) / (len(pre_calls) + 1)
        f5 = min(burst / config.burst_cap, 1.0) * w.f5_burst

        # F6. 연쇄성: 발신 직후 수신자의 2차 발신 유발 비율
        outgoing = [c for c in node_calls if c.caller == node]
        triggers = 0
        for out in outgoing:
            times = outgoing_times.get(out.callee)
            if not times:
                continue
            ts = out.start.timestamp()
            lo = bisect_right(times, ts)
            hi = bisect_right(times, ts + chain_window_sec)
            if hi > lo:
                triggers += 1
        f6_ratio = triggers / len(outgoing) if outgoing else 0.0
        f6 = min(f6_ratio, 1.0) * w.f6_trigger

        total = f1 + f2 + f3 + f4 + f5 + f6 + f7
        results.append(
            NodeScore(
                node=node,
                label=labels.get(node),
                f1_score=f1, f1_family_contacts=len(family_contacts), f1_ratio=f1_ratio,
                f2_score=f2, f2_ratio=f2_ratio,
                f3_score=f3, f3_ratio=f3_ratio,
                f4_score=f4, f4_delay_hours=delay_hours,
                f5_score=f5, f5_burst_multiple=burst,
                f6_score=f6, f6_ratio=f6_ratio,
                f7_score=f7, f7_contacted_within_window=contacted,
                total_score=round(total, 2),
            )
        )

    results.sort(key=lambda r: r.total_score, reverse=True)
    for idx, r in enumerate(results):
        r.rank = idx + 1
        if idx == 0 and r.total_score >= config.suspect_threshold:
            r.verdict = "Target"
        elif r.total_score >= config.suspect_threshold:
            r.verdict = "Accomplice"
        else:
            r.verdict = "Unknown_Contact"

    return AnalysisResult(
        ranking=results,
        total_calls=len(calls),
        unique_nodes=len(unique_nodes),
        analyzed_nodes=len(results),
        config=config,
        old_suspect_contact_count=len(old_suspect_contacts),
        labels=labels,
    )
