#!/usr/bin/env python3
"""Round 102 verification. Feature HUNT-827
relative If Alarm mode (Artisan alarmtime 10):
guardAlarmRel, value is a delta from the guard
trigger reading, a positive offset triggers that
many seconds after the guard, whichever first,
negative relative anchors at charge, editor
Relative checkbox, table and status naming,
backup, set and per-batch carry, .alog import
and export. Feature HUNT-828 equal and not
equal alarm conditions. Fixer HUNT-829 to 844:
negative gate fixpoint order, import ring
through a negative edge, chained dead gate
status, editor junk guard staging, junk
polarity identity, time guide grid clamp,
already triggered status wording, live spike
band, event stamp temp band, Drop stamp
refusal, phase and segment 7200 cap, ghost
staging drop cap, fanHeatTrace level band and
negative percent, stock and blend amount cap,
alarm set name NFC fold, parse_mmss strict
digits. Static guards, pure probes, live
evaluation, editor, UI at 360 dark and 320
light, lab restore verified."""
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
SHOTS = LAB + '/r102-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
GUIDE_TAG = '[default]Roastery/ShowTimeGuide'
NEG_TAG = '[default]Roastery/AlarmEditor/GuardAlarmNeg'
REL_TAG = '[default]Roastery/AlarmEditor/GuardAlarmRel'
BG_TAG = '[default]Roastery/BgAlarmsJson'
TRIG_TAG = '[default]Roastery/AlarmTriggeredJson'
BASE_TAG = '[default]Roastery/AlarmTriggerBaseJson'


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def static_checks():
    core = src(R81.CORE)
    artisan = src(R81.ARTISAN)
    batches = src(R81.BATCHES)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-827 static: relative in library, '
          'builder, artisan, setup tags',
          all(n in core and n in builder for n in (
              'HUNT-827', 'guardAlarmRel',
              'def _alarm_guard_rel(',
              "'GuardAlarmRel'",
              'ALARM_TRIGGER_BASE_TAG'))
          and 'guardAlarmRel' in artisan
          and "mem('GuardAlarmRel'" in setup
          and "mem('AlarmTriggerBaseJson'" in setup)
    check('HUNT-828 static: equal and not equal '
          'conds in library, builder, artisan',
          'ALARM_CONDS' in core
          and "'=='" in builder and "'!='" in builder
          and 'HUNT-828' in artisan)
    check('HUNT-829 to 844 static: fixer markers '
          'across libraries',
          all(('HUNT-%d' % n) in core
              for n in (829, 831, 832, 833, 834,
                        835, 836, 837, 838, 839,
                        840, 843))
          and all(('HUNT-%d' % n) in artisan
                  for n in (830, 840, 841))
          and all(('HUNT-%d' % n) in batches
                  for n in (837, 839, 840, 842,
                            844)))
    view = json.load(open(VIEWS + '/SettingsAlarms'
                          '/view.json'))
    rel = find_all(view['root'], 'AlGuardRelCheck')
    cond = find_all(view['root'], 'AlCondField')
    text = json.dumps(view)
    check('HUNT-827/828 static: Relative checkbox '
          'and == != cond options in editor',
          len(rel) == 1
          and rel[0]['type'] == 'ia.input.checkbox'
          and 'GuardAlarmRel' in text
          and '"value": "=="' in text
          and '"value": "!=" ' not in text
          and '"value": "!=" ' .strip() in text,
          (len(rel), len(cond)))
    R81.scratch_build_check()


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
    # BeanTempF is an expression over the active
    # source slot; stage through WebSocket.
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

PURE = ALARM_FAKE + """
res = {}
alpha = alarm('Alpha', 10, 'Banner')
pos = guarded(alarm('Pos', 20), alpha)
rel = guarded(alarm('Rel', 20), alpha, rel=True)
negrel = guarded(alarm('NegRel', 20), alpha,
                 neg=True, rel=True)
res['identity'] = [
    rc._alarm_key(rel) != rc._alarm_key(pos),
    rc._alarm_key(negrel) != rc._alarm_key(rel),
    rc._alarm_key(pos) == rc._alarm_key(
        dict(pos, guardAlarmRel=False)),
    rc._alarm_guard_rel(
        dict(rel, guardAlarmRel='yes')) is False,
    rc._alarm_guard_alarm(
        dict(rel, guardAlarmRel='yes'))[0]
        == rc.ALARM_GUARD_JUNK_KEY,
    rc._alarm_guard_alarm(
        dict(alarm('X', 1), guardAlarmRel=True))[0]
        == rc.ALARM_GUARD_JUNK_KEY]
def val(defs):
    try:
        rc._validate_alarm_defs_text(
            system.util.jsonEncode(defs))
        return 'ok'
    except:
        return 'refused'
eq = alarm('Eq', 400, source='BT', cond='==')
ne = alarm('Ne', 400, source='BT', cond='!=')
res['validator'] = [
    val([alpha, rel]), val([alpha, negrel]),
    val([dict(rel, guardAlarmRel='yes')]),
    val([dict(alarm('X', 1), guardAlarmRel=True)]),
    val([eq]), val([ne]),
    val([dict(eq, cond='>')])]
res['table'] = []
for dep in (rel, negrel,
            dict(rel, guardAlarmRel='yes'),
            dict(pos, guardAlarmNeg='yes')):
    set_defs([alpha, dep])
    res['table'].append(
        rc.alarms_table_dataset()
            .getValueAt(1, 'guardAlarm'))
res['status_rel'] = rc.alarm_guard_status_text(
    [alpha, rel])
res['status_junk'] = rc.alarm_guard_status_text(
    [alpha, dict(pos, guardAlarmNeg='yes')])
# HUNT-843 set name NFC fold.
nfc = u'Caf' + unichr(233)
nfd = u'Cafe' + unichr(769)
res['set_key'] = [rc._alarm_set_key(nfc)
                  == rc._alarm_set_key(nfd),
                  rc._alarm_set_key(u'Stra' + unichr(223) + u'e')
                  == rc._alarm_set_key('STRASSE')]
try:
    rc._validate_alarm_sets_text(
        system.util.jsonEncode(
            [{'name': nfc, 'defs': []},
             {'name': nfd, 'defs': []}]))
    res['set_validator'] = 'ok'
except:
    res['set_validator'] = 'refused'
# HUNT-844 parse_mmss strict digits.
def pm(s):
    try:
        return rb.parse_mmss(s)
    except:
        return 'refused'
res['mmss'] = [pm('600'), pm(' 10:00 '),
               pm('04:30'), pm('5:0'), pm('10.5'),
               pm('4:30.9'), pm('1e3'), pm('-1:30'),
               pm('1:60'), pm(True)]
# HUNT-842 label and caps.
res['g_label'] = [len(rb._g_label(1e308)),
                  rb._g_label(123456789.123)]
# HUNT-839 shares and phase cap.
res['shares'] = [rc.shares_100([1e308, 1.0], 1e308),
                 rc.shares_100([240, 270, 120], 630)]
doc = {'events': {
    'charge': {'t': 0, 'tempF': 200},
    'dryEnd': {'t': 240, 'tempF': 300},
    'firstCrackStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 999999, 'tempF': 415}},
    'totalSec': 999999, 'phases': {}}
rows, _tp, _an = rb._phase_analysis(doc, [])
res['phase_rows'] = [r[0] for r in rows]
doc2 = dict(doc)
doc2['events'] = dict(doc['events'])
doc2['events']['drop'] = {'t': 1e308, 'tempF': 415}
rows2, _t2, _a2 = rb._phase_analysis(doc2, [])
res['phase_rows2'] = [r[0] for r in rows2]
res['segment'] = rb._segment_interval(
    {'events': {'drop': {'t': 999999}}},
    'dry', 'drop')
# HUNT-837 degree band.
res['degree'] = [rb.roast_degree(5000),
                 rb.roast_degree(415),
                 rb.roast_degree(0)]
# HUNT-841 negative percent.
res['pct'] = [ra._internal_from_pct(-50),
              ra._internal_from_pct(0),
              ra._internal_from_pct(50),
              ra._pct_from_internal(-6.0)]
# HUNT-834 guide clamp to staged grid top.
rc.reset_batch()
now = system.date.now()
rc.write_members([('State', 'Roasting'),
                  ('StartTime',
                   system.date.addSeconds(now, -420)),
                  ('BeanTempF', 385.0)])
for t in range(0, 421, 30):
    rc.append_curve_sample(
        t, system.date.addSeconds(now, t - 420),
        200.0 + 0.45 * t, 20.0, 5, 5)
rc.build_live_curve()
rc.write_members([
    ('State', 'Dropped'),
    ('StartTime', system.date.addSeconds(now, -900))])
res['guide_clamp'] = [i['value']
                      for i in rc.time_guide_items()]
rc.write_members([
    ('State', 'Roasting'),
    ('StartTime',
     system.date.addSeconds(now, -86400))])
res['guide_cap'] = [i['value']
                    for i in rc.time_guide_items()]
RESULT = res
"""


def pure_checks():
    R83.recover()
    try:
        out = probe(PURE)
    finally:
        R83.recover()
    check('HUNT-827 pure: relative identity, junk '
          'relative sentinel, validator carry',
          out['identity'] == [True] * 6
          and out['validator'] == ['ok', 'ok',
                                   'refused',
                                   'refused', 'ok',
                                   'ok', 'refused'],
          (out['identity'], out['validator']))
    check('HUNT-827/833 pure: table prefixes rel, '
          'not rel, junk shown; status names '
          'relative and junk If Not',
          out['table'] == ['rel Alpha', 'not rel Alpha',
                           'rel Alpha', 'not Alpha']
          and 'Relative' in out['status_rel']
          and 'If Not Alarm guard "Alpha"'
          in out['status_junk'],
          (out['table'], out['status_junk'][:200]))
    check('HUNT-843/844/842 pure: set NFC fold, '
          'parse_mmss strict, g_label abbreviates',
          out['set_key'] == [True, True]
          and out['set_validator'] == 'refused'
          and out['mmss'] == [600, 600, 270, 300,
                              'refused', 'refused',
                              'refused', 'refused',
                              'refused', 'refused']
          and out['g_label'][0] <= 8,
          (out['set_key'], out['mmss'],
           out['g_label']))
    check('HUNT-839/837/841 pure: shares robust, '
          'phase drop cap, segment cap, degree '
          'band, negative percent round trip',
          out['shares'][0] is not None
          and sum(x for x in out['shares'][1]
                  if x) == 100
          and 'Development' not in out['phase_rows']
          and 'Development' not in out['phase_rows2']
          and out['segment'] is None
          and out['degree'][0] == ''
          and out['degree'][1] != ''
          and out['degree'][2] == ''
          and out['pct'] == [-6.0, 0.0, 6.0, -50.0],
          (out['shares'], out['phase_rows'],
           out['degree'], out['pct']))
    check('HUNT-834 pure: guide clamps to staged '
          'grid top and the 7200 cap',
          out['guide_clamp'] == ['10:30']
          and out['guide_cap'] == ['10:30'],
          (out['guide_clamp'], out['guide_cap']))


LIVE = ALARM_FAKE + """
res = {}
rc.reset_batch()
# HUNT-827 relative BT delta: guard fires at
# 300 F, dependent value +50 fires at 350.
g = alarm('Guard', 300, 'Banner', source='BT',
          guard='None')
dep = guarded(alarm('RelDep', 50, source='BT',
                    guard='None'), g, rel=True)
set_defs([g, dep])
clear_latches()
res['rel_early'] = evaluate(60, temp=290.0)
res['rel_guard'] = evaluate(120, temp=300.0)
res['rel_below'] = evaluate(180, temp=340.0)
res['rel_hit'] = evaluate(240, temp=355.0)
res['bases'] = system.tag.readBlocking(
    [rc.ALARM_TRIGGER_BASE_TAG])[0].value
# Positive offset trigger: fires 60 s after the
# guard even with the delta unmet.
dep2 = guarded(alarm('RelOff', 50, offset=60,
                     source='BT', guard='None'),
               g, rel=True)
set_defs([g, dep2])
clear_latches()
res['off_first'] = evaluate(60, temp=300.0)
res['off_bases'] = system.tag.readBlocking(
    [rc.ALARM_TRIGGER_BASE_TAG])[0].value
res['off_early'] = evaluate(100, temp=310.0)
res['off_hit'] = evaluate(130, temp=310.0)
# Negative relative anchors at charge 200 F.
g3 = alarm('Guard', 350, 'Banner', source='BT',
           guard='None')
dep3 = guarded(alarm('NegRel', 100, source='BT',
                     guard='None'), g3,
               neg=True, rel=True)
set_defs([g3, dep3])
clear_latches()
res['negrel_hit'] = evaluate(60, temp=310.0)
# Baseline missed: guard already triggered with
# no baseline recorded.
set_defs([g, dep])
clear_latches()
system.tag.writeBlocking(
    [rc.ALARM_TRIGGERED_TAG],
    [system.util.jsonEncode([rc._alarm_key(g)])])
res['missed'] = evaluate(240, temp=400.0)
res['missed_status'] = rc.alarm_guard_status_text(
    [g, dep])
# HUNT-828 equal and not equal, half unit band.
eq = alarm('Eq', 400, source='BT', cond='==',
           guard='None')
ne = alarm('Ne', 400, 'Banner', source='BT',
           cond='!=', guard='None')
set_defs([eq, ne])
clear_latches()
res['eq_hit'] = evaluate(60, temp=400.4)
clear_latches()
res['eq_miss'] = evaluate(60, temp=410.0)
# HUNT-829 negative gate order: dependent listed
# after its guard does not fire in the evaluation
# the guard triggers, any list order.
a = alarm('A', 30, 'Banner')
mid = guarded(alarm('Mid', 60, 'Banner'), a)
neg = guarded(alarm('NegDep', 90), mid, neg=True)
res['orders'] = []
for defs in ([mid, neg, a], [a, mid, neg],
             [mid, a, neg]):
    set_defs(defs)
    clear_latches()
    first = evaluate(120)
    second = evaluate(150)
    res['orders'].append([first, second])
# Banner variant shows nothing past the gate.
negb = guarded(alarm('NegDep', 90, 'Banner'), mid,
               neg=True)
set_defs([mid, negb, a])
clear_latches()
res['banner_order'] = [evaluate(120),
                       evaluate(150)]
# HUNT-836 spike band: BT alarm, plan and bg
# deviation, suggestions.
spike = alarm('Spike', 430, source='BT',
              guard='None')
set_defs([spike])
clear_latches()
res['spike'] = [evaluate(60, temp=5000.0),
                evaluate(60, temp=float('inf'))]
res['spike_latch'] = system.tag.readBlocking(
    [rc.ALARM_TRIGGERED_TAG])[0].value
stage(300, temp=5000.0)
rc.update_plan_deviation(5000.0)
rc.update_bg_deviation(5000.0, 300)
vals = rc.read_members(['PlanDeviationText',
                        'BgDeviationText'])
res['dev_spike'] = [vals['PlanDeviationText'],
                    vals['BgDeviationText']]
rc.write_members([('SuggestDryEndEnabled', True),
                  ('SuggestFcEnabled', True),
                  ('_DrySuggested', False),
                  ('_FcSuggested', False),
                  ('DryEndElapsedSec', -1),
                  ('FirstCrackStartElapsedSec', -1),
                  ('FirstCrackEndElapsedSec', -1),
                  ('SuggestionActive', False),
                  ('SuggestionText', '')])
rc.evaluate_suggestions(5000.0, 300)
vals = rc.read_members(['SuggestionActive',
                        '_DrySuggested',
                        '_FcSuggested'])
res['sugg_spike'] = [vals['SuggestionActive'],
                     vals['_DrySuggested'],
                     vals['_FcSuggested']]
# HUNT-837 stamp temps and HUNT-838 drop refusal.
rc.reset_batch()
set_temp(5000.0)
rc.charge()
res['charge_temp'] = rc.read_members(
    ['ChargeTempF'])['ChargeTempF']
now = system.date.now()
set_temp(float('nan'))
rc.write_members([
    ('StartTime', system.date.addSeconds(now, -60))])
rc.drop()
vals = rc.read_members(['State', 'DropTempF',
                        'DropElapsedSec'])
res['drop_nan'] = [vals['State'], vals['DropTempF']]
rc.reset_batch()
rc.charge()
rc.write_members([
    ('StartTime', system.date.addSeconds(now, 60))])
rc.drop()
vals = rc.read_members(['State', 'DropElapsedSec'])
res['drop_future'] = [vals['State'],
                      vals['DropElapsedSec']]
# HUNT-831 chained dead gate status.
gg = alarm('G', 30, 'Banner')
midn = guarded(alarm('Mid', 400, source='BT',
                     guard='None'), gg, neg=True)
posdep = guarded(alarm('PosDep', 90), midn)
negdep = guarded(alarm('NegDep', 90), midn,
                 neg=True)
defs = [gg, midn, posdep, negdep]
set_defs(defs)
clear_latches()
evaluate(120, temp=350.0)
res['chain_status'] = rc.alarm_guard_status_text(
    defs)
res['chain_suffix'] = rc._alarm_guard_note_suffix(
    defs)
# HUNT-835 already triggered wording.
dep5 = guarded(alarm('Dep', 90), alarm('Gone', 1),
               neg=True)
set_defs([dep5])
clear_latches()
evaluate(120)
res['already_status'] = rc.alarm_guard_status_text(
    [dep5])
RESULT = res
"""


def live_checks():
    R83.recover()
    try:
        out = probe(LIVE)
    finally:
        R83.recover()
    check('HUNT-827 live: relative BT delta fires '
          'from guard trigger reading, baseline '
          'recorded',
          'Guard-HIT' in out['rel_guard']
          and 'RelDep-HIT' not in out['rel_below']
          and 'RelDep-HIT' in out['rel_hit']
          and '300' in (out['bases'] or ''),
          out)
    check('HUNT-827 live: positive offset triggers '
          'after guard, negative relative anchors '
          'at charge, baseline missed named',
          'RelOff-HIT' not in out['off_early']
          and 'RelOff-HIT' in out['off_hit']
          and 'NegRel-HIT' in out['negrel_hit']
          and 'RelDep-HIT' not in out['missed']
          and 'will not arm this roast'
          in out['missed_status']
          and 'baseline was recorded'
          in out['missed_status'],
          (out['off_first'], out['off_bases'],
           out['off_early'], out['off_hit'],
           out['negrel_hit'], out['missed_status']))
    check('HUNT-828 live: equal within half unit, '
          'not equal outside it',
          'Eq-HIT' in out['eq_hit']
          and 'Ne-HIT' not in out['eq_hit']
          and 'Eq-HIT' not in out['eq_miss']
          and 'Ne-HIT' in out['eq_miss'],
          (out['eq_hit'], out['eq_miss']))
    check('HUNT-829 live: negative dependent after '
          'its guard never fires in the guard '
          'evaluation, banner included',
          all('NegDep-HIT' not in first
              and 'NegDep-HIT' not in second
              for first, second in out['orders'])
          and all('NegDep-HIT' not in t
                  for t in out['banner_order']),
          (out['orders'], out['banner_order']))
    check('HUNT-836 live: spike fires nothing, '
          'latches nothing, tiles dash, suggestion '
          'latch unspent',
          all('Spike-HIT' not in t
              for t in out['spike'])
          and 'Spike' not in (out['spike_latch']
                              or '')
          and out['dev_spike'] == ['--', '--']
          and out['sugg_spike'] == [False, False,
                                    False],
          (out['spike'], out['dev_spike'],
           out['sugg_spike']))
    check('HUNT-837/838 live: stamp temps band to '
          'sentinel, future-start Drop refuses and '
          'state stays Roasting',
          out['charge_temp'] == 0.0
          and out['drop_nan'] == ['Dropped', 0.0]
          and out['drop_future'] == ['Roasting', -1],
          (out['charge_temp'], out['drop_nan'],
           out['drop_future']))
    check('HUNT-831/835 live: chained dead gate '
          'dependents named, already triggered '
          'wording stands',
          '"PosDep" never arms' in out['chain_status']
          and '"NegDep"' in out['chain_status']
          and 'never arms' in out['chain_suffix']
          and 'already triggered this roast'
          in out['already_status'],
          (out['chain_status'],
           out['already_status']))


EDITOR = ALARM_FAKE + """
res = {}
rc.reset_batch()
g = alarm('Guard', 300, 'Banner', source='BT',
          guard='None')
dep = alarm('Dep', 50, source='BT', guard='None')
set_defs([g, dep])
s = mk_alarm()
rc.alarm_editor_load(s, 1)
# Stage relative pick of Guard and save.
fields = list(rc.ALARM_EDITOR_FIELDS)
vals = []
staged = system.tag.readBlocking(
    ['[default]Roastery/AlarmEditor/' + f
     for f in fields])
cur = dict((f, staged[i].value)
           for i, f in enumerate(fields))
cur['GuardAlarmIdx'] = 0
cur['GuardAlarmRel'] = True
cur['GuardAlarmNeg'] = False
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/' + f
     for f in fields],
    [cur[f] for f in fields])
rc.alarm_editor_save(s)
defs = rc.alarm_definitions()
res['saved_rel'] = defs[1].get('guardAlarmRel')
res['saved_note'] = s.view.custom.alarmNote
# Reload stages Relative ticked.
rc.alarm_editor_load(s, 1)
res['load_rel'] = system.tag.readBlocking(
    ['[default]Roastery/AlarmEditor/'
     'GuardAlarmRel'])[0].value
# HUNT-832 junk idx and keep-empty refusals.
for label, idx, neg, rel in (
        ('junk_idx', -3, True, False),
        ('junk_idx_rel', -100, False, True),
        ('keep_empty', -2, True, False),
        ('rel_no_guard', -1, False, True)):
    set_defs([g, dep])
    rc.alarm_editor_load(s, 1)
    cur = dict((f, system.tag.readBlocking(
        ['[default]Roastery/AlarmEditor/' + f]
        )[0].value) for f in fields)
    cur['GuardAlarmIdx'] = idx
    cur['GuardAlarmNeg'] = neg
    cur['GuardAlarmRel'] = rel
    cur['GuardAlarmKey'] = ''
    cur['GuardAlarmName'] = ''
    system.tag.writeBlocking(
        ['[default]Roastery/AlarmEditor/' + f
         for f in fields],
        [cur[f] for f in fields])
    rc.alarm_editor_save(s)
    saved = rc.alarm_definitions()[1]
    res[label] = [s.view.custom.alarmNote,
                  saved.get('guardAlarmKey')]
# HUNT-833 junk polarity load and unrelated save.
junk = dict(guarded(dep, g), guardAlarmNeg='yes')
set_defs([g, junk])
rc.alarm_editor_load(s, 1)
res['junk_load'] = [
    system.tag.readBlocking(
        ['[default]Roastery/AlarmEditor/'
         'GuardAlarmIdx'])[0].value,
    system.tag.readBlocking(
        ['[default]Roastery/AlarmEditor/'
         'GuardAlarmNeg'])[0].value]
rc.alarm_editor_save(s)
saved = rc.alarm_definitions()[1]
res['junk_saved'] = [saved.get('guardAlarmKey'),
                     saved.get('guardAlarmNeg')]
res['junk_status'] = rc.alarm_guard_status_text(
    rc.alarm_definitions())
# Carry: set, backup validator, per-batch store.
rel = guarded(dep, g, rel=True)
eq = alarm('Eq', 400, source='BT', cond='==',
           guard='None')
set_defs([g, rel, eq])
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    ['R102 set'])
rc.alarm_set_save(s)
res['set_note'] = s.view.custom.alarmSetNote
set_defs([g])
rc.alarm_set_load(s)
loaded = rc.alarm_definitions()
res['set_loaded'] = [
    len(loaded),
    loaded[1].get('guardAlarmRel'),
    loaded[2].get('cond')]
try:
    rc._validate_alarm_defs_text(
        system.util.jsonEncode(loaded))
    res['backup_ok'] = True
except:
    res['backup_ok'] = False
snap, note = rc.stored_alarms_of(
    {'alarms': loaded})
res['snapshot'] = [snap is not None,
                   snap[1].get('guardAlarmRel')
                   if snap else None]
# HUNT-843 set save under NFC twin name replaces.
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    [u'Caf' + unichr(233)])
rc.alarm_set_save(s)
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    [u'Cafe' + unichr(769)])
rc.alarm_set_save(s)
sets = system.util.jsonDecode(system.tag
    .readBlocking(['[default]Roastery/'
                   'AlarmSetsJson'])[0].value)
res['set_twins'] = [x['name'] for x in sets
                    if x['name'].startswith('Caf')]
# HUNT-842 stock and blend caps.
s2 = mk_alarm()
system.tag.writeBlocking(
    [rb.STOCK_EDITOR + '/Name',
     rb.STOCK_EDITOR + '/Grams'], ['Bean', 1e308])
rb.stock_editor_set(s2)
res['stock_cap'] = s2.view.custom.stockNote
system.tag.writeBlocking(
    [rb.BLEND_EDITOR + '/Name',
     rb.CALC_TAG + '/BlendTotalG'],
    ['Blend', 1e308])
rb.blend_editor_save(s2)
res['blend_cap'] = s2.view.custom.blendNote
RESULT = res
"""


def editor_checks():
    R83.recover()
    try:
        out = probe(EDITOR)
    finally:
        R83.recover()
    check('HUNT-827 editor: Relative save and load '
          'round trip',
          out['saved_rel'] is True
          and out['load_rel'] is True,
          out)
    check('HUNT-832 editor: junk idx, keep-empty '
          'and relative-no-guard refuse out loud, '
          'nothing saved unguarded or sentinel',
          all(out[k][1] is None
              and ('unreadable' in out[k][0]
                   or 'no unresolved' in out[k][0]
                   or 'needs a guard' in out[k][0])
              for k in ('junk_idx', 'junk_idx_rel',
                        'keep_empty',
                        'rel_no_guard')),
          {k: out[k] for k in out
           if 'junk' in k or 'keep' in k
           or 'rel_no' in k})
    check('HUNT-833 editor: junk polarity loads '
          'ticked, save stores sentinel with '
          'polarity, status honest',
          out['junk_load'] == [-2, True]
          and out['junk_saved'] == ['__junk__', True]
          and 'If Not Alarm guard "Guard"'
          in out['junk_status'],
          (out['junk_load'], out['junk_saved'],
           out['junk_status']))
    check('HUNT-827/828 carry: set, backup '
          'validator and per-batch store keep '
          'relative and equal',
          out['set_loaded'] == [3, True, '==']
          and out['backup_ok'] is True
          and out['snapshot'] == [True, True],
          out)
    check('HUNT-843/842 editor: NFC twin set '
          'replaces, stock and blend caps refuse',
          len(out['set_twins']) == 1
          and 'between 0 and' in out['stock_cap']
          and 'between 0 and' in out['blend_cap'],
          (out['set_twins'], out['stock_cap'],
           out['blend_cap']))


ALOG = ALARM_FAKE + """
res = {}
def profile(rows, mode='F'):
    n = len(rows)
    p = {'mode': mode,
         'alarmflag': [1] * n,
         'alarmtime': [r.get('when', 0)
                       for r in rows],
         'alarmoffset': [r.get('offset', 0)
                         for r in rows],
         'alarmsource': [r.get('source', 1)
                         for r in rows],
         'alarmcond': [r.get('cond', 1)
                       for r in rows],
         'alarmtemperature': [r.get('temp', 300.0)
                              for r in rows],
         'alarmguard': [r.get('guard', -1)
                        for r in rows],
         'alarmnegguard': [r.get('neg', -1)
                           for r in rows],
         'alarmaction': [0] * n,
         'alarmbeep': [0] * n,
         'alarmstrings': [r.get('name', 'A%d' % i)
                          for i, r in enumerate(rows)]}
    return p
# Relative import: alarmtime 10 delta, C mode
# scales without the 32 offset.
defs, note, _label = ra.profile_alarms(profile([
    {'name': 'Guard', 'temp': 150.0},
    {'name': 'Rel', 'when': 10, 'guard': 0,
     'temp': 10.0, 'offset': 60}], mode='C'))
res['rel_import'] = [
    defs[1].get('guardAlarmRel'), defs[1]['value'],
    defs[1]['offsetSec'], defs[1]['guard'],
    note]
# Export writes alarmtime 10 back, C delta.
back = ra.alarms_to_profile(defs, 'C')
res['rel_export'] = [back['alarmtime'],
                     back['alarmguard'],
                     back['alarmtemperature']]
defs2, _n, _l = ra.profile_alarms(
    dict(back, mode='C'))
res['rel_round'] = [defs2[1].get('guardAlarmRel'),
                    defs2[1]['value']]
# Equal and not equal import and export.
defs, note, _label = ra.profile_alarms(profile([
    {'name': 'Eq', 'cond': 2, 'temp': 400.0},
    {'name': 'Ne', 'cond': 3, 'temp': 400.0},
    {'name': 'Bad', 'cond': 9, 'temp': 400.0}]))
res['eq_import'] = [[d['cond'] for d in defs], note]
back = ra.alarms_to_profile(defs, 'F')
res['eq_export'] = back['alarmcond']
# HUNT-830 ring through a negative edge loads
# working, note names it, evaluator fires.
defs, note, _label = ra.profile_alarms(profile([
    {'name': 'A0', 'source': -3, 'offset': 30,
     'neg': 1},
    {'name': 'A1', 'source': -3, 'offset': 60,
     'guard': 0}]))
res['ring'] = [[d.get('guardAlarmKey')
                for d in defs],
               [d.get('guardAlarmNeg')
                for d in defs], note,
               [rc._alarm_guard_problem(d, defs)
                for d in defs]]
set_defs(defs)
clear_latches()
res['ring_eval'] = evaluate(120)
# Pure positive ring still sentinels.
defs, note, _label = ra.profile_alarms(profile([
    {'name': 'A0', 'source': -3, 'offset': 30,
     'guard': 1},
    {'name': 'A1', 'source': -3, 'offset': 60,
     'guard': 0}]))
res['ring_pos'] = [[d.get('guardAlarmKey')
                    for d in defs], note]
# Negative relative export deviation: neg guard
# stands, relative lost, documented.
g = alarm('Guard', 300, 'Banner', source='BT',
          guard='None')
negrel = guarded(alarm('NegRel', 50, source='BT',
                       guard='None'), g,
                 neg=True, rel=True)
back = ra.alarms_to_profile([g, negrel], 'F')
res['negrel_export'] = [back['alarmtime'],
                        back['alarmnegguard']]
# HUNT-840 ghost staging drop cap (the upload
# and set_background doors share the cap read,
# pinned by the static markers; the phase
# staging door is callable here).
rc.stage_bg_phases(-1, -1, 999999)
res['ghost_drop'] = rc.read_members(
    ['BgPhaseDropSec'])['BgPhaseDropSec']
rc.stage_bg_phases(-1, -1, True)
res['ghost_bool'] = rc.read_members(
    ['BgPhaseDropSec'])['BgPhaseDropSec']
res['bg_phase_drop'] = res['ghost_drop']
# HUNT-841 fanHeatTrace level band skip.
doc = {'batchNumber': 1, 'events': {},
       'series': [],
       'fanHeatTrace': [
           {'t': 60, 'fan': 0, 'heat': 5},
           {'t': 120, 'fan': 5, 'heat': 10},
           {'t': 180, 'fan': 5, 'heat': 5}]}
prof = ra.batch_to_profile(
    {'batchNumber': 1, 'document': doc})
res['trace'] = prof.get(
    'specialeventsStrings')
RESULT = res
"""


def alog_checks():
    R83.recover()
    try:
        out = probe(ALOG)
    finally:
        R83.recover()
    check('HUNT-827 alog: relative imports as '
          'delta with C scaling, exports alarmtime '
          '10, round trips',
          out['rel_import'][:4] == [True, 18.0, 60,
                                    'None']
          and out['rel_export'][0] == [0, 10]
          and out['rel_export'][1][1] == 0
          and abs(out['rel_export'][2][1] - 10.0) < 0.01
          and out['rel_round'] == [True, 18.0],
          out)
    check('HUNT-828 alog: equal and not equal '
          'convert, unknown cond skips by name, '
          'export writes 2 and 3',
          out['eq_import'][0] == ['==', '!=']
          and 'unknown condition'
          in out['eq_import'][1]
          and out['eq_export'] == [2, 3],
          out['eq_import'])
    check('HUNT-830 alog: ring through negative '
          'edge loads working and fires, positive '
          'ring still sentinels',
          all(k != '__junk__'
              for k in out['ring'][0])
          and 'ring through an If Not Alarm guard'
          in out['ring'][2]
          and out['ring'][3] == [None, None]
          and 'A0' in out['ring_eval']
          and 'A1' in out['ring_eval']
          and out['ring_pos'][0] == ['__junk__',
                                     '__junk__'],
          (out['ring'], out['ring_eval']))
    check('HUNT-827/840/841 alog: negative '
          'relative export never-arming (r104 '
          'HUNT-871), ghost drop caps, trace band',
          out['negrel_export'][1][1] == -1
          and out['negrel_export'][0][1] != 10
          and out['ghost_drop'] == -1
          and out['ghost_bool'] == -1
          and out['bg_phase_drop'] == -1
          and out['trace'] == ['50%'] * 3,
          (out['negrel_export'], out['ghost_drop'],
           out['trace']))


def ui_settings(pw, width, theme):
    tag = 'settings %d %s' % (width, theme.lower())
    R83.recover()
    P.write_tags([
        ('[default]Roastery/AppSettings/ThemeMode',
         theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(7000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        g = pg.evaluate(GEO_JS)
        btns = R81._buttons(pg)
        try:
            pg.get_by_text('Load Ghost Alarms',
                           exact=True).first \
                .scroll_into_view_if_needed(timeout=5000)
            pg.wait_for_timeout(800)
        except Exception:
            pass
        pg.screenshot(
            path=SHOTS + '/r102-settings-%d-%s.png'
            % (width, theme.lower()))
    finally:
        browser.close()
        P.write_tags([
            ('[default]Roastery/AppSettings/ThemeMode',
             'System')])
        R83.recover()
    check('HUNT-827 UI %s: Relative and If Not '
          'render, fits width, no dock overlap'
          % tag,
          'relative' in g['text'].lower()
          and 'if not' in g['text'].lower()
          and 'if alarm guard' in g['text'].lower()
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (g['sw'], g['text'][-800:]))
    offs = g['offs']
    check('HUNT-827 UI %s: button labels centered '
          'within 1px (%d buttons)'
          % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        live_checks()
        editor_checks()
        alog_checks()
        P.write_tags([(B + 'AlarmDefsJson',
                       R81.ALARM_BASELINE),
                      ('[default]Roastery/AlarmEditor/'
                       'SetName', ''),
                      ('[default]Roastery/'
                       'AlarmSetsJson', '[]')])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light')
        R95.restore_lab()
        P.write_tags([(BG_TAG, ''), (TRIG_TAG, ''),
                      (BASE_TAG, ''),
                      (GUIDE_TAG, True),
                      (NEG_TAG, False),
                      (REL_TAG, False),
                      ('[default]Roastery/'
                       'AlarmSetsJson', '[]'),
                      (B + 'ActiveSource',
                       'Simulated'),
                      (B + 'Sources/WebSocket/'
                       'BeanTempF', 0.0)])
        R95.restore_check()
        check('HUNT-827 restore: relative staging '
              'off, baselines and latch empty, '
              'baseline table',
              R81.tag(REL_TAG) is False
              and R81.tag(NEG_TAG) is False
              and R81.tag(BASE_TAG) == ''
              and R81.tag(TRIG_TAG) == ''
              and R81.tag(B + 'AlarmDefsJson')
              == R81.ALARM_BASELINE,
              (R81.tag(REL_TAG), R81.tag(BASE_TAG)))
    finally:
        R81.probe_teardown()
    print('R102 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
