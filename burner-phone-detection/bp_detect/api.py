"""REST API — 외부 프로그램(bp-detect 등) 연동용.

실행:
    uvicorn bp_detect.api:app --host 127.0.0.1 --port 8123

엔드포인트:
    GET  /health                서비스 상태 확인
    POST /analyze               통화내역 파일(+manifest) 업로드 분석 (multipart)
    POST /analyze/json          JSON 통화내역 분석 (파일 업로드 불가한 환경용)

bp-detect 처럼 로컬에서 구동되는 데스크톱 프로그램은 이 API 를
사이드카 프로세스로 띄운 뒤 HTTP 로 호출하는 방식을 권장한다.
"""

from __future__ import annotations

import io
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from . import __version__
from .config import AnalysisConfig, FeatureWeights
from .engine import analyze_calls
from .loader import CallRecord, clean_phone, dataframe_to_records
from .manifest import load_manifest

app = FastAPI(
    title="사이버캅 대포폰 식별 API",
    description="시계열 인과관계 기반 7대 지표(F1~F7) 대포폰/공범 스코어링",
    version=__version__,
)


class CallIn(BaseModel):
    caller: str = Field(..., description="발신번호")
    callee: str = Field(..., description="착신번호")
    start: datetime = Field(..., description="시작일시 (ISO8601)")


class WeightsIn(BaseModel):
    f1_family_contact: float = 20.0
    f2_post_event_call: float = 15.0
    f3_migration: float = 15.0
    f4_reconnection_delay: float = 15.0
    f5_burst: float = 15.0
    f6_trigger: float = 10.0
    f7_immediacy: float = 10.0


class AnalyzeJsonIn(BaseModel):
    calls: list[CallIn]
    intervention_date: datetime = Field(..., description="잠적일(개입 시점)")
    family_nodes: list[str] = Field(..., description="수배자 가족 번호 목록")
    old_suspect_nodes: list[str] = Field(default_factory=list, description="정지된 기존폰 번호 목록")
    labels: dict[str, str] = Field(default_factory=dict, description="번호→인물 라벨 (선택)")
    weights: Optional[WeightsIn] = None
    suspect_threshold: float = 60.0
    top_n: Optional[int] = None


def _build_config(
    intervention_date: datetime,
    family_nodes: list[str],
    old_suspect_nodes: list[str],
    weights: Optional[WeightsIn],
    suspect_threshold: float,
) -> AnalysisConfig:
    if not family_nodes:
        raise HTTPException(400, "family_nodes(가족 번호)가 비어 있습니다. manifest 또는 요청 본문으로 제공하십시오.")
    kwargs = {}
    if weights is not None:
        kwargs["weights"] = FeatureWeights(**weights.model_dump())
    return AnalysisConfig(
        intervention_date=intervention_date,
        family_nodes=frozenset(clean_phone(n) for n in family_nodes),
        old_suspect_nodes=frozenset(clean_phone(n) for n in old_suspect_nodes),
        suspect_threshold=suspect_threshold,
        **kwargs,
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "module": "bp_detect", "version": __version__}


@app.post("/analyze")
async def analyze_upload(
    call_file: UploadFile = File(..., description="통화내역 엑셀(.xlsx)/CSV"),
    manifest_file: Optional[UploadFile] = File(None, description="manifest.csv (사전정보)"),
    intervention_date: Optional[str] = Form(None, description="잠적일 (manifest 에 없을 때)"),
    suspect_threshold: float = Form(60.0),
    top_n: Optional[int] = Form(None),
) -> dict:
    """통화내역 파일과 manifest.csv 를 업로드받아 분석한다."""
    import pandas as pd

    raw = await call_file.read()
    suffix = Path(call_file.filename or "calls.xlsx").suffix.lower()
    try:
        if suffix in (".csv", ".txt"):
            df = None
            for enc in ("utf-8-sig", "cp949", "euc-kr"):
                try:
                    df = pd.read_csv(io.BytesIO(raw), encoding=enc, dtype=str)
                    break
                except UnicodeDecodeError:
                    continue
            if df is None:
                raise ValueError("CSV 인코딩 인식 실패")
        else:
            df = pd.read_excel(io.BytesIO(raw), dtype=str)
        calls = dataframe_to_records(df)
    except ValueError as e:
        raise HTTPException(400, f"통화내역 파싱 실패: {e}")

    if manifest_file is None:
        raise HTTPException(
            400,
            "manifest_file 이 필요합니다. 사전정보 없이 호출하려면 /analyze/json 을 사용하십시오.",
        )
    try:
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            tmp.write(await manifest_file.read())
            tmp_path = tmp.name
        prior = load_manifest(tmp_path, intervention_date=intervention_date)
    except ValueError as e:
        raise HTTPException(400, f"manifest 파싱 실패: {e}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    config = AnalysisConfig.from_prior(prior, suspect_threshold=suspect_threshold)
    result = analyze_calls(calls, config, labels=prior.labels)
    payload = result.to_dict(top_n=top_n)
    payload["prior"] = {
        "description": prior.describe(),
        "known_targets": sorted(prior.known_targets),
        "known_accomplices": sorted(prior.known_accomplices),
    }
    return payload


@app.post("/analyze/json")
def analyze_json(body: AnalyzeJsonIn) -> dict:
    """JSON 으로 직접 통화내역과 사전정보를 전달받아 분석한다."""
    config = _build_config(
        body.intervention_date,
        body.family_nodes,
        body.old_suspect_nodes,
        body.weights,
        body.suspect_threshold,
    )
    calls = [
        CallRecord(caller=clean_phone(c.caller), callee=clean_phone(c.callee), start=c.start)
        for c in body.calls
    ]
    labels = {clean_phone(k): v for k, v in body.labels.items()}
    result = analyze_calls(calls, config, labels=labels)
    return result.to_dict(top_n=body.top_n)
