/* SIM9 공유 환율 모듈 — 홈페이지와 /compare/가 함께 사용 (jaro.sim9.kr도 같은 방식 재사용 예정).
   loadFx({ timeoutMs }) -> Promise<{ rate, source: 'live'|'cached'|'fallback', date }>
   - live: API에서 받은 당일 환율. date는 API 응답의 날짜(YYYY-MM-DD).
   - cached: API 실패 시 localStorage에 저장된 최근 환율(날짜 포함).
   - fallback: 캐시도 없으면 기본값 1,378원. 이 경우 호출 측은 원화 금액을 표시하지 않는다. */
(function () {
  'use strict';
  var FALLBACK_RATE = 1378;
  var CACHE_KEY = 'sim9_fx_v1';
  var FX_API_URL = 'https://api.exchangerate-api.com/v4/latest/USD';

  function readCache() {
    try {
      var raw = localStorage.getItem(CACHE_KEY);
      if (!raw) return null;
      var d = JSON.parse(raw);
      if (d && isFinite(Number(d.rate)) && d.date) return { rate: Number(d.rate), date: String(d.date) };
    } catch (e) { /* localStorage 사용 불가 환경에서는 캐시 없음으로 처리 */ }
    return null;
  }
  function writeCache(rate, date) {
    try { localStorage.setItem(CACHE_KEY, JSON.stringify({ rate: rate, date: date })); } catch (e) {}
  }
  function cachedOrFallback() {
    var c = readCache();
    if (c) return { rate: c.rate, source: 'cached', date: c.date };
    return { rate: FALLBACK_RATE, source: 'fallback', date: null };
  }

  function loadFx(opts) {
    opts = opts || {};
    var timeoutMs = opts.timeoutMs || 8000;
    return new Promise(function (resolve) {
      var done = false;
      function finish(res) { if (!done) { done = true; resolve(res); } }
      var ctl = null;
      var timer = null;
      try {
        ctl = new AbortController();
        timer = setTimeout(function () {
          try { ctl.abort(); } catch (e) {}
          finish(cachedOrFallback());
        }, timeoutMs);
      } catch (e) { /* AbortController 미지원 환경에서는 타임아웃 없이 진행 */ }
      fetch(FX_API_URL, ctl ? { signal: ctl.signal } : {})
        .then(function (r) { if (!r.ok) throw new Error('FX ' + r.status); return r.json(); })
        .then(function (d) {
          if (timer) clearTimeout(timer);
          var rate = d && d.rates && Number(d.rates.KRW);
          var date = d && d.date ? String(d.date) : null;
          if (!rate || !isFinite(rate) || !date) { finish(cachedOrFallback()); return; }
          writeCache(rate, date);
          finish({ rate: rate, source: 'live', date: date });
        })
        .catch(function () { if (timer) clearTimeout(timer); finish(cachedOrFallback()); });
    });
  }

  window.SIM9FX = { FALLBACK_RATE: FALLBACK_RATE, loadFx: loadFx };
})();
