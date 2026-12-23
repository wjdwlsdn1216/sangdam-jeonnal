"""data/brands.json으로 정적 사이트(site/)를 만든다. 서버 없이 열리는 HTML만 만든다.

환경 변수
- SITE_URL: 배포 주소(예: https://이름.github.io/저장소). canonical, og:image, sitemap에 쓴다.
- BASE: 사이트가 하위 경로에 놓일 때 그 경로(예: /저장소). 없으면 빈 값.

나눠 둔 곳: site_core.py(표기·페이지 틀), site_questions.py(질문 규칙), site_pages.py(페이지 본문), site_og.py(공유 그림)
"""
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_pages as pages  # noqa: E402
from site_core import OUT, SITE_URL, SRC, load, sector_slug, tidy_dots, won  # noqa: E402,F401
from site_pages import note_text  # noqa: E402,F401
from site_og import og_images  # noqa: E402
from site_questions import lead_said, low_close, number_line, owner_questions, practice_data, questions_for, request_text  # noqa: E402,F401

PRIVATE = ["call/", "note/"]  # 이 기기에 저장한 것을 보는 화면이라 sitemap에 넣지 않는다


def main():
    d = load()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "assets").mkdir(parents=True)
    for f in ("style.css", "app.js", "paste.js", "call.js", "icon.svg"):
        shutil.copy(SRC / f, OUT / "assets" / f)
    og_images()  # 페이지가 그림이 있는지 보고 고르므로 먼저 만든다
    sectors = sorted({b["sector"] for b in d["brands"]})
    pages.build_index()
    for b in d["brands"]:
        pages.build_brand(b)
    for q in d["questions"]:
        pages.build_question(q)
    for s in sectors:
        pages.build_sector(s)
    for make in (pages.build_call, pages.build_note, pages.build_compare, pages.build_found, pages.build_list, pages.build_about, pages.build_404):
        make()
    paths = ["", "found/", "list/", "compare/", "about/"] + [f"sector/{sector_slug(s)}/" for s in sectors] + [f"q/{q['slug']}/" for q in d["questions"]] + [f"brand/{b['slug']}/" for b in d["brands"]]
    if SITE_URL:
        sm = "".join(f"<url><loc>{SITE_URL}/{quote(p)}</loc><lastmod>{d['latest_week']}</lastmod></url>\n" for p in paths)
        (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n', encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n" + (f"Sitemap: {SITE_URL}/sitemap.xml\n" if SITE_URL else ""), encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"페이지 {len(paths) + len(PRIVATE)}개(검색에 내는 주소 {len(paths)}개) → {OUT}")


if __name__ == "__main__":
    main()
