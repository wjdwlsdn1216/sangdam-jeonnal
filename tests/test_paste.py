"""명단 붙여 넣기(src/paste.js). 브라우저에서 돌려야 해서 Playwright가 없으면 건너뛴다. 번호는 모두 지어낸 것이다."""
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

SRC = Path(__file__).resolve().parent.parent / "src" / "paste.js"
# (이름, 붙여 넣은 글, 읽혀야 하는 [상호, 번호], 못 읽은 줄 수)
CASES = [
    ("보통 줄", "1. 강남점, 서울 강남구, 02-000-0001", [["강남점", "02-000-0001"]], 0),
    ("표에서 복사", "2\t역삼점\t서울 강남구 역삼로 1\t031-000-0002", [["역삼점", "031-000-0002"]], 0),
    ("앞 번호만", "1 강남점 010-0000-0003", [["강남점", "010-0000-0003"]], 0),
    ("동그라미 번호", "① 강남점 02-000-0001", [["강남점", "02-000-0001"]], 0),
    ("긴 줄표", "강남점 02–000—0001", [["강남점", "02-000-0001"]], 0),
    ("전각 숫자", "강남점　０２－０００－０００１", [["강남점", "02-000-0001"]], 0),
    ("하이픈 없는 대표번호", "강남점 15880000", [["강남점", "1588-0000"]], 0),
    ("하이픈 없는 휴대전화", "강남점 01000000003", [["강남점", "010-0000-0003"]], 0),
    ("한 가게에 번호 둘", "강남점 02-000-0001 / 010-0000-0003", [["강남점", "02-000-0001"]], 0),
    ("한 줄에 가게 둘", "강남점 02-000-0001 역삼점 02-000-0002", [["강남점", "02-000-0001"], ["역삼점", "02-000-0002"]], 0),
    ("상호, 주소, 번호 세 줄", "강남점\n서울 강남구 테헤란로 1\n02-000-0001\n역삼점\n서울 강남구 역삼로 2\n02-000-0002", [["강남점", "02-000-0001"], ["역삼점", "02-000-0002"]], 0),
    ("머리말", "상호: 강남점\n주소: 서울 강남구 테헤란로 1\n전화번호: 02-000-0001", [["강남점", "02-000-0001"]], 0),
    ("한 줄 머리말", "상호: 강남점 / 전화: 02-000-0001", [["강남점", "02-000-0001"]], 0),
    ("CSV 따옴표", '"강남점","서울 강남구, 1층","02-000-0001"', [["강남점", "02-000-0001"]], 0),
    ("머리글 줄은 건너뜀", "상호,주소,전화번호\n강남점,서울 강남구,02-000-0001", [["강남점", "02-000-0001"]], 0),
    ("번호가 앞", "02-000-0001 강남점", [["강남점", "02-000-0001"]], 0),
    ("띄어 쓴 주소", "강남점 서울 강남구 테헤란로 1 02-000-0001", [["강남점", "02-000-0001"]], 0),
    ("못 읽은 줄을 알림", "강남점 02-000-0001\n역삼점 번호 모름\n서초점 123-45", [["강남점", "02-000-0001"]], 2),
    ("읽을 것이 없음", "안녕하세요", [], 1),
]


@unittest.skipUnless(sync_playwright, "Playwright 없음")
class Paste(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch()
        cls.addClassCleanup(cls.browser.close)
        cls.page = cls.browser.new_page()
        cls.page.add_script_tag(path=str(SRC))

    def test_cases(self):
        for name, text, want, missed in CASES:
            with self.subTest(name):
                got = self.page.evaluate("t => YTPaste.parse(t)", text)
                self.assertEqual([[r["name"], r["phone"]] for r in got["rows"]], want)
                self.assertEqual(len(got["missed"]), missed, got["missed"])

    def test_extra_number_is_counted(self):
        self.assertEqual(self.page.evaluate("YTPaste.parse('강남점 02-000-0001 / 010-0000-0003').extra"), 1)


if __name__ == "__main__":
    unittest.main()
