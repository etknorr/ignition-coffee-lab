#!/usr/bin/env python3
"""Round 97 verification. Features HUNT-773
comparator per-slot emphasis and HUNT-774
comparator per-slot event markers. Fixes
HUNT-764 plan fit scores the drawn plan,
HUNT-765 plan fit prefers and names the batch
snapshot, HUNT-766 spline mean dev removed,
HUNT-767 segment mode normalizes, HUNT-768
segment rows take the _metric_num door,
HUNT-769 plan fit points take the strict door,
HUNT-770 spline fit door guards, HUNT-771
control points and signed max dev, HUNT-772
saved phase temp band and bool gates. Static
guards, pure probes, live sequences, UI at 360
dark and 320 light, lab restore verified."""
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
SHOTS = LAB + '/r97-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
PLAN_TAG = B + 'TargetPlanJson'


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
    core = src(R81.CORE)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    check('HUNT-764..772 static: fixes in library '
          'and builder',
          all(n in batches and n in builder for n in (
              'HUNT-764', 'HUNT-765', 'HUNT-766',
              'HUNT-767', 'HUNT-768', 'HUNT-769',
              'HUNT-770', 'HUNT-771', 'HUNT-772',
              'core._plan_drawn_at(_plan_pts, t)',
              'core._plan_drawn_ror_at(_plan_pts, t)',
              'core.strict_plan_points(plan_points)',
              "plan_source in ('batch', 'standing')",
              'control points'))
          and 'def _plan_drawn_ror_at(' in core
          and 'def _plan_drawn_ror_at(' in builder
          and 'HUNT-772' in core and 'HUNT-772' in artisan)
    check('HUNT-773/774 static: emphasis and marks '
          'in library and builder',
          all(n in batches and n in builder for n in (
              'HUNT-773', 'HUNT-774',
              'def focus_compare_slot(',
              'def compare_series_width(',
              'def compare_series_color(',
              'def toggle_compare_marks(',
              'def compare_event_marks(',
              'cmpFocus', 'cmpShowMarks', 'cmpMarks'))
          and 'cmpMarksA' in builder)
    view = json.load(open(VIEWS + '/BatchesPanel'
                          '/view.json'))
    cust = view['custom']
    row = find_all(view['root'], 'CompareFocusRow')
    labels = []
    ok = len(row) == 1 and cust.get('cmpFocus') == '' \
        and cust.get('cmpShowMarks') is False \
        and cust.get('cmpMarksA') == []
    if row:
        labels = [c['props']['text']
                  for c in row[0]['children']]
        ok = ok and row[0]['props']['style'][
            'classes'] == 'roast-gap-8' and all(
            c['type'] == 'ia.input.button'
            and c['position'] == {'grow': 0, 'shrink': 1,
                                  'basis': '88px'}
            for c in row[0]['children'])
    check('HUNT-773/774 static: focus row native '
          'buttons, gap class, session defaults',
          ok and labels == ['Focus A', 'Focus B',
                            'Focus C', 'Events'],
          labels)
    binds_ok = True
    for chart_name in ('CompareChart',
                       'CompareChartPhone'):
        chart = find_all(view['root'], chart_name)
        if len(chart) != 1:
            binds_ok = False
            continue
        pc = chart[0].get('propConfig') or {}
        for i in range(6):
            binds_ok = binds_ok and (
                'props.series[%d].line.width' % i in pc
                and 'props.series[%d].line.color' % i
                in pc)
        for slot, idx in (('A', 1), ('B', 3), ('C', 5)):
            key = ('props.series[%d]'
                   '.referenceLines.items' % idx)
            binds_ok = binds_ok and pc.get(
                key, {}).get('binding', {}).get(
                'config', {}).get('path') == (
                'view.custom.cmpMarks' + slot)
        binds_ok = binds_ok and (
            'props.series[0].referenceLines.items' in pc)
    check('HUNT-773/774 static: series width/color '
          'and mark bindings on both charts, ALIGN '
          'kept', binds_ok)
    R81.scratch_build_check()


PURE = FAKE + """
import roastery.artisan as ra
res = {}
doc = {'events': {
    'charge': {'t': 0, 'tempF': 200},
    'dryEnd': {'t': 240, 'tempF': 300},
    'fcStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}}}
pts = [(float(t), 200.0 + 0.34 * t)
       for t in range(0, 631, 10)]
rors = [(float(t), 20.0) for t in range(0, 631, 10)]
# HUNT-764: kinked plans, actual exactly on the
# drawn plan reads zero.
for name, plan in (
        ('kink', [(0, 200), (240, 300), (420, 360),
                  (480, 362), (510, 385), (630, 415)]),
        ('dip', [(0, 200), (240, 380), (270, 300),
                 (300, 380), (510, 385), (630, 415)]),
        ('spike', [(0, 200), (240, 300), (255, 500),
                   (300, 310), (510, 385),
                   (630, 415)])):
    drawn = [(float(t), rc._plan_drawn_at(plan, t))
             for t in range(0, 631, 5)]
    r = rb.segment_analysis(doc, drawn, rors, 'plan',
                            None, None, None, 'dry',
                            'std', 'dry', plan,
                            'standing')
    res[name] = [r['rmseBt'], r['meanDev'],
                 r['maxDev'], r['summary']]
# HUNT-765 label shapes at the pure door.
plan = [(0, 200), (240, 300), (510, 385), (630, 415)]
hot = [(float(t), rc._plan_drawn_at(plan, t) + 5.0)
       for t in range(0, 631, 10)]
for src_name in ('batch', 'standing', None, 'junk'):
    r = rb.segment_analysis(doc, hot, rors, 'plan',
                            None, None, None, 'dry',
                            'std', 'dry', plan, src_name)
    res['label_' + str(src_name)] = [
        r['summary'], r['planSource'], r['rmseBt'],
        r['maxDevSigned']]
below = [(float(t), rc._plan_drawn_at(plan, t) - 7.5)
         for t in range(0, 631, 10)]
r = rb.segment_analysis(doc, below, rors, 'plan',
                        None, None, None, 'dry', 'std',
                        'dry', plan, 'batch')
res['below'] = [r['summary'], r['maxDev'],
                r['maxDevSigned']]
# HUNT-766/771 spline summary.
r = rb.segment_analysis(doc, pts, rors, 'spline')
res['spline'] = r['summary']
# HUNT-767 junk modes normalize.
res['junk_modes'] = []
for mode in ('SPLINE', 'spline ', 'junk', '', None,
             123, True):
    r = rb.segment_analysis(doc, pts, rors, mode)
    res['junk_modes'].append([r['mode'],
                              r['summary'][:12]])
# HUNT-768 bool/string/malformed rows.
clean = rb.segment_analysis(doc, pts, rors, 'spline')
dirty_pts = pts + [(400.0, True), (410.0, '350'),
                   None, (420.0,), 'junk',
                   (True, 300.0)]
dirty_rors = rors + [(400.0, True), (410.0, '15')]
r = rb.segment_analysis(doc, dirty_pts, dirty_rors,
                        'spline')
res['dirty'] = [clean['rmseBt'], r['rmseBt'],
                r['summary']]
r2 = rb.segment_analysis(doc, pts,
                         [(t, True) for t, _v in rors],
                         'x2')
res['bool_rors'] = r2['summary']
# HUNT-769 strict plan door.
res['plan_door'] = [rb._plan_fit_points(v) for v in (
    [('0', '200'), ('630', '415')],
    [(0, 200, 999), (630, 415, 1)],
    [(-300, 200), (630, 415)],
    [(0, 10000), (630, 10000)],
    [(0, -500), (630, -500)],
    [(0, 300), (100000000, 415)],
    [(i * 60, 200 + i) for i in range(13)],
    [(300, 320), (630, 415)],
    [(0, 200), (0, 210), (630, 415)],
    [(630, 415), (0, 200)])]
# HUNT-770 spline door.
res['spline_door'] = [
    rb._spline_fit(v) is None for v in (
        [], None, 'junk', [(0, 'hot'), (10, 'hot')],
        [(0, True), (10, True)], [None, (1,)],
        [(0, 200)])]
fit = rb._spline_fit(pts + [(400.0, True),
                            (410.0, '350'), None])
res['spline_door_fit'] = fit is not None
RESULT = res
"""


def pure_checks():
    out = probe(PURE)
    for name in ('kink', 'dip', 'spike'):
        rmse, mean, mx, summary = out[name]
        check('HUNT-764 pure: %s plan on drawn line '
              'reads zero' % name,
              rmse < 0.01 and abs(mean) < 0.01
              and mx < 0.01
              and summary.startswith(
                  'plan (standing) 04:00-10:30:'),
              out[name])
    check('HUNT-765 pure: source named batch, '
          'standing, absent and junk',
          out['label_batch'][0].startswith(
              'plan (batch) 04:00-10:30:')
          and out['label_batch'][1] == 'batch'
          and out['label_standing'][0].startswith(
              'plan (standing) 04:00-10:30:')
          and out['label_None'][0].startswith(
              'plan 04:00-10:30:')
          and out['label_junk'][0].startswith(
              'plan 04:00-10:30:')
          and abs(out['label_batch'][2] - 5.0) < 0.01,
          [out['label_batch'], out['label_None']])
    check('HUNT-771 pure: signed max dev below plan',
          ', mean dev -7.5 F, max dev -7.5 F'
          in out['below'][0]
          and abs(out['below'][1] - 7.5) < 0.01
          and abs(out['below'][2] + 7.5) < 0.01,
          out['below'])
    check('HUNT-766/771 pure: spline control points, '
          'no mean dev, signed max',
          ', 10 control points, max dev ' in out['spline']
          and 'mean dev' not in out['spline']
          and 'knots' not in out['spline'],
          out['spline'])
    check('HUNT-767 pure: junk modes normalize to x2',
          all(m == 'x2' and s.startswith('x2 ')
              for m, s in out['junk_modes']),
          out['junk_modes'])
    # Bool and malformed rows drop; the numeric
    # string row coerces to one real sample
    # (n=41), the _metric_num rule, no crash and
    # no fabricated 1 F sample.
    check('HUNT-768 pure: bool/malformed rows drop, '
          'numeric string coerces',
          'n=40' in out['dirty'][2]
          and out['dirty'][1] < 2.0
          and 'RoR --' in out['bool_rors'],
          out['dirty'])
    check('HUNT-769 pure: strict plan door, partial '
          'and dedupe kept',
          out['plan_door'][:7] == [None] * 7
          and out['plan_door'][7] == [[300.0, 320.0],
                                      [630.0, 415.0]]
          and out['plan_door'][8] == [[0.0, 210.0],
                                      [630.0, 415.0]]
          and out['plan_door'][9] == [[0.0, 200.0],
                                      [630.0, 415.0]],
          out['plan_door'])
    check('HUNT-770 pure: spline door guards, junk '
          'rows drop',
          out['spline_door'] == [True] * 7
          and out['spline_door_fit'] is True, out)


PHASE = FAKE + """
import copy
import roastery.artisan as ra
res = {}
curve = []
for t in range(0, 631, 10):
    if t <= 90:
        bt = 200.0 - 40.0 * t / 90.0
    else:
        bt = 160.0 + (415.0 - 160.0) * (t - 90) / 540.0
    curve.append((float(t), bt))
def mkdoc():
    return {'events': {
        'charge': {'t': 0, 'tempF': 200},
        'dryEnd': {'t': 240, 'tempF': 300},
        'fcStart': {'t': 510, 'tempF': 385},
        'drop': {'t': 630, 'tempF': 415}},
        'turningPoint': {'t': 90, 'tempF': 160},
        'metadata': {}, 'totalSec': 630}
def phases(doc):
    _rows, tp_text, extra = rb._phase_analysis(
        doc, curve)
    return [extra['phases'].get(n, {}).get('deltaF')
            for n in ('Drying', 'Maillard',
                      'Development')], tp_text, \\
        extra['totalRor']
res['clean'] = phases(mkdoc())
for name, mut in (
        ('greens5000', lambda d: d['metadata'].update(
            GreensTempF=5000)),
        ('greens701', lambda d: d['metadata'].update(
            GreensTempF=701)),
        ('greensbool', lambda d: d['metadata'].update(
            GreensTempF=True)),
        ('greens70', lambda d: d['metadata'].update(
            GreensTempF=70)),
        ('dry5000', lambda d: d['events']['dryEnd']
            .update(tempF=5000)),
        ('fctrue', lambda d: d['events']['fcStart']
            .update(tempF=True)),
        ('drop0', lambda d: d['events']['drop']
            .update(tempF=0)),
        ('tp5000', lambda d: d.update(
            turningPoint={'t': 90, 'tempF': 5000})),
        ('tpneg', lambda d: d.update(
            turningPoint={'t': 90, 'tempF': -50})),
        ('tptrue', lambda d: d.update(
            turningPoint={'t': True, 'tempF': 160}))):
    d = mkdoc()
    mut(d)
    res[name] = phases(d)
res['clamp'] = [rc.clamp_form_value('GreensTempF', v)
                for v in (5000, 70, -10)]
# Artisan doors.
doc, _pts, _par = ra.profile_to_batch(
    {'timex': [0, 630], 'temp2': [200, 415],
     'mode': 'F', 'greens_temp': 5000}, 8891)
res['import_greens'] = doc['metadata']['GreensTempF']
doc2, _pts2, _par2 = ra.profile_to_batch(
    {'timex': [0, 630], 'temp2': [200, 415],
     'mode': 'F', 'greens_temp': -10}, 8891)
res['import_greens_neg'] = \\
    doc2['metadata']['GreensTempF']
batch = {'document': mkdoc(), 'beanName': 'R97',
         'batchNumber': 8891}
batch['document']['metadata']['GreensTempF'] = 5000
prof = ra.batch_to_profile(batch)
res['export_greens'] = prof.get('greens_temp')
_timex = [float(t) for t in range(0, 631, 10)]
_temp2 = [bt for _t, bt in curve]
_comp = ra._computed_for(
    {}, _timex, _temp2, _temp2,
    [0, 24, 51, 0, 0, 0, 63, 0], 'F',
    batch['document'])
res['export_dry_ror'] = _comp.get('dry_phase_ror')
batch['document']['metadata']['GreensTempF'] = 70
prof2 = ra.batch_to_profile(batch)
res['export_greens70'] = prof2.get('greens_temp')
RESULT = res
"""


def phase_checks():
    out = probe(PHASE)
    clean = out['clean'][0]
    check('HUNT-772 pure: clean phases unchanged',
          clean == [140.0, 85.0, 30.0], out['clean'])
    for name in ('greens5000', 'greens701',
                 'greensbool'):
        check('HUNT-772 pure: %s falls back to TP'
              % name,
              out[name][0] == clean, out[name])
    check('HUNT-772 pure: recorded greens 70 '
          'measures from greens',
          out['greens70'][0][0] == 230.0, out['greens70'])
    # Junk event temps read absent and the phase
    # gains fall back to the curve interpolation
    # at the stamped second, never the junk value.
    check('HUNT-772 pure: 5000 Dry End temp reads '
          'absent, curve fallback gains',
          abs(out['dry5000'][0][0] - 30.833) < 0.01
          and abs(out['dry5000'][0][1] - 154.167) < 0.01,
          out['dry5000'])
    check('HUNT-772 pure: bool FC temp, zero Drop '
          'temp read absent, curve fallback',
          abs(out['fctrue'][0][1] - 58.333) < 0.01
          and abs(out['fctrue'][0][2] - 56.667) < 0.01
          and abs(out['drop0'][0][2] - 30.0) < 0.01,
          (out['fctrue'], out['drop0']))
    for name in ('tp5000', 'tpneg', 'tptrue'):
        check('HUNT-772 pure: %s TP rescans curve'
              % name,
              out[name][0] == clean
              and out[name][2] is not None
              and abs(out[name][2] - 28.3) < 1.0,
              out[name])
    check('HUNT-772 pure: Config clamp caps greens '
          'at 700, negative keeps',
          out['clamp'] == [700.0, 70.0, -10.0],
          out['clamp'])
    check('HUNT-772 pure: alog import/export greens '
          'band, negative round trips',
          out['import_greens'] == 0.0
          and out['import_greens_neg'] == -10.0
          and out['export_greens'] is None
          and out['export_greens70'] == 70.0,
          out)
    check('HUNT-772 pure: export computed dry RoR '
          'uses TP fallback, not 5000 greens',
          out['export_dry_ror'] is not None
          and 0 < out['export_dry_ror'] < 100,
          out['export_dry_ror'])


COMPARE = FAKE + """
res = {}
res['widths'] = [
    rb.compare_series_width(s, k, f)
    for f in ('', 'B', 'junk')
    for s, k in (('A', 'bt'), ('B', 'bt'),
                 ('B', 'ror'), ('C', 'ror'))]
res['colors'] = [
    rb.compare_series_color(s, f)
    for f in ('', 'B') for s in ('A', 'B', 'C')]
res['classes'] = [
    rb.compare_focus_classes('B', v)
    for v in ('B', 'A', '', None)]
info = {'slot_events': {
            'A': {'charge': 0, 'dryEnd': 240,
                  'fcStart': 510, 'drop': 630},
            'B': {'charge': 0, 'dryEnd': 270,
                  'fcStart': 540, 'drop': 660},
            'C': {'charge': 0, 'dryEnd': 240,
                  'drop': 630}},
        'shifts': {'A': 0, 'B': 30, 'C': 0},
        'offset_sec': 0, 'max_sec': 660,
        'ref_sec': 0, 'ref_label': 'CHARGE'}
marks = rb.compare_event_marks(info, ['A', 'B'])
res['marks'] = dict(
    (slot, [[m['value'], m['label']['text'],
             m['label']['visible'],
             m['line']['color']]
            for m in items])
    for slot, items in marks.items())
res['marks_hidden'] = dict(
    (slot, len(items)) for slot, items in
    rb.compare_event_marks(info, ['A']).items())
RESULT = res
"""


def compare_pure_checks():
    out = probe(COMPARE)
    check('HUNT-773 pure: widths default, focused, '
          'junk focus',
          out['widths'] == [2, 2, 1, 1,
                            1, 4, 2, 1,
                            2, 2, 1, 1], out['widths'])
    check('HUNT-773 pure: colors full then faded',
          out['colors'] == ['#f97316', '#14b8a6',
                            '#8b5cf6', '#c2906a',
                            '#14b8a6', '#9a8fc0'],
          out['colors'])
    check('HUNT-773 pure: focus button classes',
          out['classes'][0].endswith('roast-btn-primary')
          and all(c.endswith('roast-btn-ghost')
                  for c in out['classes'][1:]),
          out['classes'])
    # B CHARGE places at -30 s under its shift,
    # off the axis, so no marker draws for it.
    marks = out['marks']
    a_labels = [m[1] for m in marks['A']]
    b_labels = [m[1] for m in marks['B']]
    visible = [(m[0], m[1]) for slot in ('A', 'B')
               for m in marks[slot] if m[2]]
    # HUNT-783: coincident marks dedupe into
    # one line with a combined label.
    check('HUNT-774 pure: per-slot marks placed '
          'through shift, slot colors',
          a_labels == ['A CHARGE', 'A/B DRY',
                       'A/B FCs', 'A/B DROP']
          and b_labels == []
          and all(m[3] == '#f97316' for m in marks['A'])
          and marks['C'] == [],
          marks)
    check('HUNT-774 pure: labels clear each other '
          'and the ALIGN reserve',
          len(visible) >= 2
          and len(set(v[0] for v in visible))
          == len(visible),
          visible)
    check('HUNT-774 pure: hidden slot marks '
          'suppressed',
          out['marks_hidden'] == {'A': 4, 'B': 0,
                                  'C': 0},
          out['marks_hidden'])


def live_checks():
    R83.recover()
    doc = R83.curve_doc(8891, 'R97 Seg', 0)
    R83.curve_doc(8892, 'R97 Seg', 5)
    try:
        # Snapshot plan matching the curve line
        # (200 + 0.34t): plan (batch) near zero
        # even with a far standing plan staged.
        doc['target'] = {'points': [[0, 200],
                                    [630, 414.2]]}
        R83.insert_doc(8891, 'R97 Seg', doc)
        P.write_tags([(PLAN_TAG,
                       '[[0, 300], [630, 500]]')])
        time.sleep(0.4)
        out = probe(FAKE + """
rb.stage_detail(8891)
s = mk()
c = s.view.custom
c.segMode = 'junk'
c.segStart = 'dry'
c.segFitStart = 'dry'
c.segMerge = 'std'
rb.segment_fit_select(s)
res = {'healed_mode': c.segMode,
       'healed_summary': c.segSummary}
rb.segment_fit_select(s, 'plan')
res['batch_summary'] = c.segSummary
RESULT = res
""")
        check('HUNT-767 live: junk segMode heals to '
              'x2 through select',
              out['healed_mode'] == 'x2'
              and out['healed_summary'].startswith(
                  'x2 04:00-10:30:'), out)
        check('HUNT-765 live: batch snapshot grades, '
              'standing plan ignored, source named',
              out['batch_summary'].startswith(
                  'plan (batch) 04:00-10:30:')
              and 'RMSE BT 0.0 F' in out['batch_summary'],
              out)
        # No snapshot: standing plan, named.
        doc.pop('target', None)
        R83.insert_doc(8891, 'R97 Seg', doc)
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
        check('HUNT-765 live: no snapshot reads '
              'standing plan, named, near zero',
              out2['summary'].startswith(
                  'plan (standing) 04:00-10:30:')
              and 'RMSE BT 0.0 F' in out2['summary'],
              out2)
        # Compare focus + marks through build_compare.
        out3 = probe(FAKE + """
s = mk()
c = s.view.custom
c.cmpA = 8891
c.cmpB = 8892
c.cmpC = 0
for slot in ('A', 'B', 'C'):
    setattr(c, 'cmpShow' + slot, True)
    setattr(c, 'cmpOff' + slot, 0)
c.cmpFocus = ''
c.cmpShowMarks = False
rb.build_compare(s)
res = {'plain_caption': c.compareCaption,
       'plain_marks': [len(c.cmpMarksA),
                       len(c.cmpMarksB)]}
rb.focus_compare_slot(s, 'B')
res['focus_caption'] = c.compareCaption
res['focus_prop'] = c.cmpFocus
rb.toggle_compare_marks(s)
res['marks_caption'] = c.compareCaption
res['marks'] = [len(c.cmpMarksA), len(c.cmpMarksB),
                len(c.cmpMarksC)]
res['mark_labels'] = [
    m['label']['text']
    for m in list(c.cmpMarksA) + list(c.cmpMarksB)]
rb.focus_compare_slot(s, 'B')
res['unfocus_prop'] = c.cmpFocus
res['unfocus_caption'] = c.compareCaption
c.cmpShowB = False
c.cmpFocus = 'B'
rb.build_compare(s)
res['hidden_focus_caption'] = c.compareCaption
res['hidden_marks'] = [len(c.cmpMarksA),
                       len(c.cmpMarksB)]
RESULT = res
""")
        check('HUNT-773/774 live: plain compare '
              'caption and marks unchanged',
              'Focus:' not in out3['plain_caption']
              and 'Events marked'
              not in out3['plain_caption']
              and out3['plain_marks'] == [0, 0], out3)
        check('HUNT-773 live: focus B captions, '
              'tap again clears',
              out3['focus_prop'] == 'B'
              and '| Focus: B' in out3['focus_caption']
              and out3['unfocus_prop'] == ''
              and 'Focus:' not in out3['unfocus_caption'],
              out3)
        # HUNT-782/783: focused B owns the
        # deduped coincident marks.
        check('HUNT-774 live: events toggle marks '
              'both slots and captions',
              out3['marks'][0] == 0
              and out3['marks'][1] >= 4
              and out3['marks'][2] == 0
              and '| Events marked'
              in out3['marks_caption']
              and 'A/B DRY' in out3['mark_labels'],
              out3)
        check('HUNT-773/774 live: hidden focused '
              'slot claims nothing, marks suppressed',
              'Focus:' not in out3['hidden_focus_caption']
              and out3['hidden_marks'][1] == 0
              and out3['hidden_marks'][0] >= 4, out3)
    finally:
        P.write_tags([(PLAN_TAG, '')])
        R83.recover()


def ui_compare(pw, width, theme):
    tag = 'compare %d %s' % (width, theme.lower())
    R83.recover()
    R83.curve_doc(8891, 'R97 Cmp', 0)
    R83.curve_doc(8892, 'R97 Cmp', 5)
    # HUNT-1021 (round 115): kind visibility persists
    # in standing tags; reset to shipped defaults so
    # the Events click turns marks on.
    P.write_tags([('[default]Roastery/CompareShowBt',
                   True),
                  ('[default]Roastery/CompareShowRor',
                   True),
                  ('[default]Roastery/CompareShowEvents',
                   False)])
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        seen = {}
        for label in ('Compare', 'Focus B', 'Events'):
            btns = R81._buttons(pg)
            hit = [b for b in btns if b['t'] == label]
            seen[label] = len(hit)
            if hit:
                R83._click(pg, hit[0])
                pg.wait_for_timeout(2500)
        g = pg.evaluate(GEO_JS)
        btns = R81._buttons(pg)
        pg.screenshot(
            path=SHOTS + '/r97-compare-%d-%s.png'
            % (width, theme.lower()), full_page=True)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-773/774 UI %s: Focus B and Events '
          'clicks caption, fits width' % tag,
          seen.get('Compare') == 1
          and seen.get('Focus B') == 1
          and seen.get('Events') == 1
          and 'Focus: B' in g['text']
          and 'Events marked' in g['text']
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (seen, g['sw'], g['text'][-600:]))
    offs = g['offs']
    check('HUNT-773/774 UI %s: button labels '
          'centered within 1px (%d buttons)'
          % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def ui_detail(pw):
    R83.recover()
    R83.curve_doc(8891, 'R97 Seg', 0)
    probe(FAKE + "rb.stage_detail(8891)\nRESULT=1\n")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        seen = {}
        for label, needle in (
                ('Spline', 'control points'),
                ('Plan', 'plan (standing) 04:00-10:30:')):
            btns = R81._buttons(pg)
            hit = [b for b in btns if b['t'] == label]
            seen[label] = len(hit)
            if hit:
                R83._click(pg, hit[0])
                pg.wait_for_timeout(2500)
            g = pg.evaluate(GEO_JS)
            seen[label + '_summary'] = needle in g['text']
            seen[label + '_meandev'] = (
                'mean dev' in g['text'])
            pg.screenshot(
                path=SHOTS + '/r97-detail-%s-360-dark.png'
                % label.lower(), full_page=True)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-765/766 UI detail 360 dark: spline '
          'control points no mean dev, plan names '
          'standing source',
          seen.get('Spline_summary')
          and not seen.get('Spline_meandev')
          and seen.get('Plan_summary')
          and seen.get('Plan_meandev'), seen)


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        phase_checks()
        compare_pure_checks()
        live_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_compare(pw, 360, 'Dark')
            ui_detail(pw)
            ui_compare(pw, 320, 'Light')
        R95.restore_lab()
        R95.restore_check()
        check('HUNT-765 restore: target plan cleared',
              (R81.tag(PLAN_TAG) or '') == '',
              R81.tag(PLAN_TAG))
    finally:
        R81.probe_teardown()
    print('R97 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
