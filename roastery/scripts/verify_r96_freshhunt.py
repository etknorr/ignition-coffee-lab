#!/usr/bin/env python3
"""Round 96 verification. Features: HUNT-754
segment spline fit (penalized cubic B-spline, the
Artisan designer spline fit) and HUNT-755 segment
fit to the target plan curve (PCHIP plan, bracketed
to the plan span, signed deviation stats), as new
BatchDetail segment modes beside ln/x2/x3/Ghost.
Fixes HUNT-756 to 760 and 762 to 763, the hunter
playback by BT defects (HUNT-761 deferred, see
core). Static guards, pure probes, live
sequences, UI at 360 dark and 320 light, lab
restore verified."""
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
import verify_r83_freshhunt as R83  # noqa: E402
import verify_r94_freshhunt as R94  # noqa: E402
import verify_r95_freshhunt as R95  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
SHOTS = LAB + '/r96-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
PLAN_TAG = B + 'TargetPlanJson'
MODE_TAG = '[default]Roastery/PlaybackTriggerMode'


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def static_checks():
    batches = src(R81.BATCHES)
    builder = src(BUILDER)
    check('HUNT-754/755 static: spline and plan in '
          'library and builder',
          all(n in batches and n in builder for n in (
              'HUNT-754', 'HUNT-755',
              'def _bspline_basis(', 'def _spline_fit(',
              'def _spline_value(', 'def _spline_ror(',
              'def _plan_fit_points(',
              "mode in ('ghost', 'plan')",
              "mode in ('x1', 'x2', 'x3', 'x4', 'ln',",
              'core.target_plan_points()',
              'core._plan_drawn_at(_plan_pts, t)',
              'core._plan_drawn_ror_at(_plan_pts, t)')))
    core = src(R81.CORE)
    artisan = src(R81.ARTISAN)
    check('HUNT-756..763 static: playback fixes in '
          'library and builder, 761 deferred named',
          all(n in core and n in builder for n in (
              'HUNT-756', 'HUNT-757', 'HUNT-758',
              'HUNT-759', 'HUNT-760',
              'HUNT-761 deferred', 'HUNT-762',
              'HUNT-763', 'def _bt_spike_flags(',
              'PLAYBACK_EVENTS_MAX = 200',
              'PLAYBACK_BT_SPIKE_F = 30.0',
              'live_bt = _playback_bt_read(temp)'))
          and 'HUNT-759' in batches
          and 'HUNT-763' in batches
          and 'drop_temp_f' in batches
          and 'HUNT-759' in artisan
          and 'HUNT-763' in artisan)
    view = json.load(open(VIEWS + '/BatchDetail'
                          '/view.json'))
    card = find_all(view['root'], 'SegmentCard')
    rows = {}
    for name in ('SegmentButtons', 'SegmentButtons2'):
        found = find_all(view['root'], name)
        rows[name] = found[0] if len(found) == 1 else None
    ok = len(card) == 1 \
        and card[0]['position']['basis'] == 'auto' \
        and all(rows.values())
    labels = {}
    if ok:
        for name, row in rows.items():
            labels[name] = [
                c['props']['text']
                for c in row['children']]
            ok = ok and row['props']['style'][
                'classes'] == 'roast-gap-8' \
                and row['position']['basis'] == '44px' \
                and all(
                    c['type'] == 'ia.input.button'
                    and c['position'] == {
                        'grow': 1, 'shrink': 1,
                        'basis': '0px'}
                    for c in row['children'])
    check('HUNT-754/755 static: two native button '
          'rows, gap class, card refit',
          ok and labels == {
              'SegmentButtons': ['ln', 'x1', 'x2',
                                 'x3', 'x4'],
              'SegmentButtons2': ['Spline', 'Ghost',
                                  'Plan', 'RoR']},
          labels)
    btns = {}
    for name in ('SegSplineButton', 'SegPlanButton',
                 'SegGhostButton'):
        found = find_all(view['root'], name)
        btns[name] = found[0] if len(found) == 1 else None
    ok = all(btns.values())
    if ok:
        for name, mode in (
                ('SegSplineButton', 'spline'),
                ('SegPlanButton', 'plan'),
                ('SegGhostButton', 'ghost')):
            b = btns[name]
            bind = b['propConfig']['props.style.classes'][
                'binding']
            script = b['events']['dom']['onClick'][
                'config']['script']
            ok = ok and bind['config']['path'] == \
                'view.custom.segMode' \
                and ("seg_button_classes('%s', value)"
                     % mode) in bind['transforms'][0]['code'] \
                and ("segment_fit_select(self, '%s')"
                     % mode) in script \
                and b['props']['style']['classes'] == \
                'roast-btn roast-btn-sm roast-btn-ghost'
    check('HUNT-754/755 static: selected state and '
          'click wiring follow segMode pattern', ok,
          list(btns))
    R81.scratch_build_check()


PURE = FAKE + """
import math
res = {}
doc = {'events': {
    'charge': {'t': 0, 'tempF': 200},
    'dryEnd': {'t': 240, 'tempF': 300},
    'fcStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}}}
def bt(t):
    if t < 240:
        return 200.0 + 100.0 * t / 240.0
    x = t - 240.0
    return (300.0 + 0.28 * x - 0.00018 * x * x
            + 6.0 * math.sin(x / 70.0))
pts = [(float(t), bt(t)) for t in range(0, 631, 10)]
rors = [(float(t), 60.0 * (bt(t + 5) - bt(t - 5))
         / 10.0) for t in range(0, 631, 10)]
for mode in ('x2', 'x3', 'ln', 'spline'):
    r = rb.segment_analysis(doc, pts, rors, mode)
    res[mode] = {'summary': r['summary'],
                 'rmse': r.get('rmseBt'),
                 'ror': r.get('rmseRor'),
                 'r2': r.get('r2'),
                 'meanDev': r.get('meanDev'),
                 'maxDev': r.get('maxDev'),
                 'knots': r.get('knots'),
                 'nfit': len(r['fit'])}
# spline internals: partition of unity, ends,
# derivative against a finite difference, bracket
fit = rb._spline_fit([(t, v) for t, v in pts
                      if t >= 240])
res['basis_sums'] = [
    sum(rb._bspline_basis(t, fit[0], 3))
    for t in (240.0, 300.0, 437.0, 629.0, 630.0)]
res['spline_ends'] = [rb._spline_value(fit, 240.0),
                      rb._spline_value(fit, 630.0),
                      bt(240), bt(630)]
res['spline_outside'] = [rb._spline_value(fit, 239.0),
                         rb._spline_value(fit, 631.0),
                         rb._spline_ror(fit, 239.0)]
fd = (rb._spline_value(fit, 451.0)
      - rb._spline_value(fit, 449.0)) / 2.0 * 60.0
res['spline_deriv'] = [rb._spline_ror(fit, 450.0), fd]
res['knot_counts'] = [
    len(rb._spline_fit(
        [(float(t), 300.0 + 0.3 * t)
         for t in range(0, span + 1, 10)])[1])
    for span in (390, 180, 90)]
lin = [(float(t), 300.0 + 0.3 * (t - 240))
       for t in range(0, 631, 10)]
rlin = rb.segment_analysis(doc, lin, rors, 'spline')
res['spline_linear'] = [rlin['rmseBt'],
                        rlin['summary']]
# fit window later than analysis start: bracketed
rwin = rb.segment_analysis(
    doc, pts, rors, 'spline', None, None, None,
    'dry', 'std', 'fc120')
res['spline_window'] = [rwin['summary'],
                        len(rwin['fit']),
                        rwin['fit'][0][0]]
# plan: actual exactly plan + 5
plan = [(0, 200), (240, 300), (510, 385), (630, 415)]
hot = [(float(t), rc._plan_at(plan, t) + 5.0)
       for t in range(0, 631, 10)]
rplan = rb.segment_analysis(
    doc, hot, rors, 'plan', None, None, None,
    'dry', 'std', 'dry', plan)
res['plan_hot'] = {'summary': rplan['summary'],
                   'rmse': rplan['rmseBt'],
                   'meanDev': rplan['meanDev'],
                   'maxDev': rplan['maxDev'],
                   'nfit': len(rplan['fit'])}
rplan2 = rb.segment_analysis(
    doc, hot, rors, 'plan', None, None, None,
    'dry', 'std', 'fc120', plan)
res['plan_suffix'] = rplan2['summary']
res['plan_none'] = rb.segment_analysis(
    doc, pts, rors, 'plan')['summary']
res['plan_junk'] = [
    rb._plan_fit_points(v) for v in (
        None, [], [(0, 200)], [(0, True), (10, 300)],
        [(10, 'hot'), (0, 200)],
        [(0, 200), (0, 210), (10, 300)],
        [(10, 300), (0, 200)])]
# plan bracket: short plan overlaps too little
res['plan_short'] = rb.segment_analysis(
    doc, pts, rors, 'plan', None, None, None,
    'dry', 'std', 'dry',
    [(400, 350), (500, 380)])['summary']
res['plan_partial'] = rb.segment_analysis(
    doc, pts, rors, 'plan', None, None, None,
    'dry', 'std', 'dry',
    [(300, 320), (630, 415)])['summary']
res['buttons'] = [
    rb.seg_button_classes('spline', 'spline'),
    rb.seg_button_classes('plan', 'spline'),
    rb.seg_button_classes('plan', 'plan')]
RESULT = res
"""


def pure_checks():
    out = probe(PURE)
    sp = out['spline']
    check('HUNT-754 pure: spline summary, knots, '
          'deviation stats, full interval fit',
          sp['summary'].startswith('spline 04:00-10:30:')
          and ', 10 control points, max dev '
          in sp['summary']
          and 'mean dev' not in sp['summary']
          and sp['knots'] == 10 and sp['nfit'] == 40
          and sp['ror'] is not None
          and sp['r2'] is not None, sp)
    check('HUNT-754 pure: spline tracks the wiggly '
          'curve better than x3 and ln',
          sp['rmse'] < out['x3']['rmse']
          and sp['rmse'] < out['ln']['rmse']
          and sp['rmse'] < 1.0,
          (sp['rmse'], out['x3']['rmse'],
           out['ln']['rmse']))
    check('HUNT-754 pure: older summaries carry no '
          'deviation suffix',
          all('mean dev' not in out[m]['summary']
              and 'knots' not in out[m]['summary']
              for m in ('x2', 'x3', 'ln')),
          [out[m]['summary'] for m in ('x2', 'x3', 'ln')])
    check('HUNT-754 pure: basis partition of unity '
          'including both clamped ends',
          all(abs(v - 1.0) < 1e-9
              for v in out['basis_sums']),
          out['basis_sums'])
    ends = out['spline_ends']
    check('HUNT-754 pure: spline ends near the curve, '
          'outside the window reads None',
          abs(ends[0] - ends[2]) < 2.0
          and abs(ends[1] - ends[3]) < 2.0
          and out['spline_outside'] == [None, None, None],
          out)
    deriv = out['spline_deriv']
    check('HUNT-754 pure: analytic RoR matches '
          'finite difference',
          abs(deriv[0] - deriv[1]) < 0.05, deriv)
    check('HUNT-754 pure: control points shrink on '
          'short windows, linear curve fits tight',
          out['knot_counts'] == [10, 8, 6]
          and out['spline_linear'][0] < 0.5,
          out)
    win = out['spline_window']
    check('HUNT-754 pure: later fit start brackets '
          'scoring and names itself',
          win[1] == 25 and win[2] == 390.0
          and 'fit start fc120' in win[0], win)
    hot = out['plan_hot']
    check('HUNT-755 pure: plan +5 curve reads RMSE, '
          'mean and max deviation 5',
          hot['summary'].startswith('plan 04:00-10:30:')
          and abs(hot['rmse'] - 5.0) < 0.1
          and abs(hot['meanDev'] - 5.0) < 0.1
          and abs(hot['maxDev'] - 5.0) < 0.1
          and ', mean dev +5.0 F, max dev +5.'
          in hot['summary'] and hot['nfit'] == 40, hot)
    check('HUNT-755 pure: plan fit start substitution '
          'names itself, no plan is truthful',
          '(plan fit = interval)' in out['plan_suffix']
          and out['plan_none'].startswith(
              'No target plan points'), out)
    check('HUNT-755 pure: plan point cleaning',
          out['plan_junk'] == [
              None, None, None, None, None,
              [[0.0, 210.0], [10.0, 300.0]],
              [[0.0, 200.0], [10.0, 300.0]]],
          out['plan_junk'])
    check('HUNT-755 pure: plan bracket overlap gate, '
          'partial plan scores its overlap only',
          'overlaps only' in out['plan_short']
          and out['plan_partial'].startswith(
              'plan 04:00-10:30:')
          and 'n=34' in out['plan_partial'],
          out)
    check('HUNT-754/755 pure: selected button classes',
          out['buttons'] == [
              'roast-btn roast-btn-sm roast-btn-blue',
              'roast-btn roast-btn-sm roast-btn-ghost',
              'roast-btn roast-btn-sm roast-btn-blue'],
          out['buttons'])



def playback_pure_checks():
    out = probe(FAKE + """
res = {}
# HUNT-756 hunter repro: spiked Fan sample.
rows = [(0, 5, 5, 390), (60, 5, 5, 200),
        (300, 6, 5, 450), (360, 6, 5, 320),
        (600, 6, 5, 400), (660, 6, 5, 420)]
res['spike'] = rc.build_background_events(rows, 630)
# HUNT-756: spiked Drop bracket endpoint.
rows2 = [(0, 5, 5, 200), (300, 5, 5, 300),
         (600, 6, 5, 400), (660, 6, 5, 590),
         (720, 6, 5, 410)]
res['bracket'] = rc.build_background_events(
    rows2, 630)
# Dense spike: genuine neighbors keep their bt.
dense = [(float(t), 5, 5, 200.0 + 0.3 * t)
         for t in range(0, 631, 5)]
dense[60] = (300.0, 6, 5, 450.0)
dense[61] = (305.0, 7, 5, 291.5)
res['dense'] = rc.build_background_events(dense, 630)
# HUNT-757: post drop cooling changes.
rows4 = [(0, 5, 5, 200), (300, 6, 5, 300),
         (660, 7, 4, 350), (720, 8, 3, 300)]
res['postdrop'] = rc.build_background_events(
    rows4, 630)
res['postdrop_nodrop'] = rc.build_background_events(
    rows4, -1)
# HUNT-759: series ends before the drop second.
rows5 = [(0, 5, 5, 200), (300, 6, 5, 300),
         (600, 6, 5, 400)]
res['docdrop'] = rc.build_background_events(
    rows5, 630, 415)
res['docdrop_none'] = rc.build_background_events(
    rows5, 630)
res['docdrop_junk'] = rc.build_background_events(
    rows5, 630, 'hot')
# Bracket still wins over the document temp.
res['bracket_wins'] = rc.build_background_events(
    rows, 630, 415)
# HUNT-762: same second toggle collapses.
rows6 = [(0, 5, 5, 200), (300, 6, 5, 300),
         (300, 5, 5, 300), (300, 6, 4, 301),
         (360, 6, 4, 320)]
res['collapse'] = rc.build_background_events(
    rows6, 630)
# HUNT-763: cap refusal and the at-cap list.
rows7 = [(t, 5 + (t % 2), 5, 300.0)
         for t in range(0, 3600)]
try:
    rc.build_background_events(rows7, -1)
    res['cap'] = 'staged'
except ValueError:
    import sys as _sys
    res['cap'] = str(_sys.exc_info()[1])
rows8 = [(t, 5 + (t % 2), 5, 300.0)
         for t in range(0, 201)]
res['atcap'] = len(rc.build_background_events(
    rows8, -1))
RESULT = res
""")
    check('HUNT-756 pure: spiked sample stages no bt, '
          'Drop bt 410 unblocked',
          out['spike'] == [
              {'t': 300.0, 'kind': 'Fan', 'level': 6,
               'from': 5},
              {'t': 630.0, 'kind': 'Drop',
               'level': None, 'bt': 410.0}],
          out['spike'])
    check('HUNT-756 pure: spiked bracket endpoint '
          'never reads Drop bt 495',
          out['bracket'][-1]['bt'] == 402.5,
          out['bracket'])
    check('HUNT-756 pure: dense spike loses bt, '
          'genuine neighbors keep theirs',
          'bt' not in out['dense'][0]
          and out['dense'][1]['bt'] == 291.5
          and out['dense'][2]['bt'] == 293.0,
          out['dense'])
    check('HUNT-757 pure: no level events after '
          'drop, kept when drop unknown',
          [e['kind'] for e in out['postdrop']]
          == ['Fan', 'Drop']
          and len(out['postdrop_nodrop']) == 5,
          out)
    check('HUNT-759 pure: document drop temp fills '
          'missing bracket, junk stages none',
          out['docdrop'][-1]['bt'] == 415.0
          and 'bt' not in out['docdrop_none'][-1]
          and 'bt' not in out['docdrop_junk'][-1],
          out)
    check('HUNT-759 pure: real bracket wins over '
          'document temp',
          out['bracket_wins'][-1]['bt'] == 410.0,
          out['bracket_wins'])
    check('HUNT-762 pure: same second toggle '
          'collapses to last level, one identity',
          out['collapse'] == [
              {'t': 300.0, 'kind': 'Fan', 'level': 6,
               'bt': 301.0, 'from': 5},
              {'t': 300.0, 'kind': 'Heat', 'level': 4,
               'bt': 301.0, 'from': 5},
              {'t': 630.0, 'kind': 'Drop',
               'level': None}],
          out['collapse'])
    check('HUNT-763 pure: 3599 events refused by '
          'name, 200 stages',
          out['cap'] == '3599 playback events is '
          'over the 200 limit; ghost not staged'
          and out['atcap'] == 200, out)


def playback_live_checks():
    R83.recover()
    P.write_tags([(MODE_TAG, 'BT')])
    try:
        out = probe(FAKE + """
res = {}
def stage(evs, tp):
    rc.reset_batch()
    system.tag.writeBlocking(
        [rc.BACKGROUND_EVENTS_TAG],
        [system.util.jsonEncode(evs)])
    rc.write_members([('State', 'Roasting'),
                      ('PlaybackEnabled', True),
                      ('TurningPointElapsedSec', tp)])
def text():
    return rc.read_members(
        ['PlaybackText'])['PlaybackText']
# HUNT-758: aid scan stops at due but blocked.
stage([{'t': 600, 'kind': 'Fan', 'level': 6,
        'bt': 300.0},
       {'t': 660, 'kind': 'Heat', 'level': 4,
        'bt': 290.0},
       {'t': 720, 'kind': 'Fan', 'level': 7,
        'bt': 310.0}], 90)
rc.evaluate_playback(286.0, 100)
res['aid'] = text()
rc.dismiss_prompt()
rc.evaluate_playback(295.0, 110)
res['blocked_aid'] = text()
rc.evaluate_playback(301.0, 120)
res['fan_due'] = text()
rc.dismiss_prompt()
rc.evaluate_playback(301.0, 130)
res['heat_due'] = text()
# HUNT-760: out of band and inf live temps are
# no evaluation, the prompt is not consumed.
stage([{'t': 600, 'kind': 'Fan', 'level': 6,
        'bt': 300.0}], 90)
seq = []
for bad in (999.0, float('inf'), 650.0, 0.0):
    rc.evaluate_playback(bad, 100)
    seq.append(text())
res['spike_seq'] = seq
rc.evaluate_playback(301.0, 120)
res['after_spike'] = text()
# Countdown comes down under a junk temp.
stage([{'t': 600, 'kind': 'Fan', 'level': 6,
        'bt': 300.0}], 90)
rc.evaluate_playback(290.0, 100)
res['countdown'] = text()
rc.evaluate_playback(999.0, 110)
res['countdown_junk'] = text()
rc.evaluate_playback(290.0, 120)
res['countdown_back'] = text()
# Pre TP and no bt events keep time under junk.
stage([{'t': 60, 'kind': 'Fan', 'level': 6,
        'bt': 300.0}], -1)
rc.evaluate_playback(999.0, 30)
res['pretp_aid'] = text()
rc.evaluate_playback(float('inf'), 60)
res['pretp_due'] = text()
stage([{'t': 60, 'kind': 'Fan', 'level': 6}], 90)
rc.evaluate_playback(float('inf'), 30)
res['nobt_aid'] = text()
RESULT = res
""")
        check('HUNT-758 live: no countdown past a '
              'due but blocked event',
              out['aid'] == 'In 14F: Fan 6'
              and out['blocked_aid'] == ''
              and out['fan_due'] == 'Background: Fan 6'
              and out['heat_due']
              == 'Background: Heat 4', out)
        check('HUNT-760 live: spike and inf temps '
              'neither fire nor consume',
              out['spike_seq'] == ['', '',
                                   'Background: Fan 6',
                                   'Background: Fan 6']  # HUNT-858 band 700: 650 fires
              and out['after_spike']
              == 'Background: Fan 6', out)
        check('HUNT-760 live: countdown clears '
              'under junk temp, returns on reading',
              out['countdown'] == 'In 10F: Fan 6'
              and out['countdown_junk'] == ''
              and out['countdown_back']
              == 'In 10F: Fan 6', out)
        check('HUNT-760 live: pre TP and no bt '
              'events keep time under junk temp',
              out['pretp_aid'] == 'In 30s: Fan 6'
              and out['pretp_due']
              == 'Background: Fan 6'
              and out['nobt_aid'] == 'In 30s: Fan 6',
              out)
        # HUNT-757/759 through the staging door:
        # post drop change stages no event, the
        # document drop temp fills the Drop bt.
        R83.insert_doc(
            8892, 'R96 Playback',
            R83.meta_doc(
                8892, 'R96 Playback',
                events={'drop': {'t': 630,
                                 'tempF': 415}}))
        P.psql(
            'INSERT INTO batch_series '
            '(batch_number, t_offset_sec, '
            'bean_temp_f, fan_level, heat_level) '
            'VALUES (8892, 0, 200, 5, 5), '
            '(8892, 300, 300, 6, 5), '
            '(8892, 660, 350, 7, 4)')
        out2 = probe(FAKE + """
s = mk()
s.view.custom.selBatchNumber = 8892
try:
    rb.set_background(s)
except:
    pass
RESULT = system.util.jsonDecode(
    system.tag.readBlocking(
        [rc.BACKGROUND_EVENTS_TAG])[0].value)
""")
        check('HUNT-757/759 live: set_background '
              'stages Fan and Drop bt 415 only',
              out2 == [
                  {'t': 300.0, 'kind': 'Fan',
                   'level': 6, 'bt': 300.0, 'from': 5},
                  {'t': 630.0, 'kind': 'Drop',
                   'level': None, 'bt': 415.0}],
              out2)
        # HUNT-763 through the staging door: the
        # refusal stages nothing over the sentinel.
        R83.insert_doc(
            8893, 'R96 Flood',
            R83.meta_doc(
                8893, 'R96 Flood',
                events={'drop': {'t': 630,
                                 'tempF': 415}}))
        P.psql(
            'INSERT INTO batch_series '
            '(batch_number, t_offset_sec, '
            'bean_temp_f, fan_level, heat_level) '
            'SELECT 8893, t, 300, 5 + (t % 2), 5 '
            'FROM generate_series(0, 300) AS t')
        P.write_tags([
            ('[default]Roastery/'
             'BackgroundEventsJson', '[]'),
            ('[default]Roastery/BackgroundLabel',
             'R96 sentinel')])
        out3 = probe(FAKE + """
s = mk()
s.view.custom.selBatchNumber = 8893
try:
    rb.set_background(s)
except:
    pass
RESULT = [
    system.tag.readBlocking(
        [rc.BACKGROUND_EVENTS_TAG])[0].value,
    system.tag.readBlocking(
        ['[default]Roastery/BackgroundLabel']
        )[0].value]
""")
        check('HUNT-763 live: cap refusal leaves '
              'staged ghost untouched',
              out3 == ['[]', 'R96 sentinel'], out3)
    finally:
        P.write_tags([(MODE_TAG, 'Time')])
        R83.recover()


def live_checks():
    R83.recover()
    R83.curve_doc(8891, 'R96 Seg', 0)
    try:
        out = probe(FAKE + """
rb.stage_detail(8891)
s = mk()
c = s.view.custom
c.segMode = 'x2'
c.segStart = 'dry'
c.segFitStart = 'dry'
c.segMerge = 'std'
rb.segment_fit_select(s, 'spline')
res = {'spline_mode': c.segMode,
       'spline_summary': c.segSummary}
ds = system.tag.readBlocking([rb.DETAIL_DS])[0].value
fit_col = list(ds.columnNames).index('fit')
res['spline_fit_rows'] = sum(
    1 for r in range(ds.rowCount)
    if ds.getValueAt(r, fit_col) is not None)
rb.segment_fit_select(s, 'plan')
res['plan_mode'] = c.segMode
res['plan_summary'] = c.segSummary
RESULT = res
""")
        check('HUNT-754 live: spline select publishes '
              'mode, summary and fit column',
              out['spline_mode'] == 'spline'
              and out['spline_summary'].startswith(
                  'spline 04:00-10:30:')
              and ', 10 control points'
              in out['spline_summary']
              and out['spline_fit_rows'] >= 14, out)
        check('HUNT-755 live: plan select against the '
              'standing default plan',
              out['plan_mode'] == 'plan'
              and out['plan_summary'].startswith(
                  'plan (standing) 04:00-10:30:')
              and 'mean dev -' in out['plan_summary'],
              out)
        # Staged plan matching the curve line exactly:
        # deviation collapses, proving the standing
        # plan is what plan mode reads.
        P.write_tags([(PLAN_TAG,
                       '[[0, 200], [630, 414.2]]')])
        time.sleep(0.4)
        out2 = probe(FAKE + """
rb.stage_detail(8891)
s = mk()
c = s.view.custom
c.segMode = 'x2'
c.segStart = 'dry'
c.segFitStart = 'dry'
c.segMerge = 'std'
rb.segment_fit_select(s, 'plan')
RESULT = {'summary': c.segSummary}
""")
        check('HUNT-755 live: staged matching plan '
              'reads near zero deviation',
              'RMSE BT 0.0 F' in out2['summary']
              and 'mean dev +0.0 F' in out2['summary'],
              out2)
    finally:
        P.write_tags([(PLAN_TAG, '')])
        R83.recover()


def ui_detail(pw, width, theme):
    tag = 'detail %d %s' % (width, theme.lower())
    R83.recover()
    R83.curve_doc(8891, 'R96 Seg', 0)
    probe(FAKE + "rb.stage_detail(8891)\nRESULT=1\n")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    shots = []
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        seen = {}
        for label, needle in (
                ('Spline', 'spline 04:00-10:30:'),
                ('Plan', 'plan (standing) '
                 '04:00-10:30:')):
            btns = R81._buttons(pg)
            hit = [b for b in btns if b['t'] == label]
            seen[label] = len(hit)
            if hit:
                R83._click(pg, hit[0])
                pg.wait_for_timeout(2500)
            g = pg.evaluate(GEO_JS)
            seen[label + '_summary'] = needle in g['text']
            seen[label + '_dev'] = 'mean dev' in g['text']
            shot = (SHOTS + '/r96-detail-%s-%d-%s.png'
                    % (label.lower(), width,
                       theme.lower()))
            pg.screenshot(path=shot, full_page=True)
            shots.append(shot)
        btns = R81._buttons(pg)
        labels = [b['t'] for b in btns]
        g = pg.evaluate(GEO_JS)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-754/755 UI %s: Spline and Plan render, '
          'summaries land, fits width' % tag,
          seen.get('Spline') == 1
          and seen.get('Plan') == 1
          and seen.get('Spline_summary')
          and seen.get('Plan_summary')
          and not seen.get('Spline_dev')
          and seen.get('Plan_dev')
          and all(x in labels for x in (
              'ln', 'x2', 'x3', 'Spline', 'Ghost',
              'Plan'))
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (seen, g['sw'], labels[:30]))
    offs = g['offs']
    check('HUNT-754/755 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])
    return shots


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        playback_pure_checks()
        playback_live_checks()
        live_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_detail(pw, 360, 'Dark')
            ui_detail(pw, 320, 'Light')
        R95.restore_lab()
        R95.restore_check()
        check('HUNT-755 restore: target plan cleared',
              (R81.tag(PLAN_TAG) or '') == '',
              R81.tag(PLAN_TAG))
    finally:
        R81.probe_teardown()
    print('R96 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
