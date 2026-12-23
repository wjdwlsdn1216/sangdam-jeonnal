"""브랜드 숫자에서 질문을 만든다. 점주에게 물을 질문(전화), 본사에 물을 질문(상담), 연습용 가짜 가게.

점주 질문 하나의 모양
- id, ask(묻는 말), why(이 브랜드에서 묻는 까닭), opts[{v 저장값, t 단추 글, f 되물을 까닭이 되는 답인가}]
- fact(결과 화면의 '자료' 칸), said(결과 화면의 'AI가 한 말' 칸)
- back(본사에 되물을 문장. {n} 이 질문에 답한 점주 수, {k} f가 붙은 답을 한 점주 수)
- none(아직 답이 없을 때 본사에 먼저 물을 문장), w(먼저 고르는 무게)
"""
import re
from functools import cache

from site_core import STARTUP_Q, basis, cost_total, facts, flagged, norm, pct, term, load, told, usable, won, year

# 대표 인용을 고르는 규칙: 부정적인 말만 있는 문장과 다른 브랜드를 설명하는 문장은 쓰지 않는다
BAD = re.compile(r"매출이 적은|매출은? [^.]{0,20}낮|낮게 나|낮아|감소|줄었|단점|부담이 (?:크|큰|높)|떨어|적자|위험|과포화|우려|낮은 등급|계약 종료|어렵|보수적|확정되지|주의")
GOOD = re.compile(r"인지도|안정|장점|강점|추천|유명|인기|꾸준|검증|경쟁력|가성비|선호|대표|맛|효율|적합|유리|고려|부담이 (?:낮|적)|좋")

TYPO = ("필요 칭 않아",)  # 원문의 오타가 든 문장. 고쳐 쓰지 않고 맨 앞에만 올리지 않는다


def opt(v, t, f=False):
    return {"v": v, "t": t, "f": f}


def monthly(k):
    return won(k / 12)


def low_close(b):
    """이 브랜드를 '폐점률이 낮다'며 소개한 답. 브랜드가 내세운다고 옮긴 말은 뺀다. 표의 한 줄보다 문장, 짧은 것부터."""
    rows = [x for x in facts()["low_close_claims"] if x["slug"] == b["slug"] and "내세우" not in x["text"]]
    return sorted(rows, key=lambda x: (x["text"].count(" · "), len(x["text"])))


@cache
def name_set():
    return {x for b in load()["brands"] + load()["unmatched"] for x in [b["name"], *(a["name"] for a in b["aliases"])]}


@cache
def all_names():
    """자료에 나오는 브랜드 이름을 긴 것부터 찾는 식."""
    return re.compile("|".join(re.escape(x) for x in sorted(name_set(), key=len, reverse=True)))


def tells(text, name):
    """이름만 늘어놓은 줄이 아니라 브랜드를 설명한 말이 있는가. 이름과 괄호를 빼고 한글이 여덟 자 넘게 남아야 한다."""
    left = re.sub(r"추천 (?:브랜드|아이템)(?: 예시)?", "", re.sub(r"\([^)]*\)", "", all_names().sub("", text.replace(name, ""))))
    return len(re.findall(r"[가-힣]", left)) >= 8


def beaten(text, names):
    """다른 브랜드가 더 낫다고 견준 문장인가. "연평균 매출은 BHC가 더 높게"처럼 남의 이름 바로 뒤에 더·우세·앞선다가 오면 참."""
    mine, known = {norm(x) for x in names}, {norm(x) for x in name_set()}
    hits = re.findall(r"([^\s,(]+?)(?:이|가|은|는)\s*(?:더 |우세|앞서|앞선)", text)
    return any(norm(x) in known - mine for x in hits)


def lead_said(b, q=None):
    """화면 맨 앞에 놓을 AI 답 한 문장. 창업 질문의 답, 완결된 문장, 까닭이 많은 문장 순서. 마땅한 것이 없으면 None."""
    low = [x | {"q": STARTUP_Q} for x in low_close(b) if " · " not in x["text"]] if b.get("slug") else []
    if low and q in (None, STARTUP_Q):
        return low[0]
    called = [b["name"], *(a["name"] for a in b.get("aliases", []))]
    names = "|".join(map(re.escape, called))
    other = re.compile(rf"(?:{names})\s*(?:보다|와 같은|과 같은)")
    ok = [x for x in b["said"] if (q is None or x["q"] == q) and not other.search(x["text"]) and not beaten(x["text"], called) and not any(t in x["text"] for t in TYPO) and tells(x["text"], b["name"]) and (" · " not in x["text"] or GOOD.search(x["text"])) and not (BAD.search(x["text"]) and not GOOD.search(x["text"]))]
    return min(ok, key=lambda x: (x["q"] != STARTUP_Q, " · " in x["text"], not re.search(r"[다요]\.?$", x["text"]), bool(BAD.search(x["text"])), -x["score"]), default=None)


def questions_for(b):
    """본사 상담 때 물을 질문. (근거, 질문) 목록."""
    q, n, answers, y = [], b["stores"], facts()["startup_answers"], year()
    out, odd = b["end"] + b["cancel"], flagged(b, "history")
    sales, cost = usable(b, "sales"), usable(b, "cost")
    if n == 0:
        q.append(("자료에 가맹점이 0으로 적힘(비어 있을 수 있음)", "지금 운영 중인 가맹점이 몇 곳이고 각각 언제 열었는지 목록으로 보여 주실 수 있나요?"))
    elif n < 10:
        q.append((f"가맹점 {n}곳", f"자료에 가맹점이 {n}곳으로 적혀 있습니다. 예상 매출은 어느 매장을 기준으로 계산한 것인지 서면으로 받을 수 있나요?"))
    if sales:
        q.append((f"가맹점 평균매출 1년 {won(sales)}", f"가맹점 평균매출이 1년에 {won(sales)}으로 적혀 있습니다. 제가 보는 상권·평수와 비슷한 매장의 매출과, 평균에 못 미치는 매장이 몇 곳인지 알려 주실 수 있나요?"))
    elif b["sales"]:
        q.append(("평균매출 값이 이례적임", "정보공개서에 적힌 가맹점 평균매출을 원문에서 함께 확인하고 싶습니다. 몇 곳의 몇 달 매출로 계산한 값인가요?"))
    elif n > 0:
        q.append(("평균매출이 자료에 0으로 적힘", "자료에 가맹점 평균매출이 0으로 적혀 있습니다. 까닭이 무엇이고, 매장별 실제 매출을 확인할 방법이 있나요?"))
    if n >= 10 and b["chg"] / n >= 0.05:
        q.append((f"{y} 명의 변경 {b['chg']:,}곳, 가맹점의 {pct(b['chg'] / n)}", f"가맹점 {n:,}곳인데 {y} 명의 변경이 {b['chg']:,}곳으로 적혀 있습니다. 주로 어떤 사정이었고, 넘겨받는 사람은 가맹금과 교육비를 다시 내나요?"))
    if odd:
        q.append(("종료·신규 값이 가맹점 수 변화와 맞지 않음", f"정보공개서에 적힌 {y} 계약 종료와 해지, 새로 연 가맹점 수를 원문에서 함께 확인하고 싶습니다. 가맹점이 줄어든 까닭은 무엇인가요?"))
    elif out > 0:
        quit_ask = "어떤 까닭이었고, 중간에 그만둔 점주는 위약금을 얼마나 냈나요?" if b["cancel"] else "점주들이 다시 계약하지 않은 까닭은 무엇인가요?"
        nums = [f"계약 종료 {b['end']:,}곳"] * bool(b["end"]) + [f"계약 해지 {b['cancel']:,}곳"] * bool(b["cancel"])
        q.append((", ".join(nums), f"{y} 끝난 계약이 {out:,}곳({', '.join(nums)})으로 적혀 있습니다. {quit_ask}"))
    if n >= 10 and b["new"] / n >= 0.2 and not odd:
        q.append((f"{y} 신규 {b['new']:,}곳, 가맹점의 {pct(b['new'] / n)}", f"{y} 새로 연 가맹점이 {b['new']:,}곳입니다. 제 가게의 영업지역(다른 매장을 내지 않기로 약속하는 구역)을 계약서에 어떤 범위로 적나요?"))
    if cost:
        etc = b["cost"]["etc"]
        q.append((f"창업 비용 합계 {won(cost)}, 그중 기타 비용 {won(etc)}", f"신고된 창업 비용 {won(cost)} 가운데 기타 비용이 {won(etc)}입니다. 인테리어, 설비, 처음 들여놓는 물건값이 각각 얼마이고, 점포 보증금과 권리금은 빠져 있는 것이 맞나요?"))
    elif b.get("cost"):
        q.append(("창업 비용 값이 이례적임", "정보공개서에 적힌 창업 비용에 인테리어와 설비가 들어 있나요? 문을 열 때까지 드는 돈을 항목별로 서면으로 받을 수 있나요?"))
    q.append((f"AI 답 {answers}편 중 필수 품목·차액가맹금을 말한 답 {term('차액가맹금·필수품목')}편", "본사에서 꼭 사야 하는 물건 목록과, 그 물건에서 본사가 남기는 돈(차액가맹금)을 알려 주실 수 있나요?"))
    q.append(("계약서에서 확인할 조항", "계약 기간 중간에 그만두면 위약금을 어떻게 계산하나요? 계약서의 해당 조항을 미리 볼 수 있나요?"))
    return q


def owner_questions(b):
    """점주에게 전화로 물을 질문. 다섯 가지는 늘 있고, 브랜드 숫자에 따라 질문이 더해지고 순서와 문장이 바뀐다."""
    n, out, y = b["stores"], b["end"] + b["cancel"], year()
    big, odd = n >= 10, flagged(b, "history")
    chg_rate, out_rate, new_rate = (b["chg"] / n, out / n, b["new"] / n) if big else (0, 0, 0)
    if odd:  # 종료·신규 값이 가맹점 수 변화와 맞지 않으면 문장에 쓰지 않는다
        out, out_rate, new_rate = 0, 0, 0
    sales, cost = usable(b, "sales"), usable(b, "cost")
    answers = facts()["startup_answers"]
    low = low_close(b)
    qs = []

    if b["chg"]:
        moved = f"{y} 명의 변경 {b['chg']:,}곳" + (f", 가맹점 {n:,}곳의 {pct(chg_rate)}" if big else "")
        why = f"{moved}. 왜 바뀌었는지는 자료에 없습니다."
        told = f"자료에는 {y} 명의 변경이 {b['chg']:,}곳으로 적혀 있습니다. 주로 어떤 사정이었고, 넘겨받는 사람은 가맹금과 교육비를 다시 내나요?"
    else:
        moved = "명의 변경이 0으로 적힘" + ("(비어 있을 수 있음)" if not n else "")
        why = f"{moved}. 실제로도 그런지 점주에게 묻습니다."
        told = f"자료에는 {y} 명의 변경이 0으로 적혀 있습니다. 그 뒤에 넘긴 가게인지, 어떤 사정이었는지 알려 주실 수 있나요?"
    qs.append({
        "id": "own", "w": 5 if chg_rate >= 0.05 else 2, "first": 0 if low or chg_rate >= 0.05 else 2,
        "ask": "처음부터 이 가게를 하셨나요, 다른 분에게 넘겨받으셨나요?", "why": why,
        "opts": [opt("first", "처음부터 했음"), opt("took", "넘겨받았음", True), opt("skip", "말하기 어렵다고 함")],
        "fact": moved, "said": low[0]["text"] if low else "",
        "back": f"답한 점주 {{n}}명 중 {{k}}명이 가게를 넘겨받았다고 했습니다. {told}",
        "none": f"{y} 명의 변경이 {b['chg']:,}곳으로 적혀 있습니다. 주로 어떤 사정이었나요?" if b["chg"] else "최근에 명의가 바뀐 가맹점이 있었나요? 있었다면 어떤 사정이었나요?"})

    if chg_rate >= 0.05:
        qs.append({
            "id": "refee", "w": 3, "first": 1,
            "ask": "가게를 넘기거나 넘겨받을 때 본사에 따로 내는 돈이 있다고 들으셨나요?",
            "why": f"명의 변경 비율이 {pct(chg_rate)}라서 나중에 넘길 때 드는 돈도 알아 둘 만합니다.",
            "opts": [opt("no", "없다고 들음"), opt("yes", "있다고 들음", True), opt("skip", "모름")],
            "fact": "자료에 없음", "said": "",
            "back": "답한 점주 {n}명 중 {k}명이 가게를 넘길 때 본사에 내는 돈이 있다고 했습니다. 얼마이고 계약서 어디에 적혀 있나요?",
            "none": "가게를 다른 사람에게 넘길 때 본사에 내는 돈이 있나요?"})

    if sales:
        ask = f"본사 신고 자료에는 가맹점 평균매출이 한 달에 {monthly(sales)}쯤으로 나와요. 사장님 가게는 그보다 어떤가요?"
        why = f"가맹점 평균매출 1년 {won(sales)}(열두 달로 나누면 {monthly(sales)})"
        back = f"가맹점 평균매출이 1년에 {won(sales)}으로 적혀 있는데, 답한 점주 {{n}}명 중 {{k}}명은 그보다 적다고 했습니다. 제 예정지와 비슷한 매장의 매출을 서면으로 받을 수 있나요?"
        opts, fact = [opt("more", "더 많음"), opt("same", "비슷함"), opt("less", "더 적음", True), opt("skip", "답하지 않음")], why
    else:
        ask = "계약 전에 본사가 말한 매출과 비교하면 지금은 어떤가요?"
        fact = "평균매출 값이 이례적이라 쓰지 않음" if b["sales"] else "평균매출이 0으로 적힘(비어 있을 수 있음)"
        why = fact + ". 그래서 점주에게 바로 묻습니다."
        back = "답한 점주 {n}명 중 {k}명이 계약 전에 들은 매출보다 적다고 했습니다. 예상 매출을 어느 매장으로 계산했는지 서면으로 받을 수 있나요?"
        opts = [opt("more", "들은 것보다 많음"), opt("same", "비슷함"), opt("less", "들은 것보다 적음", True), opt("skip", "답하지 않음")]
    qs.append({"id": "sales", "w": 5, "first": 3, "ask": ask, "why": why, "opts": opts, "fact": fact, "said": "", "back": back,
               "none": "제 예정지와 상권·평수가 비슷한 매장의 매출을 서면으로 받을 수 있나요?"})

    cost_fact = f"신고된 창업 비용 합계 {won(cost)}(점포 보증금·권리금 제외)" if cost else "신고된 창업 비용 값이 이례적이라 쓰지 않음" if cost_total(b) else "창업 비용이 0으로 적힘(비어 있을 수 있음)" if cost_total(b) == 0 else "창업 비용 기재 없음"
    qs.append({
        "id": "cost", "w": 4, "first": 4, "ask": "처음 들은 창업 비용 말고 더 들어간 돈이 있었나요?", "why": cost_fact,
        "opts": [opt("no", "거의 없었음"), opt("some", "조금 더 들었음"), opt("lot", "많이 더 들었음", True), opt("skip", "답하지 않음")],
        "fact": cost_fact, "said": "",
        "back": "답한 점주 {n}명 중 {k}명이 처음 들은 것보다 돈이 많이 더 들었다고 했습니다. " + (f"신고된 창업 비용 {won(cost)}에 없는 항목과 금액을 적어 주실 수 있나요?" if cost else "문을 열 때까지 드는 돈을 항목별로 적어 주실 수 있나요?"),
        "none": "신고된 창업 비용에 들어 있지 않은 돈은 무엇이고 얼마쯤인가요?"})

    if new_rate >= 0.15:
        qs.append({
            "id": "near", "w": 4, "first": 5, "ask": "가게를 연 뒤에 가까운 곳에 같은 브랜드가 또 생겼나요?",
            "why": f"{y} 새로 연 곳 {b['new']:,}곳, 가맹점의 {pct(new_rate)}",
            "opts": [opt("no", "안 생겼음"), opt("ok", "생겼지만 괜찮음"), opt("hit", "생겨서 손님이 줄었음", True), opt("skip", "모름")],
            "fact": f"{y} 새로 연 곳 {b['new']:,}곳", "said": "",
            "back": f"답한 점주 {{n}}명 중 {{k}}명이 가까운 곳에 같은 브랜드가 생겨 손님이 줄었다고 했습니다. {y} 새로 연 가맹점이 {b['new']:,}곳인데, 제 영업지역을 계약서에 어떤 범위로 적나요?",
            "none": "제 가게 가까이에 같은 브랜드를 또 내지 않는다고 계약서에 적나요? 범위는 어디까지인가요?"})
    if odd or out and (out_rate >= 0.05 or out > b["chg"]):
        ended = "종료·신규 값이 가맹점 수 변화와 맞지 않아 쓰지 않음" if odd else f"{y} 끝난 계약 {out:,}곳"
        qs.append({
            "id": "quit", "w": 4, "first": 5.5 if not odd and out <= b["chg"] else 1.5 if odd or low else -1, "ask": "이 브랜드를 하다가 그만둔 가게를 아시나요? 왜 그만뒀다고 들으셨나요?",
            "why": ended + ("." if odd else f"(종료 {b['end']:,}곳, 해지 {b['cancel']:,}곳)" if b["end"] and b["cancel"] else ""),
            "opts": [opt("none", "모름"), opt("own", "개인 사정·계약 만료"), opt("money", "장사가 안 돼서", True), opt("hq", "본사와 문제로", True)],
            "fact": ended, "said": low[0]["text"] if low else "",
            "back": "답한 점주 {n}명 중 {k}명이 장사나 본사 문제로 그만둔 가게를 안다고 했습니다. " + (f"{y} 끝난 계약 {out:,}곳은 각각 어떤 까닭이었나요?" if out else "최근에 계약이 끝난 가맹점은 몇 곳이고 각각 어떤 까닭이었나요?"),
            "none": f"{y} 계약이 끝난 {out:,}곳은 어떤 까닭이었나요?" if out else "최근에 계약이 끝난 가맹점은 몇 곳이고 어떤 까닭이었나요?"})
    if not big or b.get("change", {}).get("falling_2y"):
        qs.append({
            "id": "help", "w": 3, "first": 5.7, "ask": "본사가 약속한 교육이나 지원을 실제로 받으셨나요?",
            "why": "가맹점 수가 두 해 이어 줄었습니다." if big else f"자료의 가맹점 수가 {n}곳입니다." if n else "자료의 가맹점 수가 0으로 적혀 있습니다(비어 있을 수 있음).",
            "opts": [opt("yes", "받았음"), opt("part", "일부만 받았음", True), opt("no", "못 받았음", True), opt("skip", "답하지 않음")],
            "fact": "자료에 없음", "said": "",
            "back": "답한 점주 {n}명 중 {k}명이 약속한 지원을 다 받지 못했다고 했습니다. 어떤 지원을 언제까지 해 주는지 계약서에 적어 주실 수 있나요?",
            "none": "문을 연 뒤에 본사가 해 주는 지원은 무엇이고, 계약서에 적혀 있나요?"})

    said_supply = term("차액가맹금·필수품목")
    qs.append({
        "id": "supply", "w": 3, "first": 6, "ask": "본사에서 꼭 사야 하는 물건 값은 견딜 만한가요?",
        "why": f"AI 답 {answers}편 중 이 돈(필수 품목·차액가맹금)을 말한 답은 {said_supply}편입니다.",
        "opts": [opt("ok", "괜찮음"), opt("hard", "부담됨", True), opt("skip", "답하지 않음")],
        "fact": "이 사이트가 쓰는 자료에 없음", "said": "",
        "back": "답한 점주 {n}명 중 {k}명이 본사에서 꼭 사야 하는 물건 값이 부담된다고 했습니다. 품목 목록과, 본사가 그 물건에서 남기는 돈을 알려 주실 수 있나요?",
        "none": "본사에서 꼭 사야 하는 물건은 무엇이고, 본사가 그 물건에서 남기는 돈은 얼마인가요?"})
    qs.sort(key=lambda x: x["first"])
    qs.append({
        "id": "again", "w": 4, "first": 9, "ask": "다시 고른다면 이 브랜드를 하시겠어요?", "why": "마지막에 묻습니다. 앞의 답을 한 번에 정리해 줍니다.",
        "opts": [opt("yes", "다시 하겠음"), opt("hmm", "고민된다고 함"), opt("no", "안 하겠음", True), opt("skip", "답하지 않음")],
        "fact": "자료에 없음", "said": "",
        "back": "답한 점주 {n}명 중 {k}명이 다시 고른다면 이 브랜드를 하지 않겠다고 했습니다. 본사는 점주들이 가장 힘들어하는 일을 무엇으로 알고 있고, 어떻게 돕고 있나요?",
        "none": "점주들이 가장 힘들어하는 일은 무엇이고, 본사는 어떻게 돕고 있나요?"})
    for x in qs:
        del x["first"]
    return qs


def request_text(b):
    """본사에 보낼 명단 요청 문자. 정보공개서와 현황문서는 제7조, 가맹계약서는 제11조라 나눠 적는다."""
    return (f"안녕하세요. {b['name']} 가맹 상담을 준비하는 사람입니다.\n"
            "아래 문서를 받고 싶습니다.\n"
            "1. 정보공개서\n"
            "2. 인근가맹점 현황문서(제 점포 예정지에서 가장 가까운 가맹점 10곳의 상호, 소재지, 전화번호)\n"
            "가맹사업법 제7조에 따라 함께 주시는 문서로 알고 있습니다.\n"
            "3. 가맹계약서\n"
            "제11조에 따라 계약하기 전에 미리 받아 읽어 보려고 합니다.\n"
            "각각 언제 받을 수 있을까요?\n"
            "점포 예정지: (동네 이름을 적으세요)")


def number_line(b):
    """결과 화면과 복사문에 쓰는 신고 숫자 한 줄."""
    n, out, y = b["stores"], b["end"] + b["cancel"], year()
    if not n:
        return "가맹점 수가 0으로 적혀 있음(비어 있을 수 있음)"
    ended = "끝난 계약 값은 가맹점 수 변화와 맞지 않아 쓰지 않음" if flagged(b, "history") else f"{y} 끝난 계약(종료·해지) {told(out)}"
    return f"가맹점 {n:,}곳, {ended}, 명의 변경 {told(b['chg'])}"


def case_data(b):
    """통화·결과 화면이 읽는 브랜드 하나의 자료."""
    said = lead_said(b)
    return {
        "slug": b["slug"], "name": b["name"],
        "said": {"text": said["text"], "from": f"{said['model']}, 측정 주 {said['week']}"} if said else None,
        "facts": number_line(b), "basis": basis(), "request": request_text(b), "q": owner_questions(b),
    }


def practice_data():
    """연습 통화용. 브랜드, 숫자, 점주, 답이 모두 지어낸 것이다. 실제 브랜드 자료를 쓰지 않는다."""
    fake = {
        "slug": "practice", "name": "연습분식", "stores": 120, "new": 30, "end": 4, "cancel": 2, "chg": 15, "sales": 240000,
        "cost": {"join": 5000, "edu": 3000, "deposit": 2000, "etc": 50000, "total": 60000}, "flags": [], "said": [],
    }
    d = case_data(fake)
    first = ["none", "first", "took", "first", "took", "took", "first", "first", "took", "first"]
    lines = {
        "own": {"first": "처음부터 제가 했어요. 올해로 4년째예요.", "took": "작년에 다른 분한테 넘겨받았어요."},
        "refee": {"no": "그런 돈은 없다고 들었어요.", "yes": "네, 교육비를 다시 냈어요.", "skip": "글쎄요, 그건 잘 모르겠네요."},
        "sales": {"more": "그보다는 좀 더 나와요.", "same": "비슷해요. 여름엔 조금 빠지고요.", "less": "그만큼은 안 나와요. 많이 적어요."},
        "cost": {"no": "들은 만큼만 들었어요.", "some": "간판 때문에 조금 더 들었어요.", "lot": "전기 공사랑 철거로 꽤 많이 더 들었어요."},
        "near": {"no": "근처엔 없어요.", "ok": "하나 생겼는데 괜찮아요.", "hit": "길 건너에 생겨서 손님이 줄었어요."},
        "quit": {"none": "그만둔 집은 잘 몰라요.", "own": "계약 끝나고 쉬신다고 들었어요.", "money": "장사가 안 돼서 접었다고 들었어요."},
        "supply": {"ok": "이 정도면 괜찮아요.", "hard": "소스값이 자꾸 올라서 부담돼요."},
        "again": {"yes": "네, 다시 해도 이걸 할 것 같아요.", "hmm": "음, 고민될 것 같은데요.", "no": "아니요, 다시는 안 할래요."},
    }
    turn = {"refee": "yes no skip yes yes no no no yes no", "sales": "same less less more less same less less same less", "cost": "no lot some lot some no lot some lot no",
            "near": "no no hit ok no hit no ok no no", "quit": "none none money none own none none money none none", "supply": "ok hard ok hard ok ok hard ok hard ok", "again": "yes hmm no yes hmm yes no hmm yes yes"}
    owners = []
    for i in range(10):
        ans = {"own": "took" if first[i] == "took" else "first"} | {k: v.split()[i] for k, v in turn.items()}
        ans = {q["id"]: ans[q["id"]] for q in d["q"] if q["id"] in ans}
        owners.append({"name": f"연습 점주 {i + 1}", "status": "" if i != 3 else "refused", "answers": ans, "lines": {k: lines[k][v] for k, v in ans.items()}})
    d.update({"practice": True, "said": {"text": "연습분식은 폐점이 적고 처음 하는 사람도 하기 쉬운 브랜드입니다.", "from": "지어낸 문장"},
              "basis": "연습용으로 지어낸 숫자", "script": owners})
    for q in d["q"]:
        if q["id"] == "supply":
            q["why"] = "이 돈(필수 품목·차액가맹금)은 AI 답에 잘 나오지 않습니다."
    return d
