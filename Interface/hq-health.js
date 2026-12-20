/* =============================================================================
   AUTONUITY™ HQ · 15 System Health (Fri Dec 18, 2026; the founder's master upgrade, section 12).
   Draws window.HQ_HEALTH (02_Workforce/tools/system_health.py): early warnings first, the last verified backup and what is not
   protected, then each of the fourteen checks with its evidence behind View Details. Records and read-only checks only.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  const esc = UI.esc;
  const pill = (k, t) => `<span class="ops-st ops-st--${k}">${esc(t)}</span>`;
  const when = s => { const d = new Date(s); return isNaN(d) ? '' : d.toLocaleString('en-CA', { weekday: 'short', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }); };
  function draw() {
    const box = document.querySelector('[data-health]'), d = window.HQ_HEALTH;
    if (!box) return;
    if (!d) { box.innerHTML = '<p class="dc-n">System Health appears here after its next check.</p>'; return; }
    const byId = Object.fromEntries((d.checks || []).map(c => [c.id, c]));
    const warn = (d.warnings || []).map(id => byId[id]).filter(Boolean);
    const b = byId.backup || { lines: [] };
    box.innerHTML = `${d.fictional ? '<p class="dc-n"><span class="tag">Fictional test</span></p>' : ''}
      <p class="ceo-h">Early warnings</p>
      ${warn.length ? `<ul class="rows">${warn.map(c => `<li class="row"><span class="row-body"><span class="row-t">${pill(c.status, c.label)} ${esc(c.area)}: ${esc(c.headline)}</span>${c.action ? `<span class="row-m">${esc(c.action)}</span>` : ''}</span></li>`).join('')}</ul>` : '<p class="dc-n">Nothing needs anyone now.</p>'}
      <p class="ceo-h">Last verified backup</p>
      <ul class="ceo-l">${(b.lines || []).map(l => `<li>${esc(l)}</li>`).join('')}</ul>
      <p class="ceo-h">Every check</p>
      <ul class="rows">${(d.checks || []).map(c => `<li class="row"><span class="row-body"><span class="row-t">${pill(c.status, c.label)} ${esc(c.area)}</span><span class="row-m">${esc(c.headline)}</span>
        ${(c.lines || []).length ? `<details class="tm-draft"><summary>View Details</summary><ul class="ceo-l">${c.lines.map(l => `<li>${esc(l)}</li>`).join('')}</ul>${c.evidence ? `<p class="dc-n">Evidence: ${esc(c.evidence)}</p>` : ''}</details>` : ''}</span></li>`).join('')}</ul>
      ${(d.fixed || []).length ? `<p class="ceo-h">Fixed automatically, and checked again</p><ul class="ceo-l">${d.fixed.map(f => `<li>${esc(when(f.at))} · ${esc(f.what)}</li>`).join('')}</ul>` : ''}
      <p class="dc-n">Checked ${esc(when(d.generated))}. ${esc(d.rules || '')} The recovery plan is in 02_Workforce/System_Health/Recovery_Plan.md.</p>`;
  }
  document.addEventListener('DOMContentLoaded', draw);
  setTimeout(draw, 600);
})();
