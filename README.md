# WelcometoKorea — Which platform?

서울 지하철에서 **어느 방향 승강장으로 가야 하는지** 외국인 관광객에게 알려주는 웹페이지예요.
Helps foreign visitors in Seoul pick the right subway platform direction.

**Live:** https://welcometokorea.pages.dev

갈림길 기둥에 붙인 QR(`https://welcometokorea.pages.dev/#qr-seongsu-2`)로 들어오면 현재 역이 자동으로 정해지고,
목적지만 고르면 아래 순서로 안내해요.

1. **노선도 그림** — 개찰구·계단 근처 기둥에 붙은 방향별 노선도 중 어느 쪽으로 갈지
2. **스크린도어 위 역명판 그림** — 승강장에서 어느 쪽 열차를 탈지 (화살표 방향 계산 포함)
3. **도착 안내방송** — 내릴 역에서 실제로 나오는 영어 방송 문장과 내리는 문 방향, 환승 노선

## 기능

- 언어: English · 日本語(한자 + 가타카나 읽기) · 简体中文 · 繁體中文(台灣) · 한국어
- 노선: 1~9호선(코레일 구간 포함), 공항철도, 경의중앙선, 신분당선, 수인분당선, 경춘선, 우이신설선, 신림선, 서해선, 경강선, GTX-A (554개 역)
- 실시간 도착: 다음 열차 시간, 행선지 판별(1호선·5호선·경의중앙선·경춘선 분기, 중간 종착, 2호선 순환), 9호선 급행·공항철도 직통 경고, 막차 표시
- 내 위치로 역 찾기 (QR 없이 들어온 경우)
- 다크 모드

## 폴더 구조

```
web/template.html          페이지 원본 (데이터 자리 /*DATA*/null)
web/index.html             template + web_data.json 을 합친 완성본
site/                      Cloudflare Pages 배포 폴더
  public/index.html        = web/index.html
  functions/api/arrivals.js 실시간 도착 API 중계 (인증키는 Cloudflare 환경변수에만 보관, 30초 캐시)
  DEPLOY.md                배포 방법
scripts/
  analyze.py               승강장 구조·외국인 이용 분석 → data/processed/*.csv
  build_web_data.py        역 이름·노선·좌표 데이터 생성 → data/processed/web_data.json
  kana.py                  한글 역명 → 일본어 가타카나 읽기 변환
data/processed/            분석 결과와 페이지용 데이터
```

## 다시 만들기

```bash
pip install pandas openpyxl opencc-python-reimplemented korean-romanizer
python scripts/analyze.py data/raw data/processed
python scripts/build_web_data.py data/raw data/processed data/processed/web_data.json
# web/template.html 의 /*DATA*/null 을 web_data.json 내용으로 바꿔 web/index.html, site/public/index.html 로 저장
```

`data/raw/`(원본 공공데이터)는 용량 때문에 저장소에 넣지 않았어요. 아래 출처에서 받아 넣으면 돼요.

## 배포

`site/DEPLOY.md` 참고. 요약:

```bash
cd site
npx wrangler pages secret put SEOUL_SUBWAY_KEY --project-name welcometokorea   # 처음 한 번
npx wrangler pages deploy
```

## 데이터 출처

- 서울 열린데이터광장 — 서울교통공사 역사심도정보(승강장 형식), 역간거리, 역 좌표, 역명 다국어 표기, 외국인 승하차 데이터, 실시간 지하철 도착정보 API, 실시간도착 역정보
- 공공데이터포털 / 국가철도공단 — 전국도시철도역사정보 표준데이터(영문·한자 역명, 좌표), 코레일 승강장 정보
- 9호선 급행 정차역, 차내 영어 안내방송 문안 — 공개 자료 조사 (실제와 다르면 이슈로 알려주세요)

공공데이터는 각 제공기관의 이용조건을 따릅니다.

## 알려진 한계

- 승강장 형식(섬식/상대식) 공개 데이터는 서울교통공사 1~8호선과 9호선 2·3단계에만 있어요. 그 외 노선 역은 역명판 화살표 방향을 "← / →"로 표시하고 역 이름으로 확인하도록 안내해요.
- 신규 노선 역의 일본어 읽기는 자동 변환이에요(기존 공식 표기와 약 92% 일치).
- GTX-A는 2026년 12월 기준 운정중앙~서울역, 수서~동탄 두 구간으로 따로 넣었어요(서울역~수서 연결은 2027년 예정).
- 운정중앙·킨텍스역은 공식 좌표가 없어 "내 위치로 찾기" 후보에서 빠져요.
- 출구별 "역의 어느 쪽 끝" 안내는 아직 성수역만 있어요.
- 중국어 번역은 검수 중이에요.

## License

Code: MIT © jojobara. Data: see sources above.
