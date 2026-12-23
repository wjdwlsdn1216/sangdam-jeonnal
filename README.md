# 열 통
AI가 이 브랜드를 두고 한 말(GenRank) 한 줄마다, 점주 열 명의 답을 옆에 놓는 장부입니다. 본사가 줘야 하는 번호 열 개를 받아 열 통을 겁니다. 가맹 상담을 앞둔 예비 점주가 휴대폰으로 씁니다. 배포: https://wjdwlsdn1216.github.io/sangdam-jeonnal/ · 시연 영상: https://www.youtube.com/watch?v=MP3m1IB7kIA (2분 50초, 다시 찍기 `python scripts/demo_video.py`) · AI 답 자료 출처: [GenRank.com](https://www.genrank.com) · GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작
## 실행 방법
```
git clone https://github.com/wjdwlsdn1216/sangdam-jeonnal && cd sangdam-jeonnal
python scripts/build_site.py                        # 키 없이 저장소의 자료로 site/에 303쪽을 만든다(Python 3.12 이상, 설치할 패키지 없음)
python -m http.server 8765 --directory site         # http://localhost:8765
```
자료부터 새로 받을 때만 환경 변수 `GENRANK_API_KEY`(GenRank), `DATA_GO_KR_KEY`(공공데이터포털)를 넣고 `fetch_genrank.py` → `fetch_ftc.py` → `build_data.py` → `build_site.py`를 차례로 돌립니다. 배포용은 `SITE_URL`과 `BASE`를 줍니다.
## 쓴 GenRank API 경로 (`https://www.genrank.com/api/v2`, 받는 곳 [`fetch_genrank.py:158`](scripts/fetch_genrank.py#L158) main)
- `GET /runs` → 측정 주 목록. 모든 쪽 아래의 측정 주, 주별 막대, "이번 측정 주" 줄 ([`fetch_genrank.py:146`](scripts/fetch_genrank.py#L146))
- `GET /categories/services-restaurant-brands/questions` → 질문 8개. `/q/{slug}/` 쪽과 첫 화면의 [AI에게 물은 말] ([`fetch_genrank.py:147`](scripts/fetch_genrank.py#L147))
- `GET /questions/{slug}/results` → AI 답 원문 522편. 장부의 질문 줄 맨 위에 놓는 AI 문장([`build_data.py:313`](scripts/build_data.py#L313) topic_said), 쪽지 열 장 위의 한 줄, 브랜드별 편수, `/found/`의 세 가지 셈
- `GET /categories/services-restaurant-brands/rankings` → 고른 브랜드의 AI 언급 순위. 브랜드 쪽 머리의 세 칸([`site_pages.py:219`](scripts/site_pages.py#L219) now_ai)과 장부 머리
## 주소 (쪽마다 HTML 파일 하나. 숫자와 인용이 첫 HTML에 있음. 만드는 곳 [`build_site.py:24`](scripts/build_site.py#L24) main, [`site_core.py:135`](scripts/site_core.py#L135) brand_url)
- 브랜드 273개 `/brand/{이름}/`: [/brand/메가커피/](https://wjdwlsdn1216.github.io/sangdam-jeonnal/brand/메가커피/) · [/brand/맘스터치/](https://wjdwlsdn1216.github.io/sangdam-jeonnal/brand/맘스터치/) · [/brand/BBQ/](https://wjdwlsdn1216.github.io/sangdam-jeonnal/brand/BBQ/) ([`site_pages.py:375`](scripts/site_pages.py#L375) build_brand)
- 업종 15개 `/sector/{업종}/`: [/sector/커피/](https://wjdwlsdn1216.github.io/sangdam-jeonnal/sector/커피/) · [/sector/치킨/](https://wjdwlsdn1216.github.io/sangdam-jeonnal/sector/치킨/) · [/sector/한식/](https://wjdwlsdn1216.github.io/sangdam-jeonnal/sector/한식/) ([`site_pages.py:491`](scripts/site_pages.py#L491) build_sector)
- 질문 8개 `/q/{slug}/`: [창업하기 좋은 외식 프랜차이즈](https://wjdwlsdn1216.github.io/sangdam-jeonnal/q/restaurant-brands-best-general-7/) · [치킨 순위](https://wjdwlsdn1216.github.io/sangdam-jeonnal/q/restaurant-brands-best-general/) · [떡볶이 추천](https://wjdwlsdn1216.github.io/sangdam-jeonnal/q/restaurant-brands-best-general-4/) ([`site_pages.py:516`](scripts/site_pages.py#L516) build_question)
- [sitemap.xml](https://wjdwlsdn1216.github.io/sangdam-jeonnal/sitemap.xml) 301개 주소, [robots.txt](https://wjdwlsdn1216.github.io/sangdam-jeonnal/robots.txt) ([`build_site.py:45`](scripts/build_site.py#L45)). 그 밖에 `/found/` `/list/` `/compare/` `/about/` `/call/` `/note/`
## 쪽마다 다른 제목·설명·공유 그림 ([`site_core.py:210`](scripts/site_core.py#L210) page가 `<title>`, description, canonical, og:title, og:description, og:image를 쓰고 그림은 `scripts/site_og.py`가 그림)
- `/brand/메가커피/`: title "메가커피 점주 열 명에게 전화하기 | 열 통" / description "AI가 메가커피를 두고 한 말(GenRank)마다 점주 열 명의 답을 옆에 놓는 장부. 2025년 정보공개서 자료(2024년 말 기준) 가맹점 3,325곳, 2024년 한 해 끝난 계약 13곳, 명의 변경 441곳. AI 창업 추천 답 66편 중 36편에 나옴." / og:image `https://wjdwlsdn1216.github.io/sangdam-jeonnal/og/brand/메가커피.png`
- `/sector/커피/`: title "커피 프랜차이즈 12개의 끝난 계약과 명의 변경 | 열 통" / description "AI 답에 나온 커피 프랜차이즈 12개의 계약 종료·해지, 명의 변경, 평균매출. 2025년 정보공개서 자료(2024년 말 기준). 브랜드마다 점주 열 명에게 전화하는 화면과 장부가 있습니다." / og:image `https://wjdwlsdn1216.github.io/sangdam-jeonnal/og/sector/커피.png`
- `/q/restaurant-brands-best-general-7/`: title "“창업하기 좋은 외식 프랜차이즈 추천해 줘”에 AI가 꺼낸 브랜드 | 열 통" / description "“창업하기 좋은 외식 프랜차이즈 추천해 줘” AI 답 66편에 나온 프랜차이즈 141개의 가맹점 수, 끝난 계약, 명의 변경." / og:image `https://wjdwlsdn1216.github.io/sangdam-jeonnal/og/q/restaurant-brands-best-general-7.png`
## 휴대폰 화면 (바탕이 휴대폰 한 줄이고 640px, 900px에서 나눔. [`style.css:1`](src/style.css#L1) 맨 위에 설계 주석)
동네 전단지 모양입니다. 색은 종이 `#ffffff`, 먹 `#141414`, 형광 노랑 `#ffe600` 셋과 줄·보조 글자의 회색뿐입니다. 글자는 첫 제목 29~40px, 제목 23~30px, AI가 한 말 18px, 본문 17px, 보조 14px. 단추와 입력 칸은 50px, 누르는 칸은 모두 44px 이상입니다. 아래에 기울기와 길이가 다른 노란 쪽지 열 장이 매달려 있고, 한 통을 마치면 톱니 자국을 남기고 찢어져 장부의 그 점주 칸에 내려앉습니다. 그라데이션, 이모지, 색 띠 카드, 카드 격자, 유리 상자를 쓰지 않습니다. 그라데이션·유리 상자·색 띠·둥근 모서리·이모지가 들어오면 검사가 실패합니다([`check_site.py:675`](scripts/check_site.py#L675)).
```css
.tabs { display: grid; grid-template-columns: repeat(10, 1fr); gap: 0 3px; list-style: none; margin: 0; padding: 0 2px; border-top: 2px solid var(--ink); height: 162px; max-width: 560px; overflow: hidden; }
.tabs li:nth-child(4) { height: 148px; transform: rotate(1.6deg); }
.tabs .torn::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 17px; background: var(--neon); clip-path: polygon(0 0, 100% 0, 100% 55%, 82% 90%, 60% 48%, 41% 100%, 20% 62%, 0 88%); }
.cells { display: grid; grid-template-columns: repeat(10, minmax(0, 1fr)); gap: 3px; list-style: none; margin: 0; padding: 0; }
.cells .back { background: var(--neon); border-color: var(--ink); }
.ai-said blockquote p { max-width: none; margin: 0; font-size: 18px; font-weight: 700; line-height: 1.5; letter-spacing: -0.02em; }
button, .btn { display: inline-flex; align-items: center; justify-content: center; min-height: 50px; padding: 11px 20px; border: 2px solid var(--ink); border-radius: 0; background: var(--ink); color: var(--paper); font: 700 16px/1.3 var(--sans); text-decoration: none; text-align: center; cursor: pointer; }
@media (max-width: 400px) { .top nav a { padding: 0 6px; font-size: 14px; } .mark { font-size: 21px; padding: 0 12px 0 20px; } }
```
| 화면 폭(px) | 320 | 375 | 390 | 430 | 768 | 1366 |
|---|---|---|---|---|---|---|
| 잰 화면 수 | 17 | 17 | 17 | 17 | 17 | 17 |
| 가로 넘침 | 0px | 0px | 0px | 0px | 0px | 0px |
| 44px보다 작은 누르는 칸(글 속 링크 제외) | 0개 | 0개 | 0개 | 0개 | 0개 | 0개 |
| 가장 작은 글자 | 14px | 14px | 14px | 14px | 14px | 14px |
## 안 될 때 화면에 보이는 문구 (첫 HTML의 `<template>`에 있음, [`site_pages.py:555`](scripts/site_pages.py#L555) messages)
- 찾는 이름이 없음: "이 목록에 없습니다. AI 답에 나왔어도 공정위 자료와 이름이 맞지 않으면 빠집니다." 오타면 "메가커피를 찾으셨나요?" ([`app.js:327`](src/app.js#L327) hint)
- 받는 중 "자료를 불러오는 중입니다." → 10초 "평소보다 오래 걸립니다. 연결이 느린 것 같습니다." → 25초 "자료를 불러오지 못했습니다. 인터넷 연결을 확인해 주세요." + [다시 불러오기] ([`app.js:216`](src/app.js#L216) loadJSON, [`call.js:281`](src/call.js#L281) start)
- 없는 주소 "이 브랜드의 통화 화면이 없습니다." · 저장 막힘 "이 브라우저는 저장이 막혀 있거나 자리가 없습니다." ([`app.js:13`](src/app.js#L13) storeFailed) · 스크립트 꺼짐 "스크립트가 꺼져 있습니다." · 통화 전 "아직 마친 통화가 없습니다."
```js
var t1 = setTimeout(slow, 10000), t2 = setTimeout(function () { if (ctl) ctl.abort(); }, 25000);
box.innerHTML = ""; box.appendChild($("#msg-" + id).content.cloneNode(true));
}).catch(function (e) { if (e && e.message === "404") Y.say(app, "gone"); else Y.say(app, "fail", start); });
```
## 저장·갱신·키
- 받은 응답은 `data/genrank/`에 저장하고 화면은 저장한 것만 읽습니다. 매주 월·화 아침 [weekly.yml](.github/workflows/weekly.yml)이 새 주를 받아 만들고 검사하고 배포하며, 답이 비면 멈추고 전 주 사이트를 남깁니다. 실행 기록: [주간 갱신과 배포, 2026-12-23](https://github.com/wjdwlsdn1216/sangdam-jeonnal/actions/runs/51349331005) (GenRank에서 자료를 다시 받아 만들고 배포한 실행, 그 실행이 남긴 커밋 `7068c0e`)
- API 키는 환경 변수와 Actions Secrets로만 읽고([`fetch_genrank.py:21`](scripts/fetch_genrank.py#L21)) 방문자의 브라우저는 API를 부르지 않습니다. 점주 상호·번호·답은 그 기기의 localStorage에만 있고 주소·복사·공유·인쇄에 상호와 번호가 들어가지 않습니다. 모든 화면 아래에 전체 지우기 단추가 있습니다.

## 자료에서 찾은 것

`/found/`에 답 원문 링크와 세는 방법이 있습니다. `python scripts/build_data.py`가 세어 `data/brands.json`의 `facts`에 넣습니다. 이 파일은 손으로 고치지 않습니다. 필드 설명은 [data/SCHEMA.md](data/SCHEMA.md)에 있습니다.

1. **AI는 점주에게 물어보라면서 번호 받는 법은 거의 말하지 않습니다.** "창업하기 좋은 외식 프랜차이즈 추천해 줘" 답 66편 중 점주에게 물어보라고 한 답은 18편, 그 번호가 적힌 문서(인근 가맹점 현황)를 말한 답은 1편입니다(`owner_advice`). Google AI Mode, Microsoft Copilot, Naver AI Briefing 3종의 답 21편에는 점주에게 물어보라는 말이 한 번도 없었습니다. `/found/`에 AI 9종 × 9주 칸 그림이 있습니다([`site_pages.py:209`](scripts/site_pages.py#L209) advice_grid).
2. **AI가 댄 출처에 AI 순위가 있었습니다.** 답 522편 중 20편이 GenRank.com을 출처로 달았습니다. 모두 Naver AI Briefing이고, 2026-11-22 주부터 주마다 3, 2, 3, 5, 7편입니다(`genrank_cited`). AI 한 종류, 외식 한 분야, 최근 5주의 일이고 추천이 바뀌었는지는 알 수 없습니다.
3. 답 5편이 폐점률이 낮다고 한 메가커피는 2024년 한 해 끝난 계약이 13곳, 명의 변경이 441곳입니다(`low_close_claims`). 명의 변경에는 가족 이전이나 법인 전환이 들어 있을 수 있습니다.
4. 답에 나온 브랜드 141개를 더하면 끝난 계약 3,308곳, 명의 변경 4,844곳입니다(`turnover`). 명의 변경 비율은 같은 크기 브랜드의 가운데쯤이고, 끝난 계약 비율은 더 낮습니다(`size_matched`). AI 답에 나온 곳이 더 많이 바뀐다는 뜻이 아닙니다.

## 장부 한 줄

질문마다 위에서부터 AI가 한 말(AI 이름, 측정 주, GenRank 링크), 점주 열 칸, 본사가 신고한 숫자가 놓입니다([`call.js:223`](src/call.js#L223) book, 질문 규칙 [`site_questions.py:106`](scripts/site_questions.py#L106) owner_questions, AI 문장 고르기 [`site_questions.py:215`](scripts/site_questions.py#L215) with_ai). AI 줄은 통화 전에도 채워져 있고, 통화를 마칠 때마다 "AI 1 : 점주 n"의 n이 늘어납니다. 그 질문의 이야기를 한 AI 문장이 없으면 없다고 적습니다. 브랜드 273개의 질문 1,859개 가운데 420개에 AI 문장이 있습니다.

| 첫 화면 | 통화 중 | 쪽지가 장부에 붙음 | 열 통 장부 |
|---|---|---|---|
| ![첫 화면. 검색, AI가 한 말, 쪽지 열 장, 큰 단추](docs/screens/home-375.png) | ![통화 화면. 질문 하나와 답 단추](docs/screens/call-question-375.png) | ![뜯긴 쪽지가 장부의 첫 칸에 내려앉는 순간](docs/screens/move-2-375.png) | ![질문마다 AI가 한 말과 열 칸이 있는 장부](docs/screens/book-375.png) |

브랜드, AI 문장, 신고 숫자는 실제 메가커피 자료입니다. 장부의 답은 연습 화면에 넣은 시연용이고 실제 점주 답이 아닙니다([연습 표시가 있는 위쪽까지](docs/screens/note-375.png)). 번호는 없는 번호입니다. 기기에서 동작 줄이기를 켜면 움직임 없이 답만 나옵니다.

## 쓰는 순서

1. 브랜드를 찾으면 AI가 그 브랜드를 두고 한 말과 이번 측정 주에 말한 AI 수, 순위가 바로 나옵니다. [번호 열 개 달라고 문자 보내기]를 누르면 받을 문서와 법 조항(가맹사업법 제7조, 제11조)을 적은 문자가 열립니다. 컴퓨터에서는 [보낼 문자 보기·복사]로 바뀝니다.
2. 받은 명단을 통째로 붙여 넣고 받은 날을 고릅니다. 계약할 수 있는 가장 이른 날이 나옵니다.
3. 전화를 겁니다. 질문이 하나씩 나오고, 답은 단추로 고릅니다.
4. 장부에서 AI가 한 말마다 점주 답의 분포를 보고, 본사에 되물을 세 가지를 가져갑니다. [가족에게 장부 보내기]는 휴대폰의 공유 창을 엽니다.

**다시 열면** 첫 화면이 바뀝니다. "메가커피 1통 했습니다. 9통 남았습니다."가 제목이 되고, 다음 점주에게 이어서 거는 단추, 계약할 수 있는 날, 새 측정 주 알림이 나옵니다([화면](docs/screens/resume-375.png)). 달력 파일에는 날마다 걸 통화와 이 사이트 주소가 들어 있습니다.

## 더 볼 곳

| 볼 것 | 화면 | 코드 | 캡처 |
|---|---|---|---|
| 첫 화면에서 바로 쓰기 | `/` | [`site_pages.py:263`](scripts/site_pages.py#L263) build_index, 고른 브랜드의 AI 말 [`app.js:346`](src/app.js#L346) heroFor | [첫 화면](docs/screens/home-375.png) |
| 다시 오면 이어 하기 | `/` | [`app.js:300`](src/app.js#L300) 이어 하기 | [다시 온 화면](docs/screens/resume-375.png) |
| 줄마다 그 자료의 GenRank 페이지 | `/`, `/sector/커피/`, `/found/`, 질문·브랜드 페이지 | [`site_core.py:147`](scripts/site_core.py#L147) gr_entity, [`site_core.py:160`](scripts/site_core.py#L160) gr_link, 줄 단위 검사 [`check_site.py:635`](scripts/check_site.py#L635) | [브랜드](docs/screens/brand-375.png), [업종](docs/screens/sector-375.png) |
| 답을 세고 공정위 숫자를 이음 | `/found/` | [`build_data.py:872`](scripts/build_data.py#L872) genrank_cited, [`build_data.py:884`](scripts/build_data.py#L884) turnover | [찾은 것](docs/screens/found-375.png) |
| 휴대폰 기능 | `/call/?b=메가커피` | 전화 [`call.js:90`](src/call.js#L90) tel:, 문자 [`call.js:37`](src/call.js#L37) sms:, 달력 [`app.js:201`](src/app.js#L201) ics, 공유 [`call.js:260`](src/call.js#L260) share | [통화](docs/screens/call-question-375.png) |
| 쪽지와 장부의 움직임 | 통화를 마친 화면 | [`call.js:110`](src/call.js#L110) viewDone, [`style.css:132`](src/style.css#L132) stick | [1](docs/screens/move-1-375.png), [2](docs/screens/move-2-375.png), [3](docs/screens/move-3-375.png) |
| 안 될 때의 화면 | | | [없는 이름](docs/screens/state-empty-375.png), [받는 중](docs/screens/state-loading-375.png), [못 받음](docs/screens/state-call-error-375.png), [저장 막힘](docs/screens/state-nosave-375.png), [스크립트 꺼짐](docs/screens/state-noscript-375.png) |

## 자료가 화면에 오기까지

GenRank 네 경로의 응답(`data/genrank/`, AI 답 원문은 저장소에 올리지 않음)과 공정거래위원회 가맹점 현황(공공데이터포털 15110241), 창업 금액(15110265)(`data/ftc/`)을 `scripts/build_data.py`가 브랜드 이름으로 잇습니다. 표기가 다른 이름만 잇는 별칭 표가 코드에 있고, 거기에 숫자는 없습니다. 센 결과와 짧은 인용만 두며, 원문은 GenRank 링크로 봅니다.

## 테스트

```
python -m unittest discover -s tests                  # 테스트
python scripts/check_site.py                          # 화면의 숫자·인용·링크가 자료와 같은지 본다. 배포용은 --release
python scripts/walkthrough.py                         # 찾기부터 전체 지우기까지 눌러 보고 폭 여섯 가지를 잰다
```

화면을 찍거나 눌러 볼 때만 Playwright, 공유 그림을 새로 그릴 때만 Pillow가 필요합니다. 2026-12-23 결과: 테스트 111개 통과, 배포 조건 검사 47항목 통과, 조작 시험 126가지 통과.

## 받다가 문제가 생기면

- 이미 받은 질문·주는 다시 받지 않습니다. 중간에 끊겨도 받은 것은 남고, 다시 실행하면 이어서 받습니다.
- 한 질문에 AI 일부의 답만 왔으면 다 받은 것으로 보지 않습니다. 같은 주의 다른 질문과 AI 가짓수를 견주고, 가장 최근 주는 그 전 주와도 견줘 모자라면 다시 받습니다. 다시 받은 답이 더 적으면 전에 받은 것을 둡니다. 그 주의 모든 질문이 똑같이 적으면 묻는 AI가 준 것으로 보고 알림만 남깁니다.
- 분당 한도에 걸리면 서버가 알려 준 시간만큼 기다립니다. 일요일(KST)은 한도가 낮아 요청 간격을 늘립니다. 하루 한도를 다 쓰면 멈추고 남은 건수를 알려 줍니다.
- 시간 초과와 서버 오류는 간격을 두고 다시 시도합니다. 공정위 자료는 전체 건수를 다 받았을 때만 전에 받은 파일을 바꿉니다.
- 종료 코드는 0(모두 받음), 1(키가 없거나 거절됨), 2(일부만 받음, 또는 가장 최근 주의 답이 하나라도 비거나 AI 일부의 답만 옴)입니다.

## 매주 새로 고치기

`.github/workflows/weekly.yml`은 매주 월요일 아침(KST)에 GenRank의 새 주를 받아 자료를 묶고, 사이트를 만들고, 검사를 통과하면 GitHub Pages에 올립니다. 화요일 아침에 한 번 더 돕니다. 받은 자료는 Actions 캐시에 남아 이어서 받습니다.

빈 주가 올라가지 않게 세 번 막습니다. 하나라도 걸리면 배포하지 않아 전 주 사이트가 남습니다.

1. `scripts/fetch_genrank.py`: 가장 최근 주의 답이 하나라도 비거나 AI 일부의 답만 오면 종료 코드 2
2. `scripts/build_data.py`의 `problems()`: 주가 빠졌거나, 창업 질문의 답이 0편인 주가 있거나, 전에 받은 주의 답이 줄었으면 까닭을 적고 멈춤. `data/brands.json`은 그대로 둠
3. `scripts/check_site.py`: 화면에 쓴 측정 주가 이어지는지, 주마다 답이 있는지, 주별 편수의 합이 맞는지

그래도 새 측정이 두 주 넘게 들어오지 않으면 모든 화면 위에 자료가 오래됐다는 안내가 나옵니다.

공정위 자료는 저장소에 있는 것을 쓰며, 수동 실행에서 다시 받기를 고를 수 있습니다.

## 검사가 보는 것

`check_site.py`가 보는 것은 다음과 같습니다.

- 페이지마다 제목·설명·공유 그림이 있고 겹치지 않는지, 공유용 제목·설명이 화면의 것과 같은지, 색인이 막혀 있지 않은지, 내부 링크가 열리는지, 측정 주가 적혔는지. 배포용에서는 canonical과 sitemap이 실제 페이지와 같은지도 봅니다. 개인 기록 화면(`/call/`, `/note/`)은 sitemap에 넣지 않습니다.
- 값 칸: 자료에서 온 숫자는 `data-f`(값 이름)를 단 칸에 적고, 칸마다 `data/brands.json`의 값과 맞댑니다. 건수·비율·배수·편수·개수가 들어갑니다. 브랜드 합계와 업종·질문별 개수는 브랜드마다의 값에서 다시 셉니다.
- 칸 밖의 글: 브랜드 페이지는 "곳", "편", "%"가 붙은 수와 "만 원" 금액이 그 브랜드의 자료에서 나올 수 있는 값인지 봅니다. 다른 화면은 "편·개·곳·배·%·번째·종·건"이 붙은 수가 칸 밖에 있으면 실패로 셉니다(법의 10곳, 5% 기준처럼 고정된 수는 빼고). 제목과 설명문도 같은 방식으로 봅니다.
- 첫 화면과 `/found/`의 칸 줄을 읽어 주는 설명(aria-label)의 편수, AI 답 인용의 문장·AI 이름·측정 주, 통화 화면과 나란히 보기가 읽는 JSON.
- GenRank 링크: 브랜드 이름이나 숫자가 나오는 줄마다 그 브랜드의 GenRank 링크가 접힌 칸 밖에 있는지 봅니다. 쪽에 하나 있는 것으로는 통과하지 못합니다. 브랜드 페이지는 머리와 전단지 두 곳에 있어야 합니다. 질문에는 질문 링크, 업종에는 카테고리 링크가 있어야 합니다.
- 측정 주가 빠지지 않고 주마다 답이 있는지, 늦거나 못 받았을 때의 안내가 첫 HTML에 있는지.
- 이례적인 값의 확인 표시, 금지어와 이모지, 전화번호와 키 모양 문자열.

보지 못하는 것도 있습니다. 브랜드 페이지의 칸 밖 글은 그 브랜드의 다른 값과 서로 바뀌어도 잡지 못합니다. 막대 길이와 정렬용 값, 공유 그림 속 글자, `src/`의 스크립트가 브라우저에서 만드는 글은 보지 않습니다. `data/brands.json` 자체가 맞는지는 이 검사가 아니라 `scripts/build_data.py`와 원자료에 달려 있습니다.

`.github/workflows/ci.yml`은 main에 올리거나 PR을 열 때마다 테스트와 이 검사를 돌리도록 짜여 있습니다. 명단 붙여 넣기 테스트는 Playwright가 없으면 건너뜁니다.

## 구조

- `scripts/build_data.py`: 이름 맞추기(정확히 같은 이름 + 손으로 적은 별칭 표), 비율·가운데값, AI 답에 나온 말 세기
- `scripts/build_site.py`: 사이트 만들기 시작점, sitemap, robots
- `scripts/site_core.py`, `site_pages.py`, `site_questions.py`, `site_og.py`: 공통 틀과 표기, 페이지, 점주·본사 질문 규칙, 공유 그림
- `src/app.js`: 찾기, 이어 하기, 날짜 계산, 나란히 보기, 저장과 지우기
- `src/call.js`: 통화 화면과 장부
- `src/paste.js`: 붙여 넣은 명단에서 상호와 번호 읽기
- `src/style.css`: 화면과 인쇄
- `scripts/capture.py`, `walkthrough.py`, `demo_video.py`: 화면 찍기, 눌러 보는 시험, 시연 영상. 열 통을 채운 장부는 연습 화면에 답을 넣어 찍으므로 "연습입니다"가 함께 나옵니다

## 한계와 권리

- AI가 이름을 꺼낸 횟수와 순위는 품질이나 매출 순위가 아닙니다. 낱말로 세므로 돌려 말한 것은 세지 못합니다.
- 질문마다 놓는 AI 문장도 낱말로 고릅니다. 한 문장에 여러 브랜드가 함께 나올 수 있습니다.
- 정보공개서 숫자는 본사가 등록한 값이고 2024년 한 해의 것으로 봅니다. 그 근거는 `/about/`에 있으며 공정위 문서로 직접 확인한 것은 아닙니다. 창업 비용에는 점포 보증금과 권리금이 없습니다.
- 이름이 정확히 맞는 브랜드만 이었습니다. 잇지 못한 이름은 `/about/`에 있습니다.
- 점주 열 명의 답은 그 브랜드 전체를 대신하지 않습니다. 날짜 계산은 공휴일을 모르고, 법 설명은 법률 자문이 아닙니다.
- AI 도구: Claude Code(코드 작성과 자료 확인). 남의 코드, 그림, 글꼴 파일은 없습니다. AI 답의 인용과 측정값은 GenRank.com, 숫자는 공정거래위원회 자료(이용 허락 범위 제한 없음)입니다.
