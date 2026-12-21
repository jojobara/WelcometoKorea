# Cloudflare 배포 안내 (무료)

페이지(`public/index.html`)와 실시간 도착 API 중계 함수(`functions/api/arrivals.js`)를
Cloudflare Pages 프로젝트 하나로 올려요. 주소는 `https://<프로젝트이름>.pages.dev` 형태로 고정돼요.

```
site/
├─ public/index.html          ← 페이지 (web/index.html 과 같은 파일)
├─ functions/api/arrivals.js  ← /api/arrivals?st=역이름  (인증키는 여기서만 사용)
├─ wrangler.toml              ← 프로젝트 이름 = welcometokorea
└─ .gitignore                 ← .dev.vars, .env 는 깃허브에 안 올라감
```

## 처음 한 번만

1. **Node.js LTS 설치**: https://nodejs.org 에서 받아 설치해요. PowerShell에서 `node -v` 가 버전을 보여주면 끝이에요.
2. **Cloudflare 가입**: https://dash.cloudflare.com/sign-up (무료 플랜)
3. PowerShell에서:

```powershell
cd C:\Vibecoding\WelcometoKorea\site
npx wrangler login
npx wrangler pages project create welcometokorea --production-branch main
npx wrangler pages secret put SEOUL_SUBWAY_KEY --project-name welcometokorea
npx wrangler pages deploy
```

- `wrangler login` 은 브라우저가 열리면 Cloudflare에서 허용을 눌러요.
- `secret put` 에서 값을 물어보면 `.env` 에 있는 키 값만(= 뒤의 글자) 붙여넣어요. 키는 Cloudflare에만 저장되고 페이지 소스에는 들어가지 않아요.
- `welcometokorea` 이름이 이미 쓰이고 있다고 나오면, 다른 이름으로 바꾸고 `wrangler.toml` 의 `name` 도 같은 이름으로 고쳐요.

배포가 끝나면 `https://welcometokorea.pages.dev` 같은 주소가 나와요.
QR 주소는 `https://welcometokorea.pages.dev/#qr-seongsu-2` 형식이에요.

## 페이지를 고친 뒤 다시 올릴 때

```powershell
cd C:\Vibecoding\WelcometoKorea\site
npx wrangler pages deploy
```

## 내 PC에서 미리 돌려보기 (선택)

```powershell
cd C:\Vibecoding\WelcometoKorea\site
copy ..\.env .dev.vars
npx wrangler pages dev public
```

브라우저에서 http://127.0.0.1:8788 을 열면 실시간 정보까지 나와요.
(claude.ai 아티팩트 화면에서는 실시간 상자가 자동으로 숨겨져요.)

## 호출 한도 메모

- 실시간 지하철 API는 하루 1,000건까지예요.
- 중계 함수가 역별 응답을 30초 동안 캐시하고, 페이지는 1분에 한 번만 다시 불러요.
- 한도 초과 같은 오류가 나면 5분간 다시 부르지 않고, 페이지에서는 실시간 상자만 사라져요.
- 사용자가 많아지면 열린데이터광장 **활용사례(갤러리)** 에 이 페이지를 등록하면 한도 제한이 풀려요.
- 출처 표시(공공누리 1유형)는 실시간 상자 아래에 들어가 있어요.
