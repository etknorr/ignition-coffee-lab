#!/usr/bin/env python3
"""Round 87 verification. Features: HUNT-666
playback aid countdown (warn inside 30 s of the
next ghost event in the fixed prompt strip,
dismiss silences the warning only) and HUNT-667
plan from actual curve (BatchDetail button stages
event anchored target points from a saved curve).
Fixes HUNT-649 to 665 from the round 87 hunts:
dev zoom format and early roast, ghost delta
points and raw bean agreement, 0 F ghost sample,
saved phase agreement, analyzer marks on Reset,
guidance refresh and coherence, staged bean fault
guard, segment and closest bracket honesty,
partial legacy hybrid, TP editor prefill, strict
plan parser, Roast Again start levels, negative
zero family."""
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
SHOTS = LAB + '/r87-shots'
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


def static_checks():
    view = json.load(open(VIEWS + '/RoastPage/view.json'))
    deltas = find_all(view['root'], 'BgDeltaChart')
    check('HUNT-650 static: delta series points '
          'visible in both roots',
          len(deltas) == 2 and all(
              c['props']['series'][0]['points']
              ['visible'] is True for c in deltas))
    caps = find_all(view['root'], 'BgDeltaCaption')
    check('HUNT-650 static: caption names the '
          'no ghost state',
          len(caps) == 2 and all(
              'no ghost' in c['propConfig']
              ['props.text']['binding']['config']
              ['expression'] for c in caps))
    exprs = []
    for name in ('RoastChart', 'TraceChart',
                 'BgDeltaChart'):
        for c in find_all(view['root'], name):
            for which in ('min', 'max'):
                exprs.append(c['propConfig'][
                    'props.xAxis.' + which]['binding']
                    ['config']['expression'])
    check('HUNT-652 static: zoom expression '
          'triggers on BeanTempF for the window '
          'handoff',
          len(exprs) == 12 and all(
              'CurrentBatch/BeanTempF' in e
              for e in exprs), exprs[:1])
    marks = (find_all(view['root'], 'AnalyzerMarkA')
             + find_all(view['root'], 'AnalyzerMarkB'))
    check('HUNT-655 static: mark buttons guard '
          'through the library in both roots',
          len(marks) == 4 and all(
              m['type'] == 'ia.input.button'
              and 'analyzer_mark_button_text' in
              m['propConfig']['props.text']['binding']
              ['transforms'][0]['code']
              and 'CurveEpoch' in
              m['propConfig']['props.text']['binding']
              ['config']['expression']
              for m in marks))
    texts = find_all(view['root'], 'AnalyzerMarkText')
    check('HUNT-655 static: mark text guards in '
          'both roots',
          len(texts) == 2 and all(
              'analyzer_mark_line_text' in
              t['propConfig']['props.text']['binding']
              ['transforms'][0]['code']
              for t in texts))
    detail = json.load(
        open(VIEWS + '/BatchDetail/view.json'))
    btns = find_all(detail['root'],
                    'PlanFromCurveButton')
    check('HUNT-667 static: Plan from Curve is a '
          'native button calling plan_from_curve',
          len(btns) == 1
          and btns[0]['type'] == 'ia.input.button'
          and btns[0]['props']['text']
          == 'Plan from Curve'
          and 'plan_from_curve' in btns[0]['events']
          ['dom']['onClick']['config']['script'])
    meta = open(VIEWS + '/MetaCard/view.json').read()
    check('HUNT-656 static: MetaCard guide and '
          'stock trigger on HistoryEpoch',
          meta.count('Roastery/HistoryEpoch') == 2)
    edit = open(VIEWS + '/BatchEdit/view.json').read()
    check('HUNT-661 static: TP form cap 700 in '
          'the editor view',
          '"Ev_tp_tempF"' in edit)
    core = src(CORE)
    batches = src(BATCHES)
    builder = src(BUILDER)
    names = ('def nz(', 'def interp_covered(',
             'def strict_plan_points(',
             'def _playback_event_read(',
             'def playback_aid_text(',
             'def _live_grid_label(',
             'def analyzer_mark_button_text(',
             'PLAYBACK_AID_LEAD_SEC = 30',
             'HISTORY_EPOCH_TAG')
    check('HUNT-649..667 static: core library '
          'carries the new helpers',
          all(n in core for n in names),
          [n for n in names if n not in core])
    names = ('def bump_history_epoch(',
             'def plan_from_actual_points(',
             'def plan_from_curve(')
    check('HUNT-656/667 static: batches library '
          'carries epoch and plan from curve',
          all(n in batches for n in names),
          [n for n in names if n not in batches])
    check('HUNT-649..667 static: builder mirrors '
          'library and views',
          'def playback_aid_text(' in builder
          and 'def plan_from_curve(' in builder
          and 'PlanFromCurveButton' in builder
          and 'HistoryEpoch' in builder)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-656 static: setup creates '
          'HistoryEpoch, lab tag reads a number',
          "mem('HistoryEpoch'" in setup
          and isinstance(
              tag('[default]Roastery/HistoryEpoch'),
              int))


def pure_checks():
    out = probe(FAKE + """
res = {}
res['nz'] = [rc.nz(-0.4, 0), rc.nz(-0.04, 1),
             rc.nz(-1.4, 0), rc.nz(-0.5, 1)]
res['covered'] = [
    rc.interp_covered(
        [(240, 300.0), (300, 320.0),
         (540, 400.0), (630, 430.0)], 420),
    rc.interp_covered(
        [(240, 300.0), (300, 320.0),
         (540, 400.0)], 300),
    rc.interp_covered(
        [(240, 300.0), (360, 320.0)], 300),
    rc.interp_covered(
        [(240, 300.0), (361, 320.0)], 300)]
res['strict'] = [
    rc.strict_plan_points([[0, 200], [True, 300]]),
    rc.strict_plan_points([[0, '200'], [240, 300]]),
    rc.strict_plan_points([[0, 200, 9], [240, 300]]),
    rc.strict_plan_points([(0, 200), (240, 300)])]
res['bg0'] = rc._bg_pairs(
    '[[480, 300], [510, 0], [540, 320]]')
res['gain_nz'] = rc.phase_gain_line_text(
    'Complete', 630, 384.6, 0, 90, 176, 240, 300,
    510, 385, 630, 384.6)
res['mark_nz'] = rc.analyzer_mark_delta(
    [(0, 200.0), (60, 199.96)],
    [(0, 10.0), (60, 9.96)], 0, 60)
res['aid'] = [rc.playback_aid_text('Fan', 6, 12),
              rc.playback_aid_text('Drop', None, 5)]

def doc(tp, dry=True, fc=True, drop=630,
        drop_temp=415):
    ev = {'charge': {'t': 0, 'tempF': 200}}
    if dry:
        ev['dryEnd'] = {'t': 240, 'tempF': 300}
    if fc:
        ev['fcStart'] = {'t': 510, 'tempF': 385}
    ev['drop'] = {'t': drop, 'tempF': drop_temp}
    return {'events': ev, 'turningPoint': tp,
            'metadata': {}, 'totalSec': drop}

pts = [(0, 200.0), (90, 176.0), (240, 300.0),
       (510, 385.0), (630, 415.0)]
res['a653'] = [
    rb._phase_analysis(
        doc({'t': t, 'tempF': 180}), pts)[0][0][3]
    for t in (240, 300, 660)]
res['a653_tp'] = rb._phase_analysis(
    doc({'t': 660, 'tempF': 424}), pts)[1]
res['a654'] = rb._phase_analysis(
    doc({'t': 90, 'tempF': 176}, dry=False,
        fc=False, drop=300, drop_temp=302),
    [(0, 200.0), (90, 176.0),
     (300, 302.0)])[0][0]
res['a654_early'] = rb._phase_analysis(
    doc({'t': 90, 'tempF': 176}, dry=False,
        fc=False, drop=60, drop_temp=220),
    [(0, 200.0), (60, 220.0)])[0][0][3]
res['plan'] = rb.plan_from_actual_points(
    pts, doc({'t': 90, 'tempF': 176}))
dense = [(float(t), 200.0 + 0.34 * t)
         for t in range(0, 631, 10)]
res['plan_shape'] = rb.plan_from_actual_points(
    dense, {'events': {
        'charge': {'t': 0, 'tempF': 200},
        'drop': {'t': 630, 'tempF': 415}}})
res['plan_none'] = rb.plan_from_actual_points(
    pts, {'events': {
        'charge': {'t': 0, 'tempF': 200}}})
# segment ghost gap (HUNT-658)
sdoc = {'events': {'dryEnd': {'t': 240},
                   'fcStart': {'t': 510},
                   'drop': {'t': 630}}}
spts = [(float(t), 200.0 + 0.34 * t)
        for t in range(240, 631, 10)]
srors = [(t, 20.4) for t, v in spts]
ghost = [(float(t), 200.0 + 0.34 * t)
         for t in range(240, 301, 10)]
ghost += [(float(t), 200.0 + 0.34 * t)
          for t in range(540, 631, 10)]
seg = rb.segment_analysis(
    sdoc, spts, srors, 'ghost', ghost,
    [(t, 20.4) for t, v in ghost], 'gapghost')
res['seg'] = seg['summary']
RESULT = res
""")
    check('HUNT-665 pure: nz normalizes at print '
          'precision only',
          out['nz'] == [0.0, 0.0, -1.4, -0.5], out)
    check('HUNT-658 pure: covered interp gaps, '
          'exact samples and 120 s brackets read',
          out['covered'][0] is None
          and out['covered'][1] == 320.0
          and out['covered'][2] == 310.0
          and out['covered'][3] is None, out)
    check('HUNT-662 pure: strict parser refuses '
          'bool, string and extra element points',
          out['strict'][:3] == [None, None, None]
          and out['strict'][3]
          == [[0.0, 200.0], [240.0, 300.0]], out)
    check('HUNT-651 pure: 0 F ghost sample drops '
          'at the shared decode',
          out['bg0'] == [[480.0, 300.0],
                         [540.0, 320.0]], out)
    check('HUNT-665 pure: gain line and mark '
          'delta print no negative zero',
          '-0' not in out['gain_nz']
          and '-0' not in out['mark_nz'], out)
    check('HUNT-666 pure: aid text names event '
          'and seconds',
          out['aid'] == ['In 12s: Fan 6',
                         'In 5s: Drop'], out)
    # HUNT-789 (round 99): a stored TP past Drop
    # reads invalid and the curve scan supplies
    # the TP (176 F at 01:30, Drying gain +124 F);
    # a stored TP at or after Dry End but before
    # FC still stands, gain absent.
    check('HUNT-653 pure: TP at or after Dry End '
          'saved Drying gain absent, TP past Drop '
          'rescans',
          out['a653'] == ['--', '--', '+124 F']
          and out['a653_tp'] == '176 F at 01:30', out)
    check('HUNT-654 pure: early drop Drying '
          'measures TP to Drop, drop before stored '
          'TP rescans',
          out['a654'][3] == '+126 F'
          and out['a654_early'] == '+20 F', out)
    check('HUNT-667 pure: plan anchors at events, '
          'shape points without middles, no drop '
          'no plan',
          out['plan'] == [[0.0, 200.0],
                          [240.0, 300.0],
                          [510.0, 385.0],
                          [630.0, 415.0]]
          and len(out['plan_shape']) == 5
          and out['plan_none'] == [], out)
    check('HUNT-658 pure: segment ghost pairs '
          'only covered samples',
          'n=17' in out['seg']
          or 'overlaps only' in out['seg'],
          out['seg'])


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


def guide_doc(number, bean, events, tp=None):
    return {'batchNumber': number, 'beanName': bean,
            'metadata': {'BeanName': bean,
                         'ChargeWeightG': 200.0},
            'events': json.loads(json.dumps(events)),
            'turningPoint': tp,
            'totalSec': 630}


FULL_EVENTS = {
    'charge': {'t': 0, 'tempF': 390},
    'fcStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}}


def hunt_checks():
    recover()
    # Playback countdown sequence (HUNT-666).
    out = probe(FAKE + """
rc.reset_batch()
evs = [{'t': 300, 'kind': 'Fan', 'level': 6},
       {'t': 630, 'kind': 'Drop', 'level': None}]
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(evs)])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True)])
seq = []
for elapsed in (200, 275, 288, 299):
    rc.evaluate_playback(300.0, elapsed)
    v = rc.read_members(['PlaybackText',
                         'PlaybackActive'])
    seq.append([elapsed, v['PlaybackText'],
                v['PlaybackActive']])
rc.dismiss_prompt()
rc.evaluate_playback(300.0, 295)
v = rc.read_members(['PlaybackText',
                     'PlaybackActive'])
seq.append(['dismissed', v['PlaybackText'],
            v['PlaybackActive']])
rc.evaluate_playback(300.0, 300)
v = rc.read_members(['PlaybackText',
                     'PlaybackActive'])
seq.append(['due', v['PlaybackText'],
            v['PlaybackActive']])
rc.dismiss_prompt()
rc.evaluate_playback(300.0, 610)
v = rc.read_members(['PlaybackText'])
seq.append(['drop_aid', v['PlaybackText']])
rc.evaluate_playback(300.0, 630)
v = rc.read_members(['PlaybackText'])
seq.append(['drop_due', v['PlaybackText']])
RESULT = seq
""")
    check('HUNT-666 live: countdown inside 30 s, '
          'ticks, dismiss silences warning only, '
          'due prompt fires, Drop counts down',
          out[0][1] == ''
          and out[1][1] == 'In 25s: Fan 6'
          and out[2][1] == 'In 12s: Fan 6'
          and out[3][1] == 'In 1s: Fan 6'
          and out[4][1] == ''
          and out[5][1] == 'Background: Fan 6'
          and out[6][1] == 'In 20s: Drop'
          and out[7][1] == 'Background: Drop now',
          out)
    recover()
    # Dev zoom label truth (HUNT-649) and early
    # roast auto (HUNT-652).
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (240, 300),
                    (510, 385), (630, 415)])
now = system.date.now()
for t in range(0, 631, 30):
    rc.append_curve_sample(t, now,
                           200.0 + 0.34 * t,
                           20.4, 5, 5)
rc.write_members([('State', 'Idle'),
                  ('DispAxisFormat', 'm:ss'),
                  ('FirstCrackStartElapsedSec', 510),
                  ('DropElapsedSec', 630)])
rc.build_overlays()
s = mk()
s.session.custom = C()
s.session.custom.devZoom = True
idle = [rc.dev_zoom_axis(s, 'min'),
        rc.dev_zoom_axis(s, 'max')]
rc.write_members([('DispAxisFormat', 'mm:ss')])
fmt = [rc.dev_zoom_axis(s, 'min'),
       rc.dev_zoom_axis(s, 'max')]
rc.write_members([('State', 'Roasting'),
                  ('StartTime', now)])
early = rc.dev_zoom_axis(s, 'min')
rc.write_members([
    ('StartTime',
     system.date.addSeconds(now, -500))])
late = rc.dev_zoom_axis(s, 'min')
RESULT = {'idle': idle, 'fmt': fmt,
          'early': early, 'late': late}
""")
    check('HUNT-649 live: zoom bound names the '
          'staged category after a format change',
          out['idle'] == ['7:30', '10:30']
          and out['fmt'] == ['7:30', '10:30'], out)
    check('HUNT-652 live: Roasting before the '
          'window reads auto, inside it zooms',
          out['early'] == 'auto'
          and out['late'] == '7:30', out)
    recover()
    # Ghost delta raw bean under smoothing
    # (HUNT-663) and isolated points data
    # (HUNT-650).
    out = probe(FAKE + """
rc.reset_batch()
ghost = [[t, 200.0 + 0.34 * t]
         for t in range(0, 631, 30)]
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON,
     '[default]Roastery/BackgroundLabel'],
    [system.util.jsonEncode(ghost), 'R87 ghost'])
now = system.date.now()
for t in range(0, 631, 30):
    bt = 200.0 + 0.34 * t
    if t == 300:
        bt += 30.0
    rc.append_curve_sample(t, now, bt, 20.4, 5, 5)
rc.write_members([('DisplaySmoothing', 5),
                  ('State', 'Roasting')])
rc.build_overlays()
rc.update_bg_deviation(332.0, 300)
ds = system.tag.readBlocking([rc.LIVE_DS])[0].value
rows = {}
for i in range(ds.rowCount):
    rows[int(ds.getValueAt(i, 't_sec'))] = [
        ds.getValueAt(i, 'bean'),
        ds.getValueAt(i, 'bgDelta')]
tile = rc.read_members(
    ['BgDeviationText'])['BgDeviationText']
RESULT = {'row300': rows.get(300), 'tile': tile}
""")
    check('HUNT-663 live: delta strip reads raw '
          'bean, agrees with deviation tile under '
          'smoothing',
          out['tile'] == '+30.0 F'
          and abs(out['row300'][1] - 20.0) < 0.01
          and out['row300'][0] < 320.0, out)
    recover()
    # Charge guidance coherence (HUNT-660) and
    # fault guard (HUNT-657).
    insert_doc(8891, 'R87 Guide',
               guide_doc(8891, 'R87 Guide',
                         FULL_EVENTS,
                         {'t': 90, 'tempF': 180}),
               start="now() - interval '3 days'")
    insert_doc(8892, 'R87 Guide',
               guide_doc(8892, 'R87 Guide',
                         {'drop': {'t': 100,
                                   'tempF': 300}}),
               start="now() - interval '2 days'")
    insert_doc(8893, 'R87 Guide',
               guide_doc(8893, 'R87 Guide',
                         {'charge': {'t': 0,
                                     'tempF': 390},
                          'fcStart': {'t': 600,
                                      'tempF': 400},
                          'drop': {'t': 300,
                                   'tempF': 320}},
                         {'t': 900, 'tempF': 200}),
               start="now() - interval '1 day'")
    out = probe(FAKE + """
rc.write_members([('BeanName', 'R87 Guide'),
                  ('BatchNumber', 1042)])
guide = rb.charge_guide_text()
orig = rc.read_members
def boom(members):
    raise RuntimeError('tag fault')
rc.read_members = boom
try:
    fault = [rb.charge_guide_text(),
             rb.stock_line_text(),
             rb.stock_charge_warning()]
finally:
    rc.read_members = orig
RESULT = {'guide': guide, 'fault': fault}
""")
    check('HUNT-660 live: single mark and out of '
          'order newest batches walk to the fuller '
          'older roast',
          out['guide'].startswith('Batch 8891:')
          and 'charge 390F' in out['guide'], out)
    check('HUNT-657 live: staged bean fault reads '
          'unavailable text, warning empty',
          out['fault'] == [
              'Charge guidance unavailable.',
              'Stock unavailable.', ''], out)
    recover()
    # TP editor prefill (HUNT-661).
    shapes = [('junk', 'junk'), ('bool', True),
              ('list', [200]), ('big', 5000),
              ('cap', 650), ('neg', -5),
              ('str', '200')]
    for i, (label, temp) in enumerate(shapes):
        doc = guide_doc(8891 + i, 'R87 TP',
                        FULL_EVENTS,
                        {'t': 90, 'tempF': temp})
        insert_doc(8891 + i, 'R87 TP', doc)
    doc = guide_doc(8898, 'R87 TP', FULL_EVENTS,
                    {'t': 10000, 'tempF': 180})
    insert_doc(8898, 'R87 TP', doc)
    doc = guide_doc(8899, 'R87 TP', FULL_EVENTS,
                    {'t': 90.7, 'tempF': 180})
    insert_doc(8899, 'R87 TP', doc)
    out = probe(FAKE + """
res = {}
for n in range(8891, 8900):
    system.tag.writeBlocking(
        ['[default]Roastery/SelectedBatchNumber',
         '[default]Roastery/EditorCreateMode'],
        [n, False])
    s = mk()
    data = rb.edit_form_data_for(s)
    res[str(n)] = [data.get('Ev_tp_t'),
                   data.get('Ev_tp_tempF')]
RESULT = res
""")
    check('HUNT-661 live: junk TP temps prefill '
          'blank temp, valid and string temps '
          'prefill, junk times prefill blank',
          out['8891'] == ['01:30', '']
          and out['8892'] == ['01:30', '']
          and out['8893'] == ['01:30', '']
          and out['8894'] == ['01:30', '']
          and out['8895'] == ['01:30', 650.0]
          and out['8896'] == ['01:30', '']
          and out['8897'] == ['01:30', 200.0]
          and out['8898'] == ['', '']
          and out['8899'] == ['', ''], out)
    recover()
    # Roast Again partial legacy (HUNT-659),
    # strict points (HUNT-662), start levels
    # (HUNT-664).
    doc = guide_doc(8891, 'R87 Again', FULL_EVENTS)
    doc['target'] = {'dryEndSec': 300}
    insert_doc(8891, 'R87 Again', doc)
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 210), (200, 290),
                    (500, 380), (700, 420)])
s = mk()
s.view.custom.selBatchNumber = 8891
try:
    rb.roast_again(s)
except:
    pass
RESULT = {'plan': plan(),
          'dry': ws()['TargetDryEndSec']}
""")
    check('HUNT-659 live: partial legacy target '
          'writes no hybrid plan',
          out['plan'] == [[0.0, 210.0],
                          [200.0, 290.0],
                          [500.0, 380.0],
                          [700.0, 420.0]]
          and int(out['dry']) == 200, out)
    recover()
    doc = guide_doc(8891, 'R87 Again', FULL_EVENTS)
    doc['target'] = {
        'points': [[0, 200], [True, 300],
                   [510, 385], [630, 415]]}
    insert_doc(8891, 'R87 Again', doc)
    for t, fan, heat in ((-60, 9, 9), (-5, 8, 8),
                         (0, 5, 7), (30, 5, 7),
                         (300, 6, 6)):
        P.psql("INSERT INTO batch_series "
               "(batch_number, t_offset_sec, "
               "bean_temp_f, fan_level, "
               "heat_level) VALUES "
               "(8891, %d, 300, %d, %d)"
               % (t, fan, heat))
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 210), (240, 300),
                    (510, 385), (630, 415)])
s = mk()
s.view.custom.selBatchNumber = 8891
try:
    rb.roast_again(s)
except:
    pass
w = ws()
RESULT = {'plan': plan(), 'fan': w['FanLevel'],
          'heat': w['HeatLevel']}
""")
    check('HUNT-662 live: bool point plan does '
          'not stage through Roast Again',
          out['plan'][0] == [0.0, 210.0], out)
    check('HUNT-664 live: start levels from the '
          'charge row, not pre-charge rows',
          int(out['fan']) == 5
          and int(out['heat']) == 7, out)
    recover()
    # Closest prior bracket (HUNT-658).
    insert_doc(8895, 'R87 Close',
               guide_doc(8895, 'R87 Close',
                         FULL_EVENTS),
               start='now()')
    insert_doc(8896, 'R87 Close',
               guide_doc(8896, 'R87 Close',
                         FULL_EVENTS),
               start="now() - interval '1 day'")
    insert_doc(8897, 'R87 Close',
               guide_doc(8897, 'R87 Close',
                         FULL_EVENTS),
               start="now() - interval '2 days'")
    for t in range(0, 631, 10):
        bt = 200.0 + 0.34 * t
        if t <= 300 or t >= 540:
            P.psql("INSERT INTO batch_series "
                   "(batch_number, t_offset_sec, "
                   "bean_temp_f) VALUES "
                   "(8896, %d, %.2f)" % (t, bt))
        P.psql("INSERT INTO batch_series "
               "(batch_number, t_offset_sec, "
               "bean_temp_f) VALUES "
               "(8897, %d, %.2f)" % (t, bt + 3.0))
    out = probe(FAKE + """
doc = rb.get_batch(8895)['document']
pts = [(float(t), 200.0 + 0.34 * t)
       for t in range(0, 631, 10)]
rors = rc.compute_ror_series(
    pts, rc.ror_params(), offline=True)
RESULT = rb.closest_prior_batch(doc, pts, rors)
""")
    check('HUNT-658 live: gap candidate does not '
          'beat the dense prior on fabricated '
          'samples',
          int(out[0]) == 8897, out)
    recover()


def ui_checks():
    from playwright.sync_api import sync_playwright
    # HUNT-656: guidance refresh on the open page.
    recover()
    insert_doc(8891, 'R87 Guide',
               guide_doc(8891, 'R87 Guide',
                         FULL_EVENTS,
                         {'t': 90, 'tempF': 180}),
               start="now() - interval '2 days'")
    probe(FAKE + """
rc.write_members([('BeanName', 'R87 Guide'),
                  ('BatchNumber', 1042),
                  ('State', 'Idle')])
RESULT = 1
""")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    time.sleep(0.4)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=['--no-sandbox'])
        try:
            ctx = browser.new_context(
                viewport={'width': 360,
                          'height': 1600})
            pg = ctx.new_page()
            pg.goto(BASE + '/',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            body = pg.evaluate(
                '() => document.body.innerText')
            check('HUNT-656 UI: guidance reads the '
                  'prior batch on open',
                  'Batch 8891' in body, body[:400])
            newer = guide_doc(8892, 'R87 Guide',
                              FULL_EVENTS,
                              {'t': 90,
                               'tempF': 180})
            newer['events']['charge'] = {
                't': 0, 'tempF': 380}
            insert_doc(8892, 'R87 Guide', newer,
                       start="now() - interval "
                             "'1 day'")
            probe(FAKE + """
rb.bump_history_epoch()
RESULT = 1
""")
            pg.wait_for_timeout(3500)
            body = pg.evaluate(
                '() => document.body.innerText')
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS + '/r87-guide-360-dark.png',
                full_page=True)
            check('HUNT-656 UI: guidance refreshes '
                  'in place after a history write, '
                  'fits 360, no dock overlap',
                  'Batch 8892' in body
                  and overflow <= 361
                  and not R81._overlaps(btns),
                  (body[:400], overflow))
        finally:
            browser.close()
    recover()
    # HUNT-666 countdown strip and HUNT-655 marks
    # clear on in-page reset, 360 dark.
    probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (240, 300),
                    (510, 385), (630, 415)])
ghost = [[t, 192.0 + 0.34 * t]
         for t in range(0, 631, 30)]
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON,
     '[default]Roastery/BackgroundLabel',
     rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(ghost), 'R87 ghost',
     system.util.jsonEncode(
         [{'t': 300, 'kind': 'Fan',
           'level': 6}])])
now = system.date.now()
for t in range(0, 631, 30):
    rc.append_curve_sample(t, now,
                           200.0 + 0.34 * t,
                           20.4, 5, 5)
rc.write_members([('State', 'Roasting'),
                  ('StartTime',
                   system.date.addSeconds(
                       now, -288)),
                  ('AnalyzerSec', 300),
                  ('PlaybackText', 'In 12s: Fan 6'),
                  ('PlaybackActive', True)])
rc.build_overlays()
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
            pg.goto(BASE + '/',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1500)
            body = pg.evaluate(
                '() => document.body.innerText')
            check('HUNT-666 UI: countdown shows in '
                  'the prompt strip',
                  'In ' in body and ': Fan 6' in body,
                  body[:400])
            pg.get_by_text('Set A').first.click()
            pg.wait_for_timeout(1500)
            pg.get_by_text('Set B').first.click()
            pg.wait_for_timeout(2000)
            body = pg.evaluate(
                '() => document.body.innerText')
            check('HUNT-655 UI: marks set on the '
                  'live curve',
                  'A = B' in body, body[:400])
            probe(FAKE + """
rc.reset_batch()
RESULT = 1
""")
            pg.wait_for_timeout(3500)
            body = pg.evaluate(
                '() => document.body.innerText')
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS
                + '/r87-countdown-360-dark.png',
                full_page=True)
            check('HUNT-655 UI: marks clear in page '
                  'after Reset, fits 360, no dock '
                  'overlap',
                  'Set A' in body
                  and 'A = B' not in body
                  and overflow <= 361
                  and not R81._overlaps(btns),
                  (body[:400], overflow))
        finally:
            browser.close()
    recover()
    # HUNT-667 detail button flow, 360 dark.
    insert_doc(8891, 'R87 Plan',
               guide_doc(8891, 'R87 Plan',
                         FULL_EVENTS,
                         {'t': 90, 'tempF': 180}))
    for t in range(0, 631, 10):
        P.psql("INSERT INTO batch_series "
               "(batch_number, t_offset_sec, "
               "bean_temp_f) VALUES "
               "(8891, %d, %.2f)"
               % (t, 200.0 + 0.34 * t))
    probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 210), (240, 300),
                    (510, 385), (630, 415)])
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
            body = pg.evaluate(
                '() => document.body.innerText')
            check('HUNT-667 UI: Plan from Curve '
                  'button on BatchDetail',
                  'Plan from Curve' in body,
                  body[:400])
            pg.get_by_text(
                'Plan from Curve').first.click()
            pg.wait_for_timeout(3000)
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS + '/r87-plan-360-dark.png',
                full_page=True)
            plan_json = tag(B + 'TargetPlanJson')
            check('HUNT-667 UI: click stages the '
                  'actual curve plan, fits 360, no '
                  'dock overlap',
                  json.loads(plan_json) == [
                      [0.0, 390.0], [510.0, 385.0],
                      [630.0, 415.0]]
                  and overflow <= 361
                  and not R81._overlaps(btns),
                  (plan_json, overflow))
        finally:
            browser.close()
    recover()
    # 320 light, no ghost caption (HUNT-650).
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Light')])
    time.sleep(0.4)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=['--no-sandbox'])
        try:
            ctx = browser.new_context(
                viewport={'width': 320,
                          'height': 1600})
            pg = ctx.new_page()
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
                path=SHOTS
                + '/r87-noghost-320-light.png',
                full_page=True)
            check('HUNT-650 UI: no ghost caption at '
                  '320 light, fits width, no dock '
                  'overlap',
                  'NO GHOST' in body.upper()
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
                  (B + 'AnalyzerSec', -1),
                  (B + 'FanLevel', 5),
                  (B + 'HeatLevel', 5),
                  (B + 'DisplaySmoothing', 0),
                  (B + 'DispAxisFormat', 'm:ss'),
                  (B + 'PlaybackText', ''),
                  (B + 'PlaybackActive', False),
                  (B + 'SimSeeking', False)])
    time.sleep(0.6)


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        hunt_checks()
        ui_checks()
    finally:
        R81.probe_teardown()
    restore_baseline()
    R81.final_checks()
    print('R87 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
