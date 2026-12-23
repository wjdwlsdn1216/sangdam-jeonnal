"""페이지 만들기. 쪽마다 제목·설명·공유 그림을 따로 만든다.

build_index(첫 화면), build_brand(/brand/{이름}/), build_sector(/sector/{업종}/), build_question(/q/{slug}/), build_found, build_list, build_about,
build_call, build_note, build_compare, build_404. 저마다 마지막 줄에서 site_core.page(주소, 제목, 설명, 본문, og=그림)를 부른다.
빈 결과·늦은 자료·실패·꺼진 스크립트의 문구는 SAY와 messages()에 있고, 첫 HTML의 <template>에 들어간다.
"""
import json
import re

from urllib.parse import quote

from site_core import (BASE, CHECK_NOTE, FTC_VIEW, LAW, NAME, OUT, STARTUP_Q, ai_counts_label, ai_said, basis, brand_url, call_url, cell, cost_total, count_cell, e, facts,
                       OLD_WEEK, STORE_FAIL, flagged, gr_c, gr_entity, gr_link, gr_q, josa, load, norm, page, pct, question, quote_block, sector_slug, sector_url, tabs, tidy_dots, told, url, usable, weeks_label, won, year)
from site_questions import case_data, lead_said, low_close, owner_questions, questions_for, request_text

# 사람들이 부르는 다른 이름. 검색에만 쓴다.
NICK = {"동대문 엽기떡볶이": "엽떡 엽기떡볶이", "BBQ": "비비큐 비비큐치킨", "bhc": "비에이치씨", "KFC": "케이에프씨", "메가커피": "메가엠지씨커피 메가mgc커피", "투썸": "투썸플레이스", "이디야": "이디야커피",
        "컴포즈커피": "컴포즈", "배스킨라빈스": "베스킨라빈스 배라", "파리바게뜨": "파바 파리바게트", "맥도날드": "맥날", "60계치킨": "육십계", "뚜레쥬르": "뚜레주르"}
QUICK = ["메가커피", "컴포즈커피", "맘스터치"]  # 첫 화면 바로 가기. 순위가 아니라 예시다
ZERO = "0으로 적힘 <i>(비어 있을 수 있음)</i>"
FOLD = 20  # 표가 이보다 길면 나머지를 접는다


def cnt(n):
    """가맹점 수. 0은 자료에 0으로 적힌 것이라고 밝힌다."""
    return cell("stores", f"{n:,}") + "곳" if n else cell("stores", ZERO)


def warn(b, field):
    return f' <em class="warn">{CHECK_NOTE}</em>' if flagged(b, field) else ""


def out_of(b):
    return b["end"] + b["cancel"]


def rate(b, key):
    v = out_of(b) if key == "out" else b[key]
    return f" <i>{cell(key + '_rate', pct(v / b['stores']))}</i>" if v and b["stores"] >= 10 else ""


def num(b, key, field=""):
    """건수 하나 + 곳 + 비율 + (이례적이면) 표시."""
    v = out_of(b) if key == "out" else b[key]
    return f"{count_cell(key, v)}{rate(b, key)}{warn(b, field) if field else ''}"


def bigger(b):
    """끝난 계약과 명의 변경 가운데 큰 쪽. 같거나, 끝난 계약 값을 믿기 어려우면 빈 값."""
    out, chg = out_of(b), b["chg"]
    return "" if out == chg or flagged(b, "history") else "out" if out > chg else "chg"


# ── 전단지: 끝난 계약과 명의 변경, 쪽지 열 장
def flyer(b, head="h2", link=False, strip=True):
    out, chg, n, y = out_of(b), b["chg"], b["stores"], year()
    title = f'<a href="{brand_url(b)}">{e(b["name"])}</a>' if link else e(b["name"])
    name = f'<{head} class="flyer-name">{title} <span>{y}</span></{head}>'
    if n == 0:
        return f"""<div class="flyer" data-b="{e(b['slug'])}">
{name}
<p class="why blank">자료에 가맹점이 0으로 적혀 있습니다.<br>그래서 더 물어야 합니다.</p>
<p class="src">가맹점 {cnt(0)}. 새로 생긴 브랜드이거나 본사가 적지 않은 값일 수 있습니다. 명단부터 달라고 하세요. 공정거래위원회 {basis()} · {gr_link(b)}</p>
{tabs() if strip else ''}
</div>"""
    if flagged(b, "history"):
        line = "끝난 계약 값이 가맹점 수 변화와 맞지 않습니다. 원문을 확인하고 점주에게도 묻습니다."
    elif not out and not chg:
        line = "끝난 계약과 명의 변경이 모두 0으로 적혀 있습니다. 실제로도 그런지 점주에게 묻습니다."
    elif not out:
        line = "끝난 계약은 0으로 적혀 있고 명의 변경만 있습니다. 왜 바뀌었는지는 자료에 없습니다. 그래서 전화합니다."
    elif not chg:
        line = "명의 변경은 0으로 적혀 있고 끝난 계약만 있습니다. 왜 끝났는지는 자료에 없습니다. 그래서 전화합니다."
    elif chg > out:
        line = "끝난 계약보다 명의 변경이 많습니다. 왜 바뀌었는지는 자료에 없습니다. 그래서 전화합니다."
    elif out > chg:
        line = "명의 변경보다 끝난 계약이 많습니다. 왜 끝났는지는 자료에 없습니다. 그래서 전화합니다."
    else:
        line = "끝난 계약과 명의 변경이 같은 수입니다. 왜 끝나고 왜 바뀌었는지는 자료에 없습니다. 그래서 전화합니다."
    odd = flagged(b, "history")
    # 0으로 적혔거나 0.0곳이 되는 쪽은 줄여 적지 않는다
    per = [f"{k} {cell(f'{key}_per100', f'{v / n * 100:.1f}')}곳" for k, key, v in (("끝난 계약", "out", out), ("명의 변경", "chg", chg)) if n >= 10 and not odd and v / n * 100 >= 0.05]
    ten = f'<p class="ten">가맹점 100곳으로 줄이면 {", ".join(per)}꼴입니다.</p>' if per else ""
    hot_out, hot_chg = (' class="hot"' if bigger(b) == k else "" for k in ("out", "chg"))  # 노란 강조는 둘 중 큰 쪽에
    big = lambda key, v: f"<dd>{cell(key, f'{v:,}')}<b>곳</b></dd>" if v else f'<dd class="nil">{cell(key, "0으로 적힘")}</dd>'
    return f"""<div class="flyer" data-b="{e(b['slug'])}">
{name}
<dl class="two"><div{hot_out}><dt>끝난 계약<small>계약 종료와 해지{warn(b, 'history')}</small></dt>{big('out', out)}</div><div{hot_chg}><dt>명의 변경<small>가게 명의가 바뀐 곳(가족 이전·법인 전환 포함일 수 있음)</small></dt>{big('chg', chg)}</div></dl>
<p class="why">{line}</p>{ten}
<p class="src">가맹점 {cnt(n)} · 공정거래위원회 {basis()} · {gr_link(b)}</p>
{tabs() if strip else ''}
</div>"""


# ── 숫자 표
def figure_rows(b):
    """(항목, 값 HTML) 목록. 브랜드 페이지와 나란히 보기가 함께 쓴다."""
    c, y = b["cost"], year()
    rows = [("가맹점 수", f"<b>{cnt(b['stores'])}</b>")]
    if b["stores"]:
        rows += [(f"{y} 새로 연 곳", num(b, "new", "history")), ("계약 종료", num(b, "end", "history")), ("계약 해지", num(b, "cancel", "history")), ("명의 변경", f"<b>{num(b, 'chg')}</b>")]
    else:
        rows += [(k, "가맹점이 0으로 적혀 있어 쓰지 않음") for k in (f"{y} 새로 연 곳", "계약 종료", "계약 해지", "명의 변경")]
    rows += [("가맹점 평균매출(1년)", f"<b>{cell('sales', won(b['sales']))}</b>{warn(b, 'sales')}"),
             ("본사에 신고된 창업 비용", f"<b>{cell('cost', won(cost_total(b)))}</b>{warn(b, 'cost')}<span class=\"gap\" data-cost=\"{usable(b, 'cost') or 0}\"></span>")]
    if c:
        rows += [("- 가맹금", cell("join", won(c["join"]))), ("- 교육비", cell("edu", won(c["edu"]))), ("- 보증금", cell("deposit", won(c["deposit"]))), ("- 기타(인테리어·설비 등)", cell("etc", won(c["etc"])))]
    return rows


def figures_html(b):
    sec = load()["sector"][b["sector"]]
    mid = {"계약 해지": ("out", "종료·해지", pct), "명의 변경": ("chg", "", pct), "가맹점 평균매출(1년)": ("sales", "", won), "본사에 신고된 창업 비용": ("cost", "", won)}
    out = []
    for label, val in figure_rows(b):
        m = ""
        if label in mid:
            key, pre, fmt = mid[label]
            if sec.get(key) is not None:
                m = f'<span class="mid">{e(b["sector"].strip())} 가운데값 {pre} {fmt(sec[key])}</span>'
        cls = ' class="sub"' if label.startswith("- ") else ""
        out.append(f'<tr{cls}><th scope="row">{label.removeprefix("- ")}</th><td>{val}{m}</td></tr>')
    return f'<table class="facts" data-b="{e(b["slug"])}"><caption class="sr">{e(b["name"])} 정보공개서 숫자</caption>{"".join(out)}</table>'


def history_html(b):
    rows = [x for x in b["history"] if x["stores"] is not None]
    top = max([x["stores"] for x in rows] + [1])
    li = ""
    for x in rows:
        val = f"{x['stores']:,}곳" if x["stores"] else "0으로 적힘(비어 있을 수 있음)"
        bar = f'<span class="bar"><span style="width:{x["stores"] / top * 100:.0f}%"></span></span>' if x["stores"] else ""
        li += f'<li><span>{x["yr"]}년 자료</span>{bar}<b>{val}</b></li>'
    return f'<ul class="hist">{li}</ul>'


# 자료 파일의 메모를 화면의 문장으로 옮긴다. 숫자는 메모의 것을 그대로 쓴다
NOTE_SAY = [
    (r"2023년 자료의 가맹점이 0으로 적혔으나 2024년 신규 수보다 가맹점이 많음\. 0을 기재 없음으로 읽어야 함", "2023년 자료에는 가맹점이 0으로 적혀 있지만, 2024년 가맹점이 그해 새로 연 곳보다 많습니다. 그래서 2023년의 0은 비어 있는 값으로 보입니다."),
    (r"2025년 자료에 처음 나온 브랜드이고 가맹점 0곳\. 2024년 말 뒤에 연 가맹점과 직영점은 이 숫자에 없음", "2025년 자료에 처음 나온 브랜드이고 가맹점이 0으로 적혀 있습니다(비어 있을 수 있음). 2024년 말 뒤에 연 가맹점과 직영점은 이 숫자에 없습니다."),
    (r"부담금 합계가 업종 중앙값의 ([\d.]+)배", r"창업 비용 합계가 업종 가운데값의 \1배입니다."),
    (r"가맹점이 ([\d,]+)곳인데 평균매출이 0으로 적힘\(기재 없음으로 읽어야 함\)", r"가맹점이 \1곳인데 평균매출은 0으로 적혀 있습니다. 비어 있는 값으로 보입니다."),
    (r"2024년 자료의 가맹점이 0으로 적혔으나 2025년 신규·종료 수로 되짚으면 약 ([\d,]+)곳\. 0을 기재 없음으로 읽어야 함", r"2024년 자료에는 가맹점이 0으로 적혀 있지만, 2025년 자료의 신규·종료 수로 되짚으면 약 \1곳입니다. 그래서 0은 비어 있는 값으로 보입니다."),
    (r"이전 연도 자료와 법인명이 다름\(이름이 같은 유일한 브랜드라 이어 붙임\)", "이전 연도 자료와 법인 이름이 다릅니다. 이름이 같은 브랜드가 하나뿐이라 같은 브랜드로 이었습니다."),
    (r"평균매출이 업종 중앙값의 (\d+)%\. 영업 기간이 짧은 매장, 다른 가게 안에서 함께 파는 매장, 등록 오류를 확인해야 함", r"평균매출이 업종 가운데값의 \1%입니다. 영업 기간이 짧은 매장이나 다른 가게 안에서 함께 파는 매장이 들어 있는지, 잘못 적은 값인지 확인하세요."),
    (r"2025년 자료는 가맹점 0곳이지만 (.+)곳이 있었음", r"2025년 자료에는 가맹점이 0으로 적혀 있지만(비어 있을 수 있음), \1곳이 있었습니다."),
    (r"면적당 매출이 0으로 적힘\(기재 없음\)", "면적당 매출이 0으로 적혀 있습니다. 비어 있는 값으로 보입니다."),
    (r"평균매출이 2024년 자료의 ([\d.]+)배\. 단위를 잘못 적었을 수 있음", r"평균매출이 2024년 자료의 \1배입니다. 단위를 잘못 적었을 수 있습니다."),
    (r"가맹점 ([\d,]+)곳에 계약 종료·해지 ([\d,]+)건", r"가맹점 \1곳에 계약 종료·해지가 \2건 적혀 있습니다."),
    (r"부담금 합계가 (.+)으로 적힘\. 시설비 등이 빠졌거나 단위를 잘못 적었을 수 있음", r"창업 비용 합계가 \1으로 적혀 있습니다. 시설비 등이 빠졌거나 단위를 잘못 적었을 수 있습니다."),
    (r"평균매출이 업종 중앙값의 ([\d.]+)배\. 대형 매장 브랜드이거나 등록 오류일 수 있음", r"평균매출이 업종 가운데값의 \1배입니다. 매장이 큰 브랜드이거나 잘못 적은 값일 수 있습니다."),
    (r"같은 이름으로 다른 법인도 등록: (.+) ([\d,]+)곳", r"같은 이름으로 등록한 다른 법인도 있습니다: \1, 가맹점 \2곳입니다."),
    (r"2025년 신규·종료 수로 되짚은 전년 가맹점\(([\d,]+)곳\)이 2024년 자료\(([\d,]+)곳\)와 다름", r"2025년 자료의 신규·종료 수로 되짚은 전년 가맹점은 \1곳인데, 2024년 자료에는 \2곳으로 적혀 있습니다."),
    (r"가맹점 ([\d,]+)곳뿐이라 비율을 계산하지 않음", r"가맹점이 \1곳뿐이라 비율을 계산하지 않았습니다."),
    (r"이전 연도 자료에도 가맹점 0곳", "이전 연도 자료에도 가맹점이 0으로 적혀 있습니다(비어 있을 수 있음)."),
    (r"가맹점 ([\d,]+)곳 가운데 명의 변경 ([\d,]+)건", r"가맹점 \1곳 가운데 명의 변경이 \2건 적혀 있습니다."),
]


def note_text(t):
    for old, new in NOTE_SAY:
        if re.fullmatch(old, t):
            return re.sub(old, new, t)
    return t


def flag_notes(b):
    items = "".join(f"<li>{e(note_text(f['text']))}</li>" for f in b["flags"])
    return f'<div class="notes"><h3>이 숫자를 볼 때 알아 둘 것</h3><ul>{items}</ul></div>' if items else ""


def budget_input():
    return '<details class="budgetbox"><summary>내 준비 자금과 견주기</summary><label class="budgetline">준비 자금 <span><input type="number" class="budget" inputmode="numeric" min="0" step="100" placeholder="9000"> 만 원</span></label></details>'


# ── 목록 한 줄
def brand_li(b):
    key = " ".join(dict.fromkeys(norm(x) for x in [b["name"], b["ftc_name"], *(a["name"] for a in b["aliases"]), *NICK.get(b["name"], "").split()] if x))
    n = b["stores"]
    last = b["by_week"][-1]["startup"]
    use_out = n >= 10 and not flagged(b, "history")
    attrs = (f'data-key="{e(key)}" data-name="{e(b["name"])}" data-sector="{e(b["sector"].strip())}" data-last="{last}" data-stores="{n}" '
             f'data-chg="{(b["chg"] / n) if n >= 10 else -1:.4f}" data-out="{(out_of(b) / n) if use_out else -1:.4f}" data-cost="{usable(b, "cost") or 0}"')
    if n:
        mark = " <em>(원문 확인)</em>" if flagged(b, "history") else ""
        nums = f'<span>끝난 계약 {count_cell("out", out_of(b))}{mark}</span><span>명의 변경 {count_cell("chg", b["chg"])}</span>'
    else:
        nums = "<span>가맹점 수가 0으로 적힘(비어 있을 수 있음)</span>"
    weeks = ",".join(str(w["startup"]) for w in b["by_week"])  # 다시 왔을 때 지난 측정 주와 견주는 데 쓴다
    return f"""<li data-b="{e(b['slug'])}" {attrs} data-weeks="{weeks}"><a href="{brand_url(b)}"><b>{e(b['name'])}</b><small>{e(b['sector'].strip())}</small></a>
<span class="nums">{nums}{gr_link(b)}</span>
<label class="pickbox"><input type="checkbox" class="pick" value="{e(b['slug'])}" data-name="{e(b['name'])}"><span class="sr">{e(b['name'])} 나란히 보기에 </span>담기</label></li>"""


# ── 18편 대 1편. 첫 화면과 /found/가 함께 쓴다
def advice_html(head="h2"):
    F = facts()
    own = F["owner_advice"]
    row = own["list_rows"][0]
    same = any(r["model"] == row["model"] and r["week"] == row["week"] for r in own["ask_rows"])
    kinds = ["ask"] * (own["ask"] - same) + ["ask list"] * same + ["list"] * (not same)
    kinds += [""] * (own["answers"] - len(kinds))
    cells = "".join(f'<i class="{k}"></i>' if k else "<i></i>" for k in kinds)
    return f"""<{head}>AI 답 {cell('F.answers', own['answers'])}편 중 “점주에게 물어보라\u2060”\u2060는 {cell('F.ask', own['ask'])}편, 그 번호가 적힌 문서를 말한 답은 {cell('F.list', own['list'])}편</{head}>
<p class="strip" role="img" aria-label="답 {own['answers']}편 가운데 {own['ask']}편이 점주에게 물어보라고 했고, {own['list']}편이 인근 가맹점 현황 문서를 말했습니다.">{cells}</p>
<p class="strip-key"><span><i class="ask"></i>점주에게 물어보라</span><span><i class="list"></i>번호가 적힌 문서(인근 가맹점 현황)를 말함</span></p>"""


def advice_grid():
    """AI마다 주별로 점주에게 물어보라고 했는지. 한 칸이 답 한 편이다."""
    own, weeks = facts()["owner_advice"], load()["weeks"]
    say = {"": "답 없음", "none": "말하지 않음", "ask": "점주에게 물어보라", "list": "번호가 적힌 문서를 말함"}
    head = "".join(f'<th scope="col">{int(w[5:7])}/<wbr>{int(w[8:])}</th>' for w in weeks)
    rows = "".join(f'<tr><th scope="row">{e(r["model"])}</th>' + "".join(f'<td class="{k or "off"}"><span class="sr">{say[k]}</span></td>' for k in r["weeks"]) + "</tr>" for r in sorted(own["grid"], key=lambda r: -sum(k in ("ask", "list") for k in r["weeks"])))
    return f"""<table class="aigrid" aria-label="답 {own['answers']}편 가운데 {own['ask']}편이 점주에게 물어보라고 했고, {own['list']}편이 인근 가맹점 현황 문서를 말했습니다."><thead><tr><th scope="col">AI</th>{head}</tr></thead><tbody>{rows}</tbody></table>
<p class="strip-key"><span><i class="ask"></i>점주에게 물어보라</span><span><i class="list"></i>번호가 적힌 문서를 말함</span><span><i class="none"></i>말하지 않음</span><span><i class="off"></i>답 없음</span></p>"""


def now_ai(b):
    """전화하기 전에 먼저 보는 GenRank 결과: 이번 측정 주에 말한 AI 수, 언급 순위, 창업 답에 나온 편수."""
    d, F = load(), facts()
    rank = f'{cell("rank", b["rank"])}위' if b["rank"] else f'<i>{d["ranking"]["listed"]}위 안에 없음</i>'
    return f"""<dl class="now-ai" data-b="{e(b['slug'])}"><div><dt>이번 주 말한 AI</dt><dd>{cell('now_ai', len(b['latest_models']))}종<i> / {cell('F.now_ai', len(F['latest_models']))}종</i></dd></div><div><dt>AI 언급 순위</dt><dd>{rank}</dd></div><div><dt>창업 답에 나옴</dt><dd>{cell('startup', f"{b['startup']}편")}<i> / {cell('F.answers', F['startup_answers'])}편</i></dd></div></dl>"""


def advice_pair():
    own = facts()["owner_advice"]
    return f"""<div class="versus"><div><p class="claim-head">그 {cell('F.list', own['list'])}편의 문장</p>{quote_block(own['list_rows'][0] | {'q': STARTUP_Q})}</div>
<div><p class="claim-head">법에는 이렇게 있습니다</p><p>본사는 점포 예정지에서 가장 가까운 가맹점 10곳의 상호, 소재지, <mark>전화번호</mark>가 적힌 문서를 정보공개서와 함께 줘야 합니다.</p><p class="src"><a href="{LAW}">가맹사업법 제7조 제2항</a>을 쉬운 말로 옮김 · <a href="{url('list/')}">받는 법</a></p></div></div>"""


# ── AI가 AI 순위를 출처로 단 답. 첫 화면과 /found/가 함께 쓴다
def recent_weeks(g):
    """출처로 단 주의 수. 가장 최근 주까지 이어질 때만 '최근'이라고 적는다."""
    hit = [w["cited"] > 0 for w in g["by_week"]]
    n = sum(hit)
    return f"{'최근 ' if n and all(hit[-n:]) else ''}{cell('F.gr_weeks', n)}주"


def loop_limit():
    """이 사실의 한계. 첫 화면과 /found/가 같은 말을 쓴다."""
    g = facts()["genrank_cited"]
    return f"AI {cell('F.gr_models', sum(m['cited'] > 0 for m in g['by_model']))}종류, 외식 한 분야, {recent_weeks(g)}의 일이고 추천이 바뀌었는지는 알 수 없습니다."


def loop_line():
    g = facts()["genrank_cited"]
    who = ", ".join(m["model"] for m in g["by_model"] if m["cited"])
    return f"""AI 답 {cell('F.gr_answers', g['answers'])}편 중 {cell('F.gr_cited', g['cited'])}편은 AI 답을 모아 만든 순위(GenRank.com)를 출처로 달았습니다. 모두 {e(who)}의 답입니다."""


def never_asked():
    """점주에게 물어보라는 말을 한 번도 하지 않은 AI."""
    return [m["model"] for m in facts()["owner_advice"]["by_model"] if not m["ask"]]


def showcase_brand():
    """첫 화면과 찾은 것에서 보기로 드는 브랜드: AI가 폐점률이 낮다고 소개했고 명의 변경이 가장 많은 곳."""
    by = {b["slug"]: b for b in load()["brands"]}
    return max((by[c["slug"]] for c in facts()["low_close_claims"]), key=lambda b: b["chg"])


def build_index():
    d, F = load(), facts()
    brands = sorted(d["brands"], key=lambda b: (not b["by_week"][-1]["startup"], b["name"].lower()))
    star = showcase_brand()
    sectors = sorted({b["sector"] for b in brands})
    last_n = sum(b["by_week"][-1]["startup"] > 0 for b in brands)
    t = F["turnover"]
    quick = "".join(f'<a href="{brand_url(b)}">{e(b["name"])}</a>' for n in QUICK for b in brands if b["name"] == n)
    missing = [[u["name"], u["mentions"], u["reason"], sorted({norm(x) for x in [u["name"], *(a["name"] for a in u["aliases"])]} - {""})] for u in d["unmatched"]]
    body = f"""
<div class="wrap home-top">
<section class="hero">
<h1 id="home-title">계약 전에, 이미 하는<br>점주 열 명에게 전화하세요.</h1>
<div id="resume" hidden></div>
<form class="finder" id="finder" role="search" onsubmit="return false">
<label for="f-name">어느 브랜드 점주에게 걸까요?</label>
<input type="search" id="f-name" placeholder="브랜드 이름" autocomplete="off" enterkeyhint="search" aria-describedby="ask-first">
<p id="ask-first" role="status"></p>
</form>
<div id="found-slot"></div>
<p class="quick"><span class="sr">바로 가기</span>{quick}</p>
<div id="hero-ai" data-b="{e(star['slug'])}" data-first="{e(star['slug'])}" data-dir="{url('assets/b/')}"><p class="claim-head"><a href="{brand_url(star)}">{e(star['name'])}</a>, AI가 한 말 <span class="ratio">AI 1 : 점주 0</span></p>
{ai_said(low_close(star)[0], gr_entity(star))}</div>
<div id="hero-tabs"><a class="tabs-link" href="{call_url(star)}&amp;practice=1" aria-label="{e(star['name'])} 질문으로 연습 통화 해 보기">{tabs()}</a></div>
<p class="ten-ask" id="ten-ask"><a class="btn big neon" id="ask-ten" href="{url('list/')}#request" data-text="{e(request_text({'name': '{b}'}))}">번호 열 개 달라는 문자 보기</a></p>
<div id="hero-book"><p class="claim-head">그 말 아래에 점주 답이 한 칸씩 쌓입니다</p>
{blank_book(1, ai=False)}
<p class="src">한 칸이 점주 한 명입니다. 통화하면 채워집니다.</p></div>
<p class="src" id="hero-say">쪽지 한 장이 전화 한 통입니다. 번호는 본사가 줘야 합니다(가맹사업법 제7조). <a href="{url('list/')}">받는 법</a> · <a href="{call_url(star)}&amp;practice=1">연습 통화</a><br>통화를 적어 두면 다음에 열 때 남은 통화와 계약할 수 있는 날이 맨 위에 나옵니다.</p>
</section>
<section class="fact18">
{advice_html()}
<p>한 편도 그렇게 말하지 않은 AI가 {cell('F.never', len(never_asked()))}종입니다: {e(", ".join(never_asked()))}.</p>
{advice_pair()}
<p class="src">“{e(question(STARTUP_Q)['text'])}” 답 {cell('F.answers', F['startup_answers'])}편, 측정 주 {weeks_label()}, <a href="{gr_q(STARTUP_Q)}">GenRank에서 이 질문의 답 보기</a> · <a href="{url('found/')}">AI마다 주별로 보기</a></p>
<div class="loop"><h2>AI가 댄 출처를 보니, AI 순위가 있었습니다</h2>
<p>{loop_line()} {loop_limit()}</p>
<p><b>순위는 AI가 압니다. 가게 사정은 점주가 압니다.</b> <a href="{url('found/')}">주마다 몇 편이었나</a></p></div>
</section>
</div>

<section class="wrap showcase" data-b="{e(star['slug'])}">
<h2>{e(josa(star['name'], '으로/로'))} 보면</h2>
<div class="split"><div><p class="claim-head">AI는 이렇게 말했습니다</p>
{quote_block(low_close(star)[0] | {'q': STARTUP_Q}, True)}
<p>신고 자료는 끝난 계약과 명의 변경을 따로 적습니다. 까닭은 적혀 있지 않아서, 점주에게 묻습니다.</p>
<p class="actions"><a class="btn" href="{brand_url(star)}">{e(star['name'])} 점주 열 명에게 전화하기</a></p></div>
<div>{flyer(star, 'h3', link=True, strip=False)}
<p class="src total">AI 답에 나온 브랜드 {cell('F.brands', t['brands'])}개를 더하면 {year()} 끝난 계약 {cell('F.out', f"{t['end'] + t['cancel']:,}")}곳, 명의 변경 {cell('F.chg', f"{t['chg']:,}")}곳입니다. AI 답에 나온 곳이 더 많이 바뀐다는 뜻이 아닙니다. <a href="{url('found/')}">자세히</a></p></div></div>
</section>

<section class="wrap" id="brand-section">
<h2>브랜드 {cell('F.all', len(brands))}개</h2>
<div class="filters"><label class="sorter">업종<select id="f-sector"><option value="">모든 업종</option>{''.join(f'<option>{e(s.strip())}</option>' for s in sectors)}</select></label>
<label class="sorter">차례<select id="f-sort"><option value="last">이번 주 AI 답에 나온 것부터</option><option value="name">가나다</option><option value="chg">명의 변경 비율 높은 것부터</option><option value="out">끝난 계약 비율 높은 것부터</option><option value="cost">창업 비용 적은 것부터</option><option value="stores">가맹점 많은 것부터</option></select></label></div>
<p class="hint" id="f-status" role="status">가장 최근 측정 주({d['latest_week']})의 창업 질문 답에 나온 {cell('F.last', last_n)}개부터, 가나다순입니다. 세 개까지 담아 나란히 볼 수 있습니다.</p>
<ul class="brands" id="brand-list" data-weeks="{','.join(d['weeks'])}">{''.join(brand_li(b) for b in brands)}</ul>
<div class="empty" id="f-empty" hidden><div id="f-hint"></div><p id="f-none"><b>이 목록에 없습니다.</b> AI 답에 나왔어도 공정위 자료와 이름이 맞지 않으면 빠집니다. 없는 브랜드도 <a href="{url('list/')}">명단 받는 법</a>은 같습니다.</p><button type="button" id="f-clear">검색 지우기</button></div>
<p><button type="button" class="ghost" id="f-more">더 보기</button></p>
<noscript><style>#brand-list li{{display:grid!important}}#f-more{{display:none}}</style></noscript>
<script type="application/json" id="missing">{json.dumps(missing, ensure_ascii=False, separators=(",", ":")).replace("<", chr(92) + "u003c")}</script>
<p class="src">숫자는 공정거래위원회 {basis()}에 적힌 {year()} 건수. 브랜드 이름은 <a href="{gr_c()}">GenRank.com 외식 프랜차이즈</a> 답에 나온 것, 측정 주 {weeks_label()}.</p>
</section>

<section class="wrap">
<h2>14일을 이렇게 씁니다</h2>
<ol class="steps">
<li><b>상담 전날</b> 본사에 문자를 보내 가까운 점주 열 명의 번호를 달라고 합니다.</li>
<li><b>번호 받은 날</b> 받은 날짜를 적으면 계약할 수 있는 가장 이른 날이 나옵니다. 달력 파일로 담을 수 있습니다.</li>
<li><b>그 뒤 14일</b> 하루 한 통씩 겁니다. 질문이 하나씩 나오고, 답 단추를 누르면 쪽지가 뜯겨 장부에 붙습니다.</li>
<li><b>열 통 뒤</b> AI가 한 말마다 점주 열 명의 답이 모입니다. 거기서 본사에 되물을 말 세 가지를 뽑습니다.</li>
</ol>
</section>

<div class="wrap pair">
<section id="sectors"><h2>업종별</h2><ul class="linklist">{''.join(f'<li><a href="{sector_url(s)}">{e(s.strip())}</a> <i>{cell(f"S.{sector_slug(s)}.count", sum(b["sector"] == s for b in brands))}개</i></li>' for s in sectors)}</ul><p class="src"><a href="{gr_c()}">GenRank에서 외식 프랜차이즈 보기</a></p></section>
<section id="asked"><h2>AI에게 물은 말</h2><ul class="linklist one">{''.join(f'<li><a href="{url("q/" + q["slug"] + "/")}">“{e(q["text"])}”</a> <i>답 {cell(f"Q.{q['slug']}.answers", q["answers"])}편</i> <a class="gr" href="{gr_q(q["slug"])}">GenRank에서 보기</a></li>' for q in d['questions'])}</ul></section>
</div>
"""
    page("", f"{NAME} | 본사가 줘야 하는 점주 번호 열 개, 받아서 걸고 장부로 모으기",
         f"AI가 이 브랜드를 두고 한 말(GenRank) 한 줄마다, 점주 열 명의 답을 옆에 놓는 장부입니다. 본사가 줘야 하는 번호 열 개를 받아 열 통을 겁니다. 외식 브랜드 {len(brands)}개의 통화 화면과 장부가 있습니다.", body, cls="home")


# ── 날짜 칸(브랜드 페이지와 결과 화면이 함께 쓴다)
def dates_html():
    return f"""<div class="dates" id="dates">
<div class="date-in"><div><label>정보공개서 받은 날<input type="date" data-doc="info"></label>
<label class="check"><input type="checkbox" data-doc="lawyer"> 정보공개서를 변호사나 가맹거래사에게 자문받음</label></div>
<div><label>가까운 가맹점 명단 받은 날<input type="date" data-doc="list"></label></div>
<div><label>가맹계약서 받은 날<input type="date" data-doc="contract"></label>
<label class="check"><input type="checkbox" data-doc="clawyer"> 가맹계약서를 변호사나 가맹거래사에게 자문받음</label></div></div>
<div class="date-out" role="status"></div>
<p class="src">문서마다 받은 날의 다음 날부터 14일(그 문서를 자문받았으면 7일)을 세고, 가장 늦게 끝나는 날의 다음 날을 적습니다. 정보공개서와 명단은 가맹사업법 제7조 제3항, 가맹계약서는 제11조 제1항에 따른 기간입니다. 마지막 날이 주말·공휴일이면 하루 이틀 늦어질 수 있습니다. 점포 예정지가 아직 없으면 명단은 예정지가 정해지는 즉시 받습니다. <a href="{LAW}">법 조문 보기</a> · 법률 자문이 아닙니다.</p>
</div>"""


def qsheet_html(b):
    items = "".join(f'<li><label class="check"><input type="checkbox" checked data-i="{i}"><span class="q-ask">{e(ask)}</span></label><span class="q-why">근거: {e(why)}</span><span class="write" aria-hidden="true"></span></li>' for i, (why, ask) in enumerate(questions_for(b)))
    return f'<ol class="qsheet" data-brand="{e(b["name"])}" data-slug="{e(b["slug"])}" data-basis="{e(basis())}">{items}</ol>'


def call_form_html(b, qs):
    """종이에 적는 통화 기록지. 인쇄할 때만 보인다."""
    head = "".join(f'<th scope="col">{i + 1}</th>' for i in range(10))
    rows = "".join(f'<tr><th scope="row">{i + 1}. {e(q["ask"])}<small>{" / ".join(e(o["t"]) for o in q["opts"])}</small></th>{"<td></td>" * 10}</tr>' for i, q in enumerate(qs))
    return f"""<section class="print-form" aria-hidden="true"><h2>{e(b['name'])} 점주 열 통 기록지</h2>
<p>첫마디: “안녕하세요. {e(b['name'])} 가맹을 알아보는 사람입니다. 본사가 준 가까운 가맹점 명단을 보고 전화드렸어요. 3분만 여쭤봐도 될까요?”</p>
<table><thead><tr><th scope="col">점주</th>{head}</tr></thead><tbody>{rows}</tbody></table>
<p>본사에 되물을 것</p><p class="write"></p><p class="write"></p><p class="write"></p>
<p>숫자: 공정거래위원회 {basis()} · AI 답: GenRank.com</p></section>"""


def build_brand(b):
    d, F = load(), facts()
    N = F["startup_answers"]
    lead = lead_said(b)
    said = [x | {"q": STARTUP_Q} for x in low_close(b)] + b["said"]
    said = [x for i, x in enumerate(said) if x["text"] not in [lead["text"] if lead else ""] + [y["text"] for y in said[:i]]]
    nothing = f"AI 답 {b['mentions']}편에 이름이 나왔지만 옮길 만한 설명은 없었습니다."
    lead_quote = quote_block(lead, True) if lead else f'<p class="none">{nothing} <a href="{gr_entity(b)}">GenRank에서 보기</a></p>'
    named = f'창업을 물은 답 {N}편 중 <b>{b["startup"]}편</b>에 이름이 나왔습니다.' if b["startup"] else f'창업을 물은 답에는 없고, 다른 질문의 답 <b>{b["mentions"]}편</b>에 나왔습니다.'
    asked = "".join(f'<li><a href="{url("q/" + s + "/")}">“{e(question(s)["text"])}”</a> 답 {question(s)["answers"]}편 중 <b>{c}편</b> · <a class="gr" href="{gr_q(s)}">GenRank에서 보기</a></li>' for s, c in sorted(b["q"].items(), key=lambda x: (x[0] != STARTUP_Q, -x[1])))
    last = b["by_week"][-1]
    wk = next(w for w in F["weeks"] if w["week"] == last["week"])
    lately = f'가장 최근 측정 주({last["week"]})에는 창업 질문 답 {wk["answers"]}편 중 {last["startup"]}편에 이름이 나왔습니다.' if b["startup"] else f'창업 질문 답 {N}편에는 나오지 않았고, 다른 질문의 답에 나왔습니다.'
    qs = owner_questions(b)
    ask_li = "".join(f'<li><b>{e(q["ask"])}</b><span>{e(q["why"])}</span>{ai_said(q["ai"], q["ai"]["gr"]) if "ai" in q else ""}</li>' for q in qs)
    practice = call_url(b) + "&amp;practice=1"
    top_q = STARTUP_Q if b["startup"] else max(b["q"], key=b["q"].get)
    body = f"""
<div class="wrap brandpage" data-slug="{e(b['slug'])}" data-name="{e(b['name'])}">
<p class="crumb"><a href="{url()}">브랜드 찾기</a> / <a href="{sector_url(b['sector'])}">{e(b['sector'].strip())}</a></p>
<header class="brand-head"><h1>{e(b['name'])}</h1>
<p class="sub-head">점주 열 명에게 전화하기</p>
<p class="grline"><a href="{gr_entity(b)}">GenRank에서 {e(b['name'])} 보기</a><a href="{gr_q(top_q)}">{'창업 질문' if top_q == STARTUP_Q else '물은 말'}</a><a href="{gr_c()}">외식 순위</a></p>
{now_ai(b)}</header>
<div id="case-line" class="case-line" hidden></div>

<div class="split top-split">
<section class="ai"><h2>AI가 이 브랜드를 두고 한 말</h2>
{lead_quote}
</section>
<section class="num"><h2 class="sr">본사가 신고한 숫자</h2>
{flyer(b, 'h3')}
</section>
<div class="first-ask"><p class="claim-head">점주에게 맨 먼저 물을 말</p>
<p class="say">{e(qs[0]['ask'])}</p>
<p class="actions"><a class="btn wide-btn" href="{call_url(b)}">번호 열 개 받고 전화 시작하기</a></p></div>
<div class="under">
<p>공정위 등록 이름 {e(b['ftc_name'])}, 가맹본부 {e(b['corp'])}</p>
<p class="named">{named} 편수와 순위는 품질이나 판매 순위가 아닙니다. 측정 주 {d["latest_week"]}.</p>
<details><summary>AI 답 더 보기</summary>
<ul class="counts">{asked}</ul>
<p class="src">{lately} 이름이 나온 편수이며 품질이나 매출 순위가 아닙니다. 이 브랜드가 나온 측정 주 {b['first_week']} ~ {b['last_week']}. <a href="{gr_entity(b)}">GenRank.com의 {e(b['name'])} 페이지</a></p>
{"".join(quote_block(x) for x in said)}</details>
</div>
</div>

<section class="ask" id="ask">
<h2>점주에게 물을 말 {len(qs)}가지</h2>
<p>{e(b['name'])}의 숫자를 보고 고른 질문입니다. 통화 화면에서는 하나씩 크게 나오고, 답은 단추로 고릅니다.</p>
<ol class="asks">{ask_li}</ol>
<p class="actions"><a class="btn" href="{call_url(b)}">점주에게 전화 시작하기</a><a class="btn ghost" href="{practice}">이 질문으로 연습 통화</a><button type="button" class="ghost" data-print="call">종이 기록지 인쇄</button></p>
</section>

<section id="request" class="board">
<h2>번호 열 개부터 달라고 하세요</h2>
<div class="cols ask-list"><div><p>본사는 정보공개서와 함께 점포 예정지에서 가장 가까운 가맹점 10곳의 상호, 소재지, 전화번호를 적은 문서를 줘야 합니다. 그 시·도에 10곳이 안 되면 있는 곳을 모두 적어 줍니다. <a href="{url('list/')}">자세히</a></p>
<p>문자는 보내기 전에 고쳐 써도 됩니다.</p></div>
<div><label class="msg">본사에 보낼 문자<textarea id="request-text" rows="13">{e(request_text(b))}</textarea></label></div>
<p class="actions"><button type="button" class="copy-request">문자 복사</button><a class="btn ghost sms" href="sms:">문자 앱 열기</a><span class="copied" role="status"></span></p></div>
</section>

<section id="days" class="board">
<h2>계약할 수 있는 가장 이른 날</h2>
{dates_html()}
</section>

<section id="numbers" class="board">
<h2>정보공개서에 적힌 숫자</h2>
<div class="cols"><div>{figures_html(b)}</div>
<div><h3>가맹점 수</h3>
{history_html(b)}
{budget_input()}
{flag_notes(b)}
<p class="src">공정거래위원회 {basis()}. 비율은 연말 가맹점 수로 나눈 값이고 10곳 이상일 때만 적습니다. 가운데값은 같은 업종 브랜드를 값 순서로 세웠을 때 한가운데 있는 값입니다. 창업 비용에는 점포 보증금과 권리금이 들어 있지 않습니다. 원문은 <a href="{FTC_VIEW}">공정위 가맹사업거래 사이트</a>에서 볼 수 있습니다.</p>
<p><label class="check pickline"><input type="checkbox" class="pick" value="{e(b['slug'])}" data-name="{e(b['name'])}"> 나란히 보기에 담기</label></p></div></div>
</section>

<section class="sheet" id="hq">
<details><summary><h2>본사 상담 때 물을 말</h2></summary>
<p>전화보다 상담이 먼저 잡혔다면 이것부터 물으세요. 필요 없는 것은 표시를 지우면 복사와 인쇄에서 빠지고, 이 기기에 저장됩니다.</p>
{qsheet_html(b)}
<p class="sheet-src">숫자: 공정거래위원회 {basis()} · AI 답: GenRank.com, 측정 주 {weeks_label()}</p>
<p class="actions"><button type="button" class="copy-sheet">물을 말 복사</button><button type="button" class="ghost" data-print="hq">인쇄</button><span class="copied" role="status"></span></p>
</details></section>
{call_form_html(b, qs)}
</div>
<div class="callbar"><a class="btn" href="{call_url(b)}">점주에게 전화 시작하기</a></div>
"""
    title = f"{b['name']} 점주 열 명에게 전화하기 | {NAME}"
    desc = f"AI가 {josa(b['name'], '을를')} 두고 한 말(GenRank)마다 점주 열 명의 답을 옆에 놓는 장부. "
    if b["stores"]:
        ended = "" if flagged(b, "history") else f", {year()} 끝난 계약 {told(out_of(b))}"
        desc += f"{basis()} 가맹점 {b['stores']:,}곳{ended}, 명의 변경 {told(b['chg'])}"
    else:
        desc += f"{basis()}에 가맹점 수가 0으로 적혀 있어(비어 있을 수 있음) 더 물어야 합니다"
    desc += f". AI 창업 추천 답 {N}편 중 {b['startup']}편에 나옴." if b["startup"] else "."
    page(f"brand/{b['slug']}/", title, desc, body, og=f"og/brand/{b['slug']}.png", cls="has-callbar")


def table(rows, count_head=None, q=""):
    """브랜드 여러 개를 담는 표. rows: [(브랜드, 편수, 분모)]. 길면 처음 20개만 펼친다."""
    head = f'<th scope="col">{count_head}</th>' if count_head else ""
    body = ""
    for i, (b, c, total) in enumerate(rows):
        told = f'<td data-label="{count_head}" class="told"><b>{cell("q:" + q, c)}편</b><i>/{cell(f"Q.{q}.answers", total)}편</i></td>' if count_head else ""
        if b["stores"]:
            hot = {k: " hot" if bigger(b) == k else "" for k in ("out", "chg")}
            nums = f'<td data-label="가맹점" class="quiet">{cnt(b["stores"])}</td><td data-label="끝난 계약" class="main{hot["out"]}">{num(b, "out", "history")}</td><td data-label="명의 변경" class="main{hot["chg"]}">{num(b, "chg")}</td>'
        else:
            nums = f'<td data-label="가맹점" class="blank3" colspan="3">{cnt(0)}</td>'
        more = ' class="more"' if i >= FOLD else ""
        body += f"""<tr data-b="{e(b['slug'])}"{more}><th scope="row"><a href="{brand_url(b)}">{e(b['name'])}</a> {gr_link(b)}</th>{told}{nums}<td data-label="평균매출(1년)" class="wide quiet">{cell('sales', won(b['sales']))}{warn(b, 'sales')}</td></tr>"""
    fold = f'<p><button type="button" class="ghost more-rows">나머지 {len(rows) - FOLD}개 더 보기</button></p><noscript><style>.ledger .more{{display:table-row!important}}.more-rows{{display:none}}</style></noscript>' if len(rows) > FOLD else ""
    return f'<table class="ledger"><thead><tr><th scope="col">브랜드</th>{head}<th scope="col">가맹점</th><th scope="col">끝난 계약</th><th scope="col">명의 변경</th><th scope="col">평균매출(1년)</th></tr></thead><tbody>{body}</tbody></table>{fold}'


def build_sector(name):
    d = load()
    s, label = d["sector"][name], name.strip()
    rows = sorted([b for b in d["brands"] if b["sector"] == name], key=lambda b: b["name"].lower())
    big = [b for b in rows if b["stores"] >= 10 and not flagged(b, "history")]
    more = sum(b["chg"] > out_of(b) for b in big)
    c = lambda key, v: cell(f"S.{sector_slug(name)}.{key}", v)
    pick = max((b for b in rows if lead_said(b)), key=lambda b: (b["startup"], b["mentions"]), default=None)
    said = f'<h2>AI가 이 업종에서 한 말</h2>{quote_block(lead_said(pick))}' if pick else ""
    line = (f"가맹점이 10곳 이상인 {c('big', len(big))}개 가운데 {c('more', more)}개는 {year()} 끝난 계약보다 명의 변경이 많습니다. " if len(big) > 1 else "")
    body = f"""<div class="wrap">
<p class="crumb"><a href="{url()}">브랜드 찾기</a> / 업종별</p>
<header class="brand-head"><h1>{e(label)} 점주에게 전화하기 전에</h1>
<p class="sub-head">{e(label)} 프랜차이즈, 끝난 계약과 명의 변경</p>
<p class="grline"><a href="{gr_c()}">GenRank에서 외식 프랜차이즈 보기</a></p>
<p>AI 답에 나온 {e(label)} 브랜드 {c('count', len(rows))}개입니다. {line}같은 업종 전체(가맹점 10곳 이상 {c('brands10', f"{s['brands10']:,}")}개)의 가운데값은 끝난 계약 {c('out', pct(s['out']))}, 명의 변경 {c('chg', pct(s['chg']))}입니다.</p></header>
<section>{table([(b, 0, 0) for b in rows])}
<p class="src">가나다순. 공정거래위원회 {basis()}. 가운데값은 값 순서로 세웠을 때 한가운데 있는 값입니다. 명의 변경에는 가족 이전이나 법인 전환이 들어 있을 수 있습니다. 브랜드가 클수록 명의 변경 비율이 높은 편이라 크기가 다른 브랜드끼리 바로 견주기는 어렵습니다.</p></section>
<section>{said}<p class="src">측정 주 {weeks_label()}. <a href="{gr_c()}">GenRank.com 외식 프랜차이즈</a></p></section>
<p class="actions"><a class="btn" href="{url()}#finder">다른 브랜드 찾기</a><a class="btn ghost" href="{url('list/')}">번호 열 개 받는 법</a></p>
</div>"""
    slug = sector_slug(name)
    page(f"sector/{slug}/", f"{label} 프랜차이즈 {len(rows)}개의 끝난 계약과 명의 변경 | {NAME}", f"AI 답에 나온 {label} 프랜차이즈 {len(rows)}개의 계약 종료·해지, 명의 변경, 평균매출. {basis()}. 브랜드마다 점주 열 명에게 전화하는 화면과 장부가 있습니다.", body, og=f"og/sector/{slug}.png")


def build_question(q):
    d = load()
    rows = sorted([b for b in d["brands"] if q["slug"] in b["q"]], key=lambda b: b["name"].lower())
    best = next((x for b in sorted(rows, key=lambda b: -b["q"][q["slug"]]) if (x := lead_said(b, q["slug"]))), None)
    startup = q["slug"] == STARTUP_Q
    lead = "창업을 물었을 때 AI가 꺼낸 브랜드입니다." if startup else "손님으로 물은 말입니다. 여기 나온 브랜드도 가맹을 받는 곳이면 점주에게 전화해 볼 수 있습니다."
    c = lambda key, v: cell(f"Q.{q['slug']}.{key}", v)
    body = f"""<div class="wrap">
<p class="crumb"><a href="{url()}">브랜드 찾기</a> / AI에게 물은 말</p>
<header class="brand-head"><h1>“{e(q['text'])}”</h1>
<p class="grline"><a href="{gr_q(q['slug'])}">GenRank에서 이 질문의 답 보기</a><a href="{gr_c()}">외식 프랜차이즈 순위</a></p>
<p>{lead} 답 {c('answers', q['answers'])}편에 브랜드 {c('brands', q['brands'])}개가 나왔고, 그중 공정위 자료와 이름이 맞는 {c('matched', len(rows))}개를 적었습니다({ai_counts_label()}).</p></header>
<section>{f'<h2>답에 나온 말</h2>{quote_block(best)}' if best else ''}</section>
<section><h2>답에 나온 브랜드의 {year()}</h2>{table([(b, b['q'][q['slug']], q['answers']) for b in rows], '나온 답', q['slug'])}
<p class="src">가나다순. 나온 답의 수는 품질이나 매출 순위가 아닙니다. 측정 주 {weeks_label()}. 원문과 주별 결과는 <a href="{gr_q(q['slug'])}">GenRank.com의 이 질문 페이지</a>. 숫자는 공정거래위원회 {basis()}. 명의 변경에는 가족 이전이나 법인 전환이 들어 있을 수 있습니다.</p></section>
</div>"""
    page(f"q/{q['slug']}/", f"“{q['text']}”에 AI가 꺼낸 브랜드 | {NAME}", f"“{q['text']}” AI 답 {q['answers']}편에 나온 프랜차이즈 {len(rows)}개의 가맹점 수, 끝난 계약, 명의 변경.", body, og=f"og/q/{q['slug']}.png")


def write_json(path, obj):
    p = OUT / "assets" / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


NOTE_SRC = f'AI가 한 말의 출처: <a href="{gr_q(STARTUP_Q)}">GenRank.com</a>. 점주 열 명의 답은 그 브랜드 전체를 대신하지 않습니다. 본사에 무엇을 더 물을지 정하는 데 쓰세요.'


# ── 안내 문구. 첫 HTML에 <template>로 두고 스크립트가 복사해 쓴다. /about/의 표도 같은 글을 쓴다
KEPT = "적어 둔 번호와 답은 이 기기에 그대로 있습니다."
SAY = {
    "loading": "자료를 불러오는 중입니다.",
    "slow": f"<b>평소보다 오래 걸립니다.</b> 연결이 느린 것 같습니다. {KEPT}",
    "fail": f"<b>자료를 불러오지 못했습니다.</b> 인터넷 연결을 확인해 주세요. {KEPT}",
    "gone": "<b>이 브랜드의 통화 화면이 없습니다.</b> 주소가 잘못 적혔을 수 있습니다.",
    "noscript": "<b>스크립트가 꺼져 있습니다.</b> 단추와 저장은 움직이지 않지만, 브랜드 페이지의 질문과 숫자는 그대로 읽고 종이 기록지로 인쇄할 수 있습니다.",
}


def messages():
    find = f'<a class="btn ghost" href="{url()}#finder">브랜드 찾기</a>'
    return f"""<template id="msg-loading"><p class="loading" role="status">{SAY['loading']}</p></template>
<template id="msg-slow"><p class="loading" role="status">{SAY['slow']}</p></template>
<template id="msg-fail"><div class="empty" role="alert"><p>{SAY['fail']}</p><p class="actions"><button type="button" class="retry">다시 불러오기</button>{find}</p></div></template>
<template id="msg-gone"><div class="empty" role="alert"><p>{SAY['gone']}</p><p class="actions">{find}</p></div></template>"""


def blank_book(rows=5, ai=True):
    """통화 전의 장부. AI가 한 말은 채워져 있고 점주 칸은 비어 있다. 보기로 드는 브랜드의 늘 묻는 다섯 가지."""
    b = showcase_brand()
    qs = [q for q in owner_questions(b) if q["id"] in ("own", "sales", "cost", "supply", "again")][:rows]
    line = lambda q: "" if not ai else ai_said(q["ai"], q["ai"]["gr"]) if "ai" in q else f'<p class="beside">{e(q["ai_note"])}</p>'
    return '<ol class="book blank">' + "".join(f'<li>{line(q)}<h3>{e(q["short"])}</h3><ol class="cells" aria-hidden="true">{"<li></li>" * 10}</ol></li>' for q in qs) + "</ol>"


def build_call():
    for b in load()["brands"]:
        write_json(f"b/{b['slug']}.json", case_data(b))
    F = facts()
    body = f"""<div class="wrap callpage" id="call" data-dir="{url('assets/b/')}">
<h1 class="call-title">점주에게 전화하기</h1>
<div id="call-app">{tabs()}
<noscript><p class="practice">{SAY['noscript']}</p></noscript>
<div class="card-q"><p class="step">첫마디</p><h2>“안녕하세요. 가맹을 알아보는 사람입니다. 본사가 준 가까운 가맹점 명단을 보고 전화드렸어요. 3분만 여쭤봐도 될까요?”</h2></div>
<p>브랜드를 고르면 그 브랜드의 숫자로 만든 질문이 하나씩 나옵니다. <a href="{url()}#finder">브랜드 찾기</a> · <a href="{url('list/')}">번호 열 개 받는 법</a></p></div>
{messages()}
<section class="etiquette"><h2>전화하기 전에</h2><ul><li>점심과 저녁 장사 시간을 피하세요. 오후 2시에서 5시 사이가 낫습니다.</li><li>누구인지, 번호를 어디서 받았는지 먼저 말하세요.</li><li>답하기 싫어하면 고맙다고 하고 끊으세요.</li><li>가까운 가게라면 찾아가 물어도 됩니다. 답은 같은 자리에 적습니다.</li><li>본사가 준 명단은 가맹 상담에만 쓰고, 끝나면 이 기기에서 지우세요.</li></ul>
<p class="src">브랜드와 AI가 한 말은 <a href="{gr_q(STARTUP_Q)}">GenRank.com 답</a> {cell('F.answers', F['startup_answers'])}편에서 가져왔습니다.</p></section>
<p class="print-only">통화 화면은 점주 이름과 번호가 있어 인쇄하지 않습니다. 종이 기록지는 브랜드 페이지에서 인쇄하세요.</p>
</div>"""
    page("call/", f"통화 화면 | {NAME}", "점주 열 명의 상호와 번호를 적고, 질문을 하나씩 보며 답을 단추로 적습니다. 번호와 답은 이 기기에만 저장됩니다.", body, og="og/call.png", cls="calling", scripts=("app.js", "paste.js", "call.js"))


def build_note():
    body = f"""<div class="wrap notepage" id="note" data-dir="{url('assets/b/')}">
<h1>내 장부</h1>
<div id="note-app"><p>질문마다 맨 위에 AI가 한 말이 있고, 통화를 마칠 때마다 그 아래에 점주 답이 한 칸씩 붙습니다.</p>
<noscript><p class="practice">{SAY['noscript']}</p></noscript>
<div class="bookwrap" data-b="{e(showcase_brand()['slug'])}"><p class="claim-head">보기: <a href="{brand_url(showcase_brand())}">{e(showcase_brand()['name'])}</a> 장부. AI가 한 말은 통화 전에도 채워져 있습니다 {gr_link(showcase_brand())}</p>
{blank_book()}</div></div>
{messages()}
<section id="note-days" class="board" hidden><h2>계약할 수 있는 가장 이른 날</h2>{dates_html()}</section>
<div id="note-more"></div>
<p class="src">{NOTE_SRC}</p>
</div>"""
    page("note/", f"열 통 장부 | {NAME}", "질문마다 맨 위에 AI가 한 말(GenRank), 그 아래에 점주 열 명의 답과 본사가 신고한 숫자가 있는 장부입니다. 본사에 되물을 말 세 가지를 복사하거나 인쇄합니다.", body, og="og/note.png", scripts=("app.js", "paste.js", "call.js"))


def build_compare():
    lite = {}
    N = facts()["startup_answers"]
    for b in load()["brands"]:
        s = lead_said(b)  # 닫는 따옴표가 혼자 다음 줄로 떨어지지 않게 낱말 붙임표(U+2060)를 둔다
        told = f'<span class="cl">“{e(s["text"])}\u2060”</span><i>{e(s["model"])}, {s["week"]} 주</i><a href="{gr_q(s["q"])}">이 질문의 답 보기</a>' if s else f'따로 옮긴 문장 없음<a href="{gr_entity(b)}">GenRank에서 보기</a>'
        rows = [("AI가 한 말", told), (f"창업 질문 답 {N}편 중", cell("startup", f"{b['startup']}편"))] + figure_rows(b)
        lite[b["slug"]] = {"name": b["name"], "url": brand_url(b), "gr": gr_entity(b), "call": call_url(b), "rows": [(k, v if k == "AI가 한 말" else tidy_dots(v)) for k, v in rows]}
    write_json("brands.json", lite)
    quick = [b for n in QUICK for b in load()["brands"] if b["name"] == n]
    sample = url("compare/?b=" + ",".join(quote(b["slug"]) for b in quick))
    body = f"""<div class="wrap">
<header class="brand-head"><h1>나란히 보기</h1><p>담은 브랜드를 세 개까지 한 표에 놓습니다. 전화를 마친 브랜드는 점주 답도 함께 나옵니다.</p></header>
<div id="compare" data-src="{url('assets/brands.json')}" data-n="{N}"><div class="empty"><p><b>아직 담은 브랜드가 없습니다.</b> 브랜드 목록에서 세 개까지 담으면 여기에 표로 놓입니다.</p>
<p class="actions"><a class="btn" href="{url()}#finder">브랜드 찾기</a></p><p class="linkline"><a href="{sample}">{e(josa("·".join(b["name"] for b in quick), "으로/로"))} 보기</a></p></div></div>
{messages()}
<p id="compare-note" role="status"></p>
<div id="budget-box" hidden>{budget_input()}</div>
<noscript><p class="practice">{SAY['noscript']} 스크립트 없이 여러 브랜드를 보려면 <a href="{url()}#sectors">업종별 표</a>를 여세요.</p></noscript>
<p class="src">숫자는 공정거래위원회 {basis()}. 비율은 가맹점 수로 나눈 값. 명의 변경에는 가족 이전이나 법인 전환이 들어 있을 수 있습니다. AI가 한 말은 <a href="{gr_q(STARTUP_Q)}">GenRank.com</a> 답 원문. 이 주소를 보내면 받은 사람도 같은 브랜드를 봅니다. 점주 이름, 번호, 답은 주소에 들어가지 않습니다.</p>
</div>"""
    page("compare/", f"고른 프랜차이즈 나란히 보기 | {NAME}", "AI 답에 나온 프랜차이즈를 세 개까지 골라 가맹점 수, 끝난 계약, 명의 변경, 평균매출, 창업 비용을 표 하나에 놓고 봅니다.", body, og="og/compare.png")


def week_bars(g):
    """주마다 GenRank 주소를 출처로 단 답. 한 칸이 답 한 편이고 노란 칸이 그 답이다."""
    li = ""
    for w in g["by_week"]:
        m, day = w["week"].split("-")[1:]
        boxes = "".join(f'<i class="{"on" if k < w["cited"] else ""}"></i>' for k in range(w["of"]))
        li += f'<li><b>{cell("W." + w["week"], w["cited"])}</b><span aria-hidden="true">{boxes}</span><small>{int(m)}/{int(day)}</small></li>'
    return f'<ol class="weekbars">{li}</ol>'


def build_found():
    d, F = load(), facts()
    by = {b["slug"]: b for b in d["brands"]}
    N, t, own, g = F["startup_answers"], F["turnover"], F["owner_advice"], F["genrank_cited"]
    out = t["end"] + t["cancel"]
    said_low = sorted({c["slug"] for c in F["low_close_claims"] if low_close(by[c["slug"]]) and by[c["slug"]]["chg"] > out_of(by[c["slug"]])}, key=lambda s: -by[s]["chg"])
    star, rest = by[said_low[0]], [by[s] for s in said_low[1:]]
    times, per_day = star["chg"] / out_of(star), star["chg"] / 366  # 2024년은 366일
    many = f"명의 변경을 2024년의 날수로 나누면 하루 한 곳이 넘습니다({cell('chg', f'{star['chg']:,}')} ÷ 366일). " if per_day > 1 else ""
    others = "".join(f"""<li data-b="{e(b['slug'])}"><h3><a href="{brand_url(b)}">{e(b['name'])}</a></h3>{quote_block(low_close(b)[0] | {'q': STARTUP_Q})}<p class="pairline">가맹점 {cnt(b['stores'])} · 끝난 계약 {num(b, 'out', 'history')} · 명의 변경 {num(b, 'chg')} {gr_link(b)}</p></li>""" for b in rest)
    lines = lambda v: "".join(quote_block(x | {"q": STARTUP_Q}) for x in v)
    top = "".join(f'<li data-b="{e(x["slug"])}"><span><a href="{brand_url(by[x["slug"]])}">{e(x["name"])}</a> {gr_link(by[x["slug"]])}</span> <b>{cell("chg", f"{x['chg']:,}")}곳</b></li>' for x in t["top_chg"])
    contact = next((r for r in own["ask_rows"] if "연락처" in r["text"]), None)
    foot = f"<p class=\"src\">{e(contact['model'])}({contact['week']} 주)도 점주의 연락처를 받으라고 했습니다. 다만 본사가 주는 문서라는 말은 없어서 {cell('F.ask', own['ask'])}편 쪽에만 넣었습니다. 그 문장도 아래에 있습니다.</p>" if contact else ""
    startup = question(STARTUP_Q)
    each = "".join(f'<li>{e(m["model"])} <i>{cell("M." + m["model"] + ".answers", m["answers"])}편 중</i> <b>{cell("M." + m["model"] + ".ask", m["ask"])}편</b></li>' for m in sorted(own["by_model"], key=lambda m: -m["ask"] / m["answers"]))
    never = never_asked()
    days, adviser = F["before_contract"]["days14"], F["before_contract"]["adviser"]
    run = g["startup_weeks"]
    tail = [w["week"] for w in g["by_week"]][-len(run):] if run else []
    streak = f"“{e(startup['text'])}”에 대한 답에서는 {run[0]} 주부터 {cell('F.gr_startup_weeks', len(run))}주 내리 달렸습니다. " if run and tail == run else ""
    body = f"""<div class="wrap">
<header class="brand-head"><h1>AI 답 {cell('F.gr_answers', g['answers'])}편을 세어 찾은 것</h1>
<p>외식 질문 {cell('F.questions', len(d['questions']))}개에 대한 답입니다(측정 주 {weeks_label()}, {ai_counts_label()}). 2번은 모두 셌고, 나머지는 그중 “{e(startup['text'])}”에 대한 답 {cell('F.answers', N)}편을 셌습니다. 가맹점 숫자는 공정거래위원회 {basis()}에서 같은 이름을 찾아 적었습니다. 답 원문은 <a href="{gr_q(STARTUP_Q)}">GenRank에서 이 질문의 답 보기</a>에 있습니다.</p></header>

<section class="fact18"><p class="nth">1</p>{advice_html().split('<p class="strip"')[0]}
<p>물어보라고 하면서도 번호를 어떻게 받는지는 거의 말하지 않습니다. 한 편도 물어보라고 하지 않은 AI가 {cell('F.never', len(never))}종입니다: {e(", ".join(never))}.</p>
{advice_grid()}
{advice_pair()}
{foot}
<h3>AI마다 “점주에게 물어보라”고 한 답</h3>
<ul class="permodel">{each}</ul>
<p>계약 전 14일을 말한 답은 {cell('F.days14', len(days))}편, 계약서를 함께 볼 가맹거래사를 말한 답은 {cell('F.adviser', len(adviser))}편입니다.</p>
<details><summary><span>점주에게 물어보라고 한 문장 {cell('F.ask', own['ask'])}개 모두 보기</span></summary>{lines(own['ask_rows'])}</details>
<details><summary><span>14일을 말한 문장 {cell('F.days14', len(days))}개</span></summary>{lines(days)}</details>
<details><summary>세는 방법</summary><p>“점주”나 “기존 가맹점”이 나오는 문장에 “물어보”, “인터뷰”, “만나”, “들어 보” 같은 말이 함께 있는 답을 셌습니다. 걸린 문장은 위에 모두 옮겼습니다. 누구에게 무엇을 묻거나 들으라는 말 없이 매장이나 점주의 만족도를 “확인”하라고만 한 답은 넣지 않았습니다. 예를 들어 Google AI Overviews의 2026-11-15 주 답은 매장에 가서 점주의 만족도를 직접 확인하라고 했지만, 묻는다는 말이 없어 {cell('F.ask', own['ask'])}편에 들어 있지 않습니다. 번호가 적힌 문서는 “인근 가맹점 현황”이나 “가까운 10곳” 같은 말이 있는 답입니다. 14일은 “14일”, “2주 전”, “숙려” 가운데 하나가 있는 답입니다. 한 답은 한 번만 셉니다. AI마다 답한 편수가 적어 AI끼리 견주는 데는 쓰지 마세요. 세는 코드는 scripts/build_data.py의 owner_advice와 before_contract입니다.</p></details></section>

<section class="loop-found"><p class="nth">2</p><h2>AI가 댄 출처를 보니, AI 순위가 있었습니다</h2>
<p>{loop_line()} GenRank는 AI 답에 나온 이름을 세어 순위를 만드는 곳입니다.</p>
<p class="claim-head">{e(", ".join(m["model"] for m in g["by_model"] if m["cited"]))}의 답 가운데 GenRank를 출처로 단 답(편)</p>
{week_bars(g)}
<p>{streak}{loop_limit()}</p>
<p><b>순위는 AI가 압니다. 가게 사정은 점주가 압니다.</b></p>
<p class="src">이 사이트의 AI 문장도 GenRank에서 받은 것입니다. <a href="{gr_c()}">GenRank에서 외식 프랜차이즈 보기</a></p>
<details><summary>세는 방법</summary><p>외식 질문 {cell('F.questions', len(d['questions']))}개의 답 {cell('F.gr_answers', g['answers'])}편마다 달린 출처 주소에서 genrank.com으로 시작하는 것이 하나라도 있으면 한 편으로 셌습니다. 세는 코드는 scripts/build_data.py의 genrank_cited입니다.</p></details></section>

<section data-b="{e(star['slug'])}"><p class="nth">3</p><h2>AI가 폐점률이 낮다고 한 {e(star['name'])}</h2>
<div class="split"><div>{quote_block(low_close(star)[0] | {'q': STARTUP_Q})}
<p>명의 변경이 끝난 계약의 {cell('times', f'{times:.0f}')}배입니다. 가족 이전이나 법인 전환이 들어 있을 수 있고, 까닭은 자료에 없습니다. AI가 틀렸다는 뜻이 아닙니다.</p>
<p class="actions"><a class="btn" href="{brand_url(star)}">{e(star['name'])} 점주 열 명에게 전화하기</a></p></div>
<div>{flyer(star, 'h3', strip=False)}</div></div>
<details><summary><span>폐점률이 낮다고 소개된 다른 브랜드 {cell('F.low_rest', len(rest))}개</span></summary><ol class="cases">{others}</ol></details>
<details><summary>세는 방법</summary><p>답을 문장으로 나눠 브랜드 이름과 “낮은 폐점률”, “폐점률 낮음” 같은 말이 한 문장에 함께 있는 것을 골랐습니다. 이름만 적은 제목 바로 아래 줄에 그런 말이 있는 것도 넣고, 그때는 제목을 함께 적었습니다. 브랜드가 그렇게 내세운다고 전한 말은 뺐고, 명의 변경이 끝난 계약보다 많은 브랜드만 적었습니다. 끝난 계약은 계약 종료와 계약 해지를 더한 값입니다. {many}세는 코드는 scripts/build_data.py의 low_close_claims입니다.</p></details></section>

<section><p class="nth">4</p><h2>AI 답에 나온 브랜드 {cell('F.brands', t['brands'])}개를 더하면 끝난 계약 {cell('F.out', f'{out:,}')}곳, 명의 변경 {cell('F.chg', f"{t['chg']:,}")}곳</h2>
<p>가맹점 {cell('F.stores', f"{t['stores']:,}")}곳을 100곳으로 줄이면 {year()} 끝난 계약이 {cell('F.out_per100', f"{out / t['stores'] * 100:.0f}")}곳, 명의 변경이 {cell('F.chg_per100', f"{t['chg'] / t['stores'] * 100:.0f}")}곳쯤입니다.</p>
<p><b>“AI 답에 나온 곳이 더 많이 바뀐다”는 뜻이 아닙니다.</b> 큰 브랜드가 합계의 많은 몫을 차지합니다. 가맹점 수가 비슷한 브랜드 100개를 비율이 낮은 것부터 세우면, AI 답에 나온 브랜드의 명의 변경 비율은 {cell('F.rank', f"{F['size_matched']['chg_rank_median']:.0f}")}번째쯤으로 가운데이고, 끝난 계약 비율은 {cell('F.out_rank', f"{F['size_matched']['out_rank_median']:.0f}")}번째쯤으로 더 낮습니다.</p>
<h3>명의 변경이 많은 다섯 곳</h3><ul class="linklist one top5">{top}</ul>
<details><summary>세는 방법</summary><p>창업 질문 답에 한 번이라도 나오고 공정위 자료와 이름이 맞는 브랜드를 한 번씩 더했습니다. 분모는 연말 가맹점 수입니다. 한 가게가 두 번 세어졌는지는 자료로 알 수 없습니다. 종료·신규 값이 가맹점 수 변화와 맞지 않는 브랜드도 적힌 값 그대로 더했습니다. 크기를 맞춘 비교는 가맹점 10~49, 50~99, 100~299, 300~999곳으로 나눠 했고 1,000곳 이상은 견줄 브랜드가 적어 뺐습니다. 세는 코드는 scripts/build_data.py의 turnover와 size_matched입니다.</p></details></section>
<p class="actions"><a class="btn" href="{url()}#finder">내 브랜드 찾기</a><a class="btn ghost" href="{url('about/')}">자료와 방법</a></p>
</div>"""
    page("found/", f"AI 답 {g['answers']}편을 세어 찾은 것 | {NAME}", f"창업을 물은 AI 답 {N}편 중 점주에게 물어보라고 한 답은 {own['ask']}편, 그 번호가 적힌 문서를 말한 답은 {own['list']}편, 한 편도 그러지 않은 AI가 {len(never)}종. 세는 방법과 답 원문을 함께 적었습니다.", body, og="og/found.png")


def build_list():
    text = request_text({"name": "(브랜드 이름)"})
    own = facts()["owner_advice"]
    body = f"""<div class="wrap">
<header class="brand-head"><h1>가까운 가맹점 10곳 명단, 이렇게 받습니다</h1></header>
<section id="request" class="board"><h2>본사에 보낼 문자</h2>
<div class="cols"><div><label class="msg">괄호 안을 고쳐 보내세요<textarea id="request-text" rows="11">{e(text)}</textarea></label>
<p class="actions"><button type="button" class="copy-request">문자 복사</button><a class="btn ghost sms" href="sms:">문자 앱 열기</a><span class="copied" role="status"></span></p></div>
<div><h3>무엇이 적혀 있나요</h3>
<p>내 점포 예정지에서 가장 가까운 가맹점 10곳의 <mark>상호, 소재지, 전화번호</mark>입니다. 법에서는 “인근가맹점 현황문서”라고 부릅니다. 예정지가 있는 시·도에 가맹점이 10곳보다 적으면 그 시·도의 가맹점을 모두 적습니다. <a href="{LAW}">가맹사업법 제7조 제2항</a></p>
<dl class="slip sample"><div><dt>상호</dt><dd>가게 이름</dd></div><div><dt>소재지</dt><dd>가게 주소</dd></div><div><dt>전화번호</dt><dd>가게 전화번호</dd></div></dl>
<h3>언제 받나요</h3>
<p>정보공개서를 받을 때 함께 받습니다. 점포 예정지가 아직 없으면 예정지가 정해지는 즉시 받습니다. 본사는 문서를 준 날부터 14일(변호사나 가맹거래사의 자문을 받았으면 7일)이 지나기 전에는 가맹금을 받거나 계약할 수 없습니다. <a href="{LAW}">제7조 제3항</a></p>
<p>가맹계약서는 다른 조항입니다. 계약하기 전에 미리 받아야 하고, 받은 날부터 역시 14일(자문을 받았으면 7일)이 지나야 합니다. <a href="{LAW}">제11조 제1항</a></p></div></div></section>
<section><h2>본사가 주지 않으면</h2>
<ul class="plain"><li>문서로 언제 줄 수 있는지 날짜를 받아 두세요. 받은 날부터 다시 세어야 합니다.</li><li>본사가 고른 “잘되는 가게”가 아니라 <b>예정지에서 가까운 순서</b>인지 지도에서 확인하세요.</li><li>명단 없이도 지도 앱에서 가까운 가게를 찾아 직접 가 볼 수 있습니다.</li><li>받지 못한 채 계약을 재촉받는다면 돈을 내기 전에 변호사나 가맹거래사와 상의하세요.</li></ul></section>
<section><h2>받은 다음</h2>
<p>브랜드를 찾아 통화 화면에 명단을 붙여 넣으면 됩니다. AI 답 {cell('F.answers', own['answers'])}편 가운데 점주에게 물어보라고 한 답은 {cell('F.ask', own['ask'])}편, 그 번호가 적힌 문서를 말한 답은 {cell('F.list', own['list'])}편이었습니다(<a href="{gr_q(STARTUP_Q)}">GenRank.com</a>, 측정 주 {weeks_label()}, <a href="{url('found/')}">세는 방법</a>).</p>
<p class="actions"><a class="btn" href="{url()}#finder">내 브랜드 찾기</a><a class="btn ghost" href="{call_url(showcase_brand())}&amp;practice=1">연습 통화</a></p>
<p class="src">국가법령정보센터의 가맹사업거래의 공정화에 관한 법률을 쉬운 말로 옮겼습니다. 법률 자문이 아닙니다.</p></section>
</div>"""
    page("list/", f"인근가맹점 현황문서, 가까운 가맹점 10곳 명단 받는 법 | {NAME}", "프랜차이즈 본사가 정보공개서와 함께 줘야 하는 가까운 가맹점 10곳의 상호, 소재지, 전화번호. 언제 받는지와 본사에 보낼 요청 문자를 적었습니다.", body, og="og/list.png")


def build_about():
    d, F = load(), facts()
    alias = sum(b["match"] == "alias" for b in d["brands"])
    miss = "".join(f"""<li><a href="{gr_entity(u)}">{e(u['name'])}</a> <i>{cell('U.' + e(u['name']), u['mentions'])}편</i></li>""" for u in d["unmatched"] if u["mentions"] >= 3)
    active = "".join(f'<li>{e(a["model"])} <i>{a["first_week"]} ~ {a["last_week"]}</i></li>' for a in F["ai_counts"]["active"])
    inv, st, src = F["money_checks"]["cost_total_invest"], F["money_checks"]["cost_startup"], F["sources"]
    codes = F["flags"]["codes"]
    year0 = d["ftc_basis"].split("년")[0]
    body = f"""<div class="wrap">
<header class="brand-head"><h1>자료와 방법</h1><p>번호 열 개를 받아 열 통을 걸고 장부로 모으는 데 쓴 자료입니다. 어떻게 세고 이었는지, 어디까지 믿을 수 있는지 적었습니다.</p></header>
<section><h2>AI 답</h2>
<p><a href="https://www.genrank.com">GenRank.com</a>이 매주 여러 AI에게 같은 말을 묻고 받은 답입니다. <a href="{gr_c()}">외식 프랜차이즈</a>의 질문 {cell('F.questions', len(d['questions']))}개, 측정 주 {weeks_label()}의 답을 씁니다({ai_counts_label()}). 새 주가 나오면 다시 받아 숫자와 문장을 고칩니다.</p>
<ul class="linklist one">{active}</ul>
<p>“답 몇 편에 나옴”은 그 이름이 나온 답의 수입니다. 비교하려고 이름만 든 답도 들어갑니다. 품질이나 매출이 좋다는 뜻이 아닙니다.</p>
<p>브랜드마다 맨 앞에 놓은 AI 문장은 답 원문에서 그 이름이 든 것 가운데 규칙으로 골랐습니다. 창업 질문의 답, 표의 한 줄보다 완결된 문장, 까닭이 담긴 문장을 먼저 고르고, 낮은 평가만 담긴 문장, 다른 브랜드가 더 낫다고 견준 문장, 오타가 든 문장은 맨 앞에 올리지 않고 ‘AI 답 더 보기’에 둡니다. 굵은 글씨, 출처 번호, 표의 칸 표시만 지웠고 말은 바꾸지 않았습니다.</p></section>
<section><h2>정보공개서 숫자</h2>
<p>공정거래위원회가 공공데이터포털에 여는 <a href="https://www.data.go.kr/data/15110241/openapi.do">브랜드별 가맹점 현황</a>과 <a href="https://www.data.go.kr/data/15110265/openapi.do">브랜드별 창업 금액 현황</a>입니다. 외식 등록 {cell('F.eatout', f"{d['ftc_eatout_brands']:,}")}건에서 이름이 맞는 것을 찾았습니다.</p>
<p>이 사이트는 이 숫자를 <b>{basis()}</b>, 신규·종료·해지·명의 변경은 <b>{year()}</b>의 건수라고 적습니다. 까닭은 두 가지입니다. 같은 공정위의 통합정보 자료가 기준연도 {d['ftc_year']}에 매출 회계연도를 {josa(year0, '으로/로')} 적고 있고, AI 답이 “{d['ftc_basis']}”이라며 든 가맹점 수가 이 자료의 값과 같습니다. <b>공정위 문서로 직접 확인한 것은 아닙니다.</b> 그 뒤에 바뀐 것은 들어 있지 않습니다.</p>
<p>0은 정말 0일 수도, 비어 있는 값일 수도 있습니다. 그래서 “0으로 적힘”이라고 씁니다. 다른 해나 같은 업종과 크게 다르거나, 종료·신규 값이 가맹점 수 변화와 맞지 않는 값({cell('F.mismatch', codes.get('flow_mismatch', 0))}개 브랜드)에는 “{CHECK_NOTE}”이라고 붙입니다. 이런 값이 하나라도 있는 브랜드는 {cell('F.needs_check', sum(any(flagged(b, f['field']) for f in b['flags']) for b in d['brands']))}개입니다. 표시한 값은 질문 문장, 준비 자금 견주기, 차례 세우기에 쓰지 않습니다.</p></section>
<section><h2>이름 잇기</h2>
<p>AI 답의 이름과 공정위 등록 이름이 띄어쓰기와 기호를 빼고 똑같을 때만 이었습니다. 표기가 다른 {cell('F.alias', alias)}개는 법인 이름을 보고 손으로 이었습니다. AI 답에 나온 브랜드 {cell('F.named', len(d['brands']) + len(d['unmatched']))}개 중 {cell('F.all', len(d['brands']))}개가 이어졌습니다. 브랜드 페이지에 등록 이름과 법인 이름을 함께 적었으니 상담하는 곳이 맞는지 보세요.</p>
<details><summary>잇지 못한 이름(세 편 이상 나온 것)</summary><p>가맹을 받지 않거나 다른 이름으로 등록된 곳일 수 있습니다.</p><ul class="inline">{miss}</ul></details></section>
<section><h2>답에서 더 세어 본 것</h2>
<p>창업 질문 답 {cell('F.answers', F['startup_answers'])}편 가운데 “정보공개서”를 말한 답은 {cell('F.disclosure', next(x['count'] for x in F['terms'] if x['label'] == '정보공개서'))}편입니다. 정보공개서를 여는 공정위 사이트(<a href="{FTC_VIEW}">franchise.ftc.go.kr</a>)를 출처로 단 답은 {cell('F.ftc_cited', src['ftc_disclosure_answers'])}편이고, 본문에 그 주소를 적은 답은 {cell('F.ftc_in_text', src['ftc_url_in_text_answers'])}편입니다.</p>
<p>AI가 “창업비용”이나 “부담금”이라 부른 금액 {cell('F.cost_n', st['n'])}개 가운데 {cell('F.cost_same', st['same'])}개는 신고 자료와 1% 안에서 같습니다. “총 투자비용”이라 부른 금액 {cell('F.invest_n', inv['n'])}개는 신고 자료의 {cell('F.invest_ratio', f"{inv['ratio_median']:.2f}")}배(가운데값)입니다. 표본이 작고, 범위가 다른 비용일 수 있어 틀렸다고 볼 수는 없습니다.</p></section>
<section><h2>점주에게 물을 말</h2>
<p>사람이 쓴 문장 틀에 브랜드 숫자를 넣어 만듭니다. 다섯 가지는 늘 묻고 나머지는 숫자에 따라 더합니다.</p>
<ul class="plain"><li>끝난 계약이 명의 변경보다 많은 브랜드: 그만둔 가게를 아는지 맨 먼저 묻습니다. 다만 AI가 폐점률이 낮다고 한 브랜드는 넘겨받은 가게인지부터 묻습니다. 종료·신규 값이 가맹점 수와 맞지 않는 브랜드에서는 끝난 계약 수를 순서에 쓰지 않습니다.</li><li>그 밖에 명의 변경이 가맹점의 5% 이상이거나 AI가 폐점률이 낮다고 한 브랜드: 넘겨받은 가게인지 맨 먼저 묻습니다.</li><li>평균매출이 적혀 있는 브랜드: 그 금액을 말하고 견주어 묻습니다.</li><li>새로 연 곳이 가맹점의 15% 이상: 가까이에 같은 브랜드가 생겼는지 묻습니다.</li><li>끝난 계약이 5% 이상이거나 명의 변경보다 많음, 또는 종료·신규 값이 가맹점 수와 맞지 않음: 그만둔 가게를 아는지 묻습니다.</li><li>가맹점이 10곳 미만이거나 두 해 이어 줄어듦: 약속한 지원을 받았는지 묻습니다.</li></ul>
<h3>되물을 말 세 가지</h3>
<p>질문마다 되물을 까닭이 되는 답(더 적음, 많이 더 들었음, 넘겨받았음 등)을 한 점주의 비율에 질문의 무게를 곱해 큰 것부터 세 개를 고릅니다. 답이 모자라면 신고 숫자로 만든 질문으로 채우고 그렇게 적습니다. 점수나 등급은 매기지 않습니다.</p></section>
<section><h2>화면을 이렇게 정했습니다</h2>
<ul class="plain"><li><b>첫 화면은 설명보다 도구가 먼저입니다.</b> 브랜드를 찾고 번호를 달라는 문자를 보내는 데까지 화면을 내리지 않아도 됩니다. 다시 오면 남은 통화와 계약할 수 있는 날이 맨 위로 올라옵니다.</li><li><b>쪽지 열 장이 할 일의 전부입니다.</b> 전봇대에 붙은 전단지처럼, 한 통을 마치면 한 장이 뜯기고 그 쪽지가 장부에 붙습니다. 남은 쪽지가 남은 통화입니다.</li><li><b>통화 화면은 한 번에 질문 하나입니다.</b> 전화기를 귀에서 떼고 잠깐 보는 화면이라 글자를 크게 하고, 답은 엄지로 누를 단추로 두었습니다.</li><li><b>장부는 점수를 매기지 않습니다.</b> 질문마다 열 칸이고, 세로로 같은 자리는 같은 점주입니다. 되물을 까닭이 되는 답만 노랗게 칠합니다. 보내거나 인쇄할 때는 칸의 순서를 답 종류대로 바꿔 어느 점주의 답인지 알 수 없게 합니다.</li><li><b>색은 형광 노랑 하나입니다.</b> 눌러야 할 것, 되물어야 할 것, 숫자 가운데 큰 쪽에만 씁니다.</li><li><b>빈 칸은 비워 둡니다.</b> 점주의 답을 지어내 채우지 않습니다. 연습 통화도 실제 브랜드의 질문을 쓰고 답은 직접 누릅니다.</li></ul></section>
<section><h2>안 될 때 이렇게 보입니다</h2>
<table class="facts states"><tr><th scope="row">자료를 받는 동안</th><td>{SAY['loading']}</td></tr><tr><th scope="row">10초가 넘을 때</th><td>{SAY['slow']}</td></tr><tr><th scope="row">받지 못했을 때</th><td>{SAY['fail']} <i>[다시 불러오기] 단추가 함께 나옵니다.</i></td></tr><tr><th scope="row">없는 브랜드 주소</th><td>{SAY['gone']}</td></tr><tr><th scope="row">찾는 이름이 없을 때</th><td><b>이 목록에 없습니다.</b> <i>비슷한 이름이나, AI 답에는 나오지만 빠진 까닭을 함께 적습니다.</i></td></tr><tr><th scope="row">스크립트가 꺼졌을 때</th><td>{SAY['noscript']}</td></tr><tr><th scope="row">저장이 막혔을 때</th><td>{STORE_FAIL}</td></tr><tr><th scope="row">새 측정이 두 주 넘게 없을 때</th><td>{OLD_WEEK}</td></tr></table></section>
<section><h2>날짜 세기</h2>
<p>정보공개서, 가까운 가맹점 명단, 가맹계약서마다 받은 날의 다음 날부터 14일을 셉니다. 정보공개서를 자문받았으면 정보공개서와 명단이, 가맹계약서를 자문받았으면 가맹계약서가 7일로 줄어듭니다. 그중 가장 늦게 끝나는 날의 다음 날을 계약할 수 있는 가장 이른 날로 적습니다. 마지막 날이 토요일이나 일요일이면 늦어질 수 있다고 알립니다. 공휴일은 따로 계산하지 않습니다. <a href="{LAW}">가맹사업법 제7조 제3항과 제11조 제1항</a>을 읽고 만들었으며 법률 자문이 아닙니다.</p></section>
<section><h2>저장하는 것</h2>
<p>점주 이름, 번호, 답, 받은 날짜, 준비 자금은 이 기기의 브라우저에만 있습니다. 서버가 없어 보낼 곳도 없습니다. 복사, 인쇄, 주소에는 점주 이름과 번호가 들어가지 않습니다. 화면 맨 아래에서 모두 지울 수 있습니다.</p></section>
</div>"""
    page("about/", f"자료와 방법 | {NAME}", "AI 답은 GenRank.com, 숫자는 공정거래위원회 가맹정보. 이름을 이은 방법, 질문을 만드는 규칙, 날짜 세는 법, 숫자의 한계를 적었습니다.", body, og="og/about.png")


def build_404():
    page("404.html", f"없는 페이지 | {NAME}", "주소가 바뀌었거나 없는 페이지입니다.", f'<div class="wrap"><header class="brand-head"><h1>뜯겨 나간 쪽지처럼, 없는 페이지입니다</h1><p>주소가 바뀌었거나 잘못 적혔습니다.</p></header>{tabs(torn=(1, 4, 5, 8))}<p class="actions"><a class="btn" href="{url()}#finder">브랜드 찾기</a><a class="btn ghost" href="{url("note/")}">내 장부</a></p></div>')
