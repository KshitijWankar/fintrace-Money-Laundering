import {escape as e,icon,badge,heading} from './ui.js';
import {patternStudy,initials} from './visuals.js';

export function renderOverview({cases,stats,due,caseLink}) {
  const active=cases.filter(c=>!c.status.startsWith('CLOSED'));
  const priority=[...active].sort((a,b)=>b.score-a.score).slice(0,4);
  const categories=Object.entries(active.reduce((groups,c)=>{
    groups[c.typology]=(groups[c.typology]||0)+1;
    return groups;
  },{})).sort((a,b)=>b[1]-a[1]).slice(0,4);
  const date=new Date().toLocaleDateString(undefined,{weekday:'long',day:'numeric',month:'long'});

  return heading('Overview','A clearer perspective on financial risk.',`<span class="workspace-date">${icon('clock')}${e(date)}</span>`)+`
    <section class="intelligence-hero" aria-label="Your investigation desk">
      <div class="hero-message">
        <div class="hero-kicker"><span></span> THE INVESTIGATION DESK</div>
        <h2>See the pattern.<br><em>Follow the proof.</em></h2>
        <p>A focused workspace for financial investigations. Turn individual alerts into a clear, documented case.</p>
        <div class="actions">
          <a class="button primary" href="#/alerts">Review priority alerts ${icon('arrow')}</a>
          <a class="text-link" href="#/graph">Explore networks ${icon('arrow')}</a>
        </div>
      </div>
      ${patternStudy()}
    </section>
    <div class="kpis" aria-label="Workspace totals">${stats}</div>
    <div class="section-intro"><h2>Where attention is needed.</h2><span>PRIORITIZED BY DEMO RISK SCORE</span></div>
    <div class="two-columns overview-ledger">
      <section class="panel overview-priority">
        <div class="panel-heading"><h2>Priority investigations</h2><a class="text-link" href="#/alerts">View all ${cases.length} ${icon('arrow')}</a></div>
        <div class="table-scroll"><table>
          <caption class="sr-only">Open synthetic cases ordered by illustrative risk score</caption>
          <thead><tr><th scope="col">Entity / Case</th><th scope="col">Risk</th><th scope="col">Owner</th><th scope="col">Due</th></tr></thead>
          <tbody>${priority.map(c=>`<tr>
            <td><div class="entity-cell"><span class="entity-avatar" aria-hidden="true">${e(initials(c.customer))}</span><div><a class="table-link" href="${caseLink(c.id)}">${e(c.customer)}</a><span class="table-sub">${e(c.id)}</span></div></div></td>
            <td>${badge(c.score+' / '+c.severity,c.severity)}</td>
            <td>${e(c.owner||'Unassigned')}</td><td>${due(c)}</td>
          </tr>`).join('')||'<tr><td colspan="4">No open investigations. Review closed cases in the alert queue.</td></tr>'}</tbody>
        </table></div>
      </section>
      <aside class="stack">
        <section class="panel">
          <div class="panel-heading"><h2>Signals in focus</h2><span class="muted mono">${active.length} OPEN</span></div>
          <div class="panel-body">${categories.map(([name,count])=>`<div class="category-item"><div class="category-heading"><span>${e(name)}</span><strong>${count.toString().padStart(2,'0')}</strong></div><div class="category-track" aria-hidden="true">${Array.from({length:12},(_,i)=>`<span class="${i<Math.ceil(count/Math.max(active.length,1)*12)?'filled':''}"></span>`).join('')}</div></div>`).join('')||'<p class="muted">No open signals.</p>'}<small class="muted">Detection categories from synthetic case fixtures.</small></div>
        </section>
        <section class="casework-note"><span>THE CASEWORK PRINCIPLE</span><h3>Evidence before<br>conclusions.</h3><p>Document the observation. Test an alternative explanation. Leave a clear decision trail.</p><a class="text-link" href="#/investigations">Continue your casework ${icon('arrow')}</a></section>
      </aside>
    </div>`;
}
