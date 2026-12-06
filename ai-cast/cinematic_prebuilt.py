"""Import reviewed, separately authored stills; never pretend they were HF generations."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def materialize(plan,scene,target,signature,*,root=None):
    root=Path(root or ROOT).resolve();registry=root/'ai-cast/prebuilt-keyframes.json'
    if not registry.exists():return False
    entries=json.loads(registry.read_text())
    if entries.get('version')!=1:raise ValueError('Unknown prebuilt-still registry')
    matches=[v for v in entries['frames'] if v['story_id']==plan.get('story_id') and v['keyframe_group']==scene.get('keyframe_group')]
    if not matches:return False
    if len(matches)!=1:raise ValueError('Ambiguous prebuilt source')
    entry=matches[0];target=Path(target)
    if target.exists():return False # Preserve any existing signed production media.
    if target.with_suffix('.mp4').exists():raise ValueError('Video exists without its source; reconcile instead of overwriting')
    from cinematic_design import still_prompt
    prompt_sha=hashlib.sha256(still_prompt(plan,scene).encode()).hexdigest()
    if entry.get('reviewed') is not True or entry.get('prompt_sha256')!=prompt_sha:
        raise ValueError('Prebuilt frame does not match the reviewed scene prompt')
    source=(root/entry['file']).resolve()
    if not source.is_relative_to(root/'public/ai-cast/prebuilt'):
        raise ValueError('Prebuilt source outside its approved asset directory')
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if digest!=entry.get('sha256'):raise ValueError('Prebuilt frame changed after review')
    from PIL import Image
    with Image.open(source) as image:
        image.verify()
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,target)
    target.with_suffix('.sig').write_text(signature)
    target.with_suffix('.prebuilt.json').write_text(json.dumps({'source':entry['file'],'sha256':digest,
        'authoring_provider':entry['authoring_provider'],'prompt_sha256':prompt_sha,'reviewed':True,
        'hf_generation_calls':0,'generated_by_daily_hf_pipeline':False,'cache_signature':signature}))
    return True
