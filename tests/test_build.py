"""build_data.py·build_site.py의 순수 함수.

질문 규칙은 답 편수를 data/brands.json에서 읽으므로 그 파일이 있어야 이 테스트가 돈다.
질문 문장은 바뀔 수 있어서 문장 전체가 아니라 '어떤 숫자가 있을 때 질문이 나오는가'를 본다.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_data  # noqa: E402
import build_site  # noqa: E402
import site_core  # noqa: E402


def brand(**change):
    cost = {"join": 5000, "edu": 1000, "deposit": 2000, "etc": 72000, "total": 80000}
    base = {"slug": "가나", "name": "가나", "sector": "커피", "startup": 3, "stores": 100, "new": 5, "end": 0, "cancel": 0, "chg": 0, "sales": 300000, "cost": cost, "flags": [], "said": [], "mentions": 3}
    return {**base, **change}


class Norm(unittest.TestCase):
    def test_spacing_symbols_brackets(self):
        self.assertEqual(build_data.norm("본죽 & 비빔밥"), build_data.norm("본죽&비빔밥"))
        self.assertEqual(build_data.norm("KFC(케이에프씨)"), "kfc")
        self.assertEqual(build_data.norm("주식회사 가나"), "가나")

    def test_different_names_stay_different(self):
        self.assertNotEqual(build_data.norm("고봉민김밥"), build_data.norm("고봉민김밥인"))


class Clean(unittest.TestCase):
    def test_markdown_removed(self):
        self.assertEqual(build_data.clean("- **가나**: [링크](https://example.com)  좋음"), "가나: 링크 좋음")
        self.assertEqual(build_data.clean("## 1위 가나"), "1위 가나")


class Money(unittest.TestCase):
    def test_finds_amounts(self):
        for text in ("약 5,000만 원", "1억 2천만원", "3억 원대"):
            self.assertTrue(build_data.MONEY.search(text), text)

    def test_ignores_other_numbers(self):
        for text in ("매장 3,000개", "2026년", "1위"):
            self.assertFalse(build_data.MONEY.search(text), text)


class Won(unittest.TestCase):
    def test_units(self):
        self.assertEqual(build_site.won(45275), "4,528만 원")
        self.assertEqual(build_site.won(100000), "1억 원")
        self.assertEqual(build_site.won(123450), "1억 2,345만 원")

    def test_empty_and_zero_differ(self):
        self.assertEqual(build_site.won(0), "0원(자료에 0)")
        self.assertEqual(build_site.won(None), "기재 없음")


class Questions(unittest.TestCase):
    def reasons(self, **change):
        return [why for why, _ in build_site.questions_for(brand(**change))]

    def has(self, word, **change):
        return any(word in why for why in self.reasons(**change))

    def test_zero_and_few_stores(self):
        self.assertTrue(self.has("가맹점이 0으로 적힘", stores=0, new=0))
        self.assertTrue(self.has("가맹점 9곳", stores=9))
        self.assertFalse(self.has("가맹점 10곳", stores=10))

    def test_name_change_from_five_percent(self):
        self.assertTrue(self.has("명의 변경", chg=5))
        self.assertFalse(self.has("명의 변경", chg=4))
        self.assertFalse(self.has("명의 변경", stores=9, chg=9))

    def test_closing_only_when_there_is_any(self):
        self.assertTrue(self.has("해지", cancel=1))
        self.assertFalse(self.has("해지"))

    def test_new_stores_from_twenty_percent(self):
        self.assertTrue(self.has("신규", new=20))
        self.assertFalse(self.has("신규", new=19))

    def test_missing_sales_and_cost(self):
        self.assertTrue(self.has("평균매출이 자료에 0", sales=0))
        self.assertFalse(self.has("창업 비용", cost=None))
        self.assertTrue(self.has("창업 비용"))

    def test_odd_value_never_in_sentence(self):
        odd = [{"code": "sales_jump", "level": "check", "field": "sales", "text": ""}, {"code": "cost_very_low", "level": "check", "field": "cost", "text": ""}]
        b = brand(flags=odd)
        words = " ".join(why + ask for why, ask in build_site.questions_for(b)) + str(build_site.owner_questions(b))
        self.assertNotIn(build_site.won(b["sales"]), words)
        self.assertNotIn(build_site.won(b["cost"]["total"]), words)
        self.assertIn(build_site.won(b["sales"]), str(build_site.owner_questions(brand())))

    def test_flow_mismatch_never_in_sentence(self):
        flag = [{"code": "flow_mismatch", "level": "check", "field": "history", "text": ""}]
        b = brand(new=41, end=37, cancel=16, chg=3, flags=flag)
        words = " ".join(why + ask for why, ask in build_site.questions_for(b)) + str(build_site.owner_questions(b)) + build_site.number_line(b)
        for n in ("41곳", "37곳", "16곳", "53곳"):
            self.assertNotIn(n, words)
        self.assertIn("quit", [q["id"] for q in build_site.owner_questions(b)])

    def test_no_sentence_about_what_did_not_happen(self):
        self.assertNotIn("중간에 그만둔 점주는", str(build_site.questions_for(brand(end=3))))
        self.assertIn("중간에 그만둔 점주는", str(build_site.questions_for(brand(cancel=3))))
        self.assertNotIn("왜 바뀌었는지", str(build_site.owner_questions(brand(chg=0))))

    def test_request_cites_right_articles(self):
        text = build_site.request_text(brand())
        self.assertLess(text.index("인근가맹점 현황문서"), text.index("제7조"))
        self.assertLess(text.index("제7조"), text.index("3. 가맹계약서"))
        self.assertLess(text.index("3. 가맹계약서"), text.index("제11조"))

    def test_every_question_has_reason(self):
        for why, ask in build_site.questions_for(brand(stores=0, new=0, sales=0, cost=None)):
            self.assertTrue(why.strip() and ask.strip())


class Notes(unittest.TestCase):
    def test_every_note_becomes_a_sentence_with_same_numbers(self):
        notes = {f["text"] for b in build_site.load()["brands"] for f in b["flags"]}
        for t in notes:
            said = build_site.note_text(t)
            self.assertTrue(said.endswith("."), t)
            self.assertNotRegex(said, "중앙값|부담금|없음\\.$|있음\\.$")
            self.assertLessEqual(set(re.findall(r"[\d,.]*\d", said)), set(re.findall(r"[\d,.]*\d", t)))

    def test_dots_stay_with_the_word_before(self):
        self.assertEqual(build_site.tidy_dots("<p title='가·나'>가·나 · 다</p><blockquote>가·나</blockquote>"), "<p title='가·나'>가\u2060·나\u00a0· 다</p><blockquote>가·나</blockquote>")


class OwnerQuestions(unittest.TestCase):
    def ids(self, **change):
        return [q["id"] for q in build_site.owner_questions(brand(**change))]

    def test_five_always_and_last_is_again(self):
        for change in ({}, {"stores": 0, "new": 0, "sales": 0, "cost": None}, {"chg": 30, "new": 40, "end": 20}):
            ids = self.ids(**change)
            self.assertTrue({"own", "sales", "cost", "supply", "again"} <= set(ids), ids)
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual(ids[-1], "again")

    def test_numbers_change_questions(self):
        self.assertEqual(self.ids(chg=5)[0], "own")
        self.assertIn("refee", self.ids(chg=5))
        self.assertNotIn("refee", self.ids(chg=4))
        self.assertIn("near", self.ids(new=15))
        self.assertNotIn("near", self.ids(new=14))
        self.assertIn("quit", self.ids(cancel=5))
        self.assertEqual(self.ids(cancel=9, chg=5)[0], "quit")  # 끝난 계약이 더 많으면 그만둔 가게부터
        self.assertEqual(self.ids(cancel=5, chg=9)[0], "own")
        self.assertNotIn("quit", self.ids())
        self.assertIn("help", self.ids(stores=9))
        self.assertNotIn("help", self.ids())

    def test_every_question_can_be_answered_and_asked_back(self):
        for q in build_site.owner_questions(brand(chg=30, new=40, end=20)):
            self.assertTrue(q["why"] and q["fact"] and q["none"])
            self.assertIn("{n}", q["back"])
            self.assertIn("{k}", q["back"])
            self.assertTrue(any(o["f"] for o in q["opts"]))
            self.assertEqual(len({o["v"] for o in q["opts"]}), len(q["opts"]))

    def test_every_question_has_short_name_for_ledger(self):
        for b in site_core.load()["brands"][:60]:
            qs = build_site.owner_questions(b)
            self.assertTrue(all(q["short"] and len(q["short"]) <= 20 for q in qs), b["name"])
            self.assertEqual(len({q["short"] for q in qs}), len(qs), b["name"])

    def test_no_made_up_brand(self):
        """연습도 실제 브랜드의 자료로만 한다. 지어낸 가게가 코드나 화면에 남아 있으면 안 된다."""
        name = "연습" + "분식"
        for f in [*(site_core.ROOT / "src").glob("*.*"), *(site_core.ROOT / "scripts").glob("*.py")]:
            self.assertNotIn(name, f.read_text(encoding="utf-8"), f.name)
        self.assertFalse(hasattr(build_site, "practice_data"))


class Words(unittest.TestCase):
    def test_particles(self):
        self.assertEqual(site_core.josa("메가커피", "은는"), "메가커피는")
        self.assertEqual(site_core.josa("순대고집", "이가"), "순대고집이")
        self.assertEqual(site_core.josa("BBQ", "은는"), "BBQ은(는)")

    def test_search_key(self):
        self.assertEqual(site_core.norm("메가 커피(MEGA)"), "메가커피mega")

    def test_import_does_not_read_data(self):
        import subprocess
        code = "import sys; sys.path.insert(0, 'scripts'); import build_site, site_core; sys.exit(site_core._data is not None)"
        self.assertEqual(subprocess.run([sys.executable, "-c", code], cwd=site_core.ROOT).returncode, 0)


class LeadQuote(unittest.TestCase):
    def test_no_bad_word_only_and_whole_sentence_first(self):
        q = {"q": site_core.STARTUP_Q, "model": "가", "week": "2026-12-20"}
        b = brand(said=[q | {"text": "가나는 매출이 낮아 어렵습니다.", "score": 9}])
        self.assertIsNone(build_site.lead_said(b))
        b["said"] += [q | {"text": "가나 · 인기 · 안정", "score": 8}, q | {"text": "가나는 인기가 많은 분식집입니다.", "score": 1}]
        self.assertEqual(build_site.lead_said(b)["text"], "가나는 인기가 많은 분식집입니다.")

    def test_name_only_line_is_not_lead(self):
        q = {"q": site_core.STARTUP_Q, "model": "가", "week": "2026-12-20", "score": 9}
        self.assertIsNone(build_site.lead_said(brand(said=[q | {"text": "가나"}, q | {"text": "가나 / 메가커피 (1인 보쌈)"}])))
        self.assertFalse([b["name"] for b in site_core.load()["brands"] if (x := build_site.lead_said(b)) and len(x["text"]) < 15])

    def test_told_by_brand_is_not_a_claim(self):
        by = {b["name"]: b for b in site_core.load()["brands"]}
        self.assertEqual(build_site.low_close(by["왓더버거"]), [])
        self.assertNotIn(" · ", build_site.lead_said(by["메가커피"])["text"])


class LedgerAi(unittest.TestCase):
    """장부의 질문마다 놓는 AI 문장."""

    def test_topic_picks_startup_first_and_never_repeats(self):
        x = lambda text, week="2026-12-20": {"q": "q", "model": "가", "week": week, "text": text}
        both, sales, other = x("가나는 매출이 높고 폐점률이 낮습니다."), x("가나의 매출은 안정적입니다."), x("가나의 매출이 가장 높습니다.")
        got = build_data.topic_said([(True, 5, both), (True, 1, sales), (False, 9, other)])
        self.assertEqual(got["own"], both)
        self.assertEqual(got["sales"], sales)  # 점수가 낮아도 창업 질문의 답이 먼저, 이미 쓴 문장은 뺀다
        self.assertNotIn("near", got)

    def test_every_question_has_ai_line_or_says_none(self):
        for b in site_core.load()["brands"]:
            qs = build_site.owner_questions(b)
            texts = [q["ai"]["text"] for q in qs if "ai" in q]
            self.assertEqual(len(texts), len(set(texts)), b["name"])
            self.assertTrue(all(("ai" in q) != ("ai_note" in q) for q in qs), b["name"])

    def test_grid_adds_up(self):
        own = site_core.load()["facts"]["owner_advice"]
        cells = [k for r in own["grid"] for k in r["weeks"]]
        self.assertEqual(sum(k != "" for k in cells), own["answers"])
        self.assertEqual(cells.count("list"), own["list"])


class QuotePicking(unittest.TestCase):
    def test_low_close_claim(self):
        for text in ("낮은 폐점률을 유지", "폐점률 0.0%로 집계", "폐점률이 낮은 편", "폐업률 1% 미만"):
            self.assertTrue(build_data.LOW_CLOSE.search(text), text)
        for text in ("폐점률을 확인하세요", "업종 폐점률은 12.0%였습니다", "폐점률이 높은 브랜드"):
            self.assertFalse(build_data.LOW_CLOSE.search(text), text)

    def test_low_close_under_heading(self):
        said = lambda t: build_data.low_close_said(t, ["가나커피"], ["다라치킨", "마바분식"])
        self.assertEqual(said("가나커피는 폐점률이 낮은 편입니다."), ("가나커피는 폐점률이 낮은 편입니다.", ""))
        text, head = said("### 가나커피 (저가 커피)\n- 폐점률이 낮은 편입니다.")
        self.assertIn("폐점률이 낮은", text)
        self.assertIn("가나커피", head)
        self.assertIsNone(said("### 가나커피\n- 다라치킨은 폐점률이 낮은 편입니다."))  # 줄 안에 다른 브랜드가 있으면 그 브랜드의 말
        self.assertIsNone(said("### 다라치킨\n- 폐점률이 낮은 편입니다."))
        self.assertIsNone(said("### 가나커피처럼 안정적인 브랜드를 고르는 기준\n- 폐점률이 낮은 편입니다."))  # 설명이 섞인 제목은 쓰지 않는다

    def test_genrank_source(self):
        for url, ok in (("https://www.genrank.com/ko-kr/c/x", True), ("https://genrank.com", True), ("https://notgenrank.com/x", False), ("https://a.com/?u=genrank.com", False), (None, False)):
            self.assertEqual(build_data.is_genrank(url), ok, url)

    def test_fourteen_days(self):
        for text, ok in (("계약 14일 전에 받으세요", True), ("최소 2주 전", True), ("숙려기간", True), ("114일 동안", False), ("한 달 전에", False)):
            self.assertEqual(bool(build_data.DAYS14.search(text)), ok, text)

    def test_search_result_titles_are_not_quotes(self):
        self.assertEqual(list(build_data.sentences("[3] 창업 순위 글\n가나는 좋습니다. 다라도 있습니다.")), ["가나는 좋습니다.", "다라도 있습니다."])


class WeeklyGaps(unittest.TestCase):
    """받은 답에 빈 곳이 있으면 자료를 묶지 않는다."""
    W = ["2026-12-06", "2026-12-13", "2026-12-20"]

    def test_complete(self):
        self.assertEqual(build_data.problems(self.W, self.W[-1], {w: 5 for w in self.W}), [])

    def test_missing_week(self):
        self.assertTrue(any("12-13" in x for x in build_data.problems([self.W[0], self.W[2]], self.W[-1], {w: 5 for w in self.W})))
        self.assertTrue(any("12-20" in x for x in build_data.problems(self.W[:2], self.W[-1], {w: 5 for w in self.W})))  # 마지막 주를 못 받음

    def test_no_startup_answers(self):
        self.assertTrue(any("0편" in x for x in build_data.problems(self.W, self.W[-1], {self.W[0]: 5, self.W[1]: 5})))
        self.assertTrue(build_data.problems([], "2026-12-20", {}))

    def test_fewer_than_before(self):
        old = {"facts": {"weeks": [{"week": self.W[0], "answers": 8}]}}
        self.assertTrue(any("줄었" in x for x in build_data.problems(self.W, self.W[-1], {w: 5 for w in self.W}, old)))


class NewFacts(unittest.TestCase):
    """AI가 GenRank를 출처로 단 답, 계약 전에 알 것을 말한 답, 순위를 받은 원문에서 다시 센다."""
    @classmethod
    def setUpClass(cls):
        import json
        cls.data = site_core.load()
        cls.rank = {r["slug"]: r["rank"] for r in json.loads((build_data.GR / "rankings.json").read_text(encoding="utf-8"))["rankings"]}

    def test_genrank_cited_adds_up(self):
        g = self.data["facts"]["genrank_cited"]
        self.assertEqual(g["cited"], len(g["rows"]))
        self.assertEqual(g["cited"], sum(m["cited"] for m in g["by_model"]))
        self.assertEqual(g["cited"], sum(w["cited"] for w in g["by_week"]))
        self.assertEqual(g["answers"], sum(m["answers"] for m in g["by_model"]))
        self.assertTrue(all(build_data.is_genrank(r["url"]) for r in g["rows"]))

    def test_owner_advice_by_model_adds_up(self):
        a = self.data["facts"]["owner_advice"]
        self.assertEqual((sum(m["answers"] for m in a["by_model"]), sum(m["ask"] for m in a["by_model"])), (a["answers"], a["ask"]))

    def test_rank_is_from_genrank(self):
        ranked = [b for b in self.data["brands"] if b.get("rank")]
        self.assertTrue(ranked)
        for b in ranked:
            self.assertIn(b["rank"], self.rank.values(), b["name"])
            if b["slug"] in self.rank:
                self.assertLessEqual(b["rank"], self.rank[b["slug"]], b["name"])


if __name__ == "__main__":
    unittest.main()
