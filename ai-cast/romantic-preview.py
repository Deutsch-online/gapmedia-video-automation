"""One private non-explicit fictional romance preview; isolated, no publication."""
import os, json, shutil, math
from pathlib import Path
import numpy as np
import cinematic_native_comedy as native
import cinematic_budget as budget

OUT=Path('renders/romantic-preview')
TITLE='A quiet evening'
DURATIONS=(7.5,7.5,7.5,7.5,7.5,7.5)
APPEARANCE=("Two fictional adults in their early thirties, a man with short wavy dark hair and charcoal suit over a cream shirt, "
            "a woman with long dark brown hair and an elegant burgundy evening dress, both fully clothed. ")
LOCATION=("Elegant candlelit cafe at night, rain-streaked windows, warm amber practical lights, deep teal city bokeh, "
          "natural skin texture, cinematic photorealism, 35mm film look. ")
SHOTS=[
 ("Medium two-shot: they sit across a small table, catch each other's eye, smile shyly, he gently lifts a small cream rose bouquet toward her. A slow camera push inward.",None),
 ("Macro insert at table height: the man's hand offers the cream roses across the candlelit table, the woman's hand receives them; focus shifts from rose petals to their hands. No faces.",None),
 ("The couple sit across the table in the same clothing; she brings the bouquet close, smiles with delighted eyes, he smiles back, they hold eye contact. Natural facial expressions, gentle camera slide.",0),
 ("Close-up insert: their hands meet on the wooden cafe table beside the bouquet, fingers gently interlace, warm candle reflection and rain bokeh. Soft rack focus, one natural continuous movement.",None),
 ("Same couple rises from the table and takes a few gentle slow dance steps, hand in hand by the café window, smiling at each other. Medium full two-shot, warm practical lights, modest romantic gesture, cinematic camera.",2),
 ("Same couple by the rain-streaked window, smiling warmly, gently touch foreheads and then embrace, a soft quiet moment as camera slowly arcs, city lights behind them. Natural mutual affection, fully clothed.",4)]
assert sum(DURATIONS)==45 and len(SHOTS)==len(DURATIONS)

def score(path):
    # Original instrumental score: felt piano, warm legato pads, and quiet rain-like texture.
    rate=48000; total=45*rate;t=np.arange(total)/rate
    left=np.zeros(total);right=np.zeros(total)
    beat=60/80
    progression=[(48,55,59,64,67),(45,52,55,60,64),(41,48,53,57,60),(43,50,55,59,62),
                 (48,55,60,64,67),(45,52,57,60,64),(41,48,53,57,60),(43,50,55,57,62),
                 (48,55,59,64,67),(45,52,55,60,64),(41,48,53,57,60),(48,55,60,64,67),
                 (48,55,60,64,67),(48,55,60,64,67),(48,55,60,64,67)]
    def add(note,start,length,amp,pan,pad=False):
        a=int(start*rate); b=min(total,a+int(length*rate))
        if a>=total or b<=a:return
        x=np.arange(b-a)/rate;f=440*2**((note-69)/12)
        if pad:
            env=np.minimum(x/.65,1)*np.minimum((length-x)/.8,1)
            y=(np.sin(2*np.pi*f*x)+.27*np.sin(2*np.pi*f*1.003*x)+.11*np.sin(4*np.pi*f*x))*env
        else:
            env=(1-np.exp(-x/.008))*np.exp(-x/.73)*np.minimum((length-x)/.15,1)
            y=env*(np.sin(2*np.pi*f*x)+.24*np.sin(4*np.pi*f*x)*np.exp(-x/.3)+.09*np.sin(6*np.pi*f*x)*np.exp(-x/.18))
        left[a:b]+=amp*y*math.sqrt((1-pan)/2);right[a:b]+=amp*y*math.sqrt((1+pan)/2)
    patterns=[(0,1,2,3,4,2),(0,2,1,4,3,1),(0,1,3,2,4,3),(0,2,3,4,2,1)]
    for k,chord in enumerate(progression):
        start=k*3
        for n in chord[:4]:add(n,start,3.8,.019,(-.35 if n%2 else .35),True)
        for j,index in enumerate(patterns[k%4]):
            add(chord[index]+(12 if index>1 else 0),start+j*.5,1.8,.095 if j in (0,3) else .062,(-.22 if j%2 else .20))
    # Quiet natural texture, no stock music.
    rng=np.random.default_rng(42);n=rng.normal(0,.004,total)
    left+=n;right+=np.roll(n,27)
    for channel in (left,right):
        channel[6600:]+=channel[:-6600]*.075
    fade=np.minimum(t/.8,np.minimum((45-t)/2,1));fade=np.clip(fade,0,1)
    stereo=np.stack((left*fade,right*fade),axis=1)
    import wave
    with wave.open(str(path),'wb') as w:
        w.setparams((2,2,rate,0,'NONE','not compressed'))
        w.writeframes((np.clip(stereo,-1,1)*32767).astype('<i2').tobytes())

def run():
    if os.getenv('GITHUB_ACTIONS')!='true' or os.getenv('GITHUB_REF')!='refs/heads/codex/romantic-preview-45s' or os.getenv('GITHUB_RUN_ATTEMPT')!='1':
        raise RuntimeError('One isolated preview, no replay.')
    if os.getenv('PAID_FALLBACK')!='off' or not os.getenv('HF_TOKEN') or not budget.time_policy():
        raise RuntimeError('No verified included-only credential; no GPU.')
    OUT.mkdir(parents=True,exist_ok=True)
    native.verify_provider()
    q=budget.preflight();need=len(SHOTS)*native.RESERVATION+budget.time_policy()['reserve_seconds']
    admitted=q['status']=='verified' and q['remaining_seconds']>=need
    native.save(OUT/'readiness.json',{'required_units':need,'status':q['status'],'available':q['remaining_seconds'],'admitted':admitted,'paid_fallback':False})
    if not admitted:raise RuntimeError('Not enough live included allowance for entire preview; no GPU.')
    from gradio_client import handle_file
    import build
    proof=[];parts=[]
    for i,((action,anchor_i),sec) in enumerate(zip(SHOTS,DURATIONS)):
        target=OUT/f'take-{i}.mp4';intent=OUT/f'take-{i}.intent.json';anchor=None
        if intent.exists() or target.exists():raise RuntimeError('Previous call exists, never replay automatically.')
        if anchor_i is not None:
            anchor=OUT/f'anchor-{i}.png'
            native.call(['ffmpeg','-y','-v','error','-ss',str(DURATIONS[anchor_i]-.35),'-i',OUT/f'take-{anchor_i}.mp4','-frames:v','1',anchor])
        prompt="Photorealistic live-action romantic short film, elegant natural cinematic atmosphere, vertical framing. "+APPEARANCE+LOCATION+action+" Natural real-time movement, consistent people, no talking, no titles, no graphics."
        budget.set_scene(947,i)
        def submit():
            native.save(intent,{'status':'dispatching','maximum_units':native.RESERVATION})
            r=build.client(native.SPACE).predict(input_image=handle_file(str(anchor)) if anchor else None,prompt=prompt,
                 height=1024,width=576,negative_prompt=native.NEG+', nudity, explicit content, unnaturally posed people, distorted anatomy',
                 duration_seconds=min(8.0,sec+.25),guidance_scale=0,steps=5,seed=94163+i*11,randomize_seed=False,api_name='/generate_video')
            p=r[0] if isinstance(r,(tuple,list)) else r
            while isinstance(p,dict):p=p.get('video') or p.get('path') or p.get('value')
            if not isinstance(p,str) or not Path(p).is_file():raise RuntimeError('No native playable file returned.')
            shutil.copyfile(p,target)
            v=native.verify_native(target,sec);intent.unlink();return v
        v=budget.run_gpu(submit,native.RESERVATION); proof.append(v)
        if len(set(p['sha256'] for p in proof))!=len(proof):raise RuntimeError('Repeated native clip.')
        part=OUT/f'part-{i}.mp4'
        native.call(['ffmpeg','-y','-v','error','-i',target,'-an','-vf','scale=1080:1920:flags=lanczos,setsar=1,eq=saturation=0.93:contrast=1.015',
              '-r','24','-frames:v',str(int(sec*24)),'-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p',part])
        parts.append(part)
        print(f'Validated native take {i+1}/{len(SHOTS)}',flush=True)
    con=OUT/'concat.txt';con.write_text(''.join(f"file '{p.resolve()}'\n" for p in parts))
    score(OUT/'original.wav')
    result=OUT/'A-quiet-evening-45s.mp4'
    native.call(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',con,'-i',OUT/'original.wav','-vf','fps=30',
        '-map','0:v','-map','1:a','-c:v','libx264','-preset','medium','-crf','22','-maxrate','2900k','-bufsize','5800k',
        '-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-af','loudnorm=I=-18:TP=-2:LRA=7','-t','45','-movflags','+faststart',result])
    info=native.probe(result);v=next(s for s in info['streams'] if s['codec_type']=='video');a=next(s for s in info['streams'] if s['codec_type']=='audio')
    if abs(float(info['format']['duration'])-45)>.005 or float(v['duration'])!=45 or (v['width'],v['height'],v['avg_frame_rate'],a['codec_name'])!=(1080,1920,'30/1','aac'):raise RuntimeError('Final export failed.')
    native.call(['ffmpeg','-v','error','-i',result,'-f','null','-'])
    native.call(['ffmpeg','-y','-v','error','-i',result,'-vf','fps=1/3,scale=216:384,tile=5x3','-frames:v','1',OUT/'contact.jpg'])
    native.save(OUT/'quality.json',{'title':TITLE,'duration':45,'native_takes':proof,'paid_fallback':False,'original_instrumental':True,'speech':False,'visual_review_pending':True})
    print('Finished 45-second preview; no production state or Telegram changes.',flush=True)

if __name__=='__main__':run()
