import assert from 'node:assert/strict';
import {eligible,recover} from './production-recovery.mjs';
const now=Date.parse('2026-12-02T09:00:00Z');
const state={next_episode:34,deliveries:{},attempts:{},pending:null,full_episode_admission:{required_units_with_headroom:2300}};
const config={timezone:'Europe/Berlin',daily_episodes:1,time:'07:30'};
assert.equal(eligible(state,config,[],{},2400,now),null);
assert.equal(eligible({...state,attempts:{'2026-12-02':1}},config,[],{},2400,now),'already-started');
assert.equal(eligible(state,config,[{status:'in_progress'}],{},2400,now),'active-workflow');
assert.equal(eligible({...state,pending:{status:'render-failed',render_error:{type:'TimeoutError',scene:[34,2]}}},config,[],{},2400,now),'pending-needs-review');
assert.equal(eligible(state,config,[],{},800,now),'insufficient-verified-quota');
assert.equal(eligible({...state,pending:{status:'render-failed',time_budget_blocked:true,render_error:{type:'TimeoutError',scene:[34,2]}}},config,[],{},2400,now),'pending-needs-review');
let saved={},posts=0;
const fetchImpl=async(url,options={})=>{
 if(url.endsWith('/dispatches')){posts++;assert.equal(saved.status,'dispatching');assert.equal(JSON.parse(options.body).inputs.force,'false');throw Error('unknown network outcome');}
 if(url.includes('huggingface.co'))return Response.json({current:2400});
 if(url.includes('state.json'))return Response.json({content:Buffer.from(JSON.stringify(state)).toString('base64')});
 if(url.includes('series.json'))return Response.json({content:Buffer.from(JSON.stringify(config)).toString('base64')});
 if(url.includes('/runs?'))return Response.json({workflow_runs:[]});
 throw Error('unexpected network request');
};
const options={token:'fixture',hfToken:'fixture',fetchImpl,now,load:()=>saved,save:v=>{saved={...v}}};
assert.equal((await recover(options)).status,'unknown');
assert.equal((await recover(options)).status,'dispatch-already-attempted');
assert.equal(posts,1);
console.log('Missed-start recovery respects delivery, daily count, active runs, quota, uncertain clips and unknown dispatch outcomes; no network or GPU used.');
