"""사람이 쓰는 순서대로 눌러 보는 조작 시험. 휴대폰 폭 375에서 찾기부터 지우기까지 돌고, 폭 여섯 가지에서 넘침과 누르는 칸 크기를 잰다.

쓰는 법: python scripts/walkthrough.py [--port 8773] [--shots 폴더]
Playwright(파이썬)와 Chromium이 있어야 한다. 서버는 이 프로그램 안에서 돌고 끝나면 함께 닫힌다. 하나라도 틀리면 종료 코드 1.
"""
import argparse
import json
import re
import sys
import threading
from datetime import date, datetime, timedelta
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import SITE, Handler, fill_ten  # noqa: E402

DATA = json.loads((SITE.parent / "data" / "brands.json").read_text(encoding="utf-8"))
WIDTHS = [320, 375, 390, 430, 768, 1366]
PAGES = ["/", "/brand/메가커피/", "/brand/순대고집/", "/brand/방가삼대-얼큰한뼈해장국/", "/call/", "/note/", "/call/?b=메가커피", "/call/?b=메가커피&practice=1", "/note/?b=메가커피&practice=1", "/compare/", "/compare/?b=메가커피,컴포즈커피,맘스터치",
         "/found/", "/list/", "/about/", "/sector/커피/", "/q/restaurant-brands-best-general-7/", "/404.html"]
# 글 속 링크는 줄 안의 글자라 빼고, 단추·입력·메뉴·목록의 링크만 잰다
SMALL = """() => [...document.querySelectorAll('button, .btn, input:not([type=checkbox]), select, textarea, summary, label.check, .pickbox, nav a, .mark, .linklist a, .footlinks a, .brands a, .crumb a, .quick a, .near a, .ledger th a, .cmp a, .gr, .grline a, .now-line a, .ten-ask a')].filter(e => !e.matches('.src .gr, .pairline .gr'))
  .filter(e => e.offsetParent && !e.closest('[hidden]')).map(e => [e.getBoundingClientRect(), (e.className || e.tagName) + ' ' + (e.textContent || '').trim().slice(0, 14)])
  .filter(([r]) => r.width && (r.height < 43.5 || r.width < 43.5)).map(([r, t]) => `${t} ${Math.round(r.width)}x${Math.round(r.height)}`)"""
FONT = """() => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let min = 99, t = ''; while (w.nextNode()) { const e = w.currentNode.parentElement; if (!w.currentNode.data.trim() || !e.offsetParent || e.closest('.sr,[aria-hidden=true],script')) continue; const s = parseFloat(getComputedStyle(e).fontSize); if (s < min) { min = s; t = w.currentNode.data.trim().slice(0, 20); } } return [min, t]; }"""
OVER = "document.documentElement.scrollWidth - document.documentElement.clientWidth"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="조작 시험")
    ap.add_argument("--port", type=int, default=8773)
    ap.add_argument("--shots", type=Path)
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    found = re.search(r'href="([^"]*)/assets/style\.css"', (SITE / "index.html").read_text(encoding="utf-8"))
    Handler.base = base = found.group(1)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{args.port}{base}"
    bad, good, errors, outside = [], 0, [], set()

    def check(name, ok, detail=""):
        nonlocal good
        good += bool(ok)
        if not ok:
            bad.append(f"{name} {detail}")
        print("[통과]" if ok else "[실패]", name, "" if ok else detail)

    def watch(page):
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: outside.add(r.url) if not r.url.startswith((root, "blob:", "data:")) else None)

    def shot(page, name, full=False):
        if args.shots:
            args.shots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=args.shots / f"{name}.png", full_page=full)

    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={"width": 375, "height": 812}, locale="ko-KR", has_touch=True, is_mobile=True, accept_downloads=True)
            ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            p = ctx.new_page()
            watch(p)
            clip = lambda: p.evaluate("navigator.clipboard.readText()")
            n_done = lambda: int(p.locator(".count b").inner_text())

            # 첫 화면과 찾기
            p.goto(root + "/")
            shot(p, "01-home")
            low = p.locator("#ask-ten").bounding_box()
            check("도구가 첫 화면 안에: 검색, 쪽지 열 장, 큰 단추", low["y"] + low["height"] <= 700 and p.locator("#f-name").bounding_box()["y"] < 260 and p.locator("#hero-tabs li").count() == 10, str(low))
            order = p.evaluate("['#home-title', '#f-name', '.quick', '#hero-ai', '#hero-tabs', '#ask-ten', '#hero-book', '.strip', '.loop'].map(s => document.querySelector(s).getBoundingClientRect().top)")
            check("차례: 제목, 검색, 바로 가기, AI가 한 말, 쪽지, 단추, 빈 장부, 점주에게 물어보라, AI 순위", order == sorted(order), str(order))
            check("첫 화면에 빈 장부 한 줄(질문 하나, 열 칸)", p.locator("#hero-book h3").count() == 1 and p.locator("#hero-book .cells li").count() == 10 and "통화하면 채워집니다" in p.locator("#hero-book").inner_text())
            hero = p.locator("#hero-ai").inner_text()
            check("쪽지 위에 AI가 한 말: 문장, AI, 측정 주, GenRank 링크, AI 1 : 점주 0", "AI 1 : 점주 0" in hero and "측정 주 20" in hero and p.locator("#hero-ai figcaption a[href*='genrank.com/ko-kr/e/']").count() == 1 and len(p.locator("#hero-ai blockquote").inner_text()) > 15, hero)
            say = p.locator("#ask-ten").inner_text()
            p.click("#ask-ten")
            at = p.evaluate("[document.activeElement.id, document.querySelector('#f-name').getBoundingClientRect().top]")
            check("브랜드를 안 고르고 누르면 검색 칸으로 가서 알림", say == "번호 열 개 달라고 문자 보내기" and at[0] == "f-name" and 0 <= at[1] < 500 and p.locator("#ask-first").inner_text() == "브랜드를 먼저 고르세요." and p.url == root + "/", f"{say} {at} {p.url}")
            check("쪽지 줄은 전체가 링크 하나", p.locator("#hero-tabs a").count() == 1 and p.locator("#hero-tabs li a").count() == 0)
            check("첫 화면 목록 12개", p.locator("#brand-list li.on").count() == 12)
            for word, want in (("메가 커피", "메가커피"), ("엽떡", "동대문 엽기떡볶이"), ("비비큐", "BBQ"), ("MEGA", "메가커피")):
                p.fill("#f-name", word)
                check(f"'{word}'로 찾기", p.locator("#brand-list li.on b").first.inner_text() == want)
            box = p.locator("#brand-list li.on").first.bounding_box()
            check("찾은 결과가 자판 위에 보임(위에서 400px 안)", box["y"] + box["height"] <= 400 and p.locator("#f-name").bounding_box()["y"] >= 0, str(box))
            shot(p, "02-search")
            href = p.locator("#ask-ten").get_attribute("href")
            p.fill("#f-name", "맘스터치")
            p.wait_for_function("document.querySelector('#hero-ai').dataset.b === '맘스터치'")
            hero = p.locator("#hero-ai").inner_text()
            check("고른 브랜드의 AI 말과 이번 측정 주, 순위가 바로 나옴", "맘스터치, AI가 한 말" in hero and "이번 측정 주(" in hero and "종이 말함" in hero and "위" in hero and p.locator("#hero-ai blockquote").count() == 1, hero)
            p.fill("#f-name", "MEGA")
            p.wait_for_function("document.querySelector('#hero-ai').dataset.b === '메가커피'")
            check("찾으면 큰 단추가 그 브랜드의 문자가 됨", href.startswith("sms:") and quote("메가커피 가맹 상담") in href, href[:80])
            check("브랜드를 찾으면 먼저 고르라는 말이 사라짐", not p.locator("#ask-first").is_visible())
            check("결과가 하나면 업종·차례 고르기가 끼지 않음", p.locator("#brand-list li.on").count() == 1 and not p.locator(".filters").is_visible())
            p.fill("#f-name", "없는브랜드")
            check("없는 이름 안내", p.locator("#f-empty").is_visible())
            check("목록에 없는 이름의 문구", "이 목록에 없습니다" in p.locator("#f-empty").inner_text() and "AI 답에 없습니다" not in p.locator("#f-empty").inner_text())
            for word in ("써브웨이", "서브웨이"):
                p.fill("#f-name", word)
                check(f"공정위 자료에 없는 '{word}'는 편수와 까닭을 알림", "편에 나오지만" in p.locator("#f-hint").inner_text(), p.locator("#f-hint").inner_text())
            p.fill("#f-name", "메가거피")
            check("오타에 비슷한 이름만", p.locator("#f-hint").inner_text().strip() == "메가커피를 찾으셨나요?" and not p.locator("#f-none").is_visible() and not p.locator(".filters").is_visible(), p.locator("#f-hint").inner_text())
            shot(p, "02-typo")
            p.locator("#f-hint a").first.click()
            p.wait_for_url("**/brand/**")
            p.go_back()
            p.wait_for_selector("#f-empty:not([hidden])")
            check("뒤로 가면 찾던 말이 남음", p.input_value("#f-name") == "메가거피")
            p.click("#f-clear")
            check("검색 지우기", p.locator("#brand-list li.on").count() == 12 and not p.locator("#f-empty").is_visible())
            p.select_option("#f-sort", "cost")
            costs = [int(x) for x in p.eval_on_selector_all("#brand-list li", "e => e.map(x => x.dataset.cost)")]
            check("이례적이거나 빈 비용은 맨 뒤", 0 not in costs[: len([c for c in costs if c])])
            p.select_option("#f-sector", "커피")
            check("업종 고르기", all(x == "커피" for x in p.eval_on_selector_all("#brand-list li.on", "e => e.map(x => x.dataset.sector)")))
            check("업종만 고르면 결과가 업종 칸 아래(목록 자리 그대로)", p.locator("#found-slot #brand-section").count() == 0 and p.locator("#brand-list li.on").first.bounding_box()["y"] > p.locator("#f-sector").bounding_box()["y"])
            p.select_option("#f-sector", "")
            p.fill("#f-name", "메가커피")
            p.locator("#brand-list li.on a").first.click()

            # 브랜드 페이지
            p.wait_for_url("**/brand/**")
            shot(p, "03-brand")
            shot(p, "03-brand-full", True)
            fold = p.locator(".flyer .two dd").evaluate_all("e => e.map(x => x.getBoundingClientRect().bottom)")
            check("첫 화면에 끝난 계약과 명의 변경이 보이고 가리는 것이 없음", max(fold) < 812 and not p.locator(".callbar").is_visible(), str(fold))
            p.evaluate("window.scrollTo(0, 1500)")
            p.wait_for_selector(".callbar.on")
            check("내려가면 고정 단추가 나옴", p.locator(".callbar").is_visible())
            p.evaluate("window.scrollTo(0, 0)")
            order = p.evaluate("[document.querySelector('blockquote').getBoundingClientRect().top, document.querySelector('.flyer').getBoundingClientRect().top]")
            check("AI가 한 말이 숫자보다 먼저", order[0] < order[1])
            p.click(".copy-request")
            p.wait_for_function("document.querySelector('#request .copied').textContent")
            check("명단 요청 문자 복사", "인근가맹점 현황문서" in clip() and "메가커피" in clip())
            check("본사 상담 질문은 접혀 있음", not p.locator("#hq input").first.is_visible())
            p.click("#hq summary")
            p.locator("#hq input").first.uncheck()
            p.click(".copy-sheet")
            p.wait_for_function("document.querySelector('#hq .copied').textContent")
            check("표시를 지운 질문은 복사에서 빠짐", clip().count("근거:") == p.locator("#hq li").count() - 1)
            # 날짜: 세 문서 가운데 가장 늦은 날
            d0 = date.today()
            p.fill("[data-doc=info]", d0.isoformat())
            p.fill("[data-doc=list]", (d0 + timedelta(3)).isoformat())
            p.fill("[data-doc=contract]", (d0 + timedelta(1)).isoformat())
            say = lambda d: f"{d.year}년 {d.month}월 {d.day}일"
            check("14일: 가장 늦게 받은 명단부터", say(d0 + timedelta(18)) in p.locator(".when").inner_text(), p.locator(".when").inner_text())
            p.locator("[data-doc=lawyer]").check()  # 정보공개서·명단은 7일, 가맹계약서는 그대로 14일
            check("정보공개서만 자문: 가맹계약서 14일이 가장 늦음", say(d0 + timedelta(16)) in p.locator(".when").inner_text(), p.locator(".when").inner_text())
            p.locator("[data-doc=clawyer]").check()
            check("둘 다 자문: 명단 7일이 가장 늦음", say(d0 + timedelta(11)) in p.locator(".when").inner_text(), p.locator(".when").inner_text())
            p.locator("[data-doc=lawyer]").uncheck()
            p.locator("[data-doc=clawyer]").uncheck()
            sat = d0 + timedelta((5 - d0.weekday()) % 7 + 7)  # 받은 날부터 14일째가 토요일
            seen = p.evaluate("([a, b]) => [a, b].map(x => YT.plan({ info: x }).weekend)", [sat.isoformat(), (sat + timedelta(3)).isoformat()])
            check("마지막 날이 토요일이면 표시, 평일이면 없음", seen == [True, False], str(seen))
            p.fill("[data-doc=info]", "2020-12-20")
            check("터무니없는 연도 안내", "연도를 다시" in p.locator(".date-out").inner_text())
            p.fill("[data-doc=info]", "2030-12-20")
            check("먼 앞날도 안내", "연도를 다시" in p.locator(".date-out").inner_text())
            p.fill("[data-doc=info]", d0.isoformat())
            p2 = ctx.new_page()  # 다른 탭에서 날짜를 고치면 이 탭도 따라온다
            watch(p2)
            p2.goto(p.url)
            p2.fill("[data-doc=contract]", (d0 + timedelta(2)).isoformat())
            p.wait_for_function("v => document.querySelector('[data-doc=contract]').value === v", arg=(d0 + timedelta(2)).isoformat())
            check("두 탭의 날짜가 맞춰짐", p.input_value("[data-doc=list]") == (d0 + timedelta(3)).isoformat())
            p2.close()
            p.locator("#days").scroll_into_view_if_needed()
            shot(p, "04-days")
            with p.expect_download() as dl:
                p.click(".ics")
            ics = Path(dl.value.path()).read_bytes().decode("utf-8")
            check("달력 파일", ics.count("BEGIN:VEVENT") == 11 and ics.replace("\r\n ", "").count("/call/?b=" + quote("메가커피")) >= 11 and (d0 + timedelta(18)).strftime("DTSTART;VALUE=DATE:%Y%m%d") in ics and max(len(x.encode()) for x in ics.split("\r\n")) <= 75)
            p.reload()
            check("새로 고침 뒤 날짜와 표시 유지", p.input_value("[data-doc=list]") == (d0 + timedelta(3)).isoformat() and not p.locator("#hq input").first.is_checked())

            # 실제 브랜드의 질문으로 하는 연습: 지어낸 답이 없고, 진짜 기록과 섞이지 않는다
            p.goto(root + f"/call/?b={quote('메가커피')}&practice=1")
            p.wait_for_selector(".big.go")
            p.click(".big.go")
            p.click("#begin")
            check("실제 브랜드 연습에는 지어낸 답 없음", "/" in p.locator(".step").inner_text() and "441곳" in p.locator(".q-why").inner_text())
            shot(p, "09b-try-question")
            total = int(p.locator(".step").inner_text().split("/")[1])
            for i in range(total):
                p.wait_for_function(f"document.querySelector('.step').textContent.startsWith('질문 {i + 1} ')")
                p.locator(".ans").nth(1).click()
            p.click("#finish")
            check("연습 한 통 뒤 쪽지 한 장이 장부에 붙음", n_done() == 1 and p.locator("#call-app .tabs .torn").count() == 1 and p.locator(".book .new").count() == total and p.locator(".stick").count() == 1)
            p.click(".to-note")
            p.wait_for_selector(".backs li")
            shot(p, "09c-try-note")
            p.go_back()
            p.goto(root + "/")
            check("연습 한 통은 첫 화면의 통화 수에 들지 않음", "1통" not in p.locator("#home-title").inner_text(), p.locator("#home-title").inner_text())
            fill_ten(p, "메가커피", "메가커피")
            p.goto(root + f"/note/?b={quote('메가커피')}&practice=1")
            p.wait_for_selector(".book")
            nq = p.locator(".book > li").count()
            check("장부: 질문마다 열 칸", nq == total and p.locator(".book .cells.no-print li").count() == nq * 10)
            tops = p.evaluate("[...document.querySelectorAll('.book > li')].map(li => [li.querySelector('.ai-said, .ai-none'), li.querySelector('.cells'), li.querySelector('.beside')].map(x => x ? x.getBoundingClientRect().top : -1))")
            check("장부 줄마다 AI가 한 말, 점주 열 칸, 신고 숫자 차례", all(0 < a < b < c for a, b, c in ([y + 9999 for y in t] if min(t) != -1 else [0, 0, 0] for t in tops)), str(tops))
            check("장부 첫 줄에 AI 1 : 점주 9(답 안 함 하나를 뺌)", "AI 1 : 점주 9" in p.locator(".book > li").first.inner_text())
            own = p.locator(".book > li").first
            check("장부의 답 분포가 넣은 답과 같음", own.locator(".sum").inner_text() == "넘겨받았음 6 · 처음부터 했음 3 · 답 안 함 1", own.locator(".sum").inner_text())
            check("되물을 답 칸 수가 분포와 같음", own.locator(".no-print .back").count() == 6 and own.locator(".no-print .none").count() == 1)
            check("되물을 말 세 가지는 연습 답에서", p.locator(".backs li").count() == 3 and "연습 답에서 나온 말" in p.locator(".backs").inner_text())
            sorted_ = own.locator(".paper-only li").evaluate_all("e => e.map(x => x.className)")
            check("인쇄용 칸은 답 종류대로 다시 세움", sorted_ == ["back"] * 6 + ["other"] * 3 + ["none"], str(sorted_))
            shot(p, "09d-ten", True)
            check("실제 브랜드 연습 결과에 연습 표시", "실제 점주 답이 아닙니다" in p.locator(".practice").inner_text())
            p.click("#copy")
            p.wait_for_function("document.querySelector('.backs .copied').textContent")
            check("실제 브랜드 연습 복사문 첫 줄이 연습 표시", clip().startswith("※ 연습입니다. 실제 점주 답이 아닙니다."))
            check("연습이 진짜 기록에 섞이지 않음", p.evaluate("(JSON.parse(localStorage.getItem('yeoltong:case:메가커피') || '{}').owners || []).length") == 0)

            # 앞에서 적은 날짜는 비우고 시작한다
            p.evaluate("() => { const k = 'yeoltong:case:메가커피', c = JSON.parse(localStorage.getItem(k)); c.docs = {}; localStorage.setItem(k, JSON.stringify(c)) }")
            # 실제 브랜드: 명단 붙여 넣기, 한 통, 거절, 결과, 번호가 새지 않는지
            p.goto(root + f"/call/?b={quote('메가커피')}")
            p.wait_for_selector("#one")
            shot(p, "10-real-empty")
            first = p.locator("#call-app a.btn, #call-app button").first
            check("명단이 없으면 첫 단추가 문자 보내기", first.inner_text() == "번호 열 개 달라고 문자 보내기" and (first.get_attribute("href") or "").startswith("sms:"))
            p.click(".add summary")
            p.fill("#paste", "1. 시험하나점, 서울 어디, 02-000-0001\n2\t시험둘점\t경기 어디\t031-000-0002\n시험셋점 010-0000-0003\n설명 줄")
            p.click("#paste-go")
            check("명단 붙여 넣기", p.locator(".owners li").count() == 3 and "시험둘점" in p.locator(".owners").inner_text(), p.locator(".owners").inner_text())
            check("못 읽은 줄 알림", "1줄" in p.locator("#list-msg").inner_text() and "설명 줄" in p.locator("#list-msg").inner_text(), p.locator("#list-msg").inner_text())
            check("쪽지에 적은 가게 이름, 나머지는 번호 자리", p.locator(".tabs .shop").all_inner_texts() == ["시험하나점", "시험둘점", "시험셋점"] and p.locator(".tabs li").count() == 10)
            check("명단을 넣으면 받은 날을 물음", p.locator(".got").is_visible() and "언제 받았나요" in p.locator(".got").inner_text())
            p.click("#got-today")
            check("오늘 받았다고 하면 계약할 수 있는 날이 나옴", say(d0 + timedelta(15)).split("년 ")[1] in p.locator(".open-day").inner_text() and p.locator(".got").count() == 0, p.locator(".count").inner_text())
            p.locator(".owners .x").nth(1).click()
            check("지우기 전에 물음", p.locator(".owners li").count() == 3 and p.locator(".x-yes").is_visible())
            p.click(".x-yes")
            check("지운 뒤 초점이 되돌리기에", p.locator(".owners li").count() == 2 and p.evaluate("document.activeElement.id") == "undo")
            p.click("#undo")
            check("되돌리기", p.locator(".owners li").count() == 3 and "시험둘점" in p.locator(".owners li").nth(1).inner_text())
            p.fill("#one [name=phone]", "123")
            p.click("#one button")
            check("잘못된 번호 안내", "다시 봐" in p.locator("#add-msg").inner_text())
            shot(p, "11-real-list")
            p.click(".big.go")
            check("전화 걸기 주소", p.locator("a.tel").get_attribute("href") == "tel:020000001")
            shot(p, "12-real-call")
            for where in ("통화 화면", "명단"):
                p.emulate_media(media="print")
                text = p.locator("body").inner_text()
                check(f"{where} 인쇄에 이름·번호 없음", not re.search(r"시험|0000", text) and "브랜드 페이지에서 인쇄" in text, text)
                p.emulate_media(media="screen")
                if where == "통화 화면":
                    p.go_back()
                    p.wait_for_selector(".owners")
                    check("통화 중 뒤로 가면 명단", "/call/" in p.url and p.locator(".owners li").count() == 3)
            p.click(".big.go")
            p.click("#begin")
            check("질문 화면에서는 다시 걸기 한 줄만", p.locator("a.tel").count() == 0 and p.locator(".redial a").get_attribute("href") == "tel:020000001" and p.locator(".foot-call").is_visible() and not p.locator(".wipe").is_visible())
            p.fill("#memo", "비밀메모")
            total = int(p.locator(".step").inner_text().split("/")[1])
            for i in range(total):
                p.wait_for_function(f"document.querySelector('.step').textContent.startsWith('질문 {i + 1} ')")
                p.locator(".ans").nth(1).click()
            low = p.locator("#finish").bounding_box()
            check("마치는 단추가 첫 화면 안에", low["y"] + low["height"] <= 812, str(low))
            shot(p, "12b-real-last")
            p.click("#finish")
            check("뜯긴 쪽지는 그 가게의 것", p.locator(".tabs li").first.get_attribute("data-name") == "시험하나점" and "torn" in p.locator(".tabs li").first.get_attribute("class") and p.locator(".tabs .torn").count() == 1)
            low = p.locator(".after-tear .to-note").bounding_box()
            check("다음 단추가 쪽지 줄 바로 아래, 첫 화면 안에", low["y"] + low["height"] <= 812 and low["y"] < p.locator(".book").bounding_box()["y"], str(low))
            check("날아가 붙는 쪽지에 가게 이름, 첫 칸에만 답", p.locator(".stick").text_content() == "시험하나점" and p.locator(".book .cells.no-print li:first-child:not(:empty)").count() == total and p.locator(".book .cells.no-print li:not(:first-child):not(:empty)").count() == 0)
            p.wait_for_timeout(3200)
            check("움직임이 끝나면 쪽지는 사라지고 답이 남음", p.evaluate("getComputedStyle(document.querySelector('.stick')).opacity") == "0" and p.evaluate("getComputedStyle(document.querySelector('.book .new')).opacity") == "1")
            shot(p, "12c-real-torn")
            p.click("#back")
            p.locator(".owners .go").first.click()
            check("마친 통화는 답부터 보임", p.locator(".given").is_visible() and p.locator("[data-s=noanswer]").count() == 0)
            p.click("#edit")
            p.click("#prev")
            check("고치다 돌아가도 집계에 남음", p.evaluate("JSON.parse(localStorage.getItem('yeoltong:case:메가커피')).owners[0].status") == "done")
            p.click("#back")
            p.locator(".owners .go").nth(1).click()
            p.click("[data-s=refused]")
            p.wait_for_selector(".owners")
            p.reload()
            p.wait_for_selector(".owners")
            check("새로 고침 뒤 통화 기록 유지", n_done() == 1 and "거절함" in p.locator(".owners").inner_text())
            p.goto(root + f"/note/?b={quote('메가커피')}")
            p.wait_for_selector(".backs li")
            shot(p, "13-real-note-full", True)
            check("한 명이면 통화한 점주라고 적음", "답한 점주 1명" not in p.locator(".backs").inner_text() and "통화한 점주" in p.locator(".backs").inner_text())
            check("결과 화면 제목", p.locator("h1").inner_text() == "메가커피 점주 1명의 답" and not re.search("시험", p.locator(".sheetnow").inner_text().replace("에 이어서 걸기", "").replace("시험셋점", "")))
            check("진짜 결과: 점주 답에서 나온 말, 연습 표시 없음", "점주 답에서 나온 말" in p.locator(".backs").inner_text() and p.locator(".practice").count() == 0)
            p.click("#copy")
            p.wait_for_function("document.querySelector('.backs .copied').textContent")
            text = clip()
            check("복사에 이름·번호·메모 없음", not re.search(r"시험|0000|비밀메모", text) and "본사에 되물을 말" in text and "GenRank.com" in text and "/e/" in text and "짐작될 수" in text, text)
            # 공유 시트: 되면 그 글이 가고, 안 되면 복사로 넘어가고, 닫으면 가만히 있는다
            p.evaluate("navigator.share = d => { window.sent = d; return Promise.resolve() }")
            p.click("#share")
            sent = p.evaluate("window.sent.title + window.sent.text + (window.sent.url || '')")
            check("공유하는 글에 이름·번호·메모 없음", "점주 1명의 답" in sent and not re.search(r"시험|0000|비밀메모", sent), sent)
            p.evaluate("() => { document.querySelector('.backs .copied').textContent = ''; navigator.share = () => Promise.reject(new DOMException('x', 'AbortError')) }")
            p.click("#share")
            p.wait_for_timeout(200)
            check("공유 창을 닫으면 아무 말 없음", p.locator(".backs .copied").inner_text() == "")
            p.evaluate("() => { navigator.clipboard.writeText('빈칸'); navigator.share = () => Promise.reject(new DOMException('x', 'NotAllowedError')) }")
            p.click("#share")
            p.wait_for_function("document.querySelector('.backs .copied').textContent")
            check("공유가 안 되면 글로 복사하고 알림", "글로 복사했습니다" in p.locator(".backs .copied").inner_text() and "본사에 되물을 말" in clip(), p.locator(".backs .copied").inner_text())
            check("주소에 번호 없음", "000" not in p.url)
            shown = p.evaluate("() => { document.body.dataset.print = 'note'; return 1 }")
            p.emulate_media(media="print")
            check("인쇄에는 다시 세운 칸만 나옴", not p.locator(".book .cells.no-print").first.is_visible() and p.locator(".book .paper-only").first.is_visible() and not p.locator(".heads").is_visible())
            check("인쇄에 이름·번호 없음", shown and not re.search(r"시험|000-", p.locator("main").inner_text()))
            p.emulate_media(media="screen")
            p.goto(root + "/")
            check("다시 온 첫 화면: 몇 통 남았는지가 제목", p.locator("#home-title").inner_text() == "메가커피 1통 했습니다.\n9통 남았습니다.", p.locator("#home-title").inner_text())
            big = p.locator("#resume .btn.big")
            low = big.bounding_box()
            check("다시 온 첫 화면: 다음 점주에게 이어서 걸기", big.inner_text() == "다음 점주에게 이어서 걸기" and "시험" not in p.locator("main").inner_text() and low["y"] + low["height"] <= 600, big.inner_text())
            check("다시 온 첫 화면: 계약할 수 있는 날", "부터" in p.locator(".now-line").inner_text() and "남음" in p.locator(".now-line").inner_text(), p.locator(".now-line").inner_text())
            check("다시 온 첫 화면: 처음 온 사람의 쪽지와 단추는 숨김", not p.locator("#hero-tabs").is_visible() and not p.locator("#ask-ten").is_visible() and not p.locator("#hero-book").is_visible())
            check("새 측정이 없으면 알림도 없음", p.locator(".news").count() == 0)
            shot(p, "14-resume")

            p.evaluate("() => { const k = 'yeoltong:case:메가커피', c = JSON.parse(localStorage.getItem(k)); c.week = '2026-12-13'; localStorage.setItem(k, JSON.stringify(c)) }")
            p.reload()
            check("새 측정이 나오면 첫 화면에 알림", "새 측정" in p.locator("#resume").inner_text())

            now = p.locator(".news").inner_text()
            check("새 측정 알림에 이번 주 편수", re.search(r"이번 \d+편", now) is not None, now)
            p.reload()
            check("눌러 보기 전에는 알림이 남음", p.locator(".news").count() == 1)
            p.click(".saw")
            p.wait_for_url("**/brand/**")
            p.goto(root + "/")
            check("눌러 본 뒤에는 알림이 꺼짐", p.locator(".news").count() == 0)
            p.click("#resume .btn.big")
            p.wait_for_selector("a.tel")
            check("이어서 걸기는 그 점주의 통화 화면으로 바로", p.locator(".call-top b").inner_text() == "시험셋점" and "go=" not in p.url)
            p.goto(root + "/")

            # 나란히 보기
            for s in ("메가커피", "컴포즈"):
                p.fill("#f-name", s)
                p.locator("#brand-list li.on .pickbox").first.click()
            p.click("#pickbar-go")
            p.wait_for_selector(".cmp")
            shot(p, "15-compare", True)
            check("나란히 보기 표 하나, 점주 답 포함", p.locator(".cmp thead th").count() == 3 and "내가 전화한 점주" in p.locator(".cmp").inner_text())
            p.click(".budgetbox summary")
            p.fill(".budget", "5000")
            check("준비 자금 견주기", "준비 자금보다" in p.locator(".cmp").inner_text())
            p.locator(".rm").first.click()
            check("빼면 주소도 바뀜", quote("메가커피") not in p.url and quote("컴포즈커피") in p.url)
            p.goto(root + f"/compare/?b={quote('맘스터치')}")
            p.wait_for_selector(".cmp")
            check("받은 주소가 내 목록을 덮지 않음", p.evaluate("JSON.parse(localStorage.getItem('yeoltong:picks')).map(x => x.slug).join()") == "컴포즈커피")

            # 모두 지우기
            p.click(".wipe-ask")
            p.click(".wipe-yes")
            p.wait_for_selector("#store-warning:not([hidden])")
            box = p.locator("#store-warning").bounding_box()
            p.wait_for_timeout(400)
            check("지웠다는 안내가 화면 안에 보임", 0 <= p.locator("#store-warning").bounding_box()["y"] < 700, str(box))
            check("전체 지우기", p.evaluate("Object.keys(localStorage).length") == 0)
            p.goto(root + "/")
            check("지운 뒤 이어 하기 없음", not p.locator("#resume").is_visible())
            check("콘솔 오류 0", not errors, str(errors))
            errors.clear()

            # 명단 열 곳이 꽉 차고 읽지 못한 줄이 있을 때
            p.goto(root + f"/call/?b={quote('메가커피')}")
            p.wait_for_selector("#one")
            p.click(".add summary")
            p.fill("#paste", "\n".join(f"시험{i}점 02-000-{i:04d}" for i in range(1, 11)) + "\n담당 부서 안내")
            p.click("#paste-go")
            say = p.locator("#list-msg").inner_text()
            check("열 곳이 차면 넣지 않은 줄을 알림", say == "열 곳을 모두 적었습니다. 전화번호를 찾지 못한 1줄은 넣지 않았습니다: “담당 부서 안내”." and p.locator("#paste").count() == 0 and p.locator("#list-msg").bounding_box()["y"] < p.locator(".big.go").bounding_box()["y"], say)
            shot(p, "16-full-list")
            p.evaluate("localStorage.clear()")
            p.goto(root + "/compare/")
            check("빈 나란히 보기: 단추와 예시, 자금 칸 없음", p.locator("#compare .btn").is_visible() and not p.locator(".budgetbox").is_visible())
            p.click(".linkline a")
            p.wait_for_selector(".cmp")
            check("같은 AI 문장은 되풀이하지 않음", "왼쪽과 같은 문장" in p.locator(".saidrow").inner_text() and p.locator(".budgetbox").is_visible())

            # 저장이 막힌 브라우저
            ctx2 = br.new_context(viewport={"width": 375, "height": 812})
            ctx2.add_init_script("Storage.prototype.setItem = function () { throw new Error('막힘') }")
            q = ctx2.new_page()
            q.goto(root + "/call/?b=" + quote("메가커피") + "&practice=1")
            q.wait_for_selector(".big.go")
            check("저장이 막히면 알림", q.locator("#store-warning").is_visible())
            q.click(".big.go")
            check("저장이 막혀도 통화 화면은 움직임", q.locator("#begin").is_visible())
            q.click("#begin")
            total = int(q.locator(".step").inner_text().split("/")[1])
            for i in range(total):
                q.wait_for_function(f"document.querySelector('.step').textContent.startsWith('질문 {i + 1} ')")
                q.locator(".ans").first.click()
            q.click("#finish")
            q.click(".to-note")
            q.wait_for_selector(".backs li")
            check("저장이 막혀도 결과가 이어짐", q.locator(".count b").inner_text() == "1" and "/call/" in q.url)
            q.route("**/assets/b/*.json", lambda r: r.abort())
            q.goto(root + "/call/?b=" + quote("메가커피") + "&practice=1")
            q.wait_for_selector(".retry")
            check("자료를 못 받으면 안내와 다시 불러오기", "다시 불러오기" in q.locator("#call-app").inner_text())
            q.unroute("**/assets/b/*.json")
            q.click(".retry")
            q.wait_for_selector(".big.go")
            check("다시 불러오기를 누르면 이어짐", q.locator(".tabs li").count() == 10)
            q.goto(root + "/call/?b=zzz")
            q.wait_for_function("!document.querySelector('#call-app').textContent.includes('불러오')")
            check("없는 브랜드 주소면 찾기로 안내", "찾" in q.locator("#call-app").inner_text(), q.locator("#call-app").inner_text())
            ctx2.close()

            # 오래된 자료, 동작 줄이기, 스크립트가 꺼진 첫 HTML
            ctx4 = br.new_context(viewport={"width": 375, "height": 812}, reduced_motion="reduce")
            q = ctx4.new_page()
            q.goto(root + "/")
            check("새 자료면 오래됐다는 안내 없음", not q.locator("#old-week").is_visible())
            q.clock.set_fixed_time(datetime.now() + timedelta(40))
            q.reload()
            check("두 주 넘게 갱신되지 않으면 안내", q.locator("#old-week").is_visible())
            q.goto(root + "/call/?b=" + quote("메가커피") + "&practice=1")
            q.click(".big.go")
            q.click("#begin")
            for i in range(int(q.locator(".step").inner_text().split("/")[1])):
                q.wait_for_function(f"document.querySelector('.step').textContent.startsWith('질문 {i + 1} ')")
                q.locator(".ans").first.click()
            q.click("#finish")
            check("동작 줄이기면 날아가는 쪽지 없이 답이 바로 보임", not q.locator(".stick").is_visible() and q.locator(".book .new").first.is_visible() and q.evaluate("getComputedStyle(document.querySelector('.book .new')).animationName") == "none")
            ctx4.close()
            ctx5 = br.new_context(viewport={"width": 375, "height": 812}, java_script_enabled=False)
            q = ctx5.new_page()
            for path, part in (("/call/", "3분만 여쭤봐도"), ("/note/", "넘겨받은 가게인가요?"), ("/compare/", "업종별 표")):
                q.goto(root + path)
                text = q.locator("main").inner_text()
                check(f"스크립트를 꺼도 {path}에 뼈대와 안내", part in text and "스크립트가 꺼져 있습니다" in text, text[:200])
            ctx5.close()

            # 문자 앱이 없는 컴퓨터, 순위 밖 브랜드
            ctx6 = br.new_context(viewport={"width": 1366, "height": 812})
            q = ctx6.new_page()
            watch(q)
            q.goto(root + "/")
            say = q.locator("#ask-ten").inner_text()
            q.click("#ask-ten")
            check("컴퓨터에서는 '보낼 문자 보기·복사', 브랜드가 먼저", say == "보낼 문자 보기·복사" and q.locator("#ask-first").is_visible() and q.evaluate("document.activeElement.id") == "f-name", say)
            q.keyboard.type("메가커피")
            say = q.locator("#ask-ten").inner_text()
            q.click("#ask-ten")
            q.wait_for_url("**/brand/**#request")
            check("컴퓨터에서 브랜드를 고르면 그 브랜드의 문자와 복사 단추로", say == "메가커피 본사에 보낼 문자 보기·복사" and "메가커피" in q.locator("#request-text").input_value() and q.locator(".copy-request").is_visible(), say)
            far = next(b for b in DATA["brands"] if not b["rank"])
            q.goto(root + "/brand/" + quote(far["slug"]) + "/")
            check("순위 밖 브랜드에는 몇 위까지 봤는지 적음", f"{DATA['ranking']['listed']}위 안에 없음" in q.locator(".brand-head").inner_text(), q.locator(".brand-head").inner_text())
            ctx6.close()

            # 폭 여섯 가지
            print("\n폭 | 쪽 | 가로 넘침 | 44px보다 작은 칸 | 가장 작은 글자")
            for w in WIDTHS:
                ctx3 = br.new_context(viewport={"width": w, "height": 812}, locale="ko-KR")
                pg = ctx3.new_page()
                watch(pg)
                over, small, font, first = 0, [], 99, 0
                for path in PAGES:
                    pg.goto(root + quote(path, safe="/?=,&"), wait_until="networkidle")
                    if path.startswith("/note/?b="):  # 열 통을 채운 장부
                        fill_ten(pg, "메가커피", "메가커피")
                        pg.reload(wait_until="networkidle")
                    o = pg.evaluate(OVER)
                    if o > 0:
                        bad.append(f"{w} {path} 넘침 {o}px")
                    over = max(over, o)
                    if path.startswith("/q/"):
                        tall = pg.evaluate("document.documentElement.scrollHeight")
                        if w == 375:
                            check("질문 페이지는 처음 20개만", pg.locator(".ledger tbody tr:visible").count() == 20 and tall < 7000, f"{tall}px")
                            print(f"     질문 페이지 높이 {tall}px")
                    s = pg.evaluate(SMALL)
                    small += [f"{path} {x}" for x in s]
                    f = pg.evaluate(FONT)
                    font = min(font, f[0])
                    if path == "/":
                        first = pg.evaluate("document.querySelector('#f-name').getBoundingClientRect().bottom")
                print(f"{w} | {len(PAGES)} | {over}px | {len(small)}개 | {font:g}px | 첫 화면 검색 칸 아래 끝 {first:.0f}px")
                for s in sorted(set(small))[:8]:
                    print("    ", s)
                bad += [f"{w} 작은 칸 {s}" for s in sorted(set(small))]
                ctx3.close()
            check("폭별 화면 콘솔 오류 0", not errors, str(errors[:3]))
            check("바깥으로 나간 요청 0", not outside, str(list(outside)[:3]))
            br.close()
    finally:
        server.shutdown()
        server.server_close()
    print(f"\n확인 {good}가지 통과, 문제 {len(bad)}건")
    for b in bad[:20]:
        print("문제:", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
