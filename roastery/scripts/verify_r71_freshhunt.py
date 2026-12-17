#!/usr/bin/env python3
"""Round 71 verification. HUNT-493 Drop offered before
FC Start in the spacer slot; HUNT-494 Undo Cool back to
Dropped, reopening Undo Drop; HUNT-495 seek artifact
event temps corrected through _seek_corrected_temp;
HUNT-496 press log attempt segmentation in
detail_startup (late Charge insert, restore fallback
window, lost saved Charge row, HUNT-488 original).
Hunter candidate 5 (guard-refused starters keep Abort
armed) is settled round 70 design (HUNT-491) and is
pinned unchanged, not built.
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
SHOTS = LAB + '/r71-shots'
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
    "        ['[default]R71Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R71Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R71Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R71Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R71Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R71Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R71Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R71Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R71Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R71Probe/Result') or ''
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
    dock_body = fn_body(core, 'dock_actions')
    check('HUNT-493 pin: Drop secondary before Dry End '
          'and before FC Start, spacer only after SC End',
          dock_body.count("act('Drop', 'Drop', 'secondary')")
          == 5
          and dock_body.count('spacer()] + customs()') == 1
          and 'HUNT-493' in dock_body,
          dock_body.count('spacer()] + customs()'))
    for view_name in ('ControlDock', 'Controls'):
        view = load_view(view_name)
        undo = find_comp(view, 'UndoStampButton')
        blob = json.dumps(undo)
        check('HUNT-494 pin: %s Undo button is native, '
              'enables in Cooling, reads Undo Cool there'
              % view_name,
              undo is not None
              and undo.get('type') == 'ia.input.button'
              and "= 'Cooling'" in blob
              and 'Undo Cool' in blob
              and 'unstamp_last_event(self)' in blob)
    check('HUNT-494 pin: _undo_cool appends the Undo '
          'Cool press row and supersedes round 67 scope',
          'def _undo_cool(' in core
          and "record_press('Undo Cool')" in fn_body(
              core, '_undo_cool')
          and 'deliberately supersedes' in fn_body(
              core, '_undo_cool')
          and '_undo_cool(self, vals)' in fn_body(
              core, 'unstamp_last_event'))
    check('HUNT-495 pin: one seek corrected temp helper '
          'serves stamps, customs, Drop, cool, finish, '
          'stepper and press rows',
          'def _seek_corrected_temp(' in core
          and '_seek_corrected_temp(' in fn_body(
              core, '_stamp')
          and "None if stem == 'Drop'" in fn_body(
              core, '_stamp')
          and '_seek_corrected_temp(' in fn_body(
              core, 'stamp_custom')
          and '_seek_corrected_temp(' in fn_body(core, 'cool')
          and '_seek_corrected_temp(' in fn_body(
              core, 'finish')
          and '_seek_corrected_temp(' in fn_body(
              core, 'stepper')
          and '_seek_corrected_temp(' in fn_body(
              core, '_record_press_impl')
          and 'LAST_ACTION_TEMP_TAG' in fn_body(
              core, '_seek_corrected_temp'))
    query = src(PROJ + '/ignition/named-query/Roastery'
                '/Events/SelectByBatch/query.sql')
    check('HUNT-496 pin: attempt segmentation in '
          'batches, counter in the named query and '
          'builder, count unchanged',
          'def _press_log_attempt(' in batches
          and '_press_log_attempt(' in fn_body(
              batches, 'detail_startup')
          and 'press_counter' in query
          and 'pressed_at, press_counter' in builder)
    check('candidate 5 settled: guard-refused starters '
          'keep a pending Abort armed (HUNT-491 scope, '
          'not built this round)',
          'set_abort_armed' not in fn_body(
              batches, 'new_roast')
          and 'set_abort_armed' not in fn_body(
              batches, 'roast_again'))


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
    "    s.view.custom.selBatchNumber = 0\n"
    "    return s\n"
    "def presslog(n):\n"
    "    rb.stage_detail(n); s = mk()\n"
    "    rb.detail_startup(s)\n"
    "    ds = s.view.custom.pressDs\n"
    "    return [ds.getValueAt(r, 'action')\n"
    "            for r in range(ds.rowCount)] \\\n"
    "        if ds is not None else None\n")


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
           "LIKE 'R71%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R71%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\nRESULT = 1\n")
    except Exception:
        pass
    cleanup_rows()
    P.write_tags([(ARMED, False), (ABORT_ARMED, False),
                  (AT_DROP, ''), (LAST_TEMP, 0.0),
                  (B + 'CustomEvent1Name', ''),
                  (B + 'CustomEvent1Enabled', True),
                  (B + 'CustomEvent2Name', ''),
                  (B + 'CustomEvent2Enabled', True),
                  (B + 'CustomEvent3Name', ''),
                  (B + 'CustomEvent3Enabled', True),
                  (B + 'CustomEvent4Name', ''),
                  (B + 'CustomEvent4Enabled', True),
                  (B + 'PressCaptureMode', 'Group'),
                  (B + 'SimSeeking', False),
                  (B + 'SimSeekTargetSec', -1),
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


def press_temps(number):
    out = P.psql(
        'SELECT action, bean_temp_f FROM batch_events '
        'WHERE batch_number = %d '
        'ORDER BY press_counter, id' % number)
    rows = []
    for line in out.splitlines():
        if '|' in line:
            a, t = line.split('|', 1)
            rows.append((a, float(t)))
    return rows


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    # A prior suite may leave a named custom slot
    # (r13_ui names Fan Boost); dock list checks
    # below assume the shipped unnamed slots.
    recover_workspace()

    # ---- HUNT-493: Drop before Dry End, undo, save
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7941),
                  ('BeanName', 'R71 Early Drop'),
                  ('PressCaptureMode', 'Library')])
rc.charge()
res = {'dockPreDry': [d['key'] for d in rc.dock_actions()]}
now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -300)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -300))])
rc.drop()
res['dropped'] = rc.read_members(
    ['State', 'DryEndElapsedSec',
     'FirstCrackStartElapsedSec', 'DropElapsedSec',
     'SuggestionActive', 'PlaybackActive'])
res['stats'] = rc.stats_line_text()
res['phase'] = rc.phase_label()
res['dockDropped'] = [d['key'] for d in rc.dock_actions()]
s = mk(); res['undoDrop'] = rc.unstamp_last_event(s)
res['afterUndo'] = rc.read_members(
    ['State', 'DropElapsedSec'])
res['dockAgain'] = [d['key'] for d in rc.dock_actions()]
rc.drop(); rc.cool(); rc.finish()
s = mk(); rb.save_current_batch(s)
res['saveNote'] = s.view.custom.saveNote
doc = rb.get_batch(7941)['document']
res['events'] = doc.get('events')
res['phases'] = doc.get('phases')
res['totalSec'] = doc.get('totalSec')
res['log'] = presslog(7941)
RESULT = res
""")
    check('HUNT-493: dock offers Drop before Dry End '
          'and again after Undo Drop',
          out['dockPreDry'] == ['Dry End', 'Drop']
          and out['dockAgain'] == ['Dry End', 'Drop'], out)
    check('HUNT-493: early Drop lands Dropped with no '
          'fake stamps, DTR reads --, prompts clear',
          out['dropped']['State'] == 'Dropped'
          and out['dropped']['DryEndElapsedSec'] == -1
          and out['dropped']['FirstCrackStartElapsedSec']
          == -1
          and 'DTR --' in out['stats']
          and out['phase'] == 'Dropped'
          and out['dropped']['SuggestionActive'] is False
          and out['dockDropped'] == ['Cool', 'Finish'],
          out)
    check('HUNT-493: Undo Drop after early drop, then '
          'save stores absent Dry End and FC Start',
          out['undoDrop'] is True
          and out['afterUndo']['State'] == 'Roasting'
          and out['events']['dryEnd'] is None
          and out['events']['fcStart'] is None
          and out['events']['drop'] is not None
          and abs(out['totalSec'] - 300) <= 3
          and out['phases']['developmentSec'] == 0
          and out['phases']['dryingSec']
          + out['phases']['maillardSec']
          + out['phases']['developmentSec']
          == out['totalSec']
          and out['log'].count('Drop') == 2
          and 'Unstamp Drop' in out['log'], out)
    recover_workspace()

    # ---- HUNT-493: Drop after Dry End, before FC Start
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7942),
                  ('BeanName', 'R71 Pre FC Drop'),
                  ('PressCaptureMode', 'Library')])
rc.charge()
now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -240)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -240))])
rc.stamp_event('DryEnd', 'Dry End')
res = {'dockPreFc': [d['key'] for d in rc.dock_actions()]}
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -420)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -420))])
rc.drop()
res['stats'] = rc.stats_line_text()
rc.finish()
s = mk(); rb.save_current_batch(s)
doc = rb.get_batch(7942)['document']
res['events'] = doc.get('events')
res['phases'] = doc.get('phases')
res['totalSec'] = doc.get('totalSec')
RESULT = res
""")
    check('HUNT-493: dock offers Drop before FC Start; '
          'saved doc keeps Dry End, FC Start absent, '
          'DTR -- live',
          out['dockPreFc'] == ['First Crack Start', 'Drop']
          and 'DTR --' in out['stats']
          and out['events']['dryEnd'] is not None
          and out['events']['fcStart'] is None
          and out['phases']['developmentSec'] == 0
          and out['phases']['dryingSec']
          + out['phases']['maillardSec'] == out['totalSec'],
          out)
    recover_workspace()

    # ---- HUNT-494: Undo Cool, then Undo Drop
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7943),
                  ('BeanName', 'R71 Undo Cool'),
                  ('PressCaptureMode', 'Library')])
rc.charge()
now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.stamp_event('DryEnd', 'Dry End')
rc.stamp_event('FirstCrackStart', 'First Crack Start')
rc.drop()
drop_vals = rc.read_members(['DropElapsedSec',
                             'DropTempF'])
rc.cool()
res = {'cooling': rc.read_members(['State'])['State'],
       'dockCooling': [d['key'] for d in rc.dock_actions()]}
s = mk(); res['undoCool'] = rc.unstamp_last_event(s)
res['afterUndoCool'] = rc.read_members(
    ['State', 'DropElapsedSec', 'DropTempF'])
res['dropVals'] = drop_vals
res['phase'] = rc.phase_label()
res['dockDropped'] = [d['key'] for d in rc.dock_actions()]
s = mk(); res['undoDrop'] = rc.unstamp_last_event(s)
res['afterUndoDrop'] = rc.read_members(
    ['State', 'DropElapsedSec'])
rc.drop(); rc.cool(); rc.finish()
s = mk(); res['undoAtComplete'] = rc.unstamp_last_event(s)
res['completeState'] = rc.read_members(['State'])['State']
s = mk(); rb.save_current_batch(s)
res['log'] = presslog(7943)
RESULT = res
""")
    check('HUNT-494: Undo Cool returns Cooling to '
          'Dropped, Drop stamp untouched, dock and '
          'phase follow',
          out['cooling'] == 'Cooling'
          and out['dockCooling'] == ['Finish']
          and out['undoCool'] is True
          and out['afterUndoCool']['State'] == 'Dropped'
          and out['afterUndoCool']['DropElapsedSec']
          == out['dropVals']['DropElapsedSec']
          and abs(out['afterUndoCool']['DropTempF']
                  - out['dropVals']['DropTempF']) < 0.01
          and out['phase'] == 'Dropped'
          and out['dockDropped'] == ['Cool', 'Finish'],
          out)
    # HUNT-509: Complete unstamp is Undo Finish to Cooling.
    check('HUNT-494: Undo Drop works after Undo Cool; '
          'Complete undoes Finish; press log carries '
          'Undo Cool',
          out['undoDrop'] is True
          and out['afterUndoDrop']['State'] == 'Roasting'
          and out['undoAtComplete'] is True
          and out['completeState'] == 'Cooling'
          and 'Undo Cool' in out['log']
          and out['log'].count('Cool') == 2, out)
    recover_workspace()

    # ---- HUNT-494 superseded by HUNT-522: saved in
    # Cooling undoes Cool (identity matched)
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7944),
                  ('BeanName', 'R71 Saved Cooling'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
res = {'saveNote': s.view.custom.saveNote,
       'saved': rb.get_batch(7944) is not None}
s = mk(); res['undoCool'] = rc.unstamp_last_event(s)
res['state'] = rc.read_members(['State'])['State']
rc.cool(); rc.finish()
res['finalState'] = rc.read_members(['State'])['State']
RESULT = res
""")
    check('HUNT-494 superseded by HUNT-522: a roast '
          'saved in Cooling undoes Cool to Dropped',
          out['saved'] is True
          and out['undoCool'] is True
          and out['state'] == 'Dropped'
          and out['finalState'] == 'Complete', out)
    recover_workspace()

    # ---- HUNT-495: hunter repro, real rewind race
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7945),
                  ('BeanName', 'R71 Seek Stamp'),
                  ('PressCaptureMode', 'Library'),
                  ('CustomEvent1Name', 'R71 Mark'),
                  ('CustomEvent1Enabled', True)])
rc.charge()
now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop()
drop_temp = rc.read_members(['DropTempF'])['DropTempF']
s = mk(); rc.unstamp_last_event(s)
import time as _t; _t.sleep(1.0)
mid = rc.read_members(['SimSeeking', 'BeanTempF'])
rc.stamp_event('DryEnd', 'Dry End')
custom_ok = rc.stamp_custom(1)
vals = rc.read_members(['DryEndTempF',
                        'CustomEvent1TempF',
                        'BeanTempF', 'SimSeeking'])
rc.drop()
vals2 = rc.read_members(['DropTempF', 'State',
                         'BeanTempF', 'SimSeeking'])
rc.cool(); rc.finish()
s = mk(); rb.save_current_batch(s)
doc = rb.get_batch(7945)['document']
RESULT = {'dropTemp': drop_temp, 'mid': mid,
          'customOk': custom_ok, 'vals': vals,
          'afterDrop': vals2,
          'docDropTemp': doc.get('dropTempF'),
          'docDryTemp': (doc.get('events') or {})
              .get('dryEnd', {}).get('tempF')}
""")
    rows = press_temps(7945)
    check('HUNT-495: stamps and re-Drop one second '
          'into the rewind race carry the real drop '
          'temp, not the seek artifact',
          out['mid']['SimSeeking'] is True
          and abs(out['vals']['DryEndTempF']
                  - out['dropTemp']) < 0.6
          and abs(out['vals']['CustomEvent1TempF']
                  - out['dropTemp']) < 0.6
          and abs(out['afterDrop']['DropTempF']
                  - out['dropTemp']) < 0.6
          and abs(out['docDropTemp']
                  - out['dropTemp']) < 0.6
          and abs(out['docDryTemp']
                  - out['dropTemp']) < 0.6, out)
    check('HUNT-495: press rows for the seek stamps '
          'and re-Drop carry the real temp too',
          len([t for a, t in rows
               if a in ('Dry End', 'R71 Mark')
               and abs(t - out['dropTemp']) < 0.6]) == 2
          and len([t for a, t in rows if a == 'Drop'
                   and abs(t - out['dropTemp']) < 0.6])
          == 2, rows)
    recover_workspace()

    # ---- HUNT-495: forced seek, log temps corrected
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7946),
                  ('BeanName', 'R71 Forced Seek'),
                  ('PressCaptureMode', 'Library'),
                  ('CustomEvent1Name', 'R71 Mark'),
                  ('CustomEvent1Enabled', True)])
rc.charge()
system.tag.writeBlocking(
    ['[default]Roastery/LastActionTempF'], [388.5])
rc.write_members([('SimSeeking', True),
                  ('SimSeekTargetSec', 9999),
                  ('BeanTempF', 200.0)])
rc.stamp_event('DryEnd', 'Dry End')
rc.stamp_custom(1)
rc.stepper('FanLevel', 1, 'Fan')
rc.drop(); rc.cool(); rc.finish()
vals = rc.read_members(['DryEndTempF',
                        'CustomEvent1TempF',
                        'DropTempF', 'State'])
ds = system.tag.readBlocking(
    ['[default]Roastery/EventsLog'])[0].value
log = {}
if ds is not None:
    for r in range(ds.rowCount):
        log[ds.getValueAt(r, 'label')] = \\
            ds.getValueAt(r, 'tempF')
RESULT = {'vals': vals, 'log': log}
""")
    check('HUNT-495: forced seek stamps, custom and '
          'Drop all read LastActionTempF; workspace '
          'log rows for stepper, Cool and Finish too',
          abs(out['vals']['DryEndTempF'] - 388.5) < 0.01
          and abs(out['vals']['CustomEvent1TempF']
                  - 388.5) < 0.01
          and abs(out['vals']['DropTempF'] - 388.5) < 0.01
          and abs(out['log'].get('Fan', 0) - 388.5) < 0.01
          and abs(out['log'].get('Cooling', 0)
                  - 388.5) < 0.01
          and abs(out['log'].get('Finished', 0)
                  - 388.5) < 0.01, out)
    recover_workspace()

    # ---- HUNT-496a: late inserted Charge row
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7951),
                  ('BeanName', 'R71 Late Charge'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); rc.stepper('FanLevel', 1, 'Fan')
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'logBefore': presslog(7951)}
""")
    crow = P.psql(
        'SELECT press_counter, bean_temp_f FROM '
        'batch_events WHERE batch_number = 7951 '
        "AND action = 'Charge'")
    counter, ctemp = [x.strip() for x in crow.split('|')]
    P.psql('DELETE FROM batch_events WHERE '
           'batch_number = 7951 '
           "AND action = 'Charge'")
    P.psql('INSERT INTO batch_events (batch_number, '
           'action, t_offset_sec, bean_temp_f, '
           'rate_of_rise_f, fan_level, heat_level, '
           'press_counter) VALUES (7951, \'Charge\', 0, '
           '%s, 0, 5, 5, %s)' % (ctemp, counter))
    out2 = probe(FAKE + "RESULT = {'logAfter': "
                        "presslog(7951)}\n")
    check('HUNT-496a: late inserted Charge row (fresh '
          'id, pressed_at after Save) keeps the whole '
          'saved attempt in the press log',
          out['logBefore'] == out2['logAfter']
          and out2['logAfter'] == ['Charge', 'Fan +1',
                                   'Drop', 'Finish',
                                   'Save Batch'],
          (out, out2))
    recover_workspace()

    # ---- HUNT-496b: restore onto aborted number
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7952),
                  ('BeanName', 'R71 Restore Window'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
bundle = rb._backup_bundle()
bundle['batches'] = [e for e in bundle['batches']
    if e.get('batchNumber') == 7952
    or e.get('batch_number') == 7952]
def shift(o):
    if isinstance(o, dict):
        for k in list(o.keys()):
            if k in ('roastStart', 'roastEnd') \\
                    and isinstance(o[k], basestring):
                dt = rb._parse_ts(o[k])
                if dt is not None:
                    o[k] = rb._ts_text(
                        system.date.addSeconds(dt, -1800))
            else:
                shift(o[k])
    elif isinstance(o, list):
        for x in o:
            shift(x)
shift(bundle['batches'])
rb.delete_batch(7952)
import system as _sys
RESULT = {'entries': len(bundle['batches']),
          'bundleText': _sys.util.jsonEncode(bundle)}
""")
    bundle_path = '/tmp/r71-bundle7952.json'
    with open(bundle_path, 'w') as f:
        f.write(out['bundleText'])
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7952),
                  ('BeanName', 'R71 Aborted Attempt'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); rc.stepper('FanLevel', 1, 'Fan')
s = mk(); rc.arm_abort_roast(s)
s = mk(); rc.confirm_abort_roast(s)
RESULT = 1
""")
    out3 = probe(FAKE + """
f = open('/tmp/r71-bundle7952.json')
text = f.read(); f.close()
counts, msg = rb.restore_backup_text(text)
RESULT = {'counts': counts, 'msg': msg,
          'log': presslog(7952)}
""")
    check('HUNT-496b: restored roast press log admits '
          'no foreign aborted rows and no leftover '
          'Save row',
          out['entries'] == 1
          and out3['log'] == [], (out3, press_actions(7952)))
    recover_workspace()

    # ---- HUNT-496c: lost saved Charge row
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7953),
                  ('BeanName', 'R71 Missing Charge'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); rc.stepper('FanLevel', 1, 'Fan')
s = mk(); rc.arm_abort_roast(s)
s = mk(); rc.confirm_abort_roast(s)
rc.charge(); rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'logBefore': presslog(7953)}
""")
    P.psql('DELETE FROM batch_events WHERE id = '
           '(SELECT MAX(id) FROM batch_events WHERE '
           'batch_number = 7953 '
           "AND action = 'Charge')")
    out2 = probe(FAKE + "RESULT = {'logAfter': "
                        "presslog(7953)}\n")
    check('HUNT-496c: lost saved Charge row does not '
          'resurrect the aborted attempt',
          out['logBefore'] == ['Charge', 'Drop',
                               'Finish', 'Save Batch']
          and out2['logAfter'] == ['Drop', 'Finish',
                                   'Save Batch'],
          (out, out2))
    recover_workspace()

    # ---- HUNT-488 original + late Finish/Save kept
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7954),
                  ('BeanName', 'R71 Press Log'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); rc.stepper('FanLevel', 1, 'Fan')
s = mk(); rc.arm_abort_roast(s)
s = mk(); rc.confirm_abort_roast(s)
rc.charge(); rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'log': presslog(7954)}
""")
    check('HUNT-488: aborted attempt rows stay out of '
          'the saved press log, audit rows preserved',
          out['log'] == ['Charge', 'Drop', 'Finish',
                         'Save Batch']
          and 'Abort' in press_actions(7954), out)
    P.psql("UPDATE batch_events SET pressed_at = "
           "pressed_at + interval '10 minutes' WHERE "
           "batch_number = 7954 AND action = 'Charge' "
           "AND press_counter = (SELECT MAX(press_counter) "
           "FROM batch_events WHERE batch_number = 7954 "
           "AND action = 'Charge')")
    P.psql("UPDATE batch_events SET pressed_at = "
           "pressed_at + interval '3 hours' WHERE "
           "batch_number = 7954 AND action IN "
           "('Finish', 'Save Batch')")
    out2 = probe(FAKE + "RESULT = {'log': "
                        "presslog(7954)}\n")
    check('HUNT-496: very late Charge insert and '
          'Finish/Save pressed hours after roastEnd '
          'still belong to the saved attempt',
          out2['log'] == ['Charge', 'Drop', 'Finish',
                          'Save Batch'], out2)
    recover_workspace()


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


def _buttons(pg):
    """Visible buttons with geometry and component
    path. Clicks drive by data-component-path, never
    by label; text is read only to assert what the
    path carries."""
    return pg.evaluate("""() => {
      const out = [];
      for (const b of document.querySelectorAll('button')) {
        const r = b.getBoundingClientRect();
        if (b.offsetParent === null || r.width === 0
            || r.height === 0) continue;
        out.push({t: (b.innerText || '').trim(),
                  x: r.x, y: r.y, w: r.width, h: r.height,
                  disabled: !!b.disabled,
                  path: b.getAttribute(
                    'data-component-path'),
                  dock: !!b.closest(
                    '.psc-roast-controldock')});
      }
      out._scrollW = document.documentElement.scrollWidth;
      out._clientW = document.documentElement.clientWidth;
      return out;
    }""")


def _click_path(pg, btn):
    assert btn and btn.get('path'), btn
    pg.locator('[data-component-path="%s"]'
               % btn['path']).first.click(timeout=20000)
    pg.wait_for_timeout(2200)


def _dock_btns(pg):
    return [b for b in _buttons(pg) if b['dock'] and b['t']]


def _stage(number, stage):
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', %d),
                  ('BeanName', 'R71 UI')])
rc.charge()
%s
RESULT = rc.read_members(['State'])['State']
""" % (number, stage))


def ui_phone(pw, width, theme, number, stage, shot):
    _stage(number, stage)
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
        btns = _dock_btns(pg)
        pg.screenshot(path=SHOTS + '/' + shot + '.png')
        lead, drop = btns[0], btns[1]
        check('HUNT-493 UI %s: Drop sits in the second '
              'dock slot beside the lead, no overlap or '
              'overflow' % shot,
              drop['t'] == 'Drop' and not drop['disabled']
              and abs(drop['y'] - lead['y']) <= 2
              and lead['x'] + lead['w'] <= drop['x'] + 1
              and drop['w'] >= 80, btns[:4])
        _click_path(pg, drop)
        check('HUNT-493 UI %s: early Drop by component '
              'path lands Dropped' % shot,
              tag(B + 'State') == 'Dropped',
              tag(B + 'State'))
        btns = _dock_btns(pg)
        cool = btns[0]
        check('HUNT-494 UI %s: Cool leads in Dropped'
              % shot, cool['t'] == 'Cool', btns[:3])
        _click_path(pg, cool)
        btns = _dock_btns(pg)
        undo = [b for b in btns if b['t'] == 'Undo Cool']
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-undo-cool.png')
        check('HUNT-494 UI %s: Undo Cool enabled in '
              'Cooling in the fixed Undo box' % shot,
              tag(B + 'State') == 'Cooling'
              and len(undo) == 1
              and not undo[0]['disabled']
              and undo[0]['w'] >= 80, btns)
        _click_path(pg, undo[0])
        btns = _dock_btns(pg)
        undo2 = [b for b in btns if b['t'] == 'Undo Stamp']
        check('HUNT-494 UI %s: Undo Cool returns to '
              'Dropped and the button reads Undo Stamp '
              'again' % shot,
              tag(B + 'State') == 'Dropped'
              and len(undo2) == 1
              and not undo2[0]['disabled'], btns)
        _click_path(pg, undo2[0])
        check('HUNT-494 UI %s: Undo Stamp then takes '
              'the Drop back to Roasting' % shot,
              tag(B + 'State') == 'Roasting',
              tag(B + 'State'))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_desktop(pw):
    _stage(7963, '')
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': 1280, 'height': 900})
        pg = ctx.new_page()
        pg.goto(BASE + '/', wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(5000)
        _dismiss(pg)
        pg.wait_for_timeout(1500)
        btns = [b for b in _buttons(pg) if b['t']]
        drops = [b for b in btns if b['t'] == 'Drop']
        pg.screenshot(path=SHOTS
                      + '/r71-early-drop-1280-dark.png')
        check('HUNT-493 UI desktop: Controls rail '
              'offers Drop before Dry End',
              len(drops) >= 1
              and not drops[0]['disabled'], drops)
        _click_path(pg, drops[0])
        btns = [b for b in _buttons(pg) if b['t']]
        cool = [b for b in btns if b['t'] == 'Cool'][0]
        _click_path(pg, cool)
        btns = [b for b in _buttons(pg) if b['t']]
        undo = [b for b in btns if b['t'] == 'Undo Cool']
        pg.screenshot(path=SHOTS
                      + '/r71-undo-cool-1280-dark.png')
        check('HUNT-494 UI desktop: Undo Cool on the '
              'Controls rail, enabled in Cooling',
              tag(B + 'State') == 'Cooling'
              and len(undo) >= 1
              and not undo[0]['disabled'], undo)
        _click_path(pg, undo[0])
        check('HUNT-494 UI desktop: Undo Cool returns '
              'to Dropped',
              tag(B + 'State') == 'Dropped',
              tag(B + 'State'))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_phone(pw, 360, 'Dark', 7961, '',
                 'r71-early-drop-360-dark')
        ui_phone(pw, 320, 'Light', 7962,
                 "rc.stamp_event('DryEnd', 'Dry End')",
                 'r71-early-drop-320-light')
        ui_desktop(pw)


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
        (B + 'PressCaptureMode', 'Group'),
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
          and tag(B + 'PressCaptureMode') == 'Group'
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
    print('R71 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
