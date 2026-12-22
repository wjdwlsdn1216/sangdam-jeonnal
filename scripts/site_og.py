"""공유용 그림(og:image). 한 번 그린 것은 static/og/에 두고 다시 쓴다. 숫자는 매주 바뀌므로 그림에 넣지 않는다."""
import shutil

from site_core import NAME, OUT, ROOT, load, sector_slug, year

STORE = ROOT / "static" / "og"
YELLOW, INK, PAPER = "#ffe600", "#141414", "#ffffff"


def wanted():
    d = load()
    rows = [("home.png", "본사는 점주 열 명의 전화번호를 줘야 합니다", "계약 전에, 그 열 통을 거세요"),
            ("compare.png", "나란히 보기", "세 브랜드를 표 하나에"), ("about.png", "자료와 방법", "GenRank.com AI 답 + 공정거래위원회 가맹정보"),
            ("found.png", "AI 답과 신고 자료를 맞대어 찾은 것", "세는 방법과 답 원문까지"), ("list.png", "가까운 가맹점 10곳 명단, 이렇게 받습니다", "가맹사업법 제7조"),
            ("call.png", "점주에게 전화하기", "질문은 하나씩, 답은 단추로"), ("note.png", "내 통화와 되물을 말", "번호와 답은 내 기기에만")]
    rows += [(f"q/{q['slug']}.png", f"“{q['text']}”", f"AI가 꺼낸 브랜드의 {year()}") for q in d["questions"]]
    rows += [(f"sector/{sector_slug(s)}.png", f"{s.strip()} 프랜차이즈", "끝난 계약과 명의 변경") for s in sorted({b["sector"] for b in d["brands"]})]
    rows += [(f"brand/{b['slug']}.png", b["name"], "계약 전에 점주에게 물을 말") for b in d["brands"]]
    return rows


def draw(path, title, sub, Image, ImageDraw, font):
    im = Image.new("RGB", (1200, 630), PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1200, 96], fill=INK)
    d.text((64, 20), NAME, font=font(44), fill=YELLOW)
    size = 112 if len(title) <= 8 else 84 if len(title) <= 14 else 66
    lines, line = [], ""
    for word in title.split(" "):
        parts = [word] if d.textlength(word, font=font(size)) <= 1070 else list(word)
        for i, p in enumerate(parts):
            sep = " " if line and i == 0 else ""
            if d.textlength(line + sep + p, font=font(size)) > 1070:
                lines.append(line)
                line = p
            else:
                line += sep + p
    lines.append(line)
    y = 130 if len(lines) > 2 else 165
    for ln in lines[:3]:
        d.text((64, y), ln, font=font(size), fill=INK)
        y += int(size * 1.22)
    d.text((64, 385), sub, font=font(36, False), fill=INK)
    d.rectangle([0, 450, 1200, 630], fill=YELLOW)
    d.line([0, 450, 1200, 450], fill=INK, width=5)
    for i in range(10):
        x = i * 120
        if i in (2, 6):  # 뜯긴 자리
            d.polygon([(x, 630), (x, 478), (x + 24, 466), (x + 52, 482), (x + 84, 464), (x + 120, 476), (x + 120, 630)], fill=PAPER)
        else:
            t = Image.new("RGBA", (170, 40), (0, 0, 0, 0))
            ImageDraw.Draw(t).text((2, 4), "010-○○○○-○○○○", font=font(15), fill=INK)
            t = t.rotate(-90 + (i * 7 % 5 - 2), expand=True)
            im.paste(t, (x + 40, 462), t)
        if i:
            for yy in range(456, 630, 18):
                d.line([x, yy, x, yy + 9], fill=INK, width=3)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.quantize(32).save(path, optimize=True)


def og_images():
    """보관해 둔 그림을 먼저 모두 복사하고, 없는 것만 새로 그린다. 글꼴이 없는 곳(리눅스 CI)에서는 복사만 한다."""
    if STORE.is_dir():
        shutil.copytree(STORE, OUT / "og", dirs_exist_ok=True)
    todo = [r for r in wanted() if not (STORE / r[0]).exists()]
    if not todo:
        return
    try:
        from functools import cache

        from PIL import Image, ImageDraw, ImageFont

        @cache
        def font(size, bold=True):
            return ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf" if bold else "C:/Windows/Fonts/malgun.ttf", size)
        font(10)
    except (ImportError, OSError) as err:
        print(f"새 공유 그림 {len(todo)}개를 그리지 못해 home.png로 대신함: {err}")
        return
    for name, title, sub in todo:
        draw(STORE / name, title, sub, Image, ImageDraw, font)
        (OUT / "og" / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(STORE / name, OUT / "og" / name)
    print(f"공유 그림 {len(todo)}개를 새로 그림")
