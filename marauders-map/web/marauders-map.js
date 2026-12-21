/* Marauder's Map for websites (Connor's usage tracking, Dec 2026).
   Add one line to any page:  <script src="https://cdn.jsdelivr.net/gh/Sharplifee/garage@main/marauders-map/web/marauders-map.js" data-app="your-site-name" defer></script>
   Records: page opens, which page, device, time on page (counting only while the tab is in front), how far down they scroll,
   which sections they look at (any element with data-sec="name"), every tap on a link or button (name from data-track or its text),
   and a closing beat. Never records anything typed into a field. Never slows or changes the page; if it fails, it fails quietly. */
(function () {
  if (window.__maraudersMap) return; window.__maraudersMap = 1;
  var EP = 'https://lbvaosyfikkpvcwksiph.supabase.co/functions/v1/marauders-map';
  var sc = document.currentScript;
  var cfg = window.MARAUDERS_MAP || {};
  var app = cfg.app || (sc && sc.getAttribute('data-app')) || location.hostname;
  function id(k, store) { try { var v = store.getItem(k); if (!v) { v = Math.random().toString(36).slice(2) + Date.now().toString(36); store.setItem(k, v); } return v; } catch (e) { return 'x' + Math.random().toString(36).slice(2); } }
  var visitor = id('mm_v', localStorage), session = id('mm_s', sessionStorage);
  var t0 = Date.now(), q = [], activeMs = 0, lastFront = document.visibilityState === 'visible' ? Date.now() : 0, maxDepth = 0;
  var dev = /iPad|Tablet/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && innerWidth >= 700 && innerWidth <= 1366 && /Mac/.test(navigator.platform)) ? 'tablet'
          : /Mobi|iPhone|Android/i.test(navigator.userAgent) ? 'phone' : 'computer';
  function ev(k, n, d) { q.push({ k: k, n: n || null, t: Date.now() - t0, d: d || null }); if (q.length >= 25) send(); }
  function send(final) {
    if (!q.length) return;
    var body = JSON.stringify({ app: app, platform: 'web', visitor: visitor, session: session, device: dev, os: navigator.platform, ua: navigator.userAgent, events: q.splice(0) });
    try {
      if (final && navigator.sendBeacon) { navigator.sendBeacon(EP, new Blob([body], { type: 'text/plain' })); return; }
      fetch(EP, { method: 'POST', body: body, keepalive: true, headers: { 'content-type': 'text/plain' } }).catch(function () {});
    } catch (e) {}
  }
  function tick() { if (lastFront) { activeMs += Date.now() - lastFront; lastFront = Date.now(); } }
  function depth() { var h = Math.max(document.documentElement.scrollHeight, 1); var d = Math.round(Math.min(1, (scrollY + innerHeight) / h) * 100); if (d > maxDepth) maxDepth = d; }
  try {
    ev('open', location.pathname, { url: location.href.split('#')[0].slice(0, 300), ref: document.referrer.slice(0, 300), vw: innerWidth, vh: innerHeight, tag: new URLSearchParams(location.search).get('r') });
    depth();
    addEventListener('scroll', function () { depth(); }, { passive: true });
    document.addEventListener('click', function (e) {
      var el = e.target && e.target.closest && e.target.closest('a,button,[data-track],[role=button]'); if (!el) return;
      var name = el.getAttribute('data-track') || (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 60) || el.tagName.toLowerCase();
      ev('tap', name, { href: (el.getAttribute('href') || '').slice(0, 200) });
    }, true);
    if ('IntersectionObserver' in window) {
      var seen = {}, io = new IntersectionObserver(function (es) { es.forEach(function (x) { var n = x.target.getAttribute('data-sec'); if (x.isIntersecting && !seen[n]) { seen[n] = 1; ev('section', n); } }); }, { threshold: 0.5 });
      document.querySelectorAll('[data-sec]').forEach(function (s) { io.observe(s); });
    }
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'hidden') { tick(); lastFront = 0; ev('beat', null, { active_s: Math.round(activeMs / 1000), depth: maxDepth }); send(true); }
      else lastFront = Date.now();
    });
    addEventListener('pagehide', function () { tick(); ev('close', null, { active_s: Math.round(activeMs / 1000), depth: maxDepth }); send(true); });
    setInterval(function () { if (document.visibilityState === 'visible') { tick(); ev('beat', null, { active_s: Math.round(activeMs / 1000), depth: maxDepth }); send(); } }, 15000);
    setTimeout(send, 1500);
    window.maraudersMap = { event: function (name, data) { ev('event', name, data); }, screen: function (name) { ev('screen', name); } };
  } catch (e) {}
})();
