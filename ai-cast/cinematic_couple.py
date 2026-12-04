"""Owner-approved adult live-action comedy; isolated from historical child cast."""
import copy
import json
from pathlib import Path

PROFILE = 'pedro-mani-human-v1'
DESCRIPTIONS = {
    'pedro': 'Pedro, fictional adult immigrant man aged 29, olive skin, short wavy dark brown hair, neat short stubble, brown eyes, navy overshirt over a cream tee and dark jeans',
    'mani': 'Mani, fictional German adult woman aged 28, fair skin, shoulder-length dark blonde hair, brown-green eyes, forest green knit sweater and light jeans',
}
VOICES = {'pedro': 'de-DE-ConradNeural', 'mani': 'de-DE-KatjaNeural'}

def is_plan(plan):
    return plan.get('cast_profile') == PROFILE

def active(config, episode):
    rule = config.get('couple_series', {})
    return rule.get('enabled') is True and episode >= rule.get('from_episode', 10**9)

def approved_plan(root, config, episode, history, validate):
    rule = config['couple_series']
    plan = json.loads((Path(root) / rule['approved_script']).read_text())
    if plan['story_id'] not in rule['approved_stories']:
        raise ValueError('Adult comedy script has no owner approval')
    if any(h.get('story_id') == plan['story_id'] for h in history):
        raise RuntimeError('Next Pedro and Mani script requires approval; never recycle or use the old cast')
    if not is_plan(plan) or {s['speaker'] for s in plan['scenes']} != set(VOICES):
        raise ValueError('Approved adult comedy must contain only Pedro and Mani')
    plan = copy.deepcopy(plan)
    plan.update(episode=episode, story_provider='owner-approved-script-v1')
    from cinematic_design import apply_plan
    return validate(apply_plan(plan), episode, history, config)
