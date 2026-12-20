/* =============================================================================
   AUTONUITY™ HQ · Your morning briefing on Today (Fri Dec 18, 2026; the founder's master upgrade, section 09: "Upgrade the
   Today section so that every morning I can understand the company's position in under 60 seconds.")
   Five questions, each answered in one line from records the page already reads (no new collection), with View Details
   for the rest, and your top three priorities with the reason for each. Money is cleared payments only; anything
   projected says so. A recommendation here decides nothing: decisions stay on their cards in Approvals.
   Reads: HQ_REVENUE (Finance), HQ_COMMERCIAL (follow-ups), HQ_CLIENT_PIPELINE, HQ_BRIEFING, HQ_LAUNCH, HQ_WORKFORCE.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  const esc = UI.esc;
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  const G = k => window[k] || null;
  const W = () => window.HQ_WORKFORCE || {};
  const today = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Toronto' }).format(new Date());
  const fDay = iso => new Intl.DateTimeFormat('en-CA', { weekday: 'short', month: 'short', day: 'numeric' }).format(new Date(`${String(iso).slice(0, 10)}T12:00:00`));
  const money = m => `C$${(Math.round(Number(m || 0)) / 100).toLocaleString('en-CA', { maximumFractionDigits: 0 })}`;
  const days = iso => (iso ? Math.round((Date.parse(`${String(iso).slice(0, 10)}T12:00:00`) - Date.parse(`${today()}T12:00:00`)) / 864e5) : null);
  const dueText = d => (d == null ? '' : d < 0 ? `${-d} day${d === -1 ? '' : 's'} late` : d === 0 ? 'due today' : d === 1 ? 'due tomorrow' : `due in ${d} days`);
  const pill = (k, t) => `<span class="ops-st ops-st--${k}">${esc(t)}</span>`;
  const RANK = ['researched', 'qualified', 'priority', 'drafted', 'approved', 'contacted', 'replied', 'interested', 'funding_required', 'awaiting_decision', 'proposal'];
  const STAGE = s => String(s || '').replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
  const recent = iso => iso && Date.now() - Date.parse(iso) < 36 * 3600e3;
  // Fri Dec 18, 2026 (the founder's HQ Platform Transformation Guide): the focus is the platform launch and its three revenue routes.
  const Q1 = /platform|launch|mvp|beta|mentor|subscri|licen|enterprise|access|seat|sponsor|pric|budget|provider/i;

  // Fri Dec 18, 2026 (the founder's Subscriptions & Usage directive): the free allowance and what is on sale, from the plan policy.
  function subsLine(r) {
    const S = r && r.subscriptions;
    if (!S || !S.available) return '';
    const sale = (S.matrix || []).filter(x => x.on_sale).length;
    return `<li>Free plan: ${esc(S.free.responses)} Mentor responses a month, counter after ${esc(S.free.warning_after)} · paid allowances not set · ${sale ? `${sale} plan${sale === 1 ? '' : 's'} on sale` : 'no plan on sale'} · usage data Unavailable</li>`;
  }

  /* ---------- the five answers ---------- */
  function made() {
    const r = G('HQ_REVENUE'), f = (r && r.four) || null;
    if (!f) return { a: 'Not read yet', s: ['scheduled', 'No data'], more: '<p class="dc-n">Finance has not built its figures yet.</p>' };
    const pct = f.target_minor ? Math.round(f.collected_minor / f.target_minor * 100) : 0;
    // Fri Dec 18, 2026 (the guide, p.9): platform figures; any that no record supports says Unavailable.
    const acc = ((G('HQ_INCOME') || {}).sponsorship || {}).access || null, L = G('HQ_LAUNCH');
    const cp = ((G('HQ_COMMERCIAL') || {}).sponsors || []).filter(x => RANK.indexOf(x.stage) >= 1 && !x.dnc).length;   // qualified or later only
    return { a: `${money(f.collected_minor)} collected`, sub: (f.target_minor ? `of ${money(f.target_minor)} for 2027 (${pct}%)` : 'no active plan') + ' · cleared payments only', s: f.collected_minor > 0 ? ['done', 'Actual'] : ['scheduled', 'Nothing yet'],
      more: `<ul class="ceo-l"><li>Subscription MRR: Unavailable (no billing records yet)</li>${subsLine(r)}<li>Cash received: ${money(f.collected_minor)} (cleared payments)</li>` +
        `<li>Qualified Access pipeline: ${cp} sponsor${cp === 1 ? '' : 's'}${acc ? ` · ${acc.funded} funded seat${acc.funded === 1 ? '' : 's'}` : ''}</li>` +
        `<li>Launch status: ${L && L.percent != null ? esc(L.percent + '% of launch requirements verified') : 'to verify'}</li><li>Refunds: ${money(f.refunds_minor)}</li><li><a href="#finance">Finance › Money, profit and forecasts</a></li></ul>` };
  }
  function couldClose() {
    const r = G('HQ_REVENUE'), f = (r && r.four) || {}, c = G('HQ_COMMERCIAL'), p = G('HQ_CLIENT_PIPELINE');
    const open = ((c && c.sponsors) || []).filter(x => RANK.indexOf(x.stage) >= 1 && !x.dnc)
      .sort((a, b) => RANK.indexOf(b.stage) - RANK.indexOf(a.stage) || String(a.deadline || '9').localeCompare(String(b.deadline || '9'))).slice(0, 5);
    const fresh = p && p.today ? Number(p.today.new || 0) : 0;
    const owed = (r && r.owed) || {}, notYet = Number(owed.deposits_minor || 0) + Number(owed.balances_minor || 0);   // Fri Dec 18, 2026: what signed contracts still owe, not their total
    return { a: `${money(f.projected_weighted_minor)} likely`, sub: `${money(f.projected_minor)} if every open opportunity closes · ${money(notYet)} signed, not yet collected · projections, not money received`,
      s: ['in_progress', 'Projection'],
      more: `<p class="ceo-h">Closest to closing</p>${open.length ? `<ul class="ceo-l">${open.map(x => `<li><b>${esc(x.name)}</b> · ${esc(STAGE(x.stage))}${x.deadline ? ` · their deadline ${esc(fDay(x.deadline))}` : ''}</li>`).join('')}</ul>` : '<p class="dc-n">No open opportunity yet.</p>'}
        <p class="ceo-h">New opportunities found today</p><p class="dc-n">${fresh ? `${fresh} researched today. ` : 'None today yet. '}<a href="#pipeline">Pipeline</a></p>` };
  }
  function contacts() {
    const c = G('HQ_COMMERCIAL'), fu = (c && c.followups) || {};
    const due = [].concat(fu.overdue || [], fu.today || []), also = [].concat(fu.cooling || [], fu.neglected || []);
    const row = x => `<li><b>${esc(x.org || x.name || x.id)}</b>${x.segment ? ` · ${esc(x.segment)}` : ''}${x.owner_name ? ` · with ${esc(x.owner_name)}` : ''}${x.why ? `<small>${esc(x.why)}</small>` : ''}</li>`;
    return { a: due.length ? `${due.length} to contact today` : 'No one is due today', sub: also.length ? `${also.length} more are worth a look` : 'Call Mode keeps every follow-up dated',
      s: due.length ? ['attention', 'Today'] : ['done', 'Clear'], due,
      more: `${due.length ? `<ul class="ceo-l">${due.map(row).join('')}</ul>` : ''}${also.length ? `<p class="ceo-h">Worth a look</p><ul class="ceo-l">${also.map(row).join('')}</ul>` : ''}<p class="dc-n"><a href="#pipeline">Pipeline › Call Mode</a>. Nothing is sent without your approval.</p>` };
  }
  function accomplished() {
    const b = G('HQ_BRIEFING'), del = ((b && b.deliverables) || []).filter(x => recent(x.at));
    const done = (W().tasks || []).filter(t => t.state === 'done' && recent(t.updated) && (TEST || !t.test));
    const n = del.length + done.length;
    return { a: n ? `${n} finished since yesterday` : 'Nothing finished since yesterday', sub: 'from the team’s filed work', s: n ? ['done', 'Done'] : ['scheduled', 'Quiet'],
      more: `<ul class="ceo-l">${del.slice(0, 8).map(x => `<li><b>${esc(x.who || '')}</b> ${esc(x.title || '')}</li>`).join('')}${done.slice(0, 6).map(t => `<li><b>${esc(t.id)}</b> ${esc(t.title)}${t.outcome ? `<small>${esc(t.outcome)}</small>` : ''}</li>`).join('')}</ul><p class="dc-n"><a href="#team">Team</a></p>` };
  }
  function attention() {
    const cards = (W().decisions || []).filter(d => d.state === 'waiting' && (TEST || !d.test));
    const now = cards.filter(d => ((d.brief || {}).urgency === 'immediate') || (days(d.due) != null && days(d.due) <= 2));
    const late = (W().actions || []).filter(a => a.late);
    const L = G('HQ_LAUNCH'), items = (L && L.items) || [];
    const blockers = ((L && L.blockers) || []).map(id => items.find(i => i.id === id)).filter(Boolean);
    const dl = (W().deadlines || []).filter(x => { const d = days(x.date); return d != null && d >= 0 && d <= 7; });
    const meets = (W().meetings || []).filter(m => m.state !== 'closed' && ((m.schedule && m.schedule.at && Date.parse(m.schedule.at) > Date.now()) || m.state === 'waiting_for_you'));
    const a = W().audit || {}, ft = W().followthrough || {};
    const H = window.HQ_HEALTH, sys = H ? (H.checks || []).filter(c => c.status === 'critical' || c.status === 'at_risk') : [];   // System Health (Fri Dec 18, 2026)
    const risks = late.length + blockers.length + (a.ok === false ? 1 : 0) + sys.length;
    return { a: `${cards.length} decision${cards.length === 1 ? '' : 's'} waiting${now.length ? `, ${now.length} now` : ''}`, sub: risks ? `${risks} risk${risks === 1 ? '' : 's'} to watch` : 'No risk flagged in the records',
      s: now.length ? ['critical', 'Now'] : risks ? ['at_risk', 'Watch'] : cards.length ? ['awaiting_founder', 'Your approval'] : ['done', 'Clear'], cards, now, late, blockers,
      more: `<p class="ceo-h">Outstanding approvals</p>${cards.length ? `<ul class="ceo-l">${cards.map(d => `<li><b>${esc(d.id)}</b> ${esc(d.title)}${d.due ? `<small>${esc(dueText(days(d.due)))}</small>` : ''}</li>`).join('')}</ul>` : '<p class="dc-n">None.</p>'}
        <p class="ceo-h">Potential risks</p><ul class="ceo-l">${late.map(x => `<li>${pill('critical', 'Late')} ${esc(x.decision)} → ${esc(x.task)} · ${esc(x.owner_name)}</li>`).join('')}${blockers.map(i => `<li>${pill('at_risk', 'Launch')} ${esc(i.title)}${i.due ? `<small>${esc(dueText(days(i.due)))}</small>` : ''}</li>`).join('')}${a.ok === false ? `<li>${pill('critical', 'Audit')} The audit chain needs your Chief of Staff.</li>` : ''}${sys.map(c => `<li>${pill(c.status, 'System')} ${esc(c.area)}: ${esc(c.headline)}</li>`).join('')}${risks ? '' : '<li>None flagged.</li>'}</ul>
        <p class="ceo-h">Deadlines this week</p>${dl.length ? `<ul class="ceo-l">${dl.map(x => `<li><b>${esc(fDay(x.date))}</b> ${esc(x.what || x.title || '')}</li>`).join('')}</ul>` : '<p class="dc-n">None in the next seven days.</p>'}
        <p class="ceo-h">Upcoming meetings</p>${meets.length ? `<ul class="ceo-l">${meets.map(m => `<li><b>${esc(m.id)}</b> ${esc(m.subject)} · ${m.schedule && m.schedule.at ? esc(fDay(m.schedule.at)) : 'waiting for you to open it'}</li>`).join('')}</ul>` : '<p class="dc-n">None scheduled. <a href="#boardroom">Boardroom</a></p>'}
        <p class="ceo-h">Launch readiness</p><p class="dc-n">${L ? `${esc(L.percent)}% ready · ${esc(L.essential_done)} of ${esc(L.essential_total)} essentials · ${esc(L.days_to_launch)} days to ${esc(fDay(L.launch))}. <a href="#launch">Launch Readiness</a>` : 'Not read yet.'}</p>
        <p class="ceo-h">System health</p><p class="dc-n">${H ? `${pill(H.overall, (H.legend || {})[H.overall] || H.overall)} ${esc(H.last_backup)} · ${(H.warnings || []).length} to watch · ` : ''}Audit chain ${a.ok === false ? 'needs attention' : 'intact'} · follow-through ${ft.enabled === false ? 'off' : 'on'}${(W().auto_reply || {}).enabled === false ? ' · automatic replies off' : ''}. <a href="#health">System Health</a></p>` };
  }

  /* ---------- your top three: revenue, profit, urgency and strategy, from the records ---------- */
  function top3(x) {
    const urg = d => (d == null ? 4 : d <= 0 ? 40 : d <= 2 ? 32 : d <= 7 ? 20 : d <= 30 ? 8 : 4);
    const out = [];
    x.att.cards.forEach(d => {
      const dd = days(d.due), u = (d.brief || {}).urgency, q = Q1.test(d.title);
      out.push({ t: `Decide ${d.id}: ${d.title}`, href: '#approvals', score: urg(dd) + (u === 'immediate' ? 15 : u === 'soon' ? 6 : 0) + (q ? 12 : 0) + 10,
        why: [dueText(dd), q ? 'moves the platform launch or revenue' : '', 'only you can decide'].filter(Boolean), d: dd });
    });
    x.con.due.forEach(f => { const dd = days(f.due); out.push({ t: `Contact ${f.org || f.name || f.id}`, href: '#pipeline', score: urg(dd) + 18, why: [dueText(dd) || 'due today', 'an open opportunity'].filter(Boolean), d: dd }); });
    x.att.late.forEach(a => out.push({ t: `Unblock ${a.task}: ${a.title}`, href: '#boardroom', score: 34, why: ['late', `${a.owner_name}’s action from ${a.decision}`], d: days(a.due) }));
    const L = G('HQ_LAUNCH');
    ((L && L.items) || []).filter(i => i.status !== 'done' && (i.owner === 'founder' || i.status === 'awaiting_founder')).forEach(i => {
      const dd = days(i.due); out.push({ t: i.title, href: '#launch', score: urg(dd) + 15 + (i.essential ? 8 : 0), why: [dueText(dd), 'launch target ' + new Date(((window.HQ_LAUNCH || {}).launch || '2027-01-01') + 'T12:00:00').toLocaleDateString('en-CA', { month: 'short', day: 'numeric' }), i.essential ? 'essential' : ''].filter(Boolean), d: dd });
    });
    return out.sort((a, b) => b.score - a.score || (a.d == null ? 99 : a.d) - (b.d == null ? 99 : b.d)).slice(0, 3);
  }

  function draw() {
    const box = document.querySelector('[data-ceo]');
    if (!box) return;
    const open = new Set(Array.from(box.querySelectorAll('details[open]')).map(d => d.getAttribute('data-k')));
    const x = { m: made(), c: couldClose(), con: contacts(), acc: accomplished(), att: attention() };
    const qs = [['m', 'How much money have we made?'], ['c', 'How much could we realistically close?'], ['con', 'Who should I contact today?'],
      ['acc', 'What has my team accomplished?'], ['att', 'What requires my attention?']];
    const t3 = top3(x);
    box.innerHTML = `<p class="eyebrow">Morning briefing · ${esc(fDay(today()))}${TEST ? ' · <span class="tag">Fictional test</span>' : ''}</p>
      <h2 class="ceo-say" id="h-ceo">${t3.length ? 'Your top three today' : 'Nothing needs you first today.'}</h2>
      ${t3.length ? `<ol class="ceo-top">${t3.map(p => `<li><a href="${p.href}">${esc(p.t)}</a><small>${p.why.map(esc).join(' · ')}</small></li>`).join('')}</ol>` : ''}
      <ul class="ceo-qs">${qs.map(([k, q]) => { const a = x[k]; return `<li class="ceo-q"><p class="ceo-qq">${esc(q)}</p>
        <p class="ceo-a"><b>${esc(a.a)}</b> ${pill(a.s[0], a.s[1])}</p>${a.sub ? `<p class="ceo-sub">${esc(a.sub)}</p>` : ''}
        <details data-k="${k}"${open.has(k) ? ' open' : ''}><summary>View Details</summary>${a.more}</details></li>`; }).join('')}</ul>
      <details class="ceo-how" data-k="how"${open.has('how') ? ' open' : ''}><summary>How your top three are chosen</summary><p class="dc-n">From the records only: how soon each is due, whether it moves the platform launch or one of its revenue routes (subscriptions, institutional licences, AUTONUITY Access), whether only you can do it, and late actions from decisions you approved. Profit per item isn’t recorded yet, so it can’t be weighed. These are recommendations: they decide nothing.</p></details>`;
  }
  document.addEventListener('DOMContentLoaded', draw);
  setTimeout(draw, 500);
  setInterval(() => { const b = document.querySelector('[data-ceo]'); if (b && !b.contains(document.activeElement)) draw(); }, 60000);
  window.HQCeo = { draw };
})();
