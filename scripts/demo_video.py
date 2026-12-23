"""시연 영상을 처음부터 끝까지 다시 찍는다. site/를 사람이 쓰는 속도로 눌러 녹화하고, 자막과 목소리를 붙인다.

쓰는 법: python scripts/demo_video.py            # 찍고, 붙이고, 대본까지
         python scripts/demo_video.py --no-voice # 목소리 없이 자막만
         python scripts/demo_video.py --frames 폴더 # 5초마다 한 장씩 뽑아 눈으로 확인

나오는 것(video/): 녹화원본.webm(휴대폰 화면만), 열통_시연.mp4(1920×1080, 자막·목소리), 대본.md
필요한 것: playwright(Chromium), pillow, imageio-ffmpeg, edge-tts, Windows 맑은 고딕.
  python -m pip install playwright pillow imageio-ffmpeg edge-tts
edge-tts는 아래 SCENES의 읽을 말을 외부 음성 서비스로 보낸다. 개인정보나 키를 적지 않는다.

말을 고치려면 아래 SCENES만 고친다. {ask}처럼 중괄호로 적은 숫자는 data/brands.json에서 읽고, site/ 화면의 값과 다르면 멈춘다.
"""
import argparse
import asyncio
import hashlib
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import date
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import ROOT, SITE, Handler, fill_ten  # noqa: E402

BRAND = "메가커피"
VOICE, RATE = "ko-KR-InJoonNeural", "+8%"
GAP = 0.45  # 한 문장이 끝나고 다음 문장까지 쉬는 시간(초)
MADE_UP = "화면 속 상호·번호·답은\n시연하려고 지어낸 것입니다"

# 장면마다 (제목, 왼쪽 아래 작은 글, [(이름, 자막, 읽을 말, 오른쪽 큰 글, 오른쪽 작은 글)])
SCENES = [
    ("계약 전에\n거는 열 통", "", [
        ("open", "본사는 계약 전에 점주 열 명의 전화번호를 줘야 합니다", "프랜차이즈 본사는 계약 전에, 가까운 점주 열 명의 전화번호를 줘야 합니다.", "10명", "가까운 점주의 전화번호\n(가맹사업법 제7조)"),
        ("what", "AI가 한 말 한 줄마다, 점주 열 명의 답을 옆에 놓습니다", "열 통은, AI가 이 브랜드를 두고 한 말 한 줄마다, 점주 열 명의 답을 옆에 놓는 장부입니다.", "1 : 10", "AI가 한 말 한 줄,\n점주 답 열 칸"),
        ("ask18", "AI 답 {answers}편 중 “점주에게 물어보라”는 {ask}편", "AI에게 창업하기 좋은 외식 프랜차이즈를 물은 답, {answers}편을 읽었습니다. 점주에게 물어보라는 답은 {ask_ko} 편.", "{ask}편", "“점주에게 물어보라”\nAI 답 {answers}편 중"),
        ("list1", "그 번호가 적힌 문서를 말한 답은 {list}편", "그 번호가 적힌 문서, 인근 가맹점 현황을 말한 답은 {list_ko} 편이었습니다.", "{list}편", "번호가 적힌 문서를 말함\nAI 답 {answers}편 중"),
        ("loop20", "AI 답 {gr_answers}편 중 {gr_cited}편은 AI 순위를 출처로 달았습니다", "AI 답 {gr_answers}편의 출처를 세어 보니, {gr_cited}편이 AI 순위를 달고 있었습니다. 추천이 바뀌었는지는 알 수 없습니다.", "{gr_cited}편", "AI 순위를 출처로 단 답\nAI 답 {gr_answers}편 중\n(AI {gr_models}종류, 외식 한 분야)"),
    ]),
    ("브랜드 찾기", "", [
        ("search", "상담 갈 브랜드를 찾습니다", "상담 갈 브랜드를 찾습니다. 메가커피를 넣어 보겠습니다.", "", ""),
        ("said", "AI는 폐점률이 낮다고 했습니다", "AI는 이 브랜드를 두고, 폐점률이 낮다고 했습니다.", "AI의 말", "“낮은 폐점률(1%대)”\nGoogle AI Overviews\n측정 주 {said_week}"),
        ("num", "2024년 한 해 끝난 계약 {out}곳, 명의 변경 {chg}곳", "본사가 신고한 2024년 숫자입니다. 끝난 계약은 {out_ko} 곳. 가게 명의가 바뀐 곳은 {chg}곳입니다.", "{out} / {chg}", "끝난 계약 / 명의 변경\n2024년 한 해"),
        ("why", "왜 바뀌었는지는 자료에 없습니다. 그래서 전화합니다", "가족에게 넘긴 곳도 있을 수 있습니다. 까닭은 자료에 없습니다. 그래서 점주에게 전화합니다.", "왜?", "까닭은 자료에\n적혀 있지 않습니다"),
    ]),
    ("명단부터\n달라고 하기", "", [
        ("nolist", "명단이 없으면 본사에 문자부터 보냅니다", "명단이 아직 없다면, 본사에 문자부터 보냅니다.", "", ""),
        ("sms", "받을 문서와 법 조항을 적은 문자가 준비돼 있습니다", "받을 문서와 법 조항을 적은 문자가 준비돼 있습니다. 그대로 보내면 됩니다.", "문자 한 통", "정보공개서, 가까운 점주 명단,\n가맹계약서를 달라는 글"),
        ("days", "문서 받은 날을 적으면 계약할 수 있는 날이 나옵니다", "문서를 받은 날을 적으면, 계약할 수 있는 가장 이른 날이 나옵니다. 그때까지 하루 한 통씩 겁니다.", "14일", "문서를 받고 나서\n계약할 수 없는 기간"),
    ]),
    ("받은 명단\n붙여 넣기", MADE_UP, [
        ("paste", "받은 명단은 통째로 붙여 넣습니다", "명단을 받으면 통째로 붙여 넣습니다. 상호와 번호를 알아서 나눠 적습니다.", "", ""),
        ("owners", "상호와 번호는 이 휴대폰에만 남습니다", "언제 받았는지만 누르면 날짜를 셉니다. 상호와 번호는 이 휴대폰에만 남습니다.", "내 폰에만", "주소에도, 복사한 글에도\n번호가 들어가지 않습니다"),
    ]),
    ("한 통\n걸어 보기", MADE_UP, [
        ("hello", "첫마디도 적혀 있습니다", "첫마디도 적혀 있어서, 그대로 읽으면 됩니다.", "", ""),
        ("q1", "질문은 하나씩, 답은 단추로 고릅니다", "질문은 하나씩 크게 나옵니다. 들은 답을 단추로 고릅니다.", "질문 {nq}가지", "이 브랜드의 숫자를 보고\n고른 질문"),
        ("q2", "신고 숫자를 옆에 두고 물어봅니다", "본사가 신고한 숫자를 옆에 두고 물어봅니다.", "질문 {nq}가지", "이 브랜드의 숫자를 보고\n고른 질문"),
        ("rest", "나머지 질문도 같은 방법으로 고릅니다", "나머지 질문도 같은 방법으로 고릅니다. 말하기 어렵다고 하면, 그대로 적으면 됩니다.", "질문 {nq}가지", "이 브랜드의 숫자를 보고\n고른 질문"),
        ("torn", "통화를 마치면 쪽지가 뜯겨 장부에 붙습니다", "통화를 마치면, 쪽지가 뜯겨 장부에 붙습니다. 이제 아홉 통 남았습니다.", "1 / 10", "열 통 중 한 통"),
        ("again", "다시 열면 다음 점주부터 이어집니다", "며칠 뒤에 다시 열면, 몇 통 남았는지와 다음 점주가 먼저 나옵니다.", "9통", "남은 통화와\n계약할 수 있는 날"),
    ]),
    ("열 통 장부", "답은 시연하려고 넣은\n연습 답입니다.\n실제 점주 답이 아닙니다", [
        ("fill", "연습 답으로 열 칸을 채운 장부입니다", "연습 답으로 열 통을 채운 장부입니다. 질문마다 열 칸, 한 칸이 점주 한 명입니다.", "열 칸", "세로로 같은 자리는\n같은 점주"),
        ("beside", "질문마다 맨 위에 AI의 말, 아래에 점주 답과 신고 숫자", "질문마다 맨 위에 AI가 한 말이 있고, 그 아래에 점주들의 답과 신고 숫자가 있습니다.", "나란히", "AI의 말, 점주 답,\n신고 숫자"),
        ("backs", "본사에 되물을 세 가지가 나옵니다", "장부에서, 본사에 되물을 말 세 가지를 뽑아 줍니다.", "3가지", "본사에 되물을 말"),
        ("copy", "가족에게 보내거나 복사해서 상담에 가져갑니다", "가족에게 보내거나, 복사해서 상담 자리에 가져가세요. 점주 이름과 번호는 빠집니다.", "3가지", "본사에 되물을 말"),
    ]),
    ("어디서 온\n자료인가", "", [
        ("source", "AI 문장마다 GenRank 원문 링크가 있습니다", "AI가 한 말에는 모두, 젠랭크 원문으로 가는 링크가 있습니다.", "GenRank", "AI 답을 모은 곳\ngenrank.com"),
        ("about", "어떻게 세었고 무엇을 모르는지도 적었습니다", "가맹점 숫자는 공정거래위원회 자료입니다. 어떻게 세었는지, 무엇을 확인하지 못했는지도 적어 두었습니다.", "공정위", "본사가 신고한 숫자\n공정거래위원회 가맹정보"),
        ("end", "계약 전에, 그 열 통을 거세요", "계약 전에, 그 열 통을 거세요.", "열 통", "AI 답: GenRank.com\n숫자: 공정거래위원회 가맹정보"),
    ]),
]
BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한"]
OWNERS = "\n".join(f"{i}. 연습{i}점 010-0000-{i:04d}" for i in range(1, 11))  # 지어낸 값

W, H, ZOOM = 390, 844, 2
PHONE_H = 920
PHONE_W = round(PHONE_H * W / H / 2) * 2
PHONE_X, PHONE_Y = (1920 - PHONE_W) // 2, 20
INK, PAPER, NEON, GRAY = "#141414", "#ffffff", "#ffe600", "#bdbdb6"
START = (255, 0, 255)  # 이 색이 사라지는 순간이 영상의 0초
MARK = 12  # 왼쪽 아래 모서리의 작은 네모. 문장이 바뀔 때마다 색을 뒤집어 목소리와 화면을 맞춘다(완성본에서는 둥근 모서리에 가려진다)

# 녹화 화면을 두 배로 또렷하게 찍으려고 사이트를 휴대폰 폭 그대로 안쪽 틀에 띄우고 두 배로 키운다. 누르는 점도 이 틀에 그린다.
SHELL = f"""<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;overflow:hidden;background:#fff}}
iframe{{position:fixed;left:0;top:0;border:0;width:{W}px;height:{H}px;transform:scale({ZOOM});transform-origin:0 0}}
#dot{{position:fixed;z-index:2;width:64px;height:64px;margin:-32px;border-radius:50%;background:rgba(0,98,255,.42);border:4px solid #fff;box-shadow:0 0 0 2px rgba(0,60,160,.55);opacity:0;pointer-events:none;transition:left .32s ease,top .32s ease,opacity .2s,transform .12s}}
#dot.on{{opacity:1}} #dot.down{{transform:scale(.68)}}
#start{{position:fixed;inset:0;z-index:3;background:rgb{START}}}
#mark{{position:fixed;left:0;bottom:0;z-index:4;width:{MARK}px;height:{MARK}px;background:#fff}}
#mark.on{{background:#000}}
</style><iframe name="phone" allow="clipboard-read; clipboard-write"></iframe><div id="dot"></div><div id="start"></div><div id="mark"></div>"""
SCROLL = """([y, ms]) => new Promise(done => { const a = scrollY, b = Math.max(0, Math.min(y, document.documentElement.scrollHeight - innerHeight)), t0 = performance.now();
  if (Math.abs(a - b) < 2) return done();
  (function step(t) { const k = Math.min(1, Math.max(0, (t - t0) / ms)), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; scrollTo({ top: a + (b - a) * e, behavior: 'instant' }); k < 1 ? requestAnimationFrame(step) : done(); })(t0); })"""

NATIVE_ONE = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"]
NATIVE_TEN = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]


def native(n):
    """18 → 열여덟. '편', '곳' 앞에 읽는 말."""
    return "스무" if n == 20 else NATIVE_TEN[n // 10] + NATIVE_ONE[n % 10] if 0 < n < 100 else str(n)


def snapshot(work):
    """찍는 동안 site/가 다시 만들어져도 흔들리지 않게 사본을 뜬다. 만들어지는 중이면 끝날 때까지 기다린다."""
    need = ["index.html", "call/index.html", "note/index.html", "about/index.html", f"brand/{BRAND}/index.html", f"assets/b/{BRAND}.json", "assets/app.js", "assets/call.js", "assets/style.css"]
    look = lambda: sorted((str(p), p.stat().st_mtime_ns) for p in SITE.rglob("*") if p.is_file())
    for _ in range(20):
        try:
            before = look()
            time.sleep(4)
            if before == look() and all((SITE / n).is_file() for n in need):
                shutil.copytree(SITE, work / "site", dirs_exist_ok=True)
                if before == look():
                    return work / "site"
        except OSError:  # 읽는 사이 지워진 파일
            pass
    raise SystemExit("site/가 덜 만들어졌거나 계속 바뀌고 있습니다. build_site.py를 먼저 끝내세요. 필요한 파일: " + ", ".join(need))


def facts(site):
    """자막에 쓸 숫자를 자료에서 읽고, 화면에 적힌 값과 같은지 본다."""
    data = json.loads((ROOT / "data" / "brands.json").read_text(encoding="utf-8"))
    advice, gr = data["facts"]["owner_advice"], data["facts"]["genrank_cited"]
    b = next(x for x in data["brands"] if x["slug"] == BRAND)
    asks = json.loads((site / "assets" / "b" / f"{BRAND}.json").read_text(encoding="utf-8"))
    home = (site / "index.html").read_text(encoding="utf-8")
    page = (site / "brand" / BRAND / "index.html").read_text(encoding="utf-8")
    seen = lambda html, key: int(re.search(rf'data-f="{re.escape(key)}">([\d,]+)<', html).group(1).replace(",", ""))
    v = {"answers": seen(home, "F.answers"), "ask": seen(home, "F.ask"), "list": seen(home, "F.list"), "out": seen(page, "out"), "chg": seen(page, "chg"), **{f"gr_{k}": seen(home, f"F.gr_{k}") for k in ("answers", "cited", "models")}}
    want = {"answers": advice["answers"], "ask": advice["ask"], "list": advice["list"], "out": b["end"] + b["cancel"], "chg": b["chg"], "gr_answers": gr["answers"], "gr_cited": gr["cited"], "gr_models": sum(m["cited"] > 0 for m in gr["by_model"])}
    if v != want:
        raise SystemExit(f"화면과 자료의 숫자가 다릅니다. build_site.py를 다시 돌리세요. 화면 {v} / 자료 {want}")
    if "낮은 폐점률(1%대)" not in asks["said"]["text"] or not asks["said"]["from"].startswith("Google AI Overviews"):
        raise SystemExit(f"맨 앞 AI 문장이 바뀌었습니다. SCENES의 'said'를 고치세요: {asks['said']}")
    v.update({f"{k}_ko": native(v[k]) for k in ("ask", "list", "out")}, nq=len(asks["q"]), said_week=asks["said"]["from"].split()[-1])
    return v


def make_cues(v):
    cues = []
    for n, (title, sub, rows) in enumerate(SCENES, 1):
        for name, cap, say, big, small in rows:
            cap, say, big, small = (x.format(**v) for x in (cap, say, big, small))
            for w in BANNED:
                if w in cap + say + big + small + title:
                    raise SystemExit(f"쓰지 않기로 한 말 '{w}'이 '{name}'에 있습니다.")
            cues.append({"n": n, "title": title, "sub": sub, "name": name, "cap": cap, "say": say, "big": big, "small": small, "voice": None})
    return cues


def run(ff, *args):
    r = subprocess.run([ff, "-hide_banner", "-y", *map(str, args)], capture_output=True)
    if r.returncode:
        raise SystemExit("ffmpeg 오류:\n" + r.stderr.decode("utf-8", "replace")[-1500:])
    return r


def probe(ff, path):
    text = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True).stderr.decode("utf-8", "replace")
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text).groups()
    size = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", text)
    return int(h) * 3600 + int(m) * 60 + float(s), f"{size[1]}×{size[2]}" if size else ""


def voices(cues, ff, work):
    """읽을 말을 목소리로 만들고 길이를 잰다. 같은 말은 임시 폴더에 남겨 다시 쓴다."""
    import edge_tts
    box = Path(tempfile.gettempdir()) / "yeoltong-voice"
    box.mkdir(exist_ok=True)

    async def one(text, path):
        for turn in range(3):
            try:
                await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(path))
                return
            except Exception:
                if turn == 2:
                    raise
                await asyncio.sleep(2)

    for c in cues:
        mp3 = box / (hashlib.sha1(f"{VOICE}{RATE}{c['say']}".encode()).hexdigest() + ".mp3")
        if not mp3.exists():
            part = mp3.with_suffix(".part")
            asyncio.run(one(c["say"], part))
            part.replace(mp3)
        wav = work / f"{c['name']}.wav"  # 앞뒤 빈 소리를 잘라 화면과 맞춘다
        trim = "silenceremove=start_periods=1:start_threshold=-45dB"
        run(ff, "-i", mp3, "-af", f"{trim},areverse,{trim},areverse", "-ar", 48000, "-ac", 1, wav)
        c["voice"], c["len"] = wav, probe(ff, wav)[0]


def record(cues, port, work):
    """사이트를 눌러 가며 녹화한다. 문장마다 시작한 때(start)를 적어 돌려준다."""
    from playwright.sync_api import sync_playwright
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit(f"포트 {port}을 다른 프로그램이 쓰고 있습니다. --port로 바꾸세요.")
    copy = work / "site"
    Handler.base = base = re.search(r'href="([^"]*)/assets/style\.css"', (copy / "index.html").read_text(encoding="utf-8")).group(1)
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(copy)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{port}{base}"
    by, errors, done = {c["name"]: c for c in cues}, [], []
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=["--lang=ko-KR"])
            size = {"width": W * ZOOM, "height": H * ZOOM}
            ctx = br.new_context(viewport=size, locale="ko-KR", timezone_id="Asia/Seoul", has_touch=True, record_video_dir=str(work / "rec"), record_video_size=size)
            ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            ctx.route("**/__shell", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=SHELL))
            ctx.route(lambda u: not u.startswith((f"http://127.0.0.1:{port}/", "blob:", "data:")), lambda r: r.abort())
            page = ctx.new_page()
            page.set_default_timeout(10000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/__shell")
            f = page.frame(name="phone")
            wait = lambda s: page.wait_for_timeout(s * 1000)

            def visit(path):
                f.goto(root + quote(path, safe="/?=&"), wait_until="load")

            def loc(sel):
                return f.locator(sel).first if isinstance(sel, str) else sel

            def bring(sel, top=110, ms=900):
                """sel이 화면 위에서 top만큼 떨어진 곳에 오게 부드럽게 내린다."""
                y = loc(sel).evaluate("e => e.getBoundingClientRect().top + scrollY")
                f.evaluate(SCROLL, [y - top, ms])

            def point(sel):
                x, y = loc(sel).evaluate("""e => { const all = [...e.getClientRects()], r = all[0]; return [r.left + Math.min(r.width / 2, 150), r.top + r.height / 2] }""")
                page.evaluate("([x, y]) => { const d = document.querySelector('#dot'); d.style.left = x + 'px'; d.style.top = y + 'px'; d.classList.add('on') }", [x * ZOOM, y * ZOOM])
                wait(0.45)

            def tap(sel, after=0.3):
                box = loc(sel).evaluate("e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, innerHeight - (document.querySelector('.callbar.on') ? 70 : 0)] }")
                if box[0] < 0 or box[1] > box[2]:
                    bring(sel, 420, 700)
                point(sel)
                page.evaluate("document.querySelector('#dot').classList.add('down')")
                wait(0.12)
                loc(sel).tap()
                page.evaluate("document.querySelector('#dot').classList.remove('down')")
                wait(0.18)
                page.evaluate("document.querySelector('#dot').classList.remove('on')")
                wait(after)

            @contextmanager
            def cue(name):
                c = by[name]
                page.evaluate("document.querySelector('#mark').classList.toggle('on')")  # 녹화에도 바뀐 때를 남긴다
                c["start"] = time.perf_counter() - zero
                try:
                    yield
                except Exception:  # 사이트가 바뀌어 누를 곳을 못 찾으면 그때 화면을 남긴다
                    lost = Path(tempfile.gettempdir()) / "yeoltong-멈춘화면.png"
                    page.screenshot(path=lost)
                    print(f"'{name}' 장면에서 멈췄습니다. 그때 화면: {lost} ({f.url})")
                    raise
                left = c["start"] + c["len"] + GAP - (time.perf_counter() - zero)
                if left > 0:
                    wait(left)
                done.append(name)

            def answer(i, pick, after=0.45):
                f.wait_for_function(f"document.querySelector('.step').textContent.startsWith('질문 {i} ')")
                tap(f.locator(".ans").nth(pick), after)

            visit("/")
            wait(0.8)
            page.evaluate("new Promise(r => { document.querySelector('#start').remove(); requestAnimationFrame(() => requestAnimationFrame(r)) })")
            zero = time.perf_counter()

            # 1. 첫 화면
            with cue("open"):
                wait(1)
            with cue("what"):
                wait(1.6)
                bring("#hero-ai", 90, 1100)
            with cue("ask18"):
                bring(".strip", 260, 1000)
            with cue("list1"):
                wait(1.2)
                bring(".versus", 250, 900) if f.locator(".versus").count() else None
                wait(1.8)
            with cue("loop20"):
                bring(".loop", 90, 1000)
            # 2. 브랜드
            with cue("search"):
                f.evaluate(SCROLL, [0, 700])
                tap("#f-name")
                f.locator("#f-name").press_sequentially(BRAND, delay=230)
                wait(1)
                tap("#brand-list li.on a", 0)
                f.wait_for_selector(".flyer .two")
            with cue("said"):
                wait(1)
            with cue("num"):
                bring(".flyer", 60)
            with cue("why"):
                wait(4.2)
                bring(".first-ask", 330, 1000)

            # 3. 명단 요청 문자와 날짜
            with cue("nolist"):
                tap(".first-ask a.btn")
                f.wait_for_selector("#ask-list")
                wait(0.6)
                point("#ask-list")
            with cue("sms"):
                tap("a[href*='#request']", 0)
                f.wait_for_selector("#request-text")
                f.evaluate("document.querySelector('#request').scrollIntoView()")
                wait(2.6)
                tap(".copy-request")
                f.wait_for_function("document.querySelector('#request .copied').textContent")
                wait(1)
            with cue("days"):
                bring("#days", 20)
                for doc in ("info", "list", "contract"):
                    tap(f"[data-doc={doc}]", 0.1)
                    page.keyboard.press("Escape")
                    f.fill(f"[data-doc={doc}]", date.today().isoformat())
                    wait(0.35)
                f.wait_for_selector(".date-out .when")
                bring(".date-out", 330, 700)
                wait(2.4)

            # 4. 명단 붙여 넣기
            with cue("paste"):
                tap(".callbar a.btn", 0)
                f.wait_for_selector("#one")
                bring(".add", 60, 800)
                tap(".add summary")
                bring("#paste", 260, 500)
                tap("#paste", 0.1)
                f.fill("#paste", OWNERS)
                wait(1.2)
                tap("#paste-go")
                f.wait_for_function("document.querySelectorAll('.owners li').length === 10")
            with cue("owners"):
                if f.locator("#got-today").count():
                    tap("#got-today")
                bring(".owners", 150, 900)
                wait(2.8)

            # 5. 한 통
            with cue("hello"):
                f.evaluate(SCROLL, [0, 700])
                tap(".big.go")
                wait(2.6)
            with cue("q1"):
                tap("#begin")
                wait(2.2)
                answer(1, 1)
            with cue("q2"):
                wait(1)
                answer(2, 1)
                wait(2.2)
                answer(3, 1)
            with cue("rest"):
                total = int(f.locator(".step").inner_text().split("/")[1])
                for i in range(4, total + 1):
                    answer(i, {4: 1, 5: 1, 6: 0}.get(i, 1), 0.35)
                f.wait_for_selector("#finish")
                wait(0.6)
            with cue("torn"):
                tap("#finish", 0)
                f.wait_for_selector(".tabs .torn")
                wait(3.6)

            with cue("again"):
                visit("/")
                f.wait_for_selector("#resume .btn.big")
                wait(1.4)
                point("#resume .btn.big")
                wait(1.2)
                page.evaluate("document.querySelector('#dot').classList.remove('on')")

            # 6. 연습 답으로 채운 장부
            with cue("fill"):
                fill_ten(f, BRAND, BRAND)
                visit(f"/note/?b={BRAND}&practice=1")
                f.wait_for_selector(".book")
                wait(2.2)
                bring(".bookwrap", 30, 900)
                wait(1.6)
            with cue("beside"):
                bring(f.locator(".book > li").nth(2), 60, 1000)
                wait(2)
            with cue("backs"):
                bring(".backs", 30, 900)
                wait(3)
                bring(f.locator(".backs li").nth(1), 60, 1000)
                wait(1.8)
            with cue("copy"):
                bring("#copy", 480, 700)
                tap("#copy")
                f.wait_for_function("document.querySelector('.backs .copied').textContent")
                wait(1.2)

            # 7. 출처
            with cue("source"):
                visit(f"/brand/{BRAND}/")
                wait(0.7)
                point(".ai figcaption a")
                wait(1.5)
                page.evaluate("document.querySelector('#dot').classList.remove('on')")
            with cue("about"):
                bring(".footlinks", 500, 1100)
                tap(".footlinks a[href$='/about/']", 0)
                f.wait_for_selector(".brand-head h1")
                wait(1.6)
                bring(f.locator("main section").nth(1), 80, 1200)
                wait(2)
                tap(".mark", 0)
                f.wait_for_selector("#f-name")
            with cue("end"):
                wait(4)
            video = page.video
            ctx.close()
            raw = work / "raw.webm"
            video.save_as(raw)
            br.close()
    finally:
        server.shutdown()
        server.server_close()
    if errors:
        raise SystemExit(f"녹화 중 화면 오류: {errors[:3]}")
    if done != [c["name"] for c in cues]:
        raise SystemExit("SCENES의 차례와 누르는 차례가 다릅니다.")
    return raw


def sync(ff, raw, cues):
    """녹화 파일은 실제보다 조금 느리게 흐른다. 녹화에 남긴 표시를 읽어 문장마다 시작한 때를 영상의 시계로 고친다."""
    def shades(crop):
        px = run(ff, "-v", "error", "-i", raw, "-vf", f"{crop}fps=25,scale=1:1:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-").stdout
        return [px[i:i + 3] for i in range(0, len(px) - 2, 3)]

    full = shades("")
    pink = [r > 180 and g < 90 and b > 180 for r, g, b in full]
    if True not in pink:
        raise SystemExit("녹화의 시작 표시를 찾지 못했습니다.")
    first = pink.index(True)
    begin = first + pink[first:].index(False)
    dark = [sum(x) < 384 for x in shades(f"crop={MARK - 4}:{MARK - 4}:2:in_h-{MARK - 2},")]
    turns = [i for i in range(begin, len(dark)) if dark[i] != (dark[i - 1] if i > begin else False)]
    if len(turns) != len(cues):
        raise SystemExit(f"문장 표시가 {len(cues)}개여야 하는데 {len(turns)}개를 읽었습니다.")
    slow = 0
    for c, turn in zip(cues, turns):
        at = (turn - begin) / 25
        slow, c["start"] = max(slow, abs(at - c["start"])), at
    print(f"화면과 목소리를 맞춤(가장 크게 어긋난 곳 {slow:.1f}초를 바로잡음)")
    return begin / 25, (len(full) - begin) / 25


def card(c, path):
    """휴대폰 자리를 비운 1920×1080 판: 왼쪽 장면 제목, 오른쪽 핵심 말, 아래 자막."""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda size, bold=True: ImageFont.truetype("malgunbd.ttf" if bold else "malgun.ttf", size)

    def fit(text, size, width, bold=True):
        while max(d.textlength(x, font=font(size, bold)) for x in text.split("\n")) > width:
            size -= 2
        return font(size, bold)

    im = Image.new("RGBA", (1920, 1080), INK)
    d = ImageDraw.Draw(im)
    side = PHONE_X - 80 - 60
    d.rectangle([80, 236, 80 + 92, 236 + 64], fill=NEON)
    d.text((126, 266), f"{c['n']}/{len(SCENES)}", font=font(36), fill=INK, anchor="mm")
    d.multiline_text((80, 330), c["title"], font=fit(c["title"], 78, side), fill=PAPER, spacing=18)
    if c["sub"]:
        d.multiline_text((80, 800), c["sub"], font=fit(c["sub"], 32, side, False), fill=GRAY, spacing=12)
    x = PHONE_X + PHONE_W + 60
    if c["big"]:
        big = fit(c["big"], 124, side)
        d.text((x, 470), c["big"], font=big, fill=NEON, anchor="ls")
        d.multiline_text((x, 510), c["small"], font=fit(c["small"], 38, side, False), fill=PAPER, spacing=14)
    d.rectangle([0, 960, 1920, 1080], fill=NEON)
    d.text((960, 1018), c["cap"], font=fit(c["cap"], 52, 1780), fill=INK, anchor="mm")
    hole = Image.new("L", im.size, 255)
    ImageDraw.Draw(hole).rounded_rectangle([PHONE_X, PHONE_Y, PHONE_X + PHONE_W - 1, PHONE_Y + PHONE_H - 1], 26, fill=0)
    im.putalpha(hole)
    im.save(path)


def compose(cues, raw, begin, total, ff, work, out):
    lines = []
    for i, c in enumerate(cues):
        c["end"] = cues[i + 1]["show"] if i + 1 < len(cues) else total
        card(c, work / f"card{i}.png")
        lines += [f"file 'card{i}.png'", f"duration {c['end'] - c['show']:.3f}"]
    lines.append(f"file 'card{len(cues) - 1}.png'")
    (work / "cards.txt").write_text("\n".join(lines), encoding="utf-8")
    voiced = [c for c in cues if c["voice"]]
    args = ["-ss", f"{begin:.3f}", "-i", raw, "-f", "concat", "-safe", 0, "-i", work / "cards.txt"]
    for c in voiced:
        args += ["-i", c["voice"]]
    graph = [f"[0:v]fps=25,scale={PHONE_W}:{PHONE_H}:flags=lanczos,pad=1920:1080:{PHONE_X}:{PHONE_Y}:color=0x141414,setsar=1[p]",
             "[1:v]fps=25,format=rgba[c]", "[p][c]overlay=0:0:eof_action=repeat,format=yuv420p[v]"]
    maps = ["-map", "[v]"]
    if voiced:
        graph += [f"[{i + 2}:a]adelay={round(c['start'] * 1000)}[a{i}]" for i, c in enumerate(voiced)]
        graph.append("".join(f"[a{i}]" for i in range(len(voiced))) + f"amix=inputs={len(voiced)}:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000,apad[a]")
        maps += ["-map", "[a]", "-c:a", "aac", "-b:a", "160k"]
    run(ff, *args, "-filter_complex", ";".join(graph), *maps, "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "slow", "-crf", 18, "-movflags", "+faststart", out)


def script_md(cues, total, voiced, path):
    at = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"
    out = ["# 열 통 시연 영상 대본", "", "`python scripts/demo_video.py`가 영상을 만들 때 함께 적습니다. 말을 고치려면 그 파일 위쪽의 SCENES를 고치고 다시 돌리세요.", "",
           f"- 길이 {at(total)}, 찍은 날 {date.today().isoformat()}", f"- 목소리: {'edge-tts ' + VOICE + '(기계가 읽은 목소리)' if voiced else '없음(자막만)'}",
           "- 화면 속 점주 상호·번호·답은 모두 지어낸 것", ""]
    n = 0
    for c in cues:
        if c["n"] != n:
            n = c["n"]
            out += ["", f"## {n}. {c['title'].replace(chr(10), ' ')}", "", "| 시간 | 자막 | 내레이션 |", "|---|---|---|"]
        out.append(f"| {at(c['show'])}~{at(c['end'])} | {c['cap']} | {c['say'] if voiced else ''} |")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="시연 영상 만들기")
    ap.add_argument("--port", type=int, default=8779)
    ap.add_argument("--out", type=Path, default=ROOT / "video")
    ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--frames", type=Path, help="5초마다 한 장씩 뽑아 둘 폴더")
    args = ap.parse_args()
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="yeoltong-", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        cues = make_cues(facts(snapshot(work)))
        voiced = not args.no_voice
        if voiced:
            try:
                voices(cues, ff, work)
            except Exception as e:  # 목소리를 못 만들면 자막만으로 끝까지 간다
                print(f"목소리를 만들지 못해 자막만 넣습니다: {type(e).__name__} {e}")
                voiced = False
        if not voiced:
            for c in cues:
                c["voice"], c["len"] = None, max(2.6, len(c["cap"]) * 0.15)
        print("녹화 중(2~3분)")
        raw = record(cues, args.port, work)
        begin, total = sync(ff, raw, cues)
        for i, c in enumerate(cues):  # 자막은 앞 문장이 끝난 자리에서 바꾼다
            c["show"] = 0 if i == 0 else c["start"]
        print("붙이는 중")
        args.out.mkdir(parents=True, exist_ok=True)
        mp4 = args.out / "열통_시연.mp4"
        compose(cues, raw, begin, total, ff, work, mp4)
        shutil.copyfile(raw, args.out / "녹화원본.webm")
        script_md(cues, total, voiced, args.out / "대본.md")
    for p in (mp4, args.out / "녹화원본.webm"):
        sec, size = probe(ff, p)
        print(f"{p}: {sec:.1f}초, {size}, {p.stat().st_size / 1048576:.1f}MB")
    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
        run(ff, "-i", mp4, "-vf", "fps=1/5:start_time=0:round=down,scale=960:-1", args.frames / "f%03d.png")
    if total > 180:
        print("3분을 넘었습니다. SCENES의 말을 줄이세요.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
