#!/usr/bin/env python3
"""Round 99 verification. Fixes HUNT-788 to
799 (hunter A and B defects: import TP cap,
shared stored-TP validity, compare scanned TP
and TP mark, RoR fit window and summary
honesty, huge fit guards, toggle rebuild,
roast-of-day doors, roastbatchpos junk, backup
plan strictness). Feature HUNT-787 alarm
guard-by-alarm plus relative If Alarm: a definition
may wait for another alarm to trigger this roast,
stored as the target identity key plus a name
snapshot, never a list index; trigger latch cleared
on charge and reset; dependents of a self, missing,
disabled, unreadable, cyclic or blocked guard never
arm and Settings names them; offset stays a gate.
Static guards, pure probes, live editor and
evaluation sequences, UI at 360 dark and 320 light,
lab restore verified."""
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
SHOTS = LAB + '/r99-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
TRIG_TAG = '[default]Roastery/AlarmTriggeredJson'
ED = '[default]Roastery/AlarmEditor/'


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
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-787 static: feature in library, '
          'builder and tag setup',
          all(n in core and n in builder for n in (
              'HUNT-787', 'def _alarm_guard_alarm(',
              'def _alarm_guard_problem(',
              'def alarm_guard_status_text(',
              'ALARM_TRIGGERED_TAG',
              "'guardAlarmKey'", "'guardAlarmName'"))
          and all(n in setup for n in (
              "mem('AlarmTriggeredJson'",
              "mem('GuardAlarmIdx'",
              "mem('GuardAlarmKey'",
              "mem('GuardAlarmName'")))
    view = json.load(open(VIEWS + '/SettingsAlarms'
                          '/view.json'))
    drop = find_all(view['root'], 'AlGuardAlarmDrop')
    label = find_all(view['root'], 'AlGuardAlarmLabel')
    opts = (drop[0]['props']['options'] if drop
            else [])
    cols = []
    def walk(n):
        if isinstance(n, dict):
            if n.get('field') == 'guardAlarm':
                cols.append(n)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(view)
    check('HUNT-787 static: If Alarm dropdown, '
          'status label, table column',
          drop and drop[0]['type']
          == 'ia.input.dropdown'
          and [o['value'] for o in opts[:2]] == [-1, -2]
          and opts[0]['label'] == 'No alarm guard'
          and len(opts) == 102
          and len(label) == 1
          and len(cols) == 2
          and view['custom'].get('alarmGuardLabel')
          == '',
          (len(opts), len(label), len(cols)))
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    check('HUNT-788-799 static: fixes in library '
          'and builder',
          all(('HUNT-%d' % n) in builder
              for n in range(788, 800))
          and all(n in batches for n in (
              'def _stored_tp(', 'def _scan_tp(',
              'def _doc_tp(', "('tp', 'TP')",
              'def _suffix('))
          and 'batches._scan_tp(' in artisan
          and 'def display_toggle_submit(' in core)
    toggles = []
    for view_name in ('SettingsDisplay',
                      'SettingsPlayback'):
        v = json.load(open(
            VIEWS + '/' + view_name + '/view.json'))
        for name in ('DispGhostRorCheck',
                     'DispBandsCheck', 'PbAidFanCheck',
                     'PbAidHeatCheck',
                     'PbAidDropCheck'):
            found = find_all(v['root'], name)
            if found:
                pc = found[0]['propConfig'][
                    'props.selected']
                toggles.append((
                    name,
                    pc.get('binding', {}).get(
                        'bidirectional'),
                    'display_toggle_submit' in
                    pc.get('onChange', {}).get(
                        'script', '')))
    check('HUNT-796 static: five toggles read-only '
          'binding plus submit onChange',
          len(toggles) == 5
          and all(t[1] is not True and t[2]
                  for t in toggles), toggles)
    R81.scratch_build_check()


ALARM_FAKE = FAKE + """
class C: pass
def mk_alarm():
    s = C(); s.view = C(); s.view.custom = C()
    s.view.custom.alarmsDs = None
    s.view.custom.alarmCount = 0
    s.view.custom.alarmIdx = 0
    s.view.custom.alarmNote = ''
    s.view.custom.alarmSetsLabel = ''
    s.view.custom.alarmSetNote = ''
    s.view.custom.alarmGuardLabel = ''
    return s
def alarm(name, value, action='Message',
          enabled=True, offset=0):
    return {'name': name, 'enabled': enabled,
            'guard': 'Charge', 'offsetSec': offset,
            'source': 'Time', 'cond': '>=',
            'value': float(value),
            'message': name + '-HIT', 'action': action}
def guarded(d, target):
    d = dict(d)
    d['guardAlarmKey'] = rc._alarm_key(target)
    d['guardAlarmName'] = target['name']
    return d
"""

PURE = ALARM_FAKE + """
res = {}
a = alarm('Alpha', 10, 'Banner')
b = guarded(alarm('Beta', 20), a)
c = guarded(alarm('Gamma', 30), b)
res['pair'] = rc._alarm_guard_alarm(b)
res['junk'] = [rc._alarm_guard_alarm(x) for x in (
    {}, {'guardAlarmKey': '', 'guardAlarmName': ''},
    {'guardAlarmKey': ['x'], 'guardAlarmName': 'N'},
    {'guardAlarmKey': 'k' * 201,
     'guardAlarmName': 'Long'},
    {'guardAlarmName': 'OnlyName'},
    {'guardAlarmKey': 'abc', 'guardAlarmName': [1]})]
res['key_parts'] = [
    len(system.util.jsonDecode(rc._alarm_key(a))),
    len(system.util.jsonDecode(rc._alarm_key(b)))]
renamed = dict(a); renamed['name'] = 'Alpha Two'
renamed['message'] = 'other'
edited = dict(a); edited['value'] = 11.0
res['key_stable'] = (
    rc._alarm_key(renamed) == rc._alarm_key(a))
res['key_edited'] = (
    rc._alarm_key(edited) != rc._alarm_key(a))
defs = [c, b, a]
res['ok'] = [rc._alarm_guard_problem(d, defs)
             for d in defs]
self_g = dict(alarm('Selfy', 51))
self_g['guardAlarmKey'] = rc._alarm_key(self_g)
self_g['guardAlarmName'] = 'Selfy'
missing = guarded(alarm('Orphan', 52), a)
disabled_t = alarm('Off', 54, enabled=False)
dep_disabled = guarded(alarm('DepOff', 53), disabled_t)
junk_t = alarm('Junk', 56); junk_t['source'] = 'bogus'
dep_junk = guarded(alarm('DepJunk', 55), junk_t)
x = alarm('Ex', 57); y = alarm('Why', 58)
x = guarded(x, y); y = guarded(y, x)
blocked = guarded(alarm('Blocked', 59), dep_disabled)
table = [self_g, missing, dep_disabled, disabled_t,
         dep_junk, junk_t, x, y, blocked]
res['reasons'] = [
    rc._alarm_guard_problem(d, table)
    for d in (self_g, missing, dep_disabled,
              dep_junk, x, blocked)]
res['status'] = rc.alarm_guard_status_text(table)
res['status_ok'] = rc.alarm_guard_status_text(defs)
res['suffix'] = rc._alarm_guard_note_suffix(table)
# Validator doors: valid and unresolved pairs ride,
# junk pairs refuse.
def verdict(defs_in):
    try:
        rc._validate_alarm_defs_text(
            system.util.jsonEncode(defs_in))
        return 'ok'
    except:
        return 'refused'
res['validator'] = [
    verdict([a, b]),
    verdict([missing]),
    verdict([dict(b, guardAlarmKey=['x'])]),
    verdict([dict(b, guardAlarmKey='k' * 201)]),
    verdict([dict(b, guardAlarmName=5)]),
    verdict([dict(a, guardAlarmName='Only')])]
res['sets_validator'] = verdict([b])
try:
    rc._validate_alarm_sets_text(system.util.jsonEncode(
        [{'name': 'S', 'defs': [a, b]}]))
    res['set_ok'] = True
except:
    res['set_ok'] = False
res['ghost_clean'] = [
    'guardAlarmKey' in d
    for d in rc.ghost_alarm_defs(240, 510, 630)]
RESULT = res
"""


def pure_checks():
    out = probe(PURE)
    check('HUNT-787 pure: guard pair reads, junk '
          'sentinel never reads unguarded',
          out['pair'][1] == 'Alpha'
          and out['junk'][0] == ['', '']
          and out['junk'][1] == ['', '']
          and out['junk'][2] == ['__junk__', 'N']
          and out['junk'][3] == ['k' * 201, 'Long']
          and out['junk'][4] == ['__junk__', 'OnlyName']
          and out['junk'][5] == ['abc', ''],
          out['junk'])
    check('HUNT-787 pure: unguarded key shape kept, '
          'guard joins identity, rename stable, '
          'condition edit changes target key',
          out['key_parts'] == [6, 7]
          and out['key_stable'] and out['key_edited'],
          out)
    check('HUNT-787 pure: chain ok, self missing '
          'disabled invalid attempted-cycle blocked reasons',
          out['ok'] == [None, None, None]
          # Round 102 (HUNT-830): base matching
          # names the attempted cycle a cycle.
          and out['reasons'] == [
              'self', 'missing', 'disabled',
              'invalid', 'cycle', 'blocked'],
          out['reasons'])
    check('HUNT-787 pure: status names dependents '
          'and guards, default states offset gate',
          '"Orphan" never arms' in out['status']
          and '"Alpha" is missing (deleted or edited)'
          in out['status']
          and '"DepOff" never arms' in out['status']
          and 'is disabled' in out['status']
          and 'Offset still counts from the guard '
              'event' in out['status_ok']
          and 'never arm' in out['suffix'],
          out['status'])
    check('HUNT-787 pure: validator carries valid '
          'and unresolved pairs, refuses junk pairs, '
          'sets and ghost stay clean',
          # HUNT-802: a 201 char legacy guard key
          # validates now; the cap is the aggregate
          # text cap, not 200.
          out['validator'] == ['ok', 'ok', 'refused',
                               'ok', 'refused',
                               'refused']
          and out['set_ok']
          and out['ghost_clean'] == [False] * 3,
          out['validator'])


LIVE = ALARM_FAKE + """
res = {}
s = mk_alarm()
rc.reset_batch()
# Editor: add a dependent of alarm 1, self pick
# refuses, unresolved pair survives a save.
alpha = alarm('Alpha', 10, 'Banner')
rc._save_alarm_defs(s, [alpha])
rc.alarm_editor_load(s, 0)
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/Name',
     '[default]Roastery/AlarmEditor/Message',
     '[default]Roastery/AlarmEditor/Value',
     '[default]Roastery/AlarmEditor/GuardAlarmIdx'],
    ['Beta', 'Beta-HIT', 20.0, 0])
rc.alarm_editor_add(s)
defs = rc.alarm_definitions()
res['added'] = [
    len(defs), defs[1].get('guardAlarmName'),
    defs[1].get('guardAlarmKey')
    == rc._alarm_guard_ref(defs[0]),
    s.view.custom.alarmNote]
rc.alarm_editor_load(s, 0)
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/GuardAlarmIdx'],
    [0])
rc.alarm_editor_save(s)
res['self_refusal'] = [
    s.view.custom.alarmNote,
    'guardAlarmKey' in rc.alarm_definitions()[0]]
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/Name'],
    ['Alpha Clone'])
rc.alarm_editor_add(s)
res['identical_refusal'] = [
    s.view.custom.alarmNote,
    len(rc.alarm_definitions())]
orphan = guarded(alarm('Orphan', 5), alpha)
rc._save_alarm_defs(s, [orphan])
res['orphan_label'] = s.view.custom.alarmGuardLabel
rc.alarm_editor_load(s, 0)
res['orphan_staged'] = system.tag.readBlocking(
    ['[default]Roastery/AlarmEditor/GuardAlarmIdx',
     '[default]Roastery/AlarmEditor/GuardAlarmName'])
res['orphan_staged'] = [v.value
                        for v in res['orphan_staged']]
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/Message'],
    ['Orphan edited'])
rc.alarm_editor_save(s)
kept = rc.alarm_definitions()[0]
res['orphan_kept'] = [
    kept.get('guardAlarmKey')
    == orphan['guardAlarmKey'],
    kept.get('message')]
# Set save and load plus backup carry the pair.
beta = guarded(alarm('Beta', 20), alpha)
rc._save_alarm_defs(s, [alpha, beta])
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    ['R99 Guard'])
rc.alarm_set_save(s)
rc._save_alarm_defs(s, [alpha])
rc.alarm_set_load(s)
loaded = rc.alarm_definitions()
res['set_carry'] = [
    len(loaded),
    loaded[1].get('guardAlarmName'),
    loaded[1].get('guardAlarmKey')
    == rc._alarm_key(loaded[0])]
settings = rc.backup_settings()
res['backup_carry'] = (
    'guardAlarmKey' in settings.get('AlarmDefsJson', '')
    and 'guardAlarmKey'
    in settings.get('AlarmSetsJson', ''))
pairs = dict(rc.validate_backup_settings(
    {'AlarmDefsJson': settings.get('AlarmDefsJson'),
     'AlarmSetsJson': settings.get('AlarmSetsJson')}))
res['restore_pairs'] = sorted(pairs.keys())
# Ghost regeneration orphans a dependent out loud.
ghost_old = {'name': 'Ghost Dry End', 'enabled': True,
             'guard': 'Charge', 'offsetSec': 0,
             'source': 'Time', 'cond': '>=',
             'value': 111.0, 'message': 'old ghost',
             'action': 'Message'}
dep = guarded(alarm('DepGhost', 5), ghost_old)
rc._save_alarm_defs(s, [ghost_old, dep])
rc.write_members([('BgPhaseDrySec', 240),
                  ('BgPhaseFcSec', 510),
                  ('BgPhaseDropSec', 630)])
rc.alarms_from_ghost(s)
res['ghost_orphan'] = [
    s.view.custom.alarmSetNote,
    s.view.custom.alarmGuardLabel]
RESULT = res
"""


def live_editor_checks():
    R83.recover()
    try:
        out = probe(LIVE)
    finally:
        R83.recover()
    check('HUNT-787 live editor: Add stores target '
          'key and name snapshot, never the index',
          out['added'][0] == 2
          and out['added'][1] == 'Alpha'
          and out['added'][2] is True,
          out['added'])
    check('HUNT-787 live editor: self pick refuses, '
          'table unchanged',
          'cannot wait on itself'
          in out['self_refusal'][0]
          and out['self_refusal'][1] is False
          and 'identical alarm'
          in out['identical_refusal'][0]
          and out['identical_refusal'][1] == 2,
          out['self_refusal'])
    check('HUNT-787 live editor: unresolved guard '
          'stages keep, status names it, save keeps '
          'the pair',
          out['orphan_staged'] == [-2, 'Alpha']
          and '"Orphan" never arms'
          in out['orphan_label']
          and out['orphan_kept'] == [True,
                                     'Orphan edited'],
          out)
    check('HUNT-787 live: alarm set and backup '
          'carry the guard pair and restore validates',
          out['set_carry'] == [2, 'Alpha', True]
          and out['backup_carry'] is True
          and out['restore_pairs'] == [
              'AlarmDefsJson', 'AlarmSetsJson'],
          out)
    check('HUNT-787 live: ghost regeneration '
          'orphans a dependent out loud by name',
          'never arm' in out['ghost_orphan'][0]
          and '"DepGhost" never arms'
          in out['ghost_orphan'][1],
          out['ghost_orphan'])


EVAL = ALARM_FAKE + """
res = {}
s = mk_alarm()
rc.reset_batch()
alpha = alarm('Alpha', 10, 'Banner')
beta = guarded(alarm('Beta', 20), alpha)
gamma = guarded(alarm('Gamma', 30), beta)
gated = guarded(alarm('Gated', 0, offset=9999), alpha)
off = alarm('Off', 1, enabled=False)
dep_off = guarded(alarm('DepOff', 2), off)
orphan = guarded(alarm('Orphan', 0), alpha)
orphan['guardAlarmKey'] = 'no-such-key'
# Chain listed in reverse order on purpose.
defs = [gamma, beta, alpha, gated, dep_off, off,
        orphan]
rc._save_alarm_defs(s, defs)
res['label'] = s.view.custom.alarmGuardLabel
def snap(elapsed):
    now = system.date.now()
    rc.write_members([
        ('State', 'Roasting'),
        ('StartTime',
         system.date.addSeconds(now, -elapsed))])
    rc.evaluate_alarms()
    vals = rc.read_members(
        ['AlarmText', 'AlarmActive',
         'AlarmMessageSeq', '_AlarmFiredJson'])
    trig = system.tag.readBlocking(
        [rc.ALARM_TRIGGERED_TAG])[0].value
    return [vals['AlarmText'], vals['AlarmActive'],
            len(system.util.jsonDecode(trig or '[]')),
            vals['_AlarmFiredJson']]
res['at5'] = snap(5)
res['at25'] = snap(25)
res['at35'] = snap(35)
# Banner guard condition drops on rewind; latched
# dependents stand, trigger latch keeps all three.
res['rewind'] = snap(5)
rc._reset_live_analytics()
res['cleared'] = [
    system.tag.readBlocking(
        [rc.ALARM_TRIGGERED_TAG])[0].value,
    rc.read_members(['_AlarmFiredJson'])
    ['_AlarmFiredJson']]
RESULT = res
"""


def live_eval_checks():
    R83.recover()
    try:
        out = probe(EVAL)
    finally:
        R83.recover()
    check('HUNT-787 live eval: nothing arms before '
          'the guard triggers',
          out['at5'][0] == '' and out['at5'][2] == 0,
          out['at5'])
    check('HUNT-787 live eval: Banner guard trigger '
          'arms dependent, chain waits its turn, '
          'offset gate and bad guards hold',
          'Alpha-HIT' in out['at25'][0]
          and 'Beta-HIT' in out['at25'][0]
          and 'Gamma-HIT' not in out['at25'][0]
          and 'Gated-HIT' not in out['at25'][0]
          and 'DepOff-HIT' not in out['at25'][0]
          and 'Orphan-HIT' not in out['at25'][0]
          and out['at25'][2] == 2,
          out['at25'])
    check('HUNT-787 live eval: chain completes in '
          'table-reverse order, latch holds three',
          'Gamma-HIT' in out['at35'][0]
          and out['at35'][2] == 3
          and 'Beta-HIT' in out['rewind'][0]
          and 'Gamma-HIT' in out['rewind'][0]
          and out['rewind'][2] == 3,
          out)
    check('HUNT-787 live eval: status names disabled '
          'and missing guards, reset clears latches',
          '"DepOff" never arms' in out['label']
          and 'is disabled' in out['label']
          and '"Orphan" never arms' in out['label']
          and out['cleared'] == ['', ''],
          out['label'])


FIXER = FAKE + """
import copy
import roastery.artisan as ra
res = {}
def segdoc(fc=510, dry=240, drop=630):
    ev = {'charge': {'t': 0, 'tempF': 200},
          'dryEnd': {'t': dry, 'tempF': 300},
          'drop': {'t': drop, 'tempF': 415}}
    if fc is not None:
        ev['fcStart'] = {'t': fc, 'tempF': 385}
    return {'events': ev, 'metadata': {},
            'totalSec': drop}
pts = [(float(t), 160.0 + 0.4 * t)
       for t in range(0, 631, 5)]
rors = [(float(t), 30.0 - 0.02 * t)
        for t in range(0, 631, 5)]
# HUNT-793: fit window earlier than analysis start.
r = rb.segment_analysis(segdoc(fc=600), pts, rors,
                        'ror', start_choice='fc120',
                        fit_start_choice='dry')
res['fit_window'] = [r['summary'], len(r['fitRor'])]
# HUNT-794: scored span and unavailable anchor.
res['scored_late_fit'] = rb.segment_analysis(
    segdoc(), pts, rors, 'ror', start_choice='dry',
    fit_start_choice='fc120')['summary']
sparse = [(float(t), 30.0 - 0.02 * t)
          for t in range(420, 631, 5)]
res['scored_sparse'] = rb.segment_analysis(
    segdoc(), pts, sparse, 'ror')['summary']
res['fc120_missing'] = rb.segment_analysis(
    segdoc(fc=None), pts, rors, 'ror',
    start_choice='fc120',
    fit_start_choice='fc120')['summary']
# HUNT-795: huge inputs refuse, never nan or raise.
huge = [(float(t), 1e308) for t in range(0, 631, 5)]
res['huge_const'] = rb.segment_analysis(
    segdoc(), pts, huge, 'ror')['summary']
alt = [(float(t), 1e200 if (t // 5) % 2 else -1e200)
       for t in range(0, 631, 5)]
res['huge_alt_ror'] = rb.segment_analysis(
    segdoc(), pts, alt, 'ror')['summary']
alt_pts = [(float(t), 1e200 if (t // 5) % 2
            else -1e200) for t in range(0, 631, 5)]
res['huge_alt_bt'] = [
    rb.segment_analysis(segdoc(), alt_pts, rors,
                        m)['summary']
    for m in ('x1', 'x4')]
neg = [(float(t), -5.0 - 0.01 * t)
       for t in range(0, 631, 5)]
rn = rb.segment_analysis(segdoc(), pts, neg, 'ror')
res['neg_fit'] = [rn['summary'],
                  [v for _t, v in rn['fitRor'][:3]]]
# HUNT-789/791: compare TP door.
def cev(tp):
    d = segdoc()
    d['turningPoint'] = tp
    return rb._compare_events(d)['tp']
res['tp_door'] = [
    cev({'t': 0.4, 'tempF': 160}),
    cev({'t': 550, 'tempF': 200}),
    cev({'t': 300, 'tempF': 200}),
    cev({'t': 90, 'tempF': 'junk'}),
    cev({'t': 90, 'tempF': 160}),
    cev(None)]
# HUNT-789: phase and AUC rescan a refused TP.
curve = [(0.0, 200.0), (90.0, 160.0),
         (240.0, 300.0), (510.0, 385.0),
         (630.0, 415.0)]
for label, tp in (('tp600', {'t': 600, 'tempF': 100}),
                  ('tp620', {'t': 620, 'tempF': 100}),
                  ('tp90', {'t': 90, 'tempF': 160})):
    d = segdoc()
    d['turningPoint'] = tp
    _rows, tp_text, extra = rb._phase_analysis(d, curve)
    res[label] = [tp_text, extra['totalRor']]
    d['aucDetail'] = {'begin': 'TP', 'baseF': 212.0,
                      'fromEvent': False}
    res[label + '_auc'] = rb._doc_auc(curve, d, 630)
# HUNT-788: import TP cap at Drop.
timex = [float(t) for t in range(0, 901, 30)]
temp2 = []
for t in timex:
    if t <= 120:
        temp2.append(400.0 - 240.0 * t / 120.0)
    elif t <= 450:
        temp2.append(160.0 + 255.0 * (t - 120) / 330.0)
    else:
        temp2.append(415.0 - 382.0 * (t - 450) / 450.0)
def imp(ti):
    doc, _p, _par = ra.profile_to_batch(
        {'timex': timex, 'temp2': temp2,
         'temp1': temp2, 'mode': 'F',
         'timeindex': ti}, 8891)
    return [doc['turningPoint'], doc['auc']]
res['imp_normal'] = imp([0, 8, 13, 0, 0, 0, 15, 0])
res['imp_no_fc'] = imp([0, 8, 0, 0, 0, 0, 15, 0])
res['imp_fc_after_drop'] = imp(
    [0, 8, 25, 0, 0, 0, 15, 0])
# HUNT-797: roast of day doors.
res['rod'] = [
    rb.roast_of_day_pos(
        3, [(1, 0), (2, float('nan')), (3, 100000)]),
    rb.roast_of_day_pos(
        3, [(1, 0), (2, float('inf')), (3, 100000)]),
    rb.roast_of_day_pos(
        2, [(1, '2026-12-20T10:00:00-07:00'),
            (2, '2026-12-20T12:00:00-06:00')]),
    rb.roast_of_day_pos(
        2, [(1, '2026-12-20T10:00:00Z'),
            (2, '2026-12-20T11:00:00+00:00')]),
    rb.roast_of_day_pos(
        2, [(1, '2026-12-20T10:00:00junk'),
            (2, '2026-12-20T11:00:00')])]
# HUNT-798: stored roastbatchpos junk derives.
def pos_of(v):
    d = segdoc()
    d['artisan'] = {'identity': {'roastbatchpos': v}}
    prof = ra.batch_to_profile(
        {'document': d, 'beanName': 'R99',
         'batchNumber': 1042})
    return prof['roastbatchpos']
res['pos_junk'] = [pos_of(v)
                   for v in (0, -3, 2.9, True, 'two')]
res['pos_sane'] = pos_of(3)
# HUNT-799: backup plan strictness.
def bundle():
    return {'roasteryBackup': 1, 'batches': [{
        'batchNumber': 8891, 'beanName': 'R99',
        'roastStart': '2026-12-01T10:00:00.000-07:00',
        'roastEnd': '2026-12-01T10:12:00.000-07:00',
        'dropTempF': 410.0,
        'document': {'batchNumber': 8891,
                     'beanName': 'R99'},
        'series': [{'t': 0, 'bt': 200.0, 'ror': 0.0,
                    'fan': 5, 'heat': 5},
                   {'t': 60, 'bt': 300.0, 'ror': None,
                    'fan': None, 'heat': None}]}],
        'beanStock': [{'beanName': 'R99',
                       'stockG': 100.0}],
        'blendRecipes': [{'recipe': 'R99',
                          'total': 200.0,
                          'name1': 'A', 'pct1': 50.0,
                          'name2': 'B', 'pct2': 50.0,
                          'name3': '', 'pct3': 0.0}],
        'roastSchedule': [{'beanName': 'R99',
                           'targetG': 200.0,
                           'note': ''}]}
def verdict(mut):
    b = bundle()
    mut(b)
    try:
        rb._plan_backup(b)
        return 'ok'
    except Exception:
        return 'refused'
res['plan_legit'] = verdict(lambda b: None)
res['plan_junk'] = [
    verdict(lambda b: b['batches'][0]['series'][0]
            .update(t=True)),
    verdict(lambda b: b['batches'][0]['series'][0]
            .update(t=10.9)),
    verdict(lambda b: b['batches'][0]['series'][0]
            .update(bt='212.5')),
    verdict(lambda b: b['batches'][0]['series'][0]
            .update(ror=True)),
    verdict(lambda b: b['batches'][0]['series'][0]
            .update(fan='5')),
    verdict(lambda b: b['batches'][0]['series'][0]
            .update(heat=5.9)),
    verdict(lambda b: b['batches'][0]
            .update(dropTempF=True)),
    verdict(lambda b: b['beanStock'][0]
            .update(stockG=True)),
    verdict(lambda b: b['beanStock'][0]
            .update(stockG='100')),
    verdict(lambda b: b['blendRecipes'][0]
            .update(total='200')),
    verdict(lambda b: b['blendRecipes'][0]
            .update(pct1=True)),
    verdict(lambda b: b['roastSchedule'][0]
            .update(targetG='200'))]
res['loss_bool'] = rb.loss_yield_density(
    {'ChargeWeightG': True, 'WeightOutG': 0.85})
# HUNT-792: TP mark labels.
info = {'slot_events': {
            'A': {'charge': 0, 'tp': 90, 'dryEnd': 240,
                  'fcStart': 510, 'drop': 630},
            'B': {'charge': 0, 'tp': 120,
                  'dryEnd': 250, 'fcStart': 520,
                  'drop': 640}},
        'shifts': {'A': 0, 'B': 30},
        'offset_sec': 0, 'max_sec': 660,
        'ref_sec': 90, 'ref_label': 'TP'}
marks = rb.compare_event_marks(info, ['A', 'B'])
res['mark_labels'] = sorted(
    m['label']['text'] for slot in ('A', 'B')
    for m in marks[slot])
RESULT = res
"""


def fixer_pure_checks():
    out = probe(FIXER)
    check('HUNT-793 pure: RoR fit reads full fit '
          'window before analysis start',
          out['fit_window'][0].startswith('RoR x2 ')
          and 'needs' not in out['fit_window'][0]
          and out['fit_window'][1] == 31
          and 'n=31' in out['fit_window'][0],
          out['fit_window'])
    check('HUNT-794 pure: RoR summary scored span '
          'and fc120 unavailable parity',
          'n=49' in out['scored_late_fit']
          and ', scored 06:30-10:30'
          in out['scored_late_fit']
          and ', scored 07:00-10:30'
          in out['scored_sparse']
          and '(fc120 unavailable)'
          in out['fc120_missing'], out)
    check('HUNT-795 pure: huge fit inputs refuse '
          'without nan or raise, negative fit '
          'scores true values',
          all('did not converge' in out[k]
              and 'nan' not in out[k]
              for k in ('huge_const', 'huge_alt_ror'))
          and all(('did not converge' in s
                       or 'needs at least 20 samples' in s)
                      and 'nan' not in s
                      for s in out['huge_alt_bt'])  # HUNT-853 band gates huge BT
          and all(v < 0 for v in out['neg_fit'][1]),
          out)
    check('HUNT-789/791 pure: compare TP door '
          'sub-second, past FC, junk temp absent; '
          'legacy past Dry stands',
          out['tp_door'] == [None, None, 300.0,
                             None, 90.0, None],
          out['tp_door'])
    check('HUNT-789 pure: phase rescans refused '
          'TP, total RoR sane, AUC matches clean',
          out['tp600'][0] == '160 F at 01:30'
          and abs(out['tp600'][1] - 28.3) < 0.1
          and abs(out['tp620'][1] - 28.3) < 0.1
          and out['tp600_auc'] == out['tp90_auc']
          and out['tp90_auc'] > 0, out)
    check('HUNT-788 pure: import TP capped at '
          'Drop with no FC or FC after Drop',
          all(out[k][0] == {'t': 120.0,
                            'tempF': 160.0}
              and out[k][1] > 0
              for k in ('imp_normal', 'imp_no_fc',
                        'imp_fc_after_drop')), out)
    check('HUNT-797 pure: NaN/inf epochs absent, '
          'offset ISO strings parse, junk absent',
          out['rod'] == [1, 1, 2, 2, 1],
          out['rod'])
    check('HUNT-798 pure: junk roastbatchpos '
          'derives one position, sane stored wins',
          len(set(out['pos_junk'])) == 1
          and out['pos_junk'][0] >= 1
          and out['pos_sane'] == 3, out)
    check('HUNT-799 pure: legit backup plans, '
          'bool/string/fractional junk refuses, '
          'bool charge weight no loss',
          out['plan_legit'] == 'ok'
          and out['plan_junk'] == ['refused'] * 12
          and out['loss_bool'] == {}, out)
    check('HUNT-792 pure: TP marks draw, '
          'coincident aligned TP dedupes',
          'A/B TP' in out['mark_labels'],
          out['mark_labels'])


def fixer_live_checks():
    R83.recover()
    # HUNT-790/792: scanned TP aligns and marks.
    for number, tp_t in ((8891, 90), (8892, 120)):
        doc = R83.meta_doc(
            number, 'R99 TP', {},
            events={'charge': {'t': 0, 'tempF': 200},
                    'dryEnd': {'t': 240,
                               'tempF': 300},
                    'fcStart': {'t': 510,
                                'tempF': 385},
                    'drop': {'t': 630,
                             'tempF': 415}},
            extra={'totalSec': 630,
                   'turningPoint': None})
        R83.insert_doc(number, 'R99 TP', doc)
        for t in range(0, 631, 10):
            if t <= tp_t:
                bt = 200.0 - 40.0 * t / tp_t
            else:
                bt = 160.0 + 255.0 * (t - tp_t) / (
                    630 - tp_t)
            P.psql(
                "INSERT INTO batch_series "
                "(batch_number,t_offset_sec,"
                "bean_temp_f) VALUES (%d,%d,%.2f)"
                % (number, t, bt))
    try:
        out = probe(FAKE + """
rows, caption, _ref, info = rb.compare_dataset(
    [('A', 8891), ('B', 8892)], 'tp')
marks = rb.compare_event_marks(info, ['A', 'B'])
res = {'caption': caption,
       'tp': [info['slot_events']['A']['tp'],
              info['slot_events']['B']['tp']],
       'shifts': info['shifts'],
       'fallbacks': info['fallbacks'],
       'labels': sorted(
           m['label']['text'] for slot in ('A', 'B')
           for m in marks[slot])}
RESULT = res
""")
        check('HUNT-790 live: compare aligns on '
              'scanned TP, no false fallback caption',
              out['tp'] == [90.0, 120.0]
              and out['shifts'] == {'A': 0, 'B': 30}
              and out['fallbacks'] == []
              and 'has no TP' not in out['caption'],
              out)
        check('HUNT-792 live: scanned TP marks '
              'draw as one aligned A/B TP',
              'A/B TP' in out['labels'], out)
        # HUNT-795 live: negative fitRor writes null.
        out2 = probe(FAKE + """
rb.stage_detail(8891)
ds = system.tag.readBlocking(
    ['[default]Roastery/DetailDS'])[0].value
rb._write_detail_fit(
    [(0, 200.0), (30, float('nan'))],
    [(0, -7.4), (30, 12.0), (60, -1.0)])
ds = system.tag.readBlocking(
    ['[default]Roastery/DetailDS'])[0].value
res = {}
for col in ('fit', 'fitRor'):
    res[col] = [ds.getValueAt(r, col)
                for r in range(min(3, ds.rowCount))]
RESULT = res
""")
        check('HUNT-795 live: negative fitRor null '
              'not flat zero, nan fit null',
              out2['fitRor'][0] is None
              and out2['fitRor'][1] == 12.0
              and out2['fit'][1] is None, out2)
        # HUNT-796 live: submit writes and rebuilds
        # with no manual build_live_curve call.
        out3 = probe(FAKE + """
def col_count(col):
    ds = system.tag.readBlocking(
        ['[default]Roastery/LiveCurveDS'])[0].value
    return len([1 for r in range(ds.rowCount)
                if ds.getValueAt(r, col)
                is not None])
res = {}
# Stage a ghost so the ghost RoR ink draws at
# Idle; setup builds overlays once, after that
# only the toggle submit may rebuild.
ghost = [[t, 160.0 + 0.4 * t]
         for t in range(0, 631, 30)]
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON, rc.BACKGROUND_DROP_TAG,
     '[default]Roastery/BackgroundLabel'],
    [system.util.jsonEncode(ghost), 630, 'R99 ghost'])
rc.build_overlays()
res['bg_on'] = col_count('bgRor')
res['echo'] = rc.display_toggle_submit(
    None, '[default]Roastery/ShowPhaseBands',
    False, None, 'curve')
res['tag_after_echo'] = system.tag.readBlocking(
    ['[default]Roastery/ShowPhaseBands'])[0].value
res['off'] = rc.display_toggle_submit(
    None, '[default]Roastery/ShowPhaseBands',
    False, True, 'curve')
res['bands_tag_off'] = system.tag.readBlocking(
    ['[default]Roastery/ShowPhaseBands'])[0].value
res['on'] = rc.display_toggle_submit(
    None, '[default]Roastery/ShowPhaseBands',
    True, False, 'curve')
res['ghost_off'] = rc.display_toggle_submit(
    None, '[default]Roastery/ShowGhostRor',
    False, True, 'curve')
res['bg_off'] = col_count('bgRor')
res['ghost_tag'] = system.tag.readBlocking(
    ['[default]Roastery/ShowGhostRor'])[0].value
rc.display_toggle_submit(
    None, '[default]Roastery/ShowGhostRor',
    True, False, 'curve')
res['bg_back'] = col_count('bgRor')
rc.clear_background()
res['aid'] = rc.display_toggle_submit(
    None, '[default]Roastery/PlaybackAidFan',
    False, True, 'aid')
res['aid_tag'] = system.tag.readBlocking(
    ['[default]Roastery/PlaybackAidFan'])[0].value
rc.display_toggle_submit(
    None, '[default]Roastery/PlaybackAidFan',
    True, False, 'aid')
RESULT = res
""")
        check('HUNT-796 live: toggle submit writes '
              'and rebuilds ghost RoR at Idle, echo '
              'writes nothing, aid writes',
              out3['echo'] is False
              and out3['tag_after_echo'] is True
              and out3['bands_tag_off'] is False
              and out3['bg_on'] > 0
              and out3['bg_off'] == 0
              and out3['bg_back'] > 0
              and out3['ghost_tag'] is False
              and out3['aid_tag'] is False, out3)
    finally:
        P.write_tags([
            ('[default]Roastery/ShowGhostRor', True),
            ('[default]Roastery/ShowPhaseBands',
             True),
            ('[default]Roastery/PlaybackAidFan',
             True),
            ('[default]Roastery/PlaybackAidHeat',
             True),
            ('[default]Roastery/PlaybackAidDrop',
             True)])
        R83.recover()


def ui_settings(pw, width, theme):
    tag = 'settings %d %s' % (width, theme.lower())
    R83.recover()
    # A dependent of a missing guard, so the status
    # line must name it on the real page.
    defs = [
        {'name': 'Alpha', 'enabled': True,
         'guard': 'Charge', 'offsetSec': 0,
         'source': 'Time', 'cond': '>=', 'value': 10,
         'message': 'Alpha-HIT', 'action': 'Banner'},
        {'name': 'Orphan', 'enabled': True,
         'guard': 'Charge', 'offsetSec': 0,
         'source': 'Time', 'cond': '>=', 'value': 5,
         'message': 'Orphan-HIT', 'action': 'Message',
         'guardAlarmKey': 'no-such-key',
         'guardAlarmName': 'Gone Alarm'}]
    P.write_tags([
        ('[default]Roastery/AppSettings/ThemeMode',
         theme),
        (B + 'AlarmDefsJson', json.dumps(defs))])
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
        # Scroll the alarms editor into view so the
        # shot shows the If Alarm row, not the top
        # of Settings.
        try:
            pg.get_by_text('If Alarm guard', exact=True).first \
                .scroll_into_view_if_needed(timeout=5000)
            pg.wait_for_timeout(800)
        except Exception:
            pass
        pg.screenshot(
            path=SHOTS + '/r99-settings-%d-%s.png'
            % (width, theme.lower()))
    finally:
        browser.close()
        P.write_tags([
            ('[default]Roastery/AppSettings/ThemeMode',
             'System'),
            (B + 'AlarmDefsJson', R81.ALARM_BASELINE)])
        R83.recover()
    check('HUNT-787 UI %s: If Alarm picker and '
          'never-arms line render by name, fits width'
          % tag,
          'If Alarm guard' in g['text']
          and 'No alarm guard' in g['text']
          and '"Orphan" never arms' in g['text']
          and 'Gone Alarm' in g['text']
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (g['sw'], g['text'][-1200:]))
    offs = g['offs']
    check('HUNT-787 UI %s: button labels centered '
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
        fixer_pure_checks()
        live_editor_checks()
        live_eval_checks()
        fixer_live_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light')
        R95.restore_lab()
        R95.restore_check()
        P.write_tags([(TRIG_TAG, '')])
        check('HUNT-787 restore: trigger latch empty, '
              'editor guard staging none',
              R81.tag(TRIG_TAG) == ''
              and R81.tag(ED + 'GuardAlarmIdx') == -1,
              (R81.tag(TRIG_TAG),
               R81.tag(ED + 'GuardAlarmIdx')))
        toggles = R81.read_tags([
            '[default]Roastery/' + t for t in (
                'ShowGhostRor', 'ShowPhaseBands',
                'PlaybackAidFan', 'PlaybackAidHeat',
                'PlaybackAidDrop',
                'PlaybackTriggerMode')])
        check('HUNT-796 restore: round 98 toggles '
              'on, trigger mode Time',
              toggles == [True] * 5 + ['Time'],
              toggles)
    finally:
        R81.probe_teardown()
    print('R99 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
