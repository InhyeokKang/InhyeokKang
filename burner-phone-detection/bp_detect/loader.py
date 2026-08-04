"""통화내역 로더.

통신사 회신 자료를 정형화한 엑셀(.xlsx/.xls)과 CSV를 모두 지원한다.
표준 컬럼명은 `발신번호 / 착신번호 / 시작일시` 이며, 영문 컬럼명
(`caller / callee / start_time` 등)도 자동 인식한다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

_DIGITS_RE = re.compile(r"\D+")

# 컬럼명 후보 (앞에 있을수록 우선)
CALLER_COLUMNS = ["발신번호", "발신 번호", "caller", "src", "from", "발신자번호"]
CALLEE_COLUMNS = ["착신번호", "착신 번호", "callee", "dst", "to", "수신번호", "착신자번호"]
START_COLUMNS = ["시작일시", "통화일시", "발신일시", "start_time", "timestamp", "datetime", "일시"]
END_COLUMNS = ["종료일시", "end_time"]
TYPE_COLUMNS = ["구분", "통화구분", "type", "call_type"]
LOCATION_COLUMNS = ["발신위치", "장소", "기지국", "location", "cell"]


@dataclass
class CallRecord:
    caller: str
    callee: str
    start: datetime
    end: Optional[datetime] = None
    call_type: Optional[str] = None
    location: Optional[str] = None


def clean_phone(raw) -> str:
    """전화번호 정규화. 엑셀에서 앞자리 0이 유실된 경우 복구한다.

    데모(demo.html)의 cleanPhone 과 동일 로직:
    숫자만 남긴 뒤, '1'로 시작하는 10~11자리 번호는 앞에 '0'을 붙인다.
    """
    if raw is None:
        return ""
    s = _DIGITS_RE.sub("", str(raw))
    if s.startswith("1") and len(s) in (10, 11):
        s = "0" + s
    return s


def _parse_dt(value) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    if not s:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y%m%d%H%M%S",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _pick_column(columns: Iterable[str], candidates: list[str]) -> Optional[str]:
    normalized = {str(c).strip().lower(): c for c in columns}
    for cand in candidates:
        if cand.lower() in normalized:
            return normalized[cand.lower()]
    return None


def load_call_records(path: str | Path, sheet: int | str = 0) -> list[CallRecord]:
    """엑셀/CSV 통화내역 파일을 CallRecord 리스트로 로드한다."""
    import pandas as pd

    path = Path(path)
    if path.suffix.lower() in (".csv", ".txt"):
        df = None
        for enc in ("utf-8-sig", "cp949", "euc-kr", "utf-8"):
            try:
                df = pd.read_csv(path, encoding=enc, dtype=str)
                break
            except UnicodeDecodeError:
                continue
        if df is None:
            raise ValueError(f"CSV 인코딩을 인식할 수 없습니다: {path}")
    else:
        df = pd.read_excel(path, sheet_name=sheet, dtype=str)

    return dataframe_to_records(df)


def dataframe_to_records(df) -> list[CallRecord]:
    caller_col = _pick_column(df.columns, CALLER_COLUMNS)
    callee_col = _pick_column(df.columns, CALLEE_COLUMNS)
    start_col = _pick_column(df.columns, START_COLUMNS)
    if not (caller_col and callee_col and start_col):
        raise ValueError(
            "필수 컬럼(발신번호/착신번호/시작일시)을 찾을 수 없습니다. "
            f"실제 컬럼: {list(df.columns)}"
        )
    end_col = _pick_column(df.columns, END_COLUMNS)
    type_col = _pick_column(df.columns, TYPE_COLUMNS)
    loc_col = _pick_column(df.columns, LOCATION_COLUMNS)

    records: list[CallRecord] = []
    for row in df.itertuples(index=False):
        row_d = dict(zip(df.columns, row))
        caller = clean_phone(row_d.get(caller_col))
        callee = clean_phone(row_d.get(callee_col))
        start = _parse_dt(row_d.get(start_col))
        if not caller or not callee or start is None:
            continue  # 결측 행은 데모와 동일하게 스킵
        records.append(
            CallRecord(
                caller=caller,
                callee=callee,
                start=start,
                end=_parse_dt(row_d.get(end_col)) if end_col else None,
                call_type=str(row_d.get(type_col)) if type_col and row_d.get(type_col) is not None else None,
                location=str(row_d.get(loc_col)) if loc_col and row_d.get(loc_col) is not None else None,
            )
        )
    return records
