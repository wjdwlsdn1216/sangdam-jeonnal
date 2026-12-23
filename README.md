# 열 통

프랜차이즈 본사가 줘야 하는 점주 전화번호 열 개를 받아 내고, 열 통을 걸고, 답을 한 장 장부로 모으는 사이트입니다. 가맹 상담을 앞둔 예비 점주가 씁니다.

- 배포 주소: https://wjdwlsdn1216.github.io/sangdam-jeonnal/
- 시연 영상: https://www.youtube.com/watch?v=MP3m1IB7kIA (2분 50초, 다시 찍기 `python scripts/demo_video.py`)
- 주간 갱신 실행 기록: [주간 갱신과 배포, 2026-12-23](https://github.com/wjdwlsdn1216/sangdam-jeonnal/actions/runs/51349331005) (GenRank에서 자료를 다시 받아 만들고 배포한 실행, 그 실행이 남긴 커밋 `7068c0e`)
- GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작. AI 답 자료 출처: [GenRank.com](https://www.genrank.com)

## 휴대폰 화면

| 첫 화면 | 통화 중 | 쪽지가 장부에 붙음 | 열 통 장부 |
|---|---|---|---|
| ![첫 화면. 검색, 쪽지 열 장, 큰 단추, 빈 장부 한 줄](docs/screens/home-375.png) | ![통화 화면. 질문 하나와 답 단추](docs/screens/call-question-375.png) | ![뜯긴 쪽지가 장부의 첫 칸에 내려앉는 순간](docs/screens/move-2-375.png) | ![질문마다 열 칸인 장부](docs/screens/book-375.png) |
| 내리지 않고 찾고, 바로 문자를 보냄 | 귀에서 떼고 보는 화면이라 한 번에 질문 하나 | 한 통을 마칠 때마다 한 장 | 세로로 같은 자리는 같은 점주 |

브랜드, AI 문장, 신고 숫자는 실제 메가커피 자료입니다. 장부의 답은 연습 화면에 넣은 시연용이고 실제 점주 답이 아닙니다([연습 표시가 있는 위쪽까지](docs/screens/note-375.png)). 번호는 없는 번호입니다.

통화를 마치면 쪽지가 이렇게 움직입니다. 기기에서 동작 줄이기를 켜면 움직임 없이 답만 나옵니다.

| 뜯김 | 장부로 내려감 | 답이 찍힘 |
|---|---|---|
| ![](docs/screens/move-1-375.png) | ![](docs/screens/move-2-375.png) | ![](docs/screens/move-3-375.png) |

## 쓰는 순서

1. 브랜드를 찾고 [번호 열 개 달라고 문자 보내기]를 누릅니다. 받을 문서와 법 조항(가맹사업법 제7조, 제11조)을 적은 문자가 열립니다. 브랜드를 고르기 전에 누르면 검색 칸으로 가서 먼저 고르라고 알리고, 컴퓨터에서는 [보낼 문자 보기·복사]로 바뀝니다.
2. 받은 명단을 통째로 붙여 넣고 받은 날을 고릅니다. 계약할 수 있는 가장 이른 날이 나옵니다.
3. 전화를 겁니다. 그 브랜드의 신고 숫자로 고른 질문이 하나씩 나오고, 답은 단추로 고릅니다.
4. 장부에서 답의 분포를 AI가 한 말, 신고 숫자와 나란히 보고, 본사에 되물을 세 가지를 가져갑니다. [가족에게 장부 보내기]는 휴대폰의 공유 창을 엽니다.

**다시 열면** 첫 화면이 바뀝니다. "메가커피 1통 했습니다. 9통 남았습니다."가 제목이 되고, 다음 점주에게 이어서 거는 단추, 계약할 수 있는 날, 새 측정 주 알림이 나옵니다([화면](docs/screens/resume-375.png)). 달력 파일에는 날마다 걸 통화와 이 사이트 주소가 들어 있습니다.

## 조건별로 볼 곳

| 볼 것 | 화면 | 코드 | 캡처 |
|---|---|---|---|
| 첫 화면에서 바로 쓰기 | `/` | [`site_pages.py:236`](scripts/site_pages.py#L236) build_index | [첫 화면](docs/screens/home-375.png) |
| 다시 오면 이어 하기 | `/` | [`app.js:286`](src/app.js#L286) 이어 하기 | [다시 온 화면](docs/screens/resume-375.png) |
| 줄마다 그 자료의 GenRank 페이지 | `/`, `/sector/커피/`, `/found/`, 질문·브랜드 페이지 | [`site_core.py:142`](scripts/site_core.py#L142) gr_entity, [`site_core.py:155`](scripts/site_core.py#L155) gr_link, 줄 단위 검사 [`check_site.py:600`](scripts/check_site.py#L600) | [브랜드](docs/screens/brand-375.png), [업종](docs/screens/sector-375.png) |
| API 응답으로 만든 결과 | `/brand/메가커피/` | [`fetch_genrank.py:158`](scripts/fetch_genrank.py#L158) 받기 → [`build_data.py:435`](scripts/build_data.py#L435) 묶기 | [브랜드](docs/screens/brand-375.png) |
| 답을 세고 공정위 숫자를 이음 | `/found/` | [`build_data.py:841`](scripts/build_data.py#L841) genrank_cited, [`build_data.py:853`](scripts/build_data.py#L853) turnover | [찾은 것](docs/screens/found-375.png) |
| 휴대폰 기능 | `/call/?b=메가커피` | 전화 [`call.js:87`](src/call.js#L87) tel:, 문자 [`call.js:34`](src/call.js#L34) sms:, 달력 [`app.js:190`](src/app.js#L190) ics, 공유 [`call.js:248`](src/call.js#L248) share | [통화](docs/screens/call-question-375.png) |
| 쪽지와 장부의 움직임 | 통화를 마친 화면 | [`call.js:107`](src/call.js#L107) viewDone, [`style.css:489`](src/style.css#L489) stick | 위의 세 장 |
| 쪽마다 제목·설명·공유 그림 | 모든 쪽 | [`site_core.py:200`](scripts/site_core.py#L200) page, `scripts/site_og.py` | |
| 색·글자·칸 크기를 정한 까닭 | `/about/` | [`style.css:2`](src/style.css#L2) | [자료와 방법](docs/screens/about-375.png) |

## 안 될 때

문구는 첫 HTML의 `<template>`에 있고([`site_pages.py:526`](scripts/site_pages.py#L526) messages), 스크립트는 그것을 복사해 씁니다([`app.js:223`](src/app.js#L223) say_). `/about/`에도 표로 있습니다.

| 상황 | 화면에 나오는 말 | 코드 | 캡처 |
|---|---|---|---|
| 찾는 이름이 없음 | "이 목록에 없습니다." AI 답에 나왔지만 빠진 이름은 까닭을, 오타는 비슷한 이름을 보임 | [`app.js:326`](src/app.js#L326) hint | [화면](docs/screens/state-empty-375.png) |
| 자료를 받는 중, 10초 넘게 늦음 | "자료를 불러오는 중입니다." → "평소보다 오래 걸립니다." | [`app.js:215`](src/app.js#L215) loadJSON | [화면](docs/screens/state-loading-375.png) |
| 못 받음(25초에 멈춤) | "자료를 불러오지 못했습니다." + [다시 불러오기] | [`call.js:269`](src/call.js#L269) start | [통화](docs/screens/state-call-error-375.png), [나란히 보기](docs/screens/state-error-375.png) |
| 없는 브랜드 주소 | "이 브랜드의 통화 화면이 없습니다." + [브랜드 찾기] | [`call.js:269`](src/call.js#L269) start | |
| 저장이 막힌 브라우저 | "이 브라우저는 저장이 막혀 있거나 자리가 없습니다." 장부까지는 이어짐 | [`app.js:12`](src/app.js#L12) storeFailed | [화면](docs/screens/state-nosave-375.png) |
| 스크립트가 꺼짐 | "스크립트가 꺼져 있습니다." 쪽지, 첫마디, 빈 장부는 보임 | [`site_pages.py:540`](scripts/site_pages.py#L540) build_call | [화면](docs/screens/state-noscript-375.png) |
| 공유 창이 안 열림 | "공유 창을 열지 못해 글로 복사했습니다." | [`call.js:246`](src/call.js#L246) share | |
| 새 측정이 두 주 넘게 없음 | 모든 화면 위에 자료가 오래됐다는 안내 | [`app.js:279`](src/app.js#L279) old-week | |
| 받기 실패, 빈 주 | 멈추고 전 주 사이트를 남김 | [`fetch_genrank.py:66`](scripts/fetch_genrank.py#L66) get, [`build_data.py:418`](scripts/build_data.py#L418) problems | [시험](tests/test_fetch.py) |

## 자료에서 찾은 것

`/found/`에 답 원문 링크와 세는 방법이 있습니다. `python scripts/build_data.py`가 세어 `data/brands.json`의 `facts`에 넣습니다. 이 파일은 손으로 고치지 않습니다. 필드 설명은 [data/SCHEMA.md](data/SCHEMA.md)에 있습니다.

1. **AI가 댄 출처에 AI 순위가 있었습니다.** 답 522편 중 20편이 GenRank.com을 출처로 달았습니다. 모두 Naver AI Briefing이고, 2026-11-22 주부터 주마다 3, 2, 3, 5, 7편입니다(`genrank_cited`). AI 한 종류, 외식 한 분야, 최근 5주의 일이고 추천이 바뀌었는지는 알 수 없습니다.
2. "창업하기 좋은 외식 프랜차이즈 추천해 줘" 답 66편 중 점주에게 물어보라고 한 답은 18편, 그 번호가 적힌 문서(인근 가맹점 현황)를 말한 답은 1편입니다(`owner_advice`). Google AI Mode, Microsoft Copilot, Naver AI Briefing의 답 21편에는 점주에게 물어보라는 말이 없었습니다. 계약 전 14일을 말한 답은 3편, 가맹거래사를 말한 답은 0편입니다(`before_contract`).
3. 답 5편이 폐점률이 낮다고 한 메가커피는 2024년 한 해 끝난 계약이 13곳, 명의 변경이 441곳입니다(`low_close_claims`). 명의 변경에는 가족 이전이나 법인 전환이 들어 있을 수 있습니다.
4. 답에 나온 브랜드 141개를 더하면 끝난 계약 3,308곳, 명의 변경 4,844곳입니다(`turnover`). 명의 변경 비율은 같은 크기 브랜드의 가운데쯤이고, 끝난 계약 비율은 더 낮습니다(`size_matched`). AI 답에 나온 곳이 더 많이 바뀐다는 뜻이 아닙니다.

## 자료가 화면에 오기까지

| 받는 곳 | 저장 | 쓰는 화면 |
|---|---|---|
| GenRank API v2 `/runs`, `/categories/services-restaurant-brands/questions` | `data/genrank/` | 측정 주, 질문 8개 |
| GenRank API v2 `/questions/{slug}/results` | `data/genrank/results/`(저장소에 올리지 않음) | AI 문장, 편수, 출처 |
| GenRank API v2 `/categories/services-restaurant-brands/rankings` | `data/genrank/rankings.json` | 브랜드 페이지의 이번 주 AI 언급 순위 |
| 공정거래위원회 가맹점 현황(공공데이터포털 15110241), 창업 금액(15110265) | `data/ftc/` | 끝난 계약, 명의 변경, 평균매출, 창업 비용, 질문 고르기 |

`scripts/build_data.py`가 브랜드 이름으로 잇습니다. 표기가 다른 이름만 잇는 별칭 표가 코드에 있고, 거기에 숫자는 없습니다. AI 답 원문은 올리지 않고 센 결과와 짧은 인용만 두며, 원문은 GenRank 링크로 봅니다.

## 실행과 검사

Python 3.12 이상이면 되고 설치할 패키지는 없습니다. 화면을 찍거나 눌러 볼 때만 Playwright, 공유 그림을 새로 그릴 때만 Pillow가 필요합니다.

```
python scripts/build_site.py                          # 키 없이 저장소의 자료로 site/를 만든다
python -m http.server 8765 --directory site

python -m unittest discover -s tests                  # 테스트
python scripts/check_site.py                          # 화면의 숫자·인용·링크가 자료와 같은지 본다. 배포용은 --release
python scripts/walkthrough.py                         # 찾기부터 전체 지우기까지 눌러 보고 폭 여섯 가지를 잰다
```

자료부터 새로 받으려면 환경 변수 `GENRANK_API_KEY`, `DATA_GO_KR_KEY`를 넣고 `fetch_genrank.py`, `fetch_ftc.py`, `build_data.py`, `build_site.py`를 차례로 돌립니다. 키는 환경 변수로만 읽고, 방문자의 브라우저는 API를 부르지 않습니다. 배포용은 `SITE_URL`(배포 주소)과 `BASE`(하위 경로)를 줍니다. 매주 갱신은 [weekly.yml](.github/workflows/weekly.yml)에 있습니다. 자세한 것은 [docs/개발.md](docs/개발.md)에 있습니다.

2026-12-23 결과: 테스트 106개 통과, 배포 조건 검사 45항목 통과, 조작 시험 122가지 통과. 320·375·390·430·768·1366 폭에서 화면 17개를 열어 가로 넘침 0px, 44px보다 작은 누르는 칸 0개(글 속 링크 제외), 가장 작은 글자 14px. 브랜드 273, 업종 15, 질문 8쪽이 저마다 주소를 가집니다.

## 한계와 권리

- AI가 이름을 꺼낸 횟수와 순위는 품질이나 매출 순위가 아닙니다. 낱말로 세므로 돌려 말한 것은 세지 못합니다.
- 정보공개서 숫자는 본사가 등록한 값이고 2024년 한 해의 것으로 봅니다. 그 근거는 `/about/`에 있으며 공정위 문서로 직접 확인한 것은 아닙니다. 창업 비용에는 점포 보증금과 권리금이 없습니다.
- 이름이 정확히 맞는 브랜드만 이었습니다. 잇지 못한 이름은 `/about/`에 있습니다.
- 점주 열 명의 답은 그 브랜드 전체를 대신하지 않습니다. 날짜 계산은 공휴일을 모르고, 법 설명은 법률 자문이 아닙니다.
- 점주 상호, 번호, 답은 그 기기의 브라우저에만 남습니다. 보내기·복사·인쇄에는 상호, 번호, 메모가 들어가지 않습니다. 모든 화면 아래에 전체 지우기 단추가 있습니다.
- AI 도구: Claude Code(코드 작성과 자료 확인). 남의 코드, 그림, 글꼴 파일은 없습니다. AI 답의 인용과 측정값은 GenRank.com, 숫자는 공정거래위원회 자료(이용 허락 범위 제한 없음)입니다.
