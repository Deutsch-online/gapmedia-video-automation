import json,os,time,hashlib,shutil,urllib.request
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from huggingface_hub import HfApi,SpaceHardware
ROOT=Path(__file__).resolve().parent
STAGE=Path('/tmp/cv-profile-deploy');shutil.copytree(ROOT,STAGE,dirs_exist_ok=True)
(STAGE/'deploy.py').unlink(missing_ok=True)
assets=STAGE/'public'/'assets';assets.mkdir(parents=True,exist_ok=True)
origin='https://mohsen-necoo-lebenslauf.takrun00.chatgpt.site'
expected={'portrait.jpg':'b453f1cf7073e2c709f457bbaf9ad8ec06332fe61ac3af707b5016e8cd3c90b1','Mohsen-Necoo-Lebenslauf.pdf':'5bba94485a144bb5df4a631efcf7f1a608e95f1bf21850f2fe3b2c8eea59a4de'}
for name,sha in expected.items():
    with urllib.request.urlopen(origin+'/assets/'+name,timeout=60) as response:data=response.read()
    if hashlib.sha256(data).hexdigest()!=sha:raise RuntimeError('CV asset integrity check failed')
    (assets/name).write_bytes(data)
api=HfApi(token=os.environ['HF_TOKEN']);owner=api.whoami()['name'];repo=owner+'/mohsen-necoo-bewerbungsprofil-20261203'
try:
    info=api.space_info(repo)
    # This deployment owns only this exact, dedicated CV Space.
    if 'mohsen-necoo-bewerbungsprofil-20261203' not in info.id:raise RuntimeError('Unexpected Space')
except Exception as error:
    if getattr(getattr(error,'response',None),'status_code',None)!=404:raise
    api.create_repo(repo,repo_type='space',space_sdk='docker',space_hardware=SpaceHardware.CPU_BASIC,private=False)
runtime=api.get_space_runtime(repo)
if runtime.hardware not in (None,'cpu-basic') or runtime.requested_hardware not in (None,'cpu-basic'):
    raise RuntimeError('Non-free hardware refused')
api.upload_folder(repo_id=repo,repo_type='space',folder_path=STAGE,commit_message='Publish professional CV panel with daily PDF date')
url=str(api.space_info(repo).host).rstrip('/')
if not url.startswith('https://') or not url.endswith('.hf.space'):raise RuntimeError('Unexpected Space URL')
report={'repo':repo,'url':url,'hardware':'cpu-basic','paid_requested':False,'status':'building'}
Path('/tmp/cv-profile-deployment.json').write_text(json.dumps(report,indent=2))
print('CV_SPACE_URL='+url,flush=True)
ready=False
for attempt in range(60):
    rt=api.get_space_runtime(repo)
    if str(rt.stage) in ['BUILD_ERROR','RUNTIME_ERROR','CONFIG_ERROR']:raise RuntimeError('CV Space build failed')
    try:
        with urllib.request.urlopen(url+'/health',timeout=15) as response:ready=response.read()==b'ok'
    except Exception:ready=False
    if ready:break
    time.sleep(10)
if not ready:raise RuntimeError('CV Space readiness timeout')
with urllib.request.urlopen(url+'/download.pdf?verify=1',timeout=45) as response:
    pdf=response.read();cache=response.headers.get('Cache-Control','')
if not pdf.startswith(b'%PDF-') or 'no-store' not in cache:raise RuntimeError('Dynamic PDF check failed')
import fitz
cv=fitz.open(stream=pdf,filetype='pdf');text=''.join(page.get_text() for page in cv)
today=datetime.now(ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y')
if 'Burg, '+today not in text or len(cv)!=3:raise RuntimeError('PDF date verification failed')
report.update(status='ready',pdf_date=today)
Path('/tmp/cv-profile-deployment.json').write_text(json.dumps(report,indent=2));print('CV_DEPLOYMENT_VERIFIED '+json.dumps(report),flush=True)
# Deliver the updated link once to the owner's already verified private bot chat.
token=os.environ.get('TELEGRAM_BOT_TOKEN','')
if token:
    chat=json.loads(Path('.telegram-bot-chat.json').read_text())
    if chat.get('type')!='private' or str(chat.get('id'))!='7993801735':raise RuntimeError('Owner chat mismatch')
    payload={'chat_id':str(chat['id']),'text':'لینک تازه سی‌وی شما بدون chatgpt آماده است. قاب عکس مدرن، نمایش موبایل و دسکتاپ و تاریخ روز در هر دانلود PDF:\n'+url,'link_preview_options':{'is_disabled':True},'reply_markup':{'inline_keyboard':[[{'text':'باز کردن سی‌وی','url':url}],[{'text':'دانلود PDF با تاریخ امروز','url':url+'/download.pdf'}]]}}
    request=urllib.request.Request('https://api.telegram.org/bot'+token+'/sendMessage',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(request,timeout=30) as response:result=json.load(response)
    except Exception:raise RuntimeError('Telegram response unknown; do not retry automatically')
    if not result.get('ok'):raise RuntimeError('Telegram delivery not confirmed')
    print('CV_TELEGRAM_DELIVERED message_id='+str(result['result']['message_id']),flush=True)
