# data/brands.json 필드 설명

`python scripts/build_data.py`가 만든다. 손으로 고치지 않는다. 숫자 예시는 2026-12-20 주까지의 자료로 만든 값이고, 새 주를 받으면 바뀐다.
화면 문장에 숫자를 손으로 적지 말고 이 파일에서 읽는다.

## 먼저 알아 둘 것

- **금액 단위는 천 원.** 78474 = 7,847만 4천 원. 0은 "0원"이 아니라 "기재 없음"이다(예외: 부담금 세부 항목의 0은 면제일 수도 있어 구분할 수 없다).
- **`ftc_year` 2025는 자료 이름의 연도이고, 가맹점 수는 2024년 말 기준으로 본다(`ftc_basis`).** 근거: AI 답(GPT-6 Luna, 2026-10-25 주)이 다른 자료를 인용해 "2024년 말 메가 3,325곳, 컴포즈 2,649곳, 본죽&비빔밥 1,150곳, 한솥 811곳"이라고 적었고 네 값이 우리 2025년 자료와 똑같다. 공정위 문서로 직접 확인한 것은 아니다. AI 답은 2026년 10~12월 것이므로 약 2년 차이가 난다. "지금 가맹점 0곳"이라고 쓰면 안 되고 "2025년 정보공개서 자료(2024년 말 기준)에 가맹점 0곳"이라고 쓴다.
- **편수는 답 한 편에 한 번만 센다.** 같은 답에 여러 번 나와도, 두 이름으로 나와도 1편이다.
- **"권한 편수"는 답에 이름이 나온 편수다.** GenRank가 답에서 뽑은 브랜드를 그대로 쓴다. 비교하려고 이름만 든 경우도 들어간다. 품질·매출 순위가 아니다.
- 비율은 0~1 사이 소수, 백분위(`pct`)는 0~100이다.
- "창업 질문" = `restaurant-brands-best-general-7`("창업하기 좋은 외식 프랜차이즈 추천해 줘"). 나머지 7개는 소비자 질문이다.

## 이름을 맞추는 규칙

1. GenRank 이름에서 괄호, 공백, 기호를 빼고 공정위 2025년 외식 브랜드명과 정확히 같으면 연결한다(`match: "exact"`).
2. 표기가 다르면 `ALIAS`에 적힌 것만 연결한다(`match: "alias"`). 근거는 코드 주석에 있다. 비슷한 이름을 자동으로 붙이지 않는다.
3. 공정위 행은 (브랜드명, 법인명)으로 구분한다. 같은 이름이 여러 법인에 있으면 가맹점이 가장 많은 법인을 쓴다. 가맹점이 있는 다른 법인은 `same_name_corps` 표시에 적는다(지금은 피자스쿨 1개: (주)피자스쿨 628곳을 쓰고 (주)씨에이치컴퍼니 324곳은 표시. 합산하지 않음).
4. 같은 공정위 브랜드에 GenRank 이름이 둘 이상 붙으면 한 브랜드로 합치고, 편수는 답 단위로 중복 없이 다시 센다. 대표 이름은 공정위 이름과 바로 맞는 것, 많이 나온 것, 괄호 없는 것, 긴 것 순으로 고른다. 나머지는 `aliases`에 남긴다. 예: BBQ + BBQ (제너시스BBQ), KFC + 케이에프시.
5. 공정위 자료에 없는 브랜드도 같은 방식으로 합친다(써브웨이 + 서브웨이 등, `SAME_UNMATCHED`).
6. 이전 연도(`history`)는 같은 법인의 행을 먼저 찾고, 법인이 바뀌었으면 그 이름이 하나뿐일 때만 잇는다.

이름이 같다는 것 말고 법인까지 확인하지 못한 브랜드도 있다. 화면에 `ftc_name`과 `corp`를 함께 보여 준다.

## 맨 위

| 필드 | 뜻 |
|---|---|
| `weeks` | 받은 측정 주(그 주 시작일) 목록 |
| `latest_week` | 가장 최근 주 |
| `ranking` | GenRank 외식 프랜차이즈 순위에서 받은 것 `{week, listed(받은 줄 수), total(전체 수)}` |
| `ftc_year` | 쓰는 공정위 자료의 연도 이름("2025") |
| `ftc_basis` | 그 자료의 기준 시점("2024년 말"). 위 설명 참고 |
| `models` | 9주 동안 나온 AI 이름 전체. 한 주에 다 답한 것이 아니다(`facts.ai_counts`) |
| `model_answers` | AI별 정상 답 편수 `{startup, all}`. `by_model`의 분모 |
| `questions[]` | `slug`, `text`, `answers`(정상 답 편수), `brands`(나온 브랜드 수, 미연결 포함), `top[]`(많이 나온 10개: `name`, `linked`=공정위 연결 여부, `answers`) |
| `category` | GenRank 카테고리 `key`, `name` |
| `ftc_eatout_brands` | 2025년 공정위 외식 등록 건수(브랜드명+법인명 기준) |
| `facts`, `sector`, `brands`, `unmatched` | 아래 |

## brands[] (공정위와 연결된 브랜드)

정렬: `startup` 많은 순, `mentions` 많은 순, 이름순.

| 필드 | 뜻 |
|---|---|
| `slug`, `name` | GenRank 엔티티 주소와 대표 이름. GenRank 표기라 오타일 수 있다(예: 최배달떡순티). 등록 이름은 `ftc_name` |
| `aliases[]` | 합친 다른 GenRank 이름 `{name, slug, mentions}`. 이름별 편수라 더하면 `mentions`보다 클 수 있다 |
| `match` | `exact` 또는 `alias` |
| `ftc_name`, `corp`, `sector` | 공정위 브랜드명, 법인명, 업종(중분류). `sector` 값 끝에 공백이 있는 업종이 있다("아이스크림/빙수 "). 표시할 때만 다듬는다 |
| `startup` | 창업 질문 답 가운데 이 브랜드가 나온 편수. 분모 `facts.startup_answers` |
| `mentions` | 8개 질문 전체에서 나온 편수 |
| `rank` | 이번 측정 주 AI 언급 순위(GenRank `/rankings`가 준 값). 100위까지만 받으므로 없으면 null. 합친 이름이 여럿이면 가장 앞선 것. 품질이나 판매 순위가 아니다 |
| `q` | 질문 slug별 편수 |
| `said[]` | AI 답에서 이 브랜드를 두고 한 말, 최대 4개 `{q, model, week, text, score}`. 이름이 든 문장 가운데 권한 까닭이 담긴 것을 `said_score` 규칙으로 고르고 창업 질문 답을 앞에 둔다. 굵은 글씨·출처 번호·표 칸 표시만 지운 원문. `score`는 고르는 데만 쓰고 화면에 내지 않는다. 비어 있을 수 있다 |
| `topics{}` | 장부의 질문마다 놓을 AI 문장. 질문 id(`own`, `sales`, `cost`, `supply`, `near`, `quit`, `refee`, `help`) → `{q, model, week, text}`. 이 브랜드의 이름이 든 문장 가운데 `TOPICS`의 낱말이 있는 것을 창업 질문 답, 점수, 최근 주 차례로 고르고 같은 문장은 한 번만 쓴다. 맞는 문장이 없으면 그 id가 없다 |
| `latest_models[]` | 최신 측정 주에 이 브랜드의 이름을 말한 AI |
| `first_week`, `last_week` | 처음·마지막으로 나온 주 |
| `by_model` | AI 이름별 `{startup, all}` 편수. 나오지 않은 AI는 빠져 있다 |
| `by_week[]` | 주별 `{week, startup, all}`. 모든 주가 들어 있다. 창업 질문의 주별 답 수가 8편에서 6편으로 줄었으므로 `facts.weeks[].answers`를 분모로 함께 쓴다 |
| `stores` | 가맹점 수(직영점 제외) |
| `new`, `end`, `cancel`, `chg` | 신규 개점, 계약 종료, 계약 해지, 명의 변경 건수 |
| `sales`, `sales_area` | 가맹점 평균매출(천 원/년), 면적당 평균매출(천 원). 0은 기재 없음 |
| `rates` | 가맹점 10곳 이상일 때만 `{new, out, chg}`. 신규/가맹점, (종료+해지)/가맹점, 명의 변경/가맹점. 분모는 연말 가맹점 수. 10곳 미만이면 null |
| `history[]` | 연도별 `{yr, stores, sales}`. null = 그 연도 자료에서 못 찾음. 0은 실제 0이거나 기재 없음 |
| `cost` | 가맹점사업자 부담금 `{join 가입비, edu 교육비, deposit 보증금, etc 기타, total 합계}`. 없으면 null. 점포 임차료·권리금이 다 들어간 총 창업비가 아니다 |
| `quotes[]` | 창업 질문 답에서 이 브랜드를 말한 줄, 최대 4개 `{model, week, text, money}`. 금액이 든 줄이 먼저다 |
| `quotes_total` | 인용할 줄이 있는 답의 수. `startup`보다 작을 수 있고 0일 수도 있다 |
| `sources[]` | 이 브랜드가 나온 **창업 질문** 답들이 인용한 도메인 상위 5개 `{domain, kind, answers}`. 답 전체의 출처이지 이 브랜드만의 출처가 아니다. "이 브랜드를 말한 답이 함께 인용한 곳"이라고 쓴다 |
| `sources_all[]` | 8개 질문 전체에서 같은 계산 |
| `cited_pages[]` | 글 제목에 이 브랜드 이름이 든 인용 글, 최대 5개 `{domain, title, url, kind, week, model}`. 브랜드와 출처의 연결은 이쪽이 더 확실하다 |
| `official_cited` | 이 브랜드가 나온 답 가운데 그 본사 사이트를 인용한 편수(8개 질문). 본사 사이트는 `OFFICIAL`에 적은 것만 알아보므로 실제보다 적을 수 있다 |
| `pct` | 업종 안 백분위 `{stores, sales, cost, chg, out}`. 같은 업종 가맹점 10곳 이상 브랜드 가운데 이 값보다 작은 비율(같은 값은 절반). 90 = 큰 쪽 10%. 가맹점 10곳 미만이거나 값이 없으면 null. 높다고 좋은 것이 아니다. 비교 대상 수는 `sector[업종].pool` |
| `change` | `stores_1y`, `stores_1y_rate`(2024→2025년 자료), `stores_2y`, `stores_2y_rate`(2023→2025), `sales_1y_rate`, `falling_2y`(두 해 연속 감소). 이전 값이 0이거나 없으면 null |
| `flags[]` | 확인 필요 표시 `{code, level, field, text}`. 값은 원본 그대로 두었다. `text`는 화면에 그대로 쓸 수 있다 |
| `needs_check` | `level`이 `check`인 표시가 하나라도 있으면 true |

### flags의 code

`check` = 값 자체가 이상해 보임. 그 숫자로 계산하거나 비교하지 말고 표시를 붙인다. `note` = 맞는 값일 수 있으나 해석에 주의.

| code | level | 조건 |
|---|---|---|
| `sales_jump` | check | 평균매출이 전년 자료의 5배 이상이거나 1/5 이하 |
| `sales_very_low` | check | 평균매출이 업종 중앙값의 20% 이하 |
| `cost_very_low` | check | 부담금 합계 1,000만 원 미만 |
| `cost_missing` | check | 부담금 합계 0 |
| `cost_etc_zero` | check | 합계는 1,000만 원 이상인데 기타 비용 0 |
| `flow_mismatch` | check | 신규·종료·해지로 되짚은 전년 가맹점 수가 전년 자료와 3곳 넘게, 5% 넘게 다름 |
| `sales_very_high` | note | 평균매출이 업종 중앙값의 10배 이상(뷔페 등 대형 매장일 수 있음) |
| `cost_very_high` | note | 부담금 합계가 업종 중앙값의 5배 이상 |
| `sales_missing`, `area_missing` | note | 가맹점 10곳 이상인데 평균매출/면적당 매출이 0 |
| `zero_first_listed` | note | 가맹점 0곳, 2025년 자료에 처음 나옴 |
| `zero_now_had_before` | note | 가맹점 0곳, 이전 자료에는 있었음 |
| `zero_all_years` | note | 가맹점 0곳, 이전 자료도 0 |
| `small_base` | note | 가맹점 1~9곳 |
| `chg_high`, `out_high` | note | 명의 변경 / 종료+해지가 가맹점의 30% 이상 |
| `history_zero`, `history_zero_2023` | note | 이전 연도의 0이 기재 없음으로 보임. 추이 그림에서 0으로 그리지 말고 비운다 |
| `same_name_corps` | note | 같은 이름을 다른 법인도 등록 |
| `corp_changed` | note | 이전 연도와 법인명이 다름(표기 차이 포함) |

## sector[업종]

| 필드 | 뜻 |
|---|---|
| `brands`, `brands10`, `zero` | 등록 수, 가맹점 10곳 이상 수, 가맹점 0곳 수 |
| `sales`, `cost` | 0을 뺀 평균매출·부담금 합계 중앙값(가맹점 수 제한 없음) |
| `chg`, `out` | 가맹점 10곳 이상 브랜드의 명의 변경·종료+해지 비율 중앙값 |
| `pool` | `pct`를 계산한 비교 대상 수 `{stores, sales, cost, chg, out}` |

## unmatched[] (공정위 2025년 외식 자료와 연결하지 못한 브랜드)

`name`, `slug`, `mentions`, `startup`, `aliases`는 위와 같다.

- `reason`: `not_in_2025`(이전 연도 외식 자료에는 있었음), `other_category`(2025년 자료에 외식이 아닌 업종으로 있음), `no_match`(이름으로 찾지 못함).
- `seen[]`: 다른 연도·업종에서 찾은 행 `{yr, ftc_name, corp, category, stores}`.
- `not_in_2025`는 폐업이라는 뜻이 아니다. 이름을 바꿨거나 등록이 늦었거나 취소됐을 수 있고 이 자료로는 구분할 수 없다. `no_match`에는 해외 브랜드, 직영 브랜드, 가게 한 곳, 브랜드가 아닌 말(COEX 등)이 섞여 있다.

## facts

### 전부터 있던 것

| 필드 | 뜻 |
|---|---|
| `startup_answers` | 창업 질문 정상 답 편수 |
| `startup_brands_named`, `startup_brands_matched` | 창업 질문 답에 나온 브랜드 수, 그중 공정위와 연결된 수 |
| `rec_zero_stores[]` | 연결된 추천 브랜드 중 가맹점 0곳 `{name, slug, startup}` |
| `rec_under10`, `rec_no_sales` | 가맹점 1~9곳 수, 평균매출 기재 없음 수 |
| `rec_chg_median`, `rec_out_median`, `rec10` | 가맹점 10곳 이상 추천 브랜드의 명의 변경·종료+해지 비율 중앙값, 브랜드 수 |
| `all_chg_median`, `all_out_median`, `all10` | 외식 전체에서 같은 계산 |
| `rec_cost_min`, `rec_cost_max` | 5편 이상 나온 브랜드 중 부담금이 가장 적은/많은 브랜드 이름 |
| `terms[]` | 창업 질문 답에 그 말이 나온 편수 `{label, count}` |
| `money_answers` | 금액이 나온 창업 질문 답 편수 |

**`rec_chg_median`과 `all_chg_median`을 나란히 놓고 "추천 브랜드가 명의 변경이 많다"고 쓰지 않는다.** 규모 차이로 생긴 착시다. 바로 아래 `size_matched`를 본다.

### 추가한 것

- `all_zero_stores`: 외식 전체 등록 중 가맹점 0곳 건수. `rec_zero_stores`를 말할 때 함께 둔다.
- `zero_store_answers`: 가맹점 0곳 브랜드가 하나라도 나온 창업 질문 답 편수.
- `size_matched`: 같은 규모대끼리 비교.
  - `bands[]`: `{min, max, rec, rest, rec_chg, rest_chg, rec_out, rest_out}`. `rec`=추천 브랜드 수, `rest`=추천에 나오지 않은 브랜드 수, 뒤 넷은 비율 중앙값. 1,000곳 이상은 `rest`가 2개뿐이라 비교하지 않는다.
  - `chg_rank_median`, `out_rank_median`: 추천 브랜드가 같은 규모대의 나머지 브랜드 가운데 놓이는 백분위의 중앙값. 50이면 차이 없음. `n`은 비교한 브랜드 수, `chg_above_half`·`out_above_half`는 50을 넘은 수.
- `source_links[]`: 특정 출처를 인용한 답과 아닌 답에서 브랜드가 나온 편수. `source`, `brand`, `slug`, `stores`, `cited`(인용한 답), `cited_named`(그중 브랜드가 나온 답), `not_cited`, `not_cited_named`, `by_model[]`(AI별 같은 값). 함께 나타난다는 뜻이고, 출처 때문에 권했다고 단정할 수 없다. "창업도" 글은 제목에 "창업도"가 있거나 주소가 changupdo이거나 kfnews.kr인 인용으로 잡았다.
- `sources`: 창업 질문 답의 출처. `answers`, `citations`(인용 건수), `domains`(도메인 수), `kinds[]`(`kind`, 그 성격을 하나라도 인용한 답 `answers`, 인용 건수 `citations`), `top[]`(도메인별 답 편수), `ftc_disclosure_answers`(정보공개서 열람 사이트 franchise.ftc.go.kr을 인용한 답), `ftc_url_in_text_answers`(출처가 아니라 답 본문에 그 주소를 적은 답), `ftc_any_answers`(ftc.go.kr 전체).
  - `kind`는 글 제목과 도메인을 보고 손으로 나눴다(`SOURCE_KIND`). 목록에 없는 새 도메인은 GenRank의 type을 따르고 나머지는 "기타"가 된다. 블로그에 본사 홍보 글이 섞여 있어도 "블로그·카페·영상"이다.
- `models`: AI별 차이. `brands`(나온 브랜드 수, 미연결 포함), `one_model_only`(한 AI에서만 나온 수), `one_answer_only`(한 편에만 나온 수), `in_half_of_answers`(절반 이상 답에 나온 이름), `same_week_overlap_mean`(같은 주 두 AI 답의 겹침 평균. 겹침 = 함께 나온 브랜드 ÷ 둘 중 하나라도 나온 브랜드), `same_week_pairs`, `same_week_zero_pairs`(하나도 안 겹친 쌍), `next_week_overlap_mean`·`next_week_pairs`(같은 AI의 다음 주 답과 겹침), `per_model[]`(`model`, `answers`, `brands`, `brands_per_answer`, `only_here`, `next_week_overlap`, `top[]`).
- `weeks[]`: 창업 질문의 주별 `{week, answers, brands, new_brands}`. `new_brands`는 그 전 주들에 없던 브랜드. 첫 주는 전부 새 브랜드다.
- `money_checks`: AI가 말한 금액과 정보공개서 금액 비교. 한 문장(표는 한 줄)에 연결된 브랜드가 하나이고, 금액 바로 앞이나 표 머리글에 비용·매출이라는 말이 있을 때만 뽑았다. 범위로 말한 금액은 뺐다.
  - `rows[]`: `{name, slug, kind(cost/sales), label(AI가 쓴 말), monthly, ai, ftc, ratio, model, week, text}`. 월매출은 12를 곱해 `ai`에 넣었다. `ratio` = ai ÷ ftc.
  - `cost`, `sales`, `cost_total_invest`("총 투자비용"이라고 부른 것), `cost_startup`("창업비용·부담금"이라고 부른 것): `{n, answers, brands, same(1% 이내), higher10(10% 넘게 큼), lower10, ratio_median}`.
  - `cost_two_values[]`: 답마다 비용이 10% 넘게 다르게 나온 브랜드 `{name, min, max, ftc}`.
  - 차이가 곧 AI의 잘못은 아니다. 다른 연도 자료나 다른 비용 범위를 옮겼을 수 있다.
- `shrinking`: 가맹점 감소. `rec_compared_1y`/`rec_down_1y`(가맹점 10곳 이상 추천 브랜드 중 전년보다 준 수), `rest_compared_1y`/`rest_down_1y`(나머지 브랜드), `rec_compared_2y`/`rec_falling_2y`(두 해 연속 감소), `list[]`(`name, slug, startup, stores[2023,2024,2025], rate_2y`). 전년 값이 이상한 브랜드(`flow_mismatch`, `history_zero`)는 뺐다. 규모를 맞춘 비교가 아니다.
- `rec_not_in_2025[]`: 창업 질문에 나왔으나 연결되지 않은 이름 `{name, slug, startup, reason, seen}`. 이름과 달리 `no_match`·`other_category`도 들어 있으니, "2025년 자료에서 빠진 브랜드"를 말할 때는 `reason == "not_in_2025"`만 쓴다.
- `odd_claims[]`: 답 원문이 자료와 어긋나거나 이상한 값을 옮긴 곳. `type`, `name`, `slug`, `model`, `week`, `text`, `stores`.
  - `suspect_sales_repeated`: `sales_jump` 표시가 붙은 평균매출(÷12)이 답에 그대로 나옴. `ftc_sales`, `ftc_sales_prev`(전년 자료). 답 본문의 추천 문장이 아니라 출처 설명에 나온 것도 있다.
  - `zero_store_called_solid`: 가맹점 0곳 브랜드를 든 문장에 "가맹점 수가 탄탄/많" 표현이 있음.
- `ai_counts`: AI 가짓수. `total`(9주 전체에 한 번이라도 답한 종류), `startup_total`(창업 질문만), `startup_latest`·`startup_latest_models`(최근 주에 창업 질문에 답한 종류), `min`·`max`(질문·주 한 칸에서 답한 종류 수의 최소·최대), `by_question[slug][]`(`week`, `asked` 물어본 수, `answered` 답한 수, `no_answer` 답이 비어 있던 AI), `active[]`(`model`, `first_week`, `last_week`). 화면에 "AI 9종에게 물었다"고만 쓰면 한 주에 9종이 답한 것으로 읽힌다. "9주 동안 9종, 한 주에 5~8종"처럼 `total`과 `min`·`max`를 함께 쓴다.
- `low_close_claims[]`: "낮은 폐점률", "폐점률 0.0%", "폐업률 1% 미만" 같은 말이 브랜드 이름과 한 문장(표는 한 줄)에 있는 창업 질문 답. `{name, slug, model, week, text, head}`. 브랜드 이름만 적은 제목 아래의 줄이면 그 제목을 `head`에 적고, 화면에도 제목을 함께 밝힌다. 이름과 한 문장이면 `head`는 빈 값. `build_data.py`의 `LOW_CLOSE`와 `low_close_said()` 규칙이고, 이 표현이 실제로 있는 브랜드에만 폐점·주인 바뀜 대비를 쓴다.
- `owner_advice`: 창업 질문 답 가운데 점주를 만나거나 물어보라고 한 답과, 가까운 가맹점 명단(현황 문서)을 받으라고 한 답. `answers`(분모), `ask`·`list`(답 편수), `ask_rows[]`·`list_rows[]`(`{model, week, text}`, 걸린 문장), `by_model[]`(AI별 `{model, answers, ask}`). 정해 둔 말로 찾은 것이라 돌려 말한 것은 세지 못한다. `grid[]`(`{model, weeks[]}`)는 AI마다 주별로 답 없음 `""`, 말하지 않음 `none`, 점주에게 물어보라 `ask`, 번호가 적힌 문서를 말함 `list`.
- `topics{}`: 창업 질문 답 가운데 `TOPICS`의 이야기를 한 답의 수(질문 id → 편수). 브랜드를 가리지 않고 센다.
- `latest_models[]`: 최신 측정 주에 답한 AI.
- `genrank_cited`: AI가 GenRank.com을 출처로 단 답(8개 질문 전체). 출처 주소의 도메인이 genrank.com인 것만 센다. `answers`(분모, 정상 답 전체), `cited`(그런 답의 편수), `by_model[]`(`{model, answers, cited}`), `by_week[]`(`{week, cited, of}`), `startup_weeks`(창업 질문에서 그런 답이 있던 주), `rows[]`(`{q, week, model, url, title}`). 출처로 달렸다는 뜻이고, 그 때문에 추천이 바뀌었다는 뜻은 아니다.
- `before_contract`: 창업 질문 답 가운데 계약 전 14일을 말한 답 `days14[]`와 가맹거래사를 말한 답 `adviser[]`. `{model, week, text}`. 정해 둔 말(`DAYS14`, `ADVISER`)로 찾는다.
- `turnover`: 창업 질문에 나오고 공정위와 연결된 브랜드의 합계. `brands`, `stores`, `new`, `end`, `cancel`, `chg`, `top_chg[]`(명의 변경이 많은 다섯 곳 `{name, slug, chg}`). 큰 브랜드의 몫이 크므로 "AI 답에 나온 곳이 더 많이 바뀐다"는 근거로 쓰지 않는다(`size_matched`).
- `flags`: 표시 요약. `brands`, `needs_check`, `any`, `startup_needs_check`, `codes`(code별 브랜드 수).
