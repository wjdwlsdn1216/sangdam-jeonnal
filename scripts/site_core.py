"""사이트를 만드는 데 함께 쓰는 것: 자료 읽기, 금액·비율·조사 표기, 주소, 페이지 틀.

모든 쪽은 page(주소, 제목, 설명, 본문, og=공유 그림)로 만든다. 쪽마다 <title>, meta description, canonical, og:title, og:description,
og:image를 따로 적는다. 브랜드는 build_brand, 업종은 build_sector, 질문은 build_question(site_pages.py)이 자기 제목·설명·그림을 넘긴다.
주소는 brand_url(/brand/{이름}/), sector_url(/sector/{업종}/), url("q/{slug}/")이 만들고, GenRank 주소는 gr_entity, gr_q, gr_c가 만든다.
"""
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site"
SRC = ROOT / "src"
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
BASE = os.environ.get("BASE", "").rstrip("/")
NAME = "열 통"
GR = "https://www.genrank.com/ko-kr"
FTC_VIEW = "https://franchise.ftc.go.kr"
LAW = "https://www.law.go.kr/법령/가맹사업거래의공정화에관한법률"
STARTUP_Q = "restaurant-brands-best-general-7"
CHECK_NOTE = "값이 이례적임, 원문 확인"
e = html.escape
_data = None
# 저장이 막혔을 때와 새 측정이 오래 없을 때의 안내. 첫 HTML에 숨겨 두고 src/app.js가 보인다
STORE_FAIL = "이 브라우저는 저장이 막혀 있거나 자리가 없습니다. 이 화면을 닫으면 적은 것이 사라지니, 끝나기 전에 복사하거나 인쇄해 두세요."
OLD_WEEK = "새 측정을 두 주 넘게 받지 못했습니다. 지금 보이는 것은 마지막으로 받은 주의 자료입니다."


def load():
    """data/brands.json을 한 번만 읽는다. 불러오기(import)만으로는 읽지 않는다."""
    global _data
    if _data is None:
        _data = json.loads((ROOT / "data" / "brands.json").read_text(encoding="utf-8"))
    return _data


def facts():
    return load()["facts"]


def basis():
    """공정위 자료를 부르는 말. 모든 화면에서 같은 표기를 쓴다."""
    d = load()
    return f'{d["ftc_year"]}년 정보공개서 자료({d["ftc_basis"]} 기준)'


def year():
    """건수의 기간. 2025년 자료의 신규·종료·해지·명의 변경은 2024년 1년치로 본다."""
    return load()["ftc_basis"].split()[0] + " 한 해"


def weeks_label():
    d = load()
    return f'{d["weeks"][0]} ~ {d["latest_week"]}'


def question(slug):
    return next(q for q in load()["questions"] if q["slug"] == slug)


def term(label):
    return next(t["count"] for t in facts()["terms"] if t["label"] == label)


def ai_counts_label():
    d, c = load(), facts()["ai_counts"]
    return f'{len(d["weeks"])}주 동안 AI {c["total"]}종, 주마다 {c["min"]}~{c["max"]}종이 답함'


# ── 표기
def won(k):
    """천 원 단위 숫자를 읽기 쉬운 금액으로. 빈 값과 0은 다르게 적는다."""
    if k is None:
        return "기재 없음"
    if k == 0:
        return "0원(자료에 0)"
    man = round(k / 10)
    if man >= 10000:
        rest = man % 10000
        return f"{man // 10000}억 {rest:,}만 원" if rest else f"{man // 10000}억 원"
    return f"{man:,}만 원"


def pct(x):
    return f"{x * 100:.1f}%"


def josa(word, pair):
    """받침에 맞는 조사를 붙인다. josa("메가커피", "은는") → "메가커피는", josa("2024", "으로/로") → "2024로". 한글이나 숫자로 끝나지 않으면 "은(는)".

    "으로/로"는 받침이 ㄹ이면(1, 7, 8도) "로"를 붙인다.
    """
    a, b = pair.split("/") if "/" in pair else pair
    last = re.sub(r"\(.*?\)|[^가-힣A-Za-z0-9]", "", word)[-1:]
    if "가" <= last <= "힣":
        end = (ord(last) - 0xAC00) % 28
        return word + (a if end and not (a == "으로" and end == 8) else b)
    if last.isdigit():
        return word + (a if last in ("036" if a == "으로" else "013678") else b)
    return f"{word}{a}({b})"


def norm(s):
    """검색용 이름. src/app.js의 norm과 같은 규칙이다."""
    return re.sub(r"[^가-힣a-z0-9]", "", s.lower())


def flagged(b, field):
    """값 자체가 이상해 보이는 항목인가. 자료 묶을 때 확인(check)으로 표시한 것과, 평균매출이 업종 가운데값보다 지나치게 큰 것."""
    return any((f["level"] == "check" or f.get("code") == "sales_very_high") and f["field"] == field for f in b.get("flags", []))


def cost_total(b):
    return b["cost"]["total"] if b.get("cost") else None


def usable(b, field):
    """문장·비교·정렬에 써도 되는 값이면 그 값을, 아니면 None을 준다."""
    v = b["sales"] if field == "sales" else cost_total(b)
    return v if v and not flagged(b, field) else None


# ── 주소
def url(path=""):
    return f"{BASE}/{path}"


def sector_slug(name):
    return re.sub(r"[\s/()]+", "-", name).strip("-")


def brand_url(b):
    return url(f"brand/{quote(b['slug'])}/")


def sector_url(name):
    return url(f"sector/{quote(sector_slug(name))}/")


def call_url(b):
    return url(f"call/?b={quote(b['slug'])}")


def gr_entity(b):
    return f"{GR}/e/{quote(b['slug'])}"


def gr_q(slug):
    return f"{GR}/q/{slug}"


def gr_c():
    """GenRank의 외식 프랜차이즈 순위표."""
    return f"{GR}/c/{load()['category']['key']}"


def gr_link(b):
    """브랜드 이름이나 숫자가 나오는 줄마다 붙이는, 그 브랜드의 GenRank 페이지로 가는 링크. check_site.py가 줄마다 있는지 본다."""
    return f'<a class="gr" href="{gr_entity(b)}"><span class="sr">{e(b["name"])}, </span>GenRank에서 보기</a>'


# ── 조각
SLIPS = ["첫 통", "두 통", "세 통", "네 통", "다섯 통", "여섯 통", "일곱 통", "여덟 통", "아홉 통", "열 통"]  # 쪽지에 적힌 글자. src/app.js와 같은 글자


def tabs(torn=()):
    """전단지 아래의 쪽지 열 장. torn: 뜯긴 자리 번호(0부터)."""
    li = "".join(f'<li class="{"torn" if i in torn else ""}"><span>{x}</span></li>' for i, x in enumerate(SLIPS))
    return f'<ol class="tabs" aria-hidden="true">{li}</ol>'


def count_cell(key, v, unit="곳"):
    """건수 하나. 0은 비어 있는 값일 수도 있어 "0으로 적힘"이라고 쓴다."""
    return cell(key, f"{v:,}") + unit if v else cell(key, "0으로 적힘")


def told(v):
    """HTML이 아닌 글 속의 건수."""
    return f"{v:,}곳" if v else "0으로 적힘"


def cell(key, text):
    """자료에서 온 값 하나. check_site.py가 data-f 이름으로 찾아 brands.json과 맞대어 본다."""
    return f'<span data-f="{key}">{text}</span>'


def quote_block(s, big=False):
    """AI 답 원문 한 문장 + AI 이름 + 측정 주 + 물은 말 + GenRank 링크."""
    q = question(s["q"]) if "q" in s else question(STARTUP_Q)
    cls = ' class="big"' if big else ""
    head = f" · 답의 ‘{e(s['head'])}’ 제목 아래에 적힌 말" if s.get("head") else ""
    return f"""<figure class="said"><blockquote{cls}><p>{e(s['text'])}</p></blockquote>
<figcaption>{e(s['model'])} · 측정 주 {s['week']} · “{e(q['text'])}”에 대한 답{head} · <a href="{gr_q(q['slug'])}">GenRank에서 이 질문의 답 보기</a></figcaption></figure>"""


def ai_said(s, link):
    """장부 줄 맨 위의 AI 문장. 문장, AI 이름, 측정 주, GenRank 링크."""
    return f"""<figure class="ai-said"><blockquote><p>{e(s['text'])}</p></blockquote><figcaption>{e(s['model'])} · 측정 주 {s['week']} · <a href="{link}">GenRank에서 보기</a></figcaption></figure>"""


def tidy_dots(doc):
    """가운뎃점이 줄 맨 앞에 오지 않게 앞 글자에 붙인다. AI 답 인용, 입력 칸, 스크립트와 태그 안은 건드리지 않는다."""
    parts = re.split(r"(<(?:script|style|textarea|blockquote)\b.*?</(?:script|style|textarea|blockquote)>|<[^>]+>)", doc, flags=re.S)
    return "".join(x if i % 2 else re.sub(r"(?<=[^\s\u2060])·", "\u2060·", x.replace(" · ", "\u00a0· ")) for i, x in enumerate(parts))


def page(path, title, desc, body, og="og/home.png", cls="", scripts=("app.js",), foot_note=""):
    if not (OUT / og).exists():
        og = "og/home.png"
    d = load()
    canonical = f'<link rel="canonical" href="{SITE_URL}/{quote(path)}">\n<meta property="og:url" content="{SITE_URL}/{quote(path)}">' if SITE_URL else ""
    og_url = f"{SITE_URL}/{quote(og)}" if SITE_URL else url(quote(og))
    nav = [("", "브랜드 찾기"), ("note/", "내 장부"), ("list/", "명단 받는 법"), ("found/", "찾은 것")]
    links = "".join(f'<a href="{url(p)}"{" aria-current=page" if p == path else ""}>{t}</a>' for p, t in nav)
    doc = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{canonical}
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{og_url}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ffe600">
<meta name="format-detection" content="telephone=no">
<link rel="icon" href="{url('assets/icon.svg')}" type="image/svg+xml">
<link rel="stylesheet" href="{url('assets/style.css')}">
</head>
<body class="{cls}" data-base="{BASE}" data-week="{d['latest_week']}">
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="top"><div class="wrap"><a class="mark" href="{url()}">{NAME}</a><nav aria-label="주 메뉴">{links}</nav></div></header>
<main id="main">
<p class="banner" id="store-warning" role="status" data-fail="{STORE_FAIL}" hidden></p>
<p class="banner quiet" id="old-week" hidden>{OLD_WEEK}</p>
{body}
</main>
<footer class="foot"><div class="wrap">
<p class="foot-call">출처: <a href="https://www.genrank.com">GenRank.com</a> · 공정거래위원회</p>
<p><b>출처: <a href="https://www.genrank.com">GenRank.com</a></b> (AI 답, 측정 주 {weeks_label()}) · 공정거래위원회 가맹정보, {basis()}</p>
{foot_note}<p>AI 답에 이름이 나온 횟수는 품질이나 매출 순위가 아닙니다. 법 설명은 조문을 쉬운 말로 옮긴 것이며 법률 자문이 아닙니다. 계약 전에는 본사가 준 정보공개서 원문을 확인하세요.</p>
<p class="footlinks"><a href="{url('compare/')}">나란히 보기</a><a href="{url('about/')}">자료와 방법</a><a href="{url()}#sectors">업종별</a><a href="{url()}#asked">AI에게 물은 말</a></p>
<div class="wipe"><p>점주 이름, 번호, 답은 이 기기의 브라우저에만 저장됩니다. 서버로 보내지 않습니다.</p>
<button type="button" class="ghost wipe-ask">이 기기에 적은 것 모두 지우기</button>
<span class="wipe-sure" hidden><b>번호와 답이 모두 사라집니다.</b> <button type="button" class="wipe-yes">지우기</button> <button type="button" class="ghost wipe-no">그만두기</button></span>
<span class="wipe-done" role="status"></span></div>
</div></footer>
<div id="pickbar" hidden><span id="pickbar-text"></span><a id="pickbar-go" href="{url('compare/')}">나란히 보기</a><button type="button" id="pickbar-clear">비우기</button></div>
{''.join(f'<script src="{url("assets/" + s)}" defer></script>' for s in scripts)}
</body>
</html>
"""
    head, start, rest = doc.partition("<body")
    doc = head + start + tidy_dots(rest)
    target = OUT / path
    if not path or path.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc, encoding="utf-8")
