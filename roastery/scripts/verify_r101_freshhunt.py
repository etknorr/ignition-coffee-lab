#!/usr/bin/env python3
"""Round 101 verification. Feature HUNT-815 live
time guide line on the roast chart (Artisan
showtimeguide): vertical reference line at the
live elapsed time while a roast is live, Settings
Display toggle default on, rides settings backup,
display only. Feature HUNT-816 negative guard
(If Not Alarm, Artisan alarmnegguard): guard
polarity guardAlarmNeg, dependent arms only while
the guard has not triggered this roast, editor
picker plus If Not checkbox, status line naming
never-arming and never-blocking guards, backup,
set and per-batch store carry, .alog import
converts negative guard rows and export writes
alarmnegguard. Fixer HUNT-817 to 826: self guard
crash, If Alarm time with no guard, Time alarm
export fire time and cond, fabricated alarms from
truncated arrays and junk guard indices, guard
cycles, alarmStoreNote honesty, name and message
round trip loss, segment and similarity coverage,
same batch ghost prefix. Static guards, pure
probes, live evaluation, editor, UI at 360 dark
and 320 light, lab restore verified."""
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
SHOTS = LAB + '/r101-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
GUIDE_TAG = '[default]Roastery/ShowTimeGuide'
NEG_TAG = '[default]Roastery/AlarmEditor/GuardAlarmNeg'
BG_TAG = '[default]Roastery/BgAlarmsJson'
TRIG_TAG = '[default]Roastery/AlarmTriggeredJson'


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
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-815 static: guide in library and '
          'builder, tag in setup, toggle in Display',
          all(n in core and n in builder for n in (
              'HUNT-815', 'SHOW_TIME_GUIDE_TAG',
              'def time_guide_items(',
              "'ShowTimeGuide'"))
          and "mem('ShowTimeGuide'" in setup)
    disp = json.load(open(VIEWS + '/SettingsDisplay'
                          '/view.json'))
    chk = find_all(disp['root'], 'DispTimeGuideCheck')
    roast = json.load(open(VIEWS + '/RoastPage'
                           '/view.json'))
    exprs = []

    def walk(o):
        if isinstance(o, dict):
            e = (o.get('config') or {}).get('expression')
            if e and 'ShowTimeGuide' in e:
                exprs.append(e)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(roast)
    check('HUNT-815 static: Display checkbox and '
          'both chart triggers carry toggle plus '
          'elapsed bucket',
          len(chk) == 1
          and chk[0]['type'] == 'ia.input.checkbox'
          and len(exprs) == 2
          and all('now(1000)' in e for e in exprs),
          exprs)
    check('HUNT-816 static: polarity in library, '
          'builder, artisan conversion, setup',
          all(n in core and n in builder for n in (
              'HUNT-816', 'guardAlarmNeg',
              'def _alarm_guard_neg(',
              'def _alarm_neg_guard_dead_reason(',
              "'GuardAlarmNeg'"))
          and 'guardAlarmNeg' in artisan
          and "mem('GuardAlarmNeg'" in setup)
    view = json.load(open(VIEWS + '/SettingsAlarms'
                          '/view.json'))
    neg = find_all(view['root'], 'AlGuardNegCheck')
    check('HUNT-816 static: If Not checkbox in '
          'alarm editor row',
          len(neg) == 1
          and neg[0]['type'] == 'ia.input.checkbox')
    batches = src(R81.BATCHES)
    check('HUNT-817 to 826 static: fixer markers in '
          'library and builder, save note and ghost '
          'delimiter in batches',
          all(n in artisan and n in builder for n in (
              'HUNT-817', 'HUNT-818', 'HUNT-819',
              'HUNT-820', 'HUNT-821', 'HUNT-823',
              'def _alarm_guard_index('))
          and all(n in core and n in builder for n in (
              'HUNT-822',
              'def _prune_stale_trigger_latch('))
          and all(n in batches and n in builder
                  for n in ('HUNT-822', 'HUNT-824',
                            'HUNT-825', 'HUNT-826'))
          and "'Batch %d - ' % _current" in batches)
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
    return s
def alarm(name, value, action='Message',
          enabled=True, offset=0):
    return {'name': name, 'enabled': enabled,
            'guard': 'Charge', 'offsetSec': offset,
            'source': 'Time', 'cond': '>=',
            'value': float(value),
            'message': name + '-HIT', 'action': action}
def guarded(d, target, neg=False):
    d = dict(d)
    d['guardAlarmKey'] = rc._alarm_guard_ref(target)
    d['guardAlarmName'] = target['name']
    if neg:
        d['guardAlarmNeg'] = True
    return d
"""

PURE = ALARM_FAKE + """
res = {}
# HUNT-815 guide items by state and toggle.
rc.reset_batch()
res['guide_idle'] = rc.time_guide_items()
now = system.date.now()
rc.write_members([('State', 'Roasting'),
                  ('StartTime',
                   system.date.addSeconds(now, -420))])
res['guide_live'] = rc.time_guide_items()
system.tag.writeBlocking([rc.SHOW_TIME_GUIDE_TAG],
                         [False])
res['guide_off'] = rc.time_guide_items()
system.tag.writeBlocking([rc.SHOW_TIME_GUIDE_TAG],
                         [True])
rc.write_members([('State', 'Complete')])
res['guide_complete'] = rc.time_guide_items()
rc.write_members([('State', 'Cooling')])
res['guide_cooling'] = [
    i['value'] for i in rc.time_guide_items()]
res['guide_refs'] = [
    i['value'] for i in rc.event_reference_lines()
    if i['line']['color'] in ('#0a5c90', '#38bdf8')]
# Backup carry and validator for the toggle.
system.tag.writeBlocking([rc.SHOW_TIME_GUIDE_TAG],
                         [False])
res['guide_backup'] = rc.backup_settings().get(
    'ShowTimeGuide')
res['guide_validate'] = rc.validate_backup_settings(
    {'ShowTimeGuide': False})
try:
    rc.validate_backup_settings(
        {'ShowTimeGuide': 'yes'})
    res['guide_validate_junk'] = 'ok'
except:
    res['guide_validate_junk'] = 'refused'
system.tag.writeBlocking([rc.SHOW_TIME_GUIDE_TAG],
                         [True])
# HUNT-816 identity and problem matrix.
alpha = alarm('Alpha', 10, 'Banner')
pos = guarded(alarm('Pos', 20), alpha)
neg = guarded(alarm('Neg', 20), alpha, neg=True)
res['identity'] = [
    rc._alarm_key(pos) == rc._alarm_key(
        dict(pos, guardAlarmNeg=False)),
    rc._alarm_key(neg) != rc._alarm_key(pos),
    rc._alarm_key(alpha) == rc._alarm_key(
        dict(alpha))]
gone = alarm('Gone', 1)
cases = {
    'missing_neg': guarded(alarm('A', 5), gone,
                           neg=True),
    'disabled_neg': guarded(
        alarm('B', 5),
        alarm('Off', 1, enabled=False), neg=True),
    'invalid_neg': guarded(
        alarm('C', 5),
        dict(alarm('Bad', 1), guard='Bogus'),
        neg=True),
    'self_neg': None,
    'junk_neg': dict(alarm('D', 5),
                     guardAlarmKey='g:sha1:x',
                     guardAlarmName='X',
                     guardAlarmNeg='yes'),
    'junk_key_neg': dict(
        alarm('E', 5),
        guardAlarmKey=rc.ALARM_GUARD_JUNK_KEY,
        guardAlarmName='ET row',
        guardAlarmNeg=True),
}
selfy = alarm('Selfy', 5)
cases['self_neg'] = guarded(selfy, selfy, neg=True)
res['problems'] = {}
res['dead'] = {}
res['status'] = {}
for name, dep in cases.items():
    defs = [dep]
    if name == 'disabled_neg':
        defs = [alarm('Off', 1, enabled=False), dep]
    if name == 'invalid_neg':
        defs = [dict(alarm('Bad', 1), guard='Bogus'),
                dep]
    res['problems'][name] = rc._alarm_guard_problem(
        dep, defs)
    res['dead'][name] = \\
        rc._alarm_neg_guard_dead_reason(dep, defs)
    res['status'][name] = rc.alarm_guard_status_text(
        defs)
# Blocked guard: target waits on a missing alarm.
blocked_tgt = guarded(alarm('Blocked', 10), gone)
dep_blocked = guarded(alarm('DepBlocked', 5),
                      blocked_tgt, neg=True)
res['blocked'] = [
    rc._alarm_guard_problem(
        dep_blocked, [blocked_tgt, dep_blocked]),
    rc._alarm_neg_guard_dead_reason(
        dep_blocked, [blocked_tgt, dep_blocked]),
    rc.alarm_guard_status_text(
        [blocked_tgt, dep_blocked])]
# Ring through a negative edge is no deadlock;
# an all-positive ring still cycles.
a_neg = alarm('ANeg', 5)
b_pos = alarm('BPos', 6)
a_neg = guarded(a_neg, b_pos, neg=True)
b_pos = guarded(b_pos, a_neg)
res['ring_neg'] = [
    rc._alarm_guard_problem(a_neg, [a_neg, b_pos]),
    rc._alarm_guard_problem(b_pos, [a_neg, b_pos]),
    rc._alarm_neg_guard_dead_reason(
        a_neg, [a_neg, b_pos])]
a_pos = guarded(alarm('APos', 5), alarm('B2', 6))
b2 = guarded(alarm('B2', 6),
             alarm('APos', 5))
# rebuild exact ring identities
base_a = alarm('APos', 5)
base_b = alarm('B2', 6)
a_pos = guarded(base_a, guarded(base_b, base_a))
b_pos2 = guarded(base_b, a_pos)
res['ring_pos'] = [
    rc._alarm_guard_problem(a_pos, [a_pos, b_pos2]),
    rc._alarm_guard_problem(b_pos2, [a_pos, b_pos2])]
# Validator shapes.
def val(defs):
    try:
        rc._validate_alarm_defs_text(
            system.util.jsonEncode(defs))
        return 'ok'
    except:
        return 'refused'
res['validator'] = [
    val([alpha, neg]),
    val([dict(neg, guardAlarmNeg='yes')]),
    val([dict(alarm('X', 1), guardAlarmNeg=True)]),
    val([dict(pos, guardAlarmNeg=False)]),
    val([dict(alarm('X', 1), guardAlarmNeg=False)])]
# Note suffix counts dead negative guards apart.
res['suffix'] = rc._alarm_guard_note_suffix(
    [cases['missing_neg']])
res['suffix_pos'] = rc._alarm_guard_note_suffix(
    [guarded(alarm('Orphan', 5), gone)])
RESULT = res
"""


def pure_checks():
    R83.recover()
    try:
        out = probe(PURE)
    finally:
        R83.recover()
    g = out['guide_live']
    check('HUNT-815 pure: guide only while live, '
          'at elapsed bucket, solid half opacity, '
          'no label; toggle off and Complete hide',
          out['guide_idle'] == []
          and len(g) == 1 and g[0]['value'] == '7:00'
          and g[0]['orientation'] == 'vertical'
          and g[0]['line']['type'] == 'solid'
          and g[0]['line']['opacity'] == 0.5
          and g[0]['label']['visible'] is False
          and out['guide_off'] == []
          and out['guide_complete'] == []
          and out['guide_cooling'] == ['7:00']
          and out['guide_refs'] == ['7:00'], out)
    check('HUNT-815 pure: toggle rides backup, '
          'bool validator refuses junk',
          out['guide_backup'] is False
          and ['ShowTimeGuide', False] in
          [list(p) for p in out['guide_validate']]
          and out['guide_validate_junk'] == 'refused',
          out['guide_validate'])
    check('HUNT-816 pure: polarity joins identity, '
          'positive and unguarded keys unchanged',
          out['identity'] == [True, True, True],
          out['identity'])
    check('HUNT-816 pure: missing, disabled, '
          'invalid negative guards arm and are '
          'named never-blocking; self and junk '
          'never arm and are named',
          out['problems']['missing_neg'] is None
          and out['dead']['missing_neg'] == 'missing'
          and 'ever blocking' in
          out['status']['missing_neg']
          and out['problems']['disabled_neg'] is None
          and out['dead']['disabled_neg']
          == 'disabled'
          and out['problems']['invalid_neg'] is None
          and out['dead']['invalid_neg'] == 'invalid'
          and out['problems']['self_neg'] == 'self'
          and 'never arms' in out['status']['self_neg']
          and 'If Not Alarm' in
          out['status']['self_neg']
          and out['problems']['junk_neg'] == 'missing'
          and 'unreadable' in out['status']['junk_neg']
          and out['problems']['junk_key_neg']
          == 'missing', out['problems'])
    check('HUNT-816 pure: blocked guard never '
          'blocks, negative ring arms, positive '
          'ring still cycles',
          out['blocked'][0] is None
          and out['blocked'][1] == 'blocked'
          and 'itself never arms' in out['blocked'][2]
          # Round 102 (HUNT-830): base matching
          # finds the ring guard, so no dead reason.
          and out['ring_neg'] == [None, None, None]
          and out['ring_pos'][0] == 'missing'
          and out['ring_pos'][1] == 'blocked', out)
    check('HUNT-816 pure: backup validator carries '
          'negative pair, refuses junk polarity '
          'and polarity without a pair',
          out['validator'] == ['ok', 'refused',
                               'refused', 'ok',
                               'refused'],
          out['validator'])
    check('HUNT-816 pure: note suffix names dead '
          'If Not guards apart from never-arming',
          'will never block' in out['suffix']
          and 'never arm' in out['suffix_pos'],
          (out['suffix'], out['suffix_pos']))


LIVE = ALARM_FAKE + """
res = {}
s = mk_alarm()
def snap(elapsed):
    now = system.date.now()
    rc.write_members([
        ('State', 'Roasting'),
        ('StartTime',
         system.date.addSeconds(now, -elapsed))])
    rc.evaluate_alarms()
    return rc.read_members(['AlarmText'])['AlarmText']
guard = alarm('Guard', 300, 'Banner')
msg_dep = guarded(alarm('MsgDep', 60), guard,
                  neg=True)
ban_dep = guarded(alarm('BanDep', 60, 'Banner'),
                  guard, neg=True)
rc.reset_batch()
rc._save_alarm_defs(s, [guard, msg_dep, ban_dep])
res['before'] = snap(120)
res['after'] = snap(360)
res['status_after'] = rc.alarm_guard_status_text()
# Guard triggers first: dependents whose own
# condition is met must not newly arm.
rc.reset_batch()
rc._save_alarm_defs(s, [guard, msg_dep, ban_dep])
res['guard_first'] = snap(360)
# Same tick, dependent listed before guard:
# Artisan sequential order, dependent fires.
rc.reset_batch()
rc._save_alarm_defs(s, [msg_dep, guard])
res['same_tick_order'] = snap(360)
# Missing and disabled guards never block.
rc.reset_batch()
orphan = guarded(alarm('Orphan', 60),
                 alarm('Gone', 1), neg=True)
off = alarm('Off', 10, 'Banner', enabled=False)
off_dep = guarded(alarm('OffDep', 60), off,
                  neg=True)
rc._save_alarm_defs(s, [orphan, off, off_dep])
res['dead_guards'] = snap(120)
# Editor: stage a negative pick, save, load back,
# table cell, refuse If Not with no guard.
rc.reset_batch()
alpha = alarm('Alpha', 10, 'Banner')
beta = alarm('Beta', 20)
rc._save_alarm_defs(s, [alpha, beta])
def stage(idx, name, value, gidx, neg):
    system.tag.writeBlocking(rc._ed_paths(),
        [idx, name, name + '-HIT', True, 'Charge',
         0, 'Time', '>=', float(value), 'Message',
         gidx, '', '', neg, False])
stage(1, 'Beta', 20, 0, True)
rc.alarm_editor_save(s)
defs = rc.alarm_definitions()
res['editor_save'] = [
    defs[1].get('guardAlarmNeg'),
    rc._alarm_guard_matches(
        defs[1].get('guardAlarmKey'),
        rc._alarm_key(defs[0])),
    s.view.custom.alarmNote]
rc.alarm_editor_load(s, 1)
res['editor_load_neg'] = system.tag.readBlocking(
    ['[default]Roastery/AlarmEditor/GuardAlarmNeg']
    )[0].value
ds = rc.alarms_table_dataset()
res['table_cell'] = ds.getValueAt(1, 'guardAlarm')
stage(1, 'Beta', 20, -1, True)
rc.alarm_editor_save(s)
res['editor_refuse'] = s.view.custom.alarmNote
# Set, snapshot and backup carry polarity whole.
stage(1, 'Beta', 20, 0, True)
rc.alarm_editor_save(s)
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    ['R101 Neg'])
rc.alarm_set_save(s)
rc._save_alarm_defs(s, [alpha])
rc.alarm_set_load(s)
res['set_load'] = [
    [d['name'] for d in rc.alarm_definitions()],
    rc.alarm_definitions()[1].get('guardAlarmNeg')]
snap_defs, snap_note = rc.batch_alarm_snapshot()
res['snapshot'] = [
    snap_defs[1].get('guardAlarmNeg'), snap_note]
res['backup_carry'] = (
    'guardAlarmNeg' in
    rc.backup_settings().get('AlarmDefsJson', ''))
RESULT = res
"""


def live_checks():
    R83.recover()
    try:
        out = probe(LIVE)
    finally:
        R83.recover()
    check('HUNT-816 live: negative dependents fire '
          'before guard, Banner drops and Message '
          'latch stands after guard triggers',
          'MsgDep-HIT' in out['before']
          and 'BanDep-HIT' in out['before']
          and 'Guard-HIT' not in out['before']
          and 'Guard-HIT' in out['after']
          and 'BanDep-HIT' not in out['after']
          and 'MsgDep-HIT' in out['after'], out)
    check('HUNT-816 live: guard first blocks new '
          'arming, status names shut gate, same '
          'tick list order is Artisan sequential',
          'MsgDep-HIT' not in out['guard_first']
          and 'BanDep-HIT' not in out['guard_first']
          and 'has since triggered' in
          out['status_after']
          and 'MsgDep-HIT' in out['same_tick_order'],
          out)
    check('HUNT-816 live: missing and disabled '
          'guards never block their dependents',
          'Orphan-HIT' in out['dead_guards']
          and 'OffDep-HIT' in out['dead_guards'],
          out['dead_guards'])
    check('HUNT-816 live: editor saves polarity, '
          'load stages it, table reads not Alpha, '
          'If Not without guard refuses',
          out['editor_save'][0] is True
          and out['editor_save'][1]
          and out['editor_load_neg'] is True
          and out['table_cell'] == 'not Alpha'
          and 'If Not needs a guard alarm' in
          out['editor_refuse'], out)
    check('HUNT-816 live: set, per-batch snapshot '
          'and backup carry polarity whole',
          out['set_load'] == [['Alpha', 'Beta'], True]
          and out['snapshot'] == [True, '']
          and out['backup_carry'], out)


ALOG = ALARM_FAKE + """
res = {}
prof = {'mode': 'F', 'alarmsetlabel': 'R101 set',
        'alarmflag': [1, 1, 1, 1, 1],
        'alarmguard': [-1, -1, 0, -1, -1],
        'alarmnegguard': [-1, 0, -1, 0, 3],
        'alarmtime': [0, 0, 10, 0, 0],
        'alarmoffset': [0, 0, 30, 0, 0],
        'alarmcond': [1, 1, 1, 1, 1],
        'alarmsource': [1, 1, -1, 0, 1],
        'alarmtemperature': [400.0, 410.0, 5.0,
                             500.0, 420.0],
        'alarmaction': [0, 0, 0, 0, 0],
        'alarmbeep': [0, 0, 0, 0, 0],
        'alarmstrings': ['Alpha BT', 'Neg row',
                         'Beta RoR', 'Both row',
                         'Neg of both']}
# Both row carries guard 0 and negguard 0.
prof['alarmguard'][3] = 0
defs, note, label = ra.profile_alarms(prof)
res['conv'] = [[d['name'],
                d.get('guardAlarmNeg'),
                d.get('guardAlarmName'),
                d.get('guardAlarmKey')]
               for d in defs]
res['conv_note'] = note
arrays = ra.alarms_to_profile(defs, 'F')
res['export'] = [arrays['alarmguard'],
                 arrays['alarmnegguard'],
                 arrays['alarmstrings']]
# Round-trip identity on the representable rows;
# the sentinel row exports as no guard.
arrays3 = ra.alarms_to_profile(defs[:3], 'F')
back, _n, _l = ra.profile_alarms(
    dict(arrays3, mode='F'))
res['roundtrip'] = (
    system.util.jsonEncode(back)
    == system.util.jsonEncode(defs[:3]))
RESULT = res
"""


def alog_checks():
    R83.recover()
    try:
        out = probe(ALOG)
    finally:
        R83.recover()
    names = [r[0] for r in out['conv']]
    check('HUNT-816 alog: negative rows convert '
          'with polarity, both-guard row skips by '
          'name, dependent of skipped row keeps '
          'sentinel negative guard',
          names == ['Alpha BT', 'Neg row', 'Beta RoR',
                    'Neg of both']
          and out['conv'][1][1] is True
          and out['conv'][1][2] == 'Alpha BT'
          and out['conv'][3][1] is True
          and out['conv'][3][3] == '__junk__'
          and 'both an If Alarm and an If Not '
          'Alarm guard' in out['conv_note'], out)
    check('HUNT-816/821 alog: export writes '
          'alarmnegguard index, unresolved exports '
          'positive self guard, round-trip identity',
          out['export'][0] == [-1, -1, 0, 3]
          and out['export'][1] == [-1, 0, -1, -1]
          and out['roundtrip'], out['export'])


FIXER = ALARM_FAKE + """
res = {}
def P(n=1, **kw):
    d = {'mode': 'F', 'alarmflag': [1] * n,
         'alarmguard': [-1] * n,
         'alarmnegguard': [-1] * n,
         'alarmtime': [0] * n,
         'alarmoffset': [0] * n,
         'alarmcond': [1] * n,
         'alarmsource': [1] * n,
         'alarmtemperature': [400.0] * n,
         'alarmaction': [0] * n,
         'alarmstrings': ['A%d' % i
                           for i in range(n)]}
    d.update(kw)
    return d
def conv(p):
    defs, note, _l = ra.profile_alarms(p)
    return defs, note
# HUNT-817 self guards, both polarities.
defs, note = conv(P(1, alarmguard=[0],
                    alarmtime=[10],
                    alarmoffset=[10]))
res['self_pos'] = [defs[0].get('guardAlarmKey'),
                   defs[0].get('guardAlarmName'),
                   defs[0].get('guardAlarmNeg'), note]
defs, note = conv(P(1, alarmnegguard=[0]))
res['self_neg'] = [defs[0].get('guardAlarmKey'),
                   defs[0].get('guardAlarmNeg'), note]
# HUNT-817 import and export doors with a carried
# raw self guard do not crash.
timex = [float(t) for t in range(0, 901, 30)]
temp2 = [400.0 - 0.2 * t for t in timex]
prof = P(1, alarmguard=[0], alarmtime=[10],
         alarmoffset=[10])
prof.update({'timex': timex, 'temp2': temp2,
             'temp1': temp2, 'beans': 'R101 Self',
             'timeindex': [0, 8, 13, 0, 0, 0, 15, 0]})
number, msg = ra.import_profile(prof, 'self.alog')
doc = rb.get_batch(number)['document']
fname, text = ra.build_alog_text(number)
back = ra.parse_alog(text)
res['self_import'] = [
    msg, [d.get('guardAlarmKey')
          for d in doc.get('alarms', [])],
    doc.get('alarmStoreNote'),
    back.get('alarmguard')]
# HUNT-818 If Alarm time with no positive guard.
defs, note = conv(P(1, alarmtime=[10]))
res['ifalarm_none'] = [defs, note]
defs, note = conv(P(2, alarmtime=[0, 10],
                    alarmnegguard=[-1, 0]))
res['ifalarm_negonly'] = [
    [d['name'] for d in defs], note]
# HUNT-819 Time export and import shapes.
timer = dict(alarm('Timer', 420), guard='Charge',
             offsetSec=60)
arr = ra.alarms_to_profile([timer], 'F')
back_defs, _n = conv(dict(arr, mode='F'))
res['time_ge'] = [arr['alarmoffset'],
                  arr['alarmcond'],
                  back_defs[0]['offsetSec'],
                  back_defs[0]['value']]
timer2 = dict(alarm('Timer2', 420.5), guard='None',
              offsetSec=60)
res['time_ceil'] = ra.alarms_to_profile(
    [timer2], 'F')['alarmoffset']
le = dict(alarm('Le', 300), guard='Charge',
          offsetSec=60, cond='<=')
arr = ra.alarms_to_profile([le], 'F')
back_defs, _n = conv(dict(arr, mode='F'))
res['time_le'] = [arr['alarmcond'],
                  arr['alarmtemperature'],
                  arr['alarmoffset'],
                  back_defs[0]['cond'],
                  back_defs[0]['value'],
                  back_defs[0]['offsetSec']]
defs, note = conv(P(1, alarmsource=[-3],
                    alarmcond=[2],
                    alarmtemperature=[0.0]))
res['time_cond2'] = [defs, note]
defs, note = conv(P(1, alarmsource=[-3],
                    alarmcond=[3],
                    alarmtemperature=[0.0]))
res['time_cond3'] = [defs, note]
defs, note = conv(P(1, alarmsource=[-3],
                    alarmtemperature=['junk'],
                    alarmoffset=[90]))
res['time_junk_temp'] = [
    [d['source'], d['offsetSec'], d['value']]
    for d in defs]
defs, note = conv(P(1, alarmsource=[-3],
                    alarmtemperature=[],
                    alarmoffset=[90]))
res['time_missing_temp'] = [
    [d['source'], d['offsetSec']] for d in defs]
# HUNT-820 truncated arrays and junk guards.
defs, note = conv({'alarmflag': [1, 1]})
res['truncated'] = [defs, note]
for key in ('alarmtime', 'alarmcond',
            'alarmsource', 'alarmaction',
            'alarmtemperature'):
    p = P(1)
    p[key] = []
    d2, n2 = conv(p)
    res['missing_' + key] = [d2, n2]
for tag, g in (('bool', True), ('neg2', -2),
               ('frac', 0.9), ('str', '0'),
               ('none', None)):
    defs, note = conv(P(2, alarmguard=[-1, g]))
    res['junk_guard_' + tag] = [
        defs[1].get('guardAlarmKey'),
        defs[1].get('guardAlarmName'), note]
defs, note = conv(P(2, alarmnegguard=[-1, True]))
res['junk_negguard'] = [
    defs[1].get('guardAlarmKey'),
    defs[1].get('guardAlarmNeg'), note]
# Documented tolerance stands for other fields.
defs, note = conv(P(1, alarmoffset=[10.9],
                    alarmtemperature=['400']))
res['tolerant_fields'] = [
    defs[0]['offsetSec'], defs[0]['value']]
# HUNT-821 cycle members sentinel, note names it,
# export self guards, reimport stays sentinel.
defs, note = conv(P(2, alarmguard=[1, 0]))
arr = ra.alarms_to_profile(defs, 'F')
back_defs, back_note = conv(dict(arr, mode='F'))
res['cycle'] = [
    [d.get('guardAlarmKey') for d in defs],
    [d.get('guardAlarmName') for d in defs],
    note, arr['alarmguard'],
    [d.get('guardAlarmKey') for d in back_defs],
    back_note]
defs, note = conv(P(3, alarmguard=[1, 0, 0]))
res['cycle_dep'] = [
    defs[2].get('guardAlarmKey') ==
    rc._alarm_guard_ref(defs[0]), note]
# HUNT-822 snapshot honesty.
rc.reset_batch()
system.tag.writeBlocking(
    [rc.path('AlarmDefsJson')], ['not json'])
res['snap_junk'] = rc.batch_alarm_snapshot()
system.tag.writeBlocking(
    [rc.path('AlarmDefsJson')], ['{"a": 1}'])
res['snap_nonlist'] = rc.batch_alarm_snapshot()
alpha = alarm('Alpha', 10, 'Banner')
system.tag.writeBlocking(
    [rc.path('AlarmDefsJson')],
    [system.util.jsonEncode([alpha, 5, 'x'])])
snap_defs, snap_note = rc.batch_alarm_snapshot()
res['snap_nondict'] = [
    [d['name'] for d in snap_defs], snap_note]
# HUNT-822 whole-table refusal keeps skip reasons.
big = P(100, alarmstrings=[
    ('Alarm%03d' % i) + 'x' * 190
    for i in range(100)])
big['alarmsource'][0] = 0
defs, note = conv(big)
res['refusal_note'] = [defs, note]
# HUNT-822 stale latch prune on load.
rc.reset_batch()
orphan = guarded(alarm('Orphan', 60),
                 alarm('Gone', 1))
system.tag.writeBlocking(
    [rc.ALARM_TRIGGERED_TAG],
    [system.util.jsonEncode(
        [rc._alarm_key(orphan)])])
ok, msg = rc.apply_stored_alarms(
    [orphan], '', 'batch 9')
res['stale_latch'] = [
    ok, msg, rc.alarm_guard_status_text([orphan]),
    system.tag.readBlocking(
        [rc.ALARM_TRIGGERED_TAG])[0].value]
system.tag.writeBlocking(
    [rc.ALARM_TRIGGERED_TAG],
    [system.util.jsonEncode(
        [rc._alarm_key(alpha)])])
ok, msg = rc.apply_stored_alarms(
    [alpha], '', 'batch 9')
res['kept_latch'] = [
    ok, msg,
    system.tag.readBlocking(
        [rc.ALARM_TRIGGERED_TAG])[0].value]
# HUNT-823 name and message round trip loss.
named = dict(alarm('Alpha', 10),
             message='Alpha-HIT')
arr = ra.alarms_to_profile([named], 'F')
back_defs, _n = conv(dict(arr, mode='F'))
res['name_message'] = [
    arr['alarmstrings'], back_defs[0]['name'],
    back_defs[0]['message']]
hashed = dict(alarm('Alpha', 10),
              message='Hi # there')
arr = ra.alarms_to_profile([hashed], 'F')
back_defs, _n = conv(dict(arr, mode='F'))
res['hash_message'] = [
    arr['alarmstrings'], back_defs[0]['name'],
    back_defs[0]['message']]
empty = dict(alarm('Alpha', 10), message='')
arr = ra.alarms_to_profile([empty], 'F')
back_defs, _n = conv(dict(arr, mode='F'))
res['empty_message'] = [
    arr['alarmstrings'], back_defs[0]['name'],
    back_defs[0]['message']]
# HUNT-824 segment coverage naming.
segdoc = {'events': {
              'charge': {'t': 0, 'tempF': 200},
              'dryEnd': {'t': 240, 'tempF': 300},
              'fcStart': {'t': 510, 'tempF': 385},
              'drop': {'t': 630, 'tempF': 415}},
          'metadata': {}, 'totalSec': 630}
pts = [(float(t), 160.0 + 0.4 * t)
       for t in range(0, 631, 5)]
rors = [(t, 20.0) for t, _v in pts]
ghost_hole = [p for p in pts
              if p[0] <= 300 or p[0] >= 540]
r = rb.segment_analysis(
    segdoc, pts, rors, 'ghost', ghost_hole, rors,
    'g')
res['seg_hole'] = r['summary']
burst_rors = ([(float(t), 20.0)
               for t in range(240, 260)]
              + [(620.0, 20.0)])
r = rb.segment_analysis(
    segdoc, pts, burst_rors, 'ghost', pts, rors,
    'g')
res['seg_ror_burst'] = r['summary']
r = rb.segment_analysis(
    segdoc, pts, rors, 'ghost', pts, rors, 'g')
res['seg_full'] = r['summary']
# HUNT-825 similarity coverage floor.
fg = [(float(t), 300.0) for t in range(240, 631, 10)]
bg = [(float(t), 300.0) for t in range(0, 631, 10)]
burst = [(float(t), 300.0) for t in range(600, 621)]
res['sim_burst'] = rb.bt_similarity(
    burst, 630, bg, 630, 240)
bg_hole = [p for p in bg
           if p[0] <= 300 or p[0] >= 540]
res['sim_hole'] = rb.bt_similarity(
    fg, 630, bg_hole, 630, 240)
res['sim_full'] = rb.bt_similarity(
    fg, 630, bg, 630, 240)
RESULT = res
"""


def fixer_checks():
    R83.recover()
    try:
        out = probe(FIXER)
    finally:
        R83.recover()
    check('HUNT-817 fixer: self guard both '
          'polarities sentinel named, import and '
          'export doors survive carried self guard',
          out['self_pos'][0] == '__junk__'
          and out['self_pos'][1] == 'A0'
          and out['self_pos'][2] is None
          and 'guards itself' in out['self_pos'][3]
          and out['self_neg'][0] == '__junk__'
          and out['self_neg'][1] is True
          and out['self_import'][1] == ['__junk__']
          and 'guards itself'
          in (out['self_import'][2] or '')
          and out['self_import'][3] == [0], out)
    check('HUNT-818 fixer: If Alarm time with no '
          'guard or negative only skips by name',
          out['ifalarm_none'][0] == []
          and 'no If Alarm guard'
          in out['ifalarm_none'][1]
          and out['ifalarm_negonly'][0] == ['A0']
          and 'no If Alarm guard'
          in out['ifalarm_negonly'][1], out)
    # Round 102 (HUNT-828): cond 2 and 3 import as
    # equal and not equal instead of skipping.
    check('HUNT-819 fixer: Time >= exports later '
          'of offset and threshold, <= round trips, '
          'cond 2 and 3 import equal/not equal, junk '
          'or missing temperature ignored for Time',
          out['time_ge'] == [[420], [1], 420, 0.0]
          and out['time_ceil'] == [421]
          and out['time_le'] == [[0], [300.0], [60],
                                 '<=', 300.0, 60]
          and len(out['time_cond2'][0]) == 1
          and out['time_cond2'][0][0]['cond'] == '=='
          and len(out['time_cond3'][0]) == 1
          and out['time_cond3'][0][0]['cond'] == '!='
          and out['time_junk_temp']
          == [['Time', 90, 0.0]]
          and out['time_missing_temp']
          == [['Time', 90]], out)
    check('HUNT-820 fixer: truncated arrays skip '
          'missing fields, junk guard indices '
          'sentinel named, other fields tolerant',
          out['truncated'][0] == []
          and '2 with missing alarm fields'
          in out['truncated'][1]
          and all(out['missing_' + k][0] == []
                  and 'missing alarm fields'
                  in out['missing_' + k][1]
                  for k in ('alarmtime', 'alarmcond',
                            'alarmsource',
                            'alarmaction',
                            'alarmtemperature'))
          and all(out['junk_guard_' + t][0]
                  == '__junk__'
                  and out['junk_guard_' + t][1]
                  == 'unreadable guard'
                  and 'unreadable guard index'
                  in out['junk_guard_' + t][2]
                  for t in ('bool', 'neg2', 'frac',
                            'str', 'none'))
          and out['junk_negguard'][0] == '__junk__'
          and out['junk_negguard'][1] is True
          and out['tolerant_fields'] == [10, 400.0],
          out)
    check('HUNT-821 fixer: cycle members sentinel '
          'named as cycle, export self guards, '
          'reimport stays sentinel, dependent keys '
          'to cycle member',
          out['cycle'][0] == ['__junk__', '__junk__']
          and out['cycle'][1] == ['A1', 'A0']
          and 'guard each other in a cycle'
          in out['cycle'][2]
          and out['cycle'][3] == [0, 1]
          and out['cycle'][4]
          == ['__junk__', '__junk__']
          and 'guard themselves' in out['cycle'][5]
          and out['cycle_dep'][0] is True,
          (out['cycle'], out['cycle_dep']))
    check('HUNT-822 fixer: snapshot junk named, '
          'non-definition entries named beside '
          'stored defs, whole refusal keeps skip '
          'reasons, stale latch pruned and named, '
          'armable latch kept',
          out['snap_junk'][0] is None
          and 'unreadable as written'
          in out['snap_junk'][1]
          and out['snap_nonlist'][0] is None
          and 'unreadable as written'
          in out['snap_nonlist'][1]
          and out['snap_nondict'][0] == ['Alpha']
          and '2 non-definition entries'
          in out['snap_nondict'][1]
          and out['refusal_note'][0] is None
          and 'not stored with this batch'
          in out['refusal_note'][1]
          and 'ET or extra device'
          in out['refusal_note'][1]
          and out['stale_latch'][0] is True
          and 'Cleared stale trigger latch'
          in out['stale_latch'][1]
          and 'never arms' in out['stale_latch'][2]
          and 'already triggered'
          not in out['stale_latch'][2]
          and out['stale_latch'][3] == '[]'
          and 'Cleared stale' not in out['kept_latch'][1]
          and out['kept_latch'][2] != '[]',
          (out['snap_junk'], out['snap_nonlist'],
           out['snap_nondict'],
           out['refusal_note'],
           out['stale_latch'], out['kept_latch']))
    check('HUNT-823 fixer: name and message loss '
          'pinned as documented, hash truncates, '
          'empty message fabricates name copy',
          out['name_message']
          == [['Alpha-HIT'], 'Alpha-HIT',
              'Alpha-HIT']
          and out['hash_message']
          == [['Hi # there'], 'Hi', 'Hi']
          and out['empty_message']
          == [['Alpha'], 'Alpha', 'Alpha'], out)
    check('HUNT-824/825 fixer: segment hole and '
          'RoR burst named, full coverage summary '
          'unchanged, similarity burst and hole '
          'refuse, dense stands',
          'BT paired gap' in out['seg_hole']
          and 'RoR n=21 over' in out['seg_ror_burst']
          and 'RoR paired gap'
          in out['seg_ror_burst']
          and 'paired gap' not in out['seg_full']
          and 'RoR n=' not in out['seg_full']
          and out['sim_burst'] is None
          and out['sim_hole'] is None
          and out['sim_full'] == 0.0,
          (out['seg_hole'], out['seg_ror_burst'],
           out['seg_full']))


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
            path=SHOTS + '/r101-settings-%d-%s.png'
            % (width, theme.lower()))
    finally:
        browser.close()
        P.write_tags([
            ('[default]Roastery/AppSettings/ThemeMode',
             'System')])
        R83.recover()
    check('HUNT-815/816 UI %s: Time guide line and '
          'If Not render, fits width, no dock '
          'overlap' % tag,
          'time guide line' in g['text'].lower()
          and 'if not' in g['text'].lower()
          and 'if alarm guard' in g['text'].lower()
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (g['sw'], g['text'][-800:]))
    offs = g['offs']
    check('HUNT-815/816 UI %s: button labels '
          'centered within 1px (%d buttons)'
          % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def ui_roast(pw):
    R83.recover()
    probe(FAKE + """
rc.reset_batch()
rc.charge()
now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -420)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -420)),
                  ('BeanTempF', 385.0)])
for t in range(0, 421, 30):
    rc.append_curve_sample(
        t, system.date.addSeconds(now, t - 420),
        200.0 + 0.45 * t, 20.0, 5, 5)
rc.build_live_curve()
rc.build_marks()
RESULT = rc.time_guide_items()
""")
    P.write_tags([
        ('[default]Roastery/AppSettings/ThemeMode',
         'Dark'),
        (GUIDE_TAG, True)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS
                      + '/r101-roast-360-dark.png')
    finally:
        browser.close()
        P.write_tags([
            ('[default]Roastery/AppSettings/ThemeMode',
             'System')])
        R83.recover()
    check('HUNT-815 UI roast 360 dark: live chart '
          'renders with guide staged, fits width',
          g['sw'] <= 361 and 'CHARGE' in g['text'],
          (g['sw'], g['text'][:500]))


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        live_checks()
        alog_checks()
        fixer_checks()
        P.write_tags([(B + 'AlarmDefsJson',
                       R81.ALARM_BASELINE),
                      ('[default]Roastery/AlarmEditor/'
                       'SetName', ''),
                      ('[default]Roastery/'
                       'AlarmSetsJson', '[]')])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_roast(pw)
            ui_settings(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light')
        R95.restore_lab()
        P.write_tags([(BG_TAG, ''), (TRIG_TAG, ''),
                      (GUIDE_TAG, True),
                      (NEG_TAG, False),
                      ('[default]Roastery/'
                       'AlarmSetsJson', '[]')])
        R95.restore_check()
        check('HUNT-815/816 restore: guide on, '
              'polarity staging off, ghost alarms '
              'and latch empty, baseline table',
              R81.tag(GUIDE_TAG) is True
              and R81.tag(NEG_TAG) is False
              and R81.tag(BG_TAG) == ''
              and R81.tag(TRIG_TAG) == ''
              and R81.tag(B + 'AlarmDefsJson')
              == R81.ALARM_BASELINE,
              (R81.tag(GUIDE_TAG), R81.tag(NEG_TAG)))
    finally:
        R81.probe_teardown()
    print('R101 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
