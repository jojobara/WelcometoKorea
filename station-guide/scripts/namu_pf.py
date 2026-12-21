"""나무위키 승강장 구조 → 앱 승강장 코드(I 섬식 / S 상대식 / X 그 외·불명) 변환.
사용: python namu_pf.py <namu_platforms.json> <web_data.json> <out.csv>
나무위키는 누구나 고치는 문서라 '현장 확인 전' 참고값으로만 씁니다."""
import json, re, sys, csv
nm, wd, out = sys.argv[1:4]
N = json.load(open(nm, encoding='utf-8')); ST = json.load(open(wd, encoding='utf-8'))['st']
ALIAS = {'1호선': ['1호선', '경부선', '경인선', '경원선'], '3호선': ['3호선', '일산선'], '4호선': ['4호선', '안산선', '과천선', '진접선'],
         '경의중앙선': ['경의·중앙선', '경의중앙선', '경의선', '중앙선', '용산선'], '수인분당선': ['수인·분당선', '분당선', '수인선'],
         '공항철도': ['공항철도'], 'GTX-A': ['GTX-A', '수도권광역급행철도에이선']}
PAGE = {'신촌(경의중앙)': '신촌역(경의선)', '양평(경의중앙)': '양평역(중앙선)', '4.19 민주묘지': '4.19민주묘지역', '신길온천': '신길온천역', '세종왕릉': '세종대왕릉역',
        '대곡': '대곡역(고양)', '양원': '양원역(중앙선)', '양정': '양정역(중앙선)', '용문': '용문역(중앙선)', '금곡': '금곡역(경춘선)', '죽전': '죽전역(분당선)',
        '중앙': '중앙역(안산)', '판교': '판교역(성남)', '동천': '동천역(신분당선)', '신천': '신천역(시흥)', '중동': '중동역(부천)', '화정': '화정역(고양)', '지제': '평택지제역'}
def segs(t):   # "복선 섬식 승강장 (6호선)복선 상대식 승강장 (…, 우이신설선)" → 노선별 조각
    return [s for s in re.split(r'(?<=\))(?=[^\s,)])', t) if s.strip()]
def classify(t, foot):
    if re.search(r'사실상 상대식|상대식으로 (기능|쓰이|운용)', foot) and '쌍섬식' in t: return 'S', '쌍섬식이나 부본선 없어 사실상 상대식'
    if '복층' in t or '쌍상대식' in t: return 'X', '복층/쌍상대식'
    if re.search(r'쌍섬식|복합|혼합|4중|[345]섬식|두단식|폐쇄식|단선', t): return 'X', '복합 구조'
    if '상대식' in t and '섬식' in t.replace('상대식', ''): return 'X', '섬식·상대식 혼재'
    if '상대식' in t: return 'S', ''
    if '섬식' in t: return ('X', '섬 여러 개') if re.search(r'[2-9]면', t) else ('I', '')
    return 'X', '형식 불명'
rows = []
for k, v in ST.items():
    for l in v['l']:
        if l in v.get('pf', {}): continue
        page = PAGE.get(k, k + '역'); e = N.get(page)
        if not e: rows.append([k, l, page, 'X', '문서 없음', '', '']); continue
        al = ALIAS.get(l, [l]); foot = ' '.join(e['f'])
        cand = None
        for p in e['p']:
            lab, txt = p.split('|', 1)
            if lab == '(전체)':
                txt0 = re.sub(r'\[[^\]]*\]', '', txt); ss = segs(txt0)
                hit = [s for s in ss if any(a in s for a in al)]
                if hit and '식' not in hit[0]: hit = [txt0]          # "…상대식 승강장 (횡단 가능)(4호선, 우이신설선)" 꼴
                cand = hit[0] if hit else (txt0 if len(ss) == 1 else None)
            elif any(a == lab or a in lab for a in al): cand = txt
            if cand: break
        if cand is None and len(e['p']) == 1 and len(v['l']) == 1: cand = e['p'][0].split('|', 1)[1]
        if cand is None: rows.append([k, l, page, 'X', '노선 매칭 실패', ' / '.join(e['p']), foot]); continue
        cand = cand.replace(' (위와 같음)', '')
        code, why = classify(cand, foot)
        rows.append([k, l, page, code, why, cand, foot])
with open(out, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['역', '호선', '나무위키문서', '코드', '판정메모', '승강장구조', '각주']); w.writerows(rows)
from collections import Counter
print(Counter(r[3] for r in rows), Counter(r[4] for r in rows if r[3] == 'X'))
