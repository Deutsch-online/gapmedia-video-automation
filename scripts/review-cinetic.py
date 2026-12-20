"""CPU-only Cinetic review of a checked master; never edit media or request generation."""
import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
GATES=('genuine_motion','German_audio','bilingual_subtitles','audio_conditioned_lips','no_slow_motion')

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_installer():
    spec=importlib.util.spec_from_file_location('install_cinetic',ROOT/'scripts/install-cinetic.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def approved(master):
    master=Path(master).resolve(strict=True)
    qpath=master.parent/'quality.json';q=json.loads(qpath.read_text())
    if q.get('duration') not in (45,60,65) or q.get('platform') or q.get('preview') or any(part.startswith('preview-') for part in master.parts) or not all(q.get(k) is True for k in GATES):
        raise ValueError('Cinetic review needs the checked non-preview master')
    return master,qpath,q

def valid_outputs(folder,summary):
    for rel,expected in summary.get('files',{}).items():
        p=Path(rel)
        if p.is_absolute() or '..' in p.parts or '\\' in rel:return False
        file=folder/p
        if file.is_symlink() or not file.is_file() or sha(file)!=expected:return False
    return bool(summary.get('files'))

def export_review(master,*,install_tools=False):
    master,qpath,q=approved(master)
    installer=load_installer();manifest=installer.manifest_for(ROOT)
    source=sha(master);quality=sha(qpath)
    identity=hashlib.sha256((source+quality+manifest['revision']).encode()).hexdigest()[:16]
    folder=master.parent/'cinetic-review'/identity;receipt=folder/'summary.json'
    if folder.exists():
        if not receipt.is_file():raise ValueError('Partial Cinetic review exists; preserve it for inspection')
        result=json.loads(receipt.read_text())
        if result.get('source_sha256')!=source or result.get('quality_sha256')!=quality or not valid_outputs(folder,result):
            raise ValueError('Cinetic review bundle changed; refusing to overwrite')
        return result
    # Download only the publicly pinned tool source, only when explicitly requested.
    installed=installer.install(ROOT,check=not install_tools)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(master)],text=True))
    video=next(x for x in probe['streams'] if x['codec_type']=='video')
    if (video['width'],video['height'])!=(1080,1920) or not any(x['codec_type']=='audio' for x in probe['streams']) or abs(float(probe['format']['duration'])-q['duration'])>.05:
        raise ValueError('Actual media does not match the project master contract')
    folder.mkdir(parents=True)
    script=ROOT/'.agents/skills/cinetic-studio/scripts/review.py'
    arguments=[sys.executable,str(script),str(master),'--out',str(folder),'--seconds',str(q['duration']),
               '--fps','30','--size','1080x1920','--width','144','--radius','2','--html',
               '--at',*[str(i+2.5) for i in range(0,int(q['duration']),5)]]
    result=subprocess.run(arguments,capture_output=True,text=True,timeout=180)
    (folder/'tool-output.txt').write_text((result.stdout+'\n'+result.stderr)[:200000])
    report_path=folder/'report.json'
    if result.returncode not in (0,1) or not report_path.is_file():
        raise RuntimeError('Cinetic review failed; checked master retained: '+result.stderr[-300:])
    report=json.loads(report_path.read_text())
    if sha(master)!=source or sha(qpath)!=quality:raise RuntimeError('Media changed during review; review is not reusable')
    files={p.relative_to(folder).as_posix():sha(p) for p in sorted(folder.rglob('*')) if p.is_file()}
    summary={'status':'complete-with-observations' if report.get('errors') else 'complete',
        'source_sha256':source,'quality_sha256':quality,'cinetic_revision':manifest['revision'],
        'generation_calls':0,'hf_generation_calls':0,'automatic_upload':False,'original_media_unchanged':True,
        'manual_review_required':True,'semantic_quality_verified':False,'lip_sync_verified_by_cinetic':False,
        'virality_prediction':None,'upstream_errors':report.get('errors',[]),
        'low_motion_runs':report.get('inspect',{}).get('low_motion_runs',[]),
        'audio':report.get('audio',{}),'files':files,'review_index':str(folder/'index.html')}
    receipt.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    return summary

def latest(root):
    candidates=[]
    for qpath in Path(root).rglob('quality.json'):
        for movie in qpath.parent.glob('*.mp4'):
            try:approved(movie)
            except (ValueError,KeyError,OSError,json.JSONDecodeError):continue
            candidates.append(movie)
    if not candidates:raise FileNotFoundError('No checked master was produced by this run')
    return max(candidates,key=lambda p:p.stat().st_mtime_ns)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('master',type=Path,nargs='?');parser.add_argument('--latest',type=Path);parser.add_argument('--install',action='store_true');parser.add_argument('--skip-empty',action='store_true');a=parser.parse_args()
    if bool(a.master)==bool(a.latest):parser.error('Supply one master or --latest directory')
    try:master=a.master or latest(a.latest)
    except FileNotFoundError:
        if a.skip_empty and a.latest:
            print(json.dumps({'status':'skipped-no-checked-master','hf_generation_calls':0}));raise SystemExit(0)
        raise
    result=export_review(master,install_tools=a.install)
    print(json.dumps({k:result[k] for k in ('status','review_index','hf_generation_calls','manual_review_required')}))
