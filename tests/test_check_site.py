"""검사 스크립트가 잘못된 사이트를 실제로 잡아내는지 작은 가짜 사이트로 확인한다."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_site  # noqa: E402

URL, BASE = "https://example.github.io/repo", "/repo"
WEEK = "2026-01-11"
DATA = {
    "latest_week": WEEK, "weeks": ["2026-01-04", WEEK],
    "facts": {"startup_answers": 66, "weeks": [{"week": "2026-01-04", "answers": 30}, {"week": WEEK, "answers": 36}], "owner_advice": {"ask_rows": [{"text": "점주에게 물어보세요.", "model": "가 AI", "week": WEEK}] * 2, "list_rows": [{"text": "명단을 받으세요.", "model": "가 AI", "week": WEEK}]}},
    "questions": [{"slug": "q1", "answers": 65}],
    "brands": [{"slug": "가나", "name": "가나", "sector": "커피", "stores": 31, "new": 4, "end": 5, "cancel": 1, "chg": 2, "sales": 123450, "startup": 3, "rank": 7, "by_week": [{"week": "2026-01-04", "startup": 1}, {"week": WEEK, "startup": 2}], "cost": {"total": 45275}, "q": {"q1": 3},
                "said": [{"text": "가나는 인기가 많습니다.", "model": "가 AI", "week": WEEK}]}],
}
GR = f'<a href="https://www.genrank.com/ko-kr/e/{quote("가나")}">GenRank에서 보기</a>'
CELLS = {"stores": "31", "new": "4", "end": "5", "cancel": "1", "out": "6", "chg": "2"}
QUOTE = f"<figure><blockquote><p>가나는 인기가 많습니다.</p></blockquote><figcaption>가 AI · 측정 주 {WEEK}</figcaption></figure>"
NUMBERS = '<div data-b="가나">가나 ' + " ".join(f'<b><span data-f="{k}">{v}</span></b>곳' for k, v in CELLS.items()) + ' <span data-f="sales">1억 2,345만 원</span> <span data-f="cost">4,528만 원</span> 3편 ' + GR + f'</div><p data-b="가나">{GR}</p>' + QUOTE
TABLE = NUMBERS.replace("3편", "")  # 질문·업종 화면에서는 편수도 값 칸에 있어야 한다
TOTALS = {"answers": "66", "ask": "2", "list": "1", "brands": "1", "out": "6", "chg": "2"}
FACTS = " ".join(f'<span data-f="F.{k}">{v}</span>' for k, v in TOTALS.items()) + '편 <p role="img" aria-label="답 66편 가운데 2편, 1편">칸</p>'
HOME = FACTS + f'<span data-f="F.answers">66</span>편 <p data-b="가나"><a href="{BASE}/brand/{quote("가나")}/">가나</a> <span data-f="out">6</span>곳 <span data-f="chg">2</span>곳 {GR}</p>'
FOUND = FACTS + '<span data-f="F.stores">31</span>곳 <p data-b="가나"><span data-f="chg">2</span>곳 2 ÷ 366일 ' + GR + '</p>'
CASE = {"slug": "가나", "name": "가나", "facts": "가맹점 31곳, 2024년 한 해 끝난 계약(종료·해지) 6곳, 명의 변경 2곳", "said": {"text": "가나는 인기가 많습니다.", "from": f"가 AI, 측정 주 {WEEK}"},
        "q": [{"id": str(i), "ask": "묻는 말", "why": "명의 변경 2곳", "fact": "", "back": "", "none": ""} for i in range(5)]}


def html(path, body, gr, extra=""):
    addr = f"{URL}/{quote(path)}"
    return f"""<!doctype html><html lang="ko"><head><title>{path or '첫'} 화면</title>
<meta name="viewport" content="width=device-width"><meta name="description" content="{path or '첫'} 설명">
<link rel="canonical" href="{addr}"><meta property="og:title" content="{path or '첫'} 화면"><meta property="og:description" content="{path or '첫'} 설명"><meta property="og:image" content="{URL}/og/{quote(path.replace('/', '_'))}x.png">{extra}
<link rel="stylesheet" href="{BASE}/assets/style.css"></head><body><main><h1>제목</h1>{body}</main>
<footer><a href="https://www.genrank.com{gr}">GenRank.com</a> 측정 주 {WEEK}</footer></body></html>"""


class CheckSite(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name, value in (("ROOT", self.root), ("SITE", self.root / "site")):
            p = mock.patch.object(check_site, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch("builtins.print")
        p.start()
        self.addCleanup(p.stop)
        self.write("data/brands.json", json.dumps(DATA))
        self.write("site/assets/style.css", "body{}")
        self.page("", HOME, "")
        self.page("found/", FOUND, "")
        self.write("site/assets/b/가나.json", json.dumps(CASE, ensure_ascii=False))
        self.page("brand/가나/", NUMBERS, f"/ko-kr/e/{quote('가나')}")
        self.page("q/q1/", TABLE, "/ko-kr/q/q1")
        self.page("sector/커피/", TABLE, "/ko-kr/c/restaurant-brands")
        paths = ["", "found/", "brand/가나/", "q/q1/", "sector/커피/"]
        self.write("site/sitemap.xml", "".join(f"<loc>{URL}/{quote(p)}</loc>" for p in paths))
        self.write("site/robots.txt", f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")

    def write(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def page(self, path, body, gr, extra=""):
        self.write(f"site/{path}index.html", html(path, body, gr, extra))
        self.write(f"site/og/{path.replace('/', '_')}x.png", "")

    def failed(self, url=URL, base=BASE, release=True):
        return [r[1] for r in check_site.run(url, base, release).rows if r[0] == "실패"]

    def assertCaught(self, word):
        self.assertTrue(any(word in name for name in self.failed()), (word, self.failed()))

    def test_good_site_passes(self):
        self.assertEqual(self.failed(), [])
        self.assertEqual(self.failed("", ""), [])  # 주소를 주지 않으면 첫 화면에서 읽는다

    def test_broken_link(self):
        self.page("", f'66편 <a href="{BASE}/brand/none/">x</a>', "")
        self.assertCaught("내부 링크")

    def test_link_without_base(self):
        self.page("", '66편 <a href="/q/q1/">x</a>', "")
        self.assertCaught("내부 링크")

    def test_missing_anchor(self):
        self.page("", '66편 <a href="#none">x</a>', "")
        self.assertCaught("내부 링크")

    def test_noindex(self):
        self.page("", "66편", "", '<meta name="robots" content="noindex">')
        self.assertCaught("noindex")

    def test_robots_block(self):
        self.write("site/robots.txt", "User-agent: *\nDisallow: /\n")
        self.assertCaught("robots.txt")

    def test_stale_number(self):
        self.page("brand/가나/", NUMBERS.replace(">31<", ">131<"), f"/ko-kr/e/{quote('가나')}")
        self.assertCaught("브랜드 페이지 첫 HTML")

    def test_sitemap_mismatch(self):
        self.write("site/sitemap.xml", f"<loc>{URL}/</loc>")
        self.assertCaught("sitemap")

    def test_banned_word_but_not_in_quote(self):
        word = check_site.BANNED[1]
        self.page("", f"{HOME}<blockquote>{word}</blockquote>", "")
        self.assertFalse(any("금지어" in x for x in self.failed()))
        self.page("", f"{HOME} {word}", "")
        self.assertCaught("금지어")

    def test_emoji(self):
        self.page("", "66편 \U0001F525", "")
        self.assertCaught("이모지")

    def test_missing_og_file(self):
        (self.root / "site/og/x.png").unlink()
        self.assertCaught("og:image 파일")

    def test_key_shapes(self):
        for fake in ("grk" + "_" + "a1B2c3D4e5", "0a" * 32, "A" * 86 + "=="):
            self.write("src/app.js", f'var k = "{fake}";')
            self.assertCaught("API 키")
            _, hits = check_site.find_secrets([self.root / "src/app.js"])
            self.assertEqual(hits, ["src/app.js:1"])  # 값은 보고하지 않는다

    # 숫자를 "어디든 한 번"이 아니라 자리마다 맞대어 보는지 확인한다.
    def brand_page(self, a, b):
        self.assertIn(a, NUMBERS)
        self.page("brand/가나/", NUMBERS.replace(a, b, 1), f"/ko-kr/e/{quote('가나')}")

    def test_changed_name_change_count(self):
        self.brand_page('data-f="chg">2<', 'data-f="chg">999<')
        self.assertCaught("화면의 값 칸")

    def test_changed_ended_count(self):
        self.brand_page('data-f="out">6<', 'data-f="out">99<')
        self.assertCaught("화면의 값 칸")

    def test_changed_word_in_quote(self):
        self.brand_page("인기가 많습니다", "인기가 없습니다")
        self.assertCaught("인용")

    def test_changed_home_total(self):
        self.page("", HOME.replace('F.chg">2<', 'F.chg">9<'), "")
        self.assertCaught("화면의 값 칸")

    def test_changed_found_number(self):
        self.page("found/", FOUND.replace("2 ÷", "9 ÷"), "")
        self.assertCaught("찾은 것")

    def test_phone_without_hyphen(self):
        for number in ("01012345678", "0212345678", "010-1234-5678", "15881234"):
            self.page("", f"{HOME} {number}", "")
            self.assertCaught("전화번호")

    def test_changed_ledger_ai(self):
        case = json.loads(json.dumps(CASE))
        case["q"][0] |= {"opts": [], "ai": {"text": "가나는 인기가 많습니다.", "model": "나 AI", "week": WEEK}}  # 다른 AI의 말로 바뀜
        self.write("site/assets/b/가나.json", json.dumps(case, ensure_ascii=False))
        self.assertIn("브라우저가 읽는 JSON이 자료와 같음", self.failed())
        case["q"][0] = {**case["q"][0], "ai": None}  # AI 줄이 빔
        self.write("site/assets/b/가나.json", json.dumps(case, ensure_ascii=False))
        self.assertIn("브라우저가 읽는 JSON이 자료와 같음", self.failed())

    def test_gradient_in_css(self):
        self.write("site/assets/style.css", "body{background:linear-gradient(red,blue)}")
        self.assertIn("그라데이션·둥근 모서리·유리 상자·왼쪽 색 띠·바깥 글꼴 없음", self.failed())

    def test_changed_call_json(self):
        self.write("site/assets/b/가나.json", json.dumps(CASE, ensure_ascii=False).replace("명의 변경 2곳", "명의 변경 3곳", 1))
        self.assertCaught("JSON")

    def test_changed_rate_and_ratio(self):
        self.page("found/", FOUND + '<p data-b="가나"><span data-f="chg_rate">6.5%</span> <span data-f="times">0</span>배 ' + GR + '</p>', "")
        self.assertEqual(self.failed(), [])
        self.page("found/", FOUND + '<p data-b="가나"><span data-f="chg_rate">41.4%</span></p>', "")
        self.assertCaught("화면의 값 칸")

    def test_changed_question_count(self):
        for good, text in ((True, "3"), (False, "63")):
            self.page("q/q1/", TABLE + f'<p data-b="가나"><span data-f="q:q1">{text}</span>편/<span data-f="Q.q1.answers">65</span>편 {GR}</p>', "/ko-kr/q/q1")
            self.assertEqual(self.failed() == [], good)

    def test_number_outside_cell(self):
        self.page("about/", "신고 자료의 1.34배", "")
        self.assertCaught("브랜드 밖 화면")

    def test_changed_og_description(self):
        text = (self.root / "site/brand/가나/index.html").read_text(encoding="utf-8")
        self.write("site/brand/가나/index.html", text.replace('og:description" content="', 'og:description" content="다른 '))
        self.assertCaught("공유용 제목·설명")

    def test_changed_aria_label(self):
        self.page("", HOME.replace("가운데 2편", "가운데 81편"), "")
        self.assertCaught("aria-label")

    def test_missing_cell(self):
        self.brand_page('<span data-f="chg">2</span>', "2")
        self.assertCaught("값 칸이 빠지지")

    LINKS = "브랜드가 나오는 줄마다"

    def test_line_without_genrank_link(self):
        """그 쪽의 다른 줄에 링크가 있어도, 링크 없는 줄이 하나라도 있으면 잡는다."""
        self.page("", HOME + '<p data-b="가나"><span data-f="out">6</span>곳</p>', "")
        self.assertCaught(self.LINKS)

    def test_line_link_hidden_in_fold(self):
        self.page("", HOME + f'<p data-b="가나"><span data-f="out">6</span>곳 <details><summary>더</summary>{GR}</details></p>', "")
        self.assertCaught(self.LINKS)

    def test_line_link_to_other_brand(self):
        self.page("", HOME + f'<p data-b="가나"><span data-f="out">6</span>곳 {GR.replace(quote("가나"), quote("다라"))}</p>', "")
        self.assertCaught(self.LINKS)

    def test_brand_name_outside_line(self):
        self.page("", HOME + f'<p><a href="{BASE}/brand/{quote("가나")}/">가나</a></p>', "")
        self.assertCaught(self.LINKS)

    def test_brand_page_needs_two_links(self):
        self.brand_page(f'<p data-b="가나">{GR}</p>', "")
        self.assertCaught(self.LINKS)

    def test_changed_rank(self):
        for value, good in (("7", True), ("1", False)):
            self.page("brand/가나/", NUMBERS + f'<p data-b="가나"><span data-f="rank">{value}</span>위 {GR}</p>', f"/ko-kr/e/{quote('가나')}")
            self.assertEqual(self.failed() == [], good, self.failed())

    def test_skipped_week_and_empty_week(self):
        for change in ({"weeks": ["2025-12-28", WEEK]}, {"facts": DATA["facts"] | {"weeks": [{"week": "2026-01-04", "answers": 66}, {"week": WEEK, "answers": 0}]}}, {"weeks": ["2025-12-28", "2026-01-04"]}):
            self.write("data/brands.json", json.dumps(DATA | change))
            self.assertCaught("측정 주가 빠지지 않고")

    def test_failure_messages_in_first_html(self):
        self.page("call/", '<template id="msg-fail">자료를 받지 못했습니다</template>', "")
        self.assertCaught("오류·빈 결과")

    def test_release_needs_site_url(self):
        text = html("", HOME, "").replace(f'<link rel="canonical" href="{URL}/">', "")
        self.write("site/index.html", text)
        self.assertTrue(any("SITE_URL" in str(r[3]) for r in check_site.run("", BASE, True).rows if r[0] == "실패"))


class Won(unittest.TestCase):
    def test_same_as_build_site(self):
        import build_site
        for k in (0, 5, 10, 45275, 99994, 100000, 100010, 123450, 2000000):
            self.assertEqual(check_site.won(k), build_site.won(k), k)


if __name__ == "__main__":
    unittest.main()
