import importlib.util,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'ai-cast'))
import cinematic_couple as c,cinematic_design as d,cinematic_staging as st
class AdultCastTests(unittest.TestCase):
 def setUp(self):
  self.config=json.loads((ROOT/'.cinematic-series.json').read_text());self.plan=json.loads((ROOT/self.config['couple_series']['approved_script']).read_text());self.plan['episode']=36
 def test_distinct_voices_and_human_prompt(self):
  self.assertEqual(len(set(c.VOICES.values())),2)
  for scene in self.plan['scenes']:
   prompt=d.still_prompt(self.plan,scene)
   self.assertIn(c.DESCRIPTIONS[scene['speaker']],prompt)
   self.assertIn('Photorealistic live-action',prompt)
   self.assertNotIn('Lina',prompt);self.assertNotIn('Rosi',prompt)
  st.validate(self.plan)
 def test_no_recycling_or_unapproved_story(self):
  with self.assertRaises(RuntimeError):c.approved_plan(ROOT,self.config,37,[self.plan],lambda *a:None)
  self.config['couple_series']['approved_stories']=[]
  with self.assertRaises(ValueError):c.approved_plan(ROOT,self.config,36,[],lambda *a:None)
 def test_isolated_refs_and_historical_reference(self):
  ref=st.reference_spec(self.config,36);self.assertEqual(set(ref['regions']),{'pedro','mani'})
  self.assertNotEqual(ref['image'],st.reference_spec(self.config,35)['image'])
  with tempfile.TemporaryDirectory() as folder:
   refs=d.speaker_references(ROOT/ref['image'],folder,ref['sha'],ref['regions'])
   self.assertEqual(set(refs),{'pedro','mani'})
   self.assertNotEqual(refs['pedro'].read_bytes(),refs['mani'].read_bytes())
if __name__=='__main__':unittest.main()
