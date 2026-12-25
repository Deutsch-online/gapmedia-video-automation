"""One isolated private reference animation. No public media, production state, or paid fallback."""
import hashlib, json, os, shutil, tempfile, zipfile, wave, math
from pathlib import Path
import numpy as np
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import cinematic_native_comedy as native
import cinematic_budget as budget

OUT=Path('renders/private-delivery')
KEY=Path(__file__).with_name('private-preview-public.pem')
DATASET_NAME='private-render-input-20261225-x5k9'
DATASET_REV='09f9dba0acd2d063c88e89f8ade962bfcee81263'
SEC=7.5
SHOTS=[
"At the hospital staff desk, both adult nurses stand in their neat navy scrubs. The man glances at his colleague and raises his paper coffee cup in a cheerful greeting as she smiles and raises hers. Gentle handheld camera drift, natural blinks.",
"The same nurses, in a continuous scene, the woman makes a playful gesture toward the second paper coffee cup, the man pauses, looks from the cup to her, and gives a genuine amused smile. Subtle natural gestures, no excessive motion.",
"They set down their cups, glance at each other and laugh warmly. The female nurse gives a friendly little wave and both turn toward the hallway, ready to return to work. Natural expression, slightly wider camera reveal.",
"The two coworkers walk side by side down a bright modern hospital corridor in their navy scrubs, smiling and chatting silently, walking naturally, maintaining the same faces and hairstyles. Camera tracks slowly backwards, pleasant ending."]
def put(p,x):Path(p).write_text(json.dumps(x,indent=2))
def score(path,duration):
    rate=48000;n=int(duration*rate);t=np.arange(n)/rate
    l=np.zeros(n);r=np.zeros(n)
    chords=[(50,57,62,66),(47,54,59,62),(43,50,55,59),(45,52,57,61),(50,57,62,66),(47,54,59,62),(43,50,55,59),(45,52,57,61),(50,57,62,66),(50,57,62,66)]
    def note(midi,start,seconds,amp,pan,soft=False):
        a=int(start*rate);b=min(n,a+int(seconds*rate))
        if a>=b:return
        x=np.arange(b-a)/rate;f=440*2**((midi-69)/12)
        if soft:
            env=np.minimum(x/.5,1)*np.minimum((seconds-x)/.7,1)
            y=(np.sin(2*np.pi*f*x)+.21*np.sin(2*np.pi*f*1.004*x))*env
        else:
            env=(1-np.exp(-x/.009))*np.exp(-x/.58)*np.minimum((seconds-x)/.13,1)
            y=env*(np.sin(2*np.pi*f*x)+.22*np.exp(-x/.26)*np.sin(4*np.pi*f*x))
        l[a:b]+=amp*y*math.sqrt((1-pan)/2);r[a:b]+=amp*y*math.sqrt((1+pan)/2)
    for k,c in enumerate(chords):
        if k*3>=duration:break
        for nd in c[:3]:note(nd,k*3,3.8,.021,.3 if nd%2 else -.3,True)
        for j,i in enumerate((0,2,1,3,2,1)):note(c[i]+(12 if i>0 else 0),k*3+j*.5,1.5,.092 if j==0 else .058,(-.25 if j%2 else .25))
    fade=np.clip(np.minimum(t/.65,(duration-t)/1.4),0,1)
    for channel in (l,r):channel[7200:]+=channel[:-7200]*.1
    with wave.open(str(path),'wb') as w:
        w.setparams((2,2,rate,0,'NONE','not compressed'));w.writeframes((np.clip(np.stack((l*fade,r*fade),axis=1),-1,1)*32767).astype('<i2').tobytes())

def bundle(folder,result):
    # All media, the contact sheet, receipt, and quota evidence are encrypted before artifact upload.
    OUT.mkdir(parents=True,exist_ok=True)
    put(folder/'result.json',result)
    journal=Path('renders/cinematic-series-cache/budgets')/(os.environ['GITHUB_RUN_ID']+'-1.json')
    if journal.exists():shutil.copyfile(journal,folder/'budget.json')
    z=folder/'payload.zip'
    with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as f:
        for name in ('result.json','budget.json','reference-proof.json','video.mp4','contact.jpg'):
            p=folder/name
            if p.is_file():f.write(p,name)
    pub=serialization.load_pem_public_key(KEY.read_bytes())
    key=AESGCM.generate_key(bit_length=256);nonce=os.urandom(12)
    ek=pub.encrypt(key,padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
    enc=AESGCM(key).encrypt(nonce,z.read_bytes(),b'private-preview-v1')
    (OUT/'private-output.bin').write_bytes(b'HFP1'+len(ek).to_bytes(2,'big')+ek+nonce+enc)

def main():
    if os.getenv('GITHUB_ACTIONS')!='true' or os.getenv('GITHUB_REF')!='refs/heads/codex/private-preview-x5k9' or os.getenv('GITHUB_RUN_ATTEMPT')!='1':
        raise RuntimeError('One isolated render only; no replay.')
    if os.getenv('PAID_FALLBACK')!='off' or not os.getenv('HF_TOKEN') or not budget.time_policy():raise RuntimeError('No verified included-only credential.')
    with tempfile.TemporaryDirectory() as temp:
        f=Path(temp);result={'generation_requested':False,'completed':0,'planned':0,'paid_fallback':False,'render':'private-nurse-preview'}
        status=1
        try:
            from huggingface_hub import HfApi,hf_hub_download
            from gradio_client import handle_file
            import build
            result['stage']='verify-account-private-reference';token=os.environ['HF_TOKEN']; api=HfApi(token=token)
            user=api.whoami()['name'];repo=user+'/'+DATASET_NAME
            info=api.dataset_info(repo_id=repo,revision=DATASET_REV,token=token)
            if info.private is not True:raise RuntimeError('reference privacy verification failed')
            result['stage']='download-verified-private-reference';reference=Path(hf_hub_download(repo_id=repo,filename='reference.jpg',repo_type='dataset',revision=DATASET_REV,token=token,local_dir=f))
            if not reference.is_file():raise RuntimeError('reference unavailable')
            put(f/'reference-proof.json',{'private':True,'sha256':native.file_sha(reference),'size':reference.stat().st_size})
            result['stage']='verify-provider';native.verify_provider()
            result['stage']='verify-included-allowance';q=budget.preflight();available=q.get('remaining_seconds') if q['status']=='verified' else None
            result['quota_status']=q['status'];result['available_units']=available
            reserve=budget.time_policy()['reserve_seconds'];possible=0 if available is None else int((available-reserve)//native.RESERVATION)
            # Aim for a full 30-second mini story; if today's allowance is lower, three 7.5s scenes make a complete short.
            count=min(4,possible)
            if count<3:raise RuntimeError('full mini story does not fit verified included allowance')
            result['planned']=count;result['required_units']=count*native.RESERVATION+reserve
            result['stage']='native-generation';proofs=[];parts=[]
            for i,action in enumerate(SHOTS[:count]):
                anchor=reference if i==0 else f/f'anchor-{i}.png'
                if i: native.call(['ffmpeg','-y','-v','error','-ss','7.1','-i',f/f'take-{i-1}.mp4','-frames:v','1',anchor])
                target=f/f'take-{i}.mp4';intent=f/f'intent-{i}.json'
                budget.set_scene(948,i)
                def submit():
                    result['generation_requested']=True
                    put(intent,{'status':'dispatching','maximum_units':native.RESERVATION})
                    prompt=('Photoreal live-action, fictional respectful hospital workplace scene. Preserve the exact two adult people in the reference image, their distinct faces, shapes, hairstyles, navy-blue medical scrubs and natural skin. No patient data, no patient, no logo, no text. '+action+' Natural movement, professional conduct, consistent faces and clothing, real-time, subtle cinematic camera.')
                    output=build.client(native.SPACE).predict(input_image=handle_file(str(anchor)),prompt=prompt,height=1024,width=576,
                        negative_prompt=native.NEG+', identity change, extra people, exaggerated expression, surreal motion, nudity, sexualized poses',
                        duration_seconds=7.75,guidance_scale=0,steps=5,seed=218844+i*17,randomize_seed=False,api_name='/generate_video')
                    p=output[0] if isinstance(output,(list,tuple)) else output
                    while isinstance(p,dict):p=p.get('video') or p.get('path') or p.get('value')
                    if not isinstance(p,str) or not Path(p).is_file():raise RuntimeError('No native playable file returned')
                    shutil.copyfile(p,target)
                    proof=native.verify_native(target,SEC);intent.unlink();return proof
                try:proof=budget.run_gpu(submit,native.RESERVATION)
                except Exception as e:
                    # No duplicate submission; preserve only known completed takes.
                    result['failed_scene']=i+1;result['failure_type']=type(e).__name__;break
                if any(p['sha256']==proof['sha256'] for p in proofs):raise RuntimeError('Repeated native take')
                part=f/f'part-{i}.mp4'
                native.call(['ffmpeg','-y','-v','error','-i',target,'-an','-vf','scale=1080:1920:flags=lanczos,setsar=1,eq=saturation=0.93:contrast=1.01',
                    '-r','24','-frames:v','180','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p',part])
                proofs.append(proof);parts.append(part);result['completed']=len(parts)
                print('Validated native take',len(parts),flush=True)
            result['native_takes']=proofs
            if not parts:raise RuntimeError('No completed take')
            result['stage']='assemble-video';duration=len(parts)*SEC;result['duration']=duration
            con=f/'concat.txt';con.write_text(''.join(f"file '{p.resolve()}'\n" for p in parts))
            score(f/'original.wav',duration)
            native.call(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',con,'-i',f/'original.wav','-vf','fps=30',
                '-map','0:v','-map','1:a','-c:v','libx264','-preset','medium','-crf','22','-maxrate','2900k','-bufsize','5800k',
                '-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-af','loudnorm=I=-18:TP=-2:LRA=7','-t',str(duration),'-movflags','+faststart',f/'video.mp4'])
            p=native.probe(f/'video.mp4');v=next(s for s in p['streams'] if s['codec_type']=='video');a=next(s for s in p['streams'] if s['codec_type']=='audio')
            if abs(float(p['format']['duration'])-duration)>.005 or float(v['duration'])!=duration or (v['width'],v['height'],v['avg_frame_rate'],a['codec_name'])!=(1080,1920,'30/1','aac'):raise RuntimeError('Final export failed')
            native.call(['ffmpeg','-v','error','-i',f/'video.mp4','-f','null','-'])
            native.call(['ffmpeg','-y','-v','error','-i',f/'video.mp4','-vf','fps=1/3,scale=216:384,tile=5x2','-frames:v','1',f/'contact.jpg'])
            result.update({'original_instrumental':True,'speech':False,'validated':True,'complete':len(parts)==count})
            result['stage']='complete' if result['complete'] else 'partial';status=0 if result['complete'] else 2
        except Exception as e:
            result['error_type']=type(e).__name__
            # No credentials, image bytes, private URLs or exception message in public logs.
            if not result.get('generation_requested'):result['pre_gpu_blocker']=True
            print('Private render stopped; encrypted result contains stage information.',flush=True)
        finally:
            bundle(f,result)
            print('Encrypted private artifact created; nothing published.',flush=True)
        if status:raise SystemExit(status)

if __name__=='__main__':main()
