"""Two source keyframes, nine independent speaking takes; no quota-policy changes."""
PROFILE = 'two-speaker-keyframes-v1'
STAGED_PROFILE = 'story-staged-keyframes-v2'
DERIVED_PROFILE = 'derived-speaker-framing-v1'

def selected_policy(plan,config):
    couple=config.get('couple_series',{}).get('image_economy',{})
    if plan.get('cast_profile')=='pedro-mani-human-v1' and couple and plan['episode']>=couple.get('from_episode',10**9):
        return couple
    staged=config.get('visual_profile',{}).get('staged_keyframes',{})
    return staged if staged and plan['episode']>=staged.get('from_episode',10**9) else config.get('visual_profile',{}).get('keyframe_economy',{})

def profile_id(plan,config):
    return selected_policy(plan,config).get('id',PROFILE)


def keyframe_anchors(plan, config):
    policy = selected_policy(plan,config)
    if not policy or plan['episode'] < policy.get('from_episode', 10**9):
        return None
    if policy.get('id') == DERIVED_PROFILE:
        from cinematic_staging import validate
        validate(plan)
        if policy.get('maximum_generated_stills')!=2:raise ValueError('Derived staging needs two generated speaker images')
        first={}
        anchors=[first.setdefault(scene['keyframe_group'],i) for i,scene in enumerate(plan['scenes'])]
        validate_derivation(plan,first)
        return anchors
    if policy.get('id') == STAGED_PROFILE:
        from cinematic_staging import validate
        validate(plan)
        if policy.get('maximum_generated_stills')!=3:
            raise ValueError('Staged economy requires exactly three source compositions')
        first={}
        return [first.setdefault(scene['keyframe_group'],i) for i,scene in enumerate(plan['scenes'])]
    if policy.get('id') != PROFILE or policy.get('maximum_generated_stills') != 2:
        raise ValueError('Unknown keyframe economy policy')
    if plan.get('cast_profile') != 'lina-oma-v1' or len(plan.get('scenes', [])) != 9:
        raise ValueError('Economy requires the nine-shot Lina and Oma series')
    first, props = {}, {}
    anchors = []
    for i, scene in enumerate(plan['scenes']):
        role = scene['speaker']
        if role not in ('lina', 'oma') or scene.get('location_key') != plan.get('location_key'):
            raise ValueError('Economy requires fixed speakers and one coherent location')
        visible = tuple(sorted(scene.get('visible_objects', [])))
        if not 1 <= len(visible) <= 3:
            raise ValueError('Economy requires one to three fixed props per speaker')
        if role in props and props[role] != visible:
            raise ValueError('Economy requires the same visible props in every shot of a speaker')
        first.setdefault(role, i)
        props[role] = visible
        anchors.append(first[role])
    if len(first) != 2:
        raise ValueError('Both Lina and Oma must have their own source keyframe')
    return anchors


def report(plan, config):
    anchors = keyframe_anchors(plan, config)
    return {'profile': profile_id(plan,config) if anchors else 'individual-stills',
            'planned_image_submissions': len(set(anchors)-set(derived_sources(plan,config))) if anchors else len(plan['scenes']),
            'planned_independent_video_takes': len(plan['scenes']),
            'output_seconds': plan.get('duration_seconds'),
            'cached_submissions_may_be_zero': True,
            'full_episode_quota_guaranteed': False,
            'per_call_live_quota_guard_unchanged': True}



def validate_derivation(plan,first):
    rules=plan.get('derived_keyframes',{})
    if len(rules)!=1:raise ValueError('Exactly one modest framing crop is allowed')
    for group,rule in rules.items():
        source=rule.get('source_group')
        if group not in first or source not in first or first[source]>=first[group]:
            raise ValueError('Derived frame must follow its original source, with no cycle')
        a,b=plan['scenes'][first[source]],plan['scenes'][first[group]]
        if (a['speaker']!=b['speaker'] or a['speaker']!='pedro' or
            sorted(a['visible_objects'])!=sorted(b['visible_objects']) or a['framing']==b['framing'] or
            rule.get('crop')!=[.05,0,.95,.9]):
            raise ValueError('A crop may change framing only, never speaker, setting, objects or headroom policy')

def derived_sources(plan,config):
    if profile_id(plan,config)!=DERIVED_PROFILE:return {}
    first={}
    for i,scene in enumerate(plan['scenes']):first.setdefault(scene['keyframe_group'],i)
    validate_derivation(plan,first)
    return {first[group]:first[rule['source_group']] for group,rule in plan['derived_keyframes'].items()}

def materialize_derived(plan,config,cache,index,signature):
    """One modest photographic crop; all nine moving lip-synced takes remain independent."""
    import hashlib,json
    from pathlib import Path
    from PIL import Image
    sources=derived_sources(plan,config)
    if index not in sources:return False
    cache=Path(cache);source=cache/f'{sources[index]:02}.png';target=cache/f'{index:02}.png'
    if not source.exists():return False
    crop=[.05,0,.95,.9];parent_sha=hashlib.sha256(source.read_bytes()).hexdigest()
    marker=target.with_suffix('.derived.json');expected={'source_sha256':parent_sha,'crop':crop,'hf_generation_calls':0}
    if target.exists():
        if not marker.exists():return False # Unknown/legacy cached media is never adopted or overwritten.
        saved=json.loads(marker.read_text())
        if all(saved.get(k)==v for k,v in expected.items()) and saved.get('output_sha256')==hashlib.sha256(target.read_bytes()).hexdigest():return False
        raise ValueError('Derived still changed; preserve any signed video and reconcile')
    if target.with_suffix('.mp4').exists():raise ValueError('Derived source missing for existing video; no overwrite')
    with Image.open(source) as image:
        w,h=image.size
        box=(round(w*.05),0,round(w*.95),round(h*.9))
        # Equal 90% width/height preserves anatomy and aspect ratio; no new objects or scene.
        image.crop(box).resize((w,h),Image.Resampling.LANCZOS).save(target)
    target.with_suffix('.sig').write_text(signature)
    marker.write_text(json.dumps({**expected,'output_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}))
    return True
