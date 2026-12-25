import copy,importlib.util,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'ai-cast'))
import cinematic_native_comedy as n, cinematic_readiness as readiness,cinematic_budget as budget
spec=importlib.util.spec_from_file_location('series_native_test',ROOT/'ai-cast/cinematic-series.py');series=importlib.util.module_from_spec(spec);spec.loader.exec_module(series)

class NativeTests(unittest.TestCase):
 def setUp(self):
  self.config=json.loads((ROOT/'.cinematic-series.json').read_text());self.state={'next_episode':47,'history':[]};self.plan=n.choose(self.state,self.config)
 def test_exact_contract_and_visual_bank(self):
  p=self.plan;self.assertEqual(sum(s['seconds'] for s in p['scenes']),45);self.assertEqual(len(p['scenes']),7)
  self.assertEqual(p['render_mode'],n.MODE);series.validate_plan(p,47,[],self.config)
  for i in range(47,51):
   p=n.choose({'next_episode':i,'history':self.state['history']},self.config);self.state['history'].append(p)
  self.assertEqual(len({h['story_id'] for h in self.state['history']}),4)
 def test_bad_lengths_bad_anchor_and_repeated_story_rejected(self):
  for mutate in [lambda p:p['scenes'][0].update(seconds=8),lambda p:p['scenes'][0].update(anchor_from=5),lambda p:p['scenes'][1].update(de='oops',fa='')]:
   p=copy.deepcopy(self.plan);mutate(p)
   with self.assertRaises(ValueError):n.validate(p,47,[],self.config)
  with self.assertRaises(ValueError):n.validate(self.plan,47,[self.plan],self.config)
 def test_budget_maxima_and_unverified_hold(self):
  q={'status':'verified','remaining_seconds':2400};review={'attempted':True,'status':'fixture'}
  with tempfile.TemporaryDirectory() as td,patch.object(readiness,'proof_path',return_value=Path(td)/'proof.json'),patch.object(n,'remaining',return_value=list(range(7))):
   good=readiness.prepare(self.plan,self.config,q,review,lambda _:None)
   self.assertEqual(good['required_units_with_headroom'],7*220+30);self.assertTrue(good['admitted']);self.assertFalse(good['paid_fallback'])
   bad=readiness.prepare(self.plan,self.config,{'status':'unverified'},review,lambda _:None);self.assertFalse(bad['admitted'])
 def test_mode_does_not_claim_speech_or_repeated_takes(self):
  q=dict(render_mode=n.MODE,duration=45,genuine_motion=True,bilingual_subtitles=True,speech_intentionally_absent=True,German_audio=False,audio_conditioned_lips=False,original_sound_design=True,no_slow_motion=True,distinct_native_takes=7,native_takes=[{'sha256':str(i)} for i in range(7)],frozen_seconds=0)
  self.assertTrue(n.quality_ok(q));q['audio_conditioned_lips']=True;self.assertFalse(n.quality_ok(q));q['audio_conditioned_lips']=False;q['native_takes']=[{'sha256':'same'}]*7;self.assertFalse(n.quality_ok(q))
 def test_unresolved_intent_never_replays(self):
  with tempfile.TemporaryDirectory() as td:
   cache=Path(td)/'cache';cache.mkdir();(cache/'00.intent.json').write_text('{}');provider=Mock()
   with patch.object(readiness,'assert_prepared'),patch.object(budget,'time_policy',return_value={'reserve_seconds':30}),patch.dict(os.environ,{'HF_TOKEN':'fixture','PAID_FALLBACK':'off'}):
    with self.assertRaisesRegex(RuntimeError,'Unresolved native GPU intent'):n.render(self.plan,self.config,provider=provider,cache=cache,folder=Path(td)/'out',check_source=Mock())
   provider.assert_not_called()
 def test_no_paid_or_unauthenticated_route(self):
  provider=Mock()
  with tempfile.TemporaryDirectory() as td,patch.object(readiness,'assert_prepared'),patch.object(budget,'time_policy',return_value={'reserve_seconds':30}),patch.dict(os.environ,{'HF_TOKEN':'','PAID_FALLBACK':'off'}):
   with self.assertRaisesRegex(RuntimeError,'included-only'):n.render(self.plan,self.config,provider=provider,cache=Path(td)/'cache',folder=Path(td)/'out',check_source=Mock())
  provider.assert_not_called()
 def test_provider_failure_latches_before_one_request(self):
  with tempfile.TemporaryDirectory() as td:
   cache=Path(td)/'cache';provider=Mock(side_effect=RuntimeError('remote timeout'))
   with patch.object(readiness,'assert_prepared'),patch.object(budget,'time_policy',return_value={'reserve_seconds':30}),patch.object(budget,'run_gpu',side_effect=lambda fn,reservation:fn()),patch.dict(os.environ,{'HF_TOKEN':'fixture','PAID_FALLBACK':'off'}):
    with self.assertRaisesRegex(RuntimeError,'remote timeout'):n.render(self.plan,self.config,provider=provider,cache=cache,folder=Path(td)/'out',check_source=Mock())
    self.assertTrue((cache/'00.intent.json').exists())
    with self.assertRaisesRegex(RuntimeError,'Unresolved native GPU intent'):n.render(self.plan,self.config,provider=provider,cache=cache,folder=Path(td)/'out',check_source=Mock())
    provider.assert_called_once()
 def test_legacy_plan_still_valid_and_schedule_unchanged(self):
  p=series.first_episode();series.validate_plan(p,1,[],self.config);self.assertFalse(n.active(self.config,46));self.assertEqual(self.config['daily_episodes'],1)

if __name__=='__main__':unittest.main()
