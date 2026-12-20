/* =============================================================================
   AUTONUITY™ HQ · Team › Weekly reviews (Fri Dec 18, 2026; the founder's master upgrade, section 18).
   Draws window.HQ_TEAM_REVIEW (02_Workforce/tools/team_review.py): who has something to watch first, each member's
   outcomes, and the ten criteria with their evidence behind View Details. From records only; no invented score.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  const esc = UI.esc;
  const pill = (k, t) => `<span class="ops-st ops-st--${k}">${esc(t)}</span>`;
  const RATE = { strong: 'done', within: 'done', some: 'in_progress', concern: 'attention', none: 'scheduled' };
  const STATE = { attention: ['attention', 'Something to watch'], done: ['done', 'On track'], scheduled: ['scheduled', 'No work this week'] };
  const KIND = { revenue: 'Revenue', finance: 'Finance', research: 'Research', education: 'Education', governance: 'Governance and risk', privacy: 'Privacy and security', operations: 'Operations', strategy: 'Strategy' };
  const day = s => { const d = new Date(`${s}T12:00:00`); return isNaN(d) ? s : d.toLocaleDateString('en-CA', { weekday: 'short', month: 'short', day: 'numeric' }); };
  function member(m, d) {
    const [k, t] = STATE[m.status] || STATE.done;
    const crit = (d.criteria || []).map(([id, label]) => {
      const c = (m.criteria || {})[id] || { rating: 'none', evidence: [] };
      return `<li>${pill(RATE[c.rating] || 'scheduled', (d.ratings || {})[c.rating] || c.rating)} <b>${esc(label)}</b>${(c.evidence || []).length ? `<small>${c.evidence.map(esc).join(' · ')}</small>` : ''}</li>`;
    }).join('');
    const out = (m.outstanding || []).map(o => `<li>${o.late ? pill('attention', 'Late') + ' ' : ''}<b>${esc(o.id)}</b> ${esc(o.title)}${o.due ? `<small>due ${esc(day(o.due))}${o.handed_by ? ' · handed to them for review' : ''}</small>` : ''}</li>`).join('');
    return `<li class="row"><span class="row-body"><span class="row-t">${pill(k, t)} ${esc(m.name)} <span class="muted">· ${esc(m.title || '')} · ${esc(KIND[m.kind] || m.kind)}</span></span>
      ${(m.watch || []).length ? `<span class="row-m">Watch: ${m.watch.map(esc).join(' · ')}</span>` : ''}
      ${(m.highlights || []).length ? `<span class="row-m">Done: ${m.highlights.map(esc).join(' · ')}</span>` : ''}
      <details class="tm-draft"><summary>View Details</summary>
        <p class="dc-n">For this role, success is ${esc(m.success)}.</p>
        <ul class="ceo-l">${crit}</ul>
        <p class="ceo-h">Outstanding responsibilities</p>${out ? `<ul class="ceo-l">${out}</ul>` : '<p class="dc-n">None open.</p>'}
        <p class="dc-n">This week: ${m.counts.done} done · ${m.counts.contributions} meeting contributions · ${m.counts.messages} messages · ${m.counts.runs} runs, US$${Number(m.counts.usd).toFixed(2)}</p>
      </details></span></li>`;
  }
  function draw() {
    const box = document.querySelector('[data-team-review]'), d = window.HQ_TEAM_REVIEW;
    if (!box) return;
    if (!d) { box.innerHTML = '<p class="dc-n">The first weekly review appears after its next build.</p>'; return; }
    const tm = d.team || {}, watch = (d.members || []).filter(m => m.status === 'attention');
    box.innerHTML = `${d.fictional ? '<p class="dc-n"><span class="tag">Fictional test</span></p>' : ''}
      <p class="dc-n">${esc(d.week)} · ${esc(day(d.from))} to ${esc(day(d.to))} · ${watch.length} member${watch.length === 1 ? '' : 's'} with something to watch · ${(tm.unresolved || []).length} unresolved assignment${(tm.unresolved || []).length === 1 ? '' : 's'}</p>
      ${(tm.unresolved || []).length ? `<p class="ceo-h">Unresolved assignments</p><ul class="ceo-l">${tm.unresolved.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      ${(tm.duplicates || []).length ? `<p class="ceo-h">Possible duplicated work</p><ul class="ceo-l">${tm.duplicates.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      ${(tm.improvements || []).length ? `<p class="ceo-h">Improvements to consider</p><ul class="ceo-l">${tm.improvements.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      <ul class="rows">${(d.members || []).map(m => member(m, d)).join('')}</ul>
      <p class="dc-n">${esc(d.rules || '')}</p>`;
  }
  document.addEventListener('DOMContentLoaded', draw);
  setTimeout(draw, 600);
})();
