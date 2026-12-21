"""WelcometoKorea: 역 구조 x 외국인 이용량 분석 + 방향별 다음역 테이블 생성"""
import pandas as pd, re, json, sys, os
RAW = sys.argv[1]; OUT = sys.argv[2]

def norm(n):
    n = re.sub(r'\(.*?\)', '', str(n)).strip()
    if n.endswith('역') and len(n) > 2: n = n[:-1]
    return n

# ---------- 1. 구조 ----------
d = pd.read_csv(f'{RAW}/depth.csv', encoding='cp949')
d = d.rename(columns={'역명': '역', '형식': '형식'})[['호선', '역', '층수', '형식', '정거장깊이', '비고']]
d['호선'] = d['호선'].astype(str) + '호선'
d9 = pd.read_csv(f'{RAW}/depth9.csv', encoding='cp949')
d9 = d9.rename(columns={'정거장명': '역', '정거장층수': '층수', '승강장기준 정거장 깊이(m)': '정거장깊이'})[['호선', '역', '층수', '형식', '정거장깊이', '비고']]
d9['호선'] = '9호선(2·3단계)'
st = pd.concat([d, d9], ignore_index=True)
st['역'] = st['역'].map(norm)
alias = {'을지4가': '을지로4가', '을지3가': '을지로3가', '미아삼거리': '미아사거리', '애오게': '애오개',
         '동대문운동장': '동대문역사문화공원', '둔촌': '둔촌동', 'DMC': '디지털미디어시티', '구로디지털': '구로디지털단지',
         '뚝섬유원지': '자양', '숭실대': '숭실대입구', '광명': '광명사거리'}
st['역'] = st['역'].replace(alias)
st.loc[(st['호선'] == '7호선') & (st['역'] == '신대방'), '역'] = '신대방삼거리'

# 한 방향만 서는 역 / 종착역 (방향 고민 없음)
one_way = {('2호선', '신설동'), ('2호선', '까치산'), ('3호선', '오금'), ('5호선', '방화'), ('5호선', '하남검단산'),
           ('5호선', '마천'), ('6호선', '신내'), ('7호선', '장암'), ('8호선', '모란'),
           ('6호선', '역촌'), ('6호선', '불광'), ('6호선', '독바위'), ('6호선', '연신내'), ('6호선', '구산')}
# 같은 승강장에서 행선지가 갈리는 노선(다음역만으론 부족)
branch_lines = {'1호선': '1호선은 청량리·서울역 밖에서 인천/신창/광운대/소요산 등으로 갈라짐 → 행선지 확인 필수',
                '2호선': '순환선(내선/외선) + 성수·신도림 지선 → "내선/외선" 표기 혼동 많음',
                '5호선': '강동역 이후 하남검단산행 / 마천행으로 갈라짐'}

def classify(r):
    if (r['호선'], r['역']) in one_way: return 'C 방향선택 없음(종착/단방향)'
    f = str(r['형식'])
    if f.startswith('상대식'): return 'A 승강장 내려가기 전 선택(상대식)'
    if '복합' in f: return 'A- 복합 구조(현장확인)'
    if f.startswith('섬식'): return 'B 승강장에서 선택(섬식)'
    return 'C 방향선택 없음(단선)'
st['고민유형'] = st.apply(classify, axis=1)
st['분기노선주의'] = st['호선'].map(branch_lines).fillna('')
st.loc[(st['호선'] == '5호선') & (st['역'] == '강동'), '분기노선주의'] = '분기역: 하남검단산행/마천행 승강장 구분'

# ---------- 2. 외국인 이용량 ----------
import zipfile
z = zipfile.ZipFile(f'{RAW}/fgn_synth.zip')
s = pd.concat([pd.read_csv(z.open(i), encoding='utf-8-sig') for i in z.infolist()])
s['승차역n'] = s['승차역'].map(norm); s['하차역n'] = s['하차역'].map(norm)
lm = lambda x: '9호선(2·3단계)' if x.startswith('9호선2') else x
s['승차호선'] = s['승차호선'].map(lm); s['하차호선'] = s['하차호선'].map(lm)
board = s.groupby(['승차호선', '승차역n']).size().rename('외국인승차_2026여름')
board.index.names = ['호선', '역']
alight = s.groupby(['하차호선', '하차역n']).size().rename('외국인하차_2026여름')
alight.index.names = ['호선', '역']
lang = s.groupby(['승차호선', '승차역n', '언어구분']).size().unstack(fill_value=0)
lang.index.names = ['호선', '역']; lang = lang.add_prefix('승차_')
st = st.join(board, on=['호선', '역']).join(alight, on=['호선', '역']).join(lang, on=['호선', '역'])

# 실데이터 교차검증: 2025 상반기 외국어 1회용카드 (역 단위, 호선 구분은 숫자)
r = pd.read_csv(f'{RAW}/fgn_single_trip.csv', encoding='cp949') if os.path.exists(f'{RAW}/fgn_single_trip.csv') else None
if r is not None:
  hrs = [c for c in r.columns if c.endswith('시')]
  r['n'] = r[hrs].sum(axis=1); r['역'] = r['역명'].map(norm); r['호선'] = r['호선'].astype(str) + '호선'
  real = r[r['승하차구분'] == '승차'].groupby(['호선', '역']).n.sum().rename('외국인1회권승차_2025상반기')
  st = st.join(real, on=['호선', '역'])
else:
  st['외국인1회권승차_2025상반기'] = 0
num = [c for c in st.columns if c.startswith(('외국인', '승차_'))]
st[num] = st[num].fillna(0).astype(int)

w = {'A': 1.0, 'A-': 0.8, 'B': 0.35, 'C': 0.0}
st['우선순위점수'] = (st['외국인승차_2026여름'] * st['고민유형'].str.split().str[0].map(w)).round(0).astype(int)
st = st.sort_values('우선순위점수', ascending=False).reset_index(drop=True)
st.insert(0, '순위', st.index + 1)
st.to_csv(f'{OUT}/station_analysis.csv', index=False, encoding='utf-8-sig')

# 역 단위(환승역 합산) 외국인 순위
tot = (s.groupby('승차역n').size().rename('승차') .to_frame()
       .join(s.groupby('하차역n').size().rename('하차'), how='outer').fillna(0))
tot['합계'] = tot.sum(axis=1); tot = tot.sort_values('합계', ascending=False).astype(int)
tot.index.name = '역'; tot.to_csv(f'{OUT}/foreigner_station_rank.csv', encoding='utf-8-sig')

# ---------- 3. 방향별 다음역 ----------
dist = pd.read_csv(f'{RAW}/dist.csv', encoding='cp949')
dist['역'] = dist['역명'].map(norm)
seq = {l: list(g['역']) for l, g in dist.groupby('호선')}
rows = []
def add(line, a, b, toward, label):
    rows.append({'호선': line, '현재역': a, '방향': label, '종착(방면)': toward, '다음역': b})
def linear(line, stations, up_term, dn_term, up_label, dn_label, before=None, after=None):
    for i, a in enumerate(stations):
        nxt = stations[i + 1] if i + 1 < len(stations) else after
        prv = stations[i - 1] if i > 0 else before
        if nxt: add(line, a, nxt, dn_term, dn_label)
        if prv: add(line, a, prv, up_term, up_label)
L = seq
linear('1호선', L[1], '광운대·소요산 방면', '인천·신창 방면', '상행', '하행', before=None, after=None)
# 1호선: 서울역 남쪽 = 남영, 청량리 북쪽 = 회기 (코레일 구간)
add('1호선', '서울', '남영', '인천·신창 방면', '하행(남쪽)'); add('1호선', '청량리', '회기', '광운대·소요산 방면', '상행(북쪽)')
rows[:] = [r_ for r_ in rows if not (r_['호선'] == '1호선' and r_['다음역'] in ('시청',) and r_['현재역'] == '종각' and False)]
# 1호선 방향 라벨 정리: dist는 서울역→청량리 순 → '하행' 라벨 반대로 보정
for r_ in rows:
    if r_['호선'] == '1호선' and r_['방향'] == '하행': r_['방향'], r_['종착(방면)'] = '상행(청량리 쪽)', '광운대·소요산 방면'
    elif r_['호선'] == '1호선' and r_['방향'] == '상행': r_['방향'], r_['종착(방면)'] = '하행(서울역 쪽)', '인천·신창 방면'
# 2호선 본선 순환 (시청=201 → 을지로입구 방향이 내선순환)
loop = L[2][:L[2].index('시청', 1)]
for i, a in enumerate(loop):
    add('2호선', a, loop[(i + 1) % len(loop)], '내선순환(시계방향)', '내선순환')
    add('2호선', a, loop[i - 1], '외선순환(반시계방향)', '외선순환')
seong = ['성수'] + L[2][L[2].index('용답'):L[2].index('신설동') + 1]
linear('2호선', seong, '성수 방면', '신설동 방면', '성수지선 상행', '성수지선 하행')
sinj = ['신도림'] + L[2][L[2].index('도림천'):L[2].index('까치산') + 1]
linear('2호선', sinj, '신도림 방면', '까치산 방면', '신정지선 상행', '신정지선 하행')
linear('3호선', L[3], '대화 방면', '오금 방면', '상행', '하행', before='삼송')
linear('4호선', L[4], '진접 방면', '오이도 방면', '상행', '하행', before='별내별가람', after='선바위')
five = L[5]; k = five.index('강동')
main5 = five[:k + 1]; hanam = five[k + 1:five.index('하남검단산') + 1]; macheon = five[five.index('둔촌동'):]
linear('5호선', main5, '방화 방면', '하남검단산·마천 방면', '상행', '하행', after=None)
add('5호선', '강동', hanam[0], '하남검단산 방면', '하행(하남)'); add('5호선', '강동', macheon[0], '마천 방면', '하행(마천)')
linear('5호선', ['강동'] + hanam, '방화 방면', '하남검단산 방면', '상행', '하행(하남)')
linear('5호선', ['강동'] + macheon, '방화 방면', '마천 방면', '상행', '하행(마천)')
rows[:] = [r_ for r_ in rows if not (r_['호선'] == '5호선' and r_['현재역'] == '강동' and r_['방향'] in ('하행(하남)', '하행(마천)') and r_['다음역'] == '강동')]
six = L[6]; lp = six[:six.index('응암', 1) + 1]; main6 = six[six.index('응암', 1):]
for i in range(len(lp) - 1): add('6호선', lp[i], lp[i + 1], '응암순환 → 신내 방면', '응암순환')
linear('6호선', main6, '응암 방면(응암순환)', '신내 방면', '상행', '하행')
linear('7호선', L[7], '장암 방면', '석남 방면', '상행', '하행', after='까치울')
linear('8호선', L[8], '별내 방면', '모란 방면', '상행', '하행', before='장자호수공원')
nx = pd.DataFrame(rows).drop_duplicates()
# 중복 '강동 하행' 일반 라벨 제거(분기 라벨로 대체)
nx = nx[~((nx['호선'] == '5호선') & (nx['현재역'] == '강동') & (nx['방향'] == '하행'))]
nx.to_csv(f'{OUT}/next_station_by_direction.csv', index=False, encoding='utf-8-sig')
js = {}
for r_ in nx.to_dict('records'):
    js.setdefault(r_['호선'], {}).setdefault(r_['현재역'], []).append({k_: r_[k_] for k_ in ('방향', '종착(방면)', '다음역')})
json.dump(js, open(f'{OUT}/next_station_by_direction.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('stations', len(st), 'next rows', len(nx))
