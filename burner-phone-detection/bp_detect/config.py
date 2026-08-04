"""분석 파라미터 정의.

데모(demo.html)에서 하드코딩되어 있던 사전정보(가족 번호, 정지된 기존폰 번호,
잠적일)를 전부 설정값으로 분리했다. manifest.csv 기반의 PriorKnowledge 로
채우는 것이 기본 사용법이며, 값들을 직접 지정할 수도 있다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .manifest import PriorKnowledge


@dataclass(frozen=True)
class FeatureWeights:
    """7대 지표 배점 (합계 100점). 발표 자료의 가중치가 기본값."""

    f1_family_contact: float = 20.0
    f2_post_event_call: float = 15.0
    f3_migration: float = 15.0
    f4_reconnection_delay: float = 15.0
    f5_burst: float = 15.0
    f6_trigger: float = 10.0
    f7_immediacy: float = 10.0

    @property
    def total(self) -> float:
        return (
            self.f1_family_contact
            + self.f2_post_event_call
            + self.f3_migration
            + self.f4_reconnection_delay
            + self.f5_burst
            + self.f6_trigger
            + self.f7_immediacy
        )


@dataclass
class AnalysisConfig:
    """분석 1회 실행에 필요한 사전정보 + 하이퍼파라미터."""

    # 사전정보 (수사망 기준점) — manifest.csv 에서 로드
    intervention_date: datetime
    family_nodes: frozenset[str]
    old_suspect_nodes: frozenset[str]

    # 하이퍼파라미터 (기본값 = 발표 데모와 동일)
    weights: FeatureWeights = field(default_factory=FeatureWeights)
    delay_window_hours: float = 72.0   # F4/F7: 재연결 관측 윈도우
    burst_cap: float = 5.0             # F5: 이 배수 이상은 만점 처리
    chain_window_minutes: float = 60.0  # F6: 연쇄 통화 판정 윈도우
    suspect_threshold: float = 60.0    # 최종 판정: 이 점수 이상만 Target/Accomplice
    min_phone_length: int = 9          # 이보다 짧은 번호는 분석 제외
    invalid_prefixes: tuple[str, ...] = ("999",)  # 대체번호 등 분석 제외 프리픽스

    @property
    def known_nodes(self) -> frozenset[str]:
        return self.family_nodes | self.old_suspect_nodes

    @classmethod
    def from_prior(cls, prior: "PriorKnowledge", **overrides) -> "AnalysisConfig":
        """manifest.csv 에서 읽은 사전정보로 설정을 구성한다."""
        return cls(
            intervention_date=prior.intervention_date,
            family_nodes=frozenset(prior.family_nodes),
            old_suspect_nodes=frozenset(prior.old_suspect_nodes),
            **overrides,
        )
