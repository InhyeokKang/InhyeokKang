# 사이버캅 대포폰 식별 모듈 (bp_detect)

시계열 인과관계 기반 **7대 지표(F1~F7)** 로 통화내역에서 대포폰과 공범 후보를
스코어링하는 분석 모듈입니다. 발표 데모(demo.html)의 분석 로직을 외부 프로그램
(대포폰 특정 프로그램 `bp-detect` 등)에 탑재할 수 있도록 아래 3가지 형태로 제공합니다.

1. **Python 라이브러리** — 프로그램 내부에 직접 임베딩
2. **CLI** — 프로세스 호출 방식 연동 (stdout 으로 JSON 출력)
3. **REST API** — 사이드카 서버 방식 연동 (FastAPI)

> 데모(demo.html)에 하드코딩되어 있던 사전정보(가족 번호·기존폰 번호·잠적일)는
> 전부 **manifest.csv 로 외부화**했습니다. 테스트셋 폴더(예:
> `초기통화내역_장소_테스트셋`)의 `manifest.csv` 를 그대로 전달하면 됩니다.

## 7대 지표

| 지표 | 이름 | 정의 | 배점 |
|---|---|---|---|
| F1 | 목적성 (Family Contact Ratio) | 교신에 성공한 가족 수 / 전체 가족 수 | 20 |
| F2 | 은신성 (Post Event Call Ratio) | 잠적일 이후 통화 건수 / 전체 통화 건수 | 15 |
| F3 | 연락망 전이율 (Migration) | 기존폰 연락망과 겹치는 잠적 후 연락처 수 / 기존폰 전체 연락망 수 | 15 |
| F4 | 재연결 시간 (Reconnection Delay) | MAX(0, (72h − 잠적 후 가족과 첫 통화까지 지연) / 72h) | 15 |
| F5 | 활동성 폭발 (Burst) | MIN(((잠적후 통화+1)/(잠적전 통화+1)) / 5, 1.0) | 15 |
| F6 | 연쇄성 (Trigger Ratio) | 발신 후 1시간 내 수신자의 2차 발신을 유발한 발신 비율 | 10 |
| F7 | 긴급성 (Immediacy) | 잠적 후 72시간 내 가족 접촉 여부 | 10 |

종합 100점 만점. 1위이면서 60점 이상이면 **Target(대포폰)**, 그 외 60점 이상은
**Accomplice(조력자)** 로 판정합니다. 배점·윈도우·임계값은 모두 설정 가능합니다
(`AnalysisConfig`, `FeatureWeights`).

## 설치

```bash
pip install -r requirements.txt
```

## 입력 데이터 형식

- **통화내역**: 엑셀(.xlsx/.xls) 또는 CSV.
  필수 컬럼 `발신번호 / 착신번호 / 시작일시` (영문 컬럼명 `caller/callee/start_time` 등도 자동 인식).
  엑셀에서 앞자리 0이 유실된 번호(`10xxxxxxxxx`)는 자동 복구합니다.
- **manifest.csv**: 번호별 사전정보. `sample/manifest.example.csv` 참고.
  - 컬럼: `전화번호(또는 번호)`, `이름`, `역할(또는 구분)`, `잠적일` — 컬럼명은 유연하게 인식
  - 역할 키워드: `가족/전처/아들/…` → 가족 앵커, `기존/정지` → 기존폰 앵커,
    `대포폰/공범` → 정답지(분석에는 미사용, 평가·표시용)
  - 잠적일은 manifest 의 날짜 컬럼 또는 `--intervention-date` 인자로 지정

## 사용법 1 — 라이브러리 임베딩

```python
from bp_detect import AnalysisConfig, analyze_file
from bp_detect.manifest import load_manifest

prior = load_manifest("초기통화내역_장소_테스트셋/manifest.csv")
config = AnalysisConfig.from_prior(prior)
result = analyze_file("통화내역.xlsx", config, labels=prior.labels)

for row in result.ranking[:5]:
    print(row.rank, row.node, row.label, row.total_score, row.verdict)

result.to_dict(top_n=10)  # JSON 직렬화 가능한 dict
```

## 사용법 2 — CLI (프로세스 호출 연동)

```bash
python -m bp_detect analyze 통화내역.xlsx --manifest manifest.csv --top 10
python -m bp_detect analyze 통화내역.xlsx --manifest manifest.csv --json result.json
```

stdout 은 JSON 전용, 사람이 읽는 요약은 stderr 로 출력되므로 파이프 연동이 안전합니다.

## 사용법 3 — REST API (사이드카 연동)

```bash
python -m bp_detect serve --port 8123
# 또는: uvicorn bp_detect.api:app --host 127.0.0.1 --port 8123
```

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/health` | 상태 확인 |
| POST | `/analyze` | 통화내역 파일 + manifest.csv 업로드 분석 (multipart) |
| POST | `/analyze/json` | JSON 본문으로 통화내역·사전정보 전달 |

```bash
curl -X POST http://127.0.0.1:8123/analyze \
  -F "call_file=@통화내역.xlsx" \
  -F "manifest_file=@manifest.csv" \
  -F "top_n=10"
```

Swagger 문서: `http://127.0.0.1:8123/docs`

### 응답 예시 (요약)

```json
{
  "summary": {
    "total_calls": 8237,
    "unique_nodes": 525,
    "analyzed_nodes": 498,
    "intervention_date": "2017-11-22T00:00:00"
  },
  "ranking": [
    {
      "rank": 1,
      "node": "010XXXXXXXXX",
      "features": {
        "f1_family_contact": {"score": 20.0, "family_contacts": 3, "ratio": 1.0},
        "f4_reconnection_delay": {"score": 13.2, "delay_hours": 8.5}
      },
      "total_score": 71.53,
      "verdict": "Target"
    }
  ]
}
```

## 검증

- `tests/test_engine.py` — 지표별 단위 테스트 9건
- 발표에 사용한 정형화 엑셀(8,237건, 525개 노드)에 대해 **demo.html 의 JS 엔진과
  상위 랭킹 점수가 소수점 둘째 자리까지 동일**함을 교차 검증 완료
  (F6 연쇄성 계산만 O(n²) → O(n log n) 으로 최적화, 결과 동일)

```bash
python tests/test_engine.py        # 또는 python -m pytest tests -q
```

## 구조

```
bp_detect/
├── __init__.py   # 공개 API
├── config.py     # AnalysisConfig / FeatureWeights (배점·윈도우·임계값)
├── loader.py     # 통화내역 엑셀/CSV 로더, 번호 정규화
├── manifest.py   # manifest.csv → PriorKnowledge (수사망 앵커 + 인물 라벨)
├── engine.py     # 7대 지표 분석 엔진 (코어)
├── api.py        # FastAPI REST API
└── __main__.py   # CLI (analyze / serve)
```

## 주의사항

- 통화내역은 수사자료입니다. API 서버는 기본적으로 `127.0.0.1` 에 바인딩되며,
  외부망 노출 시 별도의 인증·암호화 계층을 반드시 추가하십시오.
- manifest 의 `대포폰/공범` 라벨은 정답지(ground truth)로만 보관하고 스코어링에는
  사용하지 않습니다(순환 논리 방지).
