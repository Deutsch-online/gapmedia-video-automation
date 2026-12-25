"""Owner-selected 45-second visual comedy. Native moving takes, no faux lip-sync.

This mode is separate from the legacy spoken-scene contract. It never uses paid
or anonymous GPU routes, and retains the existing private delivery ledger.
"""
import hashlib,json,math,os,random,re,subprocess,urllib.request,wave
from array import array
from pathlib import Path

MODE='native-visual-comedy-v1'
SPACE='Upsampler/wan-2-2-5b-video'
SOURCE_URL='https://huggingface.co/spaces/Upsampler/wan-2-2-5b-video/raw/main/app.py'
SOURCE_SHA='d6a0deb9b9017c5368b8bdaf16bd7150aa8587a599a01b63029742a2566a577d'
RESERVATION=220 # published 110 GPU-second ceiling × conservative 2× quota units
DURATIONS=(5,6,6,7,7,7,7)
WIDTH,HEIGHT,FPS=576,1024,24
ROLES={'pedro','mani','object'}
FRAMINGS={'wide','medium','close'}
SOUNDS={'room','rain','rustle','thud','click','squeak','reveal','reaction'}
NEG='cartoon, illustration, 3D rendering, title, subtitles, watermark, text, frozen still, extra fingers, deformed hands, distorted face, camera shake, impossible physics'
APPEARANCE={
 'pedro':'Fictional 29-year-old adult man, olive skin, short wavy dark brown hair, neat stubble, brown eyes, navy overshirt over a cream tee, natural adult proportions.',
 'mani':'Fictional 28-year-old adult woman, fair skin, shoulder-length dark blonde hair, brown-green eyes, forest green knit sweater, natural adult proportions.',
 'object':'A close object insert; only the relevant real hands or props appear, no face.'}


def active(config,episode):
    p=config.get('native_visual_comedy',{})
    return p.get('enabled') is True and episode>=p.get('from_episode',10**9)

def is_plan(plan):return plan.get('render_mode')==MODE

def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def file_sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');tmp.replace(path)
def read(path,default=None):
    try:return json.loads(Path(path).read_text())
    except (OSError,ValueError):return default

def validate(plan,episode,history,config):
    if not active(config,episode) or not is_plan(plan):raise ValueError('Native mode is not enabled for this episode')
    if config.get('target_seconds')!=45 or plan.get('episode')!=episode or plan.get('duration_seconds')!=45:
        raise ValueError('Native comedy must retain its exact 45-second contract')
    if plan.get('cast_profile')!='pedro-mani-human-v1' or plan.get('content_mode')!='original-comedy' or plan.get('fiction_disclosure')!='Fiktive Comedy. Originalfiguren.':
        raise ValueError('Only original fictional adult comedy is allowed')
    slug=plan.get('story_id','')
    if not re.fullmatch(r'[a-z0-9-]{10,100}',slug) or any(h.get('story_id')==slug for h in history):raise ValueError('Missing or repeated story identity')
    for key in ('title_de','title_fa','summary','cliffhanger','location_description','setting_type','visual_hook','visual_payoff'):
        if not isinstance(plan.get(key),str) or not plan[key].strip():raise ValueError('Missing story field '+key)
    if any(h.get('title_de','').casefold()==plan['title_de'].casefold() for h in history):raise ValueError('Repeated title')
    if plan['setting_type'] in {h.get('setting_type') for h in history[-2:]}:raise ValueError('Repeated recent location')
    if not re.search(r'[\u0600-\u06ff]',plan['title_fa']):raise ValueError('Dari title missing')
    shots=plan.get('scenes',[])
    if tuple(s.get('seconds') for s in shots)!=DURATIONS:raise ValueError('Exactly seven varied native takes totaling 45 seconds')
    if not {'pedro','mani','object'} <= {s.get('role') for s in shots}:raise ValueError('Require both adults and a close practical insert')
    if {s.get('framing') for s in shots}!=FRAMINGS:raise ValueError('Require wide action, medium reaction and close object framing')
    seen=set();caption_count=0
    for i,s in enumerate(shots):
        if s['role'] not in ROLES or s['framing'] not in FRAMINGS or s.get('sound') not in SOUNDS:raise ValueError('Invalid native shot')
        action=s.get('action','')
        if not isinstance(action,str) or not 35<=len(action)<=520 or action in seen:raise ValueError('Each shot needs distinct concrete physical action')
        seen.add(action)
        de,fa=s.get('de',''),s.get('fa','')
        if bool(de)!=bool(fa) or any(x in (de+fa) for x in ('\n','\r','{','}','\\')) or len(de)>75 or len(fa)>75:raise ValueError('Invalid concise bilingual caption')
        if de:
            if not re.search(r'[\u0600-\u06ff]',fa) or len(de.split())>11:raise ValueError('Dari and short German captions required')
            caption_count+=1
        anchor=s.get('anchor_from')
        if anchor is not None and (type(anchor)!=int or not 0<=anchor<i or shots[anchor]['role']!=s['role'] or s['role']=='object'):
            raise ValueError('Continuity reference must come from an earlier same-actor take')
    if not 3<=caption_count<=5:raise ValueError('Visual comedy has 3–5 useful captions, not lines for every shot')
    if not shots[0].get('de') or not shots[-1].get('de'):raise ValueError('Opening and payoff require concise captions')
    if shots[0]['role']=='mani' or shots[-1]['role']=='mani':raise ValueError('The opening and payoff should center on the same practical joke')
    review=plan.get('creative_review',{})
    if not review.get('next_experiment'):raise ValueError('Missing single creative experiment')
    return plan

def compile_item(item,episode):
    return {**item,'episode':episode,'render_mode':MODE,'cast_profile':'pedro-mani-human-v1','series_name':'Pedro & Mani',
       'series_version':'wg-alltag-v1','content_mode':'original-comedy','content_basis':'everyday-reenactment','mood':'comic',
       'fiction_disclosure':'Fiktive Comedy. Originalfiguren.','duration_seconds':45,'cliffhanger':'Complete original visual comedy; next episode is a fresh situation.',
       'creative_review':{'previous_weakness_addressed':'Replace repetitive speaking portraits with a visible hook, object close-ups, physical action, natural reaction and payoff.',
        'visible_comic_action':item['visual_hook']+' '+item['visual_payoff'],
        'next_experiment':'Test whether visible physical humor with restrained captions improves matched-age completion and shares; no causal claim.'}}

def choose(state,config,generate=None):
    bank=json.loads(Path(config['native_visual_comedy']['bank']).read_text())
    for item in bank['stories']:
        try:return validate(compile_item(item,state['next_episode']),state['next_episode'],state['history'],config)
        except ValueError:continue
    if generate is None:raise RuntimeError('Native visual story bank exhausted; no verified free text route')
    item=generate(state,config)
    return validate(compile_item(item,state['next_episode']),state['next_episode'],state['history'],config)

def cache_path(plan):return Path('renders/cinematic-series-cache')/f"e{plan['episode']:04}-{MODE}"
def shot_signature(plan,index,anchor_sha=None):
    s=plan['scenes'][index]
    return digest({'mode':MODE,'space':SPACE,'source_sha':SOURCE_SHA,'plan':digest(plan),'scene':s,'seed':plan['episode']*1009+index*11,'anchor':anchor_sha})

def call(cmd,**kwargs):return subprocess.run([str(x) for x in cmd],check=True,**kwargs)
def probe(path):return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)]))

def verify_native(path,sec):
    info=probe(path);v=next(x for x in info['streams'] if x['codec_type']=='video')
    if v['codec_name']!='h264' or v['width']!=WIDTH or v['height']!=HEIGHT or v['avg_frame_rate']!='24/1' or float(info['format']['duration'])<sec-.001:
        raise RuntimeError('Native source duration, dimensions, format or frame rate failed')
    # Detect long essentially frozen intervals, including a final frozen tail.
    proc=call(['ffmpeg','-hide_banner','-i',path,'-vf','freezedetect=n=-45dB:d=1.5','-an','-f','null','-'],capture_output=True,text=True)
    start=None;frozen=0.0
    for kind,value in re.findall(r'freeze_(start|end): ([\d.]+)',proc.stderr):
        if kind=='start':start=float(value)
        elif start is not None:frozen+=max(0,float(value)-start);start=None
    if start is not None:frozen+=max(0,sec-start)
    if frozen>sec*.25:raise RuntimeError('Native take contains excessive frozen footage')
    return {'native_width':WIDTH,'native_height':HEIGHT,'native_fps':FPS,'frozen_seconds':round(frozen,3),'sha256':file_sha(path)}

def anchor_file(plan,index,cache):
    prev=plan['scenes'][index].get('anchor_from')
    if prev is None:return None
    prevvideo=cache/f'{prev:02}.mp4'
    if not prevvideo.exists():return None
    target=cache/f'{index:02}.anchor.png'
    # Use last usable native frame, never a synthetic replacement.
    call(['ffmpeg','-y','-v','error','-ss',str(plan['scenes'][prev]['seconds']-.25),'-i',prevvideo,'-frames:v','1',target])
    if not target.is_file():raise RuntimeError('Continuity frame missing')
    return target

def cached(plan,index,cache):
    path=cache/f'{index:02}.mp4';receipt=read(cache/f'{index:02}.clip.json',{})
    anchor=plan['scenes'][index].get('anchor_from');anchor_sha=None
    if anchor is not None:
        af=cache/f'{index:02}.anchor.png'
        if not af.is_file() or not cached(plan,anchor,cache):return False
        anchor_sha=file_sha(af)
    return path.is_file() and receipt.get('signature')==shot_signature(plan,index,anchor_sha) and receipt.get('sha256')==file_sha(path)

def remaining(plan,cache=None):
    cache=Path(cache or cache_path(plan));return [i for i in range(len(DURATIONS)) if not cached(plan,i,cache)]

def verify_provider():
    # Pin the live public Space contract and maximum; a changed upstream must be reviewed.
    with urllib.request.urlopen(SOURCE_URL,timeout=25) as r:data=r.read(100000)
    if hashlib.sha256(data).hexdigest()!=SOURCE_SHA:raise RuntimeError('Native Space source changed; reverify endpoint and quota ceiling before GPU')

def request_one(plan,index,anchor):
    import build
    from gradio_client import handle_file
    s=plan['scenes'][index];prompt=('Photoreal live-action comedy, vertical, natural real skin, cinematic daylight. '+plan['location_description']+' '+APPEARANCE[s['role']]+' '+s['framing']+' framing. '+s['action']+' Physically plausible natural-speed action; no speaking, no text, no graphics.')
    # One authorized call only. A timeout is not permission for a fresh GPU request.
    result=build.client(SPACE).predict(input_image=handle_file(str(anchor)) if anchor else None,prompt=prompt,
       height=HEIGHT,width=WIDTH,negative_prompt=NEG,duration_seconds=s['seconds']+.25,
       guidance_scale=0,steps=5,seed=plan['episode']*1009+index*11,randomize_seed=False,api_name='/generate_video')
    value=result[0] if isinstance(result,(tuple,list)) else result
    while isinstance(value,dict):value=value.get('video') or value.get('path') or value.get('value')
    if not isinstance(value,str) or not Path(value).is_file():raise RuntimeError('Native provider did not return a local playable video')
    return Path(value)


def captions(plan,path):
    head='''[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\nWrapStyle: 2\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\nStyle: DE,DejaVu Sans,55,&H00FFFFFF,&H000000FF,&H00141822,&H90000000,-1,0,0,0,100,100,0,0,1,3.8,1.8,5,45,45,100,1\nStyle: FA,Noto Sans Arabic,80,&H00D5FFF6,&H000000FF,&H00141822,&H90000000,-1,0,0,0,100,100,0,0,1,3.8,1.8,5,45,45,100,1\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'''
    def stamp(n):return f'0:{int(n)//60:02}:{n%60:05.2f}'
    cursor=0;events=[]
    for s in plan['scenes']:
        if s.get('de'):
            a,b=stamp(cursor+.25),stamp(cursor+s['seconds']-.2)
            # Object inserts place text away from lower hands/props, human shots keep face clear.
            y=250 if s['role']=='object' else 1500
            for layer,style,line,yp in [(0,'DE',s['de'],y),(1,'FA',s['fa'],y+80)]:
                events.append(f'Dialogue: {layer},{a},{b},{style},,0,0,0,,{{\\pos(520,{yp})}}{line}')
        cursor+=s['seconds']
    Path(path).write_text(head+'\n'.join(events)+'\n',encoding='utf-8')


def soundtrack(plan,path):
    """Original, restrained procedural ambience and timed foley. No external song."""
    rate=48000;dur=45;count=rate*dur;rng=random.Random(9217+plan['episode']);sound=array('h')
    accents=[];cursor=0
    for s in plan['scenes']:
        tag=s['sound'];freq={'thud':105,'click':470,'squeak':610,'reveal':320,'reaction':240,'rustle':180,'rain':210,'room':140}[tag]
        if tag in ('reveal','reaction','thud','click','squeak'):
            for k,ratio in enumerate((1,1.49,2.01) if tag=='reveal' else (1,1.33)):
                accents.append((int((cursor+.16+k*.16)*rate),freq*ratio,.27 if tag=='reveal' else .18))
        cursor+=s['seconds']
    low_l=low_r=0.0;idx=0;active_notes=[]
    for i in range(count):
        while idx<len(accents) and accents[idx][0]<=i:active_notes.append(accents[idx]);idx+=1
        low_l=.97*low_l+.03*rng.uniform(-1,1);low_r=.97*low_r+.03*rng.uniform(-1,1)
        rain=plan['setting_type']=='park-path';base=.025 if rain else .009
        l=base*(rng.uniform(-1,1)+low_l);r=base*(rng.uniform(-1,1)+low_r)
        keep=[]
        for start,f,a in active_notes:
            t=(i-start)/rate
            if t<.45:
                env=(1-math.exp(-t/.003))*math.exp(-t/.075)
                v=a*env*(math.sin(2*math.pi*f*t)+.18*math.sin(4*math.pi*f*t+.4));l+=v*.78;r+=v*.70;keep.append((start,f,a))
        active_notes=keep;fade=min(1,i/1200,(count-i)/1200)
        sound.extend((int(32767*fade*math.tanh(l)),int(32767*fade*math.tanh(r))))
    with wave.open(str(path),'wb') as w:w.setparams((2,2,rate,0,'NONE','not compressed'));w.writeframes(sound.tobytes())


def render(plan,config,before_gpu=None,provider=request_one,cache=None,folder=None,check_source=verify_provider):
    import cinematic_budget as budget
    from cinematic_readiness import assert_prepared
    assert_prepared(plan,config)
    if not budget.time_policy() or not os.getenv('HF_TOKEN') or os.getenv('PAID_FALLBACK') not in (None,'off'):
        raise RuntimeError('quota: native production requires authenticated included-only policy')
    cache=Path(cache or cache_path(plan));folder=Path(folder or Path('renders/cinematic-series')/f"e{plan['episode']:04}-{MODE}")
    cache.mkdir(parents=True,exist_ok=True);folder.mkdir(parents=True,exist_ok=True);save(folder/'episode.json',plan)
    if remaining(plan,cache):check_source()
    proofs=[];parts=[];seen=set()
    for i,s in enumerate(plan['scenes']):
        target=cache/f'{i:02}.mp4';record=cache/f'{i:02}.clip.json';intent=cache/f'{i:02}.intent.json'
        if not cached(plan,i,cache):
            if intent.exists():raise RuntimeError('Unresolved native GPU intent; no automatic replay of this take')
            anchor=anchor_file(plan,i,cache)
            if s.get('anchor_from') is not None and anchor is None:raise RuntimeError('Required actor continuity frame missing')
            sig=shot_signature(plan,i,file_sha(anchor) if anchor else None)
            budget.set_scene(plan['episode'],i)
            def submit():
                if before_gpu:before_gpu()
                save(intent,{'signature':sig,'status':'dispatching','maximum_units':RESERVATION})
                source=provider(plan,i,anchor)
                import shutil;tmp=target.with_suffix('.new.mp4');shutil.copyfile(source,tmp);proof=verify_native(tmp,s['seconds']);tmp.replace(target)
                save(record,{'signature':sig,**proof});intent.unlink();return proof
            budget.run_gpu(submit,RESERVATION)
        proof=verify_native(target,s['seconds']);proof['scene']=i+1
        if proof['sha256'] in seen:raise RuntimeError('Native clip repeated; no loop or reused take')
        seen.add(proof['sha256']);proofs.append(proof)
        part=folder/f'part-{i:02}.mp4';call(['ffmpeg','-y','-v','error','-i',target,'-an','-vf','scale=1080:1920:flags=lanczos,setsar=1,eq=saturation=0.87:contrast=1.015,unsharp=5:5:0.2',
           '-r','24','-frames:v',str(s['seconds']*24),'-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p',part]);parts.append(part)
    concat=folder/'native-concat.txt';concat.write_text(''.join(f"file '{p.resolve()}'\n" for p in parts))
    ass=folder/'subtitles.ass';captions(plan,ass);wav=folder/'original-sound.wav';soundtrack(plan,wav)
    master=folder/f"e{plan['episode']:04}-cinematic-fa-de.mp4"
    call(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',concat,'-i',wav,'-vf',f'ass={ass},fps=30','-map','0:v','-map','1:a','-c:v','libx264','-preset','medium','-crf','21','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-af','loudnorm=I=-18:TP=-2:LRA=7','-t','45','-movflags','+faststart',master])
    info=probe(master);v=next(s for s in info['streams'] if s['codec_type']=='video');a=next(s for s in info['streams'] if s['codec_type']=='audio')
    if abs(float(info['format']['duration'])-45)>.001 or float(v['duration'])!=45 or (v['width'],v['height'],v['avg_frame_rate'],a['codec_name'])!=(1080,1920,'30/1','aac'):
        raise RuntimeError('Native final export contract failed')
    call(['ffmpeg','-v','error','-i',master,'-f','null','-'])
    frozen=sum(p['frozen_seconds'] for p in proofs)
    save(folder/'quality.json',{'render_mode':MODE,'duration':45.0,'width':1080,'height':1920,'fps':30,'genuine_motion':True,
       'bilingual_subtitles':True,'German_audio':False,'audio_conditioned_lips':False,'speech_intentionally_absent':True,'original_sound_design':True,
       'no_slow_motion':True,'native_takes':proofs,'distinct_native_takes':7,'frozen_seconds':frozen,'caption_design':'minimal-visual-comedy-v1',
       'face_and_hand_semantics_verified':False,'humor_verified':False,'paid_fallback':False})
    call(['ffmpeg','-y','-v','error','-i',master,'-vf','fps=1/3,scale=216:384,tile=5x3','-frames:v','1',folder/'contact.jpg'])
    return str(master)


def quality_ok(q):
    return (q.get('render_mode')==MODE and q.get('duration')==45 and q.get('genuine_motion') is True and q.get('bilingual_subtitles') is True
      and q.get('speech_intentionally_absent') is True and q.get('German_audio') is False and q.get('audio_conditioned_lips') is False
      and q.get('original_sound_design') is True and q.get('no_slow_motion') is True and q.get('distinct_native_takes')==7
      and len(q.get('native_takes',[]))==7 and len({p.get('sha256') for p in q['native_takes']})==7 and q.get('frozen_seconds',45)<11.25)
