"""공공데이터포털의 공정거래위원회 가맹정보 API에서 자료를 받아 data/ftc/에 저장한다.
키는 환경 변수 DATA_GO_KR_KEY로만 읽는다(일반 인증키 Decoding 값).
- 브랜드별 창업 금액 현황 (15110265): FftcBrandFntnStatsService/getBrandFntnStats, 금액 단위 천 원
- 브랜드별 가맹점 현황 (15110241): FftcBrandFrcsStatsService/getBrandFrcsStats
  가맹점 수, 신규 등록, 계약 종료, 계약 해지, 명의 변경, 평균매출(천 원)

쓰는 법: python scripts/fetch_ftc.py [연도 ...]   (적지 않으면 2025 2024 2023)
종료 코드: 0 모두 받음 / 1 시작하지 못함(키 없음·키 거절) / 2 일부만 받음(못 받은 파일은 전에 받은 것이 그대로 남음)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "ftc"
KEY = os.environ.get("DATA_GO_KR_KEY", "").strip()
BASE = "https://apis.data.go.kr/1130000"
YEARS = ["2025", "2024", "2023"]
ROWS = 1000
TRIES = 4
JOBS = [
    ("창업 금액", "startup_cost", "FftcBrandFntnStatsService/getBrandFntnStats"),
    ("가맹점 현황", "stores", "FftcBrandFrcsStatsService/getBrandFrcsStats"),
]


class FetchError(RuntimeError):
    """이 자료를 받지 못했다."""


class KeyRejected(FetchError):
    """키가 틀렸거나 활용신청이 안 됐거나 하루 한도를 다 썼다."""


def redact(text):
    """키는 주소에 들어가므로 오류 문구에서 원래 값과 주소용으로 바꾼 값을 모두 지운다."""
    text = str(text)
    for k in {KEY, urllib.parse.quote(KEY, safe=""), urllib.parse.quote_plus(KEY)} - {""}:
        text = text.replace(k, "***")
    return text


def parse(raw):
    """정상 응답이면 dict. 포털은 키·한도 오류를 HTTP 200에 XML로 보내기도 해서 따로 가린다."""
    text = raw.decode("utf-8", "replace")
    if text.lstrip().startswith("<"):
        if "SERVICE_KEY" in text or "SERVICE KEY" in text or "LIMITED_NUMBER" in text or "ACCESS_DENIED" in text:
            raise KeyRejected(redact(text[:300]))
        raise ValueError("JSON이 아닌 응답: " + redact(text[:200]))
    data = json.loads(text)
    if not isinstance(data, dict) or "totalCount" not in data:
        raise ValueError("totalCount가 없는 응답: " + redact(text[:200]))
    return data


def page(op, no, rows, **params):
    q = urllib.parse.urlencode({"serviceKey": KEY, "pageNo": no, "numOfRows": rows, "resultType": "json", **params})
    last = ""
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(f"{BASE}/{op}?{q}", timeout=90) as r:
                return parse(r.read())
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {redact(e.read().decode('utf-8', 'replace')[:200])}"
            if e.code in (401, 403, 429):
                raise KeyRejected(f"{op}: {last}") from None
        except (OSError, ValueError) as e:  # 간헐적 시간 초과가 있어 다시 시도
            last = f"{type(e).__name__}: {redact(e)}"
        if attempt < TRIES - 1:
            time.sleep(3 + attempt * 3)
    raise FetchError(f"{op} {params} {no}쪽: {TRIES}번 시도했지만 실패 ({last})")


def all_items(op, **params):
    """모든 쪽을 받는다. 전체 건수보다 적게 받았으면 저장하지 않도록 오류로 올린다."""
    first = page(op, 1, ROWS, **params)
    total, items = int(first.get("totalCount") or 0), list(first.get("items") or [])
    no = 1
    while len(items) < total:
        no += 1
        got = page(op, no, ROWS, **params).get("items") or []
        if not got:
            break
        items += got
        time.sleep(0.3)
    if not items:
        raise FetchError(f"{op} {params}: 0건")
    if len(items) < total:
        raise FetchError(f"{op} {params}: 전체 {total}건 중 {len(items)}건만 받음")
    return total, items


def save(name, items):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / (name + ".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8", newline="\n")
    os.replace(tmp, OUT / name)


def main(argv=None):
    if not KEY:
        print("DATA_GO_KR_KEY 환경 변수가 없습니다.", file=sys.stderr)
        return 1
    failed = 0
    for yr in (sys.argv[1:] if argv is None else argv) or YEARS:
        for label, prefix, op in JOBS:
            name = f"{prefix}_{yr}.json"
            try:
                total, items = all_items(op, yr=yr)
            except KeyRejected as e:
                print(f"키가 거절됐거나 하루 한도를 다 썼습니다. 활용신청 상태도 확인하세요. {e}", file=sys.stderr)
                return 1
            except FetchError as e:
                failed += 1
                kept = "전에 받은 파일은 그대로 둡니다" if (OUT / name).exists() else "전에 받은 파일도 없습니다"
                print(f"{label} {yr} 받지 못함({kept}): {e}", file=sys.stderr)
                continue
            save(name, items)
            print(f"{label} {yr}: 전체 {total}건, 받은 {len(items)}건", flush=True)
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
