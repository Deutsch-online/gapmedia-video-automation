"""One owner-requested retry of the original episode 46 exports; no GPU or rerender.
An interrupted previous Telegram send is ambiguous. A fresh owner request to send
these exact files authorizes ONE retry; every new intent is durably checkpointed.
This script is never called by the recurring scheduler.
"""
import hashlib
import importlib.util
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
spec = importlib.util.spec_from_file_location('series', Path(__file__).with_name('cinematic-series.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

EPISODE = 46
STORY = 'pedro-mani-auto-lieferkoch-v1'
DATE = '2026-12-19'
REQUEST = 'owner-e46-private-resend-20261224'
DIGESTS = {
    'tiktok': '79ac45c0652fcd891863b03e226a29ca9d5ea836837743054e1470cd09e4d001',
    'instagram': '5d7b0d82dc2d12d7baf4851b58bde317cb8a8a9fbf54b7ebc53d866fd499d6c0',
}
FILES = {platform: f'renders/cinematic-series/e0046-pedro-mani-human-v1/{platform}/e0046-{platform}-45s.mp4' for platform in DIGESTS}


def verify_exports():
    for platform, path in FILES.items():
        path = Path(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != DIGESTS[platform]:
            raise RuntimeError('Original platform export hash does not match; no send')
        info = m.ffprobe(path)
        video = next(s for s in info['streams'] if s['codec_type'] == 'video')
        audio = next(s for s in info['streams'] if s['codec_type'] == 'audio')
        if (float(info['format']['duration']) != 45 or float(video['duration']) != 45 or
                (video['width'], video['height'], video['codec_name'], video['avg_frame_rate'], audio['codec_name']) !=
                (1080, 1920, 'h264', '30/1', 'aac')):
            raise RuntimeError('Original platform media contract failed; no send')
        q = m.load_json(path.parent / 'quality.json')
        if (q['duration'] != 45 or q['platform'] != platform or not all(q.get(k) for k in
                ('genuine_motion','German_audio','bilingual_subtitles','audio_conditioned_lips','no_slow_motion','pause_music'))
                or q['music_during_speech_samples'] != 0):
            raise RuntimeError('Original quality evidence is missing; no send')


def recover(state, checkpoint=m.checkpoint, bot=m.bot, verify=verify_exports):
    if DATE in state['deliveries']:
        delivered = state['deliveries'][DATE]
        if delivered.get('episode') == EPISODE and set(delivered.get('platforms', {})) == set(FILES):
            print('Episode 46 already has both receipts; no-op', flush=True)
            return
        raise RuntimeError('Historical delivery slot mismatch; no send')
    pending = state.get('pending') or {}
    plan = pending.get('plan') or {}
    if (state['next_episode'] != EPISODE or plan.get('episode') != EPISODE or plan.get('story_id') != STORY or
            pending.get('date') != DATE or pending.get('status') != 'dispatching' or
            pending.get('platform') != 'tiktok' or pending.get('file') != FILES['tiktok'] or
            pending.get('platform_files') != FILES or pending.get('platform_receipts') or
            pending.get('recovery_46')):
        raise RuntimeError('Exact original uncertain intent no longer matches, or retry already attempted; no send')
    verify()
    bot('verify')
    # The old ambiguous intent is retained; the owner explicitly requested sending the two originals again.
    pending['recovery_46'] = {'request': REQUEST, 'source_artifact': 17324577495,
                              'previous_dispatch': 'tiktok-unverified', 'attempted': []}
    receipts = pending['platform_receipts']
    for platform in FILES:
        pending.update(status='dispatching', file=FILES[platform], platform=platform)
        pending['recovery_46']['attempted'].append(platform)
        checkpoint(state)  # Durable before the one HTTP request; never automatically repeat.
        receipt = bot('send', FILES[platform], platform)
        if not isinstance(receipt.get('message_id'), int) or receipt['message_id'] <= 0:
            raise RuntimeError('No valid Telegram receipt; no next upload or automatic replay')
        receipts[platform] = receipt['message_id']
        pending['status'] = 'exporting'
        checkpoint(state)
        print(f'Episode 46 {platform}: receipt confirmed', flush=True)
    state['deliveries'][DATE] = {'episode': EPISODE, 'message_id': receipts['tiktok'], 'platforms': dict(receipts),
                                 'recovery': REQUEST, 'original_tiktok_intent': 'unverified'}
    state['history'].append(plan)
    state['next_episode'] = EPISODE + 1
    state['pending'] = None
    checkpoint(state)
    print('Episode 46 both private Telegram receipts confirmed; next episode 47 is eligible through unchanged guards', flush=True)


if __name__ == '__main__':
    if os.getenv('GITHUB_ACTIONS') != 'true' or os.getenv('CINEMATIC_RECOVER_46') != REQUEST:
        raise RuntimeError('One-time recovery is available only through the dedicated authorized workflow')
    recover(m.load_json(m.STATE))
