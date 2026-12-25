"""One isolated live 45-second visual-comedy test. Never touches production state or Telegram."""
import importlib.util,json,os
from pathlib import Path
import cinematic_native_comedy as native
import cinematic_budget as budget
import cinematic_readiness as readiness

if os.getenv('GITHUB_ACTIONS')!='true' or os.getenv('GITHUB_REF')!='refs/heads/codex/native-comedy-45s-test' or os.getenv('GITHUB_RUN_ATTEMPT')!='1' or os.getenv('NATIVE_COMEDY_VALIDATION')!='on':
    raise SystemExit('One-shot validation only on the dedicated feature branch; no replay')
if os.getenv('PAID_FALLBACK')!='off' or not os.getenv('HF_TOKEN'):
    raise RuntimeError('No verified included-only credential; no GPU')
spec=importlib.util.spec_from_file_location('series',Path(__file__).with_name('cinematic-series.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
config=m.load_json(m.CONFIG);state=m.load_json(m.STATE)
if state.get('pending') or state.get('next_episode')!=47:
    raise RuntimeError('Expected idle next-episode 47 snapshot; test never substitutes live pending work')
plan=m.make_plan(state);m.validate_plan(plan,47,state['history'],config)
# This isolated validation does not fetch private social analytics or make claims
# about audience results. The production entry point retains daily evidence review.
review={'attempted':True,'status':'isolated-staging-test-no-audience-claims','next_test':plan['creative_review']['next_experiment']}
quota=budget.preflight();proof=readiness.prepare(plan,config,quota,review,m.narration_signature)
print(json.dumps({'test':'native-visual-comedy-45s','episode':47,'story':plan['story_id'],'required_units':proof['required_units_with_headroom'],'quota_status':quota['status'],'admitted':proof['admitted'],'paid_fallback':False,'private_telegram_sent':False}),flush=True)
if not proof['admitted']:raise RuntimeError('Verified included allowance cannot cover the full test; no GPU started')
master=native.render(plan,config)
files=m.export_platforms(master)
print('Validated complete 45-second native master and both platform exports, no Telegram send, no state writes',flush=True)
