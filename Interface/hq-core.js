/* =============================================================================
   AUTONUITY™ · HQ shared interface script · v1 · Mon Dec 7, 2026
   Builds the ambient background and runs the Full, Calm and Off setting. Also
   handles macOS Reduce motion, the cursor light on glass panels, toasts,
   number animation and copying text.
   No network requests and no tracking. The ambience setting is saved only in
   this browser on this Mac.
   ============================================================================= */
(() => {
  'use strict';
  const root = document.documentElement;
  const KEY = 'eai-hq-ambience';
  const MODES = ['full', 'calm', 'off'];
  const NOTE = { full: 'Full ambience', calm: 'Calm ambience: slower and softer', off: 'Ambience off: the background stays still' };
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqHover = matchMedia('(hover: hover) and (pointer: fine)');

  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked: keep the choice for this visit */ } },
  };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const reducedMotion = () => mqReduce.matches;

  /* ---------- Ambient background (decoration only: it never shows data) ---------- */
  // c: colour (RGB) · x, y: centre · s: size · o: strength · k: drift path · t: seconds per drift
  const ORBS = [
    { c: '128,212,247', x: '16%', y: '20%', s: '58vmax', o: .34, k: 'drift-a', t: '48s' }, // Intelligence Blue
    { c: '3,134,205',   x: '88%', y: '86%', s: '74vmax', o: .62, k: 'drift-b', t: '60s' }, // the logo's own blue
    { c: '94,224,255',  x: '80%', y: '12%', s: '40vmax', o: .26, k: 'drift-c', t: '42s' }, // cyan
    { c: '46,120,255',  x: '8%',  y: '88%', s: '52vmax', o: .36, k: 'drift-d', t: '66s' }, // electric blue
    { c: '128,212,247', x: '58%', y: '52%', s: '30vmax', o: .16, k: 'drift-e', t: '38s' }, // a small light
    { c: '1,8,25',      x: '46%', y: '42%', s: '64vmax', o: .34, k: 'drift-f', t: '70s' }, // midnight depth
  ];
  function buildAmbient() {
    const amb = document.createElement('div');
    amb.className = 'ambient';
    amb.setAttribute('aria-hidden', 'true');
    amb.innerHTML =
      '<div class="amb-base"></div>' +
      '<div class="amb-hues"><i class="amb-hue a"></i><i class="amb-hue b"></i></div>' +
      '<div class="amb-orbs">' + ORBS.map(o =>
        `<i class="orb" style="--c:${o.c};--x:${o.x};--y:${o.y};--s:${o.s};--o:${o.o};--k:${o.k};--t:${o.t}"></i>`).join('') + '</div>' +
      '<div class="amb-grid"><i></i></div>' +
      '<i class="amb-sweep"></i>' +
      '<i class="amb-pulse" style="--x:20%;--y:24%;--dl:0s"></i><i class="amb-pulse" style="--x:80%;--y:78%;--dl:-9s"></i>' +
      '<div class="amb-particles"></div>' +
      '<div class="amb-vignette"></div>';
    return amb;
  }
  function seedParticles(host, n) {
    let s = 20261207; // fixed seed: the same quiet pattern on every visit
    const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    const frag = document.createDocumentFragment();
    for (let i = 0; i < n; i++) {
      const t = 28 + rnd() * 34;
      const p = document.createElement('i');
      p.style.cssText = `--x:${(rnd() * 100).toFixed(2)}%;--z:${(1 + rnd() * 1.6).toFixed(2)}px;--t:${t.toFixed(1)}s;--d:${(-rnd() * t).toFixed(1)}s`;
      frag.appendChild(p);
    }
    host.appendChild(frag);
  }
  function ensureAmbient() {
    let amb = document.querySelector('.ambient');
    if (!amb) { amb = buildAmbient(); document.body.prepend(amb); }
    const host = amb.querySelector('.amb-particles');
    if (host && !host.childElementCount) seedParticles(host, 30);
  }

  /* ---------- Ambience setting: Full, Calm or Off ---------- */
  const storedMode = () => { const m = store.get(KEY); return MODES.includes(m) ? m : null; };
  const defaultMode = () => (reducedMotion() ? 'off' : 'full');
  const currentMode = () => (MODES.includes(root.dataset.ambience) ? root.dataset.ambience : defaultMode());
  function syncControls(mode) {
    document.querySelectorAll('[data-ambience-control] [data-mode]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
  }
  function setMode(mode, { persist = true, announce = false } = {}) {
    if (!MODES.includes(mode)) return;
    const amb = document.querySelector('.ambient');
    const apply = () => { root.dataset.ambience = mode; syncControls(mode); if (persist) store.set(KEY, mode); };
    if (amb && !reducedMotion() && mode !== currentMode()) {
      // A short fade hides the jump when the drift speed changes
      amb.classList.add('is-switching');
      setTimeout(() => { apply(); requestAnimationFrame(() => amb.classList.remove('is-switching')); }, 240);
    } else apply();
    if (announce) toast(reducedMotion() && mode !== 'off' ? `${NOTE[mode]}. Reduce motion is on in macOS, so the HQ stays still.` : NOTE[mode]);
  }
  function wireControls() {
    document.querySelectorAll('[data-ambience-control]').forEach(group => {
      group.addEventListener('click', e => { const b = e.target.closest('[data-mode]'); if (b) setMode(b.dataset.mode, { announce: true }); });
    });
    syncControls(currentMode());
  }
  const onReduceChange = () => {
    root.classList.toggle('os-reduce', reducedMotion());
    if (!storedMode()) setMode(defaultMode(), { persist: false });
  };
  if (mqReduce.addEventListener) mqReduce.addEventListener('change', onReduceChange);

  /* ---------- Pause every animation while the page is hidden ---------- */
  const onVisibility = () => root.classList.toggle('is-hidden', document.hidden);
  document.addEventListener('visibilitychange', onVisibility);

  /* ---------- Cursor light on glass panels ---------- */
  let lightFrame = 0, lightEvent = null;
  function paintLight() {
    lightFrame = 0;
    const e = lightEvent;
    const g = e && e.target instanceof Element ? e.target.closest('.glass') : null;
    if (!g) return;
    const r = g.getBoundingClientRect();
    g.style.setProperty('--mx', `${Math.round(e.clientX - r.left)}px`);
    g.style.setProperty('--my', `${Math.round(e.clientY - r.top)}px`);
  }
  if (mqHover.matches) document.addEventListener('pointermove', e => { lightEvent = e; if (!lightFrame) lightFrame = requestAnimationFrame(paintLight); }, { passive: true });

  /* ---------- Toasts ---------- */
  let toastEl = null, toastTimer = 0;
  function toast(message, ms = 3200) {
    if (!toastEl) {
      toastEl = document.getElementById('toast') || document.createElement('div');
      toastEl.id = 'toast';
      toastEl.className = 'toast';
      toastEl.setAttribute('role', 'status');
      toastEl.setAttribute('aria-live', 'polite');
      if (!toastEl.isConnected) document.body.appendChild(toastEl);
    }
    toastEl.innerHTML = `<span class="toast-mark" aria-hidden="true"></span><span>${esc(message)}</span>`;
    toastEl.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('is-on'), ms);
  }

  /* ---------- Numbers that count smoothly to their real value ---------- */
  const fmtNum = new Intl.NumberFormat('en-CA');
  function countTo(el, to, { from, duration = 1100 } = {}) {
    const start = from != null ? from : Number(el.dataset.shown || 0);
    el.dataset.shown = String(to);
    cancelAnimationFrame(el._countFrame || 0);
    if (reducedMotion() || start === to) { el.textContent = fmtNum.format(to); return; }
    const t0 = performance.now();
    const step = now => {
      const k = Math.min(1, (now - t0) / duration);
      const eased = 1 - Math.pow(1 - k, 3);
      el.textContent = fmtNum.format(Math.round(start + (to - start) * eased));
      if (k < 1) el._countFrame = requestAnimationFrame(step);
    };
    el.textContent = fmtNum.format(start);
    el._countFrame = requestAnimationFrame(step);
  }

  /* ---------- Copy text (for approval replies) ---------- */
  async function copy(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; }
    } catch (e) { /* fall back below */ }
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;top:-200px;left:0;opacity:0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  }

  function init() {
    root.classList.toggle('os-reduce', reducedMotion());
    if (!MODES.includes(root.dataset.ambience)) root.dataset.ambience = storedMode() || defaultMode();
    ensureAmbient();
    wireControls();
    onVisibility();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  window.HQUI = { esc, toast, countTo, copy, setMode, reducedMotion, fmtNum };
})();
