// Only trusted templates are inserted as markup. All record text is escaped.
export const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  alert:'M12 3a6 6 0 0 0-6 6v5l-2 3h16l-2-3V9a6 6 0 0 0-6-6 M10 21h4',
  case:'M3 7h7l2-3h9v16H3z',
  graph:'M12 4v6 M5 18l7-8 7 8 M12 10H4 M12 10h8 M12 2a2 2 0 1 0 0 4a2 2 0 1 0 0-4 M5 17a2 2 0 1 0 0 4a2 2 0 1 0 0-4 M19 17a2 2 0 1 0 0 4a2 2 0 1 0 0-4',
  report:'M5 3h10l4 4v14H5z M14 3v5h5 M8 12h8 M8 16h6',
  flask:'M9 3h6 M10 3v7L4 20h16l-6-10V3 M8 15h8',
  settings:'M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8 M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2',
  search:'M10 3a7 7 0 1 0 0 14a7 7 0 1 0 0-14 M15 15l6 6',
  info:'M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20 M12 10v7 M12 6v1',
  moon:'M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11',
  menu:'M3 6h18 M3 12h18 M3 18h18',
  arrow:'M5 12h14 M13 6l6 6-6 6',
  check:'M4 12l5 5L20 6',
  clock:'M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20 M12 6v6l4 2'
};
export const icon = name => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name] || paths.report}"/></svg>`;
export function hydrateIcons(root=document) { root.querySelectorAll('[data-icon]').forEach(el => { el.innerHTML=icon(el.dataset.icon); }); }
export const badge = (text, type='neutral') => `<span class="badge ${escape(type)}">${escape(text)}</span>`;
export const statusLabel = status => ({OPEN:'Open',INVESTIGATING:'Investigating',ESCALATED:'Escalated',REVIEW:'Review',CLOSED_FP:'Closed · false positive',DRAFT:'Draft',VALIDATED:'Validated',REVIEWED:'Reviewed',SIMULATED_SUBMISSION:'Demo submission recorded'}[status] || status);
export const dateTime = value => value ? new Date(value).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}) : 'Not saved';
export function toast(message,error=false) { const node=document.createElement('div');node.className=`notification${error?' error':''}`;node.textContent=message;document.querySelector('#notifications').append(node);setTimeout(()=>node.remove(),6500); }
export function heading(title,subtitle,actions='') { return `<div class="page-heading"><div><div class="page-eyebrow">Research edition / Analyst workspace</div><h1>${escape(title)}</h1><p>${escape(subtitle)}</p></div><div class="actions">${actions}</div></div>`; }
export function empty(title,detail) { return `<div class="empty-state"><h2>${escape(title)}</h2><p>${escape(detail)}</p></div>`; }
export function download(name,data,type='application/json') { const blob=new Blob([typeof data==='string'?data:JSON.stringify(data,null,2)],{type});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000); }
