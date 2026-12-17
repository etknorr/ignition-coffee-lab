#!/usr/bin/env python3
"""Round 70 verification: pure testing round on round
69's guarded Abort Roast. HUNT-488 press log boundary
(aborted attempt rows stay out of the saved batch's
BatchDetail press log); HUNT-489 abort during the Undo
Drop rewind seek (SimSeeking cleared at reset, seek
press temps fall back to LastActionTempF); HUNT-490
repeat custom stamp disarms; HUNT-491 guard-refused
disarm controls and prompt Dismiss disarm; HUNT-492
Undo Stamp and Abort on the desktop Controls rail.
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
SHOTS = LAB + '/r70-shots'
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
    "        ['[default]R70Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R70Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R70Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R70Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R70Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R70Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R70Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R70Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R70Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R70Probe/Result') or ''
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
          # _seek_corrected_temp helper; the pin
          # follows it there and through the caller.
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

    check('HUNT-488 pin: detail press log filters to '
          'the saved attempt',
          # Round 71 checker maintenance (HUNT-496):
          # segmentation moved into _press_log_attempt.
          'HUNT-488' in fn_body(batches, 'detail_startup')
          and '_press_log_attempt(' in fn_body(
              batches, 'detail_startup')
          and "row['action'] == 'Charge'"
          in fn_body(batches, '_press_log_attempt'))
    check('HUNT-489 pin: reset clears seek, seek press '
          'temp falls back to LastActionTempF',
          "('SimSeeking', False)" in fn_body(
              core, 'reset_batch')
          and 'LAST_ACTION_TEMP_TAG' in fn_body(
              core, '_seek_corrected_temp'))
    check('HUNT-490 pin: stamp_custom disarms before '
          'the already-stamped guard',
          fn_body(core, 'stamp_custom').index(
              'set_abort_armed(False)')
          < fn_body(core, 'stamp_custom').index(
              'already = state_vals'))
    check('HUNT-491 pin: cool, finish, unstamp and '
          'dismiss disarm before their guards',
          fn_body(core, 'cool').index(
              'set_abort_armed(False)')
          < fn_body(core, 'cool').index("!= 'Dropped'")
          and fn_body(core, 'finish').index(
              'set_abort_armed(False)')
          < fn_body(core, 'finish').index("not in")
          and 'set_abort_armed(False)' in fn_body(
              core, 'dismiss_prompt')
          and fn_body(core, 'unstamp_last_event').index(
              'set_abort_armed(False)')
          < fn_body(core, 'unstamp_last_event').index(
              "members = ['State'"))
    controls = load_view('Controls')
    c_undo = find_comp(controls, 'UndoStampButton')
    c_abort = find_comp(controls, 'AbortRoastButton')
    c_confirm = find_comp(controls, 'ConfirmAbortButton')
    check('HUNT-492 pin: Controls rail carries native '
          'Undo, Abort and Confirm buttons',
          all(b is not None
              and b.get('type') == 'ia.input.button'
              for b in (c_undo, c_abort, c_confirm))
          and c_abort['props']['text'] == 'Abort Roast'
          and c_confirm['props']['text']
          == 'Confirm Abort')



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
           "LIKE 'R70%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R70%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\nRESULT = 1\n")
    except Exception:
        pass
    cleanup_rows()
    P.write_tags([(ARMED, False), (ABORT_ARMED, False),
                  (AT_DROP, ''), (LAST_TEMP, 0.0),
                  (B + 'CustomEvent1Name', ''),
                  (B + 'PressCaptureMode', 'Group'),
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

    # ---- HUNT-488: aborted attempt rows stay out of
    # the saved batch's press log
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7901),
                  ('BeanName', 'R70 Press Log'),
                  ('PressCaptureMode', 'Library')])
rc.charge()
rc.stepper('FanLevel', 1, 'Fan')
s = mk(); rc.arm_abort_roast(s)
s = mk(); rc.confirm_abort_roast(s)
res = {'stateAfterAbort':
       rc.read_members(['State'])['State'],
       'numberAfterAbort':
       rc.read_members(['BatchNumber'])['BatchNumber']}
rc.charge()
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
res['saveNote'] = s.view.custom.saveNote
res['saved'] = rb.get_batch(7901) is not None
rb.stage_detail(7901)
s = mk()
rb.detail_startup(s)
ds = s.view.custom.pressDs
res['pressLog'] = [ds.getValueAt(r, 'action')
                   for r in range(ds.rowCount)] \\
    if ds is not None else None
res['hasPresses'] = s.view.custom.hasPresses
RESULT = res
""")
    raw = press_actions(7901)
    check('HUNT-488: audit rows preserved in '
          'batch_events (Abort and Reset present)',
          'Abort' in raw and 'Reset' in raw, raw)
    check('HUNT-488: saved press log shows only the '
          'saved attempt (one Charge, no Abort/Reset)',
          out['saved'] is True
          and out['pressLog'] is not None
          and out['pressLog'].count('Charge') == 1
          and 'Abort' not in out['pressLog']
          and 'Reset' not in out['pressLog']
          and 'Drop' in out['pressLog'], out)
    recover_workspace()

    # ---- HUNT-489: abort during Undo Drop rewind seek
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7902),
                  ('BeanName', 'R70 Seek Abort')])
rc.charge()
import time as _t; _t.sleep(2.0)
rc.drop()
drop_temp = rc.read_members(['DropTempF'])['DropTempF']
s = mk(); rc.unstamp_last_event(s)
# Force the rewind seek state deterministically: the
# seek flag fresh, BeanTempF an artifact reading.
rc.write_members([('SimSeeking', True),
                  ('SimSeekTargetSec', 9999),
                  ('BeanTempF', 292.1)])
s = mk(); rc.arm_abort_roast(s)
s = mk(); confirmed = rc.confirm_abort_roast(s)
vals = rc.read_members(['State', 'SimSeeking',
                        'SimSeekTargetSec'])
RESULT = {'dropTemp': drop_temp, 'confirmed': confirmed,
          'vals': vals}
""")
    time.sleep(4.0)
    probe(FAKE + "RESULT = rc.reconcile_press_pending(0)\n")
    time.sleep(1.0)
    rows = P.psql(
        'SELECT action, bean_temp_f FROM batch_events '
        'WHERE batch_number = 7902 '
        "AND action IN ('Abort', 'Reset') ORDER BY id")
    temps = []
    for line in rows.splitlines():
        if '|' in line:
            temps.append(float(line.split('|')[1]))
    check('HUNT-489: abort in rewind seek returns to '
          'Idle with seek members cleared',
          out['confirmed'] is True
          and out['vals']['State'] == 'Idle'
          and out['vals']['SimSeeking'] is False
          and out['vals']['SimSeekTargetSec'] == -1, out)
    check('HUNT-489: Abort and Reset rows carry the '
          'drop temp, not the seek artifact',
          len(temps) == 2
          and all(abs(t - out['dropTemp']) < 0.6
                  for t in temps),
          (temps, out['dropTemp']))
    recover_workspace()

    # ---- HUNT-490: repeat custom stamp disarms
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7903),
                  ('BeanName', 'R70 Custom'),
                  ('CustomEvent1Name', 'R70 Mark'),
                  ('CustomEvent1Enabled', True)])
rc.charge()
first = rc.stamp_custom(1)
s = mk(); rc.arm_abort_roast(s)
armed = rc.abort_armed()
repeat = rc.stamp_custom(1)
res = {'first': first, 'armed': armed,
       'repeat': repeat,
       'armedAfterRepeat': rc.abort_armed()}
s = mk(); res['staleConfirm'] = \\
    rc.confirm_abort_roast(s)
res['state'] = rc.read_members(['State'])['State']
RESULT = res
""")
    check('HUNT-490: repeat custom press disarms and '
          'the stale Confirm is a no-op',
          out['first'] is True and out['armed'] is True
          and out['repeat'] is False
          and out['armedAfterRepeat'] is False
          and out['staleConfirm'] is False
          and out['state'] == 'Roasting', out)
    recover_workspace()

    # ---- HUNT-491: guard-refused controls and
    # Dismiss disarm
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7904),
                  ('BeanName', 'R70 Disarm')])
rc.charge()
res = {}
s = mk(); rc.arm_abort_roast(s); rc.cool()
res['afterCool'] = rc.abort_armed()
s = mk(); rc.arm_abort_roast(s); rc.finish()
res['afterFinish'] = rc.abort_armed()
s = mk(); rc.arm_abort_roast(s)
s = mk(); rc.unstamp_last_event(s)
res['afterUnstamp'] = rc.abort_armed()
s = mk(); rc.arm_abort_roast(s)
rc.dismiss_prompt()
res['afterDismiss'] = rc.abort_armed()
s = mk(); rc.arm_abort_roast(s)
s = mk()
s.view.params = {'key': 'Reset',
                 'label': 'Reset / New Roast',
                 'kind': 'utility', 'customIndex': 0}
rc.dock_press(s)
res['afterDockReset'] = rc.abort_armed()
res['state'] = rc.read_members(['State'])['State']
RESULT = res
""")
    check('HUNT-491: refused Cool, Finish, Undo Stamp, '
          'dock Reset and Dismiss all disarm, roast '
          'untouched',
          out['afterCool'] is False
          and out['afterFinish'] is False
          and out['afterUnstamp'] is False
          and out['afterDismiss'] is False
          and out['afterDockReset'] is False
          and out['state'] == 'Roasting', out)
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
                  ('BeanName', 'R70 UI Abort')])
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
        pg.screenshot(path=SHOTS + '/r70-abort-roasting-'
                      + tag_name + '.png')
        undo = before.get('Undo Stamp') or {}
        abort = before.get('Abort Roast') or {}
        check('HUNT-492 UI %s: Undo and Abort share the '
              'fixed row with no overlap or overflow'
              % tag_name,
              undo.get('visible') and abort.get('visible')
              and undo['x'] + undo['w'] <= abort['x'] + 1
              and abs(undo['y'] - abort['y']) <= 2
              and abort['w'] >= (100 if width == 360
                                  else 85 if width == 320
                                  else 60)
              and before['_scrollW']
              <= before['_clientW'] + 1, before)
        _btn(pg, 'Abort Roast').click(timeout=20000)
        pg.wait_for_timeout(1800)
        armed = _boxes(pg)
        pg.screenshot(path=SHOTS + '/r70-abort-armed-'
                      + tag_name + '.png')
        conf = armed.get('Confirm Abort') or {}
        undo2 = armed.get('Undo Stamp') or {}
        check('HUNT-492 UI %s: Confirm Abort takes the '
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
            check('HUNT-492 UI %s: Confirm Abort returns '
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
        ui_combo(pw, 1280, 'Dark', 7909, True)
        ui_combo(pw, 360, 'Dark', 7910, False)
        ui_combo(pw, 320, 'Light', 7911, False)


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
    print('R70 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
