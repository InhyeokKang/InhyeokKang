"""사이버캅 대포폰 식별 모듈 (Burner-Phone Detection Module).

시계열 인과관계 기반 7대 지표(F1~F7)로 통화내역에서 대포폰/공범 후보를
스코어링하는 분석 엔진. 외부 프로그램(bp-detect 등)에 라이브러리, CLI,
REST API 세 가지 형태로 탑재할 수 있다.

사용 예시 (라이브러리 임베딩):

    from bp_detect import AnalysisConfig, analyze_file
    from bp_detect.manifest import load_manifest

    prior = load_manifest("초기통화내역_장소_테스트셋/manifest.csv")
    config = AnalysisConfig.from_prior(prior)
    result = analyze_file("통화내역.xlsx", config)
    for row in result.ranking[:5]:
        print(row.rank, row.node, row.total_score, row.verdict)
"""

from .config import AnalysisConfig, FeatureWeights
from .engine import AnalysisResult, NodeScore, analyze_calls, analyze_file
from .loader import CallRecord, load_call_records
from .manifest import PriorKnowledge, load_manifest

__version__ = "0.1.0"

__all__ = [
    "AnalysisConfig",
    "FeatureWeights",
    "AnalysisResult",
    "NodeScore",
    "CallRecord",
    "PriorKnowledge",
    "analyze_calls",
    "analyze_file",
    "load_call_records",
    "load_manifest",
    "__version__",
]
