import json,sys,tempfile,hashlib,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'ai-cast'))
from cinematic_prebuilt import materialize
class PrebuiltTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.source=self.root/'public/ai-cast/prebuilt/a.png';self.source.parent.mkdir(parents=True);Image.new('RGB',(16,24)).save(self.source)
  (self.root/'ai-cast').mkdir();self.entry={'story_id':'s','keyframe_group':'g','reviewed':True,'file':self.source.relative_to(self.root).as_posix(),'sha256':hashlib.sha256(self.source.read_bytes()).hexdigest(),'prompt_sha256':hashlib.sha256(b'prompt').hexdigest(),'authoring_provider':'separate image authoring'}
  self.registry=self.root/'ai-cast/prebuilt-keyframes.json';self.save();self.target=self.root/'cache/00.png';self.plan={'story_id':'s'};self.scene={'keyframe_group':'g'};self.mock=patch('cinematic_design.still_prompt',return_value='prompt');self.mock.start();self.addCleanup(self.mock.stop)
 def save(self):self.registry.write_text(json.dumps({'version':1,'frames':[self.entry]}))
 def run_import(self):return materialize(self.plan,self.scene,self.target,'sig',root=self.root)
 def test_valid_import_and_preserve_existing(self):
  self.assertTrue(self.run_import());self.assertEqual(self.target.read_bytes(),self.source.read_bytes());self.assertEqual(self.target.with_suffix('.sig').read_text(),'sig')
  audit=json.loads(self.target.with_suffix('.prebuilt.json').read_text());self.assertEqual(audit['hf_generation_calls'],0);self.assertFalse(audit['generated_by_daily_hf_pipeline']);self.assertFalse(self.run_import())
 def test_tamper_and_prompt_change_fail_before_import(self):
  self.source.write_bytes(b'changed')
  with self.assertRaises(ValueError):self.run_import()
  self.entry['prompt_sha256']='wrong';self.save()
  with self.assertRaises(ValueError):self.run_import()
  self.assertFalse(self.target.exists())
 def test_refuse_path_escape_and_orphan_video(self):
  self.entry['file']='../outside.png';self.save()
  with self.assertRaises(ValueError):self.run_import()
  self.target.parent.mkdir();self.target.with_suffix('.mp4').write_bytes(b'signed video')
  with self.assertRaises(ValueError):self.run_import()
  self.assertEqual(self.target.with_suffix('.mp4').read_bytes(),b'signed video')
if __name__=='__main__':unittest.main()
