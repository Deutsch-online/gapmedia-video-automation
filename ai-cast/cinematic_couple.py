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

def approved_plan(root, config, episode, history, validate, generate=None):
    rule = config['couple_series']
    plan = json.loads((Path(root) / rule['approved_script']).read_text())
    if plan['story_id'] not in rule['approved_stories']:
        raise ValueError('Adult comedy script has no owner approval')
    if any(h.get('story_id') == plan['story_id'] for h in history):
        if autonomous(config,episode):
            return daily_plan(root,config,episode,history,validate,generate)
        raise RuntimeError('Next Pedro and Mani script requires approval; never recycle or use the old cast')
    if not is_plan(plan) or {s['speaker'] for s in plan['scenes']} != set(VOICES):
        raise ValueError('Approved adult comedy must contain only Pedro and Mani')
    plan = copy.deepcopy(plan)
    plan.update(episode=episode, story_provider='owner-approved-script-v1')
    from cinematic_design import apply_plan
    return validate(apply_plan(plan), episode, history, config)

def autonomous(config, episode):
    rule=config.get('couple_series',{}).get('daily_story_generation',{})
    return rule.get('enabled') is True and episode>=rule.get('from_episode',10**9)

def compile_story(item, episode):
    """Expand a compact original script; all existing production validators still run."""
    import hashlib
    roles=['pedro','mani','pedro','mani','pedro','mani','pedro','mani','pedro']
    if len(item['lines'])!=9 or len(item['short'])!=9:
        raise ValueError('Daily comedy needs nine dialogue and shorter-line pairs')
    plan=dict(story_id=item['id'],episode=episode,cast_profile=PROFILE,serial_id='pedro-mani-alltag-v1',
        serial_chapter=episode-35,series_name='Pedro & Mani',series_version='wg-alltag-v1',
        title_de=item['title'],title_fa=item['fa'],summary=item['goal'],cliffhanger='A complete original comedy; tomorrow has a fresh everyday situation.',
        duration_seconds=45,content_mode='original-comedy',fiction_disclosure='Fiktive Comedy. Originalfiguren.',
        content_basis='everyday-reenactment',mood='comic',location_key=item['id'],setting_type=item['setting'],location_description=item['location'],
        visual_hook='Open immediately on Pedro physically handling '+item['p'][0]+' as the everyday problem becomes visible.',
        everyday_problem=item['goal'],practical_resolution='The couple face the situation together and end with a connected playful reversal: '+item['goal'],
        marta_goal=item['goal'],marta_decision='Pedro makes one visible practical decision involving '+', '.join(item['p'])+' in this situation: '+item['goal'],
        visual_payoff='Pedro reacts with a final visible object gesture connected to the opening problem: '+item['goal'],
        comedy_beats=dict(setup=0,escalations=[3,5],payoff=8),creative_review=dict(
        previous_weakness_addressed='Keep original photoreal adult identities, two distinct calm voices and short single-sentence dialogue with a prepared semantic timing alternative.',
        visible_comic_action='Show the real named objects with deliberate hand contact and three coherent compositions in a fresh setting: '+item['goal'],
        next_experiment='Test the immediate everyday problem and final couple reversal; compare posts at equal ages without inventing retention or promising virality.'),
        derived_keyframes={'p-close':{'source_group':'p-action','crop':[.05,0,.95,.9]}},scenes=[],timing_alternatives={})
    for i,((de,fa),short,role) in enumerate(zip(item['lines'],item['short'],roles)):
        if not isinstance(de,str) or not 1<=len(de.split())<=6 or any(de.count(c)>1 for c in '.!?'):
            raise ValueError('Daily lines must be short natural single sentences')
        props=item['p' if role=='pedro' else 'm'];group='m-action' if role=='mani' else 'p-action' if i<4 else 'p-close'
        obj=props[(i//2)%len(props)];name=role.title()
        if 'latch' in obj:gesture='gently operates the window latch with one hand'
        elif 'drying rack' in obj:gesture='opens one bar of the drying rack'
        elif obj=='smartphone':gesture='checks the smartphone display at chest height'
        elif any(w in obj for w in ('bill','envelope','ticket')):gesture='holds and examines the '+obj
        elif 'bag' in obj or 'basket' in obj:gesture='opens the '+obj+' with a calm deliberate hand movement'
        elif 'clothespins' in obj:gesture='clips one clothespin onto the nearby towel'
        elif 'saucepan' in obj or 'kettle' in obj:gesture='rests one hand on the cool handle of the '+obj
        else:gesture='gently lifts and examines the '+obj
        action=name+' '+gesture+'. Keep face, hands and this object visible above the subtitle area; the partner stays fully off camera.'
        plan['scenes'].append(dict(speaker=role,de=de,fa=fa,scene=action,motion=action,location_key=item['id'],visible_objects=props,
            object_action=action,keyframe_group=group,framing='medium-demonstration' if role=='mani' else 'medium-wide-action' if i<4 else 'closer-face-and-object',
            camera_action='locked',demonstrated_object=obj,demonstration=action))
        if isinstance(short,str) and 2<=len(short.split())<=5 and len(short)<len(de):
            plan['timing_alternatives'][str(i)]={'original_de':de,'de':short,'fa':fa}
    return plan

def daily_plan(root,config,episode,history,validate,generate=None):
    from cinematic_staging import previous_setting
    from cinematic_design import apply_plan
    path=config['couple_series']['daily_story_generation']['bank'];bank=json.loads((Path(root)/path).read_text())
    if bank.get('version')!=1:raise ValueError('Unknown daily couple story bank')
    used={h.get('story_id') for h in history};titles={h.get('title_de','').casefold() for h in history};settings={previous_setting(h) for h in history[-2:]}
    for item in bank['stories']:
        if item['id'] in used or item['title'].casefold() in titles or item['setting'] in settings:continue
        try:
            plan=compile_story(item,episode);plan['story_provider']='daily-original-reserve-v1'
            return validate(apply_plan(plan),episode,history,config)
        except ValueError as exc:
            print('Daily reserve candidate rejected before GPU: '+item['id']+': '+str(exc),flush=True)
    if generate is None:raise RuntimeError('Daily reserve exhausted; verified-free story provider unavailable, not awaiting owner approval')
    item=generate(history,settings)
    if item['id'] in used or item['setting'] in settings:raise ValueError('Daily provider repeated delivered content or a recent setting')
    plan=compile_story(item,episode);plan['story_provider']='verified-free-daily-couple-v1'
    return validate(apply_plan(plan),episode,history,config)
