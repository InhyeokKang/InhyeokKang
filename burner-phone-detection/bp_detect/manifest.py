"""manifest.csv 로더 — 수사 사전정보(Prior Knowledge) 구성.

테스트셋 폴더(예: 초기통화내역_장소_테스트셋)의 manifest.csv 에는
번호별 인물 정보가 기재되어 있다. 이 모듈은 그 정보를 읽어
분석 엔진이 필요로 하는 수사망 기준점(Anchor)을 만든다.

  - 가족 번호        → F1(목적성)/F4(재연결)/F7(긴급성)의 기준점
  - 정지된 기존폰    → F3(연락망 전이율)의 기준점
  - 잠적일(개입 시점) → 모든 시계열 지표의 분기점
  - 대포폰/공범 라벨 → (있을 경우) 정답지로 보관, 성능 평가용

manifest 포맷이 기관마다 다를 수 있어 컬럼명·역할 키워드를 유연하게
인식하며, 인식 결과는 PriorKnowledge.describe() 로 확인할 수 있다.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from .loader import _parse_dt, clean_phone

PHONE_COLUMNS = ["전화번호", "번호", "대상번호", "휴대전화", "회선번호", "phone", "number", "msisdn"]
NAME_COLUMNS = ["이름", "성명", "인물", "대상자", "name", "person"]
ROLE_COLUMNS = ["역할", "구분", "관계", "신분", "role", "label", "type", "비고"]
DATE_COLUMNS = ["잠적일", "기준일", "사건일", "정지일", "개입일", "intervention", "event_date", "date"]

# 역할 키워드 → 분류
FAMILY_KEYWORDS = ["가족", "전처", "아내", "남편", "아들", "딸", "부친", "모친", "부모", "형제", "누나", "동생", "family"]
OLD_PHONE_KEYWORDS = ["기존", "정지", "수배자폰", "본인폰", "old", "suspended", "prior"]
TARGET_KEYWORDS = ["대포폰", "대포", "타겟", "burner", "target"]
ACCOMPLICE_KEYWORDS = ["공범", "조력", "accomplice", "aide"]

_PHONE_LIKE_RE = re.compile(r"^0?\d{9,11}$")


@dataclass
class PriorKnowledge:
    """manifest 로부터 구성된 수사 사전정보."""

    intervention_date: datetime
    family_nodes: set[str] = field(default_factory=set)
    old_suspect_nodes: set[str] = field(default_factory=set)
    # 정답지(ground truth). 분석에는 사용하지 않고 평가·표시에만 사용한다.
    known_targets: set[str] = field(default_factory=set)
    known_accomplices: set[str] = field(default_factory=set)
    # 번호 → 인물 라벨 (결과 리포트에 표기)
    labels: dict[str, str] = field(default_factory=dict)

    def describe(self) -> str:
        return (
            f"잠적일(개입시점): {self.intervention_date:%Y-%m-%d %H:%M} / "
            f"가족 {len(self.family_nodes)}명, 기존폰 {len(self.old_suspect_nodes)}대, "
            f"정답지(대포폰 {len(self.known_targets)}, 공범 {len(self.known_accomplices)}), "
            f"인물 라벨 {len(self.labels)}건"
        )


def _pick(columns: list[str], candidates: list[str]) -> Optional[str]:
    normalized = {c.strip().lower(): c for c in columns}
    for cand in candidates:
        if cand.lower() in normalized:
            return normalized[cand.lower()]
    return None


def _classify_role(text: str) -> Optional[str]:
    t = text.strip().lower()
    if not t:
        return None
    for kw in TARGET_KEYWORDS:
        if kw in t:
            return "target"
    for kw in ACCOMPLICE_KEYWORDS:
        if kw in t:
            return "accomplice"
    for kw in OLD_PHONE_KEYWORDS:
        if kw in t:
            return "old_phone"
    for kw in FAMILY_KEYWORDS:
        if kw in t:
            return "family"
    return None


def load_manifest(
    path: str | Path,
    intervention_date: datetime | str | None = None,
    encoding: Optional[str] = None,
) -> PriorKnowledge:
    """manifest.csv 를 읽어 PriorKnowledge 를 만든다.

    Args:
        path: manifest.csv 경로.
        intervention_date: 잠적일(개입 시점). manifest 안에 날짜 컬럼이 있으면
            생략 가능하며, 명시 시 manifest 값보다 우선한다.
        encoding: 파일 인코딩. 생략하면 utf-8-sig → cp949 순으로 시도.
    """
    path = Path(path)
    encodings = [encoding] if encoding else ["utf-8-sig", "cp949", "euc-kr", "utf-8"]
    rows: list[dict[str, str]] = []
    last_err: Optional[Exception] = None
    for enc in encodings:
        try:
            with open(path, newline="", encoding=enc) as f:
                rows = [
                    {(k or "").strip(): (v or "").strip() for k, v in row.items()}
                    for row in csv.DictReader(f)
                ]
            last_err = None
            break
        except UnicodeDecodeError as e:
            last_err = e
    if last_err is not None:
        raise ValueError(f"manifest 인코딩을 인식할 수 없습니다: {path}") from last_err
    if not rows:
        raise ValueError(f"manifest 가 비어 있습니다: {path}")

    columns = list(rows[0].keys())
    phone_col = _pick(columns, PHONE_COLUMNS)
    name_col = _pick(columns, NAME_COLUMNS)
    role_col = _pick(columns, ROLE_COLUMNS)
    date_col = _pick(columns, DATE_COLUMNS)

    # 전화번호 컬럼을 못 찾으면 값 형태로 추정
    if phone_col is None:
        for col in columns:
            hits = sum(1 for r in rows if _PHONE_LIKE_RE.match(clean_phone(r.get(col, ""))))
            if hits >= max(1, len(rows) // 2):
                phone_col = col
                break
    if phone_col is None:
        raise ValueError(f"manifest 에서 전화번호 컬럼을 찾을 수 없습니다. 컬럼: {columns}")

    parsed_date: Optional[datetime] = None
    if intervention_date is not None:
        parsed_date = (
            intervention_date
            if isinstance(intervention_date, datetime)
            else _parse_dt(intervention_date)
        )
    elif date_col is not None:
        for r in rows:
            parsed_date = _parse_dt(r.get(date_col, ""))
            if parsed_date:
                break

    prior = PriorKnowledge(intervention_date=parsed_date or datetime.min)
    for r in rows:
        phone = clean_phone(r.get(phone_col, ""))
        if not phone:
            continue
        name = r.get(name_col, "") if name_col else ""
        role_text = r.get(role_col, "") if role_col else ""
        if name:
            prior.labels[phone] = name
        role = _classify_role(role_text) or _classify_role(name)
        if role == "family":
            prior.family_nodes.add(phone)
        elif role == "old_phone":
            prior.old_suspect_nodes.add(phone)
        elif role == "target":
            prior.known_targets.add(phone)
        elif role == "accomplice":
            prior.known_accomplices.add(phone)

    if parsed_date is None:
        raise ValueError(
            "잠적일(개입 시점)을 알 수 없습니다. manifest 에 날짜 컬럼을 추가하거나 "
            "intervention_date 인자로 명시하십시오."
        )
    return prior
