// GET /api/arrivals?st=성수
// 서울시 실시간 지하철 도착정보를 받아 필요한 칸만 돌려주는 중계 함수.
// 인증키는 Cloudflare 환경변수 SEOUL_SUBWAY_KEY 에만 있고, 페이지에는 절대 나가지 않음.
// 하루 1,000건 한도 때문에 역별 응답을 TTL초 동안 캐시함.
const TTL = 30;          // 정상 응답 캐시(초)
const TTL_EMPTY = 60;    // 운행 종료 등 데이터 없음
const TTL_ERR = 300;     // 한도 초과 등 오류: 5분간 다시 부르지 않음

const json = (obj, status, ttl) => new Response(JSON.stringify(obj), {
  status,
  headers: {
    'content-type': 'application/json; charset=utf-8',
    'cache-control': `public, max-age=${ttl || 0}`,
  },
});

export async function onRequestGet({ request, env, waitUntil }) {
  const url = new URL(request.url);
  const st = (url.searchParams.get('st') || '').trim();
  if (!/^[가-힣0-9()·, ]{1,30}$/.test(st)) return json({ error: 'bad-station' }, 400);

  const cache = caches.default;
  const key = new Request(`${url.origin}/api/arrivals?st=${encodeURIComponent(st)}`);
  const hit = await cache.match(key);
  if (hit) return hit;

  if (!env.SEOUL_SUBWAY_KEY) return json({ error: 'no-key' }, 503);
  const api = `http://swopenapi.seoul.go.kr/api/subway/${env.SEOUL_SUBWAY_KEY}/json/realtimeStationArrival/0/40/${encodeURIComponent(st)}`;

  let d;
  try {
    const r = await fetch(api);
    d = await r.json();
  } catch (e) {
    return json({ error: 'upstream' }, 502);
  }

  const code = (d && d.errorMessage && d.errorMessage.code) || (d && d.code) || 'unknown';
  let resp;
  if (code === 'INFO-000') {
    const list = (d.realtimeArrivalList || []).map(a => ({
      id: a.subwayId,             // 1001=1호선 … 1009=9호선
      ud: a.updnLine,             // 상행/하행/내선/외선
      nm: a.trainLineNm,          // "성수행 - 뚝섬방면"
      end: a.bstatnNm,            // 종착역
      sec: Number(a.barvlDt) || 0,// 도착까지 남은 초
      cd: a.arvlCd,               // 0 진입 1 도착 2 출발 3 전역출발 4 전역진입 5 전역도착 99 운행중
      msg: a.arvlMsg2,
      ty: a.btrainSttus,          // 일반/급행/ITX
      last: a.lstcarAt === '1',   // 막차
      t: a.recptnDt,              // 정보 생성 시각(KST)
    }));
    resp = json({ st, list }, 200, TTL);
  } else if (code === 'INFO-200') {
    resp = json({ st, list: [] }, 200, TTL_EMPTY);
  } else {
    resp = json({ st, list: [], error: code }, 200, TTL_ERR);
  }
  waitUntil(cache.put(key, resp.clone()));
  return resp;
}
