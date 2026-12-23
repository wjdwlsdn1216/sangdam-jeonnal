"""만들어진 site/를 배포 전에 검사한다. 실패가 하나라도 있으면 종료 코드 1.

쓰는 법: python scripts/check_site.py [--release]
- SITE_URL·BASE 환경 변수는 build_site.py를 돌릴 때와 같게 준다. 없으면 만들어진 첫 화면에서 읽는다.
- 배포 주소 없이 만든 사이트는 sitemap·canonical 검사를 건너뛴다. --release를 주면 건너뛰지 않고 실패로 센다.
"""
import argparse
import html
import json
import os
import re
import sys
from collections import Counter
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
GENRANK = "https://www.genrank.com"
PRIVATE = {"call/index.html", "note/index.html"}  # 이 기기의 기록을 보는 화면. sitemap에 있으면 안 된다
BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한"]
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\uFE0F]")
# 키 모양: GenRank 키, 공공데이터포털 키(hex 64자 또는 base64 88자), 주소에 붙은 serviceKey 값
SECRET = re.compile(r"grk_[A-Za-z0-9_\-]{8,}|(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])|[A-Za-z0-9+/]{86}==|[A-Za-z0-9+/%]{80,}%3D%3D|serviceKey=[A-Za-z0-9+/%=]{20,}", re.I)
SECRET_PLACES = ["site", "src", "scripts", "tests", "docs", "static", ".github", "data/ftc", "data/brands.json", "data/genrank/runs.json", "data/genrank/questions.json", "data/genrank/rankings.json", "README.md"]
TEXT_TYPES = {".html", ".js", ".css", ".json", ".py", ".md", ".yml", ".yaml", ".txt", ".xml", ".svg"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(HTMLParser):
    """검사에 필요한 것만 모은다. quote_text는 blockquote(AI 답 인용) 안의 글자.

    cells: 자료에서 온 값 하나하나. [브랜드 slug, 값 이름, 글자]. 화면은 data-b(브랜드)와 data-f(값 이름)로 자리를 밝힌다.
    quotes: AI 답 인용. [문장, 바로 뒤 설명줄].
    scopes: data-b가 붙은 줄이나 칸 하나하나. [브랜드 slug, 그 안에서 접힌 칸 밖에 있는 링크들, data-weeks].
    named: 본문의 브랜드 페이지 링크. [주소, 그 자리의 data-b, 단추나 바로 가기인가]. open_links: 본문의 접힌 칸(details) 밖에 있는 링크.
    loose: 값 칸과 AI 답 인용을 뺀 본문. 칸이 있던 자리는 ¤로 남긴다. labels: 글자 대신 읽어 주는 설명(aria-label).
    """

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.title, self.meta, self.links, self.ids = "", {}, [], set()
        self.canonical, self.main, self.text, self.quote_text = "", [], [], []
        self.h1 = 0
        self.stack, self.scope, self.open_cells = [], [], []
        self.marks, self.scopes, self.open_scopes, self.named, self.open_links = [], [], [], [], []
        self.cells, self.quotes, self.main_own, self.loose, self.labels = [], [], [], [], []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag not in VOID:
            self.stack.append(tag)
            self.scope.append(a.get("data-b") or (self.scope[-1] if self.scope else ""))
            self.marks.append(f" {a.get('class', '')} ")
            if a.get("data-b"):
                self.scopes.append([a["data-b"], [], a.get("data-weeks")])
                self.open_scopes.append((len(self.stack), self.stack.count("details"), self.scopes[-1]))
        if tag == "a" and a.get("href"):
            for _, folds, s in self.open_scopes:
                if self.stack.count("details") == folds:
                    s[1].append(a["href"])
            if "main" in self.stack and "details" not in self.stack:
                self.open_links.append(a["href"])
            if "main" in self.stack and re.search(r"/brand/[^/]+/(?:$|#)", a["href"]):
                self.named.append([a["href"], self.scope[-1], any(" quick " in m or " btn " in m for m in self.marks)])
        if tag not in VOID:
            if a.get("data-f"):
                self.cells.append([self.scope[-1], a["data-f"], ""])
                self.open_cells.append((len(self.stack), self.cells[-1]))
            if tag == "blockquote":
                self.quotes.append(["", ""])
        if a.get("aria-label"):
            self.labels.append(a["aria-label"])
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "h1":
            self.h1 += 1
        if tag == "meta":
            self.meta[(a.get("name") or a.get("property") or "").lower()] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href", "")
        elif a.get("href"):
            self.links.append(a["href"])
        if a.get("src"):
            self.links.append(a["src"])

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack.pop() != tag:
                pass
            del self.scope[len(self.stack):]
            del self.marks[len(self.stack):]
            self.open_scopes = [s for s in self.open_scopes if s[0] <= len(self.stack)]
            self.open_cells = [c for c in self.open_cells if c[0] <= len(self.stack)]

    def handle_data(self, data):
        if "script" in self.stack or "style" in self.stack:
            return
        for _, c in self.open_cells:
            c[2] += data
        if "blockquote" in self.stack:
            self.quotes[-1][0] += data
        elif "figcaption" in self.stack and self.quotes:
            self.quotes[-1][1] += data
        if "title" in self.stack and "svg" not in self.stack:
            self.title += data
        elif "blockquote" in self.stack:
            self.quote_text.append(data)
        else:
            self.text.append(data)
        if "main" in self.stack:
            self.main.append(data)
            if "blockquote" not in self.stack:
                self.main_own.append(data)
                self.loose.append("¤" if self.open_cells else data)

    @property
    def main_text(self):
        return re.sub(r"\s+", "", "".join(self.main))


class Report:
    def __init__(self):
        self.rows = []

    def add(self, name, total, bad, warn=False):
        """bad: 문제를 적은 문자열 목록."""
        self.rows.append((("주의" if warn else "실패") if bad else "통과", name, total, list(bad)))

    def skip(self, name, why, fail=False):
        self.rows.append(("실패" if fail else "건너뜀", name, 0, [why]))

    def count(self, state):
        return sum(1 for r in self.rows if r[0] == state)

    def show(self, limit=5):
        for state, name, total, bad in self.rows:
            tail = f"{total - len(bad) if len(bad) <= total else 0}/{total}" if total else ""
            print(f"[{state}] {name} {tail}".rstrip())
            for b in bad[:limit]:
                print(f"        - {b}")
            if len(bad) > limit:
                print(f"        - 그 밖에 {len(bad) - limit}건")
        print(f"\n검사 {len(self.rows)}항목: 통과 {self.count('통과')}, 실패 {self.count('실패')}, 주의 {self.count('주의')}, 건너뜀 {self.count('건너뜀')}")


def won(k):
    """build_site.py의 금액 표기와 같은 규칙을 따로 적어 서로 대조한다."""
    if k is None:
        return "기재 없음"
    if k == 0:
        return "0원(자료에 0)"
    eok, man = divmod(round(k / 10), 10000)
    if not eok:
        return f"{man:,}만 원"
    return f"{eok}억 {man:,}만 원" if man else f"{eok}억 원"


def sector_slug(name):
    """업종 이름을 주소에 쓸 모양으로. '아이스크림/빙수 ' → '아이스크림-빙수'"""
    return re.sub(r"[\s/()]+", "-", name).strip("-")


def has_number(text, token):
    """공백을 뺀 본문에 숫자가 그대로 있는지. '31곳'이 '131곳'에 걸리지 않게 앞자리를 본다."""
    return re.search(r"(?<![\d,.])" + re.escape(re.sub(r"\s+", "", token)), text) is not None


def page_url(rel):
    """site 안의 파일 경로 → 주소 경로."""
    return rel[: -len("index.html")] if rel == "index.html" or rel.endswith("/index.html") else rel


def resolve(link, page_path, site_url, base):
    """내부 링크면 (파일 후보, 조각)을, 바깥 링크면 None을 돌려준다. BASE 밖을 가리키면 파일 후보가 빈 값."""
    if site_url and (link == site_url or link.startswith(site_url + "/")):
        link = urlsplit(link)._replace(scheme="", netloc="").geturl() or base + "/"
    parts = urlsplit(link)
    if parts.scheme or parts.netloc:
        return None
    full = urlsplit(urljoin(f"{base}/{quote(page_path)}", link))
    path = unquote(full.path)
    if not path.startswith(base + "/"):
        return "", full.fragment
    path = path[len(base) + 1:]
    return (path + "index.html" if not path or path.endswith("/") else path), unquote(full.fragment)


def find_secrets(paths, keys=()):
    """키 모양 문자열이 있는 곳을 '파일:줄'로만 돌려준다. 값은 출력하지 않는다."""
    hits, seen = [], 0
    for p in paths:
        seen += 1
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in SECRET.finditer(text):
            hits.append(f"{p.relative_to(ROOT).as_posix()}:{text.count(chr(10), 0, m.start()) + 1}")
        for k in keys:
            if k in text or quote(k, safe="") in text:
                hits.append(f"{p.relative_to(ROOT).as_posix()}: 환경 변수에 든 키와 같은 값")
    return seen, sorted(set(hits))


def secret_files():
    for place in SECRET_PLACES:
        p = ROOT / place
        for f in ([p] if p.is_file() else sorted(p.rglob("*")) if p.is_dir() else []):
            if f.is_file() and f.suffix.lower() in TEXT_TYPES and "__pycache__" not in f.parts:
                yield f


def expected_numbers(b):
    """브랜드 페이지 첫 HTML에 있어야 하는 숫자."""
    out = {"가맹점 수": f"{b['stores']:,}곳", "명의 변경": f"{b['chg']:,}곳" if b["chg"] else "0으로 적힘"} if b["stores"] else {"가맹점 수": "0으로 적힘(비어 있을 수 있음)"}
    out["평균매출"] = won(b["sales"])
    if b.get("cost") and b["cost"].get("total"):
        out["부담금 합계"] = won(b["cost"]["total"])
    if b.get("startup"):
        out["이름이 나온 답"] = f"{b['startup']}편"
    return out


def flagged(b, field):
    return any(odd_flag(x) and x["field"] == field for x in b.get("flags", []))


def odd_flag(x):
    """확인 표시를 붙여야 하는 값: 확인(check) 단계이거나 평균매출이 업종 가운데값보다 지나치게 큰 것."""
    return x["level"] == "check" or x.get("code") == "sales_very_high"


COUNTS = ("stores", "new", "end", "cancel", "chg", "out")


def count_of(b, key):
    return b["end"] + b["cancel"] if key == "out" else b[key]


def cell_value(b, key):
    """data-f 이름마다 brands.json에서 나와야 하는 글자(띄어쓰기 없이). 모르는 이름이면 None."""
    cost = b.get("cost") or {}
    if key == "stores" and not b["stores"]:
        out = "0으로 적힘(비어 있을 수 있음)"
    elif key in COUNTS:
        out = f"{count_of(b, key):,}" if count_of(b, key) else "0으로 적힘"
    elif key.endswith(("_rate", "_per100")) and (k := key.rsplit("_", 1)[0]) in COUNTS:
        out = f"{count_of(b, k) / b['stores'] * 100:.1f}" + ("%" if key.endswith("_rate") else "") if b["stores"] else None
    elif key == "rank":
        out = str(b["rank"]) if b.get("rank") else None
    elif key == "now_ai":
        out = str(len(b.get("latest_models", [])))
    elif key == "times":
        out = f"{b['chg'] / count_of(b, 'out'):.0f}" if count_of(b, "out") else None
    elif key.startswith("q:"):
        out = str(b["q"].get(key[2:]))
    elif key == "sales":
        out = won(b["sales"])
    elif key in ("cost", "join", "edu", "deposit", "etc"):
        out = won(cost.get("total" if key == "cost" else key))
    elif key == "startup":
        out = f"{b['startup']}편"
    else:
        return None
    return re.sub(r"\s+", "", out) if out is not None else None


def fact_values(data):
    """합계와 편수. 브랜드 합계는 facts를 믿지 않고 브랜드마다의 값에서 다시 더한다."""
    F, rec = data["facts"], [b for b in data["brands"] if b.get("startup")]
    own, src = F.get("owner_advice", {}), F.get("sources", {})
    out = {"F.brands": len(rec), "F.stores": sum(b["stores"] for b in rec), "F.out": sum(b["end"] + b["cancel"] for b in rec), "F.chg": sum(b["chg"] for b in rec),
           "F.answers": F["startup_answers"], "F.ask": len(own.get("ask_rows", [])), "F.list": len(own.get("list_rows", [])),
           "F.disclosure": next((x["count"] for x in F.get("terms", []) if x["label"] == "정보공개서"), None), "F.ftc_cited": src.get("ftc_disclosure_answers"), "F.ftc_in_text": src.get("ftc_url_in_text_answers")}
    brands, unmatched, money = data["brands"], data.get("unmatched", []), F.get("money_checks", {})
    out |= {"F.all": len(brands), "F.named": len(brands) + len(unmatched), "F.alias": sum(b.get("match") == "alias" for b in brands), "F.questions": len(data["questions"]), "F.eatout": data.get("ftc_eatout_brands"),
            "F.last": sum(b["by_week"][-1]["startup"] > 0 for b in brands if b.get("by_week")), "F.needs_check": sum(any(odd_flag(x) for x in b.get("flags", [])) for b in brands),
            "F.mismatch": sum(any(x.get("code") == "flow_mismatch" for x in b.get("flags", [])) for b in brands),
            "F.cost_n": money.get("cost_startup", {}).get("n"), "F.cost_same": money.get("cost_startup", {}).get("same"), "F.invest_n": money.get("cost_total_invest", {}).get("n")}
    low = {c["slug"] for c in F.get("low_close_claims", []) if "내세우" not in c["text"]}
    out["F.low_rest"] = sum(b["slug"] in low and b["chg"] > count_of(b, "out") for b in brands) - 1
    if "latest_models" in F:
        out["F.now_ai"] = len({m for b in brands for m in b["latest_models"]} | set(F["latest_models"]))
    if own:
        out["F.never"] = sum(not any(r["model"] == m for r in own.get("ask_rows", [])) for m, v in data.get("model_answers", {}).items() if v["startup"])
    loop = F.get("genrank_cited", {})
    if loop:  # 줄 하나하나에서 다시 센다
        rows, weeks = loop["rows"], [w["week"] for w in F.get("weeks", [])]
        out |= {"F.gr_answers": sum(m["all"] for m in data["model_answers"].values()), "F.gr_cited": len(rows), "F.gr_models": len({r["model"] for r in rows}), "F.gr_weeks": len({r["week"] for r in rows}),
                "F.gr_startup_weeks": len({r["week"] for r in rows if r["q"].endswith("best-general-7")})} | {f"W.{w}": sum(r["week"] == w for r in rows) for w in weeks}
    for k, name in (("days14", "F.days14"), ("adviser", "F.adviser")):
        if "before_contract" in F:
            out[name] = len(F["before_contract"][k])
    for m, v in data.get("model_answers", {}).items():
        out |= {f"M.{m}.answers": v["startup"], f"M.{m}.ask": sum(r["model"] == m for r in own.get("ask_rows", []))}
    for u in unmatched:
        out["U." + u["name"]] = u["mentions"]
    for q in data["questions"]:
        out |= {f"Q.{q['slug']}.answers": q.get("answers"), f"Q.{q['slug']}.brands": q.get("brands"), f"Q.{q['slug']}.matched": sum(q["slug"] in b["q"] for b in brands)}
    for name in {b["sector"] for b in brands}:
        s, group = data.get("sector", {}).get(name, {}), [b for b in brands if b["sector"] == name]
        big = [b for b in group if b["stores"] >= 10 and not flagged(b, "history")]
        out |= {f"S.{sector_slug(name)}.{k}": v for k, v in {"count": len(group), "big": len(big), "more": sum(b["chg"] > count_of(b, "out") for b in big), "brands10": s.get("brands10"),
                                                               **{k: f"{s[k] * 100:.1f}%" for k in ("out", "chg") if k in s}}.items()}
    if out["F.stores"]:
        out |= {f"F.{k}_per100": f"{out[f'F.{k}'] / out['F.stores'] * 100:.0f}" for k in ("out", "chg")}
    if "size_matched" in F:
        out["F.rank"] = f"{F['size_matched']['chg_rank_median']:.0f}"
        out["F.out_rank"] = f"{F['size_matched']['out_rank_median']:.0f}"
    if "cost_total_invest" in money:
        out["F.invest_ratio"] = f"{money['cost_total_invest']['ratio_median']:.2f}"
    return {k: v if isinstance(v, str) else f"{v:,}" for k, v in out.items() if v is not None}


def wrong_cells(where, page, by, facts):
    bad = []
    for slug, key, text in page.cells:
        want = facts.get(key) if key[:2] in ("F.", "S.", "Q.", "U.", "W.", "M.") else cell_value(by[slug], key) if slug in by else None
        if re.sub(r"\s+", "", text) != want:
            bad.append(f"{where}: {slug or '합계'} {key} '{text.strip()}' (자료는 {want})")
    return bad


COUNT = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*곳")
MONEY = re.compile(r"\d+억(?:\s*[\d,]+만)?\s*원|(?<![\d,억])(?<!억\s)\d[\d,]*만\s*원")


SHARE = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*([편%])")
UNIT = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*(편|개|곳|배|%|번째|종|건)")
# 값 칸이 아닌 글에 나와도 되는 고정된 수: 법의 10곳, 비율의 기준, 크기 구간
FIXED = {"10곳", "100곳", "100개", "1%", "5%", "15%", "999곳", "1,000곳"}


def allowed_numbers(b, data):
    """그 브랜드 화면의 글 속에 나와도 되는 '몇 곳'·금액·'몇 편'·비율. 자료에서 계산되는 것과 표시 문장의 숫자뿐이다."""
    sector, F = data.get("sector", {}).get(b["sector"], {}), data["facts"]
    n, out = b["stores"], b["end"] + b["cancel"]
    notes = " ".join(x["text"] for x in b.get("flags", []))
    count = {f"{v:,}" for v in (n, b["new"], b["end"], b["cancel"], out, b["chg"], 10, 100)} | {f"{h['stores']:,}" for h in b.get("history", []) if h["stores"] is not None} | set(COUNT.findall(notes))
    if n:
        count |= {f"{out / n * 100:.1f}", f"{b['chg'] / n * 100:.1f}"}
    cost = b.get("cost") or {}
    money = [b["sales"], b["sales"] / 12, *(cost.get(k) for k in ("total", "join", "edu", "deposit", "etc")), sector.get("sales"), sector.get("cost")]
    last = (b.get("by_week") or [{}])[-1]
    share = {f"{v}편" for v in [b.get("startup"), b.get("mentions"), F["startup_answers"], last.get("startup"), *b["q"].values(), *(q.get("answers") for q in data["questions"]),
                               *(w["answers"] for w in F.get("weeks", []) if w["week"] == last.get("week")), *(t["count"] for t in F.get("terms", []) if t["label"] == "차액가맹금·필수품목"), *F.get("topics", {}).values()]}
    share |= {f"{v * 100:.1f}%" for v in [sector.get("out"), sector.get("chg"), *([count_of(b, k) / n for k in COUNTS] if n else [])] if v is not None} | {"".join(x) for x in SHARE.findall(notes)}
    return count, {re.sub(r"\s+", "", x) for x in [won(v) for v in money if v] + MONEY.findall(notes)}, share


def stray_numbers(text, allowed):
    count, money, share = allowed
    return [f"{x}곳" for x in COUNT.findall(text) if x not in count] + [x for x in MONEY.findall(text) if re.sub(r"\s+", "", x) not in money] + ["".join(x) for x in SHARE.findall(text) if "".join(x) not in share]


def check_values(rep, pages, files, data):
    """화면의 값과 인용을 자리마다 brands.json과 맞대어 본다."""
    brands, by, facts = data["brands"], {b["slug"]: b for b in data["brands"]}, fact_values(data)
    F = data["facts"]
    own = F.get("owner_advice", {})
    shared = own.get("ask_rows", []) + own.get("list_rows", []) + [x for v in F.get("before_contract", {}).values() for x in v]
    rows = {b["slug"]: b.get("said", []) + list(b.get("topics", {}).values()) + [c for c in F.get("low_close_claims", []) if c["slug"] == b["slug"]] for b in brands}
    every = {(x["text"], x["model"], x["week"]) for v in [shared, *rows.values()] for x in v}

    # 칸마다
    total = sum(len(p.cells) for p in pages.values())
    rep.add("화면의 값 칸이 자료와 같음(자리마다)", total, [x for f, p in pages.items() for x in wrong_cells(f, p, by, facts)])
    need, bad = 0, []
    for b in brands:
        want = {"stores", "sales", "cost"} | ({"new", "end", "cancel", "out", "chg"} if b["stores"] else set())
        got = {k for s, k, _ in pages[f].cells if s == b["slug"]} if (f := f"brand/{b['slug']}/index.html") in pages else set()
        need += len(want)
        bad += [f"{b['slug']}: {k} 칸 없음" for k in sorted(want - got)]
        home = {k for s, k, _ in pages["index.html"].cells if s == b["slug"]}
        if b["stores"]:
            need += 2
            bad += [f"첫 화면 {b['slug']}: {k} 칸 없음" for k in ("out", "chg") if k not in home]
    for f, keys in (("index.html", ("F.answers", "F.ask", "F.list", "F.brands", "F.out", "F.chg")), ("found/index.html", ("F.answers", "F.ask", "F.list", "F.brands", "F.stores", "F.out", "F.chg"))):
        if f in pages and own:
            need += len(keys)
            bad += [f"{f}: {k} 칸 없음" for k in keys if k not in {c[1] for c in pages[f].cells}]
    rep.add("값 칸이 빠지지 않음(브랜드·첫 화면·찾은 것)", need, bad)

    # 글 속의 숫자와 설명문
    bad = []
    for b in brands:
        p = pages.get(f"brand/{b['slug']}/index.html")
        if p:
            ok = allowed_numbers(b, data)
            bad += [f"brand/{b['slug']}/: 자료에 없는 {x}" for x in stray_numbers("".join(p.main_own), ok)]
            bad += [f"brand/{b['slug']}/ 설명문: 자료에 없는 {x}" for x in stray_numbers(p.meta.get("description", ""), ok)]
            if not b["stores"] and re.search(r"(?<!\d)0곳", p.meta.get("description", "") + p.meta.get("og:description", "")):
                bad.append(f"brand/{b['slug']}/ 설명문: 0곳을 단서 없이 적음")
    rep.add("브랜드 페이지 글과 설명문에 자료 밖 숫자 없음", len(brands), bad)
    p = pages.get("found/index.html")
    if p and own:
        ok = {facts[k] for k in ("F.answers", "F.ask", "F.list")} | {facts.get(k) for _, k, _ in p.cells if k[:2] in ("F.", "M.", "W.")}
        text = "".join(p.main_own) + p.meta.get("description", "")
        bad = [f"{x}편" for x in re.findall(r"(?<![\d,])(\d[\d,]*)편", text) if x not in ok]
        stars = [b for b in brands if any(c[0] == b["slug"] and c[1] == "chg" for c in p.cells)]
        count = {"10", "100", "1,000", facts["F.stores"], facts["F.out"], facts["F.chg"]} | {f"{v:,}" for b in stars for v in (b["stores"], b["chg"], b["end"] + b["cancel"])} | {"999"}
        count |= {f"{count_of(b, k) / b['stores'] * 100:.1f}" for b in stars if b["stores"] for k in ("out", "chg")}  # 전단지의 "100곳으로 줄이면"
        count |= {f"{sum(b[k] for b in brands if b.get('startup') for k in ks) / int(facts['F.stores'].replace(',', '')) * 100:.0f}" for ks in (("end", "cancel"), ("chg",))}
        bad += [f"{x}곳" for x in COUNT.findall(text) if x not in count]
        for x in re.findall(r"([\d,]+) ÷ 366일", text):
            bad += [] if any(f"{b['chg']:,}" == x for b in stars) else [f"{x} ÷ 366일"]
        for x in re.findall(r"끝난 계약의 (\d+)배", text):
            bad += [] if any(b["end"] + b["cancel"] and f"{b['chg'] / (b['end'] + b['cancel']):.0f}" == x for b in stars) else [f"{x}배"]
        rep.add("찾은 것 글 속 숫자가 자료와 같음", 1, bad)

    # 브랜드 밖의 화면: 자료에서 온 수는 모두 값 칸에 있어야 하고, 제목과 설명문의 수는 그 화면의 값 칸에 있는 수여야 한다
    others, bad = {f: p for f, p in pages.items() if not f.startswith("brand/")}, []
    ai = F.get("ai_counts", {})
    kinds = {f"{ai.get(k)}종" for k in ("total", "min", "max")}
    for f, p in others.items():
        rows_n = len({c[0] for c in p.cells if c[1].startswith("q:")} if f.startswith("q/") else {c[0] for c in p.cells if c[0]})
        ok = FIXED | kinds | {f"{rows_n - 20}개"}  # 접힌 표의 "나머지 몇 개 더 보기"
        bad += [f"{f}: 값 칸 밖의 {''.join(x)}" for x in UNIT.findall("".join(p.loose)) if "".join(x) not in ok]
        shown = {re.sub(r"[^\d.,]", "", c[2]) for c in p.cells}
        bad += [f"{f} 제목·설명문: {''.join(x)}" for x in UNIT.findall(f"{p.title} {p.meta.get('description', '')}") if x[0] not in shown and "".join(x) not in ok]
    rep.add("브랜드 밖 화면의 글·제목·설명문에 자료 밖 숫자 없음", len(others), bad)
    rep.add("공유용 제목·설명이 화면의 제목·설명과 같음", len(pages), [f for f, p in pages.items() if p.meta.get("og:title", "").strip() != p.title.strip() or p.meta.get("og:description") != p.meta.get("description")])
    spoken = {"".join(f"{facts.get(k)}편" for k in ("F.answers", "F.ask", "F.list"))}
    labels = [(f, x) for f, p in pages.items() for x in p.labels if UNIT.search(x)]
    bad = [f"{f}: {x}" for f, x in labels if "".join(re.findall(r"\d[\d,]*편", x)) not in spoken]
    bad += [f"{f}: 칸 줄 설명 없음" for f in ("index.html", "found/index.html") if own and f in pages and not any(g == f for g, _ in labels)]
    rep.add("읽어 주는 설명(aria-label)의 편수가 자료와 같음", len(labels), bad)

    # AI마다 주별 칸 그림
    if "found/index.html" in pages and own.get("grid"):
        raw = (SITE / "found/index.html").read_text(encoding="utf-8")
        got = Counter(re.findall(r'<td class="(ask|list|none|off)">', raw))
        both = {(r["model"], r["week"]) for r in own["list_rows"]} & {(r["model"], r["week"]) for r in own["ask_rows"]}
        want = {"ask": len(own["ask_rows"]) - len(both), "list": len(own["list_rows"])}
        want["none"] = F["startup_answers"] - want["ask"] - want["list"]
        rep.add("AI마다 주별 칸의 수가 답의 수와 같음", sum(got.values()), [f"{k} {got[k]}칸(자료는 {v})" for k, v in want.items() if got[k] != v])

    # 인용문
    total, bad = 0, []
    for f, p in pages.items():
        m = re.fullmatch(r"brand/(.+)/index\.html", f)
        for text, cap in p.quotes:
            total += 1
            pool = {(x["text"], x["model"], x["week"]) for x in rows.get(m.group(1), [])} if m else every
            if not any(text.strip() == t and model in cap and week in cap for t, model, week in pool):
                bad.append(f"{f}: “{text.strip()[:40]}…”")
    rep.add("AI 답 인용이 자료의 문장·AI·측정 주와 같음", total, bad)

    # 브라우저가 읽는 파일
    total, bad = 0, []
    for b in brands:
        f = f"assets/b/{b['slug']}.json"
        if f not in files:
            continue
        total += 1
        d = json.loads((SITE / f).read_text(encoding="utf-8"))
        pool, ok = rows[b["slug"]], allowed_numbers(b, data)
        if d.get("name") != b["name"]:
            bad.append(f"{f}: 이름")
        said = d.get("said")
        if said and not any(said["text"] == x["text"] and x["model"] in said["from"] and x["week"] in said["from"] for x in pool):
            bad.append(f"{f}: AI 문장이 자료와 다름")
        bad += [f"{f}: 질문의 AI 문장이 자료와 다름" for q in d.get("q", []) if q.get("ai") and (q["ai"]["text"], q["ai"]["model"], q["ai"]["week"]) not in {(x["text"], x["model"], x["week"]) for x in pool}]
        bad += [f"{f}: AI 줄이 빈 질문" for q in d.get("q", []) if "opts" in q and not q.get("ai") and not q.get("ai_note")]
        if "now" in d:
            want = [f"{len(F['latest_models'])}종"] + ([f"{len(b['latest_models'])}종"] if b["latest_models"] else []) + [f"순위 {b['rank'] or data['ranking']['listed']}위"]
            bad += [f"{f}: 이번 주 AI 줄에 {w} 없음" for w in want if w not in d["now"]]
        text = " ".join([d.get("facts", ""), d.get("request", "")] + [str(q.get(k, "")) for q in d.get("q", []) for k in ("ask", "why", "fact", "back", "none", "ai_note")])
        bad += [f"{f}: 자료에 없는 {x}" for x in stray_numbers(text, ok)]
        if "facts" in d and b["stores"]:
            line = re.sub(r"\s+", "", d["facts"])
            say = lambda v: f"{v:,}곳" if v else "0으로적힘"
            want = [f"가맹점{b['stores']:,}곳", f"명의변경{say(b['chg'])}"] + ([] if flagged(b, "history") else [f"끝난계약(종료·해지){say(count_of(b, 'out'))}"])
            bad += [f"{f}: 신고 숫자 줄에 {w} 없음" for w in want if w not in line]
    if "assets/brands.json" in files:
        lite = json.loads((SITE / "assets/brands.json").read_text(encoding="utf-8"))
        bad += [f"assets/brands.json: {s} 없음" for s in by if s not in lite]
        for slug, x in lite.items():
            total += 1
            if not x.get("gr", "").endswith(f"/e/{quote(slug)}"):
                bad.append(f"assets/brands.json: {slug} GenRank 주소")
            p = Page(f'<div data-b="{slug}">' + "".join(v for _, v in x["rows"]) + "</div>")
            bad += wrong_cells("assets/brands.json", p, by, facts)
            bad += [f"assets/brands.json: {slug} 항목 이름의 {n}편" for label, _ in x["rows"] for n in re.findall(r"(\d+)편", label) if n != facts["F.answers"]]
            m = re.search(r'<span class="cl">“(.*?)\u2060?”</span>', x["rows"][0][1])
            if m and html.unescape(m.group(1)) not in {y["text"] for y in rows.get(slug, [])}:
                bad.append(f"assets/brands.json: {slug} AI 문장이 자료와 다름")
    rep.add("브라우저가 읽는 JSON이 자료와 같음", total, bad)


def run(site_url="", base="", release=False):
    rep = Report()
    files = {p.relative_to(SITE).as_posix() for p in SITE.rglob("*") if p.is_file()} if SITE.is_dir() else set()
    htmls = sorted(f for f in files if f.endswith(".html"))
    if "index.html" not in files:
        rep.add("site/index.html 있음", 1, ["먼저 build_site.py를 실행하세요"])
        return rep
    pages = {f: Page((SITE / f).read_text(encoding="utf-8")) for f in htmls}
    data = json.loads((ROOT / "data" / "brands.json").read_text(encoding="utf-8"))
    home = pages["index.html"]
    if not base:
        css = next((u for u in home.links if u.endswith("/assets/style.css") and u.startswith("/")), "")
        base = css[: -len("/assets/style.css")]
    if not site_url:
        site_url = home.canonical.rstrip("/")
    normal = {f: p for f, p in pages.items() if f != "404.html"}
    n = len(pages)
    kinds = Counter(f.split("/")[0] if "/" in f else "단독" for f in normal)
    print(f"HTML {n}개(404 포함), 주소 있는 페이지 {len(normal)}개: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
    print(f"SITE_URL={site_url or '(없음)'} BASE={base or '(없음)'}\n")

    # ── 검색 노출
    rep.add("제목 있음", n, [f for f, p in pages.items() if not p.title.strip()])
    rep.add("meta description 있음", n, [f for f, p in pages.items() if not p.meta.get("description", "").strip()])
    rep.add("og:image 있음", n, [f for f, p in pages.items() if not p.meta.get("og:image", "").strip()])
    for label, value in (("제목", lambda p: p.title.strip()), ("meta description", lambda p: p.meta.get("description", "").strip())):
        c = Counter(value(p) for p in normal.values())
        rep.add(f"{label} 중복 없음", len(normal), [f"{f}: {value(p)[:50]}" for f, p in normal.items() if value(p) and c[value(p)] > 1])
    c = Counter(p.meta.get("og:image") for p in normal.values())
    rep.add("og:image가 페이지마다 다름", len(normal), [f for f, p in normal.items() if c[p.meta.get("og:image")] > 1], warn=True)
    bad = []
    for f, p in pages.items():
        got = resolve(p.meta.get("og:image", ""), page_url(f), site_url, base)
        if not got or got[0] not in files:
            bad.append(f"{f} → {unquote(p.meta.get('og:image', ''))}")
    rep.add("og:image 파일 있음", n, bad)
    rep.add("noindex 없음", n, [f for f, p in pages.items() if "noindex" in (p.meta.get("robots", "") + p.meta.get("googlebot", "")).lower()])
    rep.add("viewport 있고 h1 하나", n, [f"{f}: h1 {p.h1}개" for f, p in pages.items() if p.h1 != 1 or "viewport" not in p.meta])

    robots = (SITE / "robots.txt").read_text(encoding="utf-8") if "robots.txt" in files else None
    bad = ["robots.txt 없음"] if robots is None else [x.strip() for x in robots.splitlines() if re.match(r"\s*disallow:\s*/\s*$", x, re.I)]
    if robots and site_url and f"Sitemap: {site_url}/sitemap.xml" not in robots:
        bad.append("robots.txt에 sitemap 주소 없음")
    rep.add("robots.txt가 막지 않음", 1, bad)

    if site_url:
        rep.add("SITE_URL이 https이고 BASE로 끝남", 1, [] if site_url.startswith("https://") and urlsplit(site_url).path == base else [f"{site_url} / {base}"])
        want = {f: f"{site_url}/{quote(page_url(f))}" for f in normal}
        rep.add("canonical이 자기 주소", len(normal), [f"{f}: {normal[f].canonical}" for f in normal if normal[f].canonical != want[f]])
        rep.add("og:image가 전체 주소", n, [f for f, p in pages.items() if not p.meta.get("og:image", "").startswith("https://")])
        xml = (SITE / "sitemap.xml").read_text(encoding="utf-8") if "sitemap.xml" in files else ""
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        public = {u for f, u in want.items() if f not in PRIVATE}
        missing, extra = public - set(locs), set(locs) - public
        print(f"sitemap 주소 {len(locs)}개 / 페이지 {len(normal)}개(기기 기록 화면 {len(normal) - len(public)}개는 뺌)\n")
        rep.add("sitemap 주소와 페이지가 같음", len(normal), [f"빠짐 {unquote(u)}" for u in sorted(missing)] + [f"없거나 넣지 않을 페이지 {unquote(u)}" for u in sorted(extra)] + (["같은 주소가 두 번"] if len(locs) != len(set(locs)) else []))
    else:
        rep.skip("sitemap·canonical·og 전체 주소", "SITE_URL 없이 만든 사이트", fail=release)

    # ── 따로 열리는 주소
    brands, questions = data["brands"], data["questions"]
    rep.add("브랜드마다 주소", len(brands), [b["slug"] for b in brands if f"brand/{b['slug']}/index.html" not in files])
    rep.add("질문마다 주소", len(questions), [q["slug"] for q in questions if f"q/{q['slug']}/index.html" not in files])
    sectors = sorted({b["sector"] for b in brands})
    rep.add("업종(카테고리)마다 주소 sector/<업종>/", len(sectors), [f"sector/{sector_slug(s)}/" for s in sectors if f"sector/{sector_slug(s)}/index.html" not in files])
    total, bad = 0, []
    for b in brands:
        total += 1
        f = f"assets/b/{b['slug']}.json"
        ids = [q["id"] for q in json.loads((SITE / f).read_text(encoding="utf-8")).get("q", [])] if f in files else []
        if f in files and "call/index.html" in files and (len(ids) < 5 or len(ids) != len(set(ids))):
            bad.append(f"{f}: 질문 {len(ids)}개")
        elif f not in files and "call/index.html" in files:
            bad.append(f"{f} 없음")
    rep.add("통화 화면이 읽는 브랜드별 질문 파일", total, bad)

    # ── 링크
    total, bad = 0, []
    for f, p in pages.items():
        for link in p.links:
            got = None if link.startswith(("mailto:", "tel:", "data:")) else resolve(link, page_url(f), site_url, base)
            if got is None:
                continue
            total += 1
            path, frag = got
            if path not in files:
                bad.append(f"{f} → {unquote(link)}")
            elif frag and path in pages and frag not in pages[path].ids:
                bad.append(f"{f} → {unquote(link)} (id 없음)")
    rep.add("내부 링크·자산이 실제 파일로 열림", total, bad)
    refs = []
    for f in sorted(files):
        if f.endswith(".css"):
            refs += [(f, u, resolve(u, f, site_url, base)) for u in re.findall(r"url\(\s*['\"]?([^'\")]+)", (SITE / f).read_text(encoding="utf-8")) if not u.startswith(("data:", "#"))]
        elif f.endswith(".js"):
            refs += [(f, u, (u[1:], "")) for u in re.findall(r"[\"'](/assets/[^\"'?]+)", (SITE / f).read_text(encoding="utf-8"))]
    rep.add("css·js가 부르는 파일 있음", len(refs), [f"{f} → {u}" for f, u, got in refs if got is None or got[0] not in files])

    # ── 본문 숫자
    total, bad = 0, []
    for b in brands:
        p = pages.get(f"brand/{b['slug']}/index.html")
        for label, token in expected_numbers(b).items():
            total += 1
            if not p or not has_number(p.main_text, token):
                bad.append(f"brand/{b['slug']}/: {label} {token}")
    rep.add("브랜드 페이지 첫 HTML에 숫자(brands.json과 대조)", total, bad)
    total, bad = 0, []
    for q in questions:
        p = pages.get(f"q/{q['slug']}/index.html")
        for b in brands:
            if q["slug"] in b["q"]:
                total += 1
                if not p or re.sub(r"\s+", "", b["name"]) not in p.main_text or not has_number(p.main_text, expected_numbers(b)["가맹점 수"]):
                    bad.append(f"q/{q['slug']}/: {b['name']}")
    rep.add("질문 페이지 첫 HTML에 브랜드와 가맹점 수", total, bad)
    rep.add("첫 화면 첫 HTML에 답 편수", 1, [] if has_number(home.main_text, f"{data['facts']['startup_answers']}편") else ["답 편수 없음"])

    check_values(rep, pages, files, data)

    # ── GenRank 연결
    rep.add("GenRank 링크", n, [f for f, p in pages.items() if not any(u.startswith(GENRANK) for u in p.links)])
    want = {f"brand/{b['slug']}/index.html": f"/e/{quote(b['slug'])}" for b in brands}
    want |= {f"q/{q['slug']}/index.html": f"/q/{q['slug']}" for q in questions}
    rep.add("브랜드·질문마다 자기 GenRank 페이지로 가는 링크", len(want), [f for f, tail in want.items() if f not in pages or not any(u.startswith(GENRANK) and urlsplit(u).path.endswith(tail) for u in pages[f].links)])
    # 쪽에 하나가 아니라, 브랜드 이름이나 숫자가 나오는 줄마다 그 브랜드의 GenRank 링크가 접힌 칸 밖에 있어야 한다
    entity = lambda links, slug: sum(u.startswith(GENRANK) and urlsplit(u).path.endswith(f"/e/{quote(slug)}") for u in links)
    total, bad = 0, []
    for f, p in pages.items():
        own = f.startswith("brand/") and f.split("/")[1]
        if own:  # 자기 페이지는 머리와 전단지, 두 군데에 있어야 한다
            total += 1
            bad += [] if entity(p.open_links, own) >= 2 else [f"{f}: 머리나 전단지에 링크 없음"]
            continue
        total += len(p.scopes)
        bad += [f"{f}: {slug} 줄에 링크 없음" for slug, links, _ in p.scopes if not entity(links, slug)]
        for href, scope, button in p.named:
            slug = unquote(href.split("/brand/")[1].split("/")[0])
            bad += [] if button or scope == slug else [f"{f}: {slug} 이름이 data-b 줄 밖에 있음"]
        asked = {m.group(1) for u in p.links if (m := re.search(r"(?<!ko-kr)/q/([\w-]+)/$", u)) and not u.startswith("http")}
        total += len(asked)
        bad += [f"{f}: 질문 {s}의 GenRank 링크 없음" for s in asked if not any(u.startswith(GENRANK) and u.endswith(f"/q/{s}") for u in p.links)]
    rep.add("브랜드가 나오는 줄마다 GenRank 브랜드 링크, 질문마다 질문 링크", total, bad)
    rep.add("업종 화면에 GenRank 외식 프랜차이즈 링크", len(sectors), [s for s in sectors if (p := pages.get(f"sector/{sector_slug(s)}/index.html")) and not any(u.startswith(GENRANK) and "/c/" in u for u in p.links)])

    # ── 주간 갱신: 빠진 주, 답이 0편인 주
    weeks, by_week = data.get("weeks", []), {w["week"]: w["answers"] for w in data["facts"].get("weeks", [])}
    bad = [] if data["facts"]["startup_answers"] else ["창업 질문의 답이 0편"]
    if weeks:
        first, last = date.fromisoformat(weeks[0]), date.fromisoformat(data["latest_week"])
        want = [(first + timedelta(days=7 * i)).isoformat() for i in range((last - first).days // 7 + 1)]
        bad += [f"{w} 주가 빠짐" for w in want if w not in weeks] + [f"{w} 주의 창업 질문 답 0편" for w in weeks if not by_week.get(w)]
        bad += [f"{b['slug']}: 주별 편수의 합이 창업 답 수와 다름" for b in brands if sum(w["startup"] for w in b["by_week"]) != b["startup"]]
        bad += [f"첫 화면 {slug}: 주별 편수가 자료와 다름" for slug, _, v in home.scopes if v is not None and v != ",".join(str(w["startup"]) for w in next(b for b in brands if b["slug"] == slug)["by_week"])]
    rep.add("측정 주가 빠지지 않고 주마다 창업 질문 답이 있음", max(1, len(weeks)), bad)

    # ── 안 될 때의 안내와 빈 화면의 뼈대가 첫 HTML에 있음
    if "call/index.html" in pages:
        bad = [f"{f}: {i} 없음" for f in ("call/index.html", "note/index.html", "compare/index.html") for i in ("msg-slow", "msg-fail", "msg-gone") if f not in pages or i not in pages[f].ids]
        bad += [f"{f}: 스크립트가 꺼졌을 때의 안내 없음" for f in ("call/index.html", "note/index.html", "compare/index.html") if f not in pages or "스크립트가 꺼져 있습니다" not in "".join(pages[f].text)]
        bad += [f"첫 화면: {i} 없음" for i in ("f-empty", "store-warning", "old-week") if i not in home.ids]
        rep.add("오류·빈 결과·늦을 때 안내가 첫 HTML에 있음", 15, bad)

    rep.add(f"측정 주({data['latest_week']}) 표기", n, [f for f, p in pages.items() if "측정 주" not in " ".join(p.text) or data["latest_week"] not in " ".join(p.text)])

    # ── 문구
    bad_word, bad_emoji = [], []
    for f, p in pages.items():
        own = " ".join([p.title, *p.meta.values(), *p.text])  # AI 답 인용(blockquote)은 남의 글이라 금지어에서 뺀다
        bad_word += [f"{f}: {w}" for w in BANNED if w in own]
        m = EMOJI.search(own + "".join(p.quote_text))
        if m:
            bad_emoji.append(f"{f}: U+{ord(m.group()):04X}")
    scripts = [f for f in sorted(files) if f.endswith((".js", ".css", ".json"))]
    for f in scripts:
        text = (SITE / f).read_text(encoding="utf-8")
        bad_word += [f"{f}: {w}" for w in BANNED if w in text]
        if EMOJI.search(text):
            bad_emoji.append(f)
    rep.add("금지어 없음", n + len(scripts), bad_word)
    rep.add("이모지 없음", n + len(scripts), bad_emoji)
    css = (SITE / "assets/style.css").read_text(encoding="utf-8")
    rep.add("그라데이션·둥근 모서리·유리 상자·왼쪽 색 띠·바깥 글꼴 없음", 1, [m.group() for m in re.finditer(r"gradient\(|backdrop-filter|border-radius:\s*[1-9.]|border-left:|@import|@font-face|url\(\s*[\"']?(?:https?:)?//", css)])

    # ── 실명 브랜드와 개인정보를 다루는 규칙
    phone = re.compile(r"(?<![\d.,])(?:0(?:10|2|[3-6]\d|70|50\d)[-. )]*\d{3,4}[-. ]?\d{4}|1[5-9]\d\d-\d{4}|1[568](?:00|22|33|44|55|66|77|88|99)\d{4})(?!\d)")  # 줄표가 없어도 잡는다
    places = {f: " ".join([p.title, *p.meta.values(), *p.text, *p.quote_text]) for f, p in pages.items()} | {f: (SITE / f).read_text(encoding="utf-8") for f in files if f.endswith((".js", ".json"))}
    bad = [f"{f}: {m.group()}" for f, text in places.items() for m in phone.finditer(text) if set(re.sub(r"\D", "", m.group())[2:]) != {"0"}]
    rep.add("화면과 파일에 전화번호 없음(줄표 없는 것도)", len(places), bad)
    odd = [b for b in brands if any(flagged(b, x) for x in ("sales", "cost")) or b["stores"] and flagged(b, "history")]
    rep.add("이례적인 값 옆에 확인 표시", len(odd), [b["slug"] for b in odd if (p := pages.get(f"brand/{b['slug']}/index.html")) and "값이이례적임,원문확인" not in p.main_text])
    zero = [b for b in brands if b["stores"] == 0]
    rep.add("가맹점 0은 '0으로 적힘(비어 있을 수 있음)'으로", len(zero), [b["slug"] for b in zero if (p := pages.get(f"brand/{b['slug']}/index.html")) and "0으로적힘(비어있을수있음)" not in p.main_text])

    # ── 키
    keys = [k for k in (os.environ.get("GENRANK_API_KEY", "").strip(), os.environ.get("DATA_GO_KR_KEY", "").strip()) if len(k) >= 8]
    seen, hits = find_secrets(secret_files(), keys)
    rep.add("API 키 모양 문자열 없음(파일 수)", seen, hits)
    return rep


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="site/ 배포 전 검사")
    ap.add_argument("--release", action="store_true", help="배포용: SITE_URL이 없으면 실패")
    args = ap.parse_args()
    rep = run(os.environ.get("SITE_URL", "").rstrip("/"), os.environ.get("BASE", "").rstrip("/"), args.release)
    rep.show()
    return 1 if rep.count("실패") else 0


if __name__ == "__main__":
    sys.exit(main())
