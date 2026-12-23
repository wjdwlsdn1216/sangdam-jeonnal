# 열 통

프랜차이즈 본사는 계약 전에 가까운 점주 열 명의 전화번호를 줘야 합니다. 그 열 통을 걸게 돕는 정적 사이트입니다. AI가 권한 외식 브랜드마다 점주에게 물을 말을 만들고, 답을 모아 본사에 되물을 말을 뽑습니다.

| 첫 화면 | 통화 중 | 한 통 끝 | 본사에 되물을 말 |
|---|---|---|---|
| ![첫 화면](docs/screens/home-375.png) | ![통화 화면](docs/screens/call-question-375.png) | ![쪽지가 뜯긴 화면](docs/screens/call-torn-375.png) | ![결과 화면](docs/screens/note-375.png) |

`python scripts/walkthrough.py`로 잰 값입니다. 폭마다 화면 16개를 열었습니다(Chromium, 2026-12-23).

| 폭 | 가로 넘침 | 44px보다 작은 누르는 칸 | 가장 작은 글자 | 첫 화면 검색 칸 아래 끝 |
|---|---|---|---|---|
| 320 | 0px | 0개 | 14px | 495px |
| 375 | 0px | 0개 | 14px | 458px |
| 390 | 0px | 0개 | 14px | 463px |
| 430 | 0px | 0개 | 14px | 478px |
| 768 | 0px | 0개 | 14px | 496px |
| 1366 | 0px | 0개 | 14px | 546px |

누르는 칸은 단추, 입력 칸, 메뉴, 목록과 표의 링크를 쟀습니다(글 속 링크 제외). 768·1366 폭 캡처는 [docs/screens](docs/screens/)에 있습니다.

- 배포 주소: https://wjdwlsdn1216.github.io/sangdam-jeonnal/
- 배포 실행 기록: [주간 갱신과 배포, 2026-12-23](https://github.com/wjdwlsdn1216/sangdam-jeonnal/actions/runs/51323968628) (저장소의 자료로 배포만 한 실행)
- 시연 영상: https://www.youtube.com/watch?v=NCfQxnTmUlY (2분 21초, 다시 찍기 `python scripts/demo_video.py`)
- GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작. AI 답 자료 출처: [GenRank.com](https://www.genrank.com)

## 어디를 보면 되나

| 볼 것 | 확인할 곳 |
|---|---|
| 쪽마다 다른 제목·설명·공유 그림 | 틀은 `scripts/site_core.py`의 `page()`. 문장은 `scripts/site_pages.py`의 `build_index`, `build_brand`, `build_sector`, `build_question`, `build_found` 등 쪽마다의 함수. 그림은 `scripts/site_og.py`의 `wanted()`와 `draw()` |
| 따로 열리는 주소, sitemap, robots | `scripts/build_site.py`의 `main()`. 브랜드 273, 업종 15, 질문 8, sitemap 주소 301개 |
| 자료가 늦거나 안 올 때 | `src/app.js`의 `loadJSON()`(10초 뒤 늦는다고 알리고 25초에 멈춤), `src/call.js`의 `start()`, 나란히 보기의 `start`. 화면은 [늦을 때](docs/screens/state-loading-375.png), [못 받았을 때](docs/screens/state-error-375.png) |
| 찾는 이름이 없을 때 | `src/app.js`의 `hint()`. 공정위 자료와 이어지지 않은 이름은 AI 답 편수를, 오타는 비슷한 이름을 보여 줌. [화면](docs/screens/state-empty-375.png) |
| 저장이 막힌 브라우저 | `src/app.js`의 `storeFailed()`. 통화 화면 안에서 결과까지 이어짐 |
| 색·글자·여백 | `src/style.css` 맨 위. 흰색 `#ffffff`, 먹색 `#141414`, 형광 노랑 `#ffe600`, 회색 `#54544e`·`#bdbdb6`·`#e3e3df`. 본문 17px에 줄 간격 1.65, 보조 글자 14px, 옆 여백 20px(900px부터 36px), 누르는 칸 44px 이상(글 속 링크 제외) |
| 자료에서 찾은 것과 세는 코드 | 아래 "찾은 것 세 가지" |
| 테스트·검사·조작 시험 | 아래 "검사와 테스트" |

## 누가 언제 쓰나

가맹 상담을 앞둔 예비 점주가 상담 전날 엽니다. 본사는 정보공개서와 함께 예정지에서 가까운 가맹점 10곳의 상호·소재지·전화번호를 줘야 하고(가맹사업법 제7조), 문서를 받은 날부터 14일은 계약할 수 없습니다. 그동안 하루 한 통씩 겁니다. 법 설명은 쉬운 말로 옮긴 것이며 법률 자문이 아닙니다.

1. 브랜드를 찾으면 AI가 그 브랜드를 두고 한 말, 2024년 한 해 끝난 계약과 명의 변경, 그 숫자에서 고른 점주 질문이 나옵니다.
2. 본사에 보낼 명단 요청 문자를 보내거나 복사합니다. 문서 받은 날을 적으면 계약할 수 있는 가장 이른 날과 달력 파일(.ics)이 나옵니다. 정보공개서·명단(제7조)과 가맹계약서(제11조)를 따로 세고, 자문을 받은 문서만 7일로 셉니다.
3. 명단을 붙여 넣고 전화를 겁니다. 질문이 하나씩 나오고 답 단추를 누르면 저장됩니다. 한 통이 끝나면 쪽지가 한 장 뜯깁니다. 명단이 없으면 지어낸 가게로, 또는 그 브랜드의 실제 질문으로 연습할 수 있습니다. 연습 결과에는 실제 점주 답이 아니라고 적힙니다.
4. AI가 한 말, 신고 자료, 점주 답을 맞대어 본사에 되물을 말 세 가지를 뽑습니다. 복사·보내기·인쇄에는 점주 이름과 번호, 메모가 들어가지 않습니다.

## 찾은 것 세 가지

사이트의 `/found/`에 답 원문과 세는 방법이 있습니다. 세는 코드는 모두 `scripts/build_data.py`의 `main()`에 있고, 값은 `data/brands.json`의 `facts` 아래에 같은 이름으로 들어 있습니다.

1. "창업하기 좋은 외식 프랜차이즈 추천해 줘" 답 66편 중 점주에게 물어보라고 한 답은 18편, 본사가 줘야 하는 인근 가맹점 현황 문서를 말한 답은 1편입니다(`owner_advice`).
2. AI가 폐점률이 낮다고 한 메가커피는 2024년 한 해 끝난 계약이 13곳, 명의 변경이 441곳입니다(`low_close_claims`). 명의 변경에는 가족 이전이나 법인 전환이 들어 있을 수 있습니다.
3. AI가 권한 브랜드 141개를 더하면 끝난 계약 3,308곳, 명의 변경 4,844곳입니다(`turnover`). 같은 크기의 브랜드와 견주면 차이가 없어(`size_matched`), AI가 권한 곳이 더 많이 바뀐다는 뜻은 아닙니다.

## 점주 번호와 답

브라우저(localStorage)에만 저장합니다. 서버가 없고 주소에도 넣지 않습니다. 통화 화면은 인쇄해도 안내 한 줄만 나옵니다. 모든 화면 아래에 전체 지우기 단추가 있습니다. 저장이 막힌 브라우저, 자료를 못 받았을 때, 찾는 브랜드가 없을 때는 화면 안에 알립니다.

## 쓰는 자료

| 자료 | 경로 | 받는 스크립트 |
|---|---|---|
| GenRank API v2 (`https://www.genrank.com/api/v2`) | `/runs`, `/categories/services-restaurant-brands/questions`, `/categories/services-restaurant-brands/rankings`, `/questions/{slug}/results` | `scripts/fetch_genrank.py` |
| 공정거래위원회 가맹정보 브랜드별 가맹점 현황 (공공데이터포털 15110241) | `FftcBrandFrcsStatsService/getBrandFrcsStats` | `scripts/fetch_ftc.py` |
| 공정거래위원회 가맹정보 브랜드별 창업 금액 현황 (공공데이터포털 15110265) | `FftcBrandFntnStatsService/getBrandFntnStats` | `scripts/fetch_ftc.py` |

- 두 공공 자료의 이용 허락 범위는 공공데이터포털에 "제한 없음"으로 적혀 있습니다. 받은 그대로 `data/ftc/`에 있습니다.
- AI 답 원문은 저장소에 올리지 않습니다. 답을 세어 묶은 결과와 짧은 인용만 `data/brands.json`에 있고, 화면에는 원문이 있는 GenRank 페이지로 가는 링크를 붙입니다.
- 다른 사이트 화면을 긁어 온 자료는 없습니다.

## 실행

Python 3.12 이상이면 되고 따로 설치할 패키지는 없습니다. 공유 그림은 `static/og/`에 있는 것을 복사합니다. 없는 그림을 새로 그릴 때만 Pillow와 Windows의 맑은 고딕이, 화면을 찍거나 조작 시험을 할 때만 Playwright가 필요합니다. 그릴 수 없으면 첫 화면 그림을 대신 씁니다.

사이트만 만들어 보기(키 필요 없음):

```
python scripts/build_site.py
python -m http.server 8765 --directory site
```

자료부터 새로 받기(PowerShell):

```
$env:GENRANK_API_KEY = "..."      # GenRank.com에서 받은 키
$env:DATA_GO_KR_KEY = "..."       # 공공데이터포털 일반 인증키(Decoding)
python scripts/fetch_genrank.py   # 질문별·주별 답을 data/genrank/에 저장
python scripts/fetch_ftc.py       # 2025·2024·2023년분을 data/ftc/에 저장
python scripts/build_data.py      # 둘을 브랜드 단위로 묶어 data/brands.json 생성
python scripts/build_site.py      # site/에 정적 HTML 생성
```

배포용으로 만들 때는 `SITE_URL`(배포 주소, 예: `https://이름.github.io/저장소이름`)과 `BASE`(하위 경로, 예: `/저장소이름`)를 환경 변수로 줍니다.

### 받다가 문제가 생기면

- 이미 받은 질문·주는 다시 받지 않습니다. 중간에 끊겨도 받은 것은 남고, 다시 실행하면 이어서 받습니다.
- 분당 한도에 걸리면 서버가 알려 준 시간만큼 기다립니다. 일요일(KST)은 한도가 낮아 요청 간격을 늘립니다. 하루 한도를 다 쓰면 멈추고 남은 건수를 알려 줍니다.
- 시간 초과와 서버 오류는 간격을 두고 다시 시도합니다. 공정위 자료는 전체 건수를 다 받았을 때만 전에 받은 파일을 바꿉니다.
- 종료 코드는 0(모두 받음), 1(키가 없거나 거절됨), 2(일부만 받음)입니다.

## 키 다루기

키는 환경 변수로만 읽고 파일·화면·출력에 남기지 않습니다. GitHub에서는 Actions Secrets에 넣습니다. 방문자의 브라우저는 GenRank나 공공데이터 API를 부르지 않고, 미리 만들어 둔 파일만 읽습니다. `scripts/check_site.py`가 배포 전에 키 모양 문자열이 있는지 봅니다.

## 매주 새로 고치기

`.github/workflows/weekly.yml`이 매주 월요일 아침(KST)에 GenRank의 새 주를 받아 자료를 묶고, 사이트를 만들고, 검사를 통과하면 GitHub Pages에 올리도록 짜여 있습니다. 실패하면 배포하지 않아 전 주 사이트가 남습니다. 바뀐 `data/brands.json`은 저장소에 커밋됩니다. AI 답 원문은 Actions 캐시에 두고, 캐시가 비면 처음 주부터 다시 받습니다. 공정위 자료는 저장소에 있는 것을 쓰며, 수동 실행에서 다시 받기를 고를 수 있습니다.

## 검사와 테스트

```
python -m unittest discover -s tests   # 금액 표기, 이름 맞추기, 질문 규칙, 명단 붙여 넣기, 검사 스크립트, API 오류 처리
python scripts/check_site.py           # 만들어진 site/ 검사. 배포용은 --release
python scripts/walkthrough.py          # 찾기부터 전체 지우기까지 눌러 보고 폭 여섯 가지를 잼
python scripts/capture.py              # 화면을 찍어 docs/screens/에 저장
```

`check_site.py`가 보는 것은 다음과 같습니다.

- 페이지마다 제목·설명·공유 그림이 있고 겹치지 않는지, 공유용 제목·설명이 화면의 것과 같은지, 색인이 막혀 있지 않은지, 내부 링크가 열리는지, GenRank 링크와 측정 주가 있는지. 배포용에서는 canonical과 sitemap이 실제 페이지와 같은지도 봅니다. 개인 기록 화면(`/call/`, `/note/`)은 sitemap에 넣지 않습니다.
- 값 칸: 자료에서 온 숫자는 `data-f`(값 이름)를 단 칸에 적고, 칸마다 `data/brands.json`의 값과 맞댑니다. 건수·비율·배수·편수·개수가 들어갑니다. 브랜드 합계와 업종·질문별 개수는 브랜드마다의 값에서 다시 셉니다.
- 칸 밖의 글: 브랜드 페이지는 "곳", "편", "%"가 붙은 수와 "만 원" 금액이 그 브랜드의 자료에서 나올 수 있는 값인지 봅니다. 다른 화면은 "편·개·곳·배·%·번째·종·건"이 붙은 수가 칸 밖에 있으면 실패로 셉니다(법의 10곳, 5% 기준처럼 고정된 수는 빼고). 제목과 설명문도 같은 방식으로 봅니다.
- 첫 화면과 `/found/`의 칸 줄을 읽어 주는 설명(aria-label)의 편수, AI 답 인용의 문장·AI 이름·측정 주, 통화 화면과 나란히 보기가 읽는 JSON.
- 이례적인 값의 확인 표시, 금지어와 이모지, 전화번호와 키 모양 문자열.

보지 못하는 것도 있습니다. 브랜드 페이지의 칸 밖 글은 그 브랜드의 다른 값과 서로 바뀌어도 잡지 못합니다. 막대 길이와 정렬용 값, 공유 그림 속 글자, `src/`의 스크립트가 브라우저에서 만드는 글은 보지 않습니다. `data/brands.json` 자체가 맞는지는 이 검사가 아니라 `scripts/build_data.py`와 원자료에 달려 있습니다.

`.github/workflows/ci.yml`은 main에 올리거나 PR을 열 때마다 테스트와 이 검사를 돌리도록 짜여 있습니다. 명단 붙여 넣기 테스트는 Playwright가 없으면 건너뜁니다.

2026-12-23 실행 결과입니다.

- 테스트 82개 통과
- 배포 조건 검사 41항목 통과, 실패 0. 숫자, 비율, 배수, 편수, 설명문, 인용문, JSON, 전화번호를 하나씩 일부러 바꾼 사본을 모두 잡아냄(시험 목록은 `tests/test_check_site.py`에도 있음)
- 조작 시험 86가지 통과, 콘솔 오류 0, 바깥으로 나간 요청 0
- 페이지 303개(브랜드 273, 업종 15, 질문 8, 그 밖 7)와 404 화면. sitemap 주소 301개

## 구조

- `scripts/build_data.py`: 이름 맞추기(정확히 같은 이름 + 손으로 적은 별칭 표), 비율·가운데값, AI 답에 나온 말 세기
- `scripts/build_site.py`: 사이트 만들기 시작점, sitemap, robots
- `scripts/site_core.py`, `site_pages.py`, `site_questions.py`, `site_og.py`: 공통 틀과 표기, 페이지, 점주·본사 질문 규칙과 연습 자료, 공유 그림
- `src/app.js`: 찾기, 이어 하기, 날짜 계산, 나란히 보기, 저장과 지우기
- `src/call.js`: 통화 화면과 결과 화면
- `src/paste.js`: 붙여 넣은 명단에서 상호와 번호 읽기
- `src/style.css`: 화면과 인쇄

## 한계

- AI가 권한 횟수는 품질이나 매출 순위가 아닙니다.
- 숫자를 2024년 한 해의 것으로 적은 근거는 사이트의 "자료와 방법"에 있습니다. 공정위 문서로 직접 확인한 것은 아닙니다.
- 계약할 수 있는 날은 토·일만 알아보고 공휴일은 계산하지 않습니다.
- 정보공개서 숫자는 본사가 등록한 값을 공정위가 모은 것으로, 기준 연도 뒤의 변화는 들어 있지 않습니다. 계약 전에는 정보공개서 원문을 확인해야 합니다.
- 명의 변경에는 가족 이전이나 법인 전환이 들어 있을 수 있고, 까닭은 자료에 없습니다.
- 점주 열 명의 답은 그 브랜드 전체를 대신하지 않습니다.
- 창업 비용 합계에는 점포 보증금과 권리금이 들어 있지 않습니다.
- 이름이 정확히 맞는 브랜드만 연결했습니다. 공정위 자료와 이름이 맞지 않은 브랜드는 사이트의 "자료와 방법"에 적었습니다.
- AI 답에 나온 말은 정해 둔 낱말이 있는지로 셉니다. 다른 표현으로 돌려 말한 것은 세지 못합니다.

## 만들 때 쓴 도구와 권리

Claude Code(코드 작성과 자료 확인). 남의 코드, 그림, 글꼴 파일은 저장소에 없습니다. 공유 그림의 글자는 Windows 기본 글꼴(맑은 고딕)로 그렸습니다. AI 답의 인용과 측정값은 GenRank.com, 정보공개서 숫자는 공정거래위원회 자료입니다.
