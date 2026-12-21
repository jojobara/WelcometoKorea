"""역 복잡도 점수와 상세 안내 우선순위.
복잡도 = (노선 수 + 층수·깊이 + 최장 환승거리) 세 항목을 0~1로 맞춰 평균 → 0~100점
우선순위 = √(복잡도 백분위 × 외국인 이용 백분위) × 100  → 둘 다 높아야 위로 올라옴
실행: python scripts/complexity.py <WelcometoKorea 폴더>
"""
import sys, re, math, json
import pandas as pd
ROOT = sys.argv[1] if len(sys.argv) > 1 else '..'
SG = ROOT + '/station-guide'
st = json.load(open(f'{ROOT}/data/processed/web_data.json', encoding='utf-8'))['st']
def norm(n):
    n = re.sub(r'\(.*?\)', '', str(n)).strip()
    return n[:-1] if n.endswith('역') and len(n) > 2 else n

# 1) 층수·깊이 (서울교통공사 1~8호선 + 9호선 2·3단계)
def floors(s):
    s = str(s).upper(); m = re.search(r'(\d+)', s)
    return int(m.group(1)) if m else None
fl, dp = {}, {}
d = pd.read_csv(f'{ROOT}/data/raw/depth.csv', encoding='cp949')
for r in d.itertuples():
    k = norm(r.역명); f = floors(r.층수)
    if f: fl[k] = max(fl.get(k, 0), f)
    if pd.notna(r.정거장깊이): dp[k] = max(dp.get(k, 0), abs(float(r.정거장깊이)))
d9 = pd.read_csv(f'{ROOT}/data/raw/depth9.csv', encoding='cp949')
for r in d9.itertuples():
    k = norm(r.정거장명); f = floors(r.정거장층수)
    if f: fl[k] = max(fl.get(k, 0), f)
    dp[k] = max(dp.get(k, 0), abs(float(r[9])))

# 2) 환승거리 (서울교통공사 환승역, m)
t = pd.read_csv(f'{SG}/raw/transfer_20250331.csv', encoding='cp949')
tr = {}
for r in t.itertuples():
    k = norm(r.환승역명); tr.setdefault(k, []).append((int(r.환승거리), f'{r.호선}호선→{r.환승노선}'))

# 3) 외국인 이용 (2026년 여름 합성데이터, 승차+하차)
fg = pd.read_csv(f'{ROOT}/data/processed/foreigner_station_rank.csv', encoding='utf-8-sig')
fx = {norm(r.역): int(r.합계) for r in fg.itertuples()}

MAXF, MAXD = max(fl.values()), max(dp.values())
MAXT = max(x for v in tr.values() for x, _ in v)
MAXFX = max(fx.values())
rows = []
for k, s in st.items():
    nl = len(s['l'])
    if nl == 0: continue
    L = min(nl - 1, 3) / 3
    F = ((fl[k] - 1) / (MAXF - 1) * 0.5 + dp[k] / MAXD * 0.5) if k in fl and k in dp else None
    tv = sorted(tr.get(k, []), reverse=True)
    T = tv[0][0] / MAXT if tv else 0.0
    parts = [L, T] + ([F] if F is not None else [])
    cx = round(sum(parts) / len(parts) * 100, 1)
    f = fx.get(k, 0)
    rows.append({'역': s['ko'] if k != '서울' else '서울역', '노선': '·'.join(s['l']), '노선수': nl,
                 '최대층(지하)': fl.get(k, ''), '최대깊이m': round(dp[k], 1) if k in dp else '',
                 '최장환승m': tv[0][0] if tv else '', '최장환승경로': tv[0][1] if tv else '',
                 '층수데이터': 'Y' if F is not None else 'N', '복잡도': cx, '외국인승하차': f,
                 '우선순위점수': 0})
df = pd.DataFrame(rows)
df = df[df['외국인승하차'] > 0].copy()                      # 외국인 이용 데이터가 있는 역만 (서울교통공사 관할)
cp = df['복잡도'].rank(pct=True); fp = df['외국인승하차'].rank(pct=True)
df['우선순위점수'] = (cp * fp).pow(0.5).mul(100).round(1)
df = df.sort_values(['우선순위점수', '복잡도'], ascending=False)
df.insert(0, '순위', range(1, len(df) + 1))
df.to_csv(f'{SG}/out/station_complexity.csv', index=False, encoding='utf-8-sig')
df.head(30).to_csv(f'{SG}/out/priority_top30.csv', index=False, encoding='utf-8-sig')
print(df.head(30).to_string(index=False))
