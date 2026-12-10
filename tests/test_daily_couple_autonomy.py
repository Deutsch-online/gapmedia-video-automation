import copy,importlib.util,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'ai-cast'))
import cinematic_couple as c,cinematic_economy as e
spec=importlib.util.spec_from_file_location('daily_series',ROOT/'ai-cast/cinematic-series.py');series=importlib.util.module_from_spec(spec);spec.loader.exec_module(series)
class DailyAutonomyTests(unittest.TestCase):
 def setUp(self):
  self.config=json.loads((ROOT/'.cinematic-series.json').read_text());self.history=[]
  # The manually approved current episode is completed before the daily reserve is needed.
  current=json.loads((ROOT/'ai-cast/pedro-mani-sauber-vorne.json').read_text());current['episode']=39;self.history.append(current)
 def test_entire_reserve_then_free_provider_without_owner_approval(self):
  bank=json.loads((ROOT/self.config['couple_series']['daily_story_generation']['bank']).read_text())
  calls=[]
  def generated(history,settings):
   calls.append(True)
   item=copy.deepcopy(next(x for x in bank['stories'] if x['setting'] not in settings));item.update(id='brand-new-provider-story',title='Ein frischer neuer Alltag')
   item['lines']=[['Mein Wecker ist kaputt.','ساعت خراب است.'],['Er klingelt doch.','زنگ می‌زند.'],['Immer zur falschen Zeit.','همیشه وقت نادرست.'],['Wann denn genau?','چه وقت؟'],['Wenn ich schlafen will.','وقتی می‌خوابم.'],['Das ist morgens.','صبح است.'],['Morgens schlafe ich gern.','صبح خواب دوست دارم.'],['Dann stell ihn später.','بعدتر تنظیم کن.'],['Erst nach dem Feierabend?','پس بعد از کار؟']]
   item['short']=['Wecker kaputt.','Er klingelt.','Falsche Zeit.','Wann genau?','Beim Schlafen.','Am Morgen.','Ich schlafe gern.','Stell ihn später.','Nach Feierabend?']
   return item
  for episode in range(40,40+len(bank['stories'])+1):
   p=c.approved_plan(ROOT,self.config,episode,self.history,series.validate_plan,generated)
   self.assertNotIn(p['story_id'],{h['story_id'] for h in self.history});self.assertEqual(len(p['scenes']),9)
   self.assertEqual(e.report(p,self.config)['planned_image_submissions'],2)
   self.assertEqual(e.report(p,self.config)['planned_independent_video_takes'],9)
   self.history.append(p)
  self.assertEqual(len(calls),1)
 def test_current_pending_narration_exact_authored_repair(self):
  p=copy.deepcopy(self.history[0]);p.pop('timing_alternatives',None)
  repaired=series.authored_timing_repair(p,{0:4.97})
  self.assertEqual(repaired['scenes'][0]['de'],'Alles sauber!')
  self.assertEqual(p['scenes'][0]['de'],'Fertig! Rekordzeit. Alles sauber.')
  p['scenes'][0]['de']='Unrelated sentence'
  self.assertIsNone(series.authored_timing_repair(p,{0:4.97}))
 def test_daily_gate_no_longer_waits_for_exhausted_approved_script(self):
  from datetime import datetime,timezone
  state={'next_episode':40,'history':self.history,'pending':None,'deliveries':{},'attempts':{}}
  self.assertTrue(series.due(state,self.config,datetime(2026,12,11,12,tzinfo=timezone.utc))[0])
 def test_cropped_frame_cannot_add_props_or_rewrite_signed_media(self):
  bank=json.loads((ROOT/self.config['couple_series']['daily_story_generation']['bank']).read_text());p=c.compile_story(bank['stories'][0],40)
  self.assertEqual(e.derived_sources(p,self.config),{4:0})
  from PIL import Image
  with tempfile.TemporaryDirectory() as folder:
   folder=Path(folder);Image.new('RGB',(100,160),'blue').save(folder/'00.png')
   self.assertTrue(e.materialize_derived(p,self.config,folder,4,'sig'))
   self.assertFalse(e.materialize_derived(p,self.config,folder,4,'sig'))
   (folder/'04.mp4').write_bytes(b'signed motion')
   Image.new('RGB',(100,160),'red').save(folder/'00.png')
   with self.assertRaises(ValueError):e.materialize_derived(p,self.config,folder,4,'sig')
   self.assertEqual((folder/'04.mp4').read_bytes(),b'signed motion')
  p['scenes'][4]['visible_objects']=['new impossible prop']
  with self.assertRaises(ValueError):e.derived_sources(p,self.config)
if __name__=='__main__':unittest.main()
