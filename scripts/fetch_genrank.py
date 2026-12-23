"""GenRank.com API v2에서 외식 프랜차이즈 카테고리의 질문·답 원문·순위를 받아 data/genrank/에 저장한다.
키는 환경 변수 GENRANK_API_KEY로만 읽는다. 이미 받은 (질문, 주)는 다시 받지 않는다(주간 측정값은 바뀌지 않음).
쓰는 경로: /runs, /categories/{key}/questions, /categories/{key}/rankings, /questions/{slug}/results

종료 코드: 0 모두 받음 / 1 시작하지 못함(키 없음·키 거절) / 2 일부만 받음(받은 것은 남아 있고 다시 실행하면 이어서 받음)
가장 최근 주의 답이 질문 하나라도 비어 있거나 AI 일부의 답만 왔으면 2로 끝난다. 주간 갱신은 거기서 멈추고 전 주의 사이트가 그대로 남는다.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
CATEGORY = "services-restaurant-brands"
OUT = Path(__file__).resolve().parent.parent / "data" / "genrank"
KEY = os.environ.get("GENRANK_API_KEY", "").strip()
KST = timezone(timedelta(hours=9))
PAUSE = 2.5  # 등록 키는 분당 30건
PAUSE_SUNDAY = 6.5  # 일요일(KST)은 분당 10건
MAX_WAIT = 300  # 이보다 오래 기다리라고 하면 하루 한도를 다 쓴 것으로 본다
TRIES = 4
STOP_AFTER = 3  # 연달아 이만큼 실패하면 서버 문제로 보고 멈춘다


class FetchError(RuntimeError):
    """이 요청 하나를 받지 못했다."""


class QuotaExceeded(FetchError):
    """한도를 다 써서 지금은 더 받을 수 없다."""


class KeyRejected(FetchError):
    """키가 틀렸거나 권한이 없다."""


def redact(text):
    return str(text).replace(KEY, "***") if KEY else str(text)


def is_sunday(now=None):
    return (now or datetime.now(KST)).astimezone(KST).weekday() == 6


def pause_seconds(now=None):
    return PAUSE_SUNDAY if is_sunday(now) else PAUSE


def retry_after(err, body):
    """429 응답이 알려 준 대기 시간(초). 본문, 머리글 순으로 찾고 없으면 60."""
    try:
        return max(0, float(json.loads(body)["retry_after_seconds"]))
    except (ValueError, KeyError, TypeError):
        pass
    try:
        return max(0, float(err.headers.get("Retry-After")))
    except (ValueError, TypeError, AttributeError):
        return 60


def get(path, **params):
    """JSON을 돌려준다. 404는 None. 나머지 실패는 FetchError 계열로 올린다."""
    params["language"] = "ko"
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {KEY}", "User-Agent": "franchise-numbers/0.1"})
    last = ""
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            time.sleep(pause_seconds())
            return data
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            last = f"HTTP {e.code} {redact(body[:200])}"
            if e.code == 404:
                time.sleep(pause_seconds())
                return None
            if e.code in (401, 403):
                raise KeyRejected(f"{path}: {last}") from None
            if e.code == 429:
                wait = retry_after(e, body)
                if wait > MAX_WAIT:
                    raise QuotaExceeded(f"{path}: {wait:.0f}초 뒤에 다시 받을 수 있음") from None
                print(f"분당 한도에 걸려 {wait:.0f}초 기다립니다.", flush=True)
                time.sleep(wait + 1)
                continue
            if e.code < 500:
                raise FetchError(f"{path}: {last}") from None
        except (OSError, ValueError) as e:  # 연결 실패·시간 초과(OSError), 잘린 JSON(ValueError)
            last = f"{type(e).__name__}: {redact(e)}"
        if attempt < TRIES - 1:
            time.sleep(5 * (attempt + 1))
    raise FetchError(f"{path}: {TRIES}번 시도했지만 실패 ({last})")


def save(name, obj):
    """임시 파일에 다 쓴 뒤 이름을 바꾼다. 중간에 끊겨도 반쪽 파일이 남지 않는다."""
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    os.replace(tmp, p)


def ai_count(d):
    """답 묶음에 든 AI가 몇 종류인지."""
    return len({r.get("model_id") if isinstance(r, dict) else i for i, r in enumerate((d or {}).get("responses") or [])})


def saved_count(p):
    """받아 둔 파일에 든 AI가 몇 종류인지. 없거나 깨진 파일은 0이고, 그러면 다시 받는다."""
    try:
        return ai_count(json.loads(p.read_text(encoding="utf-8")))
    except (OSError, ValueError, AttributeError):
        return 0


def short_of(have, latest, before=None):
    """AI 일부의 답만 온 것으로 보이는 (질문, 주). have는 {(질문, 주): AI 가짓수}.
    같은 주의 다른 질문보다 적으면 모자란 것으로 본다. before(그 전 주)를 주면 가장 최근 주는 그 주와도 견준다."""
    best = {}
    for (_, w), n in have.items():
        best[w] = max(best.get(w, 0), n)
    if latest in best:
        best[latest] = max(best[latest], best.get(before, 0))
    return [k for k, n in have.items() if 0 < n < best[k[1]]]


def week_span(first, last):
    """첫 주부터 마지막 주까지 7일 간격 날짜. /runs는 최근 주만 알려 주므로 직접 센다."""
    day, out = date.fromisoformat(first), []
    while day.isoformat() <= last:
        out.append(day.isoformat())
        day += timedelta(days=7)
    return out


def fetch_lists():
    """실행 목록·질문·순위. 셋을 다 받은 뒤에만 저장해 서로 다른 주가 섞이지 않게 한다."""
    runs = get("/runs")
    questions = get(f"/categories/{CATEGORY}/questions")
    rankings = get(f"/categories/{CATEGORY}/rankings", limit=100)
    weeks = sorted({r["week_start"] for r in (runs or {}).get("runs", []) if r["status"] == "completed" and r["scope"] == "national"})
    if not weeks or not (questions or {}).get("questions") or not rankings:
        raise FetchError("실행 목록·질문·순위 가운데 빈 응답이 있음")
    save("runs.json", runs)
    save("questions.json", questions)
    save("rankings.json", rankings)
    return weeks, questions["questions"]


def main():
    if not KEY:
        print("GENRANK_API_KEY 환경 변수가 없습니다.", file=sys.stderr)
        return 1
    if is_sunday():
        print(f"오늘은 일요일(KST)이라 분당 한도가 낮습니다(10건). 요청 사이를 {PAUSE_SUNDAY}초로 늘립니다. 급하지 않으면 월요일에 받으세요.", flush=True)
    try:
        weeks, questions = fetch_lists()
    except KeyRejected as e:
        print(f"키가 거절됐습니다. {e}", file=sys.stderr)
        return 1
    except FetchError as e:
        print(f"목록을 받지 못해 멈춥니다. 전에 받은 자료는 그대로입니다. {e}", file=sys.stderr)
        return 2

    active = [q for q in questions if q["status"] == "active"]
    todo = [(q["slug"], w) for q in active for w in week_span(q.get("first_measured_week") or weeks[0], weeks[-1])]
    path = lambda slug, w: OUT / "results" / slug / f"{w}.json"
    have = {(slug, w): saved_count(path(slug, w)) for slug, w in todo}
    before = max((w for _, w in todo if w < weeks[-1]), default=None)
    again = short_of(have, weeks[-1], before)  # 받아 두었지만 AI 일부의 답만 있는 것
    todo = [k for k in todo if not have[k]] + again
    made, kept, empty, failed, streak, stopped = 0, 0, [], [], 0, ""
    for slug, w in todo:
        try:
            d = get(f"/questions/{slug}/results", week=w)
        except (QuotaExceeded, KeyRejected) as e:
            stopped = str(e)
            break
        except FetchError as e:
            failed.append(f"{slug} {w}")
            print(f"받지 못함: {e}", file=sys.stderr)
            streak += 1
            if streak >= STOP_AFTER:
                stopped = f"연달아 {streak}건 실패"
                break
            continue
        streak = 0
        n, old = ai_count(d), have[slug, w]
        if n and n >= old:
            save(f"results/{slug}/{w}.json", d)
            have[slug, w] = n
            made += 1
        elif old:  # 다시 받은 것이 더 적으면 전에 받은 것을 그대로 둔다
            kept += 1
        else:
            empty.append(f"{slug} {w}")
    print(f"최신 주 {weeks[-1]}, 질문 {len(active)}개, 받을 것 {len(todo)}건 중 새로 받은 응답 {made}건, 답이 없는 주 {len(empty)}건, 실패 {len(failed)}건")
    if again:
        print(f"AI 일부의 답만 있던 {len(again)}건을 다시 받아 봤습니다.")
    if empty:
        print("답이 없는 주:", ", ".join(empty))
    if stopped or failed:
        left = len(todo) - made - kept - len(empty)
        print(f"일부만 받았습니다({stopped or '일부 요청 실패'}). 남은 {left}건은 다시 실행하면 이어서 받습니다.", file=sys.stderr)
        return 2
    hole = [x for x in empty if x.endswith(weeks[-1])]
    if hole:
        print(f"가장 최근 주({weeks[-1]})의 답이 아직 {len(hole)}건 비어 있습니다. 새 주가 다 나온 뒤 다시 실행하세요.", file=sys.stderr)
        return 2
    part = [f"{slug} {n}종" for slug, w in short_of(have, weeks[-1]) if w == weeks[-1] for n in [have[slug, w]]]
    if part:
        print(f"가장 최근 주({weeks[-1]})에 AI 일부의 답만 온 질문이 {len(part)}건 있습니다({', '.join(part)}). 다 나온 뒤 다시 실행하세요.", file=sys.stderr)
        return 2
    most = lambda week: max((n for (_, w), n in have.items() if w == week), default=0)
    if before and most(weeks[-1]) < most(before):  # 묻는 AI가 줄어든 주도 있으므로 멈추지 않는다. 다음 실행 때 한 번 더 받아 본다
        print(f"가장 최근 주는 AI {most(weeks[-1])}종으로 그 전 주의 {most(before)}종보다 적습니다. 질문마다 같으므로 그대로 씁니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
