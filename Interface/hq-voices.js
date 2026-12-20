/* =============================================================================
   AUTONUITY™ HQ · Team voices and Boardroom › Voice Settings (Fri Dec 18, 2026; the founder's master upgrade, section 11:
   "Give every AI team member a unique, natural-sounding adult voice. I want to recognize who is speaking even when I am
   looking away from the screen.")
   Each member speaks in one voice of this Mac's own, kept under their permanent id: your saved choice
   (02_Workforce/Voices/saved.json, saved only by your Save here in the HQ app) or else the proposal (proposed.json, from
   02_Workforce/tools/voices.py). A member without a voice stays in text mode: captions only. One person speaks at a time,
   with captions; you can pause, resume, replay, mute, stop or switch to text without losing your place. Previews here
   are never part of a meeting record, and nothing is sent anywhere: the voices are this Mac's.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  const esc = UI.esc;
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  const W = () => window.HQ_WORKFORCE || {};
  const V = () => W().voices || null;
  const roles = () => (W().roles || []).filter(r => r && r.id);
  const role = id => roles().find(r => r.id === id) || { id, name: id, title: '' };
  const nameOf = id => role(id).name || role(id).title || id;
  const bridge = () => (!TEST && window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqActions) || null;
  const synth = () => window.speechSynthesis || null;
  const base = n => String(n || '').split(' (')[0].trim();

  /* ---------- this Mac's voices ---------- */
  function catalog() { return (V() || {}).catalog || { voices: {}, never: [], names: {}, priority: [], accents: {} }; }
  function kindOfVoice(b) { const c = catalog().voices || {}; return (c.feminine || []).includes(b) ? 'feminine' : (c.masculine || []).includes(b) ? 'masculine' : 'other'; }
  function installed() {
    const s = synth();
    if (!s) return [];
    const never = new Set(catalog().never || []);
    return s.getVoices().filter(v => /^en([-_]|$)/i.test(v.lang) && v.localService !== false && !never.has(base(v.name)));
  }
  const RANK = v => (/premium/i.test(v.name) ? 0 : /enhanced/i.test(v.name) ? 1 : 2);
  function find(b) {   // the best installed version of a voice: Premium, then Enhanced, then the standard one
    return installed().filter(v => base(v.name) === b).sort((x, y) => RANK(x) - RANK(y))[0] || null;
  }
  function choices() {   // one entry per voice, whatever its versions
    const seen = new Map();
    installed().forEach(v => { const b = base(v.name); if (!seen.has(b)) seen.set(b, { b, lang: v.lang, kind: kindOfVoice(b) }); });
    return Array.from(seen.values()).sort((x, y) => x.b.localeCompare(y.b));
  }
  const ACCENT = lang => (catalog().accents || {})[String(lang || '').replace('-', '_')] || String(lang || '');

  /* ---------- who speaks in which voice ---------- */
  const DEF = { mode: 'text', voice: null, rate: 1, volume: 1 };
  function assignment(id) {
    const v = V();
    if (!v) return null;
    return Object.assign({}, DEF, (v.saved || {})[id] || (v.proposed || {})[id] || {});
  }
  function kindOfMember(id) {
    const n = role(id).name, names = catalog().names || {};
    return !n ? 'none' : (names.feminine || []).includes(n) ? 'feminine' : (names.masculine || []).includes(n) ? 'masculine' : 'choose';
  }

  /* ---------- one person at a time, with captions ---------- */
  const q = { items: [], cur: null, last: null, paused: false, muted: false, timer: null, started: 0, left: 0 };
  const readMs = t => Math.max(2500, Math.min(30000, String(t || '').split(/\s+/).length * 330));
  function run(it) {
    clearTimeout(q.timer);
    it.token = (it.token || 0) + 1;
    const tok = it.token, a = it.as || assignment(it.id) || DEF, v = a.mode === 'voice' ? find(base(a.voice)) : null;
    it.at = -1; it.voiced = !!(v && synth() && !q.muted);
    const finish = () => {
      if (it.token !== tok || q.cur !== it) return;
      clearTimeout(q.timer);
      q.cur = null; q.paused = false;
      if (it.done) { try { it.done(); } catch (e) { /* the caller's own */ } }
      next();
    };
    it.finish = finish;
    paint();
    if (!it.voiced) {   // text mode, or muted: the caption stays for its reading time
      q.left = readMs(it.text); q.started = Date.now();
      if (!q.paused) q.timer = setTimeout(finish, q.left);
      return;
    }
    const u = new SpeechSynthesisUtterance(it.text);
    u.voice = v; u.lang = v.lang; u.rate = Number(a.rate) || 1; u.volume = a.volume == null ? 1 : Number(a.volume);
    u.onboundary = e => { if (it.token === tok && typeof e.charIndex === 'number') { it.at = e.charIndex; paintWords(); } };
    u.onend = finish; u.onerror = finish;
    synth().speak(u);
  }
  function next() {
    q.cur = q.items.shift() || null;
    if (q.cur) { q.last = q.cur; run(q.cur); } else paint();
  }
  function silence(it) { if (it) it.token = (it.token || 0) + 1; clearTimeout(q.timer); if (synth()) synth().cancel(); }
  /** Speak words for a member, after anyone already speaking. Always returns true: a member in text mode gets captions. */
  function speak(id, text, done, opt = {}) {
    const t = String(text || '').replace(/…/g, '.').replace(/\s+/g, ' ').trim();
    if (!t) return false;
    q.items.push({ id, text: t, done: done || null, as: opt.as || null, preview: !!opt.preview });
    if (!q.cur) next();
    return true;
  }
  function stop(fromYou) {
    q.items = []; silence(q.cur); q.cur = null; q.paused = false; paint();
    if (fromYou) document.dispatchEvent(new CustomEvent('hq-voices:stopped'));
  }
  function pause() {
    if (!q.cur || q.paused) return;
    q.paused = true;
    if (q.cur.voiced) synth().pause(); else { clearTimeout(q.timer); q.left = Math.max(500, q.left - (Date.now() - q.started)); }
    paint();
  }
  function resume() {
    if (!q.cur || !q.paused) return;
    q.paused = false;
    if (q.cur.voiced) synth().resume(); else { q.started = Date.now(); q.timer = setTimeout(q.cur.finish, q.left); }
    paint();
  }
  function replay() {
    const it = q.cur || q.last;
    if (!it) return;
    silence(q.cur); q.paused = false;
    if (synth() && synth().paused) synth().resume();
    q.cur = it; run(it);
  }
  function mute(on) {
    q.muted = on == null ? !q.muted : !!on;
    if (q.cur) { silence(q.cur); q.paused = false; if (synth() && synth().paused) synth().resume(); run(q.cur); } else paint();
  }

  /* ---------- the caption: who is speaking, their words, and your controls ---------- */
  function whoLine(it) {
    const a = it.as || assignment(it.id) || DEF, v = it.voiced ? find(base(a.voice)) : null, r = role(it.id);
    return `<p class="vc-who"><span class="vc-dot${it.voiced && !q.paused ? ' is-on' : ''}" aria-hidden="true"></span><b>${esc(nameOf(it.id))}</b>${r.title ? ` · ${esc(r.title)}` : ''}
      <small>${it.preview ? 'Preview · ' : ''}${v ? `${esc(base(v.name))} · ${esc(ACCENT(v.lang))}` : q.muted ? 'Muted: captions only' : 'Text mode: no voice yet'}</small></p>`;
  }
  function wordsHtml(it) {
    const t = it.text, at = it.at;
    if (!(at >= 0) || !it.voiced) return esc(t);
    const sp = t.slice(at).search(/\s/), end = sp < 0 ? t.length : at + sp;
    return `${esc(t.slice(0, at))}<mark>${esc(t.slice(at, end))}</mark>${esc(t.slice(end))}`;
  }
  function paint() {
    document.querySelectorAll('[data-voice-cap]').forEach(el => {
      const it = q.cur;
      el.hidden = !it;
      if (!it) { el.innerHTML = ''; return; }
      el.innerHTML = `${whoLine(it)}<p class="vc-text" aria-live="polite">${wordsHtml(it)}</p>
        <div class="vc-acts" role="group" aria-label="Voice controls">
          <button class="btn btn-ghost" type="button" data-vc="${q.paused ? 'resume' : 'pause'}">${q.paused ? 'Resume' : 'Pause'}</button>
          <button class="btn btn-ghost" type="button" data-vc="replay">Replay</button>
          <button class="btn btn-ghost" type="button" data-vc="mute" aria-pressed="${q.muted}">${q.muted ? 'Unmute' : 'Mute'}</button>
          <button class="btn btn-ghost" type="button" data-vc="text">Text only</button>
          <button class="btn btn-ghost" type="button" data-vc="stop">Stop</button></div>`;
    });
  }
  function paintWords() {
    if (!q.cur) return;
    document.querySelectorAll('[data-voice-cap] .vc-text').forEach(el => { el.innerHTML = wordsHtml(q.cur); });
  }
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-vc]');
    if (!b) return;
    const k = b.getAttribute('data-vc');
    if (k === 'pause') pause(); else if (k === 'resume') resume(); else if (k === 'replay') replay(); else if (k === 'mute') mute();
    else if (k === 'stop') stop(true);
    else if (k === 'text') { stop(false); document.dispatchEvent(new CustomEvent('hq-voices:text')); }
  });

  /* ---------- Boardroom › Voice Settings ---------- */
  const set = { work: null, from: null, busy: false, note: '' };
  function team() {
    const pr = catalog().priority || [];
    return roles().slice().sort((a, b) => ((pr.indexOf(a.id) + 1 || 99) - (pr.indexOf(b.id) + 1 || 99)) || a.id.localeCompare(b.id));
  }
  function startWork() {   // your saved choices, else the proposals; a voice newly on this Mac is suggested for a member in text mode
    const v = V(), key = JSON.stringify([(v || {}).saved_at, (v || {}).proposed_at]);
    if (set.work && set.from === key) return;
    set.from = key; set.work = {};
    team().forEach(r => { set.work[r.id] = Object.assign({}, assignment(r.id) || DEF, { suggested: false }); });
    const taken = new Set(Object.values(set.work).filter(a => a.mode === 'voice').map(a => base(a.voice)));
    team().forEach(r => {
      const a = set.work[r.id], k = kindOfMember(r.id);
      if (a.mode !== 'text' || (v.saved || {})[r.id] || !['feminine', 'masculine'].includes(k)) return;
      const free = ((catalog().voices || {})[k] || []).find(b => !taken.has(b) && find(b));
      if (free) { taken.add(free); Object.assign(a, { mode: 'voice', voice: free, lang: find(free).lang, suggested: true }); }
    });
  }
  function dupes() {
    const by = {};
    Object.entries(set.work || {}).forEach(([id, a]) => { if (a.mode === 'voice') (by[base(a.voice)] = by[base(a.voice)] || []).push(id); });
    return Object.entries(by).filter(([, ids]) => ids.length > 1);
  }
  const KIND = { feminine: 'Feminine name', masculine: 'Masculine name', choose: 'Your choice', none: 'No name yet' };
  function rowHtml(r) {
    const a = set.work[r.id], cs = choices(), d = dupes().find(([, ids]) => ids.includes(r.id));
    const here = a.mode === 'voice' && find(base(a.voice));
    const owner = b => Object.entries(set.work).filter(([id, x]) => id !== r.id && x.mode === 'voice' && base(x.voice) === b).map(([id]) => nameOf(id))[0];
    const opt = c => `<option value="${esc(c.b)}"${a.mode === 'voice' && base(a.voice) === c.b ? ' selected' : ''}>${esc(c.b)} · ${esc(ACCENT(c.lang))}${owner(c.b) ? ` (now ${esc(owner(c.b))})` : ''}</option>`;
    const group = (k, label) => { const xs = cs.filter(c => c.kind === k); return xs.length ? `<optgroup label="${label}">${xs.map(opt).join('')}</optgroup>` : ''; };
    const missing = a.mode === 'voice' && !here ? `<option value="${esc(base(a.voice))}" selected>${esc(base(a.voice))} (not available here)</option>` : '';
    const st = d ? ['critical', 'Same voice as ' + d[1].filter(x => x !== r.id).map(nameOf).join(', ')]
      : a.mode === 'voice' && !here ? ['at_risk', 'Voice not available here: text mode'] : a.suggested ? ['attention', 'Suggested: new on this Mac']
      : a.mode === 'text' ? ['scheduled', 'Text mode'] : (V().saved || {})[r.id] ? ['done', 'Saved by you'] : ['in_progress', 'Proposed'];
    return `<tr data-vs-row="${esc(r.id)}"><th scope="row"><b>${esc(nameOf(r.id))}</b><small>${esc(r.title || '')}</small><small class="vs-kind">${esc(KIND[kindOfMember(r.id)])}</small></th>
      <td><select data-vs-voice aria-label="Voice for ${esc(nameOf(r.id))}"><option value=""${a.mode === 'text' ? ' selected' : ''}>Text mode (no voice)</option>${missing}
        ${group('feminine', 'Feminine voices')}${group('masculine', 'Masculine voices')}${group('other', 'Other English voices on this Mac')}</select>
        <span class="ops-st ops-st--${st[0]}">${esc(st[1])}</span></td>
      <td><label class="vs-range"><span>Speed ${Number(a.rate).toFixed(2)}×</span><input type="range" min="0.5" max="1.6" step="0.05" value="${esc(a.rate)}" data-vs-rate aria-label="Speed for ${esc(nameOf(r.id))}"></label></td>
      <td><label class="vs-range"><span>Volume ${Math.round(Number(a.volume) * 100)}%</span><input type="range" min="0" max="1" step="0.05" value="${esc(a.volume)}" data-vs-vol aria-label="Volume for ${esc(nameOf(r.id))}"></label></td>
      <td><button class="btn btn-ghost" type="button" data-vs-preview${a.mode === 'voice' && here ? '' : ' disabled'}>Preview</button></td></tr>`;
  }
  function sample(id) { const r = role(id); return `Hello, I'm ${nameOf(id)}${r.title ? `, your ${r.title}` : ''}. This is how I sound in the Boardroom.`; }
  function draw() {
    const box = document.querySelector('[data-voices]');
    if (!box) return;
    if (!V()) { box.innerHTML = '<p class="dc-n">The team’s voices appear here once your HQ has proposed them.</p>'; return; }
    if (box.contains(document.activeElement) && document.activeElement.matches('input[type=range], select')) return;   // never redraw under your hand
    startWork();
    const all = team(), work = set.work, d = dupes(), canSave = bridge();
    const voiced = all.filter(r => work[r.id].mode === 'voice' && find(base(work[r.id].voice))).length;
    const need = all.filter(r => work[r.id].mode !== 'voice' && ['feminine', 'masculine'].includes(kindOfMember(r.id)));
    const choose = all.filter(r => work[r.id].mode !== 'voice' && kindOfMember(r.id) === 'choose');
    const changed = all.some(r => { const s = Object.assign({}, DEF, (V().saved || {})[r.id] || (V().proposed || {})[r.id] || {}), w = work[r.id];
      return s.mode !== w.mode || base(s.voice) !== base(w.voice) || Number(s.rate) !== Number(w.rate) || Number(s.volume) !== Number(w.volume); });
    const why = !canSave ? (TEST ? 'Saving is off in the fictional test.' : document.documentElement.dataset.hqDecide === 'app' ? 'Saving needs the latest HQ app.' : 'Open your AUTONUITY HQ app to save.') : '';
    const savedAt = V().saved_at ? new Date(V().saved_at).toLocaleString('en-CA', { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
    box.innerHTML = `<p class="dc-n">${voiced} of ${all.length} members have their own voice from this Mac${need.length ? `. ${need.length} need a voice and use text mode until one is added` : ''}${choose.length ? `. ${choose.map(r => esc(nameOf(r.id))).join(', ')}: your choice of voice` : ''}. ${savedAt ? `Your choices were saved ${esc(savedAt)}.` : 'These are proposals until you save.'}</p>
      ${d.length ? `<p class="vs-warn" role="alert">${d.map(([b, ids]) => `${esc(b)} is chosen for ${ids.map(nameOf).map(esc).join(' and ')}`).join('. ')}. Choose a different voice for each before saving: two members never share a voice.</p>` : ''}
      <div class="vs-acts">
        <button class="btn" type="button" data-vs-all>${q.cur && q.cur.preview ? 'Stop the preview' : 'Preview the whole team'}</button>
        <button class="btn btn-primary" type="button" data-vs-save${!canSave || d.length || set.busy || !changed ? ' disabled' : ''}${why ? ` title="${esc(why)}"` : ''}>${set.busy ? 'Saving…' : 'Save'}</button>
        <button class="btn btn-ghost" type="button" data-vs-reset${changed ? '' : ' disabled'}>Undo my changes</button>
        <span class="dc-n">${esc(set.note || (changed ? 'You have changes that are not saved yet.' : why))}</span></div>
      <div class="vc-cap vs-cap" data-voice-cap hidden></div>
      <div class="vs-wrap"><table class="vs-table"><thead><tr><th scope="col">Member</th><th scope="col">Voice</th><th scope="col">Speed</th><th scope="col">Volume</th><th scope="col"><span class="sr-only">Preview</span></th></tr></thead>
        <tbody>${all.map(rowHtml).join('')}</tbody></table></div>
      <details class="tm-draft"><summary>View Details: more voices, their costs and privacy</summary>
        <p class="dc-n"><b>Free, on this Mac.</b> Add English voices in System Settings › Accessibility › Spoken Content › System voice › Manage Voices. For example Ava, Allison, Zoe, Serena or Kate (feminine) and Tom, Evan, Nathan, Oliver or Lee (masculine). Apple’s voices download at no cost and speak on this Mac only, so meeting words never leave it. Once added, they are suggested here for members in text mode, and Save keeps them.</p>
        <p class="dc-n"><b>Paid voice services, online.</b> More voices, but every word spoken would be sent to the provider to be turned into speech, at a price per character. None is set up. One would need your approval on a card first, with its price, its privacy terms and exactly what would be sent.</p>
        <p class="dc-n">Previews and test lines are never part of a meeting record. In meetings, members speak only their own contributions.</p></details>`;
    paint();
  }
  function rowOf(el) { const tr = el.closest('[data-vs-row]'); return tr && tr.getAttribute('data-vs-row'); }
  document.addEventListener('change', e => {
    const id = e.target.closest && rowOf(e.target);
    if (!id || !set.work || !e.target.matches('[data-vs-voice]')) return;
    const a = set.work[id], b = e.target.value;
    Object.assign(a, b ? { mode: 'voice', voice: b, lang: (find(b) || {}).lang || a.lang } : { mode: 'text', voice: null, lang: null }, { suggested: false });
    set.note = '';
    e.target.blur();
    draw();
  });
  document.addEventListener('input', e => {
    const id = e.target.closest && rowOf(e.target);
    if (!id || !set.work) return;
    const a = set.work[id];
    if (e.target.matches('[data-vs-rate]')) { a.rate = Number(e.target.value); e.target.previousElementSibling.textContent = `Speed ${a.rate.toFixed(2)}×`; }
    if (e.target.matches('[data-vs-vol]')) { a.volume = Number(e.target.value); e.target.previousElementSibling.textContent = `Volume ${Math.round(a.volume * 100)}%`; }
  });
  document.addEventListener('click', async e => {
    const b = e.target.closest && e.target.closest('[data-vs-preview],[data-vs-all],[data-vs-save],[data-vs-reset]');
    if (!b || b.disabled || !set.work) return;
    if (b.hasAttribute('data-vs-preview')) { const id = rowOf(b); stop(false); speak(id, sample(id), null, { as: Object.assign({}, set.work[id]), preview: true }); draw(); return; }
    if (b.hasAttribute('data-vs-all')) {
      if (q.cur && q.cur.preview) { stop(false); draw(); return; }
      stop(false);
      team().filter(r => set.work[r.id].mode === 'voice' && find(base(set.work[r.id].voice)))
        .forEach(r => speak(r.id, sample(r.id), null, { as: Object.assign({}, set.work[r.id]), preview: true }));
      draw(); return;
    }
    if (b.hasAttribute('data-vs-reset')) { set.work = null; set.from = null; set.note = ''; draw(); return; }
    if (b.hasAttribute('data-vs-save')) {
      const br = bridge();
      if (!br || dupes().length) return;
      const members = {};
      Object.entries(set.work).forEach(([id, a]) => { members[id] = { mode: a.mode, voice: a.mode === 'voice' ? base(a.voice) : null, lang: a.lang || null, rate: Number(a.rate) || 1, volume: a.volume == null ? 1 : Number(a.volume) }; });
      set.busy = true; draw();
      let r;
      try { r = await br.postMessage({ action: 'voices-save', members }); } catch (err) { r = { ok: false, error: String((err && err.message) || err) }; }
      set.busy = false;
      set.note = r && r.ok ? 'Saved. Each member keeps this voice in every meeting, replay and restart.' : `Not saved: ${String((r && r.error) || 'the app could not save it.')}`;
      if (r && r.ok && window.HQTeam && window.HQTeam.reload) [0, 1500].forEach(ms => setTimeout(() => { window.HQTeam.reload(); set.work = null; draw(); }, ms));
      draw();
    }
  });
  if (synth() && synth().addEventListener) synth().addEventListener('voiceschanged', () => { if (!q.cur) { set.work = null; draw(); } });
  document.addEventListener('DOMContentLoaded', draw);
  setTimeout(draw, 700);
  setInterval(() => { if (!q.cur) draw(); }, 15000);

  window.HQVoices = {
    ready: () => !!V() && !!synth(),
    assignment, speak, stop, pause, resume, replay, mute, paint, draw,
    speaking: () => (q.cur ? q.cur.id : null),
    voiceFor: id => { const a = assignment(id); return a && a.mode === 'voice' ? find(base(a.voice)) : null; }
  };
})();
