"""data/genrank(AI 답 원문)과 data/ftc(공정위 가맹정보)를 브랜드 단위로 묶어 data/brands.json을 만든다.
필드 뜻은 data/SCHEMA.md에 있다.

- 이름 맞추기: 괄호·공백·기호를 뺀 이름이 정확히 같을 때만 연결한다. 표기가 다른 브랜드는 ALIAS에 손으로 적는다.
  비슷한 이름을 자동으로 붙이지 않는다(다른 회사 숫자가 붙는 것을 막기 위해).
- 공정위 행은 (브랜드명, 법인명)으로 구분한다. 같은 이름이 여러 법인에 있으면 가맹점이 가장 많은 행을 쓰고 표시를 남긴다.
- GenRank에 같은 브랜드가 여러 이름으로 있으면 한 브랜드로 합치고, 답 한 편에 두 이름이 나와도 한 번만 센다.
- 금액 단위: 공정위 자료는 천 원. 여기서도 천 원 그대로 둔다.
"""
import html
import json
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from itertools import combinations
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GR = ROOT / "data" / "genrank"
FTC = ROOT / "data" / "ftc"
STARTUP_Q = "restaurant-brands-best-general-7"
YEARS = ["2023", "2024", "2025"]

# GenRank 표기 → 공정위 정보공개서 브랜드명 (법인명으로 같은 브랜드임을 확인한 것만)
ALIAS = {
    "메가커피": "메가엠지씨커피(MEGA MGC COFFEE)",
    "bhc": "비에이치씨(BHC)",
    "BBQ": "비비큐(BBQ)",
    "역전할머니맥주": "역전할머니맥주1982",
    "우지": "우지커피(OOZYCOFFEE)",
    "동대문 엽기떡볶이": "불닭발땡초동대문엽기떡볶이",
    "한솥도시락": "한솥",
    "이디야": "이디야커피",
    "고봉민김밥": "고봉민김밥인",
    "고봉민": "고봉민김밥인",
    "던킨": "던킨/던킨도너츠",
    "청담동 마녀김밥": "마녀김밥",
    "방가삼대": "방가삼대 얼큰한뼈해장국",
    "파파존스": "파파존스피자",
    "원할머니 보쌈족발": "원할머니",
    "60계치킨": "60계",
    "BBQ (제너시스BBQ)": "비비큐(BBQ)",
    "도미노 (피자 프랜차이즈)": "도미노피자",
    "하이탠탠마라탕": "하이탠탠",
    "코바코 돈가스": "코바코",
    "케이에프시": "KFC(케이에프씨)",
    # 아래는 2026-12-23에 추가. 뒤의 말은 같은 브랜드로 본 근거.
    "라화쿵푸": "라화쿵부",  # 회풍식품(주), 중식. 이 엔티티가 붙은 답 원문이 대부분 "라화쿵부"로 적음
    "샐러리아": "샐러리아 SALARIA",  # 샐러리아안산본점. 한글 이름 동일, 뒤에 영문만 붙음
    "훅트포켓": "훅트포케(HOOKEDPOKE)",  # (주)훅트. AI가 말한 매출 "약 4억8천만원"이 훅트포케 2024년 자료 480,560천 원과 일치
    "최배달떡순티": "최배달 떡순튀",  # (주)최배달, 분식. "최배달"이 든 외식 브랜드는 이것뿐
    "자가제빵 선명희": "자가제빵 선명희피자",  # (주)더온에프앤비, 피자. 다른 답은 "자가제빵 선명희피자"로 적음
    "떡참": "떡볶이 참 잘하는 집, 떡참",  # (주)기영에프앤비. 등록 이름에 "떡참"이 들어 있음
    "떡참(떡볶이 참 잘하는집)": "떡볶이 참 잘하는 집, 떡참",
    "태리로제": "태리로제떡볶이&닭강정",  # (주)캔푸드, 분식. 답 원문도 로제떡볶이와 닭강정 브랜드로 설명
    "오봉집": "오복 오봉집",  # (주)조은음식드림, 한식. "오봉집"이 든 유일한 등록 브랜드, 답 원문도 보쌈·낙지 전문
    "프레퍼스": "프레퍼스다이어트푸드",  # (주)서플라이스. 인용 글 제목이 "프레퍼스 다이어트 푸드"
    "걸작떡볶이": "걸작떡볶이치킨",  # (주)위드인푸드, 분식
    "원할머니족발": "원할머니",  # 원앤원(주), 한식. 인용 글이 원할머니보쌈족발을 가리킴
    "미태리 파스타": "미태리",  # (주)트루팜, 서양식. 인용 출처 mitaly.co.kr의 파스타 브랜드
    "효자동솥뚜껑": "효자동솥뚜껑삼겹살감자탕순대국",  # 바른창업(주), 한식. 답 원문도 삼겹살 브랜드로 설명
    "명랑핫도그": "명랑시대쌀핫도그",  # 명랑시대외식청년창업협동조합. 명랑핫도그의 등록 이름
    "투썸": "투썸플레이스",  # 투썸플레이스(주). 답 원문은 "투썸플레이스"
    "뜌레쥬르": "뚜레쥬르",  # 답 원문의 오타
}
# 확신이 없어 연결하지 않은 것: 포켓올데이(포케올데이로 보이나 답의 "2023년 이후 가맹 시작"과 자료가 다름),
# 솥밥모랑(해물솥밥모랑?), 항아리보쌈·장충왕족발보쌈(비슷한 등록 브랜드가 둘 이상), 놀부보쌈족발·부대찌개(두 브랜드를 함께 가리킴),
# Domino’s·Pizza Hut(답 원문이 미국 본사 브랜드를 가리킴), 지환이네왕족발 본점·교촌에프앤비(매장·회사 이름)

# 공정위 자료에 없는 브랜드 가운데 GenRank 이름이 둘로 갈린 것 → 대표 이름
SAME_UNMATCHED = {"서브웨이": "써브웨이", "쉑쉑버거": "셰이크쉑", "도우개러지 피자 전포점": "도우개러지",
                  "오르노 합정점": "오르노", "리꼬 피자 (이탈리아식 피자 전문점)": "리꼬 피자"}
# 2025년 자료에는 없고 이전 연도에만 다른 표기로 있는 것
PRIOR_ALIAS = {"피자나라치킨공주": "피나치공(피자나라치킨공주)", "연돈불카츠": "연돈볼카츠",
               "바로덮밥": "바로덮밥,바로파스타&경양식", "바로파스타": "바로덮밥,바로파스타&경양식"}
# 같은 법인이 표기만 바꿔 등록한 이전 연도 이름
HIST_ALIAS = {"고봉민김밥인": ["고봉민김밥人"]}

# 본사가 직접 운영하는 사이트(도메인과 글 제목으로 확인한 것만). 도메인 → 공정위 브랜드명
OFFICIAL = {
    "franchise.hsd.co.kr": "한솥", "mitaly.co.kr": "미태리", "m.eunhwasoo.com": "은화수식당", "salady.com": "샐러디",
    "pokeallday.co.kr": "포케올데이", "mawangpork.com": "마왕족발", "wonandone.co.kr": "원할머니", "yupdduk.com": "불닭발땡초동대문엽기떡볶이",
    "xn--sh1b6nw5n8pcxvw8ib.kr": "더맛있는족발보쌈", "slowcali.co.kr": "슬로우캘리", "web.dominos.co.kr": "도미노피자",
    "youngdabang.com": "청년다방", "xn--2s2b33eb3kgvpta.com": "청년다방", "sinjeon.co.kr": "신전떡볶이",
    "xn--ih3bm7ju8bi1cb3a.com": "족발야시장", "syangchmara-official.co.kr": "샹츠마라", "pizzaschool.net": "피자스쿨",
    "xn--hh0b95yusj63m.com": "귀한족발", "tanghuokungfu.co.kr": "탕화쿵푸마라탕", "chunlimalatang.com": "춘리마라탕",
    "renewal.dookki.co.kr": "두끼", "w.dookki.co.kr": "두끼", "backup.dookki.co.kr": "두끼", "postmaster.dookki.co.kr": "두끼", "dookki.co.kr": "두끼",
    "ssaum.co.kr": "싸움의고수", "xn--2e0ba568r.com": "구구족", "pc.pji.co.kr": "파파존스피자", "7thpizza.com": "7번가피자",
    "pizzahut.co.kr": "피자헛", "wehalmae.co.kr": "우리할매 떡볶이", "salaring.com": "샐러링(Salaring)", "saladbox.kr": "샐러드박스(SaladBox)",
    "bowls.kr": "보울스(BOWLS)", "m.sorimmara.co.kr": "소림마라", "xn--oi2b37i84rn5f.com": "라화쿵부", "pizzabay.co.kr": "피자베이",
}
# 창업 질문 답이 인용한 도메인을 글 제목을 보고 손으로 나눈 것. 여기 없으면 GenRank의 type으로 나눈다.
SOURCE_KIND = {
    "창업·가맹 정보 사이트": """fchamall.com jumpo.shop pchanet.kr myfranchise.kr open.114.ai.kr franchise-ranking.com sosang.moneydog.co.kr
        factoryserach.co.kr factoryserach.com growthmate.co.kr opendesk.kr moa-pick.com pchajung.com cucg.kr changban.co.kr franchise.unifyadjust.com
        okniz.com franchise.manuz.com changupdo.com m.changupmall.com xn--v69ap5so3hsnb81e1wfh6z.com franchisecoex.co.kr""",
    "협회·단체": "ffa.or.kr k-franchise.or.kr",
    "언론·보도자료 매체": """kfnews.kr fcmedia.co.kr ilyoseoul.co.kr leadersfact.co.kr foodbank.co.kr month.foodbank.co.kr wwsnews.com smedaily.co.kr
        shinailbo.co.kr eanews.kr newscj.com bigpicknews.com newsspace.kr theviewers.co.kr outsourcing.co.kr itinsight.kr e2news.com vegannews.co.kr
        mknews.kr rgnews.co.kr thepowernews.co.kr ilyosisa.co.kr bplusnews.com geconomy.co.kr buza.biz v.daum.net m.news.nate.com n.news.naver.com""",
    "블로그·카페·영상": """cafe.daangn.com imbeyonder.com hellopost.co.kr treasuremon.com blog.passionatewebsite.com picjjang.com tastytrends.kr
        magandmag.com maninpost.com ssjum.com welfareforyou.com goodinfo.leedolife.com doobbyisfree.com tues.co.kr finace-cafe.com newploy.net""",
    "기타": "ipsi.u1.ac.kr genrank.com",
}
KIND_OF = {d: k for k, v in SOURCE_KIND.items() for d in v.split()}
KIND_OF |= {d: "본사 사이트" for d in OFFICIAL}
TYPE_KIND = {"public": "공공기관", "media": "언론·보도자료 매체", "portal": "블로그·카페·영상", "community": "블로그·카페·영상", "social": "블로그·카페·영상"}
BANDS = [(10, 50), (50, 100), (100, 300), (300, 1000), (1000, 10 ** 9)]

# AI 답에 이 말이 나오는지 세는 목록 (라벨, 정규식)
TERMS = [
    ("정보공개서", r"정보공개서"),
    ("폐점·폐업", r"폐점|폐업"),
    ("가맹금·가맹비", r"가맹금|가맹비"),
    ("인테리어 비용", r"인테리어"),
    ("권리금", r"권리금"),
    ("로열티", r"로열티"),
    ("차액가맹금·필수품목", r"차액가맹금|필수\s?품목"),
    ("계약 해지", r"해지"),
    ("신규 개점 수", r"신규\s?개점|신규\s?출점|신규\s?가맹"),
    ("영업지역", r"영업\s?지역"),
    ("명의 변경·양도", r"명의\s?변경|양도|양수"),
    ("위약금", r"위약금"),
]
MONEY = re.compile(r"(?:약\s*)?\d[\d,\.]*\s*(?:억\s*)?(?:\d[\d,]*\s*)?(?:천\s*)?만\s*원(?:대)?|(?:약\s*)?\d[\d,\.]*\s*억\s*(?:원)?(?:대)?")


def norm(s):
    return re.sub(r"\(.*?\)|[\s\-&·\./'’]|주식회사|㈜", "", s).lower()


def load(name):
    """공정위 자료를 읽고 이름의 HTML 기호(&amp;)와 앞뒤 공백만 정리한다. 숫자는 건드리지 않는다."""
    rows = json.loads((FTC / name).read_text(encoding="utf-8"))
    for r in rows:
        r["brandNm"] = html.unescape(r["brandNm"]).strip()
        r["corpNm"] = html.unescape(r["corpNm"]).strip()
    return rows


def eatout(rows):
    return [r for r in rows if r["indutyLclasNm"] == "외식"]


def corp_key(s):
    return re.sub(r"\(주\)|㈜|주식회사|\(유\)|\s", "", s).lower()


def by_name(rows):
    d = defaultdict(list)
    for r in rows:
        d[r["brandNm"]].append(r)
    return d


EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]")


def is_search_title(line):
    """검색 결과 제목 줄인가. "[4] 글 제목"처럼 번호로 시작하거나 "..."로 끊긴 줄은 AI가 한 말이 아니라서 인용하지 않는다."""
    line = strip_md(line)
    return bool(re.match(r"\[\d+\]", line) or re.search(r"(?:\.{3}|…)\W*$", line))


def clean(line):
    """AI 답 한 줄을 화면 인용용으로 정리한다. 말은 바꾸지 않고 마크다운, 이모지, 출처 번호, 표 구분 기호만 없앤다."""
    line = re.sub(r"\(\[[^\]]*\]\([^)]*\)\)", "", line)  # ([도메인](주소)) 출처 표시
    line = re.sub(r"\\([()\[\]\-*_~.])", r"\1", strip_md(line))
    line = re.sub(r"\[강조 표시 (?:시작|끝)\]|\[\d+(?:\s*,\s*\d+)*\]", "", EMOJI.sub("", line))
    line = re.sub(r"\s*\|\s*(?:•\s*)?", " · ", line)
    line = re.sub(r"\s*•\s*", " · ", line)
    line = re.sub(r"\s+([.,])", r"\1", line)
    return re.sub(r"\s+", " ", line).strip(" ·")


def strip_md(line):
    line = re.sub(r"\*\*|__|`|^#+\s*|^\s*[-*•]\s*|^\s*\d+[.)]\s*", "", line.strip())
    line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
    return re.sub(r"\s+", " ", line).strip(" |")


def rates(s):
    n = s["frcsCnt"]
    if n < 10:
        return None
    return {"new": s["newFrcsRgsCnt"] / n, "out": (s["ctrtEndCnt"] + s["ctrtCncltnCnt"]) / n, "chg": s["nmChgCnt"] / n}


def median(v):
    v = list(v)
    return st.median(v) if v else None


def pctile(value, pool):
    """pool 안에서 value보다 작은 값의 비율(같은 값은 절반만 센다). 0~100."""
    if value is None or len(pool) < 10:
        return None
    return round(100 * (sum(x < value for x in pool) + sum(x == value for x in pool) / 2) / len(pool), 1)


def band(n):
    return next((i for i, (a, b) in enumerate(BANDS) if a <= n < b), None)


def bare(s):
    """괄호 설명과 띄어쓰기를 뺀 이름. 답 원문에서 브랜드가 나온 줄을 찾을 때만 쓴다."""
    return re.sub(r"\(.*?\)|\s", "", s)


def is_changupdo(c):
    """창업 정보 플랫폼 '창업도'의 글(주간 인기 순위 등)인가. 제목이나 주소로 판단."""
    return "창업도" in (c["title"] or "") or "changupdo" in c["url"] or c["domain"] == "kfnews.kr"


def kind_of(c):
    return KIND_OF.get(c["domain"]) or TYPE_KIND.get(c["type"], "기타")


def history_row(rows, ftc_name, corp):
    """그 연도 자료에서 같은 브랜드의 행을 찾는다. 같은 법인을 먼저 보고, 법인이 바뀌었으면 이름이 하나뿐일 때만 쓴다."""
    cand = [r for n in [ftc_name] + HIST_ALIAS.get(ftc_name, []) for r in rows.get(n, [])]
    same = [r for r in cand if corp_key(r["corpNm"]) == corp_key(corp)]
    if same:
        return max(same, key=lambda r: r["frcsCnt"])
    return cand[0] if len(cand) == 1 else None


# ---- AI가 말한 금액과 정보공개서 금액 비교 ----
AMOUNT = r"(?:약\s*)?(?:(?P<eok>\d+(?:\.\d+)?)\s*억\s*(?:(?P<man1>\d[\d,]*)\s*만)?|(?P<man2>\d[\d,]*)\s*만)\s*원?"
COST_IN = re.compile(r"(?P<label>총\s?투자\s?비용?|투자\s?비용?|창업\s?비용?|부담금(?:\s?합계)?)[^\d|]{0,14}?" + AMOUNT)
SALES_IN = re.compile(r"(?P<label>월\s?평균\s?매출|연\s?평균\s?매출|평균\s?연\s?매출|연\s?매출)[^\d|]{0,10}?" + AMOUNT)
CELL = re.compile(r"^\s*" + AMOUNT + r"\s*$")


def amount(m):
    """정규식 결과를 천 원 단위로."""
    if m["eok"]:
        return float(m["eok"]) * 100000 + (int(m["man1"].replace(",", "")) * 10 if m["man1"] else 0)
    return int(m["man2"].replace(",", "")) * 10


def money_claims(text, names):
    """답 원문에서 (이름, 종류, 라벨, 천 원, 문장)을 뽑는다. 한 문장(표는 한 줄)에 브랜드가 하나만 있을 때만 쓴다.
    범위로 말한 금액(1.4~1.6억)과 '이상'이 붙은 금액은 버린다."""
    header = []
    for line in text.split("\n"):
        if re.match(r"\s*\[\d+\]", line):  # 출처 목록
            continue
        line = strip_md(re.sub(r"\(\[[^\]]*\]\([^)]*\)\)", "", line))
        cells = [c.strip() for c in line.split("|")] if "|" in line else []
        if cells and not any(re.search(r"\d", c) for c in cells):
            if not all(re.fullmatch(r"[:\-\s]*", c) for c in cells):
                header = cells
            continue
        for unit in [line] if cells else re.split(r"(?<=[다요])\.\s*", line):
            found = [n for n in names if n in unit]
            found = [n for n in found if not any(n != m and n in m for m in found)]
            if len({names[n] for n in found}) != 1:
                continue
            brand = names[found[0]]
            for kind, rx in (("cost", COST_IN), ("sales", SALES_IN)):
                ms = list(rx.finditer(unit))
                if len(ms) == 1:
                    m = ms[0]
                    if not re.match(r"\s*(?:[~∼–-]|이상|대|내외)", unit[m.end():]):
                        yield brand, kind, m["label"], amount(m), unit
            if cells and len(cells) == len(header):
                for h, c in zip(header, cells):
                    m = CELL.match(c)
                    kind = "cost" if re.search(r"창업\s?비|투자\s?비|부담금", h) else "sales" if re.search(r"연\s?평균\s?매출|평균\s?연\s?매출|연\s?매출", h) else None
                    if m and kind:
                        yield brand, kind, h, amount(m), unit


# ---- 확인 필요 표시 ----
# ── 화면 맨 앞에 놓을 AI 문장 하나 고르기
SAY_AS = {"메가커피": ["메가MGC커피", "메가엠지씨커피"]}  # 답 본문의 다른 표기. GenRank가 같은 브랜드로 묶은 것만 적는다
WHY = re.compile(r"인지도|안정|낮은|낮아|낮고|높은|높아|높고|장점|강점|특징|추천|유명|인기|꾸준|간편|단순|효율|경쟁력|검증|수요|회전율|적합|유리|맛|바삭|담백|푸짐|신선|대표|가성비|선호|매장 수")
LOW_CLOSE = re.compile(r"(?:낮은|낮고|적은)\s*(?:연간\s*)?(?:폐점률|폐업률)|(?:폐점률|폐업률)(?:이|도|은|는)?\s*(?:매우\s*|비교적\s*)?(?:낮|(?:연간\s*)?0\.0\s*%|\d(?:\.\d)?\s*%\s*(?:대|미만))")
OWNER = re.compile(r"점주|기존\s*가맹점|운영\s*중인\s*가맹점|비슷한\s*상권의\s*점포")
OWNER_ASK = re.compile(r"물어보|인터뷰|만나|이야기해|이야기를\s*들어|들어\s*보|들어보|의견을\s*들|귀동냥|연락처를\s*받")
DAYS14 = re.compile(r"(?<!\d)14\s*일|(?<!\d)2주\s*(?:전|이상|동안|간)|숙려")
ADVISER = re.compile(r"가맹\s*거래사")
NEAR_LIST = re.compile(r"인근\s*가맹점\s*현황|(?:가까운|인근)\s*(?:가맹점\s*)?(?:10|열)\s*(?:곳|개)")


def sentences(text, count=False):
    """AI 답을 화면에 옮길 수 있는 문장 단위로 나눈다. 표는 한 줄이 한 문장이다. count=True면 세는 용도라 주소가 든 줄도 넣는다."""
    for line in text.split("\n"):
        if is_search_title(line) or not count and ("utm_" in line or "http" in strip_md(line)):
            continue
        for part in re.split(r"(?<=[다요오음됨함임]\.)\s+", clean(line)):
            if part:
                yield part


# 장부의 질문마다 놓을 AI 문장. 질문 id → 그 이야기를 한 문장인지 보는 식
TOPICS = {
    "own": re.compile(r"명의\s*변경|양도|양수|폐점률|폐업률|계약\s*유지율|생존율"),
    "quit": re.compile(r"폐점|폐업|계약\s*(?:해지|종료)|생존율"),
    "sales": re.compile(r"매출"),
    "cost": re.compile(r"창업\s*비|투자\s*비|부담금|초기\s*비용|가맹비|가맹금|소자본|소액|창업\s*자금|인테리어"),
    "near": re.compile(r"매장\s*수|가맹점\s*(?:수|\d)|점포\s*수|출점|전국\s*\d|개\s*(?:이상의\s*)?(?:매장|점포)|포화|경쟁(?!력)"),
    "supply": re.compile(r"차액\s*가맹금|필수\s*품목|물류|원재료|식자재|로열티|대량\s*구매"),
    "refee": re.compile(r"가맹비|가맹금|교육비|로열티|양도"),
    "help": re.compile(r"본사\s*(?:의\s*)?(?:지원|교육|관리)|교육|지원|매뉴얼|운영\s*시스템"),
}
TOPIC_ORDER = ("own", "sales", "cost", "supply", "near", "quit", "refee", "help")


def topic_said(rows):
    """질문마다 AI 문장 하나. rows: [(창업 질문인가, 점수, 문장 자료)]. 앞 질문에 쓴 문장은 되풀이하지 않는다. 맞는 문장이 없는 질문은 뺀다."""
    out, used = {}, set()
    for t in TOPIC_ORDER:
        ok = [r for r in rows if TOPICS[t].search(r[2]["text"]) and r[2]["text"] not in used and r[2]["text"].count(" · ") <= 3 and not re.search(r"아래 \d", r[2]["text"])]
        if ok:
            out[t] = max(ok, key=lambda r: (r[0], r[1], r[2]["week"], r[2]["text"]))[2]
            used.add(out[t]["text"])
    return out


def under_heads(text):
    """(문장, 그 문장이 딸린 제목 줄들) 목록. 가까운 제목이 앞이다. 제목은 # 줄과, 더 안쪽에 딸린 줄이 있는 목록 줄이다.
    "- 메가MGC커피 / 컴포즈커피" 아래에 "  - 폐점률 1%대 유지"가 오는 답에서 이름과 말을 잇는 데 쓴다."""
    heads = []  # (깊이, 글)
    for line in text.split("\n"):
        if not line.strip() or is_search_title(line):
            continue
        body = line.lstrip()
        mark = re.match(r"(#+)\s|[-*•]\s|\d+[.)]\s", body)
        depth = len(line) - len(body) + (0 if mark else 0.5) if not (mark and mark.group(1)) else len(mark.group(1)) - 10
        heads = [h for h in heads if h[0] < depth]
        for t in sentences(line):
            yield t, [h[1] for h in reversed(heads)]
        if mark:
            heads.append((depth, clean(line)))


def names_only(head, names):
    """브랜드 이름만 적은 제목인가. 이름과 괄호 안을 빼고 한글이 여섯 자 넘게 남으면 설명이 섞인 줄이라 쓰지 않는다."""
    left = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", head)
    for n in sorted(names, key=len, reverse=True):
        left = left.replace(n, "")
    return left != head and len(re.findall(r"[가-힣]", left)) <= 6


def low_close_said(text, names, others):
    """names로 부르는 브랜드를 '폐점률이 낮다'고 소개한 (문장, 제목). 한 문장 안에 이름이 있으면 제목은 빈 값,
    이름은 바로 위 제목에 있고 말은 그 아래 줄에 있으면 그 제목을 함께 준다. 없으면 None."""
    has = lambda t, v: any(n in t or bare(n) in bare(t) for n in v)
    for t in sentences(text):
        if LOW_CLOSE.search(t) and has(t, names):
            return t, ""
    for t, heads in under_heads(text):
        if not LOW_CLOSE.search(t) or has(t, others):
            continue
        head = next((h for h in heads if has(h, names) or has(h, others)), None)
        if head and has(head, names) and names_only(head, [*names, *others]):
            return t, head
    return None


def is_genrank(url):
    return bool(re.match(r"https?://(?:www\.)?genrank\.com(?:/|$)", url or "", re.I))


def said_score(text, name_hits, at):
    """브랜드를 권한 까닭이 담긴 문장일수록 높다. 숫자만 늘어놓은 줄, 여러 브랜드를 늘어놓은 줄, 순위 이야기는 낮다. at은 이름이 나온 자리."""
    n = len(text)
    s = 3 * min(3, len(WHY.findall(text))) - 3 * max(0, name_hits - 2)
    s -= 6 if n < 25 else 3 if n > 130 else 0
    s += 3 if at < 12 else 0
    s -= 2 if text.count(" · ") > 1 or "예:" in text or "예시" in text else 0
    s -= 5 if re.search(r"GenRank|순위|랭킹|랭크|점수|등급|상위 \d+%", text) else 0
    s -= 4 if re.search(r"별도|확인하|비교해|따져|주의|어렵|다만", text) else 0
    s -= 2 if len(re.findall(r"\d[\d,.]*", text)) > 3 else 0
    s += 1 if re.search(r"[다요]\.?$", text) else 0
    return s


def make_flags(s, c, hist, sector, same_name):
    """값을 고치지 않고 표시만 한다. level: check=값 자체가 이상해 보임, note=값은 맞을 수 있으나 해석에 주의."""
    out = []

    def add(code, level, field, text):
        out.append({"code": code, "level": level, "field": field, "text": text})

    n, sales = s["frcsCnt"], s["avrgSlsAmt"]
    p24, p23 = hist["2024"], hist["2023"]
    prev = p24 or p23
    med = sector[s["indutyMlsfcNm"]]
    if n == 0:
        had = [(y, hist[y]["frcsCnt"]) for y in ("2023", "2024") if hist[y] and hist[y]["frcsCnt"] > 0]
        if had:
            add("zero_now_had_before", "note", "stores", "2025년 자료는 가맹점 0곳이지만 " + ", ".join(f"{y}년 자료에는 {v}곳" for y, v in had) + "이 있었음")
        elif prev is None:
            add("zero_first_listed", "note", "stores", "2025년 자료에 처음 나온 브랜드이고 가맹점 0곳. 2024년 말 뒤에 연 가맹점과 직영점은 이 숫자에 없음")
        else:
            add("zero_all_years", "note", "stores", "이전 연도 자료에도 가맹점 0곳")
    elif n < 10:
        add("small_base", "note", "rates", f"가맹점 {n}곳뿐이라 비율을 계산하지 않음")
    if n >= 10 and sales == 0:
        add("sales_missing", "note", "sales", f"가맹점이 {n}곳인데 평균매출이 0으로 적힘(기재 없음으로 읽어야 함)")
    if sales > 0:
        ps = p24["avrgSlsAmt"] if p24 else 0
        if ps > 0 and (sales >= ps * 5 or sales <= ps / 5):
            add("sales_jump", "check", "sales", f"평균매출이 2024년 자료의 {sales / ps:.1f}배. 단위를 잘못 적었을 수 있음")
        elif sales >= med["sales"] * 10:
            add("sales_very_high", "note", "sales", f"평균매출이 업종 중앙값의 {sales / med['sales']:.1f}배. 대형 매장 브랜드이거나 등록 오류일 수 있음")
        elif sales <= med["sales"] * 0.2:
            add("sales_very_low", "check", "sales", f"평균매출이 업종 중앙값의 {100 * sales / med['sales']:.0f}%. 영업 기간이 짧은 매장, 다른 가게 안에서 함께 파는 매장, 등록 오류를 확인해야 함")
    if n >= 10 and sales > 0 and s["arUnitAvrgSlsAmt"] == 0:
        add("area_missing", "note", "sales_area", "면적당 매출이 0으로 적힘(기재 없음)")
    if c:
        if c["smtnAmt"] == 0:
            add("cost_missing", "check", "cost", "부담금 합계가 0으로 적힘")
        elif c["smtnAmt"] < 10000:
            add("cost_very_low", "check", "cost", f"부담금 합계가 {c['smtnAmt'] // 10}만 원으로 적힘. 시설비 등이 빠졌거나 단위를 잘못 적었을 수 있음")
        elif c["smtnAmt"] >= med["cost"] * 5:
            add("cost_very_high", "note", "cost", f"부담금 합계가 업종 중앙값의 {c['smtnAmt'] / med['cost']:.1f}배")
        if c["smtnAmt"] >= 10000 and c["jngBzmnEtcAmt"] == 0:
            add("cost_etc_zero", "check", "cost", "기타 비용(시설 등)이 0으로 적힘")
    if n >= 10 and s["nmChgCnt"] / n >= 0.3:
        add("chg_high", "note", "chg", f"가맹점 {n}곳 가운데 명의 변경 {s['nmChgCnt']}건")
    if n >= 10 and (s["ctrtEndCnt"] + s["ctrtCncltnCnt"]) / n >= 0.3:
        add("out_high", "note", "end", f"가맹점 {n}곳에 계약 종료·해지 {s['ctrtEndCnt'] + s['ctrtCncltnCnt']}건")
    implied = n - s["newFrcsRgsCnt"] + s["ctrtEndCnt"] + s["ctrtCncltnCnt"]
    if p24 and p24["frcsCnt"] == 0 and implied > 2:
        add("history_zero", "note", "history", f"2024년 자료의 가맹점이 0으로 적혔으나 2025년 신규·종료 수로 되짚으면 약 {implied}곳. 0을 기재 없음으로 읽어야 함")
    elif p24 and p24["frcsCnt"] > 0 and abs(implied - p24["frcsCnt"]) > max(3, 0.05 * p24["frcsCnt"]):
        add("flow_mismatch", "check", "history", f"2025년 신규·종료 수로 되짚은 전년 가맹점({implied}곳)이 2024년 자료({p24['frcsCnt']}곳)와 다름")
    if p23 and p24 and p23["frcsCnt"] == 0 and p24["frcsCnt"] > 0 and p24["frcsCnt"] - p24["newFrcsRgsCnt"] > 2:
        add("history_zero_2023", "note", "history", "2023년 자료의 가맹점이 0으로 적혔으나 2024년 신규 수보다 가맹점이 많음. 0을 기재 없음으로 읽어야 함")
    if same_name:
        add("same_name_corps", "note", "corp", "같은 이름으로 다른 법인도 등록: " + ", ".join(f"{x['corpNm']} {x['frcsCnt']}곳" for x in same_name))
    if any(h and corp_key(h["corpNm"]) != corp_key(s["corpNm"]) for h in (p23, p24)):
        add("corp_changed", "note", "history", "이전 연도 자료와 법인명이 다름(이름이 같은 유일한 브랜드라 이어 붙임)")
    return out


def problems(weeks, latest_run, per_week, old=None):
    """받은 답에 빈 곳이 있으면 까닭을 적은 목록을 준다. 하나라도 있으면 자료를 묶지 않아 전 주의 사이트가 그대로 남는다.
    weeks: 답이 있는 측정 주, latest_run: GenRank가 끝냈다고 알린 가장 최근 주, per_week: 주 → 창업 질문 답 수, old: 지금 있는 brands.json"""
    if not weeks:
        return ["받은 답이 하나도 없습니다"]
    out, day = [], date.fromisoformat(weeks[0])
    while day.isoformat() < max(weeks[-1], latest_run or ""):
        day += timedelta(days=7)
        if day.isoformat() not in weeks:
            out.append(f"{day} 주의 답이 없습니다")
    out += [f"{w} 주에 창업 질문의 답이 0편입니다" for w in weeks if not per_week.get(w)]
    for w in (old or {}).get("facts", {}).get("weeks", []):
        if per_week.get(w["week"], 0) < w["answers"]:
            out.append(f"{w['week']} 주의 창업 질문 답이 {w['answers']}편에서 {per_week.get(w['week'], 0)}편으로 줄었습니다")
    return out


def main():
    raw = {y: load(f"stores_{y}.json") for y in YEARS}
    stores = {y: by_name(eatout(raw[y])) for y in YEARS}
    costs = {(x["brandNm"], x["corpNm"]): x for x in sorted(eatout(load("startup_cost_2025.json")), key=lambda r: r["smtnAmt"])}
    cur = eatout(raw["2025"])
    index = defaultdict(list)  # 기호를 뺀 이름 → 2025년 외식 행들
    for r in cur:
        index[norm(r["brandNm"])].append(r)

    def cost_of(r):
        return costs.get((r["brandNm"], r["corpNm"]))

    def find(name):
        """GenRank 이름 → (공정위 행, 같은 이름의 다른 법인 행들, 방법)"""
        alias = ALIAS.get(name)
        cand = stores["2025"].get(alias, []) if alias else index.get(norm(name), [])
        if alias and not cand:
            raise SystemExit(f"ALIAS 대상이 2025년 자료에 없음: {name} -> {alias}")
        if not cand:
            return None, [], None
        best = max(cand, key=lambda r: r["frcsCnt"])
        return best, [r for r in cand if r is not best and r["frcsCnt"] > 0], "alias" if alias else "exact"

    # ---- AI 답 읽기 ----
    questions = json.loads((GR / "questions.json").read_text(encoding="utf-8"))["questions"]
    models, answers, asked = {}, [], defaultdict(set)  # asked: (질문, 주) → 물어본 AI(답이 비어 있던 것 포함)
    for q in questions:
        for f in sorted((GR / "results" / q["slug"]).glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            for m in d["models"]:
                models[m["model_id"]] = m["name"]
            for r in d["responses"]:
                asked[q["slug"], d["week_start"]].add(models[r["model_id"]])
                if r["status"] == "ok":
                    answers.append({"q": q["slug"], "week": d["week_start"], "model": models[r["model_id"]], "text": r["response_text"],
                                    "names": {e["name"]: e["slug"] for e in r["entities"]}, "cites": r["citations"], "keys": set()})
    weeks = sorted({a["week"] for a in answers})
    n_by_q = Counter(a["q"] for a in answers)
    startup = [a for a in answers if a["q"] == STARTUP_Q]
    n_ans = len(startup)
    runs = [r["week_start"] for r in json.loads((GR / "runs.json").read_text(encoding="utf-8"))["runs"] if r["status"] == "completed" and r["scope"] == "national"]
    was = ROOT / "data" / "brands.json"
    wrong = problems(weeks, max(runs, default=""), Counter(a["week"] for a in startup), json.loads(was.read_text(encoding="utf-8")) if was.exists() else None)
    if not any(q["slug"] == STARTUP_Q for q in questions):
        wrong.append(f"질문 목록에 창업 질문({STARTUP_Q})이 없습니다")
    if wrong:
        sys.exit("자료를 묶지 않고 멈춥니다. data/brands.json은 그대로입니다.\n- " + "\n- ".join(wrong))
    ranking = json.loads((GR / "rankings.json").read_text(encoding="utf-8"))
    if ranking["week_start"] != weeks[-1]:
        sys.exit(f"순위의 주({ranking['week_start']})와 답의 주({weeks[-1]})가 다릅니다. fetch_genrank.py를 다시 실행하세요.")
    rank_of = {r["slug"]: r["rank"] for r in ranking["rankings"]}

    # ---- 엔티티를 브랜드로 묶기 ----
    ent, found = {}, {}  # key → 누적, GenRank 이름 → 공정위 행
    for i, a in enumerate(answers):
        for name, slug in a["names"].items():
            if name not in found:
                found[name] = find(name)
            row = found[name][0]
            key = ("ftc", row["brandNm"], row["corpNm"]) if row else ("none", SAME_UNMATCHED.get(name, name))
            b = ent.setdefault(key, {"ans": [], "names": defaultdict(lambda: [0, 0, slug])})
            a["keys"].add(key)
            b["names"][name][0] += a["q"] == STARTUP_Q
            b["names"][name][1] += 1
        for key in a["keys"]:
            ent[key]["ans"].append(i)

    # ---- 업종 요약 ----
    by_sector = defaultdict(list)
    for s in cur:
        by_sector[s["indutyMlsfcNm"]].append(s)
    sector, pools = {}, {}
    for name, rows in by_sector.items():
        big = [r for r in rows if r["frcsCnt"] >= 10]
        sales = [r["avrgSlsAmt"] for r in rows if r["avrgSlsAmt"] > 0]
        cost = [cost_of(r)["smtnAmt"] for r in rows if cost_of(r) and cost_of(r)["smtnAmt"] > 0]
        pools[name] = {
            "stores": [r["frcsCnt"] for r in big], "sales": [r["avrgSlsAmt"] for r in big if r["avrgSlsAmt"] > 0],
            "cost": [cost_of(r)["smtnAmt"] for r in big if cost_of(r) and cost_of(r)["smtnAmt"] > 0],
            "chg": [r["nmChgCnt"] / r["frcsCnt"] for r in big], "out": [rates(r)["out"] for r in big],
        }
        sector[name] = {
            "brands": len(rows), "brands10": len(big), "sales": median(sales), "cost": median(cost),
            "chg": median(pools[name]["chg"]), "out": median(pools[name]["out"]),
            "zero": sum(r["frcsCnt"] == 0 for r in rows), "pool": {k: len(v) for k, v in pools[name].items()},
        }

    # ---- 브랜드별 ----
    brands, unmatched = [], []
    all_years = {y: by_name(raw[y]) for y in YEARS}
    for key, b in ent.items():
        mine = [answers[i] for i in b["ans"]]
        q = Counter(a["q"] for a in mine)
        # 대표 이름: 공정위 이름과 그대로 맞는 것(오타를 피하려고) → 많이 나온 것 → 괄호 없는 것 → 긴 것
        rep = max(b["names"], key=lambda n: (n not in ALIAS and n not in SAME_UNMATCHED, b["names"][n][1], b["names"][n][0], "(" not in n, len(n)))
        others = [{"name": n, "slug": v[2], "mentions": v[1]} for n, v in sorted(b["names"].items(), key=lambda x: -x[1][1]) if n != rep]
        base = {"slug": b["names"][rep][2], "name": rep, "startup": q[STARTUP_Q], "mentions": len(mine)}
        if key[0] == "none":
            u = {"name": rep, "slug": base["slug"], "mentions": len(mine), "startup": q[STARTUP_Q], "aliases": others, "reason": "no_match", "seen": []}
            for y in YEARS:
                pool = [r for r in raw[y] if norm(r["brandNm"]) == norm(rep) or (rep in PRIOR_ALIAS and r["brandNm"] == PRIOR_ALIAS[rep])]
                u["seen"] += [{"yr": y, "ftc_name": r["brandNm"], "corp": r["corpNm"], "category": r["indutyLclasNm"], "stores": r["frcsCnt"]} for r in pool if r["frcsCnt"] > 0]
            if any(x["category"] != "외식" and x["yr"] == "2025" for x in u["seen"]):
                u["reason"] = "other_category"
            elif any(x["category"] == "외식" for x in u["seen"]):
                u["reason"] = "not_in_2025"
            unmatched.append(u)
            continue

        s, same_name, _ = found[rep]
        c = cost_of(s)
        sec = s["indutyMlsfcNm"]
        hist = {y: s if y == "2025" else history_row(stores[y], s["brandNm"], s["corpNm"]) for y in YEARS}
        r = rates(s)
        quotes = []
        for a in mine:
            if a["q"] != STARTUP_Q:
                continue
            # 이 브랜드를 말한 줄 가운데 금액이 든 줄을 먼저 고른다.
            names = [n for n in b["names"] if n in a["names"]]
            lines = [clean(x) for x in a["text"].split("\n") if any(n in x or bare(n) in bare(x) for n in names) and not is_search_title(x)]
            lines = [x for x in lines if len(x) > len(rep) + 12]
            lines.sort(key=lambda x: 0 if MONEY.search(x) else 1)
            if lines:
                quotes.append({"model": a["model"], "week": a["week"], "text": lines[0][:240], "money": bool(MONEY.search(lines[0][:240]))})

        # 권한 까닭이 담긴 문장. 창업 질문 답을 먼저 쓰고, 없으면 소비자 질문 답에서 고른다.
        said, pool = [], []
        for a in mine:
            names = [n for n in b["names"] if n in a["names"]] + SAY_AS.get(rep, [])
            others_in = [bare(n) for n in a["names"] if n not in b["names"]]
            best = None
            for t in sentences(a["text"]):
                if len(t) > 220 or not any(n in t or bare(n) in bare(t) for n in names):
                    continue
                sc = said_score(t, 1 + sum(o in bare(t) for o in others_in if len(o) > 1), min(bare(t).find(bare(n)) % 999 for n in names))
                if sum(o in bare(t) for o in others_in if len(o) > 1) <= 2:
                    pool.append((a["q"] == STARTUP_Q, sc, {"q": a["q"], "model": a["model"], "week": a["week"], "text": t}))
                if best is None or sc > best[0]:
                    best = (sc, t)
            if best:
                said.append({"q": a["q"], "model": a["model"], "week": a["week"], "text": best[1], "score": best[0]})
        said.sort(key=lambda x: (x["q"] == STARTUP_Q, x["score"], x["week"]), reverse=True)
        said = [x for i, x in enumerate(said) if x["text"] not in [y["text"] for y in said[:i]]][:4]

        def domains(rows):
            cnt, kind = Counter(), {}
            for a in rows:
                for ci in {ci["domain"]: ci for ci in a["cites"]}.values():
                    cnt[ci["domain"]] += 1
                    kind[ci["domain"]] = kind_of(ci)
            return [{"domain": d, "kind": kind[d], "answers": n} for d, n in sorted(cnt.items(), key=lambda x: (-x[1], x[0]))[:5]]

        titled = {}
        for a in mine:
            for ci in a["cites"]:
                if any(n in (ci["title"] or "") for n in b["names"]):
                    titled.setdefault(ci["url"], {"domain": ci["domain"], "title": ci["title"], "url": ci["url"], "kind": kind_of(ci), "week": a["week"], "model": a["model"]})
        n23, n24, n25 = (hist[y]["frcsCnt"] if hist[y] else None for y in YEARS)
        v24, v25 = (hist[y]["avrgSlsAmt"] if hist[y] else None for y in YEARS[1:])
        flags = make_flags(s, c, hist, sector, same_name)
        off = [a for a in mine if any(OFFICIAL.get(ci["domain"]) == s["brandNm"] for ci in a["cites"])]
        p = pools[sec]
        brands.append({
            **base, "rank": min((rank_of[x] for x in [base["slug"], *(o["slug"] for o in others)] if x in rank_of), default=None), "ftc_name": s["brandNm"], "corp": s["corpNm"], "sector": sec, "q": dict(q),
            "first_week": min(a["week"] for a in mine), "last_week": max(a["week"] for a in mine),
            "stores": s["frcsCnt"], "new": s["newFrcsRgsCnt"], "end": s["ctrtEndCnt"], "cancel": s["ctrtCncltnCnt"],
            "chg": s["nmChgCnt"], "sales": s["avrgSlsAmt"], "sales_area": s["arUnitAvrgSlsAmt"],
            "rates": r,
            "history": [{"yr": y, "stores": hist[y]["frcsCnt"] if hist[y] else None, "sales": hist[y]["avrgSlsAmt"] if hist[y] else None} for y in YEARS],
            "cost": None if not c else {"join": c["jngBzmnJngAmt"], "edu": c["jngBzmnEduAmt"], "deposit": c["jngBzmnAssrncAmt"], "etc": c["jngBzmnEtcAmt"], "total": c["smtnAmt"]},
            "quotes": sorted(quotes, key=lambda x: (not x["money"], x["week"]))[:4], "quotes_total": len(quotes),
            # 아래는 추가 필드
            "said": said, "topics": topic_said(pool), "latest_models": sorted({a["model"] for a in mine if a["week"] == weeks[-1]}),
            "aliases": others, "match": "alias" if rep in ALIAS else "exact",
            "flags": flags, "needs_check": any(f["level"] == "check" for f in flags),
            "by_model": {m: {"startup": sum(a["model"] == m and a["q"] == STARTUP_Q for a in mine), "all": sum(a["model"] == m for a in mine)} for m in sorted({a["model"] for a in mine})},
            "by_week": [{"week": w, "startup": sum(a["week"] == w and a["q"] == STARTUP_Q for a in mine), "all": sum(a["week"] == w for a in mine)} for w in weeks],
            "sources": domains([a for a in mine if a["q"] == STARTUP_Q]), "sources_all": domains(mine),
            "cited_pages": list(titled.values())[:5], "official_cited": len(off),
            "pct": {
                "stores": pctile(s["frcsCnt"], p["stores"]) if r else None,
                "sales": pctile(s["avrgSlsAmt"], p["sales"]) if r and s["avrgSlsAmt"] else None,
                "cost": pctile(c["smtnAmt"], p["cost"]) if r and c and c["smtnAmt"] else None,
                "chg": pctile(r["chg"], p["chg"]) if r else None, "out": pctile(r["out"], p["out"]) if r else None,
            },
            "change": {
                "stores_1y": n25 - n24 if n24 else None, "stores_1y_rate": n25 / n24 - 1 if n24 else None,
                "stores_2y": n25 - n23 if n23 else None, "stores_2y_rate": n25 / n23 - 1 if n23 else None,
                "sales_1y_rate": v25 / v24 - 1 if v24 and v25 else None,
                "falling_2y": bool(n23 and n24 and n23 > n24 > n25),
            },
        })
    brands.sort(key=lambda x: (-x["startup"], -x["mentions"], x["name"]))
    unmatched.sort(key=lambda x: (-x["mentions"], x["name"]))

    # ---- 사실 ----
    rec = [b for b in brands if b["startup"] > 0]
    rec10 = [b for b in rec if b["rates"]]
    all10 = [r for r in cur if r["frcsCnt"] >= 10]
    texts = [a["text"] for a in startup]
    facts = {
        "startup_answers": n_ans,
        "startup_brands_named": len(rec) + sum(1 for u in unmatched if u["startup"] > 0),
        "startup_brands_matched": len(rec),
        "rec_zero_stores": [{"name": b["name"], "slug": b["slug"], "startup": b["startup"]} for b in rec if b["stores"] == 0],
        "rec_under10": sum(1 for b in rec if 0 < b["stores"] < 10),
        "rec_no_sales": sum(1 for b in rec if b["sales"] == 0),
        "rec_chg_median": median(b["rates"]["chg"] for b in rec10), "rec_out_median": median(b["rates"]["out"] for b in rec10),
        "rec10": len(rec10), "all10": len(all10),
        "all_chg_median": median(rates(r)["chg"] for r in all10),
        "all_out_median": median(rates(r)["out"] for r in all10),
        # 극단값(등록 오류로 보이는 값)을 피하려고 5편 이상의 답에 나온 브랜드 안에서만 최소·최대를 고른다.
        "rec_cost_min": min((b for b in rec if b["startup"] >= 5 and b["cost"] and b["cost"]["total"] > 0), key=lambda b: b["cost"]["total"])["name"],
        "rec_cost_max": max((b for b in rec if b["startup"] >= 5 and b["cost"]), key=lambda b: b["cost"]["total"])["name"],
        "terms": [{"label": lab, "count": sum(1 for t in texts if re.search(pat, t))} for lab, pat in TERMS],
        "money_answers": sum(1 for t in texts if MONEY.search(t)),
    }

    # (1) 같은 규모대끼리 비교
    rec_ids = {(b["ftc_name"], b["corp"]) for b in rec10}
    size = []
    ranks = {"chg": [], "out": []}
    for lo, hi in BANDS:
        rest = [rates(r) for r in all10 if lo <= r["frcsCnt"] < hi and (r["brandNm"], r["corpNm"]) not in rec_ids]
        mine = [b["rates"] for b in rec10 if lo <= b["stores"] < hi]
        size.append({"min": lo, "max": None if hi >= 10 ** 9 else hi - 1, "rec": len(mine), "rest": len(rest),
                     **{f"{who}_{k}": median(x[k] for x in v) for k in ("chg", "out") for who, v in (("rec", mine), ("rest", rest))}})
        for k in ranks:
            ranks[k] += [pctile(x[k], [y[k] for y in rest]) for x in mine if len(rest) >= 10]
    facts["size_matched"] = {
        "bands": size,
        # 추천 브랜드가 같은 규모대의 추천받지 않은 브랜드 가운데 몇 번째(백분위)인지의 중앙값. 50이면 차이 없음
        "chg_rank_median": median(ranks["chg"]), "out_rank_median": median(ranks["out"]), "n": len(ranks["chg"]),
        "chg_above_half": sum(x > 50 for x in ranks["chg"]), "out_above_half": sum(x > 50 for x in ranks["out"]),
    }

    # (2) 출처와 추천의 연결: 그 출처를 인용한 답과 인용하지 않은 답에서 브랜드가 나온 편수
    def link(label, brand_name, test):
        key = next(k for k in ent if k[0] == "ftc" and k[1] == brand_name)
        b = next(x for x in brands if x["ftc_name"] == brand_name)
        a1 = [a for a in startup if any(test(c) for c in a["cites"])]
        a0 = [a for a in startup if a not in a1]
        per = []
        for m in sorted({a["model"] for a in startup}):
            x1, x0 = [a for a in a1 if a["model"] == m], [a for a in a0 if a["model"] == m]
            per.append({"model": m, "cited": len(x1), "cited_named": sum(key in a["keys"] for a in x1), "not_cited": len(x0), "not_cited_named": sum(key in a["keys"] for a in x0)})
        return {"source": label, "brand": b["name"], "slug": b["slug"], "stores": b["stores"], "cited": len(a1), "cited_named": sum(key in a["keys"] for a in a1),
                "not_cited": len(a0), "not_cited_named": sum(key in a["keys"] for a in a0), "by_model": per}

    facts["source_links"] = [
        link("창업도 인기 순위 글", "순대고집", is_changupdo),
        link("한솥 본사 창업 사이트(franchise.hsd.co.kr)", "한솥", lambda c: c["domain"] == "franchise.hsd.co.kr"),
        link("외식프랜차이즈진흥원 '가맹하고 싶은 프랜차이즈'(ffa.or.kr)", "153구포국수", lambda c: c["domain"] == "ffa.or.kr"),
    ]

    # (3) 인용 출처의 성격
    kinds_a, kinds_c, doms = Counter(), Counter(), Counter()
    for a in startup:
        kinds_a.update({kind_of(c) for c in a["cites"]})
        kinds_c.update(kind_of(c) for c in a["cites"])
        doms.update({c["domain"] for c in a["cites"]})
    facts["sources"] = {
        "answers": n_ans, "citations": sum(kinds_c.values()), "domains": len(doms),
        "kinds": [{"kind": k, "answers": kinds_a[k], "citations": n} for k, n in kinds_c.most_common()],
        "top": [{"domain": d, "answers": n} for d, n in sorted(doms.items(), key=lambda x: (-x[1], x[0]))[:15]],
        "ftc_disclosure_answers": doms["franchise.ftc.go.kr"],
        "ftc_url_in_text_answers": sum("franchise.ftc.go.kr" in a["text"] for a in startup),
        "ftc_any_answers": sum(any(c["domain"].endswith("ftc.go.kr") for c in a["cites"]) for a in startup),
    }

    # (4) AI 종류별 차이와 주별 변화
    by_cell = {(a["model"], a["week"]): a["keys"] for a in startup}
    m_names = sorted({a["model"] for a in startup})
    union = {m: set().union(*(k for (mm, _), k in by_cell.items() if mm == m)) for m in m_names}
    seen_by = Counter(k for u in union.values() for k in u)
    in_ans = Counter(k for a in startup for k in a["keys"])

    def jac(x, y):
        return len(x & y) / len(x | y) if x | y else None

    cross = [jac(by_cell[m1, w], by_cell[m2, w]) for w in weeks for m1, m2 in combinations(m_names, 2) if (m1, w) in by_cell and (m2, w) in by_cell]
    follow = {m: [jac(by_cell[m, w1], by_cell[m, w2]) for w1, w2 in zip(weeks, weeks[1:]) if (m, w1) in by_cell and (m, w2) in by_cell] for m in m_names}
    cross, follow = [x for x in cross if x is not None], {m: [x for x in v if x is not None] for m, v in follow.items()}
    flat = [x for v in follow.values() for x in v]
    label_of = {("ftc", b["ftc_name"], b["corp"]): b["name"] for b in brands}
    facts["models"] = {
        "brands": len(in_ans), "one_model_only": sum(v == 1 for v in seen_by.values()), "one_answer_only": sum(v == 1 for v in in_ans.values()),
        "in_half_of_answers": [label_of.get(k, k[1]) for k, v in in_ans.most_common() if v >= n_ans / 2],
        "same_week_overlap_mean": st.mean(cross), "same_week_pairs": len(cross), "same_week_zero_pairs": sum(x == 0 for x in cross),
        "next_week_overlap_mean": st.mean(flat), "next_week_pairs": len(flat),
        "per_model": [{"model": m, "answers": sum(a["model"] == m for a in startup), "brands": len(union[m]),
                       "brands_per_answer": st.mean(len(a["keys"]) for a in startup if a["model"] == m),
                       "only_here": sum(seen_by[k] == 1 for k in union[m]),
                       "next_week_overlap": st.mean(follow[m]) if follow[m] else None,
                       "top": [{"name": label_of.get(k, k[1]), "answers": n} for k, n in sorted(Counter(k for a in startup if a["model"] == m for k in a["keys"]).items(), key=lambda x: (-x[1], x[0][1]))[:5]]} for m in m_names],
    }
    facts["weeks"] = [{"week": w, "answers": sum(a["week"] == w for a in startup), "brands": len(set().union(*(a["keys"] for a in startup if a["week"] == w))),
                       "new_brands": len({k for a in startup if a["week"] == w for k in a["keys"]} - {k for a in startup if a["week"] < w for k in a["keys"]})} for w in weeks]

    # (5) AI가 말한 금액과 정보공개서 금액
    b_of = {(b["ftc_name"], b["corp"]): b for b in brands}
    checks, done = [], set()
    for i, a in enumerate(startup):
        names = {v: ("ftc", found[n][0]["brandNm"], found[n][0]["corpNm"]) for n in found if found[n][0] for v in (n, bare(n))}
        for key, kind, label, val, unit in money_claims(a["text"], names):
            b = b_of[key[1:]]
            monthly = kind == "sales" and "월" in label
            ai = val * 12 if monthly else val
            ftc = b["sales"] if kind == "sales" else b["cost"]["total"] if b["cost"] else 0
            if not ftc or (i, key, kind, val) in done:
                continue
            done.add((i, key, kind, val))
            checks.append({"name": b["name"], "slug": b["slug"], "kind": kind, "label": label, "monthly": monthly, "ai": round(ai), "ftc": ftc, "ratio": round(ai / ftc, 3),
                           "model": a["model"], "week": a["week"], "text": unit[:240]})
    cost_c, sales_c = [x for x in checks if x["kind"] == "cost"], [x for x in checks if x["kind"] == "sales"]
    spread = defaultdict(set)
    for x in cost_c:
        spread[x["name"]].add(x["ai"])

    def summary(v):
        return {"n": len(v), "answers": len({(x["model"], x["week"]) for x in v}), "brands": len({x["name"] for x in v}),
                "same": sum(abs(x["ratio"] - 1) <= 0.01 for x in v), "higher10": sum(x["ratio"] > 1.1 for x in v), "lower10": sum(x["ratio"] < 0.9 for x in v),
                "ratio_median": median(x["ratio"] for x in v)}

    facts["money_checks"] = {
        "cost": summary(cost_c), "sales": summary(sales_c), "rows": checks,
        # '총 투자비용'이라고 부른 금액과 '창업비용·부담금'이라고 부른 금액을 나눠 본다
        "cost_total_invest": summary([x for x in cost_c if "투자" in x["label"]]), "cost_startup": summary([x for x in cost_c if "투자" not in x["label"]]),
        "cost_two_values": [{"name": n, "min": min(v), "max": max(v), "ftc": next(x["ftc"] for x in cost_c if x["name"] == n)} for n, v in sorted(spread.items()) if max(v) > min(v) * 1.1],
    }

    # (6) 가맹점이 줄어든 추천 브랜드
    clean_h = [b for b in rec if b["change"]["stores_1y"] is not None and b["stores"] > 0 and not any(f["code"] in ("flow_mismatch", "history_zero") for f in b["flags"])]
    both = [b for b in clean_h if b["change"]["stores_2y"] is not None]
    rest_h = []
    for r in all10:
        h = history_row(stores["2024"], r["brandNm"], r["corpNm"])
        if h and h["frcsCnt"] > 0 and (r["brandNm"], r["corpNm"]) not in rec_ids:
            rest_h.append(r["frcsCnt"] - h["frcsCnt"])
    big_h = [b for b in clean_h if b["stores"] >= 10]
    facts["shrinking"] = {
        "rec_compared_1y": len(big_h), "rec_down_1y": sum(b["change"]["stores_1y"] < 0 for b in big_h),
        "rest_compared_1y": len(rest_h), "rest_down_1y": sum(x < 0 for x in rest_h),
        "rec_compared_2y": len(both), "rec_falling_2y": sum(b["change"]["falling_2y"] for b in both),
        "list": [{"name": b["name"], "slug": b["slug"], "startup": b["startup"], "stores": [h["stores"] for h in b["history"]], "rate_2y": b["change"]["stores_2y_rate"]}
                 for b in sorted((b for b in both if b["change"]["falling_2y"]), key=lambda b: b["change"]["stores_2y_rate"])],
    }
    # (7) 2025년 자료에 없는 추천 브랜드
    facts["rec_not_in_2025"] = [{k: u[k] for k in ("name", "slug", "startup", "reason", "seen")} for u in unmatched if u["startup"] > 0]

    # (8) 답 원문이 정보공개서 자료와 어긋나거나 등록 오류로 보이는 값을 그대로 옮긴 곳
    odd = []
    for b in brands:
        jump = any(f["code"] == "sales_jump" for f in b["flags"])
        for a in startup:
            for line in re.split(r"\n|(?<=[다요])\.\s", a["text"]):
                hit = next((n for n in [b["name"]] + [x["name"] for x in b["aliases"]] if n in line), None)
                if not hit:
                    continue
                near = strip_md(line).replace("\\", "")
                near = near[max(0, near.find(hit) - 60):near.find(hit) + 70]
                eok, man = f"{int(b['sales'] / 12 / 10000) / 10}억", f"{round(b['sales'] / 12 / 10):,}만"
                if jump and (eok in near or man in near):
                    odd.append({"type": "suspect_sales_repeated", "name": b["name"], "slug": b["slug"], "model": a["model"], "week": a["week"], "text": near,
                                "ftc_sales": b["sales"], "ftc_sales_prev": b["history"][1]["sales"], "stores": b["stores"]})
                elif b["stores"] == 0 and re.search(r"가맹점\s?수가\s?(?:탄탄|많)", near):
                    odd.append({"type": "zero_store_called_solid", "name": b["name"], "slug": b["slug"], "model": a["model"], "week": a["week"], "text": clean(near), "stores": 0})
    facts["odd_claims"] = odd

    # (9) AI 가짓수
    def ok_models(slug, w):
        return sorted({a["model"] for a in answers if a["q"] == slug and a["week"] == w})

    cells = {q["slug"]: [{"week": w, "asked": len(asked[q["slug"], w]), "answered": len(ok_models(q["slug"], w)),
                          "no_answer": sorted(asked[q["slug"], w] - set(ok_models(q["slug"], w)))} for w in weeks if (q["slug"], w) in asked] for q in questions}
    facts["ai_counts"] = {
        "total": len({a["model"] for a in answers}), "startup_total": len(m_names),
        "startup_latest": len(ok_models(STARTUP_Q, max(weeks))), "startup_latest_models": ok_models(STARTUP_Q, max(weeks)),
        "min": min(c["answered"] for v in cells.values() for c in v), "max": max(c["answered"] for v in cells.values() for c in v),
        "by_question": cells,
        "active": [{"model": m, "first_week": min(a["week"] for a in answers if a["model"] == m), "last_week": max(a["week"] for a in answers if a["model"] == m)} for m in sorted({a["model"] for a in answers})],
    }

    # (9-2) "폐점률이 낮다"고 말한 브랜드와, 점주에게 물어보라고 한 답
    low = []
    for b in rec:
        names = [b["name"]] + [x["name"] for x in b["aliases"]] + SAY_AS.get(b["name"], [])
        for a in startup:
            if not any(b["name"] == label_of.get(k) for k in a["keys"]):
                continue
            others = [n for n in a["names"] if n not in names] + [x for k, v in SAY_AS.items() if k != b["name"] for x in v]
            hit = low_close_said(a["text"], names, others)
            if hit:
                low.append({"name": b["name"], "slug": b["slug"], "model": a["model"], "week": a["week"], "text": hit[0], "head": hit[1]})
    facts["low_close_claims"] = low
    ask, near = [], []
    for a in startup:
        t = next((t for t in sentences(a["text"], True) if OWNER.search(t) and OWNER_ASK.search(t)), None)
        if t:
            ask.append({"model": a["model"], "week": a["week"], "text": t})
        t = next((t for t in sentences(a["text"], True) if NEAR_LIST.search(t)), None)
        if t:
            near.append({"model": a["model"], "week": a["week"], "text": t})
    facts["owner_advice"] = {"answers": n_ans, "ask": len(ask), "ask_rows": ask, "list": len(near), "list_rows": near,
                             "by_model": [{"model": m, "answers": sum(a["model"] == m for a in startup), "ask": sum(x["model"] == m for x in ask)} for m in m_names],
                             # AI마다 주별로: 답이 없으면 "", 답했으면 none / ask(점주에게 물어보라) / list(번호가 적힌 문서를 말함)
                             "grid": [{"model": m, "weeks": ["" if (m, w) not in by_cell else "list" if (m, w) in {(x["model"], x["week"]) for x in near} else "ask" if (m, w) in {(x["model"], x["week"]) for x in ask} else "none" for w in weeks]} for m in m_names]}
    facts["topics"] = {t: sum(any(rx.search(s) for s in sentences(a["text"], True)) for a in startup) for t, rx in TOPICS.items()}  # 창업 답 가운데 그 이야기를 한 답의 수
    facts["latest_models"] = sorted({a["model"] for a in answers if a["week"] == weeks[-1]})
    # (9-3) 답이 단 출처 가운데 GenRank 주소. AI가 AI 답을 모은 순위를 근거로 든 답이다
    loop = [a for a in answers if any(is_genrank(c["url"]) for c in a["cites"])]
    facts["genrank_cited"] = {
        "answers": len(answers), "cited": len(loop),
        "by_model": [{"model": m, "answers": sum(a["model"] == m for a in answers), "cited": sum(a["model"] == m for a in loop)} for m in sorted({a["model"] for a in answers})],
        "by_week": [{"week": w, "cited": sum(a["week"] == w for a in loop), "of": sum(a["week"] == w and a["model"] in {x["model"] for x in loop} for a in answers)} for w in weeks],
        "startup_weeks": sorted({a["week"] for a in loop if a["q"] == STARTUP_Q}),
        "rows": [{"q": a["q"], "week": a["week"], "model": a["model"], "url": next(c["url"] for c in a["cites"] if is_genrank(c["url"])),
                  "title": next(c["title"] for c in a["cites"] if is_genrank(c["url"]))} for a in sorted(loop, key=lambda a: (a["week"], a["q"]))],
    }
    # (9-4) 창업 답에서 계약 전 14일과 가맹거래사를 말한 답. 검색 결과 제목 줄은 빼고 센다
    facts["before_contract"] = {k: [{"model": a["model"], "week": a["week"], "text": t} for a in startup if (t := next((t for t in sentences(a["text"], True) if rx.search(t)), None))]
                                for k, rx in (("days14", DAYS14), ("adviser", ADVISER))}
    # 답에 나온 브랜드를 더한 값. 규모가 큰 브랜드의 몫이 크다
    facts["turnover"] = {"brands": len(rec), **{k: sum(b[k] for b in rec) for k in ("stores", "new", "end", "cancel", "chg")},
                         "top_chg": [{"name": b["name"], "slug": b["slug"], "chg": b["chg"]} for b in sorted(rec, key=lambda b: -b["chg"])[:5]]}

    # (10) 확인 필요 표시 요약
    fl = Counter(f["code"] for b in brands for f in b["flags"])
    facts["flags"] = {"brands": len(brands), "needs_check": sum(b["needs_check"] for b in brands), "any": sum(bool(b["flags"]) for b in brands),
                      "startup_needs_check": sum(b["needs_check"] for b in rec), "codes": dict(fl.most_common())}
    zero = {(b["ftc_name"], b["corp"]) for b in rec if b["stores"] == 0}
    facts["all_zero_stores"] = sum(r["frcsCnt"] == 0 for r in cur)
    facts["zero_store_answers"] = sum(any(k[0] == "ftc" and k[1:] in zero for k in a["keys"]) for a in startup)

    out = {
        "weeks": weeks, "latest_week": max(weeks), "ftc_year": "2025", "ftc_basis": "2024년 말",
        "models": sorted(set(models.values())), "ranking": {"week": ranking["week_start"], "listed": len(ranking["rankings"]), "total": ranking["total"]},
        "questions": [{"slug": q["slug"], "text": q["text"], "answers": n_by_q[q["slug"]],
                       "brands": len({k for a in answers if a["q"] == q["slug"] for k in a["keys"]}),
                       "top": [{"name": label_of.get(k, k[1]), "linked": k[0] == "ftc", "answers": n} for k, n in sorted(Counter(k for a in answers if a["q"] == q["slug"] for k in a["keys"]).items(), key=lambda x: (-x[1], x[0][1]))[:10]]} for q in questions],
        "model_answers": {m: {"startup": sum(a["model"] == m for a in startup), "all": sum(a["model"] == m for a in answers)} for m in sorted(set(models.values()))},
        "category": {"key": "services-restaurant-brands", "name": "외식 프랜차이즈"},
        "ftc_eatout_brands": len(cur), "facts": facts, "sector": sector, "brands": brands, "unmatched": unmatched,
    }
    (ROOT / "data" / "brands.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"브랜드 {len(ent)}개 중 연결 {len(brands)}개, 미연결 {len(unmatched)}개 / 창업 질문 답 {n_ans}편, 연결된 창업 추천 브랜드 {len(rec)}개")
    print("미연결 상위:", [(u["name"], u["mentions"]) for u in unmatched[:15]])
    print("확인 필요:", facts["flags"])


if __name__ == "__main__":
    main()
