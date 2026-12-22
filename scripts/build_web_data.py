"""웹페이지용 압축 데이터: 역 다국어명/읽기 + 노선 간선"""
import pandas as pd, re, json, sys
from korean_romanizer.romanizer import Romanizer
import opencc, unicodedata
T2JP = opencc.OpenCC('t2jp')
S2TW = opencc.OpenCC('s2tw')  # 번체(대만) 역명: 공식 간체 역명을 변환
RAW, PROC, OUT = sys.argv[1:4]
def norm(n):
    n = re.sub(r'\(.*?\)', '', str(n)).strip()
    return n[:-1] if n.endswith('역') and len(n) > 2 else n
c = pd.read_csv(f'{RAW}/names.csv', encoding='cp949').iloc[:, :7]
c.columns = ['n', 'line', 'ko', 'hanja', 'en', 'zh', 'ja']
x = pd.read_excel(f'{RAW}/names.xlsx'); x.columns = ['n', 'line', 'ko', 'hanja', 'en', 'zh', 'ja']
zh = {(r.line, norm(r.ko)): r.zh for r in x.itertuples() if isinstance(r.zh, str)}
zh_any = {norm(r.ko): r.zh for r in x.itertuples() if isinstance(r.zh, str)}
ja = {(r.line, norm(r.ko)): r.ja for r in x.itertuples() if isinstance(r.ja, str)}
ja_any = {norm(r.ko): r.ja for r in x.itertuples() if isinstance(r.ja, str)}
hj = {(r.line, norm(r.ko)): r.hanja for r in x.itertuples() if isinstance(r.hanja, str)}
hj_any = {norm(r.ko): r.hanja for r in x.itertuples() if isinstance(r.hanja, str)}
TRANS = re.compile(r'Station|Hall|Univ|Park|Market|Terminal|Center|Centre|Complex|Office|Stadium|Hospital|Airport|Gate|Square|Museum|Plaza|Building|Police|Bus|Palace|Bridge|Theater|Library', re.I)
def rr(ko):
    s = Romanizer(ko).romanize(); return s[:1].upper() + s[1:]
st = {}
for r in c.itertuples():
    k = norm(r.ko)
    if k in st: continue
    en = re.sub(r'\s*\(.*?\)', '', str(r.en)).strip()
    z = zh.get((r.line, k)) or zh_any.get(k)
    if not z or '?' in str(r.zh) and not z: z = en
    zz = z if z else (r.zh if isinstance(r.zh, str) and '?' not in r.zh else en)
    read = rr(k) if (TRANS.search(en) or not en) else en
    jx = ja.get((r.line, k)) or ja_any.get(k)
    j = jx if jx else str(r.ja)
    # CP949 CSV는 '・' 등을 '?'로 깨뜨림 → 2021 xlsx 우선, 남은 '?'는 '・'로 복원
    j = re.sub(r'\?+$', '', j.split('(')[0]).strip().replace('?', '・')
    en = en.replace('?', '').strip(); read = read.replace('?', '').strip()
    # 일본어 표기명: 한자 역명(전부 한자일 때) → 일본 신자체, 아니면 가타카나. '서울역' → 'ソウル駅'
    h = unicodedata.normalize('NFKC', str(hj.get((r.line, k)) or hj_any.get(k) or r.hanja or '')).split('(')[0].replace(' ', '').strip()  # 한국 호환한자(U+F9xx) → 표준 한자
    if norm(r.ko) != str(r.ko).split('(')[0].strip() and j.endswith('ヨク'): jn = j[:-2] + '駅'
    elif h and h != '-' and re.fullmatch(r'[\u4e00-\u9fff0-9]+', h): jn = T2JP.convert(h)
    else: jn = j
    st[k] = {'ko': k, 'en': en, 'ja': j, 'jn': jn, 'zh': zz, 'rd': read}
nx = pd.read_csv(f'{PROC}/next_station_by_direction.csv')
edges = {}
for r in nx.itertuples():
    edges.setdefault(r.호선, []).append([r.현재역, r.다음역, r.방향, r._4])
    for s in (r.현재역, r.다음역):
        if s not in st: st[s] = {'ko': s, 'en': rr(s), 'ja': '', 'zh': rr(s), 'rd': rr(s), 'ext': 1}
# ---- 신규 노선: 9호선 · 공항철도 · 경의중앙선 ----
# 역 순서: 서울시 실시간도착 역정보(raw/rt_stations.xlsx, STATN_ID 순)
# 다국어: 국가철도공단 전국도시철도역사정보 표준데이터(raw/std_stations.xlsx, 영문·한자 역명) + 가타카나 자동 변환(scripts/kana.py)
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from kana import kana
T2S = opencc.OpenCC('t2s')
KEYMAP = {('경의중앙선', '양평'): '양평(경의중앙)', ('경의중앙선', '신촌(경의중앙선)'): '신촌(경의중앙)', ('4호선', '불암산'): '당고개', ('4호선', '총신대입구(이수)'): '총신대입구'}   # 같은 이름의 다른 역
rt = pd.read_excel(f'{RAW}/rt_stations.xlsx')
def code(sid):  # 정렬용: 6504 2 → 6504.2 같은 분기 번호 처리
    s = sid % 100000
    return s / 10 if s > 10000 and sid // 1000000 == 1065 else s
seq = {}
for r in rt.itertuples():
    if r.호선이름 in ('9호선', '공항철도', '경의중앙선', '신분당선', '수인분당선', '경춘선', '우이신설선', '신림선', '서해선', '경강선', 'GTX-A'): seq.setdefault(r.호선이름, []).append((r.STATN_ID, r.STATN_NM) if r.호선이름 not in ('9호선', '공항철도', '경의중앙선') else (code(r.STATN_ID), r.STATN_NM))
for l in seq: seq[l] = [n for _, n in sorted(seq[l])]
def K(l, n): return KEYMAP.get((l, n), norm(n))
new_edges = {}
def chain(l, names, fwd, back):
    for a, b in zip(names, names[1:]):
        new_edges.setdefault(l, []).append([K(l, a), K(l, b), fwd[0], fwd[1]])
        new_edges.setdefault(l, []).append([K(l, b), K(l, a), back[0], back[1]])
chain('9호선', seq['9호선'], ('하행', '중앙보훈병원 방면'), ('상행', '개화 방면'))
chain('공항철도', seq['공항철도'], ('하행', '인천공항2터미널 방면'), ('상행', '서울역 방면'))
g = seq['경의중앙선']; gi = {n: i for i, n in enumerate(g)}
west = g[g.index('공덕'):g.index('문산') + 1]                    # 공덕 … 문산 (운천·임진강 제외)
east = g[g.index('용산'):g.index('지평') + 1]                    # 용산 … 지평
main = list(reversed(west))[::1]                                   # 문산 … 공덕
main = main + ['효창공원앞'] + east                                # … 공덕 → 효창공원앞 → 용산 … 지평
chain('경의중앙선', main, ('하행(용문)', '용문 방면'), ('상행(문산)', '문산 방면'))
chain('경의중앙선', ['가좌', '신촌(경의중앙선)', '서울'], ('하행(서울역)', '서울역 방면'), ('상행(문산)', '문산 방면'))
# ---- 2차 추가 노선 (실시간 역정보 STATN_ID 순서 그대로, 분기·미연결 구간만 따로) ----
def ends(l, names): return (('하행', f'{names[-1]} 방면'), ('상행', f'{names[0]} 방면'))
for l in ('신분당선', '수인분당선', '우이신설선', '신림선', '서해선', '경강선'):
    chain(l, seq[l], *ends(l, seq[l]))
kc = [n for n in seq['경춘선'] if n != '광운대']                     # 청량리-회기-중랑-상봉-…-춘천
chain('경춘선', kc, ('하행', '춘천 방면'), ('상행', '청량리 방면'))
chain('경춘선', ['광운대', '상봉'], ('하행', '춘천 방면'), ('상행(광운대)', '광운대 방면'))   # 광운대 지선
gx = seq['GTX-A']                                                   # 2026.12 기준 서울역~수서 미연결(2027년 5~6월 연결 예정)
north, south = gx[:gx.index('서울') + 1], gx[gx.index('수서'):]
chain('GTX-A', north, ('하행', '서울역 방면'), ('상행', '운정중앙 방면'))
chain('GTX-A', south, ('하행', '동탄 방면'), ('상행', '수서 방면'))
for l, es in new_edges.items(): edges[l] = es
# ---- 1·3·4호선 코레일 구간 연장 (실시간 역정보 코드 순서) ----
def rtline(sid):
    r = rt[rt.SUBWAY_ID == sid]
    return {int(s % 1000000): n for s, n in zip(r.STATN_ID, r.STATN_NM)}
c1, c3, c4 = rtline(1001), rtline(1003), rtline(1004)
R = lambda c, a, b: [c[i] for i in range(a, b + 1) if i in c]
ext_edges = {'1호선': [], '3호선': [], '4호선': []}
def chain2(l, names, fwd, back):
    for a, b in zip(names, names[1:]):
        ext_edges[l] += [[K(l, a), K(l, b), *fwd], [K(l, b), K(l, a), *back]]
N1, S1 = ('상행(청량리 쪽)', '광운대·소요산 방면'), ('하행(서울역 쪽)', '인천·신창 방면')
UP1 = ('상행(청량리 쪽)', '서울역·청량리 방면')
chain2('1호선', ['청량리'] + R(c1, 100, 123)[::-1] + [c1[1001], c1[1002], c1[1003]], N1, S1)          # 청량리→회기→…→소요산→청산→전곡→연천
chain2('1호선', ['서울'] + R(c1, 134, 141), S1, N1)                                                     # 서울→남영→…→구로
chain2('1호선', ['구로'] + R(c1, 142, 161), ('하행(인천)', '인천 방면'), UP1)                            # 경인선
chain2('1호선', ['구로'] + R(c1, 80142, 80176), ('하행(신창)', '천안·신창 방면'), UP1)                    # 경부선·장항선
chain2('1호선', ['금천구청', c1[75410]], ('하행(광명)', '광명 방면'), UP1)                                # 광명 셔틀
chain2('1호선', ['병점', c1[801571]], ('하행(서동탄)', '서동탄 방면'), UP1)                              # 서동탄 지선
chain2('3호선', ['지축'] + R(c3, 309, 318)[::-1], ('상행', '대화 방면'), ('하행', '오금 방면'))           # 지축→삼송→…→대화
chain2('4호선', ['남태령'] + R(c4, 435, 456), ('하행', '오이도 방면'), ('상행', '진접 방면'))            # 남태령→선바위→…→오이도
for l, es in ext_edges.items():
    have = {(a, b) for a, b, *_ in es}
    edges[l] = [e for e in edges[l] if (e[0], e[1]) not in have] + es
for l, names in (('1호선', [n for _, n in sorted(c1.items())]), ('3호선', list(c3.values())), ('4호선', list(c4.values()))):
    seq[l] = names
std = pd.read_excel(f'{RAW}/std_stations.xlsx')
SL = {'1호선': ('경부선', '경인선', '경원선', '장항선'), '3호선': ('일산선',), '4호선': ('안산과천선', '과천선', '안산선'), '9호선': ('9호선',), '공항철도': ('인천국제공항선',), '경의중앙선': ('경의중앙선', '경의선', '중앙선'), '신분당선': ('신분당선',), '수인분당선': ('분당선', '수인선'), '경춘선': ('경춘선',), '우이신설선': ('우이신설선',), '신림선': ('신림선',), '서해선': ('서해선',), '경강선': ('경강선',)}
stdmap = {}
for r in std.itertuples():
    for l, names in SL.items():
        if any(x in str(r.노선명) for x in names): stdmap.setdefault(norm(r.역사명).replace(' ', ''), (r.영문역사명, r.한자역사명))
anyhj = {'용산': '龍山', '흑석': '黑石'}   # 표준데이터에 한자가 빠진 역 (지명 한자)
for r in std.itertuples():
    if isinstance(r.한자역사명, str) and re.fullmatch(r'[\u4e00-\u9fff]+', r.한자역사명.replace(' ', '')): anyhj.setdefault(norm(r.역사명), r.한자역사명)
for l, names in seq.items():
    for n in names:
        k = K(l, n)
        if k in st and not st[k].get('ext'): continue
        en0, h0 = stdmap.get(norm(n).replace(' ', ''), (None, None))
        if not (isinstance(h0, str) and re.search(r'[\u4e00-\u9fff]', h0)): h0 = anyhj.get(norm(n), h0)   # 다른 노선 항목의 한자(용산 龍山 등)
        en = re.sub(r'\s*\(.*?\)', '', str(en0 or rr(norm(n)))).strip()
        h = re.sub(r'\(.*?\)', '', unicodedata.normalize('NFKC', str(h0 or ''))).replace(' ', '').strip()
        pure = bool(re.fullmatch(r'[\u4e00-\u9fff0-9]+', h))
        j = kana(norm(n))
        read = rr(norm(n)) if (TRANS.search(en) or not en) else en
        en = en[:1].upper() + en[1:]
        if not pure and isinstance(h, str) and h.endswith('나루') and re.fullmatch(r'[\u4e00-\u9fff]+', h[:-2]): h, pure = h[:-2] + '渡口', True   # 송파나루 松坡渡口 방식
        st[k] = {'ko': norm(n), 'en': en, 'ja': j, 'jn': T2JP.convert(h) if pure else j, 'zh': T2S.convert(h) if pure else en, 'rd': read, 'hj': 1 if pure else 0}
GTXN = {'운정중앙': ('Unjeong Jungang', '雲井中央'), '킨텍스': ('KINTEX', ''), '동탄': ('Dongtan', '東灘')}   # 표준데이터에 없는 GTX-A 전용역
for k, (en_, h_) in GTXN.items():
    if k in st:
        st[k]['en'] = en_; st[k]['rd'] = en_ if k != '운정중앙' else 'Unjeongjungang'
        if h_: st[k].update({'jn': T2JP.convert(h_), 'zh': T2S.convert(h_), 'hj': 1})
        else: st[k].update({'jn': st[k]['ja'], 'zh': en_})
NEWX = {  # 한자·한글 혼용 역명: 공항 표기 관례에 맞춘 수동 지정 (jn, zh, zt)
    '인천공항1터미널': ('仁川空港第1ターミナル', '仁川机场1号航站楼', '仁川機場第一航廈'),
    '인천공항2터미널': ('仁川空港第2ターミナル', '仁川机场2号航站楼', '仁川機場第二航廈'),
    '마곡나루': ('麻谷ナル', '麻谷渡口', '麻谷渡口'),
}
for k, (jn_, zh_, zt_) in NEWX.items():
    if k in st: st[k].update({'jn': jn_, 'zh': zh_, 'ztx': zt_})
# 역 → 호선 목록 (분석 대상만)
lines = {}
for l, es in edges.items():
    for e in es:
        lines.setdefault(e[0], set()).add(l)
for k, v in st.items(): v['l'] = sorted(lines.get(k, []))
missing = [k for k in lines if k not in st]
print('stations', len(st), 'missing', missing, 'ext', [k for k, v in st.items() if v.get('ext')])
EXT = {'남영': ('ナミョン', '南营'), '회기': ('フェギ', '回基'), '삼송': ('サムソン', '三松'), '별내별가람': ('ピョルレピョルガラム', 'Byeollae Byeolgaram'),
       '선바위': ('ソンバウィ', 'Seonbawi'), '까치울': ('カチウル', 'Kkachiul'), '장자호수공원': ('チャンジャホスゴンウォン', 'Jangja Lake Park')}
for k, v in st.items():
    v['ja'] = str(v['ja']).split('(')[0].strip(); v['zh'] = unicodedata.normalize('NFKC', str(v['zh'])).split('(')[0].strip()  # 호환한자 정리(검색 일치)
    if k in EXT: v['ja'], v['zh'] = EXT[k]
    v['jn'] = str(v.get('jn') or v['ja']).split('(')[0].strip()
    v['zt'] = S2TW.convert(v['zh']).replace('巖', '岩')  # 鷹岩(응암) 등 한국 한자 표기 유지
    v['zt'] = {'종각': '鐘閣', '청량리': '清涼里', '화곡': '禾谷'}.get(k, v['zt'])
    if v.get('ztx'): v['zt'] = v.pop('ztx')
    if v.get('hj'):   # 한국식 이체자·한자어를 중국어 표기로 (신규 노선 자동 변환분만)
        for a, b in (('靑', '青'), ('鄕', '乡'), ('氷', '冰'), ('空港', '机场')): v['zh'] = v['zh'].replace(a, b)
        for a, b in (('靑', '青'), ('鄕', '鄉'), ('氷', '冰'), ('空港', '機場')): v['zt'] = v['zt'].replace(a, b)
        v['jn'] = v['jn'].replace('靑', '青').replace('敎', '教').replace('云', '雲') if k != '운서' else v['jn'].replace('靑', '青').replace('敎', '教')  # 자동 변환 오류 수동 교정 (钟→鍾, 里→裡, 谷→穀)
    v['id'] = re.sub(r'[^a-z0-9]', '', v['rd'].lower()) or 'x'
    if k in ('양평(경의중앙)', '신촌(경의중앙)'): v['id'] += 'gj'
    v['rd'] = {'인천공항1터미널': 'Incheon Airport T1', '인천공항2터미널': 'Incheon Airport T2', '공항화물청사': 'Airport Cargo Terminal'}.get(k, v['rd'])   # 읽기 대신 영어 (QR id는 위에서 이미 정함)
assert len({v['id'] for v in st.values()}) == len(st), 'duplicate ids'
bad = [(k, f, v[f]) for k, v in st.items() for f in ('ko', 'en', 'ja', 'jn', 'zh', 'zt', 'rd') if re.search(r'[?\ufffd()]', str(v[f])) or not str(v[f]).strip()]
assert not bad, bad
# 승강장 형식(섬식 I / 상대식 S / 그 외 X): 스크린도어 위 역명판 화살표 방향 계산용
import os
sa = f'{PROC}/station_analysis.csv'
if os.path.exists(sa):
    for r in pd.read_csv(sa).itertuples():
        f = str(r.형식)
        code = 'X' if ('복합' in f or r.고민유형.startswith('C')) else 'I' if f.startswith('섬식') else 'S' if f.startswith('상대식') else 'X'
        if r.역 in st: st[r.역].setdefault('pf', {})[r.호선] = code
d9 = pd.read_csv(f'{RAW}/depth9.csv', encoding='cp949')
for r in d9.itertuples():
    k = norm(r.정거장명)
    if k in st: st[k].setdefault('pf', {})['9호선'] = 'I' if str(r.형식).startswith('섬식') else 'S' if str(r.형식).startswith('상대식') else 'X'
# 나머지 노선(코레일·민자 등)은 나무위키 승강장 구조에서 뽑은 참고값으로 빈 곳만 채움 (공식 자료가 있으면 그쪽 우선, 현장 확인 전)
nf = f'{RAW}/namu_pf.csv'
if os.path.exists(nf):
    for r in pd.read_csv(nf, encoding='utf-8-sig').itertuples():
        if r.역 in st and r.호선 in st[r.역]['l']: st[r.역].setdefault('pf', {}).setdefault(r.호선, r.코드)
# ---- 공식 자료가 실제와 다르거나 단순 섬식/상대식으로 볼 수 없는 역 ----
# 성수: 2026-12-22 현장 사진. 본선 1·2번 승강장은 진행방향 오른쪽에 승강장(→) = 상대식처럼 동작 (용답행은 template의 arrowSide에서 예외)
# 신도림(쌍상대식)·수서(섬식+단선)·복정(복층): 나무위키 구조와 달라 모름(X)으로 둠
for _k, _l, _v in [('성수','2호선','S'), ('신도림','2호선','X'), ('수서','3호선','X'), ('복정','8호선','X')]:
    st[_k].setdefault('pf', {})[_l] = _v
# ---- 역 좌표 (내 위치로 찾기): 전국도시철도역사정보 표준데이터의 역위도·역경도 ----
LINEPAT = {'1호선': ('1호선', '경부', '경인', '경원', '장항'), '3호선': ('3호선', '일산'), '4호선': ('4호선', '안산과천', '과천', '안산', '진접'), '공항철도': ('인천국제공항',), '경의중앙선': ('경의', '중앙', '경원'), '신분당선': ('신분당',), '수인분당선': ('분당선', '수인선'), '경춘선': ('경춘',), '우이신설선': ('우이신설',), '신림선': ('신림',), '서해선': ('서해',), '경강선': ('경강',), 'GTX-A': ('GTX',)}
geo_rows = {}
for r in std.itertuples():
    n = re.sub(r'\(.*?\)', '', str(r.역사명)).strip()
    n = (n[:-1] if n.endswith('역') and len(n) > 2 else n).replace(' ', '')
    if pd.notna(r.역위도) and pd.notna(r.역경도): geo_rows.setdefault(norm(n), []).append((str(r.노선명), float(r.역위도), float(r.역경도)))
for k, v in st.items():
    base = {'양평(경의중앙)': '양평', '신촌(경의중앙)': '신촌', '당고개': '불암산', '신길온천': '능길', '세종왕릉': '세종대왕릉', '지제': '평택지제'}.get(k, k).replace(' ', '')   # 당고개는 2024년 불암산으로 역명 변경
    rows = geo_rows.get(base) or geo_rows.get(base + '역') or []
    pats = [p for l in v['l'] for p in LINEPAT.get(l, (l,))]
    hit = [r for r in rows if any(p in r[0] for p in pats)]
    if not hit and k not in ('양평(경의중앙)', '신촌(경의중앙)', '양평', '신촌'): hit = rows
    if hit: v['ge'] = [round(sum(r[1] for r in hit) / len(hit), 5), round(sum(r[2] for r in hit) / len(hit), 5)]
    if k == '동탄' and 'GTX-A' in v['l']: v['ge'] = [37.20117, 127.09511]   # 위키백과 좌표 (표준데이터에 GTX 동탄역 없음)
if '당고개' in st: st['당고개'].update({'ko': '불암산', 'en': 'Buramsan', 'rd': 'Buramsan', 'ja': kana('불암산'), 'jn': '仏岩山', 'zh': '佛岩山', 'zt': '佛岩山'})   # 2024년 역명 변경
for k, new in {'신길온천': '능길', '세종왕릉': '세종대왕릉'}.items():   # 역명 변경 반영 (키·실시간 API 이름은 옛 이름 유지)
    if k in st:
        r_ = rr(new).replace('wangreung', 'wangneung'); r_ = r_[:1].upper() + r_[1:]
        st[k].update({'ko': new, 'en': r_, 'rd': r_, 'ja': kana(new), 'jn': kana(new), 'zh': r_, 'zt': r_})
print('geo', sum('ge' in v for v in st.values()), 'of', len(st), 'missing', [k for k, v in st.items() if 'ge' not in v])   # 운정중앙·킨텍스는 공식 좌표 미확보 → 위치 찾기 후보에서 제외
json.dump({'st': st, 'ed': edges}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
