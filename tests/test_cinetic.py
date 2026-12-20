import importlib.util,json,hashlib,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,file):
 s=importlib.util.spec_from_file_location(name,ROOT/'scripts'/file);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
installer=module('cinetic_installer','install-cinetic.py');review=module('cinetic_review','review-cinetic.py')
class InstallTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  files={'SKILL.md':'fixture skill\n','LICENSE.txt':'fixture license\n','scripts/review.py':'# fixture\n','assets/review.html':'fixture html\n'}
  entries=[{'path':p,'sha256':hashlib.sha256(c.encode()).hexdigest(),'bytes':len(c.encode())} for p,c in files.items()]
  self.manifest={'version':1,'repository':'Leonxlnx/cinetic','revision':'a'*40,'source_directory':'skills/cinetic-studio','files':entries}
  (self.root/'tools').mkdir();(self.root/'tools/cinetic.lock.json').write_text(json.dumps(self.manifest))
  self.bundle=self.root/'source.json';self.bundle.write_text(json.dumps({'repository':'Leonxlnx/cinetic','revision':'a'*40,'files':[{'path':p,'content':c} for p,c in files.items()]}))
 def test_offline_verified_install_and_reuse_without_network(self):
  with patch.object(installer.urllib.request,'urlopen',side_effect=AssertionError('No network')):
   first=installer.install(self.root,bundle=self.bundle);second=installer.install(self.root,check=True)
  self.assertEqual(first['status'],'installed');self.assertEqual(second['status'],'verified-existing');self.assertEqual(first['hf_generation_calls'],0)
 def test_modified_install_preserved_and_refused(self):
  installer.install(self.root,bundle=self.bundle);p=self.root/'.agents/skills/cinetic-studio/SKILL.md';p.write_text('user edit')
  with self.assertRaises(ValueError):installer.install(self.root,bundle=self.bundle)
  self.assertEqual(p.read_text(),'user edit')
 def test_bad_source_or_unsafe_manifest_never_installed(self):
  b=json.loads(self.bundle.read_text());b['files'][0]['content']='tampered';self.bundle.write_text(json.dumps(b))
  with self.assertRaises(ValueError):installer.install(self.root,bundle=self.bundle)
  self.assertFalse((self.root/'.agents/skills/cinetic-studio').exists())
  self.manifest['files'][0]['path']='../escape';(self.root/'tools/cinetic.lock.json').write_text(json.dumps(self.manifest))
  with self.assertRaises(ValueError):installer.install(self.root,bundle=self.bundle)
class ReviewTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.master=self.root/'master.mp4';self.master.write_bytes(b'checked-master')
  self.q={**dict.fromkeys(review.GATES,True),'duration':45};(self.root/'quality.json').write_text(json.dumps(self.q))
  self.tool=SimpleNamespace(manifest_for=lambda root:{'revision':'a'*40},install=lambda *a,**k:{})
 def test_diagnostic_bundle_cache_and_tamper_protection(self):
  def fake_run(args,**kw):
   folder=Path(args[args.index('--out')+1]);(folder/'report.json').write_text(json.dumps({'errors':['Inspect peak'],'inspect':{'low_motion_runs':[]}}));(folder/'index.html').write_text('review')
   self.assertEqual(args[args.index('--size')+1],'1080x1920');self.assertEqual(args[args.index('--seconds')+1],'45')
   return SimpleNamespace(returncode=1,stdout='report',stderr='')
  probe={'streams':[{'codec_type':'video','width':1080,'height':1920},{'codec_type':'audio'}],'format':{'duration':'45'}}
  with patch.object(review,'load_installer',return_value=self.tool),patch.object(review.subprocess,'check_output',return_value=json.dumps(probe)),patch.object(review.subprocess,'run',side_effect=fake_run) as called:
   first=review.export_review(self.master);second=review.export_review(self.master)
   self.assertEqual(called.call_count,1);self.assertEqual(first,second);self.assertEqual(first['status'],'complete-with-observations');self.assertFalse(first['semantic_quality_verified'])
   self.assertEqual(self.master.read_bytes(),b'checked-master')
   Path(first['review_index']).write_text('tampered')
   with self.assertRaises(ValueError):review.export_review(self.master)
 def test_unapproved_or_mismatched_media_never_runs_cinetic(self):
  self.q['German_audio']=False;(self.root/'quality.json').write_text(json.dumps(self.q))
  with patch.object(review,'load_installer') as load:
   with self.assertRaises(ValueError):review.export_review(self.master)
   load.assert_not_called()
if __name__=='__main__':unittest.main()
