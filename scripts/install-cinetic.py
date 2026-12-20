"""Install the exact project-pinned Cinetic Studio skill; no package manager or model API."""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath
ROOT = Path(__file__).resolve().parents[1]

def digest(data):
    return hashlib.sha256(data).hexdigest()

def manifest_for(root):
    m=json.loads((Path(root)/'tools/cinetic.lock.json').read_text())
    if m.get('version')!=1 or m.get('repository')!='Leonxlnx/cinetic' or not re.fullmatch('[0-9a-f]{40}',m.get('revision','')):
        raise ValueError('Invalid pinned Cinetic manifest')
    seen=set()
    for entry in m['files']:
        p=PurePosixPath(entry['path'])
        if p.is_absolute() or '..' in p.parts or '\\' in str(p) or str(p) in seen or not re.fullmatch('[0-9a-f]{64}',entry['sha256']):
            raise ValueError('Unsafe or duplicate Cinetic file path/hash')
        seen.add(str(p))
    if not {'SKILL.md','LICENSE.txt','scripts/review.py','assets/review.html'}<=seen:
        raise ValueError('Incomplete Cinetic skill manifest')
    return m

def checked(target, manifest):
    expected={e['path'] for e in manifest['files']}
    paths=list(target.rglob('*'))
    if any(p.is_symlink() for p in paths):return False
    actual={p.relative_to(target).as_posix() for p in paths if p.is_file() and '__pycache__' not in p.parts}
    if actual!=expected:return False
    for e in manifest['files']:
        path=target/e['path']
        if path.is_symlink() or not path.is_file() or digest(path.read_bytes())!=e['sha256']:
            return False
    return True

def install(root=ROOT, *, bundle=None, check=False):
    root=Path(root).resolve();m=manifest_for(root);target=root/'.agents/skills/cinetic-studio'
    if not target.resolve().is_relative_to(root):raise ValueError('Skill target escapes project root')
    if target.exists():
        if target.is_symlink() or not checked(target,m):
            raise ValueError('Existing Cinetic skill differs from the pin; preserve it and review before replacing')
        return {'status':'verified-existing','revision':m['revision'],'files':len(m['files']),'path':str(target),'hf_generation_calls':0}
    if check:raise FileNotFoundError('Cinetic is not installed; run scripts/install-cinetic.py')
    source=None
    if bundle:
        b=json.loads(Path(bundle).read_text())
        if b.get('repository')!=m['repository'] or b.get('revision')!=m['revision']:
            raise ValueError('Offline bundle does not match the pinned source')
        source={f['path']:f['content'].encode() for f in b['files']}
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.cinetic-download-',dir=target.parent) as temp:
        stage=Path(temp)/'cinetic-studio';stage.mkdir()
        def one(e):
            if source is not None:data=source[e['path']]
            else:
                url='https://raw.githubusercontent.com/'+m['repository']+'/'+m['revision']+'/'+m['source_directory']+'/'+e['path']
                request=urllib.request.Request(url,headers={'User-Agent':'GapMedia-Cinetic-Pinned-Installer'})
                with urllib.request.urlopen(request,timeout=20) as response:data=response.read(2*1024*1024)
            if len(data)!=e['bytes'] or digest(data)!=e['sha256']:
                raise ValueError('Pinned Cinetic source failed verification: '+e['path'])
            path=stage/e['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(one,m['files']))
        if not checked(stage,m):raise ValueError('Incomplete Cinetic installation')
        if target.exists():raise FileExistsError('Cinetic target appeared during installation; preserved')
        stage.rename(target)
    return {'status':'installed','revision':m['revision'],'files':len(m['files']),'path':str(target),'hf_generation_calls':0}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project-root',type=Path,default=ROOT);p.add_argument('--from-bundle',type=Path);p.add_argument('--check',action='store_true');a=p.parse_args()
    print(json.dumps(install(a.project_root,bundle=a.from_bundle,check=a.check)))
