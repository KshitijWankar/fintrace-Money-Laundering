const KEY='fintrace.workspace.v3';
let db, online=false, session=null;
try { session=JSON.parse(sessionStorage.getItem('fintrace.session')||'null'); } catch { /* Reauthenticate if storage is unavailable. */ }
export const runtime={get online(){return online},get session(){return session},health:null};
export class ApiError extends Error { constructor(message,status,details){super(message);this.status=status;this.details=details;} }
export async function request(path,method='GET',body) {
  let response;
  try { response=await fetch(`/api/v1${path}`,{method,headers:{'Content-Type':'application/json',...(session?.token?{Authorization:`Bearer ${session.token}`}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(6000)}); }
  catch { throw new ApiError('The server could not be reached. Nothing was confirmed. Retry when the connection is restored.',0); }
  const data=await response.json().catch(()=>null);
  if(!response.ok){const detail=data?.detail;throw new ApiError(typeof detail==='string'?detail:detail?.message||`Request failed (${response.status}).`,response.status,detail);}
  return data;
}
function persist(next) {
  // Commit storage before changing visible state; failed quota writes remain failures.
  localStorage.setItem(KEY,JSON.stringify(next));db=next;
}
function reloadLocal(){const saved=localStorage.getItem(KEY);if(saved)db=JSON.parse(saved);}
function localChange(fn) {
  const commit=()=>{reloadLocal();const next=structuredClone(db);const result=fn(next);persist(next);return result;};
  // Serialize writes across tabs where Web Locks is available (localhost/HTTPS).
  return navigator.locks?navigator.locks.request(KEY,commit):commit();
}
function localCase(data,id){const c=data.cases.find(c=>c.id===id);if(!c)throw new Error('Case not found');return c;}
function log(data,id,action,detail){data.activity.unshift({case_id:id,actor:session?.name||'A. Mehta',action,detail,timestamp:new Date().toISOString()});}
function authorized(review=false){if(!session)throw new ApiError('Choose a workspace identity first.',401);if(review&&session.role!=='reviewer')throw new ApiError('Reviewer role required.',403);}
export async function initialize() {
  try {const response=await fetch('/api/v1/system/health-topology',{signal:AbortSignal.timeout(1500)});if(response.ok){const health=await response.json();if(health.mode==='demo'){online=true;runtime.health=health;}}}catch{/* Static hosting uses explicitly local demo storage. */}
  if(!online){
    try {db=JSON.parse(localStorage.getItem(KEY)||'null');}catch{db=null;}
    if(!db){const response=await fetch('assets/demo-alerts.json');if(!response.ok)throw new Error('Demo fixtures could not be loaded.');const cases=await response.json();const anchor=Date.now();cases.forEach(c=>{c.created_at=new Date(anchor-c.age_hours*3600000).toISOString();c.due_at=new Date(anchor+c.due_minutes*60000).toISOString();c.notes=[];});persist({cases,reports:{},activity:cases.map(c=>({case_id:c.id,actor:'System',action:'Demo case created',detail:'Synthetic fixture; not a real customer',timestamp:c.created_at}))});}
  }
  if(!session||session.online!==online){session=null;try{sessionStorage.removeItem('fintrace.session');}catch{}}
  if(!session&&(!online||!runtime.health.password_protected))await login('analyst','');
}
export async function login(role,password) {
  const next=online?await request('/session','POST',{role,password}):{role,name:role==='reviewer'?'R. Iyer':'A. Mehta',mode:'local demo'};
  session={...next,online};try{sessionStorage.setItem('fintrace.session',JSON.stringify(session));}catch{/* Session remains memory-only. */}return session;
}
export async function cases(){if(online)return request('/alerts');reloadLocal();return structuredClone(db.cases);}
export async function detail(id){if(online)return request(`/cases/${encodeURIComponent(id)}`);reloadLocal();return {...structuredClone(localCase(db,id)),activity:structuredClone(db.activity.filter(a=>a.case_id===id))};}
export async function act(id,action,reason='') {
  authorized(action==='hold');if(online)return request(`/cases/${encodeURIComponent(id)}/actions`,'POST',{action,reason});
  return localChange(data=>{const c=localCase(data,id);if(c.status.startsWith('CLOSED')&&action!=='note')throw new Error('This case is closed. Only notes can be added.');if(['note','hold','dismiss','escalate','request-edd'].includes(action)&&reason.trim().length<8)throw new Error('Record at least 8 characters explaining the action.');
    const labels={assign:'Assigned',start:'Investigation started',escalate:'Escalated',dismiss:'Closed as false positive',note:'Investigator note',hold:'Simulated hold recorded','request-edd':'Demo EDD request recorded'};
    if(!labels[action])throw new Error('Unknown action');if(action==='assign')c.owner=session.name;if(action==='start')c.status='INVESTIGATING';if(action==='escalate')c.status='ESCALATED';if(action==='dismiss')c.status='CLOSED_FP';if(action==='hold')c.simulated_hold=true;if(action==='request-edd')c.edd_pending=true;if(action==='note')c.notes.push({text:reason.trim(),actor:session.name,timestamp:new Date().toISOString()});log(data,id,labels[action],reason||labels[action]);return {case:structuredClone(c),message:labels[action]};});
}
export async function getReport(id){if(online)return request(`/reports/${encodeURIComponent(id)}`);reloadLocal();const c=localCase(db,id);return structuredClone(db.reports[id]||{case_id:id,subject:c.customer,account:c.account,narrative:'',status:'DRAFT',version:0,checks:[],updated_at:null});}
export async function saveReport(id,narrative,version){authorized();if(online)return request(`/reports/${encodeURIComponent(id)}`,'PUT',{narrative,version});return localChange(data=>{const c=localCase(data,id);const old=data.reports[id];if((old?.version||0)!==version)throw new Error('Draft changed. Reload before saving.');if(old?.status==='SIMULATED_SUBMISSION')throw new Error('Submitted demo reports are read-only');const r={case_id:id,subject:c.customer,account:c.account,narrative,status:'DRAFT',version:version+1,checks:[],updated_at:new Date().toISOString()};data.reports[id]=r;log(data,id,'Report draft saved',`Version ${r.version}`);return structuredClone(r);});}
export function checks(r,c){return [{field:'subject',ok:r.subject===c.customer,message:'Subject matches selected case'},{field:'account',ok:r.account===c.account,message:'Account matches selected case'},{field:'narrative',ok:r.narrative.trim().length>=80,message:'Narrative contains at least 80 characters'},{field:'narrative',ok:r.narrative.includes(c.account),message:'Narrative references the subject account'}];}
export async function reportAction(id,action,version){authorized(action!=='validate');if(online)return request(`/reports/${encodeURIComponent(id)}/actions`,'POST',{action,version});return localChange(data=>{const r=data.reports[id],c=localCase(data,id);if(!r||r.version!==version)throw new Error('Save or reload the current draft before continuing.');if(r.status==='SIMULATED_SUBMISSION')throw new Error('Demo submission already recorded');const validation=checks(r,c);if(validation.some(c=>!c.ok))throw new ApiError('Draft checks failed.',422,{checks:validation});if(action==='validate'){r.status='VALIDATED';r.checks=validation;}else if(action==='review'){if(r.status!=='VALIDATED')throw new Error('Validate the saved draft first');r.status='REVIEWED';r.reviewed_by=session.name;}else if(action==='simulate-submit'){if(r.status!=='REVIEWED')throw new Error('Reviewer approval is required');r.status='SIMULATED_SUBMISSION';r.simulation_reference='DEMO-'+crypto.randomUUID().slice(0,8).toUpperCase();}else throw new Error('Unknown action');r.version++;r.updated_at=new Date().toISOString();log(data,id,'Report '+r.status.toLowerCase().replaceAll('_',' '),'Internal demo workflow only; no external transmission');return structuredClone(r);});}
export async function generateNarrative(id){authorized();if(online)return (await request(`/reports/${encodeURIComponent(id)}/generate`,'POST')).narrative;const c=localCase(db,id);return `DEMONSTRATION DRAFT — investigator review required\n\nSubject: ${c.customer}\nAccount: ${c.account}\nCase: ${c.id}\n\nThe synthetic case contains ${c.txCount} transactions with an aggregate value of ${c.amount}. The recorded detection category is ${c.typology}.\n\nRecorded indicators:\n${c.flags.map(f=>'- '+f).join('\n')}\n\nThese observations are drawn from the demo fixture, not a trained model. Verify source records and alternative explanations before further review. This draft is not a regulatory filing.`;}
export async function graphPresets(){const response=await fetch('assets/demo-graphs.json');if(!response.ok)throw new Error('Graph fixtures could not be loaded');return response.json();}
export async function inject(typology){authorized();if(online)return request('/simulator/inject-pattern','POST',{typology});const response=await fetch('assets/demo-alerts.json');if(!response.ok)throw new Error('Demo fixtures could not be loaded');const seeds=await response.json();const seed=seeds[{structuring:0,circular:1,mule:4}[typology]];if(!seed)throw new Error('Unknown pattern');return localChange(next=>{const c={...seed,id:'ALT-DEMO-'+crypto.randomUUID().slice(0,8).toUpperCase(),owner:null,status:'OPEN',notes:[],created_at:new Date().toISOString(),due_at:new Date(Date.now()+4*3600000).toISOString()};delete c.age_hours;delete c.due_minutes;next.cases.unshift(c);log(next,c.id,'Demo pattern injected','Synthetic scenario: '+typology);return structuredClone(c);});}
export const isOpen=c=>!c.status.startsWith('CLOSED');
