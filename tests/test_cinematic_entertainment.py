import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ai-cast'))
spec = importlib.util.spec_from_file_location('comedy_series', ROOT / 'ai-cast/cinematic-series.py')
series = importlib.util.module_from_spec(spec)
spec.loader.exec_module(series)


class EntertainmentTests(unittest.TestCase):
    def plan(self):
        state = series.load_json(series.STATE)
        state['next_episode'] = 31
        state['pending'] = None
        state['history'] = [h for h in state['history'] if h.get('episode', 0) < 31]
        with patch.object(series, 'research_source', side_effect=AssertionError('fiction needs no research service')), \
             patch.object(series, 'beatapi_free_models', side_effect=AssertionError('authored comedy needs no model')):
            return series.make_plan(state), state

    def test_original_comedy_needs_no_lesson_or_external_provider(self):
        plan, _ = self.plan()
        self.assertEqual(plan['content_mode'], 'original-comedy')
        self.assertNotIn('language_error', plan)
        self.assertEqual(len(plan['scenes']), 9)
        self.assertEqual(plan['duration_seconds'], 45)
        self.assertIsNone(plan['research_source'])

    def test_comedy_retains_duration_staging_and_disclosure_checks(self):
        plan, state = self.plan()
        for field, value in [('duration_seconds', 40), ('fiction_disclosure', ''), ('setting_type', 'school-entrance')]:
            broken = copy.deepcopy(plan)
            broken[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                series.validate_plan(broken, 31, state['history'])

    def test_comedy_cannot_be_replayed_or_bypass_legacy_teaching_contract(self):
        plan, state = self.plan()
        config = series.load_json(series.CONFIG)
        from cinematic_story_bank import select_story
        bank = series.load_json(ROOT / 'ai-cast/lina-oma-story-bank.json')
        bank['stories'] = [p for p in bank['stories'] if p['story_id'] == plan['story_id']]
        self.assertIsNone(select_story(bank, 32, 45, None, state['history'] + [plan], config, series.validate_plan))
        config['entertainment']['enabled'] = False
        with self.assertRaises(ValueError):
            series.validate_plan(plan, 31, state['history'], config)


class FreshComedyTests(unittest.TestCase):
    def setUp(self):
        self.state = series.load_json(series.STATE)
        self.state['next_episode'] = 33
        self.state['history'] = [h for h in self.state['history'] if h.get('episode',0) < 33]
        self.config = series.load_json(series.CONFIG)
        self.bank = series.load_json(ROOT / 'ai-cast/lina-oma-story-bank.json')
        self.candidate = copy.deepcopy(next(p for p in self.bank['stories'] if p['story_id']=='lina-oma-kartoffel-kraftsport-v1'))
        self.candidate.update(episode=33, duration_seconds=45)

    def test_verified_free_story_fallback_keeps_production_validation(self):
        response = {'model':'free-fixture','choices':[{'message':{'content':json.dumps(self.candidate)}}]}
        with patch.dict(series.os.environ, {'BEATAPI_KEY':'fixture'}), \
             patch.object(series, 'beatapi_free_models', return_value=['free-fixture']), \
             patch.object(series, 'beatapi_story_request', return_value=response), \
             patch.object(series, 'report_story_attempts'), \
             patch.object(series, 'research_source', side_effect=AssertionError('original fiction needs no source')):
            plan = series.make_original_comedy(self.state, self.config, self.bank)
        self.assertEqual(plan['duration_seconds'],45)
        self.assertEqual(plan['story_provider'],'beatapi-free:free-fixture')
        self.assertEqual(plan['content_mode'],'original-comedy')


    def test_compact_response_expands_only_identical_fields_and_keeps_guards(self):
        wire = copy.deepcopy(self.candidate)
        wire['keyframes'] = {}
        for scene in wire['scenes']:
            wire['keyframes'][scene['keyframe_group']] = {k:copy.deepcopy(scene[k]) for k in ('speaker','visible_objects','framing')}
            scene['action'] = scene['object_action']
            for k in ('scene','motion','object_action','demonstration','visible_objects','framing','location_key'):
                scene.pop(k)
        expanded = series.expand_comedy_response(copy.deepcopy(wire))
        series.validate_plan(expanded,33,self.state['history'],self.config)
        self.assertEqual(expanded['scenes'][0]['object_action'],wire['scenes'][0]['action'])
        self.assertEqual(expanded['scenes'][0]['motion'],wire['scenes'][0]['action'])
        wire['keyframes'][wire['scenes'][0]['keyframe_group']]['speaker']='oma'
        with self.assertRaises(ValueError):
            series.expand_comedy_response(wire)


    def test_provider_substitution_and_invalid_staging_fail_closed(self):
        for mismatch in (True, False):
            candidate = copy.deepcopy(self.candidate)
            if not mismatch:
                candidate['scenes'][0]['demonstrated_object'] = 'absent prop'
            response = {'model':'paid-substitute' if mismatch else 'free-fixture',
                        'choices':[{'message':{'content':json.dumps(candidate)}}]}
            with self.subTest(mismatch=mismatch), \
                 patch.dict(series.os.environ, {'BEATAPI_KEY':'fixture'}), \
                 patch.object(series,'beatapi_free_models',return_value=['free-fixture']), \
                 patch.object(series,'beatapi_story_request',return_value=response), \
                 patch.object(series,'report_story_attempts'), self.assertRaises(RuntimeError):
                series.make_original_comedy(self.state,self.config,self.bank)


class AuthoredTimingRepairTests(unittest.TestCase):
    def plan(self):
        from cinematic_story_bank import select_story
        config = series.load_json(series.CONFIG)
        state = series.load_json(series.STATE)
        history = [h for h in state['history'] if h.get('episode',0)<34]
        bank = series.load_json(ROOT/'ai-cast/lina-oma-story-bank.json')
        return select_story(bank,34,45,None,history,config,series.validate_plan), history, config

    def test_exact_authored_repair_is_measured_before_persist_without_model(self):
        import tempfile
        plan, history, config = self.plan()
        original = copy.deepcopy(plan)
        def measure(scene, audio, **kwargs):
            audio.write_bytes(b'fixture-audio')
            audio.with_suffix('.audio.sig').write_text(series.narration_signature(scene,episode=34))
            return 4.63 if scene['de']==original['scenes'][8]['de'] else 3.0
        saved=[]
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(series,'measured_narration',side_effect=measure), \
             patch.object(series,'seconds',return_value=3.0), \
             patch.object(series,'beatapi_free_models',side_effect=AssertionError('no external model needed')):
            series.prepare_narration(plan,tmp,config,history,persist=lambda p:saved.append(copy.deepcopy(p)))
        self.assertEqual(len(saved),1)
        self.assertEqual(plan['scenes'][8]['de'],'Zwei Gabeln. Wir teilen!')
        self.assertEqual(plan['scenes'][:8],original['scenes'][:8])
        for key in original['scenes'][8]:
            if key not in ('de','fa'):
                self.assertEqual(plan['scenes'][8][key],original['scenes'][8][key])

    def test_unmatched_text_or_short_silence_cannot_use_authored_repair(self):
        plan,_,_=self.plan()
        self.assertIsNone(series.authored_timing_repair(plan,{8:0.1}))
        plan['scenes'][8]['de']='A different signed line'
        self.assertIsNone(series.authored_timing_repair(plan,{8:4.63}))

    def test_existing_clip_is_never_reworded(self):
        import tempfile
        plan,history,config=self.plan()
        original=copy.deepcopy(plan)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'08.mp4').write_bytes(b'existing-signed-clip')
            with patch.object(series,'measured_narration',side_effect=lambda scene,audio,**kwargs:4.63 if scene['de']==original['scenes'][8]['de'] else 3.0), self.assertRaisesRegex(series.NarrationTimingError,'Cached video exists'):
                series.prepare_narration(plan,tmp,config,history)
        self.assertEqual(plan,original)


if __name__ == '__main__':
    unittest.main()
