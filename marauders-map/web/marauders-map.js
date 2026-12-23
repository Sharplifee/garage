/* Marauder's Map for websites (Connor's usage tracking, Dec 2026).
   Add one line to any page:  <script src="https://cdn.jsdelivr.net/gh/Sharplifee/garage@main/marauders-map/web/marauders-map.js" data-app="your-site-name" defer></script>
   Records: page opens, which page, device, time on page (counting only while the tab is in front), how far down they scroll,
   which sections they look at (any element with data-sec="name"), every tap on a link or button (name from data-track or its text),
   and a closing beat, plus a full replay of the visit (masked: nothing typed into a field is ever recorded).
   Turn the replay off for a page with data-replay="off". Hide any part of a page from the replay with class="mm-block" (blanked out), or keep its layout but star out its words with class="mm-mask" (taps inside either never send their words). Never slows or changes the page; if it fails, it fails quietly. */
(function () {
  if (window.__maraudersMap) return; window.__maraudersMap = 1;
  // automated browsers (tests, robots, the patch checker) are not people: never counted
  if (navigator.webdriver || /HeadlessChrome|Lighthouse|bot|crawler|spider/i.test(navigator.userAgent)) return;
  var EP = 'https://lbvaosyfikkpvcwksiph.supabase.co/functions/v1/marauders-map';
  var sc = document.currentScript;
  var cfg = window.MARAUDERS_MAP || {};
  var app = cfg.app || (sc && sc.getAttribute('data-app')) || location.hostname;
  function id(k, store) { try { var v = store.getItem(k); if (!v) { v = Math.random().toString(36).slice(2) + Date.now().toString(36); store.setItem(k, v); } return v; } catch (e) { return 'x' + Math.random().toString(36).slice(2); } }
  var visitor = id('mm_v', localStorage), session = id('mm_s', sessionStorage);
  var seen = {};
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
      // inside a private (mm-mask / mm-block) area the visible words may be a person's name or address: never send them
      var priv = !el.getAttribute('data-track') && el.closest('.mm-mask,.mm-block'), sec = el.closest('[data-sec]');
      var name = el.getAttribute('data-track') || (priv ? (sec ? sec.getAttribute('data-sec') + ' · ' : '') + 'private item' : ((el.innerText || el.getAttribute('aria-label') || '').trim().split('\n')[0]).trim().slice(0, 60)) || el.tagName.toLowerCase();
      ev('tap', name, { href: (el.getAttribute('href') || '').slice(0, 200) });
    }, true);
    if ('IntersectionObserver' in window) {
      seen = {}; var io = new IntersectionObserver(function (es) { es.forEach(function (x) { var n = x.target.getAttribute('data-sec'); if (x.isIntersecting && !seen[n]) { seen[n] = 1; ev('section', n); } }); }, { threshold: 0.5 });
      var watch = function () { document.querySelectorAll('[data-sec]').forEach(function (s) { if (!s.__mm) { s.__mm = 1; io.observe(s); } }); };
      watch();
      // web apps draw sections after load and on each screen: keep watching for new ones
      if ('MutationObserver' in window) { var mt = 0; new MutationObserver(function () { clearTimeout(mt); mt = setTimeout(watch, 300); }).observe(document.documentElement, { childList: true, subtree: true }); }
    }
    // Web apps (React, Next, Vue, Svelte, etc.) change screens without loading a new page: count each one as a screen
    var path = location.pathname + location.hash;
    var moved = function () {
      var now = location.pathname + location.hash; if (now === path) return;
      ev('screen', location.pathname + (location.hash.length > 1 ? location.hash : ''), { from: path, depth_before: maxDepth });
      path = now; maxDepth = 0; depth(); try { seen = {}; } catch (e) {} send();
    };
    ['pushState', 'replaceState'].forEach(function (m) { var o = history[m]; if (!o) return; history[m] = function () { var r = o.apply(this, arguments); setTimeout(moved, 0); return r; }; });
    addEventListener('popstate', moved); addEventListener('hashchange', moved);
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'hidden') { tick(); lastFront = 0; ev('beat', null, { active_s: Math.round(activeMs / 1000), depth: maxDepth, away: 1 }); send(true); }
      else { lastFront = Date.now(); ev('beat', null, { active_s: Math.round(activeMs / 1000), depth: maxDepth }); send(); }
    });
    addEventListener('pagehide', function () { tick(); ev('close', null, { active_s: Math.round(activeMs / 1000), depth: maxDepth }); send(true); });
    setInterval(function () { if (document.visibilityState === 'visible') { tick(); ev('beat', null, { active_s: Math.round(activeMs / 1000), depth: maxDepth }); send(); } }, 15000);
    setTimeout(send, 1500);
    // Replay: records the page and every scroll, move and tap so a visit can be watched back as the visitor saw it,
    // with the heat map laid over the real page. Everything typed into a field is masked on the device and never leaves it.
    (function () {
      var base = (sc && sc.src) ? sc.src.replace(/marauders-map\.js.*$/, '') : 'https://cdn.jsdelivr.net/gh/Sharplifee/garage@main/marauders-map/web/';
      var rq = [], rqBytes = 0;
      function sendRR(final) {
        if (!rq.length) return;
        var chunk = rq.splice(0); rqBytes = 0;
        var body = JSON.stringify({ app: app, platform: 'web', visitor: visitor, session: session, device: dev, os: navigator.platform, ua: navigator.userAgent,
                                    events: [{ k: 'rr', n: location.pathname, t: Date.now() - t0, d: { e: chunk } }] });
        try {
          if (final && body.length < 60000 && navigator.sendBeacon) { navigator.sendBeacon(EP, new Blob([body], { type: 'text/plain' })); return; }
          fetch(EP, { method: 'POST', body: body, keepalive: body.length < 60000, headers: { 'content-type': 'text/plain' } }).catch(function () {});
        } catch (e) {}
      }
      function start() {
        try {
          window.rrwebRecord.record({
            emit: function (ev) { rq.push(ev); rqBytes += 200; if (ev.type === 2 || rqBytes > 150000) sendRR(); },
            maskAllInputs: true, maskInputOptions: { password: true }, blockClass: 'mm-block', maskTextClass: 'mm-mask', ignoreClass: 'mm-ignore',
            sampling: { mousemove: 60, scroll: 150, input: 'last' }, recordCanvas: false, collectFonts: false, inlineImages: false
          });
          setInterval(function () { sendRR(); }, 5000);
          document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') sendRR(true); });
          addEventListener('pagehide', function () { sendRR(true); });
        } catch (e) {}
      }
      if (cfg.replay === false || (sc && sc.getAttribute('data-replay') === 'off')) return;
      if (window.rrwebRecord) return start();
      var s = document.createElement('script'); s.src = base + 'vendor/rrweb-record.min.js'; s.async = true; s.onload = start; document.head.appendChild(s);
    })();
    window.maraudersMap = { event: function (name, data) { ev('event', name, data); }, screen: function (name) { ev('screen', name); } };
  } catch (e) {}
})();
