"""CPU-only review bundle with verified public Jellykit tool links; no remote API."""
import csv
import hashlib
import html
import json
import math
from pathlib import Path
import subprocess
from urllib.parse import quote

TOOLS = {
    'Video metadata': 'https://jellykit.site/tools/video-inspector/',
    'Extract more frames': 'https://jellykit.site/tools/video-frames/',
    'Inspect audio waveform': 'https://jellykit.site/tools/audio-inspector/',
    'Review a social cover': 'https://jellykit.site/tools/social-image-resizer/',
}
REQUIRED = ('genuine_motion','German_audio','bilingual_subtitles','audio_conditioned_lips','no_slow_motion')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def run(args):
    return subprocess.run([str(x) for x in args], check=True, capture_output=True, timeout=90)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def existing(bundle, identity):
    marker = bundle/'review.json'
    if not marker.is_file():
        raise ValueError('Incomplete existing review preserved; inspect before retrying')
    manifest = read(marker)
    if manifest.get('identity') != identity or not manifest.get('files'):
        raise ValueError('Review identity changed; existing files preserved')
    for name, expected in manifest['files'].items():
        path = (bundle/name).resolve()
        if not path.is_relative_to(bundle.resolve()) or not path.is_file() or sha(path) != expected:
            raise ValueError('Review file changed; preserve manual edits and inspect')
    return bundle/'index.html'


def export_review(master, plan=None):
    master = Path(master).resolve()
    plan = plan or read(master.parent/'episode.json')
    quality = read(master.parent/'quality.json')
    target = plan.get('duration_seconds')
    if target not in (45,60,65) or quality.get('duration') != target or not all(quality.get(k) is True for k in REQUIRED):
        raise ValueError('Jellykit review requires a checked full-duration master')
    if len(plan.get('scenes',[]))*5 != target:
        raise ValueError('Review scene timing does not match the master')
    identity = {'master_sha256':sha(master), 'quality_sha256':sha(master.parent/'quality.json'),
                'plan_sha256':hashlib.sha256(json.dumps(plan,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                'exporter':'jellykit-companion-v1'}
    key = hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:16]
    bundle = master.parent/'jellykit-review'/key
    if bundle.exists():
        return existing(bundle,identity)
    info = json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',master]).stdout)
    video = next(s for s in info['streams'] if s['codec_type']=='video')
    audio = next((s for s in info['streams'] if s['codec_type']=='audio'),None)
    duration = float(video.get('duration') or info['format']['duration'])
    if not math.isfinite(duration) or abs(duration-target)>.08 or not audio:
        raise ValueError('Actual media duration/audio differs from quality evidence')
    if (video['width'],video['height']) != (quality['width'],quality['height']):
        raise ValueError('Actual dimensions differ from quality evidence')
    bundle.mkdir(parents=True)
    frames = bundle/'frames';frames.mkdir()
    rows = []
    for i, scene in enumerate(plan['scenes']):
        moment = i*5+1
        image = frames/f'{i:02}.jpg'
        run(['ffmpeg','-v','error','-y','-ss',str(moment),'-i',master,'-frames:v','1','-vf','scale=360:-2','-q:v','3',image])
        rows.append({'scene':i+1,'start_seconds':i*5,'frame_seconds':moment,'speaker':scene['speaker'],
                     'de':scene['de'],'fa':scene['fa'],'frame':f'frames/{i:02}.jpg'})
    # An inspection copy only; the original master and lip-conditioning WAVs are never edited.
    run(['ffmpeg','-v','error','-y','-i',master,'-vn','-ac','1','-ar','48000','-c:a','pcm_s16le',bundle/'mix.wav'])
    with (bundle/'captions.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    caption = master.parent/'caption-design.json'
    area = read(caption).get('captions',[{}])[0].get('card') if caption.exists() else None
    if not area or len(area)!=4:
        area = None
    esc = lambda value:html.escape(str(value),quote=True)
    links = ''.join(f'<li><a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(name)}</a></li>' for name,url in TOOLS.items())
    cards = ''.join(f'<figure><img src="{row["frame"]}" alt="Scene {row["scene"]}"><figcaption>{row["scene"]} · {row["frame_seconds"]}s · {esc(row["speaker"])}<p lang="de">{esc(row["de"])}</p><p lang="fa" dir="rtl">{esc(row["fa"])}</p></figcaption></figure>' for row in rows)
    page = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
<title>{esc(plan.get('title_de','Episode'))} — Jellykit review</title>
<style>body{{font:17px system-ui;margin:24px auto;padding:0 16px;max-width:1100px;background:#111827;color:#f8fafc}}a{{color:#a5d8ff}}.shots{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}}figure{{margin:0;padding:12px;background:#1f2937;border-radius:12px}}img{{width:100%;height:auto}}p{{line-height:1.55}}audio{{max-width:100%}}</style>
<h1>{esc(plan.get('title_de','Episode'))}</h1>
<p>{video['width']} × {video['height']} · {target}s · actual FPS {esc(video.get('avg_frame_rate'))}</p>
<p><a href="../../{esc(quote(master.name))}">Open the checked master</a> · <a href="captions.csv">Bilingual captions CSV</a> · <a href="review.json">Source hashes and measurements</a></p>
<h2>Manual Jellykit tools</h2><ul>{links}</ul>
<p>Open a tool and select the master, a frame or mix.wav yourself. This bundle never transfers a file to Jellykit and does not call an API. The website describes browser-local processing; this exporter does not independently audit that claim.</p>
<p>Use inspection tools for review. Trimming, changing tempo or re-encoding a copy does not produce an approved daily master. Any edited version needs the existing checks again.</p>
<h2>Listen to the inspection mix</h2><audio controls preload="none" src="mix.wav"></audio>
<h2>One sample per five-second scene</h2><p>Inspect full headroom, hands, props and captions against phone controls. Still frames do not prove continuous lip sync or comic-action success. Open the master to watch every scene.</p><div class="shots">{cards}</div></html>'''
    (bundle/'index.html').write_text(page,encoding='utf-8')
    if sha(master) != identity['master_sha256'] or sha(master.parent/'quality.json') != identity['quality_sha256']:
        raise ValueError('Master changed during export; incomplete review preserved')
    manifest = {'version':1,'identity':identity,'tools':TOOLS,'integration':'manual-browser-companion-no-api',
                'metadata':{'width':video['width'],'height':video['height'],'duration':duration,
                            'fps':video.get('avg_frame_rate'),'audio_sample_rate':audio.get('sample_rate')},
                'caption_region':area,'lip_sync_measured':quality.get('lip_sync_measured',False),
                'face_and_hand_semantics_verified':quality.get('face_and_hand_semantics_verified',False),
                'review_status':'awaiting-human-review','automatic_upload':False,'generation_calls':0,
                'rows':rows,'files':{str(p.relative_to(bundle)):sha(p) for p in sorted(bundle.rglob('*')) if p.is_file()}}
    (bundle/'review.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return bundle/'index.html'


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('master');args=parser.parse_args()
    print(export_review(args.master))
