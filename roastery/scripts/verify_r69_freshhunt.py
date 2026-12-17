#!/usr/bin/env python3
"""Round 69 verification: feature round. HUNT-483
guarded Abort Roast (distinct Abort and Confirm
buttons, Roasting only, disarm on continuing
controls); HUNT-484 dock Charge clears result
members; HUNT-485 Save Batch state guard; HUNT-486
press temp reaches the PressEvents group row and
mid-seek presses carry the drop temp; HUNT-487 only
the suggestion showing at Drop re-arms on Undo Drop.
"""
import ast
import glob
import json
import os
import re
import subprocess
import sys
import time

LAB = '/home/hatch/workspace/ignition-lab'
REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
sys.path.insert(0, LAB)
import verify_roastery_polish2 as P  # noqa: E402
from api27m import api  # noqa: E402

B = '[default]Roastery/CurrentBatch/'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery'
           '/artisan/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
BASE = ('http://localhost:8088/data/perspective/client'
        '/Roastery')
SHOTS = LAB + '/r69-shots'
os.makedirs(SHOTS, exist_ok=True)
PASSES = [0]
FAILS = []

ALARM_BASELINE = (
    '[{"name": "High bean temp", "enabled": true, '
    '"guard": "None", "offsetSec": 0, "source": "BT", '
    '"cond": ">=", "value": 430, "message": '
    '"Bean temperature high", "action": "Banner"}, '
    '{"name": "Drop approaching", "enabled": true, '
    '"guard": "None", "offsetSec": 0, "source": "BT", '
    '"cond": ">=", "value": 410, "message": '
    '"Drop approaching", "action": "Banner"}, '
    '{"name": "First crack watch", "enabled": true, '
    '"guard": "Charge", "offsetSec": 420, "source": '
    '"Time", "cond": ">=", "value": 420, "message": '
    '"First crack watch: listen for cracks", '
    '"action": "Message"}]')

SETTING_DEFAULTS = {
    'AlarmDefsJson': ALARM_BASELINE,
    'PhaseDryTargetSec': 270,
    'PhaseMaillardTargetSec': 210,
    'PhaseDevTargetSec': 150,
    'DTRTargetPct': 20.0,
    'TargetChargeTempF': 200.0,
    'TargetDryEndSec': 240,
    'TargetDryEndTempF': 300.0,
    'TargetFCSec': 510,
    'TargetFCTempF': 385.0,
    'TargetDropSec': 630,
    'TargetDropTempF': 415.0,
    'TargetPlanJson': '',
    'RoRDeltaSpanSec': 20,
    'RoRCurveFilter': 1,
    'RoRDeltaFilter': 3,
    'RoRSmoothSpikes': True,
    'RoRPolyfit': False,
    'RoROptimalSmoothing': False,
    'RoRClipLowF': -18.0,
    'RoRClipHighF': 81.0,
    'AucBegin': 'TP',
    'AucBaseTempF': 212.0,
    'AucBaseFromEvent': False,
    'AucTargetFMin': 1152.0,
    'AucGuideEnabled': True,
    'ProjectionEnabled': True,
    'ProjectionMode': 'Linear',
    'DisplaySmoothing': 0,
    'DispBtWidth': 3,
    'DispBtStyle': 'solid',
    'DispRorWidth': 2,
    'DispRorStyle': 'solid',
    'DispGhostWidth': 2,
    'DispGhostStyle': 'solid',
    'DispRorFill': False,
    'DispMarkerSize': 4,
    'DispAxisFormat': 'm:ss',
    'PlaybackEnabled': True,
    'PlaybackSound': False,
    'SuggestDryEndEnabled': True,
    'SuggestFcEnabled': True,
    'CompareAlignEvent': 'charge',
    'PhaseFromBg': False,
}
for _i in (1, 2, 3, 4):
    SETTING_DEFAULTS['CustomEvent%dName' % _i] = ''
    SETTING_DEFAULTS['CustomEvent%dKind' % _i] = ''
    SETTING_DEFAULTS['CustomEvent%dEnabled' % _i] = True


def check(name, cond, detail=''):
    if cond:
        PASSES[0] += 1
        print('PASS', name, flush=True)
    else:
        FAILS.append(name)
        print('FAIL', name, str(detail)[:600], flush=True)


def src(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def fn_body(text, name):
    m = re.search(r'\ndef %s\(.*?(?=\ndef |\nclass |\Z)'
                  % re.escape(name), text, re.S)
    return m.group(0) if m else ''


def load_view(name):
    return json.load(open(VIEWS + '/' + name + '/view.json',
                          encoding='utf-8'))


def find_comp(node, name):
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            return node
        for v in node.values():
            hit = find_comp(v, name)
            if hit is not None:
                return hit
    elif isinstance(node, list):
        for v in node:
            hit = find_comp(v, name)
            if hit is not None:
                return hit
    return None


def walk_dicts(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            for x in walk_dicts(v):
                yield x
    elif isinstance(node, list):
        for v in node:
            for x in walk_dicts(v):
                yield x


def read_tags(paths):
    st, out = api('GET', '/tags/read',
                  body=json.dumps({'tags': paths}))
    assert st == 200, (st, out)
    return [r.get('value') for r in out['results']]


def tag(path):
    return read_tags([path])[0]


# ------------------------------------------------------------ probe
PROBE_LINES = [
    "import system",
    "cmd = currentValue.value",
    "if cmd:",
    "    g = {'system': system}",
    "    res = None",
    "    try:",
    "        exec(cmd, g)",
    "        res = 'OK ' + system.util.jsonEncode(",
    "            g.get('RESULT'))",
    "    except Exception as e:",
    "        res = 'ERR ' + str(e)",
    "    system.tag.writeBlocking(",
    "        ['[default]R69Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R69Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R69Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R69Probe', 'tagType': 'Folder',
              'tags': [
        {'name': 'Cmd', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'String',
         'value': '',
         'eventScripts': [{'eventid': 'valueChanged',
                           'script': PROBE_SCRIPT}]},
        {'name': 'Result', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'String',
         'value': ''},
        {'name': 'ResultSeq', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'Int4',
         'value': 0}]}
    st, out = api('POST', '/tags/import',
                  body=json.dumps(folder),
                  params={'provider': 'default',
                          'type': 'json',
                          'collisionPolicy': 'Overwrite'},
                  ctype='application/octet-stream')
    assert st == 200, (st, out)
    _seq[0] = int(tag('[default]R69Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R69Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R69Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R69Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R69Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R69Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: '
                                   + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


def set_ws(**kw):
    P.write_tags([(B + k, v) for k, v in kw.items()])
    time.sleep(0.4)


def settings_now():
    return probe(
        "import roastery.core as rc\n"
        "RESULT = {'s': rc.backup_settings(), "
        "'names': [r[0] for r in "
        "rc.SETTINGS_BACKUP_SPEC]}\n")


def reset_settings():
    P.write_tags([(B + k, v)
                  for k, v in SETTING_DEFAULTS.items()])
    time.sleep(0.5)


def reset_freshness():
    P.write_tags([
        ('[default]Roastery/LastBackupAt', None),
        ('[default]Roastery/LastBackupBatchCount', 0)])
    time.sleep(0.3)



# ------------------------------------------------------------ static
def static_checks():
    builder = src(BUILDER)
    tree = ast.parse(builder)
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) \
                and isinstance(node.value, ast.Constant):
            for t in node.targets:
                if isinstance(t, ast.Name) \
                        and t.id in ('CORE_CODE',
                                     'BATCHES_CODE',
                                     'ARTISAN_CODE'):
                    vals[t.id] = node.value.value
    for var, path in (('CORE_CODE', CORE),
                      ('BATCHES_CODE', BATCHES),
                      ('ARTISAN_CODE', ARTISAN)):
        check('builder %s matches the project library'
              % var, vals.get(var) == src(path))
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    bad = []
    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in walk_dicts(doc):
            if isinstance(o, dict) and 'type' in o:
                dom = (o.get('events') or {}).get('dom')
                if dom and o.get('type') != 'ia.input.button':
                    bad.append(o.get('meta', {}).get('name'))
    check('BUTTON RULE: no non-button component carries '
          'a DOM event', not bad, bad[:5])
    nq = glob.glob(PROJ + '/ignition/named-query'
                   '/Roastery/*/*/query.sql')
    check('named queries stay at 24', len(nq) == 24, len(nq))
    core = src(CORE)
    batches = src(BATCHES)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    dock = load_view('ControlDock')
    abort_btn = find_comp(dock, 'AbortRoastButton')
    confirm_btn = find_comp(dock, 'ConfirmAbortButton')
    check('HUNT-483 pin: distinct native Abort and '
          'Confirm buttons in ControlDock',
          abort_btn is not None
          and confirm_btn is not None
          and abort_btn.get('type') == 'ia.input.button'
          and confirm_btn.get('type') == 'ia.input.button'
          and abort_btn['props']['text'] == 'Abort Roast'
          and confirm_btn['props']['text']
          == 'Confirm Abort')
    check('HUNT-483 pin: arm and confirm handlers '
          'recheck state and arm in the library',
          'def arm_abort_roast' in core
          and 'def confirm_abort_roast' in core
          and 'abort_armed()' in fn_body(
              core, 'confirm_abort_roast')
          and "record_press('Abort')" in fn_body(
              core, 'confirm_abort_roast'))
    check('HUNT-483 pin: root tags in setup script',
          "mem('AbortArmed'" in setup
          and "mem('LastActionTempF'" in setup
          and "mem('SuggestionAtDropKind'" in setup)
    check('HUNT-484 pin: charge clears result members',
          'RESULT_MEMBERS' in fn_body(core, 'charge')
          and '_result_default' in fn_body(core, 'charge'))
    check('HUNT-485 pin: save refuses before Drop',
          'DropElapsedSec' in fn_body(
              batches, 'save_current_batch')
          and 'not dropped yet' in fn_body(
              batches, 'save_current_batch'))
    cfg = json.load(open(
        PROJ + '/com.inductiveautomation.sqlbridge'
        '/transaction-groups/PressEvents/config.json',
        encoding='utf-8'))
    bean_item = [i for i in cfg['configured_items']
                 if i.get('target_name') == 'bean_temp_f']
    check('HUNT-486 pin: PressEvents group reads '
          'LastActionTempF and record_press stamps it',
          len(bean_item) == 1
          and bean_item[0]['driving_tag_path']
          == '[default]Roastery/LastActionTempF'
          # Round 71 checker maintenance (HUNT-495):
          # the seek rule moved into the shared
          # _seek_corrected_temp helper.
          and 'LAST_ACTION_TEMP_TAG' in fn_body(
              core, '_seek_corrected_temp')
          and '_sim_seeking' in fn_body(
              core, '_seek_corrected_temp')
          and '_seek_corrected_temp(' in fn_body(
              core, '_record_press_impl'))
    check('HUNT-487 pin: drop captures the showing '
          'suggestion and undo re-arms only it',
          '_set_suggestion_at_drop' in fn_body(core, 'drop')
          and '_suggestion_at_drop()' in fn_body(
              core, '_unstamp_drop'))


def _counts():
    return {
        'batches': int(P.psql('SELECT COUNT(*) FROM batches')),
        'stock': int(P.psql('SELECT COUNT(*) FROM bean_stock')),
        'blends': int(P.psql(
            'SELECT COUNT(*) FROM blend_recipes')),
        'sched': int(P.psql(
            'SELECT COUNT(*) FROM roast_schedule')),
        'series': int(P.psql(
            'SELECT COUNT(*) FROM batch_series')),
        'events': int(P.psql(
            'SELECT COUNT(*) FROM batch_events'))}


BASE_COUNTS = {'batches': 7, 'stock': 0, 'blends': 0,
               'sched': 0, 'series': 101, 'events': 0}
ARMED = '[default]Roastery/DiscardUnsavedArmed'
ABORT_ARMED = '[default]Roastery/AbortArmed'
AT_DROP = '[default]Roastery/SuggestionAtDropKind'
LAST_TEMP = '[default]Roastery/LastActionTempF'

FAKE = (
    "import roastery.core as rc, roastery.batches as rb\n"
    "class C:\n    pass\n"
    "def mk():\n"
    "    s = C(); s.view = C(); s.view.custom = C()\n"
    "    s.view.params = {}; s.session = C()\n"
    "    s.session.props = C()\n"
    "    s.view.custom.saveNote = ''\n"
    "    s.view.custom.stageNote = ''\n"
    "    s.view.custom.schedNote = ''\n"
    "    return s\n")


def cleanup_rows():
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    for lo, hi in ((7900, 7999), (1049, 1059)):
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batches WHERE batch_number '
               'BETWEEN %d AND %d' % (lo, hi))
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R69%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R69%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\nRESULT = 1\n")
    except Exception:
        pass
    cleanup_rows()
    P.write_tags([(ARMED, False), (ABORT_ARMED, False),
                  (AT_DROP, ''), (LAST_TEMP, 0.0),
                  (B + 'CustomEvent1Name', ''),
                  (B + 'SimSeeking', False),
                  (B + 'State', 'Idle'),
                  (B + 'BatchNumber', 1042),
                  (B + 'BeanName', 'Ethiopia Guji')])
    time.sleep(0.6)


def press_actions(number):
    out = P.psql(
        'SELECT action FROM batch_events '
        'WHERE batch_number = %d '
        'ORDER BY press_counter, id' % number)
    return [x for x in out.splitlines() if x]


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    check('abort and discard arms start False',
          tag(ABORT_ARMED) is False
          and tag(ARMED) is False,
          (tag(ABORT_ARMED), tag(ARMED)))

    # ---- HUNT-483: guarded Abort Roast
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7901),
                  ('BeanName', 'R69 Abort'),
                  ('Notes', 'old note')])
rc.charge()
res = {}
s = mk(); res['arm1'] = rc.arm_abort_roast(s)
res['armed1'] = rc.abort_armed()
rc.stepper('FanLevel', 1, 'Fan')
res['armedAfterStepper'] = rc.abort_armed()
s = mk(); rc.arm_abort_roast(s)
rc.stamp_event('DryEnd', 'Dry End')
res['armedAfterStamp'] = rc.abort_armed()
s = mk(); res['staleConfirm'] = rc.confirm_abort_roast(s)
res['stateAfterStale'] = rc.read_members(['State'])['State']
s = mk(); rc.arm_abort_roast(s)
s = mk(); res['confirm'] = rc.confirm_abort_roast(s)
vals = rc.read_members(['State', 'BatchNumber',
                        'FanLevel', 'Notes',
                        'DryEndElapsedSec'])
res['vals'] = vals
res['armedAfter'] = rc.abort_armed()
res['saved'] = rb.get_batch(7901) is not None
s = mk(); res['armIdle'] = rc.arm_abort_roast(s)
s = mk(); res['confirmIdle'] = rc.confirm_abort_roast(s)
RESULT = res
""")
    time.sleep(4.0)
    probe(FAKE + "RESULT = rc.reconcile_press_pending(0)\n")
    time.sleep(1.0)
    actions = press_actions(7901)
    check('HUNT-483: arm, disarm on stepper and stamp, '
          'stale confirm no-ops, confirm aborts to Idle',
          out['arm1'] is True and out['armed1'] is True
          and out['armedAfterStepper'] is False
          and out['armedAfterStamp'] is False
          and out['staleConfirm'] is False
          and out['stateAfterStale'] == 'Roasting'
          and out['confirm'] is True
          and out['vals']['State'] == 'Idle'
          and out['armedAfter'] is False, out)
    check('HUNT-483: number reused, results cleared, '
          'nothing saved, arm and confirm at Idle refuse',
          out['vals']['BatchNumber'] == 7901
          and out['vals']['FanLevel'] == 5
          and out['vals']['Notes'] == ''
          and out['vals']['DryEndElapsedSec'] == -1
          and out['saved'] is False
          and out['armIdle'] is False
          and out['confirmIdle'] is False, out)
    check('HUNT-483: press rows are append-only with '
          'Abort before Reset and no arm rows',
          actions == ['Charge', 'Fan +1', 'Dry End',
                      'Abort', 'Reset'], actions)
    recover_workspace()

    # ---- HUNT-484: dock Charge clears results
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7902),
                  ('BeanName', 'R69 Carry')])
rc.charge(); rc.drop(); rc.finish()
rc.write_members([('Notes', 'carry note'),
                  ('CuppingNotes', 'carry cup'),
                  ('WeightOutG', 171.0),
                  ('VolumeOutMl', 640.0),
                  ('RoastedDensityGL', 312.0),
                  ('RoastedMoisturePct', 1.7),
                  ('WholeColor', 88.0),
                  ('GroundColor', 95.0),
                  ('DefectScorching', True),
                  ('DefectOily', True)])
s = mk(); rb.save_current_batch(s)
rc.charge()
vals = rc.read_members(['State', 'BatchNumber',
                        'BeanName', 'Notes',
                        'CuppingNotes', 'WeightOutG',
                        'VolumeOutMl',
                        'RoastedDensityGL',
                        'RoastedMoisturePct',
                        'WholeColor', 'GroundColor',
                        'DefectScorching', 'DefectOily'])
doc = rb.get_batch(7902)
meta = (doc or {}).get('document', {}).get(
    'metadata', {})
s = mk(); rc.arm_abort_roast(s)
s = mk(); rc.confirm_abort_roast(s)
RESULT = {'vals': vals,
          'savedNotes': meta.get('Notes')}
""")
    v = out['vals']
    check('HUNT-484: Charge from Complete clears every '
          'result member and keeps bean identity',
          v['State'] == 'Roasting'
          and v['BatchNumber'] == 7903
          and v['BeanName'] == 'R69 Carry'
          and v['Notes'] == '' and v['CuppingNotes'] == ''
          and v['WeightOutG'] == 0.0
          and v['VolumeOutMl'] == 0.0
          and v['RoastedDensityGL'] == 0.0
          and v['RoastedMoisturePct'] == 0.0
          and v['WholeColor'] == 0.0
          and v['GroundColor'] == 0.0
          and v['DefectScorching'] is False
          and v['DefectOily'] is False
          and out['savedNotes'] == 'carry note', out)
    recover_workspace()

    # ---- HUNT-485: Save Batch state guard
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7904),
                  ('BeanName', 'R69 Save Guard')])
res = {}
s = mk(); res['idleRet'] = rb.save_current_batch(s)
res['idleNote'] = s.view.custom.saveNote
res['idleSaved'] = rb.get_batch(7904) is not None
rc.charge()
s = mk(); res['roastRet'] = rb.save_current_batch(s)
res['roastNote'] = s.view.custom.saveNote
res['roastSaved'] = rb.get_batch(7904) is not None
res['state'] = rc.read_members(['State'])['State']
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
res['finalNote'] = s.view.custom.saveNote
res['finalSaved'] = rb.get_batch(7904) is not None
RESULT = res
""")
    check('HUNT-485: Save at Idle and Roasting refuses '
          'with no phantom batch, then saves after Drop',
          out['idleRet'] is None
          and 'Nothing saved' in out['idleNote']
          and out['idleSaved'] is False
          and out['roastRet'] is None
          and 'has not dropped yet' in out['roastNote']
          and out['roastSaved'] is False
          and out['state'] == 'Roasting'
          and out['finalSaved'] is True, out)
    recover_workspace()

    # ---- HUNT-486: mid-seek press temp in Group mode
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7905),
                  ('BeanName', 'R69 Press Temp')])
rc.charge()
rc.write_members([('DropTempF', 401.2),
                  ('SimSeeking', True)])
rc.record_press('Cool')
import system as _sys
RESULT = {'lastTemp': _sys.tag.readBlocking(
    [rc.LAST_ACTION_TEMP_TAG])[0].value}
""")
    time.sleep(2.0)
    row = P.psql(
        "SELECT bean_temp_f FROM batch_events WHERE "
        "batch_number = 7905 AND action = 'Cool' "
        "ORDER BY id DESC LIMIT 1")
    check('HUNT-486: mid-seek press stamps '
          'LastActionTempF and the group row carries it',
          abs(float(out['lastTemp']) - 401.2) < 0.01
          and row not in ('', None)
          and abs(float(row) - 401.2) < 0.01,
          (out, row))
    recover_workspace()

    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7906),
                  ('BeanName', 'R69 Unstamp Temp')])
rc.charge()
import time as _t; _t.sleep(1.0)
rc.drop()
drop_temp = rc.read_members(['DropTempF'])['DropTempF']
rc.write_members([('SimSeeking', True)])
s = mk(); undone = rc.unstamp_last_event(s)
RESULT = {'dropTemp': drop_temp, 'undone': undone,
          'state': rc.read_members(['State'])['State']}
""")
    time.sleep(2.0)
    row = P.psql(
        "SELECT bean_temp_f FROM batch_events WHERE "
        "batch_number = 7906 AND action = 'Unstamp Drop' "
        "ORDER BY id DESC LIMIT 1")
    check('HUNT-486: Unstamp Drop group row carries '
          'the drop temp, not the seek artifact',
          out['undone'] is True
          and out['state'] == 'Roasting'
          and row not in ('', None)
          and abs(float(row)
                  - float(out['dropTemp'])) < 0.6,
          (out, row))
    recover_workspace()

    # ---- HUNT-487: dismissed vs showing suggestion
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7907),
                  ('BeanName', 'R69 Dismissed')])
rc.charge()
rc.write_members([('TurningPointElapsedSec', 1),
                  ('_DrySuggested', True),
                  ('_FcSuggested', False),
                  ('SuggestionActive', False),
                  ('SuggestionKind', ''),
                  ('SuggestionText', '')])
rc.drop()
s = mk(); rc.unstamp_last_event(s)
# Undo Drop re-arms TP from the curve (HUNT-478); the
# staged TP does not survive that recompute on a
# seconds-old curve, so restage it for the evaluation.
rc.write_members([('TurningPointElapsedSec', 1)])
rc.evaluate_suggestions(350.0, 10)
vals = rc.read_members(['_DrySuggested',
                        'SuggestionActive',
                        'SuggestionKind'])
import system as _sys
RESULT = {'vals': vals, 'atDrop': _sys.tag.readBlocking(
    [rc.SUGGESTION_AT_DROP_TAG])[0].value}
""")
    check('HUNT-487: a dismissed suggestion stays '
          'dismissed after Drop and Undo Drop',
          out['vals']['_DrySuggested'] is True
          and out['vals']['SuggestionActive'] is False
          and out['atDrop'] == '', out)
    recover_workspace()

    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7908),
                  ('BeanName', 'R69 Showing')])
rc.charge()
rc.write_members([('TurningPointElapsedSec', 1),
                  ('_DrySuggested', True),
                  ('SuggestionActive', True),
                  ('SuggestionKind', 'DryEnd'),
                  ('SuggestionText',
                   'BT crossed 300 F, stamp Dry End?')])
rc.drop()
s = mk(); rc.unstamp_last_event(s)
latch = rc.read_members(['_DrySuggested'])['_DrySuggested']
rc.write_members([('TurningPointElapsedSec', 1)])
rc.evaluate_suggestions(350.0, 10)
vals = rc.read_members(['SuggestionActive',
                        'SuggestionKind'])
RESULT = {'latch': latch, 'vals': vals}
""")
    check('HUNT-487: the suggestion showing at Drop '
          're-arms and re-presents after Undo Drop',
          out['latch'] is False
          and out['vals']['SuggestionActive'] is True
          and out['vals']['SuggestionKind'] == 'DryEnd',
          out)
    recover_workspace()


# ------------------------------------------------------------ UI
def _dismiss(pg, timeout=25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            mod = pg.locator('div.modal')
            if mod.count() == 0 or not mod.first.is_visible():
                return
            el = pg.get_by_text('AGREE & CLOSE')
            if el.count() > 0:
                el.first.click(timeout=3000)
            pg.wait_for_timeout(900)
        except Exception:
            pg.wait_for_timeout(700)


def _btn(pg, name):
    return pg.get_by_role('button', name=name,
                          exact=True).first


def _boxes(pg):
    return pg.evaluate("""() => {
      const out = {};
      for (const b of document.querySelectorAll('button')) {
        const t = (b.innerText || '').trim();
        if (!['Undo Stamp','Abort Roast','Confirm Abort']
            .includes(t)) continue;
        const r = b.getBoundingClientRect();
        out[t] = {x: r.x, y: r.y, w: r.width, h: r.height,
                  visible: b.offsetParent !== null
                    && r.width > 0 && r.height > 0,
                  disabled: !!b.disabled};
      }
      out._scrollW = document.documentElement.scrollWidth;
      out._clientW = document.documentElement.clientWidth;
      return out;
    }""")


def _stage_ui_roast(number):
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', %d),
                  ('BeanName', 'R69 UI Abort')])
rc.charge()
RESULT = {'state': rc.read_members(['State'])['State']}
""" % number)


def ui_combo(pw, width, theme, number, confirm):
    _stage_ui_roast(number)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 900})
        pg = ctx.new_page()
        pg.goto(BASE + '/', wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(5000)
        _dismiss(pg)
        pg.wait_for_timeout(1500)
        before = _boxes(pg)
        tag_name = '%d-%s' % (width, theme.lower())
        pg.screenshot(path=SHOTS + '/r69-abort-roasting-'
                      + tag_name + '.png')
        undo = before.get('Undo Stamp') or {}
        abort = before.get('Abort Roast') or {}
        check('HUNT-483 UI %s: Undo and Abort share the '
              'fixed row with no overlap or overflow'
              % tag_name,
              undo.get('visible') and abort.get('visible')
              and undo['x'] + undo['w'] <= abort['x'] + 1
              and abs(undo['y'] - abort['y']) <= 2
              and abort['w'] >= (100 if width == 360
                                  else 85)
              and before['_scrollW']
              <= before['_clientW'] + 1, before)
        _btn(pg, 'Abort Roast').click(timeout=20000)
        pg.wait_for_timeout(1800)
        armed = _boxes(pg)
        pg.screenshot(path=SHOTS + '/r69-abort-armed-'
                      + tag_name + '.png')
        conf = armed.get('Confirm Abort') or {}
        undo2 = armed.get('Undo Stamp') or {}
        check('HUNT-483 UI %s: Confirm Abort takes the '
              'same fixed half, nothing moves' % tag_name,
              conf.get('visible')
              and not (armed.get('Abort Roast') or {})
              .get('visible')
              and abs(conf['x'] - abort['x']) <= 2
              and abs(conf['w'] - abort['w']) <= 2
              and abs(conf['h'] - abort['h']) <= 2
              and abs(undo2['x'] - undo['x']) <= 2
              and abs(undo2['w'] - undo['w']) <= 2
              and tag(ABORT_ARMED) is True, armed)
        if confirm:
            _btn(pg, 'Confirm Abort').click(timeout=20000)
            pg.wait_for_timeout(2200)
            after = _boxes(pg)
            check('HUNT-483 UI %s: Confirm Abort returns '
                  'to Idle and hides both abort buttons'
                  % tag_name,
                  tag(B + 'State') == 'Idle'
                  and tag(ABORT_ARMED) is False
                  and not (after.get('Abort Roast') or {})
                  .get('visible')
                  and not (after.get('Confirm Abort') or {})
                  .get('visible'), after)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_combo(pw, 360, 'Dark', 7909, True)
        ui_combo(pw, 320, 'Light', 7910, False)


# ------------------------------------------------------------ main
def restore_baseline():
    cleanup_rows()
    r = subprocess.run(
        [sys.executable, LAB + '/cleanup_workspace.py'],
        capture_output=True, timeout=600)
    check('baseline: cleanup_workspace.py exits clean',
          r.returncode == 0,
          (r.stdout or b'')[-300:]
          + (r.stderr or b'')[-300:])
    pairs = [(B + k, v) for k, v in SETTING_DEFAULTS.items()]
    pairs += [
        (B + 'ChargeWeightG', 200),
        (B + 'WeightOutG', 0.0),
        (B + 'HarvestYear', 2025), (B + 'RoasterHeating', 0),
        (B + 'SimSeeking', False), (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'BeanName', 'Ethiopia Guji'),
        (B + 'ActiveSource', 'Simulated'),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5),
        ('[default]Roastery/SelectedBatchNumber', 1042),
        ('[default]Roastery/RoastAgainSource', 0),
        ('[default]Roastery/RoastAgainOutcome', ''),
        (ARMED, False), (ABORT_ARMED, False),
        (AT_DROP, ''), (LAST_TEMP, 0.0),
        ('[default]Roastery/LastBackupAt', None),
        ('[default]Roastery/LastBackupBatchCount', 0),
        ('[default]Roastery/AppSettings/'
         'PeriscopeAvailable', True),
        ('[default]Roastery/AppSettings/ThemeMode',
         'System')]
    P.write_tags(pairs)
    time.sleep(1.0)


def final_checks():
    check('final: 7 batches 1042 to 1048, 101 series, '
          '0 events, side tables empty',
          _counts() == BASE_COUNTS, _counts())
    nums = P.psql('SELECT string_agg(batch_number::text,'
                  " ',' ORDER BY batch_number) FROM batches")
    check('final: batch numbers exact',
          nums == '1042,1043,1044,1045,1046,1047,1048',
          nums)
    check('final: workspace Idle on 1042, defaults held, '
          'arms disarmed',
          tag(B + 'State') == 'Idle'
          and int(tag(B + 'BatchNumber')) == 1042
          and tag(ARMED) is False
          and tag(ABORT_ARMED) is False
          and tag(AT_DROP) == ''
          and float(tag(LAST_TEMP) or 0) == 0.0
          and tag(B + 'RoRDeltaSpanSec') == 20
          and tag(B + 'AucBegin') == 'TP'
          and tag(B + 'ChargeWeightG') == 200.0
          and tag(B + 'HarvestYear') == 2025
          and tag(B + 'RoasterHeating') == 0
          and tag(B + 'SimSeeking') is False
          and tag(B + 'ActiveSource') == 'Simulated'
          and tag(B + 'CompareAlignEvent') == 'charge'
          and tag(B + 'PlaybackEnabled') is True
          and tag(B + 'TargetPlanJson') == ''
          and tag(B + 'AlarmDefsJson') == ALARM_BASELINE)
    customs = read_tags(
        [B + 'CustomEvent%dName' % i for i in (1, 2, 3, 4)])
    check('final: custom slots unnamed',
          customs == ['', '', '', ''], customs)
    check('final: ThemeMode System, PeriscopeAvailable '
          'True',
          tag('[default]Roastery/AppSettings/ThemeMode')
          == 'System'
          and tag('[default]Roastery/AppSettings/'
                  'PeriscopeAvailable') is True)
    slots = read_tags(
        ['[default]Roastery/PressSlots/Slot%02d' % i
         for i in range(16)])
    check('final: PressSlots empty',
          all(not v for v in slots), slots)


def main():
    static_checks()
    probe_setup()
    try:
        try:
            defect_checks()
        except Exception:
            import traceback
            check('defect_checks completed without an '
                  'escape', False,
                  traceback.format_exc()[-600:])
            recover_workspace()
        try:
            ui_checks()
        except Exception:
            import traceback
            check('ui section completed without an '
                  'escape', False,
                  traceback.format_exc()[-600:])
            recover_workspace()
    finally:
        probe_teardown()
    restore_baseline()
    final_checks()
    print('R69 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
