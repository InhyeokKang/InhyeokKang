"""CLI — 파일 기반 일괄 분석.

외부 프로그램이 프로세스 호출로 연동할 때 사용한다 (stdout 으로 JSON 출력).

사용 예:
    python -m bp_detect analyze 통화내역.xlsx --manifest manifest.csv --top 10
    python -m bp_detect analyze 통화내역.xlsx --manifest manifest.csv --json result.json
    python -m bp_detect serve --port 8123
"""

from __future__ import annotations

import argparse
import json
import sys


def _cmd_analyze(args: argparse.Namespace) -> int:
    from .config import AnalysisConfig
    from .engine import analyze_file
    from .manifest import load_manifest

    prior = load_manifest(args.manifest, intervention_date=args.intervention_date)
    print(f"[사전정보] {prior.describe()}", file=sys.stderr)

    config = AnalysisConfig.from_prior(prior, suspect_threshold=args.threshold)
    result = analyze_file(args.call_file, config, labels=prior.labels)
    payload = result.to_dict(top_n=args.top)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"[저장] {args.json}", file=sys.stderr)
    else:
        json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
        print()

    # 사람이 읽을 요약은 stderr 로 (stdout 은 JSON 전용 유지)
    print(
        f"[요약] 통화 {result.total_calls:,}건 / 노드 {result.unique_nodes:,}개 / "
        f"분석대상 {result.analyzed_nodes:,}개",
        file=sys.stderr,
    )
    for r in result.ranking[: args.top or 5]:
        label = f" ({r.label})" if r.label else ""
        print(
            f"  {r.rank}위 {r.node}{label}  {r.total_score:.2f}점  {r.verdict}",
            file=sys.stderr,
        )
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("bp_detect.api:app", host=args.host, port=args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bp_detect", description="사이버캅 대포폰 식별 모듈")
    sub = parser.add_subparsers(dest="command", required=True)

    p_an = sub.add_parser("analyze", help="통화내역 파일 분석")
    p_an.add_argument("call_file", help="통화내역 엑셀(.xlsx)/CSV 경로")
    p_an.add_argument("--manifest", required=True, help="manifest.csv 경로 (사전정보)")
    p_an.add_argument("--intervention-date", default=None, help="잠적일 (manifest 에 없을 때, 예: 2017-11-22)")
    p_an.add_argument("--threshold", type=float, default=60.0, help="용의 판정 임계점수 (기본 60)")
    p_an.add_argument("--top", type=int, default=None, help="상위 N개만 출력")
    p_an.add_argument("--json", default=None, help="결과 JSON 저장 경로")
    p_an.set_defaults(func=_cmd_analyze)

    p_sv = sub.add_parser("serve", help="REST API 서버 구동")
    p_sv.add_argument("--host", default="127.0.0.1")
    p_sv.add_argument("--port", type=int, default=8123)
    p_sv.set_defaults(func=_cmd_serve)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
