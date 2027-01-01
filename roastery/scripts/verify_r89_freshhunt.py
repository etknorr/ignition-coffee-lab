#!/usr/bin/env python3
"""Round 89 verification. Fixes HUNT-686 to 697 and 703
from the round 89 hunts: guide thin record
penalty, guide scores all coherent batches,
junk scalars and non four point plans cannot
steer the guide, ghost phase temps share the
band ordered seconds gate and refuse inverted
or floor pairs, a standing ghost suggestion
comes down when its threshold goes away,
corridor label reads the clamped width, stamp
at second 0 reads stamped, segment ghost RoR
and BT similarity coverage floors, unsorted
ghost JSON sorts at the shared decode, AUC
guide waits for BT above the base. Features
HUNT-698 phase average RoR chart series live
and detail, HUNT-699 plan RoR negative reads
null, HUNT-700 analyzer RoRoR delta text,
HUNT-701 AUC target from background, HUNT-702
analyzer A/B chart lines."""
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
BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r89-shots'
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


def insert_doc(number, bean, doc, start='now()'):
    P.psql(
        "INSERT INTO batches (batch_number, roast_start, "
        "roast_end, bean_name, drop_temp_f, data) VALUES "
        "(%d, %s, now(), '%s', 410, '%s'::jsonb) "
        "ON CONFLICT (batch_number) DO UPDATE SET "
        "bean_name=EXCLUDED.bean_name, "
        "data=EXCLUDED.data, "
        "roast_start=EXCLUDED.roast_start"
        % (number, start, bean.replace("'", "''"),
           json.dumps(doc).replace("'", "''")))


def ev_doc(number, bean, charge, dry, fc, drop, tp=None):
    doc = {'batchNumber': number, 'beanName': bean,
           'metadata': {'BeanName': bean},
           'events': {
               'charge': {'t': 0, 'tempF': charge},
               'dryEnd': {'t': dry[0], 'tempF': dry[1]},
               'fcStart': {'t': fc[0], 'tempF': fc[1]},
               'drop': {'t': drop[0], 'tempF': drop[1]}},
           'totalSec': drop[0]}
    if tp:
        doc['turningPoint'] = {'t': tp[0], 'tempF': tp[1]}
    return doc


def static_checks():
    core = src(CORE)
    batches = src(BATCHES)
    builder = src(BUILDER)
    names = ('def phase_avg_ror_segments(',
             'def auc_target_fmin(',
             'def corridor_label_text(',
             'def analyzer_mark_items(',
             'def _clear_stale_suggestion(',
             'AUC_TARGET_FROM_BG_TAG',
             "'phaseRor'",
             'HUNT-690', 'HUNT-691', 'HUNT-692',
             'HUNT-693', 'HUNT-694', 'HUNT-696',
             'HUNT-697', 'HUNT-698', 'HUNT-699',
             'HUNT-700', 'HUNT-701', 'HUNT-702')
    check('HUNT-690..702 static: core carries the '
          'round 89 helpers and comments',
          all(n in core for n in names),
          [n for n in names if n not in core])
    names = ('HUNT-686', 'HUNT-687', 'HUNT-688',
             'HUNT-689', 'HUNT-695', 'HUNT-698',
             'HUNT-703', '(7 - _n) * 9.0',
             'phaseRorSegments')
    check('HUNT-686..698 static: batches carries '
          'guide, coverage and detail segments',
          all(n in batches for n in names),
          [n for n in names if n not in batches])
    check('HUNT-698 static: LIVE_COLS 30, plot9 '
          'appended last (r104)',
          "'planHi', 'planLo', 'planRor', 'bgDelta',"
          in core
          and "'phaseRor', 'rorProj', 'plot1', 'plot2'," in core
          and "'aucBase', 'aucArea']" in core)
    check('HUNT-694 static: no or -1 stamp reads '
          'remain in core',
          'or -1) < 0' not in core)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-701 static: setup creates the root '
          'tag, lab tag reads a bool',
          "mem('AucTargetFromBg'" in setup
          and isinstance(
              tag('[default]Roastery/AucTargetFromBg'),
              bool))
    for view_name, chart_names in (
            ('RoastPage', ('RoastChart', 'RoastChart')),
            ('BatchDetail',
             ('DetailChart', 'DetailChartPhone'))):
        view = json.load(open(
            VIEWS + '/' + view_name + '/view.json'))
        charts = []
        for nm in set(chart_names):
            charts += find_all(view['root'], nm)
        ok = len(charts) == 2
        for ch in charts:
            series = ch['props']['series']
            phase = [x for x in series
                     if x['value'] == 'phaseRor']
            ok = ok and len(phase) == 1 \
                and phase[0]['label'] == 'Phase RoR' \
                and phase[0]['advanced']['yAxis'] == 1 \
                and phase[0]['advanced'][
                    'connectNulls'] is False \
                and phase[0]['smooth'] is False
            refs = [v for k, v in ch.get(
                'propConfig', {}).items()
                if 'referenceLines.items' in k]
            ok = ok and len(refs) == 1 \
                and refs[0]['binding']['type'] == 'expr' \
                and 'analyzerMarkA' in refs[0][
                    'binding']['config']['expression'] \
                and 'analyzerMarkB' in refs[0][
                    'binding']['config']['expression']
        check('HUNT-698/702 static: %s charts carry '
              'Phase RoR on RoR axis, marks trigger '
              'reference lines' % view_name, ok)
    auc = json.load(open(VIEWS + '/SettingsAuc/view.json'))
    ghost_check = find_all(auc['root'],
                           'AucGhostTargetCheck')
    check('HUNT-701 static: Settings AUC ghost '
          'target toggle binds the root tag',
          len(ghost_check) == 1
          and ghost_check[0]['type']
          == 'ia.input.checkbox'
          and 'AucTargetFromBg' in json.dumps(
              ghost_check[0])
          and 'check_in_root' in builder)
    targets = json.load(
        open(VIEWS + '/SettingsTargets/view.json'))
    corr = find_all(targets['root'], 'CorridorVal')
    check('HUNT-693 static: corridor label reads '
          'through corridor_label_text',
          len(corr) == 1
          and 'corridor_label_text' in json.dumps(corr)
          and 'corridor_label_text' in builder)
    bad = []
    for view_name in ('RoastPage', 'BatchDetail',
                      'SettingsAuc', 'SettingsTargets'):
        view = json.load(open(
            VIEWS + '/' + view_name + '/view.json'))
        for node in walk(view['root']):
            dom = (node.get('events') or {}).get(
                'dom') or {}
            if 'onClick' in dom and node.get('type') \
                    != 'ia.input.button':
                bad.append((view_name,
                            node.get('meta', {}).get(
                                'name')))
    check('static button guard: every onClick in '
          'changed views is a native button',
          not bad, bad)
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
# HUNT-698 segments agree with the gain line.
args = ('Roasting', 600, 400.0, 0.0, 90, 180.0,
        240, 300.0, 510, 385.0, -1, 0.0)
res['segs'] = rc.phase_avg_ror_segments(*args)
res['gain'] = rc.phase_gain_line_text(*args)
res['segs_absent'] = rc.phase_avg_ror_segments(
    'Roasting', 600, 400.0, 0.0, 90, 180.0,
    -1, 0.0, 510, 385.0, -1, 0.0)
res['segs_greens'] = rc.phase_avg_ror_segments(
    'Roasting', 300, 320.0, 70.0, 90, 180.0,
    240, 300.0, -1, 0.0, -1, 0.0)
res['gain_idle'] = rc.phase_gain_line_text(
    'Idle', 0, 0.0, 0.0, -1, 0.0, -1, 0.0,
    -1, 0.0, -1, 0.0)
# HUNT-700 RoRoR.
pts = [(0.0, 200.0), (120.0, 260.0), (330.0, 344.0)]
rors = [(0.0, 30.0), (120.0, 24.0), (330.0, 21.9)]
res['delta'] = rc.analyzer_mark_delta(pts, rors, 120, 330)
res['delta_rev'] = rc.analyzer_mark_delta(
    pts, rors, 330, 120)
res['delta_dash'] = rc.analyzer_mark_delta(
    pts, [(0.0, None)], 120, 330)
# HUNT-696 sorted decode.
res['bg_pairs'] = rc._bg_pairs(
    '[[120, 250], [0, 200], [60, 220], [180, 280]]')
# HUNT-695 coverage floors.
doc = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                  'fcStart': {'t': 510, 'tempF': 385},
                  'drop': {'t': 630, 'tempF': 415}}}
curve = [(float(t), 300.0 + 0.3 * (t - 240))
         for t in range(240, 631, 10)]
vrors = [(t, 20.0) for t, v in curve]
thin = rb.segment_analysis(
    doc, curve, vrors, 'ghost', curve,
    [(240.0, 21.0)], 'g')
res['seg_thin'] = [thin['summary'], thin['rmseRor']]
dense = rb.segment_analysis(
    doc, curve, vrors, 'ghost', curve, vrors, 'g')
res['seg_dense'] = [dense['summary'], dense['rmseRor']]
res['sim_one'] = rb.bt_similarity(
    [(630.0, 410.0)], 630, [(0.0, 200.0),
    (630.0, 400.0)], 630)
fg19 = [(float(t), 300.0) for t in range(240, 430, 10)]
fg20 = [(float(t), 300.0) for t in range(240, 440, 10)]
bg = [(float(t), 300.0) for t in range(0, 631, 10)]
res['sim_19'] = rb.bt_similarity(fg19, 420, bg, 420, 240)
res['sim_20'] = rb.bt_similarity(fg20, 430, bg, 430, 240)
# HUNT-693 corridor label.
res['corr'] = [rc.corridor_label_text(v) for v in
               (99.0, 0.0, -5.0, 5.5, 5.0, 15.0,
                'junk', None, True)]
RESULT = res
""")
    segs = out['segs']
    check('HUNT-698 pure: phase segments match gain '
          'line math, in-progress to live BT',
          abs(segs[0][4] - 48.0) < 0.01
          and abs(segs[1][4] - 85.0 / 4.5) < 0.01
          and abs(segs[2][4] - 10.0) < 0.01
          and segs[2][2] == 600.0
          and 'Dry +120F 48/m' in out['gain']
          and 'Mai +85F 19/m' in out['gain']
          and 'Dev +15F 10/m' in out['gain'], out)
    check('HUNT-698 pure: absent phases null, '
          'greens Drying starts at 0, idle text',
          out['segs_absent'][0][4] is None
          and out['segs_absent'][1][4] is None
          and out['segs_absent'][2][4] is not None
          and out['segs_greens'][0][1] == 0.0
          and abs(out['segs_greens'][0][4]
                  - 230.0 / 4.0) < 0.01
          and out['gain_idle'].startswith('Dry --'),
          out)
    check('HUNT-700 pure: RoRoR field, reversed '
          'sign, dash without RoR',
          out['delta'] == '3:30  +84.0F  avgRoR 24.0'
          '  dRoR -2.1  RoRoR -0.6/m'
          and out['delta_rev'] == '-3:30  -84.0F  '
          'avgRoR 24.0  dRoR +2.1  RoRoR -0.6/m'
          and out['delta_dash'].endswith('RoRoR --'),
          out)
    check('HUNT-696 pure: ghost decode sorts',
          [p[0] for p in out['bg_pairs']]
          == [0.0, 60.0, 120.0, 180.0], out)
    check('HUNT-695 pure: segment ghost RoR dash '
          'under 20 paired, number when dense',
          'RoR --' in out['seg_thin'][0]
          and out['seg_thin'][1] is None
          and 'RoR 0.0' in out['seg_dense'][0]
          and out['seg_dense'][1] == 0.0, out)
    check('HUNT-695 pure: similarity floor at 20 '
          'paired samples',
          out['sim_one'] is None
          and out['sim_19'] is None
          and out['sim_20'] == 0.0, out)
    check('HUNT-693 pure: corridor label clamped, '
          'fractional honest, junk default',
          out['corr'] == ['15 F', '1 F', '1 F',
                          '5.5 F', '5 F', '15 F',
                          '5 F', '5 F', '5 F'], out)


def guide_checks():
    recover()
    bean = 'R89 Guide'
    insert_doc(8891, bean, ev_doc(
        8891, bean, 200, (240, 300), (510, 385),
        (630, 415)), "now() - interval '5 days'")
    insert_doc(8892, bean, ev_doc(
        8892, bean, 210, (250, 305), (520, 390),
        (640, 420)), "now() - interval '1 day'")
    thin = {'batchNumber': 8893, 'beanName': bean,
            'metadata': {'BeanName': bean},
            'events': {'charge': {'t': 0, 'tempF': 200}},
            'turningPoint': {'t': 90, 'tempF': 180},
            'totalSec': 90}
    insert_doc(8893, bean, thin,
               "now() - interval '1 hour'")
    cap_bean = 'R89 Cap'
    insert_doc(8801, cap_bean, ev_doc(
        8801, cap_bean, 200, (240, 300), (510, 385),
        (630, 415)), "now() - interval '60 days'")
    for i in range(8802, 8827):
        insert_doc(i, cap_bean, ev_doc(
            i, cap_bean, 390, (100, 250), (300, 340),
            (400, 380)),
            "now() - interval '%d days'" % (8827 - i))
    plan_bean = 'R89 Plan5'
    insert_doc(8894, plan_bean, ev_doc(
        8894, plan_bean, 210, (300, 320), (450, 370),
        (640, 420)), "now() - interval '2 days'")
    insert_doc(8895, plan_bean, ev_doc(
        8895, plan_bean, 210, (240, 300), (510, 385),
        (640, 420)), "now() - interval '1 day'")
    out = probe(FAKE + """
res = {}
rc.write_members([('BeanName', 'R89 Guide'),
                  ('BatchNumber', 1042)])
res['thin'] = rb.charge_guide_text()
# HUNT-688 junk scalars written straight to tags.
rc.write_members([('TargetDryEndTempF', 9999.0),
                  ('TargetDryEndSec', -9999),
                  ('TargetFCTempF', -500.0)])
res['junk'] = rb.charge_guide_text()
rc.write_members([('TargetDryEndTempF', 300.0),
                  ('TargetDryEndSec', 240),
                  ('TargetFCTempF', 385.0)])
rc.write_members([('BeanName', 'R89 Cap')])
res['cap'] = rb.charge_guide_text()
rc.write_members([('BeanName', 'R89 Plan5')])
res['plan5_before'] = rb.charge_guide_text()
res['plan_err'] = rc.set_target_plan(
    [(0, 210), (150, 260), (300, 320),
     (450, 370), (640, 420)])
res['plan5'] = rb.charge_guide_text()
RESULT = res
""")
    check('HUNT-686 live: thin record does not tie '
          'or beat the full exact match',
          out['thin'].startswith(
              'Batch 8891, closest to plan'), out)
    check('HUNT-688 live: junk target scalars do '
          'not steer the guide',
          out['junk'].startswith(
              'Batch 8891, closest to plan'), out)
    check('HUNT-687 live: exact match past 25 '
          'coherent batches still wins',
          out['cap'].startswith(
              'Batch 8801, closest to plan'), out)
    check('HUNT-689 live: five point plan anchors '
          're-pick toward the plan',
          out['plan_err'] is None
          and out['plan5'].startswith(
              'Batch 8894, closest to plan'), out)
    P.psql('DELETE FROM batches WHERE batch_number '
           'BETWEEN 8801 AND 8826')
    recover()


def ghost_checks():
    recover()
    out = probe(FAKE + """
res = {}

def stage(dry, fc, drop, dt, ft):
    rc.stage_bg_phases(dry, fc, drop, dt, ft)
    rc.write_members([('PhaseFromBg', True)])
    return rc.bg_phase_temps()

res['unordered'] = stage(510, 240, 630, 295.0, 380.0)
res['missing'] = stage(-1, -1, -1, 295.0, 380.0)
res['ordered'] = stage(240, 510, 630, 295.0, 380.0)
res['inverted'] = stage(240, 510, 630, 400.0, 300.0)
res['floor'] = stage(240, 510, 630, 50.0, 380.0)
res['equal'] = stage(240, 510, 630, 320.0, 320.0)

def reset_sug():
    rc.write_members([
        ('State', 'Roasting'),
        ('TurningPointElapsedSec', 60),
        ('DryEndElapsedSec', -1),
        ('FirstCrackStartElapsedSec', -1),
        ('FirstCrackEndElapsedSec', -1),
        ('SuggestDryEndEnabled', True),
        ('SuggestFcEnabled', True),
        ('_DrySuggested', False),
        ('_FcSuggested', False),
        ('SuggestionText', ''),
        ('SuggestionActive', False),
        ('SuggestionKind', ''),
        ('PlaybackActive', False),
        ('TargetDryEndTempF', 300.0),
        ('TargetFCTempF', 385.0)])

def sug():
    v = rc.read_members(['SuggestionText',
                         'SuggestionActive',
                         '_DrySuggested'])
    return [v['SuggestionText'], v['SuggestionActive'],
            v['_DrySuggested']]

# HUNT-692 PhaseFromBg off.
reset_sug()
stage(240, 510, 630, 295.0, 380.0)
rc.evaluate_suggestions(296.0, 240)
res['ghost_sug'] = sug()
rc.write_members([('PhaseFromBg', False)])
rc.evaluate_suggestions(296.0, 245)
res['off_sug'] = sug()
# HUNT-692 clear_background.
reset_sug()
stage(240, 510, 630, 295.0, 380.0)
rc.evaluate_suggestions(296.0, 240)
rc.clear_background()
res['clear_sug'] = sug()
# HUNT-692 ghost swap.
reset_sug()
stage(240, 510, 630, 295.0, 380.0)
rc.evaluate_suggestions(296.0, 240)
stage(240, 510, 630, 310.0, 390.0)
res['swap_sug'] = sug()
# Saved scalar suggestion stands over a clear.
reset_sug()
rc.write_members([('PhaseFromBg', False)])
rc.clear_background()
rc.evaluate_suggestions(301.0, 240)
res['saved_sug'] = sug()
rc.clear_background()
res['saved_after_clear'] = sug()
# HUNT-694 stamp at second 0.
reset_sug()
rc.write_members([('PhaseFromBg', False),
                  ('DryEndElapsedSec', 0)])
rc.evaluate_suggestions(350.0, 240)
res['dry_zero'] = sug()
reset_sug()
rc.write_members([('PhaseFromBg', False),
                  ('FirstCrackStartElapsedSec', 0)])
rc.evaluate_suggestions(400.0, 240)
res['fc_zero'] = sug()
# HUNT-694 TP tracking gate at FC stamp 0.
now = system.date.now()
rc.write_members([
    ('State', 'Roasting'),
    ('StartTime', system.date.addSeconds(now, -120)),
    ('FirstCrackStartElapsedSec', 0),
    ('TurningPointElapsedSec', 60),
    ('TurningPointTempF', 180.0),
    ('_TpMinTempF', 180.0),
    ('_TpMinElapsedSec', 60)])
rc._live_analytics(150.0, now.getTime(), 10.0)
res['tp_after'] = rc.read_members(
    ['TurningPointElapsedSec'])['TurningPointElapsedSec']
RESULT = res
""")
    check('HUNT-690 live: ghost temps need ordered '
          'seconds, the band gate',
          out['unordered'] == [None, None]
          and out['missing'] == [None, None]
          and out['ordered'] == [295.0, 380.0], out)
    check('HUNT-691 live: inverted and equal '
          'pairs refuse, floor Dry temp refuses',
          out['inverted'] == [None, None]
          and out['floor'] == [None, 380.0]
          and out['equal'] == [None, None], out)
    check('HUNT-692 live: ghost suggestion down on '
          'PhaseFromBg off, latch consumed',
          '295' in out['ghost_sug'][0]
          and out['off_sug'][1] is False
          and out['off_sug'][2] is True, out)
    check('HUNT-692 live: ghost suggestion down on '
          'clear and on ghost swap',
          out['clear_sug'][1] is False
          and out['swap_sug'][1] is False, out)
    check('HUNT-692 live: saved scalar suggestion '
          'stands over a ghost clear',
          '300' in out['saved_sug'][0]
          and out['saved_after_clear'][1] is True,
          out)
    check('HUNT-694 live: Dry or FC stamped at '
          'second 0 suggests nothing, TP gate holds',
          out['dry_zero'][1] is False
          and out['fc_zero'][1] is False
          and int(out['tp_after']) == 60, out)
    recover()


def auc_and_curve_checks():
    recover()
    out = probe(FAKE + """
res = {}
now = system.date.now()
# BeanTempF reads the simulator plateau (392 F),
# so the base moves instead: 450 puts BT below
# the base, 212 above it.
rows = [[0.0, now, 480.0, 0.0, 5, 5],
        [60.0, now, 480.0, 0.0, 5, 5],
        [120.0, now, 430.0, 20.0, 5, 5]]
system.tag.writeBlocking(
    [rc.CURVE_SAMPLES],
    [system.dataset.toDataSet(rc.CURVE_COLS, rows)])
rc.write_members([
    ('State', 'Roasting'),
    ('StartTime', system.date.addSeconds(now, -120)),
    ('AucBegin', 'Charge'), ('AucBaseTempF', 450.0),
    ('AucBaseFromEvent', False),
    ('AucTargetFMin', 100.0),
    ('AucGuideEnabled', True),
    ('DropElapsedSec', -1)])
system.tag.writeBlocking(
    [rc.AUC_TARGET_FROM_BG_TAG], [False])
rc.clear_background()
rc.update_live_auc(20.0)
v = rc.read_members(['AucLiveFMin',
                     'AucGuideElapsedSec'])
res['below'] = [v['AucLiveFMin'],
                v['AucGuideElapsedSec']]
rc.write_members([('AucBaseTempF', 212.0),
                  ('AucTargetFMin', 1000.0)])
rc.update_live_auc(20.0)
res['above_guide'] = rc.read_members(
    ['AucGuideElapsedSec'])['AucGuideElapsedSec']
rc.write_members([('AucTargetFMin', 100.0)])
# HUNT-701 ghost target.
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON, rc.BACKGROUND_DROP_TAG],
    # HUNT-1017 (round 114): ghost coverage
    # needs brackets of 120s or less over the
    # full begin to drop span, so the same
    # linear ghost ships dense; integral and
    # the 1180 target are unchanged.
    ['[[0, 250], [60, 266], [120, 282], '
     '[180, 298], [240, 314], [300, 330], '
     '[360, 346], [420, 362], [480, 378], '
     '[540, 394], [600, 410]]', 600.0])
vals = rc.read_members(['AucBegin', 'AucBaseTempF',
                        'AucBaseFromEvent',
                        'AucTargetFMin', 'ChargeTempF',
                        'DryEndElapsedSec',
                        'DryEndTempF',
                        'FirstCrackStartElapsedSec',
                        'FirstCrackStartTempF',
                        'TurningPointElapsedSec',
                        'TurningPointTempF'])
begin, base = rc._auc_begin(vals)
system.tag.writeBlocking(
    [rc.AUC_TARGET_FROM_BG_TAG], [True])
res['ghost_target'] = rc.auc_target_fmin(
    vals, begin, base)
rc.update_live_auc(20.0)
res['ghost_guide'] = rc.read_members(
    ['AucGuideElapsedSec'])['AucGuideElapsedSec']
system.tag.writeBlocking(
    [rc.AUC_TARGET_FROM_BG_TAG], [False])
res['typed_target'] = rc.auc_target_fmin(
    vals, begin, base)
system.tag.writeBlocking(
    [rc.AUC_TARGET_FROM_BG_TAG], [True])
rc.clear_background()
res['no_ghost_target'] = rc.auc_target_fmin(
    vals, begin, base)
system.tag.writeBlocking(
    [rc.AUC_TARGET_FROM_BG_TAG], [False])
# HUNT-698 live phaseRor column.
rows = []
for t in range(0, 601, 30):
    rows.append([float(t), now, 200.0 + 0.34 * t,
                 20.0, 5, 5])
system.tag.writeBlocking(
    [rc.CURVE_SAMPLES],
    [system.dataset.toDataSet(rc.CURVE_COLS, rows)])
rc.write_members([
    ('State', 'Roasting'),
    ('StartTime', system.date.addSeconds(now, -600)),
    ('BeanTempF', 400.0), ('GreensTempF', 0.0),
    ('TurningPointElapsedSec', 90),
    ('TurningPointTempF', 180.0),
    ('DryEndElapsedSec', 240),
    ('DryEndTempF', 300.0),
    ('FirstCrackStartElapsedSec', 510),
    ('FirstCrackStartTempF', 385.0),
    ('DropElapsedSec', 630),
    ('DropTempF', 415.0)])
rc.build_live_curve()
ds = system.tag.readBlocking([rc.LIVE_DS])[0].value
res['live_cols'] = list(ds.columnNames)
live = {}
for r in range(ds.rowCount):
    live[int(ds.getValueAt(r, 't_sec'))] = \\
        ds.getValueAt(r, 'phaseRor')
res['live_phase'] = [live.get(60), live.get(120),
                     live.get(360), live.get(570)]
# HUNT-699 plan RoR sign.
res['plan_err'] = rc.set_target_plan(
    [(0, 390), (90, 180), (240, 300),
     (510, 385), (630, 415)])
rc.build_overlays()
tds = system.tag.readBlocking([rc.TARGET_DS])[0].value
plan_ror = []
for r in range(tds.rowCount):
    t = tds.getValueAt(r, 't_stamp')
    sec = int((long(t.getTime()) - rc.AXIS_BASE_MS)
              / 1000)
    plan_ror.append([sec, tds.getValueAt(r, 'planRor')])
res['plan_ror'] = plan_ror[:4] + [
    p for p in plan_ror if p[0] == 300]
rc.update_plan_deviation(400.0)
res['deviation'] = rc.read_members(
    ['PlanDeviationText'])['PlanDeviationText']
res['plan_at_600'] = rc._plan_drawn_at(
    rc.target_plan_points(), 600.0)
RESULT = res
""")
    # HUNT-916 pin move: the 480 to 430 segment
    # crosses base 450, exact triangle 9.0 plus
    # the flat 30.0 reads 39.0, not the old
    # whole-segment average 35.0.
    check('HUNT-697 live: no AUC guide below the '
          'base, guide above it',
          abs(out['below'][0] - 39.0) < 0.01
          and int(out['below'][1]) == -1
          and int(out['above_guide']) > 120, out)
    check('HUNT-701 live: ghost AUC target, typed '
          'fallback off and without ghost',
          abs(out['ghost_target'] - 1180.0) < 0.01
          and int(out['ghost_guide'])
          > int(out['above_guide'])
          and out['typed_target'] == 100.0
          and out['no_ghost_target'] == 100.0, out)
    # HUNT-934 pin move: phase average 48.0 draws
    # true past the old 47 clamp.
    check('HUNT-698 live: LiveCurveDS 32 cols '
          '(r114 pin move), '
          'phaseRor steps draw true and agree',
          len(out['live_cols']) == 32
          and out['live_cols'][19] == 'phaseRor'
          and out['live_cols'][20] == 'rorProj'
          and out['live_cols'][-1] == 'aucArea'
          and out['live_phase'][0] is None
          and abs(out['live_phase'][1] - 48.0) < 0.01
          and abs(out['live_phase'][2]
                  - 85.0 / 4.5) < 0.01
          and abs(out['live_phase'][3] - 15.0) < 0.01,
          out)
    early = [p[1] for p in out['plan_ror'][:3]]
    at300 = [p[1] for p in out['plan_ror']
             if p[0] == 300]
    check('HUNT-699 live: falling plan RoR null, '
          'rising plan RoR drawn, deviation agrees',
          out['plan_err'] is None
          and early == [None, None, None]
          and at300 and at300[0] is not None
          and at300[0] > 0
          and out['deviation'] == '%+.1f F' % (
              400.0 - out['plan_at_600']), out)
    recover()


def detail_checks():
    recover()
    bean = 'R89 Detail'
    insert_doc(8891, bean, ev_doc(
        8891, bean, 200, (240, 300), (510, 385),
        (630, 415), tp=(90, 180)))
    P.psql('DELETE FROM batch_series WHERE '
           'batch_number = 8891')
    for t in range(0, 631, 10):
        P.psql("INSERT INTO batch_series "
               "(batch_number, t_offset_sec, "
               "bean_temp_f) VALUES (8891, %d, %.2f)"
               % (t, 200.0 + 0.34 * t))
    out = probe(FAKE + """
res = {}
rc.reset_batch()
res['staged'] = rb.stage_detail(8891)
ds = system.tag.readBlocking([rb.DETAIL_DS])[0].value
res['cols'] = list(ds.columnNames)
vals = {}
for r in range(ds.rowCount):
    vals[int(ds.getValueAt(r, 't_sec'))] = \\
        ds.getValueAt(r, 'phaseRor')
res['phase'] = [vals.get(60), vals.get(360),
                vals.get(570), vals.get(660)]
doc = {'events': {'charge': {'t': 0, 'tempF': 200},
                  'dryEnd': {'t': 240, 'tempF': 300},
                  'fcStart': {'t': 510, 'tempF': 385},
                  'drop': {'t': 630, 'tempF': 415}},
       'turningPoint': {'t': 90, 'tempF': 180},
       'metadata': {}}
pts = [(float(t), 200.0 + 0.34 * t)
       for t in range(0, 631, 10)]
extra = rb._phase_analysis(doc, pts)[2]
res['segments'] = extra['phaseRorSegments']
res['table_ror'] = [
    extra['phases'][k]['rorFMin']
    for k in ('Drying', 'Maillard', 'Development')]
# HUNT-702 mark items from a fake session view.
s = mk()
s.view.custom.analyzerMarkA = 120
s.view.custom.analyzerMarkB = 330
items = rc.analyzer_mark_items(s)
res['marks'] = [[i['label']['text'], i['value']]
                for i in items]
s.view.custom.analyzerMarkA = -1
s.view.custom.analyzerMarkB = -1
res['marks_cleared'] = rc.analyzer_mark_items(s)
res['marks_none'] = rc.analyzer_mark_items(None)
system.tag.writeBlocking(
    ['[default]Roastery/SelectedBatchNumber'], [8891])
RESULT = res
""")
    check('HUNT-698 live: DetailDS phaseRor then fitRor, '
          'steps agree with phase table',
          out['staged'] is True
          and out['cols'][6:8] == ['phaseRor', 'fitRor']
          and out['cols'][-1] == 'aucArea'
          and len(out['cols']) == 19
          and out['phase'][0] is None
          and abs(out['phase'][1] - 85.0 / 4.5) < 0.01
          and abs(out['phase'][2]
                  - 30.0 / 2.0) < 0.01
          and out['phase'][3] is None
          and [round(x[2], 4) for x in out['segments']]
          == [round(x, 4) for x in out['table_ror']],
          out)
    check('HUNT-702 live: A/B mark items, cleared '
          'with marks, none session-less',
          [m[0] for m in out['marks']] == ['A', 'B']
          and out['marks_cleared'] == []
          and out['marks_none'] == [], out)


def _click_button(pg, text):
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


def _overflow_ok(pg, width):
    overflow = pg.evaluate(
        '() => document.documentElement.scrollWidth')
    btns = R81._buttons(pg)
    return overflow <= width + 1 \
        and not R81._overlaps(btns), overflow


def ui_checks():
    from playwright.sync_api import sync_playwright
    detail_checks()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark'),
                  ('[default]Roastery/PlanCorridorF',
                   99.0)])
    time.sleep(0.4)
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
            body = pg.evaluate(
                '() => document.body.innerText')
            clicked_a = _click_button(pg, 'Set A')
            pg.wait_for_timeout(1200)
            for _i in range(12):
                _click_button(pg, '-10s')
                pg.wait_for_timeout(350)
            clicked_b = _click_button(pg, 'Set B')
            pg.wait_for_timeout(2500)
            body2 = pg.evaluate(
                '() => document.body.innerText')
            ok, overflow = _overflow_ok(pg, 360)
            pg.screenshot(
                path=SHOTS + '/r89-detail-360-dark.png',
                full_page=True)
            check('HUNT-698/700/702 UI: detail Phase '
                  'RoR legend, A/B marks and RoRoR '
                  'text at 360 dark',
                  clicked_a and clicked_b
                  and 'RoRoR' in body2
                  and 'Clear' in body2 and ok,
                  (body[:300], body2[:300], overflow))
            pg.goto(BASE + '/settings',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            body = pg.evaluate(
                '() => document.body.innerText')
            ok, overflow = _overflow_ok(pg, 360)
            pg.screenshot(
                path=SHOTS
                + '/r89-settings-360-dark.png',
                full_page=True)
            check('HUNT-693/701 UI: corridor label '
                  'clamped at 15 F, ghost AUC toggle '
                  'present at 360 dark',
                  '15 F' in body and '99 F' not in body
                  and 'TARGET FROM GHOST AUC'
                  in body.upper() and ok,
                  (body[:400], overflow))
        finally:
            browser.close()
    recover()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Light'),
                  ('[default]Roastery/PlanCorridorF',
                   5.5)])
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
            ok, overflow = _overflow_ok(pg, 320)
            pg.screenshot(
                path=SHOTS
                + '/r89-settings-320-light.png',
                full_page=True)
            check('HUNT-693 UI: fractional corridor '
                  '5.5 F honest at 320 light',
                  '5.5 F' in body and ok,
                  (body[:300], overflow))
            pg.goto(BASE + '/',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            body = pg.evaluate(
                '() => document.body.innerText')
            ok, overflow = _overflow_ok(pg, 320)
            pg.screenshot(
                path=SHOTS + '/r89-roast-320-light.png',
                full_page=True)
            check('HUNT-698 UI: Roast page Guide and '
                  'chart fit 320 light, no overlap',
                  'GUIDE' in body.upper() and ok,
                  (body[:300], overflow))
        finally:
            browser.close()
            P.write_tags(
                [('[default]Roastery/AppSettings/'
                  'ThemeMode', 'System'),
                 ('[default]Roastery/PlanCorridorF',
                  5.0)])
            recover()


def restore_baseline():
    P.psql('DELETE FROM batch_events WHERE '
           'batch_number BETWEEN 8801 AND 8826')
    P.psql('DELETE FROM batch_series WHERE '
           'batch_number BETWEEN 8801 AND 8826')
    P.psql('DELETE FROM batches WHERE batch_number '
           'BETWEEN 8801 AND 8826')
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
                  ('[default]Roastery/AucTargetFromBg',
                   False),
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
        guide_checks()
        ghost_checks()
        auc_and_curve_checks()
        ui_checks()
    finally:
        R81.probe_teardown()
    restore_baseline()
    R81.final_checks()
    check('final: corridor 5, bg phase temps '
          'cleared, PhaseFromBg off, ghost AUC '
          'target off',
          float(tag('[default]Roastery/'
                    'PlanCorridorF')) == 5.0
          and float(tag('[default]Roastery/'
                        'BgPhaseDryTempF')) == 0.0
          and float(tag('[default]Roastery/'
                        'BgPhaseFcTempF')) == 0.0
          and tag(B + 'PhaseFromBg') is False
          and tag('[default]Roastery/'
                  'AucTargetFromBg') is False)
    print('R89 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
