"""site/를 이 컴퓨터에서 띄워 휴대폰·태블릿·컴퓨터 폭으로 찍어 docs/screens/에 저장한다. 통화와 결과 화면은 연습 통화를 실제로 눌러서 찍는다.

쓰는 법: python scripts/capture.py [--out 폴더] [--port 8772]
Playwright(파이썬)와 Chromium이 있어야 한다. 서버는 이 프로그램 안에서 돌고 끝나면 함께 닫힌다.
화면이 가로로 넘치거나 브라우저 오류가 나면 알려 주고 종료 코드 1로 끝난다.
"""
import argparse
import re
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
WIDTHS = {375: 812, 768: 1024, 1366: 900}
MAX_HEIGHT = 2600  # 긴 목록은 위쪽만 찍는다
BRANDS = ["메가커피", "컴포즈커피"]
QUESTION = "restaurant-brands-best-general-7"


class Handler(SimpleHTTPRequestHandler):
    base = ""

    def translate_path(self, path):
        if self.base and path.startswith(self.base + "/"):
            path = path[len(self.base):]
        return super().translate_path(path)

    def log_message(self, *args):
        pass


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="화면 캡처")
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "screens")
    ap.add_argument("--port", type=int, default=8772)
    args = ap.parse_args()
    if not (SITE / "index.html").exists():
        print("site/가 없습니다. 먼저 build_site.py를 실행하세요.", file=sys.stderr)
        return 1
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright가 없어 찍지 못합니다.", file=sys.stderr)
        return 1

    found = re.search(r'href="([^"]*)/assets/style\.css"', (SITE / "index.html").read_text(encoding="utf-8"))
    Handler.base = base = found.group(1) if found else ""
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{args.port}{base}"
    brands = [b for b in BRANDS if (SITE / "brand" / b).is_dir()]
    compare = "/compare/?b=" + ",".join(quote(b) for b in brands)
    screens = [("home", "/"), ("compare", compare), ("question", f"/q/{QUESTION}/"), ("about", "/about/"), ("found", "/found/"), ("list", "/list/")]
    screens += [("brand", f"/brand/{quote(b)}/") for b in brands[:1]]
    sector = SITE / "sector" / "커피"
    screens += [("sector", f"/sector/{quote(sector.name)}/")] if sector.is_dir() else []
    args.out.mkdir(parents=True, exist_ok=True)
    problems, made = [], 0

    def shoot(page, name):
        nonlocal made
        width = page.viewport_size["width"]
        height = min(MAX_HEIGHT, page.evaluate("document.documentElement.scrollHeight"))
        page.screenshot(path=args.out / f"{name}-{width}.png", full_page=True, clip={"x": 0, "y": 0, "width": width, "height": height})
        made += 1

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for width, height in WIDTHS.items():
                for name, path in screens:  # 담은 브랜드가 다음 화면에 남지 않게 매번 새로 연다
                    ctx = browser.new_context(viewport={"width": width, "height": height}, locale="ko-KR")
                    page = ctx.new_page()
                    page.on("pageerror", lambda e, at=f"{name}-{width}": problems.append(f"{at}: 스크립트 오류 {e}"))
                    page.on("requestfailed", lambda r, at=f"{name}-{width}": problems.append(f"{at}: 받지 못한 파일 {r.url}"))
                    page.on("response", lambda r, at=f"{name}-{width}": problems.append(f"{at}: HTTP {r.status} {r.url}") if r.status >= 400 and "favicon" not in r.url else None)
                    page.goto(root + path, wait_until="networkidle")
                    over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                    if over > 0:
                        problems.append(f"{name}-{width}: 가로로 {over}px 넘침")
                    shoot(page, name)
                    ctx.close()

            # 연습 통화를 한 통 하고 열 통을 채워 결과까지
            for width in (375, 1366):
                ctx = browser.new_context(viewport={"width": width, "height": WIDTHS[width]}, locale="ko-KR")
                page = ctx.new_page()
                page.on("pageerror", lambda e: problems.append(f"통화 화면: 스크립트 오류 {e}"))

                def view(name):
                    nonlocal made
                    page.wait_for_timeout(500)
                    page.screenshot(path=args.out / f"{name}-{width}.png")
                    made += 1

                page.goto(root + "/call/?b=practice", wait_until="networkidle")
                view("call-list")
                page.click(".big.go")
                page.click("#begin")
                view("call-question")
                total = int(page.locator(".step").inner_text().split("/")[1])
                for i in range(total):
                    page.wait_for_function(f"document.querySelector('.step').textContent.startsWith('질문 {i + 1} ')")
                    page.locator(".ans").first.click()
                page.click("#finish")
                view("call-torn")
                page.click("#back")
                page.click("#fill")
                page.wait_for_selector(".backs li")
                view("note")
                shoot(page, "note-full")
                ctx.close()

                # 실제 브랜드의 질문으로 하는 연습
                ctx = browser.new_context(viewport={"width": width, "height": WIDTHS[width]}, locale="ko-KR")
                page = ctx.new_page()
                page.on("pageerror", lambda e: problems.append(f"통화 화면: 스크립트 오류 {e}"))
                page.goto(root + f"/call/?b={quote(BRANDS[0])}", wait_until="networkidle")
                view("call-nolist")
                page.goto(root + f"/call/?b={quote(BRANDS[0])}&practice=1", wait_until="networkidle")
                page.click(".big.go")
                page.click("#begin")
                view("call-brand-practice")
                ctx.close()

            # 자료를 못 받을 때·늦게 올 때·찾는 브랜드가 없을 때의 안내
            ctx = browser.new_context(viewport={"width": 375, "height": WIDTHS[375]}, locale="ko-KR")
            page = ctx.new_page()
            page.route("**/assets/brands.json", lambda r: r.abort())
            page.goto(root + compare, wait_until="networkidle")
            shoot(page, "state-error")
            page.unroute("**/assets/brands.json")
            held = []
            page.route("**/assets/brands.json", lambda r: held.append(r))
            page.goto(root + compare, wait_until="load")
            page.wait_for_timeout(300)
            shoot(page, "state-loading")
            for r in held:
                r.abort()
            page.goto(root + "/", wait_until="networkidle")
            if page.locator("#f-name").count():
                page.fill("#f-name", "없는브랜드이름")
                page.evaluate("document.querySelector('#f-name').scrollIntoView()")
                page.screenshot(path=args.out / "state-empty-375.png")
                made += 1
            ctx.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    print(f"캡처 {made}장 → {args.out}")
    for p in problems:
        print("문제:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
