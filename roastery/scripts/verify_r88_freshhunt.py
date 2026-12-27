#!/usr/bin/env python3
"""Round 88 verification. Fixes HUNT-668 to 680
from the round 88 hunts: overlap countdown
dismiss, aid key on dismiss only, countdown
dismiss keeps a covered suggestion, plan from
curve middle anchors dropped by name, junk
numeric temps fall back to the curve, no
fabricated charge anchor, plan scalar coherence,
covered interpolation for ghost deviation,
analyzer, similarity, segment FC and phase fill,
Artisan import HistoryEpoch, countdown clears
off Roasting, Plan from Curve clears a foreign
Roast Again staging, negative zero printers,
strict playback reads. Features HUNT-681 charge
guidance closest to plan, HUNT-682 phase temp
targets from background events, HUNT-683 segMode
selected state, HUNT-684 corridor width setting.
Guide line skipped: the deviation tile and
projection line already carry live delta and
next milestone."""
import json
import os
import sys
import time

LAB = '/home/hatch/workspace/ignition-lab'
REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
sys.path.insert(0, LAB)
sys.path.insert(0, REPO + '/roastery/scripts')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r81_freshhunt as R81  # noqa: E402

B = R81.B
CORE = R81.CORE
BATCHES = R81.BATCHES
ARTISAN = R81.ARTISAN
BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r88-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
tag = R81.tag
probe = R81.probe
FAKE = R81.FAKE
recover = R81.recover_workspace


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def walk(node):
    if isinstance(node, dict):
        yield node
        for ch in node.get('children', []) or []:
            for n in walk(ch):
                yield n


def static_checks():
    core = src(CORE)
    batches = src(BATCHES)
    artisan = src(ARTISAN)
    builder = src(BUILDER)
    names = ('BG_PHASE_DRY_TEMP_TAG',
             'BG_PHASE_FC_TEMP_TAG',
             'PLAN_CORRIDOR_TAG',
             'def bg_phase_temps(',
             'def plan_corridor_f(',
             'def corridor_step(',
             'HUNT-668', 'HUNT-669', 'HUNT-670',
             'HUNT-675', 'HUNT-677', 'HUNT-680',
             'HUNT-682', 'HUNT-684')
    check('HUNT-668..684 static: core carries the '
          'round 88 helpers and comments',
          all(n in core for n in names),
          [n for n in names if n not in core])
    names = ('def plan_from_actual_detail(',
             'def seg_button_classes(',
             'closest to plan',
             'HUNT-671', 'HUNT-672', 'HUNT-673',
             'HUNT-674', 'HUNT-678', 'HUNT-679',
             'HUNT-681', 'HUNT-683')
    check('HUNT-671..683 static: batches carries '
          'plan detail, guide and seg classes',
          all(n in batches for n in names),
          [n for n in names if n not in batches])
    seg = artisan.split('def import_upload')[1] \
        .split('\ndef ')[0]
    check('HUNT-676 static: import_upload bumps '
          'HistoryEpoch through the broadcast helper',
          'batches._broadcast_refresh()' in seg
          and '_send_all_sessions' not in seg)
    check('HUNT-668..684 static: builder mirrors '
          'library and views',
          'def plan_from_actual_detail(' in builder
          and 'def bg_phase_temps(' in builder
          and 'def corridor_step(' in builder
          and 'seg_button_classes' in builder
          and 'CorridorRow' in builder
          and 'PlanCorridorF' in builder)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-682/684 static: setup creates the '
          'root tags, lab tags read numbers',
          "mem('BgPhaseDryTempF'" in setup
          and "mem('BgPhaseFcTempF'" in setup
          and "mem('PlanCorridorF'" in setup
          and isinstance(
              tag('[default]Roastery/BgPhaseDryTempF'),
              (int, float))
          and isinstance(
              tag('[default]Roastery/PlanCorridorF'),
              (int, float)))
    meta = json.load(open(VIEWS + '/MetaCard/view.json'))
    meta_text = json.dumps(meta)
    check('HUNT-681 static: guide binding triggers '
          'on plan JSON and target scalars, caption '
          'is Guide',
          'TargetPlanJson' in meta_text
          and 'TargetDryEndTempF' in meta_text
          and 'TargetDropTempF' in meta_text
          and 'HistoryEpoch' in meta_text
          and 'charge_guide_text' in meta_text)
    detail = json.load(
        open(VIEWS + '/BatchDetail/view.json'))
    seg_btns = []
    for name in ('SegLnButton', 'SegX2Button',
                 'SegX3Button', 'SegGhostButton'):
        seg_btns += find_all(detail['root'], name)
    check('HUNT-683 static: segment buttons are '
          'native and bind selected classes on '
          'segMode',
          len(seg_btns) == 4 and all(
              b['type'] == 'ia.input.button'
              and 'seg_button_classes' in json.dumps(
                  b.get('propConfig', {}))
              and 'view.custom.segMode' in json.dumps(
                  b.get('propConfig', {}))
              for b in seg_btns))
    targets = json.load(
        open(VIEWS + '/SettingsTargets/view.json'))
    corr = (find_all(targets['root'],
                     'CorridorMinusButton')
            + find_all(targets['root'],
                       'CorridorPlusButton'))
    check('HUNT-684 static: corridor steppers are '
          'native buttons calling corridor_step',
          len(corr) == 2 and all(
              b['type'] == 'ia.input.button'
              and 'corridor_step' in json.dumps(b)
              for b in corr))
    bad = []
    for view_name in ('BatchDetail', 'MetaCard',
                      'SettingsTargets'):
        view = json.load(open(
            VIEWS + '/' + view_name + '/view.json'))
        for node in walk(view['root']):
            events = node.get('events') or {}
            dom = events.get('dom') or {}
            if 'onClick' in dom and node.get('type') \
                    != 'ia.input.button':
                bad.append((view_name,
                            node.get('meta', {})
                            .get('name'),
                            node.get('type')))
    check('static button guard: every onClick in '
          'changed views is a native button',
          not bad, bad)
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
dense = [(float(t), 200.0 + 0.34 * t)
         for t in range(0, 631, 10)]

def doc(ev):
    return {'events': ev}

base = {'charge': {'t': 0, 'tempF': 390},
        'dryEnd': {'t': 240, 'tempF': 300},
        'fcStart': {'t': 510, 'tempF': 385},
        'drop': {'t': 630, 'tempF': 415}}
# HUNT-671: middle after Drop drops by name.
ev = dict(base)
ev['dryEnd'] = {'t': 700, 'tempF': 300}
res['dry_late'] = rb.plan_from_actual_detail(dense, doc(ev))
ev = dict(base)
ev['fcStart'] = {'t': 700, 'tempF': 385}
res['fc_late'] = rb.plan_from_actual_detail(dense, doc(ev))
ev = dict(base)
ev['dryEnd'] = {'t': 510, 'tempF': 300}
ev['fcStart'] = {'t': 240, 'tempF': 385}
res['fc_early'] = rb.plan_from_actual_detail(dense, doc(ev))
ev = dict(base)
ev['charge'] = {'t': 9999, 'tempF': 390}
res['charge_t'] = rb.plan_from_actual_detail(dense, doc(ev))
# HUNT-672: junk numeric temps fall back.
res['junk'] = []
for junk in (0, -5, 49, 600):
    ev = dict(base)
    ev['charge'] = {'t': 0, 'tempF': junk}
    ev['drop'] = {'t': 630, 'tempF': junk}
    ev['dryEnd'] = {'t': 240, 'tempF': junk}
    res['junk'].append(
        rb.plan_from_actual_points(dense, doc(ev)))
# HUNT-673: late first sample, pre-charge sample,
# start window sample.
ev = {'drop': {'t': 630, 'tempF': 415}}
res['late'] = rb.plan_from_actual_points(
    [(300.0, 302.0), (630.0, 415.0)], doc(ev))
res['pre'] = rb.plan_from_actual_points(
    [(-60.0, 390.0), (0.0, 200.0), (630.0, 415.0)],
    doc(ev))
res['window'] = rb.plan_from_actual_points(
    [(30.0, 250.0), (300.0, 320.0), (630.0, 415.0)],
    doc(ev))
res['strict_pts'] = rb.plan_from_actual_points(
    [(True, '200'), ('600', 415)], doc(ev))
# HUNT-674: shape quarters, two land guard.
ev = {'charge': {'t': 0, 'tempF': 390},
      'drop': {'t': 630, 'tempF': 415}}
res['shape'] = rb.plan_from_actual_detail(dense, doc(ev))
gap = [(float(t), 200.0 + 0.34 * t)
       for t in range(0, 631, 10)
       if t <= 200 or t >= 400]
res['shape_gap'] = rb.plan_from_actual_detail(gap, doc(ev))
# HUNT-680: strict playback read and builder.
res['read'] = [
    rc._playback_event_read(
        {'t': '100', 'kind': 'Fan', 'level': 6}),
    rc._playback_event_read(
        {'t': 100, 'kind': 'Fan', 'level': '6'}),
    rc._playback_event_read(
        {'t': 100000, 'kind': 'Drop'}),
    rc._playback_event_read(
        {'t': 100, 'kind': 'Fan', 'level': 6})]
res['build_ev'] = rc.build_background_events(
    [(0, 5, 5), (100, True, 5.7), (200, 99, 5),
     (300, 6, 5), ('400', 7, 5), (500, '7', '5')],
    float('inf'))
res['build_drop'] = rc.build_background_events(
    [(0, 5, 5)], True)
# HUNT-675: similarity and analyzer across gaps.
res['sim'] = rb.bt_similarity(
    [(300.0, 302.0), (310.0, 305.0)], 630,
    [(0.0, 200.0), (600.0, 415.0)], 600)
res['sim_dense'] = rb.bt_similarity(
    dense, 630, dense, 630)
res['analyzer'] = rc.analyzer_values(
    [(0.0, 200.0), (600.0, 415.0)],
    [(0.0, 10.0), (600.0, 5.0)], 300)
# HUNT-683 classes.
res['seg_cls'] = [rb.seg_button_classes('x2', 'x2'),
                  rb.seg_button_classes('x2', 'ln')]
RESULT = res
""")
    check('HUNT-671 pure: Dry or FC after Drop '
          'drops by name, plan stands',
          out['dry_late']['points']
          == [[0.0, 390.0], [510.0, 385.0],
              [630.0, 415.0]]
          and out['dry_late']['dropped'] == ['Dry End']
          and out['fc_late']['dropped'] == ['FC Start']
          and len(out['fc_late']['points']) == 3, out)
    check('HUNT-671 pure: FC before Dry drops Dry '
          'by name (HUNT-730), charge time drops',
          out['fc_early']['dropped'] == ['Dry End']
          and out['charge_t']['dropped']
          == ['Charge time']
          and out['charge_t']['points'][0]
          == [0.0, 200.0], out)
    check('HUNT-672 pure: junk numeric temps at '
          'charge, Dry and drop fall back to curve',
          all(len(p) == 4 and p[0] == [0.0, 200.0]
              and p[-1][0] == 630.0
              for p in out['junk']), out['junk'])
    check('HUNT-673 pure: late first sample '
          'refuses, pre-charge sample ignored, '
          'start window anchors, strict points',
          out['late'] == []
          and out['pre'][0] == [0.0, 200.0]
          and out['window'][0] == [0.0, 250.0]
          and out['strict_pts'] == [], out)
    check('HUNT-674 pure: shape plan is five '
          'points at quarters, gap shape never '
          'four points',
          out['shape']['shape'] is True
          and len(out['shape']['points']) == 5
          and [p[0] for p in out['shape']['points']]
          == [0.0, 158.0, 315.0, 473.0, 630.0]
          and len(out['shape_gap']['points']) != 4,
          out)
    check('HUNT-680 pure: string and unbounded '
          'playback events are junk, valid reads',
          out['read'][:3] == [None, None, None]
          and out['read'][3][0] == 100.0, out)
    check('HUNT-680 pure: junk levels and inf or '
          'bool drop stage nothing, real change '
          'still fires once',
          out['build_ev'] == [
              {'t': 300.0, 'kind': 'Fan', 'level': 6,
               'from': 5}]
          and out['build_drop'] == [], out)
    check('HUNT-675 pure: similarity and analyzer '
          'read null across gaps, dense similarity '
          'zero',
          out['sim'] is None
          and out['sim_dense'] == 0.0
          and out['analyzer']['bt'] is None
          and out['analyzer']['ror'] is None, out)
    check('HUNT-683 pure: selected seg button '
          'filled, others ghost',
          'roast-btn-blue' in out['seg_cls'][0]
          and 'roast-btn-ghost' in out['seg_cls'][1],
          out)


def insert_doc(number, bean, doc, start='now()'):
    P.psql(
        "INSERT INTO batches (batch_number, "
        "roast_start, roast_end, bean_name, "
        "drop_temp_f, data) VALUES "
        "(%d, %s, now(), '%s', 410, '%s'::jsonb) "
        "ON CONFLICT (batch_number) DO UPDATE SET "
        "bean_name=EXCLUDED.bean_name, "
        "data=EXCLUDED.data, "
        "roast_start=EXCLUDED.roast_start"
        % (number, start, bean.replace("'", "''"),
           json.dumps(doc).replace("'", "''")))


def playback_checks():
    recover()
    out = probe(FAKE + """
rc.reset_batch()
evs = [{'t': 300, 'kind': 'Fan', 'level': 6},
       {'t': 310, 'kind': 'Heat', 'level': 7},
       {'t': 630, 'kind': 'Drop', 'level': None}]
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(evs)])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True)])
seq = []
def snap(label):
    v = rc.read_members(['PlaybackText',
                         'PlaybackActive',
                         'SuggestionText',
                         'SuggestionActive',
                         '_PlaybackFiredJson'])
    seq.append([label, v['PlaybackText'],
                v['SuggestionText'],
                v['_PlaybackFiredJson']])
# HUNT-668 overlap dismiss.
rc.evaluate_playback(300.0, 275)
snap('fan_aid')
rc.dismiss_prompt()
rc.evaluate_playback(300.0, 285)
snap('heat_aid')
rc.evaluate_playback(300.0, 295)
snap('heat_aid2')
rc.evaluate_playback(300.0, 300)
snap('fan_due')
rc.dismiss_prompt()
rc.evaluate_playback(300.0, 305)
snap('heat_aid3')
# HUNT-669 toggle off and on mid countdown.
rc.reset_batch()
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(evs)])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True)])
rc.evaluate_playback(300.0, 280)
snap('toggle_aid')
rc.write_members([('PlaybackEnabled', False)])
rc.evaluate_playback(300.0, 282)
snap('toggle_off')
rc.write_members([('PlaybackEnabled', True)])
rc.evaluate_playback(300.0, 285)
snap('toggle_on')
# HUNT-669 ghost swap away and back.
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(
        [{'t': 600, 'kind': 'Fan', 'level': 6}])])
rc.evaluate_playback(300.0, 285)
snap('swap_away')
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(evs)])
rc.evaluate_playback(300.0, 285)
snap('swap_back')
# HUNT-670 suggestion covered by countdown.
rc.write_members([
    ('SuggestionText',
     'BT crossed 300 F, stamp Dry End?'),
    ('SuggestionActive', True),
    ('SuggestionKind', 'DryEnd'),
    ('_DrySuggested', True)])
rc.dismiss_prompt()
snap('sug_kept')
rc.dismiss_prompt()
snap('sug_dismissed')
# HUNT-677 countdown clears off Roasting, due
# prompt stands.
rc.reset_batch()
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(
        [{'t': 630, 'kind': 'Drop', 'level': None}])])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True)])
rc.evaluate_playback(300.0, 618)
snap('drop_aid')
rc.write_members([('State', 'Dropped')])
rc.evaluate_playback(300.0, 620)
snap('drop_cleared')
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(evs)])
rc.write_members([('State', 'Roasting')])
rc.evaluate_playback(300.0, 300)
snap('due_again')
rc.write_members([('State', 'Complete')])
rc.evaluate_playback(300.0, 301)
snap('due_stands')
RESULT = seq
""")
    by = dict((row[0], row) for row in out)
    check('HUNT-668 live: dismissed Fan countdown '
          'does not suppress Heat countdown',
          by['fan_aid'][1] == 'In 25s: Fan 6'
          and by['heat_aid'][1] == 'In 25s: Heat 7'
          and by['heat_aid2'][1] == 'In 15s: Heat 7'
          and by['fan_due'][1] == 'Background: Fan 6'
          and by['heat_aid3'][1] == 'In 5s: Heat 7',
          out)
    check('HUNT-669 live: aid key written on '
          'dismiss only, toggle and ghost swap do '
          'not silence the countdown',
          'aid:' not in (by['toggle_aid'][3] or '')
          and by['toggle_off'][1] == ''
          and by['toggle_on'][1] == 'In 15s: Fan 6'
          and by['swap_away'][1] == ''
          and by['swap_back'][1] == 'In 15s: Fan 6',
          out)
    check('HUNT-670 live: dismissing the countdown '
          'keeps the covered suggestion, second '
          'tap dismisses it',
          by['sug_kept'][1] == ''
          and 'stamp Dry End' in by['sug_kept'][2]
          and by['sug_dismissed'][2] == '', out)
    check('HUNT-677 live: countdown clears after '
          'Drop, due prompt stands off Roasting',
          by['drop_aid'][1] == 'In 12s: Drop'
          and by['drop_cleared'][1] == ''
          and by['due_stands'][1]
          == 'Background: Fan 6', out)
    recover()


def plan_checks():
    recover()
    # Shape source: charge and drop only.
    insert_doc(8891, 'R88 Shape', {
        'batchNumber': 8891, 'beanName': 'R88 Shape',
        'metadata': {'BeanName': 'R88 Shape'},
        'events': {'charge': {'t': 0, 'tempF': 390},
                   'drop': {'t': 630, 'tempF': 415}},
        'totalSec': 630})
    # Genuine Dry only source.
    insert_doc(8892, 'R88 Dry', {
        'batchNumber': 8892, 'beanName': 'R88 Dry',
        'metadata': {'BeanName': 'R88 Dry'},
        'events': {'charge': {'t': 0, 'tempF': 390},
                   'dryEnd': {'t': 200, 'tempF': 295},
                   'drop': {'t': 600, 'tempF': 410}},
        'totalSec': 600})
    for number in (8891, 8892):
        for t in range(0, 631, 10):
            P.psql("INSERT INTO batch_series "
                   "(batch_number, t_offset_sec, "
                   "bean_temp_f) VALUES "
                   "(%d, %d, %.2f)"
                   % (number, t, 200.0 + 0.34 * t))
    out = probe(FAKE + """
res = {}
rc.reset_batch()
rc.write_members([('TargetDryEndSec', 240),
                  ('TargetDryEndTempF', 300.0),
                  ('TargetFCSec', 510),
                  ('TargetFCTempF', 385.0),
                  ('FanLevel', 7), ('HeatLevel', 8)])
system.tag.writeBlocking(
    [rc.ROAST_AGAIN_SOURCE_TAG,
     rc.ROAST_AGAIN_OUTCOME_TAG],
    [8892, 'source outcome'])
s = mk()
s.view.custom.selBatchNumber = 8891
rb.plan_from_curve(s)
w = ws()
res['shape'] = {
    'plan': plan(), 'dry_sec': w['TargetDryEndSec'],
    'dry_temp': w['TargetDryEndTempF'],
    'fc_sec': w['TargetFCSec'],
    'fc_temp': w['TargetFCTempF'],
    'fan': w['FanLevel'], 'heat': w['HeatLevel'],
    'ra_source': system.tag.readBlocking(
        [rc.ROAST_AGAIN_SOURCE_TAG])[0].value,
    'ra_outcome': system.tag.readBlocking(
        [rc.ROAST_AGAIN_OUTCOME_TAG])[0].value}
# Backup round trip preserves shape coherence.
saved = rc.backup_settings()
rc.write_members([('TargetDryEndTempF', 310.0),
                  ('TargetPlanJson', '')])
pairs = rc.validate_backup_settings(saved)
rc.apply_backup_settings(pairs)
w = ws()
res['shape_backup'] = {
    'plan': plan(), 'dry_temp': w['TargetDryEndTempF'],
    'fc_temp': w['TargetFCTempF'],
    'corridor': saved.get('PlanCorridorF')}
# Genuine Dry anchor lands in its scalar.
s = mk()
s.view.custom.selBatchNumber = 8892
rb.plan_from_curve(s)
w = ws()
res['dry'] = {'plan': plan(),
              'dry_sec': w['TargetDryEndSec'],
              'dry_temp': w['TargetDryEndTempF'],
              'fc_temp': w['TargetFCTempF']}
doc = rb.build_document()
res['doc_target'] = doc['target']
RESULT = res
""")
    check('HUNT-674 live: shape plan five points, '
          'Dry and FC scalars untouched',
          len(out['shape']['plan']) == 5
          and int(out['shape']['dry_sec']) == 240
          and float(out['shape']['dry_temp']) == 300.0
          and int(out['shape']['fc_sec']) == 510
          and float(out['shape']['fc_temp']) == 385.0,
          out)
    check('HUNT-678 live: Plan from Curve clears '
          'foreign Roast Again staging and levels',
          int(out['shape']['ra_source'] or 0) == 0
          and out['shape']['ra_outcome'] == ''
          and int(out['shape']['fan']) == 5
          and int(out['shape']['heat']) == 5, out)
    check('HUNT-674 live: backup round trip '
          'preserves shape plan and thresholds, '
          'corridor rides the backup',
          len(out['shape_backup']['plan']) == 5
          and float(out['shape_backup']['dry_temp'])
          == 300.0
          and float(out['shape_backup']['fc_temp'])
          == 385.0
          and float(out['shape_backup']['corridor'])
          == 5.0, out)
    check('HUNT-674 live: genuine Dry anchor lands '
          'in scalar and saved document target, FC '
          'threshold stands',
          out['dry']['plan'] == [[0.0, 390.0],
                                 [200.0, 295.0],
                                 [600.0, 410.0]]
          and int(out['dry']['dry_sec']) == 200
          and float(out['dry']['dry_temp']) == 295.0
          and float(out['dry']['fc_temp']) == 385.0
          and int(out['doc_target']['dryEndSec'])
          == 200
          and float(out['doc_target']['dryEndTempF'])
          == 295.0, out)
    recover()


def guide_checks():
    recover()
    # Older batch matches the default plan anchors;
    # newer batch is far from them.
    insert_doc(8891, 'R88 Guide', {
        'batchNumber': 8891, 'beanName': 'R88 Guide',
        'metadata': {'BeanName': 'R88 Guide'},
        'events': {'charge': {'t': 0, 'tempF': 200},
                   'dryEnd': {'t': 240, 'tempF': 300},
                   'fcStart': {'t': 510, 'tempF': 385},
                   'drop': {'t': 630, 'tempF': 415}},
        'totalSec': 630},
        start="now() - interval '3 days'")
    insert_doc(8892, 'R88 Guide', {
        'batchNumber': 8892, 'beanName': 'R88 Guide',
        'metadata': {'BeanName': 'R88 Guide'},
        'events': {'charge': {'t': 0, 'tempF': 390},
                   'fcStart': {'t': 400, 'tempF': 360},
                   'drop': {'t': 500, 'tempF': 400}},
        'totalSec': 500},
        start="now() - interval '1 day'")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R88 Guide'),
                  ('BatchNumber', 1042)])
first = rb.charge_guide_text()
# Plan edit toward the newer roast re-picks it.
rc.set_target_plan([(0, 390), (240, 300),
                    (400, 360), (500, 400)])
second = rb.charge_guide_text()
RESULT = {'first': first, 'second': second}
""")
    check('HUNT-681 live: guide picks closest to '
          'plan over most recent, plan edit re-picks',
          out['first'].startswith(
              'Batch 8891, closest to plan:')
          and out['second'].startswith('Batch 8892:'),
          out)
    recover()


def bg_and_corridor_checks():
    recover()
    out = probe(FAKE + """
res = {}
rc.reset_batch()
rc.stage_bg_phases(240, 510, 630, 295.0, 380.0)
res['staged'] = system.tag.readBlocking(
    [rc.BG_PHASE_DRY_TEMP_TAG,
     rc.BG_PHASE_FC_TEMP_TAG])
res['staged'] = [qv.value for qv in res['staged']]
rc.write_members([('PhaseFromBg', False)])
res['off'] = rc.bg_phase_temps()
rc.write_members([('PhaseFromBg', True)])
res['on'] = rc.bg_phase_temps()
# Suggestion threshold follows the ghost temp.
rc.write_members([
    ('State', 'Roasting'),
    ('TurningPointElapsedSec', 90),
    ('DryEndElapsedSec', -1),
    ('FirstCrackStartElapsedSec', -1),
    ('FirstCrackEndElapsedSec', -1),
    ('SuggestDryEndEnabled', True),
    ('SuggestFcEnabled', True),
    ('_DrySuggested', False),
    ('_FcSuggested', False),
    ('SuggestionActive', False),
    ('PlaybackActive', False),
    ('TargetDryEndTempF', 300.0),
    ('TargetFCTempF', 385.0)])
rc.evaluate_suggestions(296.0, 240)
v = rc.read_members(['SuggestionText',
                     'SuggestionActive'])
res['suggestion'] = [v['SuggestionText'],
                     v['SuggestionActive']]
rc.clear_background()
res['cleared'] = [qv.value for qv in
                  system.tag.readBlocking(
                      [rc.BG_PHASE_DRY_TEMP_TAG,
                       rc.BG_PHASE_FC_TEMP_TAG])]
# Deviation tile across a ghost gap (HUNT-675).
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON],
    [system.util.jsonEncode(
        [[0, 200.0], [600, 415.0]])])
rc.update_bg_deviation(300.0, 300)
res['dev_gap'] = rc.read_members(
    ['BgDeviationText'])['BgDeviationText']
rc.update_bg_deviation(210.0, 0)
res['dev_exact'] = rc.read_members(
    ['BgDeviationText'])['BgDeviationText']
# Corridor step, clamp and overlay width.
system.tag.writeBlocking([rc.PLAN_CORRIDOR_TAG],
                         [5.0])
rc.corridor_step(3)
res['corridor'] = rc.plan_corridor_f()
rc.build_overlays()
ds = system.tag.readBlocking([rc.TARGET_DS])[0].value
res['width'] = (ds.getValueAt(0, 'planHi')
                - ds.getValueAt(0, 'planLo'))
for _i in range(20):
    rc.corridor_step(1)
res['corridor_max'] = rc.plan_corridor_f()
system.tag.writeBlocking([rc.PLAN_CORRIDOR_TAG],
                         [99.0])
res['corridor_junk'] = rc.plan_corridor_f()
system.tag.writeBlocking([rc.PLAN_CORRIDOR_TAG],
                         [0.0])
res['corridor_low'] = rc.plan_corridor_f()
system.tag.writeBlocking([rc.PLAN_CORRIDOR_TAG],
                         [5.0])
# HistoryEpoch bump through broadcast (HUNT-676).
before = system.tag.readBlocking(
    [rc.HISTORY_EPOCH_TAG])[0].value
rb._broadcast_refresh()
after = system.tag.readBlocking(
    [rc.HISTORY_EPOCH_TAG])[0].value
res['epoch'] = [before, after]
RESULT = res
""")
    check('HUNT-682 live: ghost phase temps stage, '
          'gate on PhaseFromBg, clear with ghost',
          out['staged'] == [295.0, 380.0]
          and out['off'] == [None, None]
          and out['on'] == [295.0, 380.0]
          and out['cleared'] == [0.0, 0.0], out)
    check('HUNT-682 live: Dry suggestion fires at '
          'ghost temp below the saved scalar',
          out['suggestion'][1] is True
          and '295' in out['suggestion'][0], out)
    check('HUNT-675 live: deviation tile null '
          'across ghost gap, exact sample reads',
          out['dev_gap'] == '--'
          and out['dev_exact'] == '+10.0 F', out)
    check('HUNT-684 live: corridor steps, overlay '
          'width follows, clamps at 15, junk reads '
          'the 5 F default',
          float(out['corridor']) == 8.0
          and abs(float(out['width']) - 16.0) < 0.01
          and float(out['corridor_max']) == 15.0
          and float(out['corridor_junk']) == 15.0
          and float(out['corridor_low']) == 1.0, out)
    check('HUNT-676 live: broadcast bumps '
          'HistoryEpoch',
          int(out['epoch'][1]) == int(out['epoch'][0]) + 1,
          out)
    recover()


def _click_button(pg, text):
    """Click a visible button by component path:
    locate its data-component-path from the DOM,
    then click that path."""
    path = pg.evaluate("""(text) => {
      for (const b of document.querySelectorAll(
          'button')) {
        if ((b.innerText || '').trim() === text
            && b.offsetParent !== null) {
          return b.getAttribute(
            'data-component-path');
        }
      }
      return null;
    }""", text)
    if not path:
        return False
    pg.locator('[data-component-path="%s"]' % path) \
        .first.click()
    return True


def _button_classes(pg, text):
    return pg.evaluate("""(text) => {
      for (const b of document.querySelectorAll(
          'button')) {
        if ((b.innerText || '').trim() === text
            && b.offsetParent !== null) {
          return b.className;
        }
      }
      return '';
    }""", text)


def ui_checks():
    from playwright.sync_api import sync_playwright
    recover()
    insert_doc(8891, 'R88 UI', {
        'batchNumber': 8891, 'beanName': 'R88 UI',
        'metadata': {'BeanName': 'R88 UI'},
        'events': {'charge': {'t': 0, 'tempF': 390},
                   'dryEnd': {'t': 240, 'tempF': 300},
                   'fcStart': {'t': 510, 'tempF': 385},
                   'drop': {'t': 630, 'tempF': 415}},
        'totalSec': 630})
    for t in range(0, 631, 10):
        P.psql("INSERT INTO batch_series "
               "(batch_number, t_offset_sec, "
               "bean_temp_f) VALUES (8891, %d, %.2f)"
               % (t, 200.0 + 0.34 * t))
    probe(FAKE + """
rc.reset_batch()
rb.stage_detail(8891)
system.tag.writeBlocking(
    ['[default]Roastery/SelectedBatchNumber'],
    [8891])
RESULT = 1
""")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=['--no-sandbox'])
        try:
            ctx = browser.new_context(
                viewport={'width': 360,
                          'height': 1600})
            pg = ctx.new_page()
            pg.goto(BASE + '/log/detail',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            clicked = _click_button(pg, 'x3')
            pg.wait_for_timeout(2500)
            cls = _button_classes(pg, 'x3')
            cls_x2 = _button_classes(pg, 'x2')
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS + '/r88-detail-360-dark.png',
                full_page=True)
            check('HUNT-683 UI: x3 segment button '
                  'click by component path shows '
                  'selected state at 360 dark',
                  clicked
                  and 'roast-btn-blue' in cls
                  and 'roast-btn-blue' not in cls_x2
                  and overflow <= 361
                  and not R81._overlaps(btns),
                  (cls, cls_x2, overflow))
            clicked = _click_button(
                pg, 'Plan from Curve')
            pg.wait_for_timeout(3000)
            plan_json = tag(B + 'TargetPlanJson')
            pg.screenshot(
                path=SHOTS + '/r88-plan-360-dark.png',
                full_page=True)
            check('HUNT-671 UI: Plan from Curve '
                  'click stages the anchored plan',
                  clicked
                  and json.loads(plan_json) == [
                      [0.0, 390.0], [240.0, 300.0],
                      [510.0, 385.0], [630.0, 415.0]],
                  plan_json)
            pg.goto(BASE + '/settings',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            body = pg.evaluate(
                '() => document.body.innerText')
            clicked = _click_button(pg, '+')
            pg.wait_for_timeout(2500)
            corridor = tag(
                '[default]Roastery/PlanCorridorF')
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS
                + '/r88-targets-360-dark.png',
                full_page=True)
            check('HUNT-684 UI: corridor stepper on '
                  'Settings Targets at 360 dark, '
                  'fits width, no dock overlap',
                  'PLAN CORRIDOR' in body.upper()
                  and clicked
                  and float(corridor) == 6.0
                  and overflow <= 361
                  and not R81._overlaps(btns),
                  (body[:300], corridor, overflow))
        finally:
            browser.close()
    recover()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Light'),
                  ('[default]Roastery/PlanCorridorF',
                   5.0)])
    time.sleep(0.4)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=['--no-sandbox'])
        try:
            ctx = browser.new_context(
                viewport={'width': 320,
                          'height': 1600})
            pg = ctx.new_page()
            pg.goto(BASE + '/settings',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            body = pg.evaluate(
                '() => document.body.innerText')
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS
                + '/r88-targets-320-light.png',
                full_page=True)
            check('HUNT-684 UI: corridor row fits '
                  '320 light, no dock overlap',
                  'PLAN CORRIDOR' in body.upper()
                  and overflow <= 321
                  and not R81._overlaps(btns),
                  (body[:300], overflow))
            pg.goto(BASE + '/',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            body = pg.evaluate(
                '() => document.body.innerText')
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS + '/r88-roast-320-light.png',
                full_page=True)
            check('HUNT-681 UI: Guide caption on '
                  'Roast page at 320 light, fits '
                  'width, no dock overlap',
                  'GUIDE' in body.upper()
                  and overflow <= 321
                  and not R81._overlaps(btns),
                  (body[:400], overflow))
        finally:
            browser.close()
            P.write_tags(
                [('[default]Roastery/AppSettings/'
                  'ThemeMode', 'System')])
            recover()


def restore_baseline():
    R81.restore_baseline()
    P.write_tags([('[default]Roastery/'
                   'ProjectionLineText', 'Proj: --'),
                  ('[default]Roastery/'
                   'PhaseGainLineText',
                   u'Dry -- \u00b7 Mai -- '
                   u'\u00b7 Dev --'),
                  ('[default]Roastery/'
                   'SelectedBatchNumber', 1042),
                  ('[default]Roastery/'
                   'DetailAnalyzer/Sec', -1),
                  ('[default]Roastery/BgPhaseDryTempF',
                   0.0),
                  ('[default]Roastery/BgPhaseFcTempF',
                   0.0),
                  ('[default]Roastery/PlanCorridorF',
                   5.0),
                  (B + 'AnalyzerSec', -1),
                  (B + 'FanLevel', 5),
                  (B + 'HeatLevel', 5),
                  (B + 'PhaseFromBg', False),
                  (B + 'BgPhaseDrySec', -1),
                  (B + 'BgPhaseFcSec', -1),
                  (B + 'BgPhaseDropSec', -1),
                  (B + 'DisplaySmoothing', 0),
                  (B + 'DispAxisFormat', 'm:ss'),
                  (B + 'PlaybackText', ''),
                  (B + 'PlaybackActive', False),
                  (B + 'SuggestionText', ''),
                  (B + 'SuggestionActive', False),
                  (B + 'SimSeeking', False)])
    time.sleep(0.6)


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        playback_checks()
        plan_checks()
        guide_checks()
        bg_and_corridor_checks()
        ui_checks()
    finally:
        R81.probe_teardown()
    restore_baseline()
    R81.final_checks()
    check('final: corridor 5, bg phase temps '
          'cleared, PhaseFromBg off',
          float(tag('[default]Roastery/'
                    'PlanCorridorF')) == 5.0
          and float(tag('[default]Roastery/'
                        'BgPhaseDryTempF')) == 0.0
          and float(tag('[default]Roastery/'
                        'BgPhaseFcTempF')) == 0.0
          and tag(B + 'PhaseFromBg') is False)
    print('R88 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
