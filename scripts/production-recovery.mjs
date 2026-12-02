// Recover a missed daily START through the one existing workflow, never a GPU call.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const REPO='Deutsch-online/gapmedia-video-automation';
const FILE='.cache/production-recovery.json';
export function berlinClock(now){
 const parts=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Berlin',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date(now)).map(x=>[x.type,x.value]));
 return {day:`${parts.year}-${parts.month}-${parts.day}`,time:`${parts.hour}:${parts.minute}`};
}
export function eligible(state,config,runs,previous,quota,now=Date.now()){
 const {day,time}=berlinClock(now);
 if(config.timezone!=='Europe/Berlin'||config.daily_episodes!==1||time<(config.time||'07:30'))return 'outside-daily-slot';
 if(Object.keys(state.deliveries||{}).some(k=>k.split('#')[0]===day))return 'already-delivered';
 if(Object.entries(state.attempts||{}).some(([k,v])=>k.split('#')[0]===day&&(!Number.isFinite(Number(v))||Number(v)>0)))return 'already-started';
 if(runs.some(r=>r.status!=='completed'))return 'active-workflow';
 if(previous.day===day)return 'dispatch-already-attempted';
 const pending=state.pending;
 if(pending?.render_error?.scene!=null)return 'pending-needs-review';
 if(pending&&!pending.time_budget_blocked&&!(pending.status==='render-failed'&&pending.render_error?.type==='NarrationTimingError'&&pending.render_error?.scene===null))return 'pending-needs-review';
 if(state.quota_recovery?.not_before&&Date.parse(state.quota_recovery.not_before)>now)return 'waiting-provider-reset';
 const required=Math.max(510,Number(state.full_episode_admission?.required_units_with_headroom)||510);
 if(!Number.isFinite(quota)||quota<required)return 'insufficient-verified-quota';
 return null;
}
export async function recover({token,hfToken,fetchImpl=fetch,now=Date.now(),load=()=>{try{return JSON.parse(readFileSync(FILE,'utf8'));}catch{return {}}},save=value=>{mkdirSync('.cache',{recursive:true});writeFileSync(FILE,JSON.stringify(value)+'\n')}}={}){
 if(!token||!hfToken)return {status:'missing-connection'};
 const headers={authorization:'Bearer '+token,accept:'application/vnd.github+json','user-agent':'GapMedia-Production-Recovery'};
 async function get(path){const r=await fetchImpl('https://api.github.com/repos/'+REPO+path,{headers,signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error('GitHub HTTP '+r.status);return r.json();}
 try{
  const stateFile=await get('/contents/.cinematic-series-state.json?ref=main');
  const configFile=await get('/contents/.cinematic-series.json?ref=main');
  const state=JSON.parse(Buffer.from(stateFile.content,'base64').toString());
  const config=JSON.parse(Buffer.from(configFile.content,'base64').toString());
  const runs=(await get('/actions/workflows/cinematic-series.yml/runs?per_page=20')).workflow_runs||[];
  const previous=load();
  const gate=eligible(state,config,runs,previous,Number.MAX_SAFE_INTEGER,now);
  if(gate)return {status:gate};
  const response=await fetchImpl('https://huggingface.co/api/spaces/zero-gpu/quota',{headers:{authorization:'Bearer '+hfToken},signal:AbortSignal.timeout(15000)});
  if(!response.ok)return {status:'quota-unverified'};
  const quota=await response.json();
  const reason=eligible(state,config,runs,previous,typeof quota.current==='number'?quota.current:NaN,now);
  if(reason)return {status:reason};
  const intent={day:berlinClock(now).day,episode:state.next_episode,status:'dispatching',at:new Date(now).toISOString()};
  save(intent); // durable BEFORE the only mutation; unknown outcomes are never replayed.
  try{
   const r=await fetchImpl('https://api.github.com/repos/'+REPO+'/actions/workflows/cinematic-series.yml/dispatches',{method:'POST',headers:{...headers,'content-type':'application/json'},body:JSON.stringify({ref:'main',inputs:{force:'false'}}),signal:AbortSignal.timeout(15000)});
   intent.status=r.ok?'submitted':'rejected';if(!r.ok)intent.http_status=r.status;save(intent);return intent;
  }catch{intent.status='unknown';save(intent);return intent;}
 }catch{return {status:'evidence-unavailable'};}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)console.log(JSON.stringify(await recover({token:process.env.GITHUB_TOKEN,hfToken:process.env.HF_TOKEN})));
