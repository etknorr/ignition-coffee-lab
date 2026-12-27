#!/usr/bin/env python3
"""Round 103 verification. Feature HUNT-845 RoR
fit degree 1 to 4 (Artisan polyfitdeg on the
delta axis; the RoR segment mode shipped
quadratic only in HUNT-777): session prop
segRorDeg default 2, native degree button row,
summary and refusals name the degree, junk
staged degree reads 2 and writes back healed.
Feature HUNT-846 spline control point count:
session prop segSplinePts default 0 (Auto, the
span rule), native Auto/6/8/10/12/14 button row,
summary names the fitted count, junk reads
Auto. Static guards, scratch build byte
identical, pure polynomial probes, live staging,
BatchDetail UI at 360 dark and 320 light with
button labels centered within 1px, lab restore
verified. Fixer HUNT-847 to 863: guard identity
exact match, relative baseline component naming,
relative Time .alog, guard chain caching, prune
baselines, negative relative status wording,
live spike band, .alog import caps, shared AUC
base, cool cap, FC RoR coverage, playback band,
drawn plan RoR boundary, print bands, backup
sanitize on write, segment stamp floor, stored
0 sample missing."""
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
SHOTS = LAB + '/r103-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
TOGGLES = ('ShowGhostRor', 'ShowPhaseBands',
           'ShowTimeGuide')
DEG_BUTTONS = ['SegRorDeg%dButton' % d
               for d in (1, 2, 3, 4)]
SPL_BUTTONS = (['SegSplineAutoButton']
               + ['SegSpline%dButton' % n
                  for n in (6, 8, 10, 12, 14)])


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
    validator = src(REPO + '/roastery/scripts/'
                    'validate_roastery_artisan.py')
    check('HUNT-845/846 static: degree and spline '
          'count in library and builder',
          all(n in batches and n in builder for n in (
              'HUNT-845', 'HUNT-846',
              'def _choice_int(',
              'ror_degree=2', 'spline_points=0',
              "'segRorDeg'", "'segSplinePts'"))
          or all(n in batches for n in (
              'HUNT-845', 'HUNT-846',
              'def _choice_int('))
          and 'segRorDeg' in builder
          and 'segSplinePts' in builder)
    view = json.load(open(VIEWS + '/BatchDetail'
                          '/view.json'))
    ok = True
    for name in DEG_BUTTONS + SPL_BUTTONS:
        found = find_all(view['root'], name)
        ok = ok and len(found) == 1 \
            and found[0]['type'] == 'ia.input.button' \
            and 'segment_fit_select' in json.dumps(
                found[0]) \
            and 'seg_button_classes' in json.dumps(
                found[0]) \
            and name in validator
    card = find_all(view['root'], 'SegmentCard')
    check('HUNT-845/846 static: ten native choice '
          'buttons wired, validator allowlist, '
          'defaults 2 and Auto, card basis auto (r104)',
          ok
          and view['custom'].get('segRorDeg') == 2
          and view['custom'].get('segSplinePts') == 0
          and len(card) == 1
          and card[0]['position']['basis'] == 'auto')
    core = src(R81.CORE)
    artisan = src(R81.ARTISAN)
    check('HUNT-847 to 863 static: fixer markers '
          'across libraries and builder',
          all(('HUNT-%d' % n) in core
              for n in (847, 848, 850, 851, 853,
                        858, 859))
          and all(('HUNT-%d' % n) in artisan
                  for n in (849, 854))
          and all(('HUNT-%d' % n) in batches
                  for n in (855, 856, 857, 860,
                            861, 862, 863))
          and all(('HUNT-%d' % n) in builder
                  for n in range(847, 864)))
    R81.scratch_build_check()


PURE = FAKE + """
doc = {'events': {
    'dryEnd': {'t': 240, 'tempF': 300},
    'fcStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}}}
pts = [(float(t), 200 + 0.34 * t)
       for t in range(0, 631, 10)]
def ror_true(t):
    x = (t - 435) / 195.0
    return 25 - 8 * x + 3 * x * x - 2 * x ** 3
rors = [(float(t), ror_true(t))
        for t in range(0, 631, 10)]
res = {}
for deg in (1, 2, 3, 4):
    r = rb.segment_analysis(doc, pts, rors, 'ror',
                            ror_degree=deg)
    res['deg%d' % deg] = [r['summary'],
                          r['rmseRor'],
                          len(r['fitRor']),
                          len(r['fit']),
                          r['rorDegree']]
res['junk_deg'] = [
    rb.segment_analysis(doc, pts, rors, 'ror',
                        ror_degree=j)['rorDegree']
    for j in (None, 0, 5, True, 'x', 2.5, [])]
res['coerce_deg'] = [
    rb.segment_analysis(doc, pts, rors, 'ror',
                        ror_degree=j)['rorDegree']
    for j in ('3', 4.0)]
for n in (0, 6, 8, 10, 12, 14):
    r = rb.segment_analysis(doc, pts, rors,
                            'spline',
                            spline_points=n)
    res['spl%d' % n] = [r['summary'],
                        r['splinePoints']]
res['junk_spl'] = [
    rb.segment_analysis(doc, pts, rors, 'spline',
                        spline_points=j)['splinePoints']
    for j in (3, 21, 'x', True, None, [])]
res['spl_small'] = len(
    rb._spline_fit([(0, 1), (10, 2)], 14)[1])
res['choice'] = [rb._choice_int(v, 1, 4, 2)
                 for v in (1, '2', 3.0, True, 'x',
                           0, 5, 2.5, None)]
RESULT = res
"""


def pure_checks():
    out = probe(PURE)
    check('HUNT-845 pure: cubic RoR exact at x3 '
          'and x4, worse at x1 and x2, summary '
          'names degree, fitRor drawn, BT empty',
          out['deg3'][1] < 1e-6
          and out['deg4'][1] < 1e-6
          and out['deg1'][1] > out['deg2'][1] > 0.1
          and out['deg1'][0].startswith('RoR x1 ')
          and out['deg4'][0].startswith('RoR x4 ')
          and all(out['deg%d' % d][2] == 40
                  and out['deg%d' % d][3] == 0
                  and out['deg%d' % d][4] == d
                  for d in (1, 2, 3, 4)),
          out)
    check('HUNT-845 pure: junk degree reads 2, '
          'numeric string and integral float '
          'coerce',
          out['junk_deg'] == [2] * 7
          and out['coerce_deg'] == [3, 4]
          and out['choice'] == [1, 2, 3, 2, 2, 2,
                                2, 2, 2],
          out)
    check('HUNT-846 pure: spline counts named in '
          'summary, Auto keeps span rule 10, junk '
          'reads Auto, small sample clamps to 4',
          ', 10 control points,' in out['spl0'][0]
          and all(', %d control points,' % n
                  in out['spl%d' % n][0]
                  and out['spl%d' % n][1] == n
                  for n in (6, 8, 10, 12, 14))
          and out['junk_spl'] == [0] * 6
          and out['spl_small'] == 4,
          out)


def live_checks():
    R83.recover()
    R83.curve_doc(8891, 'R103 Seg', 0)
    try:
        out = probe(FAKE + """
rb.stage_detail(8891)
s = mk()
c = s.view.custom
c.segMode = 'ror'
c.segStart = 'dry'
c.segFitStart = 'dry'
c.segMerge = 'std'
c.segRorDeg = 3
c.segSplinePts = 6
rb.segment_fit_select(s)
res = {'ror_summary': c.segSummary,
       'deg': c.segRorDeg, 'spl': c.segSplinePts}
rb.segment_fit_select(s, 'spline')
res['spl_summary'] = c.segSummary
c.segRorDeg = 'junk'
c.segSplinePts = 99
rb.segment_fit_select(s, 'ror')
res['healed'] = [c.segSummary, c.segRorDeg,
                 c.segSplinePts]
ds = system.tag.readBlocking(
    ['[default]Roastery/DetailDS'])[0].value
res['cols'] = list(ds.columnNames)
res['fitror_nonnull'] = len([
    ds.getValueAt(r, 'fitRor')
    for r in range(ds.rowCount)
    if ds.getValueAt(r, 'fitRor') is not None])
RESULT = res
""")
        check('HUNT-845/846 live: staged degree and '
              'count ride segment_fit_select, junk '
              'staging heals to 2 and Auto, fitRor '
              'column draws',
              out['ror_summary'].startswith('RoR x3 ')
              and out['deg'] == 3
              and out['spl'] == 6
              and ', 6 control points,'
              in out['spl_summary']
              and out['healed'][0].startswith(
                  'RoR x2 ')
              and out['healed'][1:] == [2, 0]
              and 'fitRor' in out['cols']
              and out['fitror_nonnull'] > 5,
              out)
    finally:
        R83.recover()


def _click_label(pg, label, occurrence=0):
    btns = [b for b in R81._buttons(pg)
            if b['t'] == label]
    btns.sort(key=lambda b: (b['y'], b['x']))
    if len(btns) <= occurrence:
        return len(btns)
    R83._click(pg, btns[occurrence])
    pg.wait_for_timeout(4000)
    return len(btns)


def ui_detail(pw, width, theme):
    tag = '%d %s' % (width, theme.lower())
    R83.recover()
    R83.curve_doc(8891, 'R103 Seg', 0)
    probe(FAKE + "rb.stage_detail(8891)\nRESULT=1\n")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    seen = {}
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
        seen['ror_btn'] = _click_label(pg, 'RoR')
        # Second x3 by height is the degree row;
        # the first is the BT mode row.
        seen['x3_btns'] = _click_label(pg, 'x3', 1)
        g = pg.evaluate(GEO_JS)
        seen['ror_x3'] = 'RoR x3' in g['text']
        seen['spl_btn'] = _click_label(pg, 'Spline')
        seen['six_btn'] = _click_label(pg, '6')
        g = pg.evaluate(GEO_JS)
        seen['spl6'] = '6 control points' in g['text']
        pg.screenshot(
            path=SHOTS + '/r103-detail-%d-%s.png'
            % (width, theme.lower()), full_page=True)
        btns = R81._buttons(pg)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-845/846 UI detail %s: RoR degree '
          'x3 and spline 6 clicks summarize, fits '
          'width, no dock overlap' % tag,
          seen.get('ror_btn') == 1
          and seen.get('x3_btns') == 2
          and seen.get('ror_x3')
          and seen.get('spl_btn') == 1
          and seen.get('spl6')
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (seen, g['sw']))
    offs = g['offs']
    check('HUNT-845/846 UI detail %s: button '
          'labels centered within 1px (%d buttons)'
          % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


ALARM_FAKE = FAKE + """
import roastery.artisan as ra
class C2: pass
def mk_alarm():
    s = C2(); s.view = C2(); s.view.custom = C2()
    s.view.custom.alarmsDs = None
    s.view.custom.alarmCount = 0
    s.view.custom.alarmIdx = 0
    s.view.custom.alarmNote = ''
    s.view.custom.alarmSetsLabel = ''
    s.view.custom.alarmSetNote = ''
    s.view.custom.alarmGuardLabel = ''
    s.view.custom.selBatchNumber = 0
    s.view.custom.saveNote = ''
    s.view.custom.stockNote = ''
    s.view.custom.blendNote = ''
    return s
def alarm(name, value, action='Message',
          enabled=True, offset=0, source='Time',
          cond='>=', guard='Charge'):
    return {'name': name, 'enabled': enabled,
            'guard': guard, 'offsetSec': offset,
            'source': source, 'cond': cond,
            'value': float(value),
            'message': name + '-HIT',
            'action': action}
def guarded(d, target, neg=False, rel=False):
    d = dict(d)
    d['guardAlarmKey'] = rc._alarm_guard_ref(target)
    d['guardAlarmName'] = target['name']
    if neg:
        d['guardAlarmNeg'] = True
    if rel:
        d['guardAlarmRel'] = True
    return d
def set_defs(defs):
    rc.write_members([('AlarmDefsJson',
                       system.util.jsonEncode(defs))])
def set_temp(temp):
    rc.write_members([('ActiveSource', 'WebSocket')])
    system.tag.writeBlocking(
        ['[default]Roastery/CurrentBatch/Sources/'
         'WebSocket/BeanTempF'], [temp])
    import time as _time
    for _i in range(20):
        _time.sleep(0.15)
        _v = rc.read_members(['BeanTempF'])['BeanTempF']
        if _v == temp or (_v != _v and temp != temp):
            break
def stage(elapsed, temp=400.0, ror=10.0,
          state='Roasting'):
    now = system.date.now()
    rc.write_members([
        ('State', state),
        ('StartTime',
         system.date.addSeconds(now, -elapsed)),
        ('RateOfRiseF', ror),
        ('AlarmMessageSeq', 0), ('DropTempF', 0.0),
        ('TurningPointElapsedSec', -1),
        ('ChargeTempF', 200.0)])
    set_temp(temp)
def evaluate(elapsed, temp=400.0, ror=10.0):
    stage(elapsed, temp, ror)
    rc.evaluate_alarms()
    return rc.read_members(['AlarmText'])['AlarmText']
def clear_latches():
    system.tag.writeBlocking(
        [rc.ALARM_TRIGGERED_TAG,
         rc.ALARM_TRIGGER_BASE_TAG], ['', ''])
    rc.write_members([('_AlarmFiredJson', '')])
"""


def fixer_alarm_checks():
    R83.recover()
    try:
        out = probe(ALARM_FAKE + """
res = {}
# HUNT-847: Z, Y guarded Z, G same condition
# as Y, Dep relative guarded G.
z = alarm('Z', 30)
y = guarded(alarm('Y', 300, source='BT'), z)
g = alarm('G', 300, source='BT')
dep = guarded(alarm('Dep', 50, source='BT'), g,
              rel=True)
defs = [z, y, g, dep]
keys = [rc._alarm_key(d) for d in defs]
refs = [rc._alarm_key_ref(k) for k in keys]
res['match'] = rc._alarm_guard_match_indices(
    dep['guardAlarmKey'], defs, keys, refs)
res['export_guard'] = ra.alarms_to_profile(
    defs, 'F')['alarmguard'][3]
set_defs(defs)
s = mk_alarm()
rc.alarm_editor_load(s, 3)
res['editor_guard'] = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/GuardAlarmIdx'])[0].value
# G disabled: Z and Y trigger, Dep must not
# fire off Y.
defs_off = [z, y, dict(g, enabled=False), dep]
set_defs(defs_off)
clear_latches()
res['disabled_eval'] = evaluate(60, 350.0)
# G enabled: triggers at 300, Dep delta +50.
set_defs(defs)
clear_latches()
res['g_eval'] = evaluate(60, 300.0)
res['dep_eval'] = evaluate(90, 350.0)
# HUNT-848: guard triggers with BT dead.
t = alarm('T', 30)
dep2 = guarded(alarm('Dep2', 50, source='BT'), t,
               rel=True)
set_defs([t, dep2])
clear_latches()
res['dead_guard'] = evaluate(30, 0.0)
res['dead_later'] = evaluate(60, 400.0)
res['dead_later2'] = evaluate(90, 650.0)
res['dead_status'] = rc.alarm_guard_status_text(
    [t, dep2])
# Offset still triggers, status says so.
dep3 = guarded(alarm('Dep3', 50, source='BT',
                     offset=60), t, rel=True)
set_defs([t, dep3])
clear_latches()
evaluate(30, 0.0)
res['offset_status'] = \
    rc.alarm_guard_status_text([t, dep3])
res['offset_eval'] = evaluate(95, 400.0)
# RoR NaN baseline component.
dep4 = guarded(alarm('Dep4', 20, source='RoR'), t,
               rel=True)
set_defs([t, dep4])
clear_latches()
# The RoR tag coerces NaN to 0, so seed the
# captured baseline the NaN capture writes:
# [elapsed, bt, None]. A later real RoR must
# not delta fire from it.
evaluate(30, 300.0, 10.0)
_bases = rc._alarm_trigger_bases()
for _k in list(_bases.keys()):
    _bases[_k] = [30.0, 300.0, None]
system.tag.writeBlocking(
    [rc.ALARM_TRIGGER_BASE_TAG],
    [system.util.jsonEncode(_bases)])
res['ror_later'] = evaluate(60, 350.0, 50.0)
res['ror_status'] = rc.alarm_guard_status_text(
    [t, dep4])
# Negative relative, charge temp dead.
g2 = alarm('G2', 300)
negrel = guarded(alarm('NegRel', 50, source='BT'),
                 g2, neg=True, rel=True)
set_defs([g2, negrel])
clear_latches()
# Stage cold first: a hot temp change with
# the staged 200 F charge temp would latch
# the Message before the charge temp clears.
stage(60, 0.0)
rc.write_members([('ChargeTempF', 0.0)])
import time as _time
for _i in range(20):
    _time.sleep(0.15)
    if rc.read_members(
            ['ChargeTempF'])['ChargeTempF'] == 0.0:
        break
set_temp(400.0)
rc.evaluate_alarms()
res['negrel_eval'] = rc.read_members(
    ['AlarmText'])['AlarmText']
res['negrel_status'] = \
    rc.alarm_guard_status_text([g2, negrel])
# Junk baselines.
system.tag.writeBlocking(
    [rc.ALARM_TRIGGER_BASE_TAG],
    [system.util.jsonEncode(
        {'a': [True, True, True],
         'b': [60, 5000, 10],
         'c': [60, 300, 5000]})])
res['junk_bases'] = rc._alarm_trigger_bases()
# HUNT-851: prune clears bases.
bad = dict(alarm('Bad', 10),
           guardAlarmKey=rc.ALARM_GUARD_JUNK_KEY,
           guardAlarmName='gone')
system.tag.writeBlocking(
    [rc.ALARM_TRIGGERED_TAG],
    [system.util.jsonEncode([rc._alarm_key(bad)])])
system.tag.writeBlocking(
    [rc.ALARM_TRIGGER_BASE_TAG],
    [system.util.jsonEncode(
        {rc._alarm_guard_ref(bad): [10, 300, 5],
         'other': [1, 200, 1]})])
res['pruned'] = rc._prune_stale_trigger_latch([bad])
res['prune_bases'] = rc._alarm_trigger_bases()
res['prune_latch'] = system.tag.readBlocking(
    [rc.ALARM_TRIGGERED_TAG])[0].value
# HUNT-852: negative relative dead guard
# status keeps the word relative.
g3 = dict(alarm('G3', 300, source='BT'),
          enabled=False)
negrel2 = guarded(alarm('NegRel2', 50,
                        source='BT'),
                  g3, neg=True, rel=True)
stage(60, 400.0)
res['negrel_dead_status'] = \
    rc.alarm_guard_status_text([g3, negrel2])
# HUNT-850: 100 long relative chain timing.
chain = [alarm('C0', 10)]
for i in range(1, 100):
    chain.append(guarded(
        alarm('C%d' % i, 10, source='BT'),
        chain[-1], rel=True))
set_defs(chain)
clear_latches()
import time as _t
_t0 = _t.time()
res['chain_status'] = \
    rc.alarm_guard_status_text(chain)
res['chain_status_sec'] = _t.time() - _t0
_t0 = _t.time()
res['chain_eval'] = evaluate(60, 400.0)
res['chain_eval_sec'] = _t.time() - _t0
RESULT = res
""")
    finally:
        R83.recover()
    check('HUNT-847 alarm: exact guard match, '
          'editor stages G, export row 2, disabled '
          'G does not fire Dep off Y, enabled G '
          'delta fires',
          out['match'] == [2]
          and out['export_guard'] == 2
          and out['editor_guard'] == 2
          and 'Dep-HIT' not in out['disabled_eval']
          and 'Dep-HIT' in out['dep_eval'],
          out)
    check('HUNT-848 alarm: dead BT baseline '
          'never delta fires and status names BT, '
          'offset still triggers and says so',
          'Dep2-HIT' not in out['dead_later']
          and 'Dep2-HIT' not in out['dead_later2']
          and 'no BT baseline' in out['dead_status']
          and 'only its offset' in out['offset_status']
          and 'Dep3-HIT' in out['offset_eval'],
          out)
    check('HUNT-848 alarm: RoR NaN and negative '
          'charge temp components named, junk '
          'baselines rejected or missing',
          'Dep4-HIT' not in out['ror_later']
          and 'no RoR baseline' in out['ror_status']
          and 'NegRel-HIT' not in out['negrel_eval']
          and 'no BT baseline' in out['negrel_status']
          and 'a' not in out['junk_bases']
          and out['junk_bases']['b'][1] is None
          and out['junk_bases']['c'][2] is None,
          out)
    check('HUNT-851/852 alarm: prune clears '
          'baseline with latch, negative relative '
          'status keeps relative',
          out['pruned'] == 1
          and list(out['prune_bases'].keys())
          == ['other']
          and out['prune_latch'] == '[]'
          and 'If Not Alarm relative guard'
          in out['negrel_dead_status']
          and 'arms without' in out['negrel_dead_status'],
          out)
    check('HUNT-850 alarm: 100 chain status and '
          'eval under 5 s each',
          out['chain_status_sec'] < 5
          and out['chain_eval_sec'] < 5,
          (out['chain_status_sec'],
           out['chain_eval_sec']))


def fixer_artisan_checks():
    out = probe(ALARM_FAKE + """
res = {}
def profile(rows, mode='F'):
    n = len(rows)
    return {'mode': mode,
            'alarmflag': [1] * n,
            'alarmtime': [r.get('when', 0)
                          for r in rows],
            'alarmoffset': [r.get('offset', 0)
                            for r in rows],
            'alarmsource': [r.get('source', 1)
                            for r in rows],
            'alarmcond': [r.get('cond', 1)
                          for r in rows],
            'alarmtemperature': [
                r.get('temp', 300.0) for r in rows],
            'alarmguard': [r.get('guard', -1)
                           for r in rows],
            'alarmnegguard': [-1] * n,
            'alarmaction': [0] * n,
            'alarmbeep': [0] * n,
            'alarmstrings': [
                r.get('name', 'A%d' % i)
                for i, r in enumerate(rows)]}
# HUNT-849 import: offset only.
defs, note, _l = ra.profile_alarms(profile([
    {'name': 'Guard', 'source': -3, 'offset': 30,
     'temp': 0.0},
    {'name': 'Rel', 'when': 10, 'guard': 0,
     'source': -3, 'offset': 60, 'temp': 0.0}]))
res['rel_time_import'] = [
    defs[1].get('guardAlarmRel'), defs[1]['value'],
    defs[1]['offsetSec'], defs[1]['cond'], note]
defs, note, _l = ra.profile_alarms(profile([
    {'name': 'Guard', 'source': -3, 'offset': 30,
     'temp': 0.0},
    {'name': 'RelLe', 'when': 10, 'guard': 0,
     'source': -3, 'offset': 60, 'cond': 0,
     'temp': 30.0}]))
res['rel_time_lossy'] = [defs[1]['value'],
                         defs[1]['cond'], note]
# Export folds first fire delay.
g = alarm('G', 300, source='BT')
for name, cond, value, offset in (
        ('Ge', '>=', 120, 0), ('Le', '<=', -10, 60),
        ('Eq', '==', 120, 0), ('Ne', '!=', 0, 0)):
    dep = guarded(alarm(name, value, source='Time',
                        cond=cond, offset=offset),
                  g, rel=True)
    arr = ra.alarms_to_profile([g, dep], 'F')
    back, _n, _l = ra.profile_alarms(
        dict(arr, mode='F'))
    res['exp_' + name] = [
        arr['alarmtime'][1], arr['alarmoffset'][1],
        arr['alarmcond'][1],
        back[1]['value'], back[1]['offsetSec'],
        ra.alarms_to_profile_note([g, dep])]
# HUNT-854 import caps.
prof = {'mode': 'F', 'beans': 'X',
        'timex': [float(t) for t in range(0, 661, 30)]
        + [1000000000.0],
        'temp2': [200.0 + t * 0.35
                  for t in range(0, 661, 30)]
        + [300.0],
        'temp1': [200.0] * 24,
        'timeindex': [0, 8, 17, 0, 0, 0, 21, 23],
        'weight': [1e308, 1e308, 'kg'],
        'moisture_greens': 250.0,
        'moisture_roasted': 1e308,
        'ambient_humidity': 250.0,
        'volume': [1e308, 1e308, 'l'],
        'density': [1e308, 'kg', 1, 'ml'],
        'defects_weight': 1e308}
doc, points, _x = ra.profile_to_batch(prof, 9999)
meta = doc['metadata']
res['import_caps'] = [
    meta['ChargeWeightG'], meta['WeightOutG'],
    meta['MoisturePct'], meta['RoastedMoisturePct'],
    meta['AmbientHumidityPct'], meta['VolumeInMl'],
    meta['VolumeOutMl'], meta['DensityGL'],
    meta['DefectsWeightG'], doc['totalSec'],
    doc['artisan']['events']['coolEndSec'],
    max(p['t'] for p in points),
    'Infinity' in system.util.jsonEncode(doc),
    'NaN' in system.util.jsonEncode(doc)]
RESULT = res
""")
    check('HUNT-849 alog: relative Time imports '
          'offset as delta, lossy cond named',
          out['rel_time_import'][:4]
          == [True, 60.0, 60, '>=']
          and out['rel_time_lossy'][:2] == [60.0, '>=']
          and 'offset only' in out['rel_time_lossy'][2]
          and 'RelLe' in out['rel_time_lossy'][2],
          out)
    check('HUNT-849 alog: relative Time export '
          'folds delay, reimport fires same, '
          'lossy conds named',
          out['exp_Ge'][:5] == [10, 120, 1, 120.0, 120]
          and out['exp_Le'][:3] == [10, 60, 0]
          and out['exp_Eq'][1] == 120
          and out['exp_Ne'][1] == 1
          and all('offset only' in out['exp_' + n][5]
                  for n in ('Le', 'Eq', 'Ne'))
          and out['exp_Ge'][5] == '',
          out)
    check('HUNT-854 alog: inf metadata, percent '
          'and absurd times capped on import',
          out['import_caps'] == [
              0.0, 0.0, 100.0, 100.0, 100.0, 0.0,
              0.0, 0.0, 0.0, 630, None, 660,
              False, False],
          out['import_caps'])


def fixer_batch_checks():
    out = probe(FAKE + """
res = {}
pts = [(float(t), 200 + 0.34 * t)
       for t in range(0, 631, 10)]
def doc_with(detail, charge_temp=200):
    return {'events': {
        'charge': {'t': 0, 'tempF': charge_temp},
        'dryEnd': {'t': 240, 'tempF': 300},
        'fcStart': {'t': 510, 'tempF': 385},
        'drop': {'t': 630, 'tempF': 415}},
        'metadata': {}, 'totalSec': 630,
        'aucDetail': detail}
for name, detail, ct in (
        ('negbase', {'begin': 'Charge',
                     'baseF': -1000,
                     'fromEvent': False}, 200),
        ('bigcharge', {'begin': 'Charge',
                       'baseF': 212,
                       'fromEvent': True}, 5000),
        ('boolbase', {'begin': 'Charge',
                      'baseF': True,
                      'fromEvent': False}, 200)):
    doc = doc_with(detail, ct)
    head = rb._doc_auc(pts, doc, 630)
    rows, _tp, extra = rb._phase_analysis(doc, pts)
    phase_sum = sum(
        p['aucFMin'] for p in extra['phases'].values()
        if p['aucFMin'] is not None)
    res['auc_' + name] = [head, phase_sum]
# HUNT-856 cool cap and mmss.
doc = doc_with({'begin': 'Charge', 'baseF': 212,
                'fromEvent': False})
doc['artisan'] = {'events': {'coolEndSec': 1e30}}
rows, _tp, extra = rb._phase_analysis(doc, pts)
res['cool'] = [[r[0] for r in rows],
               extra['coolSec'], rb._mmss(1e30),
               rb._mmss(True), rb._mmss(float('inf'))]
# HUNT-857 FC RoR coverage.
short = [(float(t), 200 + 0.34 * t)
         for t in range(0, 121, 10)]
rows, _tp, extra = rb._phase_analysis(
    doc_with(None), short)
res['fcs_far'] = extra['fcsRor']
doc2 = doc_with(None)
doc2['events']['fcStart'] = {'t': 120, 'tempF': 241}
rows, _tp, extra = rb._phase_analysis(doc2, short)
res['fcs_near'] = extra['fcsRor']
# HUNT-858/859/863 pure doors.
res['playback'] = [rc._playback_bt_read(620.0),
                   rc._playback_bt_read(700.0),
                   rc._playback_bt_read(701.0)]
plan = [(0.0, 200.0), (300.0, 320.0),
        (600.0, 410.0)]
res['drawn'] = [rc._plan_drawn_ror_at(plan, 600.0),
                rc._plan_ror_at(plan, 600.0),
                rc._plan_drawn_ror_at(plan, 630.0)]
res['bt_reading'] = [rb._bt_reading(0),
                     rb._bt_reading(True),
                     rb._bt_reading(200),
                     rb._bt_reading(5000)]
# HUNT-853 live gates (pure doors).
res['live_bt'] = [rc._live_bt(5000.0),
                  rc._live_bt(0.0),
                  rc._live_bt(620.0)]
# HUNT-862 segment stamp floor.
doc3 = {'events': {
    'dryEnd': {'t': 0.4, 'tempF': 300},
    'fcStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}},
    'metadata': {}, 'totalSec': 630}
res['seg_interval'] = rb._segment_interval(
    doc3, pts, 'dry')
doc4 = {'events': {
    'dryEnd': {'t': 240, 'tempF': 300},
    'fcStart': {'t': 0.4, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}},
    'metadata': {}, 'totalSec': 630}
rors = [(float(t), 20.0) for t in range(0, 631, 10)]
res['seg_fc120'] = rb.segment_analysis(
    doc4, pts, rors, 'x2',
    start_choice='fc120')['summary']
# HUNT-861 backup sanitize then plan.
bundle = {rb.BACKUP_MARKER: rb.BACKUP_VERSION,
    'batches': [{
        'batchNumber': 42, 'beanName': 'X',
        'roastStart': None, 'roastEnd': None,
        'dropTempF': 5000,
        'document': {'batchNumber': 42,
                     'beanName': 'X',
                     'alarms': 'junk'},
        'series': [
            {'t': 0, 'bt': 200, 'fan': 99,
             'heat': -3},
            {'t': 60, 'bt': 0},
            {'t': -5, 'bt': 210},
            {'t': 120, 'bt': 250, 'ror': 10}]}],
    'beanStock': [{'beanName': 'X',
                   'stockG': 1000000000}],
    'blendRecipes': [{'recipe': 'B', 'total': 1e9,
                      'name1': 'X', 'pct1': 250,
                      'name2': '', 'pct2': -5,
                      'name3': '', 'pct3': 50}],
    'roastSchedule': [
        {'beanName': 'X', 'targetG': 0, 'note': ''},
        {'beanName': 'Y', 'targetG': 1e9,
         'note': ''}],
    'settings': {}}
clean = rb._sanitize_backup_bundle(bundle)
try:
    plan = rb._plan_backup(clean)
    res['backup_plan'] = [
        len(plan['batches']), len(plan['stock']),
        len(plan['blends']), len(plan['schedule']),
        plan['batches'][0]['dropTempF'],
        plan['batches'][0]['series'],
        clean.get('sanitizedNotes')]
except Exception as e:
    res['backup_plan'] = ['refused', str(e)]
RESULT = res
""")
    check('HUNT-855 batches: phase AUC sum '
          'matches headline on junk bases',
          all(abs(out['auc_' + n][0]
                  - out['auc_' + n][1]) < 1.0
              for n in ('negbase', 'bigcharge',
                        'boolbase')),
          out)
    check('HUNT-856/857 batches: cool cap, '
          'mmss cap, FC RoR coverage',
          'Cool' not in out['cool'][0]
          and out['cool'][1] is None
          and out['cool'][2:] == ['120:00', '', '']
          and out['fcs_far'] is None
          and out['fcs_near'] is not None,
          out)
    check('HUNT-853/858/859/863 batches: live '
          'band, playback 700, drawn RoR end, '
          'stored 0 missing',
          out['live_bt'] == [None, None, 620.0]
          and out['playback'] == [620.0, 700.0, None]
          and abs(out['drawn'][0]
                  - out['drawn'][1]) < 1e-9
          and out['drawn'][0] != 0
          and out['drawn'][2] == 0
          and out['bt_reading']
          == [False, False, True, False],
          out)
    check('HUNT-862 batches: sub-second stamps '
          'anchor nothing, fc120 unavailable '
          'named',
          out['seg_interval'] == [390.0, 630.0]
          and 'fc120 unavailable' in out['seg_fc120'],
          out)
    check('HUNT-861 batches: own backup '
          'sanitizes and plans, notes named, '
          '0 sample round trips',
          out['backup_plan'][:5]
          == [1, 1, 1, 1, None]
          and {'t': 60, 'bt': 0.0}
          in out['backup_plan'][5]
          and out['backup_plan'][5][0]['fan'] == 9
          and out['backup_plan'][5][0]['heat'] == 0
          and len(out['backup_plan'][6]) >= 5,
          out['backup_plan'])


def fixer_live_checks():
    # HUNT-853 live curve/BBP spike gates and
    # HUNT-860 print bands on a junk document.
    R83.recover()
    doc = R83.meta_doc(
        8892, 'R103 Junk',
        {'ChargeWeightG': True,
         'MoisturePct': 1e308},
        events={
            'charge': {'t': 0, 'tempF': 200},
            'dryEnd': {'t': True, 'tempF': 5000},
            'fcStart': {'t': 510, 'tempF': 385},
            'drop': {'t': 999999, 'tempF': 5000}},
        extra={'totalSec': 1e308,
               'weightLossPct': True,
               'auc': 1e308, 'dropTempF': 5000})
    R83.insert_doc(8892, 'R103 Junk', doc)
    for t, bt, ror, fan, heat in (
            (0, 200, 10, 5, 5), (60, 0, 10, 5, 5),
            (120, 250, 1e308, 99, -3),
            (999999, 300, 10, 5, 5)):
        P.psql(
            'INSERT INTO batch_series '
            '(batch_number,t_offset_sec,bean_temp_f,'
            'rate_of_rise_f,fan_level,heat_level) '
            'VALUES (8892,%d,%s,%s,%d,%d)'
            % (t, bt, ror, fan, heat))
    try:
        out = probe(FAKE + """
res = {}
# Curve capture spike gate.
system.tag.writeBlocking(
    [rc.CURVE_SAMPLES], [rc.empty_curve_dataset()])
now = system.date.now()
rc.append_curve_sample(0, now, 200.0, 10.0, 5, 5)
rc.append_curve_sample(60, now, 5000.0, 10.0, 5, 5)
rc.append_curve_sample(120, now, 0.0, 10.0, 5, 5)
rc.append_curve_sample(180, now, 620.0, 10.0, 5, 5)
res['curve'] = [(p['t'], p['bt'])
                for p in rc.curve_points()]
res['auc_live'] = rc.auc_between(
    [(p['t'], p['bt']) for p in rc.curve_points()],
    0, 212.0)
# BBP spike gate.
ds = rc.empty_bbp_dataset()
ds = system.dataset.addRow(ds, [0.0, now, 410.0])
ds = system.dataset.addRow(ds, [60.0, now, 5000.0])
system.tag.writeBlocking([rc.BBP_DS], [ds])
res['bbp_samples'] = rc.bbp_samples()
res['bbp'] = rc.bbp_compute(
    [(0.0, 410.0), (60.0, 250.0), (120.0, 200.0)])
# Print bands.
_fname, csv_text = rb.build_csv_text(8892)
_fname, html = rb.build_summary_html(8892)
res['csv'] = csv_text
res['html_len'] = len(html)
res['html'] = html
RESULT = res
""")
    finally:
        R83.recover()
    check('HUNT-853 live: spike and 0 samples '
          'never enter curve, AUC or BBP',
          out['curve'] == [[0, 200.0], [180, 620.0]]
          and out['auc_live'] < 700
          and out['bbp_samples'] == [[0.0, 410.0]],
          out)
    check('HUNT-860 live: CSV and HTML print '
          'no bool, absurd or out of band junk',
          'True' not in out['csv']
          and '1e+308' not in out['csv']
          and '999999' not in out['csv']
          and '5000' not in out['html']
          and 'True' not in out['html']
          and out['html_len'] < 20000
          and max(len(line) for line
                  in out['csv'].splitlines()) < 200,
          (out['csv'], out['html_len']))



def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        live_checks()
        fixer_alarm_checks()
        fixer_artisan_checks()
        fixer_batch_checks()
        fixer_live_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_detail(pw, 360, 'Dark')
            ui_detail(pw, 320, 'Light')
        R95.restore_lab()
        P.write_tags([
            ('[default]Roastery/ShowTimeGuide', True),
            ('[default]Roastery/AlarmEditor/'
             'GuardAlarmNeg', False),
            ('[default]Roastery/AlarmEditor/'
             'GuardAlarmRel', False),
            ('[default]Roastery/AlarmSetsJson', '[]'),
            ('[default]Roastery/BgAlarmsJson', ''),
            ('[default]Roastery/AlarmTriggeredJson',
             ''),
            ('[default]Roastery/AlarmTriggerBaseJson',
             ''),
            ('[default]Roastery/PlaybackTriggerMode',
             'Time'),
            ('[default]Roastery/ShowGhostRor', True),
            ('[default]Roastery/ShowPhaseBands', True),
            (B + 'ActiveSource', 'Simulated'),
            (B + 'Sources/WebSocket/BeanTempF', 0.0)])
        R95.restore_check()
        check('HUNT-845/846 restore: guide on, '
              'guards off, alarm stores empty, '
              'trigger mode Time, toggles on',
              R81.tag('[default]Roastery/'
                      'ShowTimeGuide') is True
              and R81.tag('[default]Roastery/'
                          'AlarmEditor/'
                          'GuardAlarmNeg') is False
              and R81.tag('[default]Roastery/'
                          'AlarmEditor/'
                          'GuardAlarmRel') is False
              and R81.tag('[default]Roastery/'
                          'AlarmSetsJson') == '[]'
              and R81.tag('[default]Roastery/'
                          'BgAlarmsJson') == ''
              and R81.tag('[default]Roastery/'
                          'AlarmTriggeredJson') == ''
              and R81.tag('[default]Roastery/'
                          'AlarmTriggerBaseJson') == ''
              and R81.tag('[default]Roastery/'
                          'PlaybackTriggerMode')
              == 'Time'
              and all(R81.tag('[default]Roastery/'
                              + t) is True
                      for t in TOGGLES))
    finally:
        R81.probe_teardown()
    print('R103 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
