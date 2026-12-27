#!/usr/bin/env python3
"""Round 100 verification. Feature HUNT-800
per-batch alarm store with load-from-ghost table:
the standing alarm table snapshots into the batch
document at save, Settings Load Ghost Alarms loads
the staged ghost batch stored table whole,
BatchDetail Load Alarms loads the viewed batch
stored table, Artisan .alog alarm arrays convert
into the store on import and back out on export,
backup plan validates stored tables whole, and a
refused snapshot or skipped profile row is named
in alarmStoreNote, never silent. Feature HUNT-801
ghost RoR deviation extremes plus mean absolute
RoR delta in the segment summary. Fixer HUNT-802
to 814: digest guard identity at any chain depth
with legacy full keys resolving, memoized guard
problems, 1-based table numbering, readable event
guard, disabled and triggered dependents named
truthfully, snapshot refresh and identical-copy
survival, showing Banner latch, editor note and
staging gaps, RoR fit scoring the analysis
interval, segment TP through the shared door,
.alog exact-C mode and bool readers, strict
backup marker and choice shapes. Static guards,
pure probes, live save, re-save carry, load,
ghost, backup and .alog paths, UI at 360 dark and
320 light, lab restore verified."""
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
SHOTS = LAB + '/r100-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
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
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-800 static: store doors in library '
          'and builder, tag in setup',
          all(n in core and n in builder for n in (
              'HUNT-800', 'BG_ALARMS_TAG',
              'def batch_alarm_snapshot(',
              'def stored_alarms_of(',
              'def stage_bg_alarms(',
              'def apply_stored_alarms(',
              'def alarms_load_from_ghost('))
          and all(n in batches and n in builder
                  for n in (
                      'def load_batch_alarms(',
                      "doc['alarms'] = _defs",
                      'malformed stored alarms'))
          and all(n in artisan and n in builder
                  for n in (
                      'def profile_alarms(',
                      'def alarms_to_profile('))
          and "mem('BgAlarmsJson'" in setup)
    check('HUNT-801 static: ghost RoR delta spread '
          'in library and builder',
          'HUNT-801' in batches
          and 'HUNT-801' in builder
          and 'rorDeltaMeanAbs' in batches)
    view = json.load(open(VIEWS + '/SettingsAlarms'
                          '/view.json'))
    btn = find_all(view['root'], 'AlGhostLoadButton')
    detail = json.load(open(VIEWS + '/BatchDetail'
                            '/view.json'))
    dbtn = find_all(detail['root'], 'LoadAlarmsButton')
    check('HUNT-800 static: native load buttons in '
          'Settings ghost row and BatchDetail',
          len(btn) == 1
          and btn[0]['type'] == 'ia.input.button'
          and btn[0]['props']['text']
          == 'Load Ghost Alarms'
          and len(dbtn) == 1
          and dbtn[0]['type'] == 'ia.input.button'
          and dbtn[0]['props']['text'] == 'Load Alarms')
    R81.scratch_build_check()


ALARM_FAKE = FAKE + """
import roastery.artisan as ra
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
orphan = guarded(alarm('Orphan', 5), a)
res['stored'] = [
    rc.stored_alarms_of({}),
    rc.stored_alarms_of({'alarmStoreNote': 'why'}),
    rc.stored_alarms_of({'alarms': [a, b]}),
    rc.stored_alarms_of({'alarms': 'junk'}),
    rc.stored_alarms_of(
        {'alarms': [dict(a, source='bogus')]}),
    rc.stored_alarms_of({'alarms': []}),
    rc.stored_alarms_of('junk')]
res['stored'] = [[(len(d) if d is not None else None), n]
                 for d, n in res['stored']]
# A refusal writes nothing; an unresolved guard
# loads whole and is named.
rc._write_alarm_defs([a])
res['refuse'] = rc.apply_stored_alarms(
    [dict(a, source='bogus')], '', 'batch 1')
res['after_refuse'] = [d['name']
                       for d in rc.alarm_definitions()]
res['none'] = rc.apply_stored_alarms(
    None, 'Alarms were not stored: x.', 'batch 2')
res['orphan_load'] = rc.apply_stored_alarms(
    [orphan], '', 'batch 3')
res['after_orphan'] = [
    d['name'] for d in rc.alarm_definitions()]
# Artisan conversion: BT, If Alarm dependent, ET
# row skipped by name, negative guard and COOL
# skipped, Time source row.
prof = {'mode': 'F', 'alarmsetlabel': 'R100 set',
        'alarmflag': [1, 1, 1, 1, 1, 0],
        'alarmguard': [-1, 0, -1, -1, -1, -1],
        'alarmnegguard': [-1, -1, -1, 0, -1, -1],
        'alarmtime': [0, 10, 0, 0, 7, 1],
        'alarmoffset': [0, 30, 0, 0, 0, 60],
        'alarmcond': [1, 1, 1, 1, 1, 1],
        'alarmsource': [1, -1, 0, 1, 1, -3],
        'alarmtemperature': [400.0, 5.0, 500.0,
                             400.0, 400.0, 0.0],
        'alarmaction': [0, 0, 0, 0, 0, -1],
        'alarmbeep': [0, 0, 0, 0, 0, 0],
        'alarmstrings': ['Alpha BT', 'Beta RoR',
                         'ET row', 'Neg row',
                         'Cool row', 'Timer row']}
defs, note, label = ra.profile_alarms(prof)
res['conv'] = [[d['name'], d['source'], d['guard'],
                d['offsetSec'], d['value'],
                d['action'], d['enabled'],
                d.get('guardAlarmName')]
               for d in defs]
res['conv_note'] = note
res['conv_label'] = label
res['conv_guard_key'] = (
    defs[1].get('guardAlarmKey')
    == rc._alarm_guard_ref(defs[0]))
# Dependent of a skipped row keeps a never-arming
# sentinel guard, named by the target string.
prof2 = dict(prof)
prof2['alarmguard'] = [-1, 2, -1, -1, -1, -1]
defs2, _n2, _l2 = ra.profile_alarms(prof2)
res['conv_junk_guard'] = [
    defs2[1].get('guardAlarmKey'),
    defs2[1].get('guardAlarmName')]
# Celsius conversion and caps.
# HUNT-820: cond and action entries are required
# fields now; the Celsius fixture carries them.
profc = {'mode': 'C', 'alarmflag': [1, 1],
         'alarmtime': [0, 0], 'alarmsource': [1, -1],
         'alarmcond': [1, 1], 'alarmaction': [0, 0],
         'alarmtemperature': [200.0, 10.0],
         'alarmstrings': ['BT C', 'RoR C']}
defsc, _nc, _lc = ra.profile_alarms(profc)
res['conv_c'] = [d['value'] for d in defsc]
res['conv_none'] = ra.profile_alarms({'mode': 'F'})
res['conv_empty'] = ra.profile_alarms(
    {'alarmflag': []})
res['conv_over'] = ra.profile_alarms(
    {'alarmflag': [1] * 101})[0:2]
# Export inverse round-trips the representable
# shapes, guard index included.
arrays = ra.alarms_to_profile(defs, 'F')
res['export'] = [arrays['alarmflag'],
                 arrays['alarmguard'],
                 arrays['alarmtime'],
                 arrays['alarmsource'],
                 arrays['alarmoffset'],
                 arrays['alarmstrings']]
back, _nb, _lb = ra.profile_alarms(
    dict(arrays, mode='F'))
res['roundtrip'] = (
    system.util.jsonEncode(back)
    == system.util.jsonEncode(defs))
# HUNT-801 segment ghost RoR delta spread.
def segdoc():
    return {'events': {
                'charge': {'t': 0, 'tempF': 200},
                'dryEnd': {'t': 240, 'tempF': 300},
                'fcStart': {'t': 510, 'tempF': 385},
                'drop': {'t': 630, 'tempF': 415}},
            'metadata': {}, 'totalSec': 630}
pts = [(float(t), 160.0 + 0.4 * t)
       for t in range(0, 631, 5)]
rors = [(float(t), 25.0) for t in range(0, 631, 5)]
grors = [(float(t), 20.0) for t in range(0, 631, 5)]
r = rb.segment_analysis(segdoc(), pts, rors, 'ghost',
                        ghost_points=pts,
                        ghost_rors=grors,
                        ghost_label='Batch 1')
res['seg_ghost'] = [r['summary'],
                    r['rorDeltaMeanAbs'],
                    r['rorDeltaMin'],
                    r['rorDeltaMax']]
r2 = rb.segment_analysis(segdoc(), pts, rors, 'x2')
res['seg_x2'] = [r2['summary'], r2['rorDeltaMeanAbs']]
sparse = [(float(t), 20.0) for t in range(240, 300, 5)]
r3 = rb.segment_analysis(segdoc(), pts, rors, 'ghost',
                         ghost_points=pts,
                         ghost_rors=sparse)
res['seg_sparse'] = [r3['summary'],
                     r3['rorDeltaMeanAbs']]
RESULT = res
"""


def pure_checks():
    R83.recover()
    try:
        out = probe(PURE)
    finally:
        R83.recover()
    check('HUNT-800 pure: stored read doors, absent, '
          'note, valid, malformed, junk row, empty',
          out['stored'][0] == [None, '']
          and out['stored'][1] == [None, 'why']
          and out['stored'][2] == [2, '']
          and out['stored'][3][0] is None
          and 'malformed' in out['stored'][3][1]
          and out['stored'][4][0] is None
          and out['stored'][4][1]
          and out['stored'][5] == [0, '']
          and out['stored'][6] == [None, ''],
          out['stored'])
    check('HUNT-800 pure: load refusal writes '
          'nothing, none names note, unresolved '
          'guard loads whole and is named',
          out['refuse'][0] is False
          and 'Nothing changed' in out['refuse'][1]
          and out['after_refuse'] == ['Alpha']
          and out['none'][0] is False
          and 'no stored alarms' in out['none'][1]
          and 'not stored' in out['none'][1]
          and out['orphan_load'][0] is True
          and 'never arm' in out['orphan_load'][1]
          and out['after_orphan'] == ['Orphan'],
          out)
    check('HUNT-800 pure: Artisan conversion keeps '
          'BT, If Alarm, Time rows, skips ET '
          'and COOL by name (negative guard row '
          'converts since HUNT-816)',
          [r[0] for r in out['conv']]
          == ['Alpha BT', 'Beta RoR', 'Neg row',
              'Timer row']
          and out['conv'][1][7] == 'Alpha BT'
          and out['conv_guard_key']
          and '2 profile alarms not stored'
          in out['conv_note']
          and 'ET or extra device' in out['conv_note']
          and 'COOL guard' in out['conv_note']
          and out['conv_label'] == 'R100 set',
          out['conv'])
    check('HUNT-800 pure: dependent of skipped row '
          'keeps sentinel guard, C converts, absent '
          'and empty and over-cap doors',
          out['conv_junk_guard'] == ['__junk__', 'ET row']
          and out['conv_c'] == [392.0, 18.0]
          and out['conv_none'][0] is None
          and out['conv_empty'][0] == []
          and out['conv_over'][0] is None
          and 'over the 100 limit' in out['conv_over'][1],
          out)
    # HUNT-816: the negative guard row converts
    # and exports too, so the arrays carry four
    # rows; pin moved to the new correct shape.
    check('HUNT-800 pure: export arrays and '
          'round-trip identity',
          out['export'][1] == [-1, 0, -1, -1]
          and out['export'][3] == [1, -1, 1, -3]
          and out['roundtrip'], out['export'])
    check('HUNT-801 pure: ghost summary names RoR '
          'delta mean abs, min, max; other modes and '
          'sparse ghost do not',
          'RoR delta mean abs 5.0, min +5.0, '
          'max +5.0 F/min' in out['seg_ghost'][0]
          and out['seg_ghost'][1:] == [5.0, 5.0, 5.0]
          and 'RoR delta' not in out['seg_x2'][0]
          and out['seg_x2'][1] is None
          and 'RoR delta' not in out['seg_sparse'][0]
          and out['seg_sparse'][1] is None,
          out['seg_ghost'])


LIVE = ALARM_FAKE + """
res = {}
s = mk_alarm()
rc.reset_batch()
rc.clear_background()
alpha = alarm('Alpha', 10, 'Banner')
beta = guarded(alarm('Beta', 20), alpha)
rc._save_alarm_defs(s, [alpha, beta])
""" + """
# Save a roast under the custom table (1050), the
# _stage_saved shape inline so the table stands.
rc.write_members([('BatchNumber', 1050),
                  ('BeanName', 'R100 Bean'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0),
                  ('Origin', 'Ethiopia'),
                  ('Farm', 'Guji Farm'),
                  ('HarvestYear', 2024)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
rc.write_members([('WeightOutG', 170.0),
                  ('Notes', 'r100 notes')])
rb.save_current_batch(s)
doc = rb.get_batch(1050)['document']
res['saved'] = [[d['name'] for d in doc.get('alarms', [])],
                doc.get('alarmStoreNote'),
                s.view.custom.saveNote]
# Edit standing, re-save: stored snapshot stands.
rc._save_alarm_defs(s, [alpha])
rb.save_current_batch(s)
doc = rb.get_batch(1050)['document']
res['resave_carry'] = [d['name']
                       for d in doc.get('alarms', [])]
# BatchDetail load restores both, guard intact.
s.view.custom.selBatchNumber = 1050
rb.load_batch_alarms(s)
loaded = rc.alarm_definitions()
res['detail_load'] = [
    [d['name'] for d in loaded],
    rc._alarm_guard_matches(
        loaded[1].get('guardAlarmKey'),
        rc._alarm_key(loaded[0]))]
# Ghost staging carries stored alarms and does not
# touch the standing table; load replaces whole.
rc._save_alarm_defs(s, [alpha])
# HUNT-874 (round 104): a ghost needs a curve.
rb._insert_series(1050, [{'t': 0, 'bt': 200.0},
                         {'t': 300, 'bt': 320.0},
                         {'t': 600, 'bt': 410.0}])
try:
    rb.set_background(s)
except:
    pass  # navigate has no session in a tag probe
staged = system.util.jsonDecode(system.tag.readBlocking(
    [rc.BG_ALARMS_TAG])[0].value)
res['ghost_staged'] = [
    staged.get('source'),
    [d['name'] for d in staged.get('defs') or []],
    [d['name'] for d in rc.alarm_definitions()]]
rc.alarms_load_from_ghost(s)
res['ghost_load'] = [
    [d['name'] for d in rc.alarm_definitions()],
    s.view.custom.alarmSetNote,
    s.view.custom.alarmCount]
rc.clear_background()
res['ghost_cleared'] = system.tag.readBlocking(
    [rc.BG_ALARMS_TAG])[0].value
rc.alarms_load_from_ghost(s)
res['ghost_none_note'] = s.view.custom.alarmSetNote
# Junk standing table: snapshot refused, named in
# the document, load refuses with the note.
rc.reset_batch()
system.tag.writeBlocking(
    [rc.path('AlarmDefsJson')],
    [system.util.jsonEncode([dict(alpha, source='bogus')])])
rc.write_members([('BatchNumber', 1051),
                  ('BeanName', 'R100 Junk'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
rb.save_current_batch(s)
doc = rb.get_batch(1051)['document']
res['junk_saved'] = ['alarms' in doc,
                     doc.get('alarmStoreNote')]
s.view.custom.selBatchNumber = 1051
rb.load_batch_alarms(s)
res['junk_load_standing'] = [
    d.get('source') for d in rc.alarm_definitions()]
# Backup bundle carries stored alarms and the plan
# accepts the app bundle; a malformed stored table
# in a foreign bundle refuses whole.
fname, text = rb.build_backup_text()
bundle = system.util.jsonDecode(text)
entry = [e for e in bundle['batches']
         if e['batchNumber'] == 1050][0]
res['backup_carry'] = [
    d['name'] for d in
    entry['document'].get('alarms', [])]
try:
    rb._plan_backup(bundle)
    res['backup_plan'] = 'ok'
except:
    import sys as _sys
    res['backup_plan'] = str(_sys.exc_info()[1])
bad = {'roasteryBackup': 1, 'batches': [{
    'batchNumber': 8891, 'beanName': 'R100',
    'roastStart': '2026-12-01T10:00:00.000-07:00',
    'roastEnd': '2026-12-01T10:12:00.000-07:00',
    'dropTempF': 410.0,
    'document': {'batchNumber': 8891,
                 'beanName': 'R100',
                 'alarms': [dict(alpha, source='bogus')]},
    'series': [{'t': 0, 'bt': 200.0}]}],
    'beanStock': [], 'blendRecipes': [],
    'roastSchedule': []}
try:
    rb._plan_backup(bad)
    res['backup_bad'] = 'ok'
except:
    import sys as _sys
    res['backup_bad'] = str(_sys.exc_info()[1])
# Native batch exports stored table as arrays.
fname, text = ra.build_alog_text(1050)
prof2 = ra.parse_alog(text)
res['export_native'] = [prof2.get('alarmstrings'),
                        prof2.get('alarmguard'),
                        prof2.get('alarmsource')]
RESULT = res
"""


def live_checks():
    R83.recover()
    try:
        out = probe(LIVE)
    finally:
        R83.recover()
    check('HUNT-800 live: save snapshots standing '
          'table into the batch document',
          out['saved'][0] == ['Alpha', 'Beta']
          and out['saved'][1] is None, out['saved'])
    check('HUNT-800 live: re-save after editing '
          'standing keeps the roast-time snapshot, '
          'BatchDetail load restores it whole',
          out['resave_carry'] == ['Alpha', 'Beta']
          and out['detail_load'][0] == ['Alpha', 'Beta']
          and out['detail_load'][1], out)
    check('HUNT-800 live: ghost staging carries '
          'stored alarms without touching standing, '
          'load replaces whole, clear clears',
          out['ghost_staged'] == [
              'batch 1050', ['Alpha', 'Beta'], ['Alpha']]
          and out['ghost_load'][0] == ['Alpha', 'Beta']
          and 'Loaded 2 alarms from batch 1050'
          in out['ghost_load'][1]
          and out['ghost_load'][2] == 2
          and out['ghost_cleared'] == ''
          and 'No ghost staged' in out['ghost_none_note'],
          out)
    check('HUNT-800 live: junk standing table '
          'snapshot refused and named in document, '
          'load leaves standing untouched',
          out['junk_saved'][0] is False
          and 'not stored with this batch'
          in (out['junk_saved'][1] or '')
          and out['junk_load_standing'] == ['bogus'],
          out['junk_saved'])
    check('HUNT-800 live: backup carries stored '
          'alarms, own plan accepts, malformed '
          'stored table refuses named',
          out['backup_carry'] == ['Alpha', 'Beta']
          and out['backup_plan'] == 'ok'
          and 'malformed stored alarms'
          in out['backup_bad'], out)
    check('HUNT-800 live: native batch .alog '
          'export carries stored alarms as arrays '
          'with guard row index',
          out['export_native'][0]
          == ['Alpha-HIT', 'Beta-HIT']
          and out['export_native'][1] == [-1, 0],
          out['export_native'])


ALOG = ALARM_FAKE + """
res = {}
timex = [float(t) for t in range(0, 901, 30)]
temp2 = []
for t in timex:
    if t <= 120:
        temp2.append(400.0 - 240.0 * t / 120.0)
    elif t <= 450:
        temp2.append(160.0 + 255.0 * (t - 120) / 330.0)
    else:
        temp2.append(415.0 - 382.0 * (t - 450) / 450.0)
prof = {'timex': timex, 'temp2': temp2, 'temp1': temp2,
        'mode': 'F', 'beans': 'R100 Import',
        'timeindex': [0, 8, 13, 0, 0, 0, 15, 0],
        'alarmsetlabel': 'R100 set',
        'alarmflag': [1, 1, 1],
        'alarmguard': [-1, 0, -1],
        'alarmnegguard': [-1, -1, -1],
        'alarmtime': [0, 10, 0],
        'alarmoffset': [0, 30, 0],
        'alarmcond': [1, 1, 1],
        'alarmsource': [1, -1, 0],
        'alarmtemperature': [400.0, 5.0, 500.0],
        'alarmaction': [0, 0, 0],
        'alarmbeep': [0, 0, 0],
        'alarmstrings': ['Alpha BT', 'Beta RoR',
                         'ET row']}
number, msg = ra.import_profile(prof, 'r100.alog')
res['import'] = [number, msg]
doc = rb.get_batch(number)['document']
res['import_doc'] = [
    [d['name'] for d in doc.get('alarms', [])],
    doc.get('alarmStoreNote'),
    doc.get('alarmSetLabel')]
# Untouched import re-exports the carried arrays
# verbatim, skipped ET row included.
fname, text = ra.build_alog_text(number)
back = ra.parse_alog(text)
res['export_carry'] = [back.get('alarmstrings'),
                       back.get('alarmguard'),
                       back.get('alarmsetlabel')]
# A native batch exports its stored table as
# arrays with the guard row index.
doc1050 = rb.get_batch(1050)
if doc1050 is not None:
    fname, text = ra.build_alog_text(1050)
    prof2 = ra.parse_alog(text)
    res['export_native'] = [prof2.get('alarmstrings'),
                            prof2.get('alarmguard'),
                            prof2.get('alarmsource')]
RESULT = res
"""


def alog_checks():
    # Needs batch 1050 from live_checks; rerun the
    # save half quickly through the same probe path
    # by checking presence first.
    R83.recover()
    try:
        out = probe(ALOG)
    finally:
        R83.recover()
    check('HUNT-800 live: .alog import stores '
          'converted alarms, note names skipped ET '
          'row, message names both',
          out['import_doc'][0] == ['Alpha BT', 'Beta RoR']
          and 'ET or extra device'
          in (out['import_doc'][1] or '')
          and out['import_doc'][2] == 'R100 set'
          and 'Stored 2 alarms' in out['import'][1]
          and 'not stored' in out['import'][1],
          out['import'])
    check('HUNT-800 live: untouched import exports '
          'carried arrays verbatim, ET row included',
          out['export_carry'][0]
          == ['Alpha BT', 'Beta RoR', 'ET row']
          and out['export_carry'][1] == [-1, 0, -1]
          and out['export_carry'][2] == 'R100 set',
          out['export_carry'])


FIXER = ALARM_FAKE + """
import time as _time
res = {}
def dguarded(d, target):
    d = dict(d)
    d['guardAlarmKey'] = rc._alarm_guard_ref(target)
    d['guardAlarmName'] = target['name']
    return d
# HUNT-802 digest chain 8 deep, bounded identity.
chain = [alarm('L0', 10, 'Banner')]
for i in range(1, 9):
    chain.append(dguarded(alarm('L%d' % i, 10 + i),
                          chain[-1]))
res['chain_guard_lens'] = [
    len(d.get('guardAlarmKey') or '') for d in chain]
res['chain_key_lens'] = [len(rc._alarm_key(d))
                         for d in chain]
res['chain_problems'] = [
    rc._alarm_guard_problem(d, chain) for d in chain]
try:
    rc._validate_alarm_defs_text(
        system.util.jsonEncode(chain))
    res['chain_validator'] = 'ok'
except:
    res['chain_validator'] = 'refused'
res['chain_aggregate'] = \\
    rc._alarm_table_aggregate_refusal(chain)
# Legacy full-key chain past the old 200 cap.
legacy = [alarm('L0', 10, 'Banner')]
for i in range(1, 6):
    legacy.append(guarded(alarm('L%d' % i, 10 + i),
                          legacy[-1]))
res['legacy_problems'] = [
    rc._alarm_guard_problem(d, legacy) for d in legacy]
try:
    rc._validate_alarm_defs_text(
        system.util.jsonEncode(legacy))
    res['legacy_validator'] = 'ok'
except:
    res['legacy_validator'] = 'refused'
# Backup and set carry the deep chain whole.
s = mk_alarm()
rc._save_alarm_defs(s, chain)
settings = rc.backup_settings()
res['chain_backup'] = (
    'L8' in settings.get('AlarmDefsJson', ''))
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    ['R100 Deep'])
rc.alarm_set_save(s)
res['chain_set_note'] = s.view.custom.alarmSetNote
rc._save_alarm_defs(s, [chain[0]])
rc.alarm_set_load(s)
res['chain_set_load'] = [
    len(rc.alarm_definitions()),
    s.view.custom.alarmSetNote]
# Stored snapshot carries the chain.
_snap = rc.batch_alarm_snapshot()
res['chain_snapshot'] = [len(_snap[0] or []), _snap[1]]
# HUNT-803 branching copies collapse.
bottom = guarded(alarm('B0', 10), alarm('Gone', 1))
levels = [[dict(bottom, name='B%d' % j)
           for j in range(33)]]
for lv in range(1, 3):
    levels.append([guarded(
        alarm('M%d-%d' % (lv, j), 20 + lv),
        levels[-1][0]) for j in range(33)])
branch = levels[0] + levels[1] + levels[2]
t0 = _time.time()
status = rc.alarm_guard_status_text(branch)
res['branch_sec'] = round(_time.time() - t0, 3)
res['branch_status'] = status[:40]
# HUNT-804/807 table numbering and resolved name.
alpha = alarm('Alpha', 10, 'Banner')
beta = dguarded(alarm('Beta', 20), alpha)
renamed = dict(alpha, name='Alpha Two')
rc._write_alarm_defs([renamed, beta])
ds = rc.alarms_table_dataset()
res['table'] = [
    [ds.getValueAt(r, 'idx') for r in range(2)],
    ds.getValueAt(1, 'guardAlarm')]
# HUNT-805 junk event guard target.
tgt = alarm('Tgt', 10); tgt['guard'] = 'Bogus'
dep = dguarded(alarm('Dep', 20), tgt)
res['junk_guard'] = [
    rc._alarm_readable(tgt),
    rc._alarm_guard_problem(dep, [tgt, dep]),
    rc.alarm_guard_status_text([tgt, dep])]
tgt2 = alarm('Tgt2', 10); tgt2['guard'] = ['Charge']
res['junk_guard_list'] = rc._alarm_readable(tgt2)
# HUNT-806 disabled dependent not named or counted.
off_dep = guarded(alarm('OffDep', 5, enabled=False),
                  alarm('Gone', 1))
res['off_dep'] = [
    rc.alarm_guard_status_text([off_dep])[:30],
    rc._alarm_guard_note_suffix([off_dep])]
# HUNT-807 identical copies: snapshot naming the
# surviving copy stands, survival note, editor
# preserve pair on unrelated save.
first = alarm('First', 10)
second = alarm('Second', 10)
dep2 = dguarded(alarm('Dep2', 20), second)
res['identical_name'] = rc._alarm_guard_resolved_name(
    dep2, [second, dep2])
res['survival_note'] = rc._alarm_identical_survival_note(
    [second, dep2], rc._alarm_key(first))
def stage(idx, name, msg, value, gidx, gkey, gname):
    system.tag.writeBlocking(rc._ed_paths(),
        [idx, name, msg, True, 'Charge', 0, 'Time',
         '>=', float(value), 'Message', gidx, gkey,
         gname, False, False])
stage(2, 'Dep2', 'Dep2-HIT', 20, 0, '', '')
entry, refusal = rc._alarm_from_editor(
    s, [first, second, dep2], 2)
res['preserve_pair'] = [
    refusal,
    (entry or {}).get('guardAlarmKey')
    == dep2['guardAlarmKey'],
    (entry or {}).get('guardAlarmName')]
# HUNT-809 editor gaps.
stage(0, 'Fresh', 'm', 10, -2, '', '')
entry, refusal = rc._alarm_from_editor(s, [alpha], 1)
res['keep_nopair'] = [entry is None, refusal]
selfg = alarm('Selfy', 10)
selfg['guardAlarmKey'] = rc._alarm_key(selfg)
selfg['guardAlarmName'] = 'Selfy'
stage(0, 'Selfy', 'edited message', 10, -2,
      selfg['guardAlarmKey'], 'Selfy')
entry, refusal = rc._alarm_from_editor(s, [selfg], 0)
res['self_keep'] = [entry is not None,
                    (entry or {}).get('message'),
                    refusal]
stage(1, 'Target Clone', 'clone', 10, 0, '', '')
entry, refusal = rc._alarm_from_editor(
    s, [alarm('Target', 10)], 1)
res['self_keep_cond_edit'] = [entry is None, refusal]
# Add and set-load notes carry the orphan suffix.
off = alarm('Off', 10, enabled=False)
rc._save_alarm_defs(s, [off])
stage(1, 'NewDep', 'NewDep-HIT', 20, 0, '', '')
rc.alarm_editor_add(s)
res['add_note'] = s.view.custom.alarmNote
orphan = guarded(alarm('Orphan', 5), alpha)
system.tag.writeBlocking(
    [rc.ALARM_SETS_TAG],
    [system.util.jsonEncode(
        [{'name': 'R100 Orphan', 'defs': [orphan]}])])
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    ['R100 Orphan'])
rc.alarm_set_load(s)
res['set_load_note'] = s.view.custom.alarmSetNote
# HUNT-810 RoR fit scores the interval.
doc = {'events': {'charge': {'t': 0, 'tempF': 200},
                  'dryEnd': {'t': 240, 'tempF': 300},
                  'fcStart': {'t': 510, 'tempF': 385},
                  'drop': {'t': 630, 'tempF': 415}},
       'metadata': {}, 'totalSec': 630}
pts = [(float(t), 160.0 + 0.4 * t)
       for t in range(0, 631, 5)]
rors = [(float(t), 200.0 if t < 390
         else 30.0 - 0.02 * t)
        for t in range(0, 631, 5)]
r = rb.segment_analysis(doc, pts, rors, 'ror',
                        start_choice='fc120',
                        fit_start_choice='dry')
r2 = rb.segment_analysis(doc, pts, rors, 'ror',
                         start_choice='fc120',
                         fit_start_choice='fc120')
res['ror_fit'] = [r['summary'],
                  r['fitRor'][0][0], r['fitRor'][-1][0],
                  r2['summary']]
# HUNT-811 segment TP door.
doc2 = {'events': {'drop': {'t': 630, 'tempF': 415}},
        'turningPoint': {'t': 600, 'tempF': 'junk'},
        'metadata': {}, 'totalSec': 630}
pts2 = [(float(t), 400.0 - 0.5 * t if t <= 90
         else 160.0 + 0.4 * (t - 90))
        for t in range(0, 631, 5)]
res['seg_tp'] = [
    rb._segment_interval(doc2, pts2, 'dry'),
    rb._doc_tp(doc2, pts2, None, 630),
    rb._segment_interval(
        dict(doc2, turningPoint={'t': 0.2,
                                 'tempF': 160}),
        pts2, 'dry')]
doc_ln = {'events': {
              'dryEnd': {'t': 240, 'tempF': 300},
              'fcStart': {'t': 510, 'tempF': 385},
              'drop': {'t': 630, 'tempF': 415}},
          'turningPoint': {'t': 200, 'tempF': 'junk'},
          'metadata': {}, 'totalSec': 630}
doc_ln_sane = dict(doc_ln, turningPoint={
    't': rb._doc_tp(doc_ln, pts2, 510, 630)[0],
    'tempF': rb._doc_tp(doc_ln, pts2, 510, 630)[1]})
res['ln_tp'] = [
    rb.segment_analysis(doc_ln, pts2, rors, 'ln')
    ['summary'],
    rb.segment_analysis(doc_ln_sane, pts2, rors, 'ln')
    ['summary']]
# HUNT-812/813 artisan mode and bool readers.
prof = {'mode': 'F', 'beans': 'X',
        'timex': [float(t) for t in range(0, 661, 30)],
        'temp2': [200.0 + t * 0.35
                  for t in range(0, 661, 30)],
        'temp1': [200.0] * 23,
        'timeindex': [0, 8, 17, 0, 0, 0, 21, 0],
        'weight': [200.0, 170.0, 'g']}
def prof_shape(p):
    d, points, _x = ra.profile_to_batch(p, 9999)
    return [len(points),
            d['events']['drop']['tempF'],
            d['events']['dryEnd']['t'],
            d['metadata']['ChargeWeightG']]
res['mode_f'] = prof_shape(dict(prof))
res['mode_k'] = prof_shape(dict(prof, mode='K'))
res['mode_lower'] = prof_shape(dict(prof, mode='f'))
res['mode_true'] = prof_shape(dict(prof, mode=True))
res['mode_c'] = prof_shape(dict(
    prof, mode='C',
    temp2=[100.0 + t * 0.2 for t in range(0, 661, 30)]))
res['bool_readers'] = [ra._num(True),
                       ra._finite_float(True),
                       ra._proper(True),
                       ra._from_f(True, 'C'),
                       ra._to_f(True, 'F')]
try:
    prof_shape(dict(prof, temp2=[True] * 23))
    res['bool_temp2'] = 'imported'
except Exception as e:
    res['bool_temp2'] = str(e)
res['bool_timeindex'] = prof_shape(dict(
    prof, timeindex=[True, 8, 17, 0, 0, 0, 21, 0]))
res['bool_weight'] = prof_shape(dict(
    prof, weight=[True, True, 'g']))
# HUNT-814 backup marker and choice strictness.
def plan(bundle):
    try:
        p = rb._plan_backup(bundle)
        return ['ok', p['settingsV1Ignored']]
    except Exception as e:
        return ['refused', str(e)]
base = {'batches': [], 'beanStock': [],
        'blendRecipes': [], 'roastSchedule': []}
res['markers'] = [
    plan(dict(base, roasteryBackup=True,
              settings={'ShowGhostRor': False})),
    plan(dict(base, roasteryBackup=2.0,
              settings={'ShowGhostRor': False})),
    plan(dict(base, roasteryBackup='2')),
    plan(dict(base, roasteryBackup=1,
              settings={'ShowGhostRor': False})),
    plan(dict(base, roasteryBackup=2,
              settings={'ShowGhostRor': False}))]
def choice(v):
    try:
        pairs = rc.validate_backup_settings(
            {'DispMarkerSize': v})
        return [pairs[0][1],
                type(pairs[0][1]).__name__]
    except Exception as e:
        return ['refused', str(e)]
res['choices'] = [choice(4.0), choice(4), choice(True)]
RESULT = res
"""


def fixer_checks():
    R83.recover()
    try:
        out = probe(FIXER)
    finally:
        R83.recover()
    check('HUNT-802 fixer: digest chain 8 hops '
          'bounded guard and identity, all resolve, '
          'validator and aggregate clean',
          out['chain_guard_lens'][1:] == [47] * 8
          and max(out['chain_key_lens']) < 160
          and out['chain_problems'] == [None] * 9
          and out['chain_validator'] == 'ok'
          and out['chain_aggregate'] is None,
          out['chain_key_lens'])
    check('HUNT-802 fixer: legacy full-key chain '
          'past the old cap resolves and validates, '
          'backup set and store carry deep chain',
          out['legacy_problems'] == [None] * 6
          and out['legacy_validator'] == 'ok'
          and out['chain_backup']
          and 'Saved alarm set' in out['chain_set_note']
          and out['chain_set_load'][0] == 9
          and out['chain_snapshot'] == [9, ''],
          out)
    check('HUNT-803 fixer: identical-copy branching '
          'status collapses under half a second',
          out['branch_sec'] < 0.5, out['branch_sec'])
    check('HUNT-804/807 fixer: table # 1-based and '
          'If Alarm column prints resolved name',
          out['table'] == [[1, 2], 'Alpha Two'],
          out['table'])
    check('HUNT-805 fixer: junk event guard target '
          'unreadable, dependent invalid and named',
          out['junk_guard'][0] is False
          and out['junk_guard'][1] == 'invalid'
          and 'cannot fire as written'
          in out['junk_guard'][2]
          and out['junk_guard_list'] is False,
          out['junk_guard'])
    check('HUNT-806 fixer: disabled dependent not '
          'named or counted',
          out['off_dep'][0].startswith('If Alarm:')
          and out['off_dep'][1] == '', out['off_dep'])
    check('HUNT-807 fixer: identical snapshot '
          'stands, survival noted, editor preserves '
          'pair on unrelated save',
          out['identical_name'] == 'Second'
          and 'identical alarm still carries'
          in out['survival_note']
          and out['preserve_pair'] == [None, True,
                                       'Second'],
          out)
    check('HUNT-809 fixer: keep with no pair '
          'refuses, stored self guard message edit '
          'saves, fresh identical pick refuses',
          out['keep_nopair'][0]
          and 'no unresolved' in out['keep_nopair'][1]
          and out['self_keep'] == [True,
                                   'edited message', None]
          and out['self_keep_cond_edit'][0]
          and 'identical alarm'
          in out['self_keep_cond_edit'][1],
          out)
    check('HUNT-809 fixer: Add and set-load notes '
          'carry the orphan suffix',
          'never arms' in out['add_note']
          and 'never arms' in out['set_load_note'],
          (out['add_note'], out['set_load_note']))
    check('HUNT-810 fixer: RoR fit scores analysis '
          'interval n and drawing span, exact when '
          'fit start matches',
          'n=49' in out['ror_fit'][0]
          and 'RMSE RoR 41.0' not in out['ror_fit'][0]
          and out['ror_fit'][1] == 390.0
          and out['ror_fit'][2] == 630.0
          and 'RMSE RoR 0.0' in out['ror_fit'][3]
          and 'n=49' in out['ror_fit'][3],
          out['ror_fit'])
    check('HUNT-811 fixer: segment interval and ln '
          'read the shared TP door',
          out['seg_tp'][0][0] == out['seg_tp'][1][0]
          and out['seg_tp'][2][0] == out['seg_tp'][1][0]
          and out['ln_tp'][0] == out['ln_tp'][1],
          out['seg_tp'])
    check('HUNT-812 fixer: unknown .alog mode reads '
          'as F, exact C converts',
          out['mode_k'] == out['mode_f']
          and out['mode_lower'] == out['mode_f']
          and out['mode_true'] == out['mode_f']
          and out['mode_c'][0] == out['mode_f'][0],
          out)
    check('HUNT-813 fixer: bool is not a number at '
          'Artisan readers, temp2 timeindex weight',
          out['bool_readers'] == [0.0, None, False,
                                  None, None]
          and 'no temperature samples'
          in out['bool_temp2']
          and out['bool_timeindex'][2]
          == out['mode_f'][2]
          and out['bool_weight'][3] == 0.0,
          out)
    check('HUNT-814 fixer: backup marker whole '
          'number strict, choice shape strict',
          out['markers'][0][0] == 'refused'
          and out['markers'][1][0] == 'refused'
          and out['markers'][2][0] == 'refused'
          and out['markers'][3] == ['ok', True]
          and out['markers'][4] == ['ok', False]
          and out['choices'][0][0] == 'refused'
          and out['choices'][1] == [4, 'int']
          and out['choices'][2][0] == 'refused',
          out['markers'])


FIXER_EVAL = ALARM_FAKE + """
res = {}
s = mk_alarm()
rc.reset_batch()
def dguarded(d, target):
    d = dict(d)
    d['guardAlarmKey'] = rc._alarm_guard_ref(target)
    d['guardAlarmName'] = target['name']
    return d
# Deep digest chain arms in order in one tick.
chain = [alarm('L0', 10, 'Banner')]
for i in range(1, 8):
    chain.append(dguarded(alarm('L%d' % i, 10 + i),
                          chain[-1]))
rc._save_alarm_defs(s, list(reversed(chain)))
def snap(elapsed):
    now = system.date.now()
    rc.write_members([
        ('State', 'Roasting'),
        ('StartTime',
         system.date.addSeconds(now, -elapsed))])
    rc.evaluate_alarms()
    vals = rc.read_members(['AlarmText'])
    trig = system.tag.readBlocking(
        [rc.ALARM_TRIGGERED_TAG])[0].value
    return [vals['AlarmText'],
            len(system.util.jsonDecode(trig or '[]'))]
res['chain_at20'] = snap(20)
# Legacy full-key guard still arms.
rc.reset_batch()
alpha = alarm('Alpha', 10, 'Banner')
beta = guarded(alarm('Beta', 20), alpha)
rc._save_alarm_defs(s, [alpha, beta])
res['legacy_at25'] = snap(25)
# HUNT-808 showing Banner dependent stands when
# its guard is deleted mid-roast; Settings names
# it already triggered, never never-arms. A
# pending dependent of the deleted guard does
# not arm.
rc.reset_batch()
guard = alarm('Guard', 10, 'Banner')
banner_dep = dguarded(alarm('BannerDep', 15, 'Banner'),
                      guard)
msg_dep = dguarded(alarm('MsgDep', 15), guard)
rc._save_alarm_defs(s, [guard, banner_dep, msg_dep])
res['before_delete'] = snap(20)
pending = dguarded(alarm('Pending', 16, 'Banner'),
                   guard)
rc._save_alarm_defs(s, [banner_dep, msg_dep, pending])
res['after_delete'] = snap(20)
res['status_after'] = rc.alarm_guard_status_text()
# Disabling the dependent itself still clears it.
banner_off = dict(banner_dep, enabled=False)
rc._save_alarm_defs(s, [banner_off, msg_dep, pending])
res['after_disable_dep'] = snap(20)
RESULT = res
"""


def fixer_eval_checks():
    R83.recover()
    try:
        out = probe(FIXER_EVAL)
    finally:
        R83.recover()
    check('HUNT-802 fixer live: 7-hop digest chain '
          'arms in one evaluation, legacy full-key '
          'guard still arms',
          out['chain_at20'][1] == 8
          and 'L7-HIT' in out['chain_at20'][0]
          and 'Beta-HIT' in out['legacy_at25'][0],
          out)
    check('HUNT-808 fixer live: showing Banner and '
          'latched Message stand after guard delete, '
          'pending dependent does not arm',
          'BannerDep-HIT' in out['before_delete'][0]
          and 'BannerDep-HIT' in out['after_delete'][0]
          and 'MsgDep-HIT' in out['after_delete'][0]
          and 'Pending-HIT' not in out['after_delete'][0],
          out)
    check('HUNT-808 fixer live: Settings says '
          'already triggered, disabling dependent '
          'itself clears the banner',
          '"BannerDep" already triggered this roast'
          in out['status_after']
          and '"BannerDep" never arms'
          not in out['status_after']
          and '"Pending" never arms'
          in out['status_after']
          and 'BannerDep-HIT'
          not in out['after_disable_dep'][0]
          and 'MsgDep-HIT'
          in out['after_disable_dep'][0],
          out['status_after'])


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
            path=SHOTS + '/r100-settings-%d-%s.png'
            % (width, theme.lower()))
    finally:
        browser.close()
        P.write_tags([
            ('[default]Roastery/AppSettings/ThemeMode',
             'System')])
        R83.recover()
    check('HUNT-800 UI %s: Load Ghost Alarms '
          'renders, fits width, no dock overlap'
          % tag,
          'Load Ghost Alarms' in g['text']
          and 'Alarms from Ghost' in g['text']
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (g['sw'], g['text'][-800:]))
    offs = g['offs']
    check('HUNT-800 UI %s: button labels centered '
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
        alog_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light')
        fixer_checks()
        fixer_eval_checks()
        R95.restore_lab()
        P.write_tags([(BG_TAG, ''), (TRIG_TAG, '')])
        R95.restore_check()
        check('HUNT-800 restore: ghost alarms and '
              'trigger latch empty, baseline table',
              R81.tag(BG_TAG) == ''
              and R81.tag(TRIG_TAG) == ''
              and R81.tag(B + 'AlarmDefsJson')
              == R81.ALARM_BASELINE,
              (R81.tag(BG_TAG), R81.tag(TRIG_TAG)))
    finally:
        R81.probe_teardown()
    print('R100 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
