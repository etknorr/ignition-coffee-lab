#!/usr/bin/env python3
"""Round 67 verification: Undo Drop, custom unstamp, and
the unsaved finished roast discard guard.

A feature round per the alternation. The round 63 and 65
surveys found Artisan parity effectively complete for the
SR800 setup; the round 67 survey reaffirmed that and
ranked two recovery features as worth building, both
reproduced live before implementation.

HUNT-471: Undo Stamp now takes back Drop while State is
Dropped (returning to Roasting, closing the between
batch window Drop opened while preserving staged BBP
metrics, rewinding the simulator program when the
cooling seek raced it forward) and includes the four
custom events in the latest stamp selection while
Roasting. Drop was the only irreversible tap in the
live path, and a custom stamp was permanent for the
life of the roast.

HUNT-472: a finished but unsaved roast in the workspace
(Complete, Drop stamped, batch number not in the log)
was wiped or rewritten with no word by dock Charge and
Reset, New Roast, Roast Again, schedule Roast, and
Quick Stage staging. Those starters now refuse and arm
a distinct Discard Unsaved button beside Save Batch on
the Summary card, so a replayed starter click can never
confirm its own discard. Saved workspaces pass through
unchanged.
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
SHOTS = LAB + '/r67-shots'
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
    "        ['[default]R67Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R67Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R67Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R67Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R67Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R67Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R67Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R67Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R67Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R67Probe/Result') or ''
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
    core = src(CORE)
    batches = src(BATCHES)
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

    un = fn_body(core, 'unstamp_last_event')
    check('HUNT-471 pin: unstamp covers customs and '
          'Dropped Drop',
          'UNSTAMP_CUSTOM_STEMS' in core
          and "vals['State'] == 'Dropped'" in un
          and '_unstamp_drop(self, vals)' in un
          and 'def _unstamp_drop' in core
          and "'Unstamp Drop'" in core)
    check('HUNT-471 pin: BBP window closes, staged '
          'metrics preserved; simulator rewinds',
          'def _bbp_close_window' in core
          and '_bbp_close_window()' in core
          and 'def sim_rewind_roast' in core
          and 'sim_rewind_roast(elapsed)' in core)
    dock = load_view('ControlDock')
    undo = find_comp(dock, 'UndoStampButton') or {}
    expr = ''
    try:
        expr = undo['propConfig']['props.enabled'][
            'binding']['config']['expression']
    except Exception:
        # fall back: any enabled expression naming customs
        for o in walk_dicts(dock):
            e = str(o)
            if 'CustomEvent4ElapsedSec' in e:
                expr = e
                break
    check('HUNT-471 pin: Undo enable expression covers '
          'customs and Dropped',
          'CustomEvent1ElapsedSec' in expr
          and 'CustomEvent4ElapsedSec' in expr
          and "'Dropped'" in expr
          and 'DropElapsedSec' in expr, expr[:300])

    check('HUNT-472 pin: unsaved detection fails toward '
          'asking on a database fault',
          'def unsaved_finished_batch' in core
          and "'unknown': True" in core
          and 'def guard_unsaved_finished' in core
          and 'DISCARD_UNSAVED_ARMED_TAG' in core)
    check('HUNT-472 pin: dock Charge and Reset guarded, '
          'label fallback included',
          'guard_unsaved_finished(' in fn_body(
              core, 'dock_press')
          and 'DOCK_LABEL_KEYS.get' in fn_body(
              core, 'dock_press'))
    check('HUNT-472 pin: New Roast, Roast Again and '
          'schedule Roast guarded',
          'guard_unsaved_finished' in fn_body(
              batches, 'new_roast')
          and 'guard_unsaved_finished' in fn_body(
              batches, 'roast_again')
          and 'guard_unsaved_finished' in fn_body(
              batches, 'schedule_roast'))
    check('HUNT-472 pin: Quick Stage guarded',
          'guard_unsaved_finished' in fn_body(
              core, 'quick_stage_submit'))
    check('HUNT-472 pin: discard handler re-checks arm '
          'and unsaved state',
          'def discard_unsaved' in batches
          and 'unsaved_finished_batch()' in fn_body(
              batches, 'discard_unsaved'))
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-472 pin: setup script carries the '
          'DiscardUnsavedArmed root tag',
          "mem('DiscardUnsavedArmed', 'Boolean', False"
          in setup)
    summ = load_view('Summary')
    disc = find_comp(summ, 'DiscardUnsavedButton') or {}
    dexpr = ''
    try:
        dexpr = disc['propConfig']['props.enabled'][
            'binding']['config']['expression']
    except Exception:
        pass
    check('HUNT-472 pin: Discard Unsaved is a native '
          'button beside Save, armed-gated',
          disc.get('type') == 'ia.input.button'
          and disc.get('props', {}).get('text')
          == 'Discard Unsaved'
          and 'DiscardUnsavedArmed' in dexpr
          and "'Complete'" in dexpr
          and find_comp(summ, 'SaveRow') is not None
          and find_comp(summ, 'SaveButton') is not None,
          (disc.get('type'), dexpr))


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
BBP = '[default]Roastery/Bbp/'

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
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'BETWEEN 7500 AND 7599')
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'BETWEEN 7500 AND 7599')
    P.psql('DELETE FROM batches WHERE batch_number '
           'BETWEEN 7500 AND 7599')
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R67%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R67%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\nRESULT = 1\n")
    except Exception:
        pass
    cleanup_rows()
    P.write_tags([(ARMED, False),
                  (B + 'CustomEvent1Name', ''),
                  (B + 'SimSeeking', False),
                  (B + 'State', 'Idle'),
                  (B + 'BatchNumber', 1042),
                  (B + 'BeanName', 'Ethiopia Guji')])
    time.sleep(0.6)


def press_actions(number):
    out = P.psql(
        'SELECT action FROM batch_events '
        'WHERE batch_number = %d ORDER BY id' % number)
    return [x for x in out.splitlines() if x]


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    check('HUNT-472: discard arm starts False',
          tag(ARMED) is False, tag(ARMED))

    # ---- HUNT-471 custom unstamp, ordering, restamp
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7501),
                  ('BeanName', 'R67 Custom'),
                  ('CustomEvent1Name', 'R67 Slot')])
rc.charge()
rc.stamp_event('DryEnd', 'Dry End')
import time as _t; _t.sleep(1.2)
stamped = rc.stamp_custom(1)
s = mk()
undone = rc.unstamp_last_event(s)
vals = rc.read_members(['State', 'DryEndElapsedSec',
                        'CustomEvent1ElapsedSec',
                        'CustomEvent1TempF'])
restamped = rc.stamp_custom(1)
vals2 = rc.read_members(['CustomEvent1ElapsedSec'])
RESULT = {'stamped': stamped, 'undone': undone,
          'vals': vals, 'restamped': restamped,
          'customAfter': vals2['CustomEvent1ElapsedSec']}
""")
    check('HUNT-471: custom stamp unstamps as the latest '
          'stamp, Dry End untouched, restamp lands',
          out['stamped'] is True and out['undone'] is True
          and out['vals']['State'] == 'Roasting'
          and out['vals']['DryEndElapsedSec'] >= 0
          and out['vals']['CustomEvent1ElapsedSec'] == -1
          and out['vals']['CustomEvent1TempF'] == 0.0
          and out['restamped'] is True
          and out['customAfter'] >= 0, out)

    # ---- HUNT-471 Undo Drop: BBP close, staged kept,
    # re-drop, finish, save, document and press rows
    out = probe(FAKE + """
system.tag.writeBlocking(
    ['[default]Roastery/Bbp/HasMetrics',
     '[default]Roastery/Bbp/TimeSec',
     '[default]Roastery/Bbp/BottomTempF'],
    [True, 123.0, 210.0])
rc.drop()
# The simulated cooling seek opens the BBP window when
# it lands; open it directly here so the close is proven
# against an open window with samples.
rc._bbp_start_window()
before = rc.read_members(['State', 'DropElapsedSec'])
bbp_before = system.tag.readBlocking(
    ['[default]Roastery/Bbp/WindowActive',
     '[default]Roastery/Bbp/SampleCount'])
s = mk()
undone = rc.unstamp_last_event(s)
vals = rc.read_members(['State', 'Mode', 'DropElapsedSec',
                        'DropTempF', 'CustomEvent1ElapsedSec'])
bbp = system.tag.readBlocking(
    ['[default]Roastery/Bbp/WindowActive',
     '[default]Roastery/Bbp/SampleCount',
     '[default]Roastery/Bbp/HasMetrics',
     '[default]Roastery/Bbp/TimeSec',
     '[default]Roastery/Bbp/BottomTempF',
     '[default]Roastery/BbpSamplesDS'])
RESULT = {'beforeState': before['State'],
          'beforeDrop': before['DropElapsedSec'],
          'windowBefore': bbp_before[0].value,
          'undone': undone, 'vals': vals,
          'windowActive': bbp[0].value,
          'sampleCount': bbp[1].value,
          'hasMetrics': bbp[2].value,
          'timeSec': bbp[3].value,
          'bottomTempF': bbp[4].value,
          'dsRows': bbp[5].value.rowCount
                    if bbp[5].value else 0}
""")
    check('HUNT-471: Undo Drop returns to Roasting and '
          'clears the Drop stamp',
          out['beforeState'] == 'Dropped'
          and out['beforeDrop'] >= 0
          and out['undone'] is True
          and out['vals']['State'] == 'Roasting'
          and out['vals']['Mode'] == 'Roast'
          and out['vals']['DropElapsedSec'] == -1
          and out['vals']['DropTempF'] == 0.0
          and out['vals']['CustomEvent1ElapsedSec'] >= 0,
          out)
    check('HUNT-471: BBP window closed and emptied, '
          'staged metrics preserved',
          out['windowBefore'] is True
          and out['windowActive'] is False
          and out['sampleCount'] == 0
          and out['dsRows'] == 0
          and out['hasMetrics'] is True
          and out['timeSec'] == 123.0
          and out['bottomTempF'] == 210.0, out)
    # simulator seek landing must not reopen the window
    t0 = time.time()
    seeking = tag(B + 'SimSeeking')
    while seeking and time.time() - t0 < 40:
        time.sleep(0.5)
        seeking = tag(B + 'SimSeeking')
    check('HUNT-471: simulator rewind lands, BBP window '
          'stays closed while Roasting',
          seeking is False
          and tag(BBP + 'WindowActive') is False
          and tag(B + 'State') == 'Roasting',
          (seeking, tag(BBP + 'WindowActive')))
    out = probe(FAKE + """
import time as _t; _t.sleep(1.2)
rc.drop()
rc.finish()
s = mk()
rb.save_current_batch(s)
doc = rb.get_batch(7501)
RESULT = {'state': rc.read_members(['State'])['State'],
          'note': s.view.custom.saveNote,
          'saved': doc is not None,
          'dropElapsed': (doc or {}).get('document', {})
                         .get('events', {}).get('drop', {})
                         .get('elapsedSec')
                         if doc else None,
          'customName': str(doc)[:0]}
""")
    check('HUNT-471: re-drop, finish and save land after '
          'Undo Drop', out['state'] == 'Complete'
          and out['saved'] is True, out)
    try:
        P.drain_pending()
    except Exception:
        pass
    time.sleep(1.0)
    acts = press_actions(7501)
    check('HUNT-471: press rows carry the append-only '
          'corrections',
          'Unstamp R67 Slot' in acts
          and 'Unstamp Drop' in acts
          and acts.count('Drop') >= 2, acts)
    # saved Complete workspace: starters pass, arm spent
    out = probe(FAKE + """
s = mk(); s.view.params = {'key': 'Charge',
                           'label': 'Charge',
                           'kind': 'standard'}
rc.dock_press(s)
RESULT = {'state': rc.read_members(['State'])['State'],
          'number': rc.read_members(['BatchNumber'])
                    ['BatchNumber']}
""")
    check('HUNT-472: saved Complete workspace charges '
          'normally (number advances past the saved one)',
          out['state'] == 'Roasting'
          and out['number'] > 7501, out)
    check('HUNT-472: arm stays False after a saved '
          'charge', tag(ARMED) is False, tag(ARMED))
    recover_workspace()

    # ---- HUNT-472 unsaved guard: every starter refuses
    P.psql("INSERT INTO roast_schedule (bean_name, "
           "target_g, note) VALUES ('R67 Sched', 200, '')")
    sched_id = int(P.psql(
        "SELECT id FROM roast_schedule WHERE bean_name "
        "= 'R67 Sched' ORDER BY id DESC LIMIT 1"))
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7502),
                  ('BeanName', 'R67 Unsaved')])
rc.charge(); rc.drop(); rc.finish()
held = rc.unsaved_finished_batch()
results = {}
s = mk(); s.view.params = {'key': 'Charge',
                           'label': 'Charge',
                           'kind': 'standard'}
rc.dock_press(s)
results['dockCharge'] = rc.read_members(
    ['State', 'BatchNumber', 'BeanName'])
s = mk(); s.view.params = {'key': '',
                           'label': 'Reset / New Roast',
                           'kind': 'standard'}
rc.dock_press(s)
results['dockResetLabel'] = rc.read_members(
    ['State', 'BatchNumber'])
s = mk(); rb.new_roast(s)
results['newRoast'] = rc.read_members(
    ['State', 'BatchNumber'])
s = mk(); s.view.custom.selBatchNumber = 1042
rb.roast_again(s)
results['roastAgain'] = rc.read_members(
    ['State', 'BatchNumber', 'BeanName'])
s = mk(); s.view.custom.schedSelId = %d
rb.schedule_roast(s)
results['schedule'] = rc.read_members(
    ['State', 'BatchNumber', 'BeanName'])
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R67 Other',
                          'ChargeWeightG': 180})
results['quickStage'] = rc.read_members(
    ['State', 'BatchNumber', 'BeanName',
     'ChargeWeightG'])
results['stageNote'] = s.view.custom.stageNote
RESULT = {'held': held, 'results': results,
          'saved': rb.get_batch(7502) is not None}
""" % sched_id)
    r = out['results']
    check('HUNT-472: unsaved finished roast is detected',
          out['held'] is not None
          and out['held']['number'] == 7502
          and out['held']['unknown'] is False
          and out['saved'] is False, out['held'])
    check('HUNT-472: dock Charge and label-fallback '
          'Reset refuse, workspace intact',
          r['dockCharge']['State'] == 'Complete'
          and r['dockCharge']['BatchNumber'] == 7502
          and r['dockCharge']['BeanName'] == 'R67 Unsaved'
          and r['dockResetLabel']['State'] == 'Complete'
          and r['dockResetLabel']['BatchNumber'] == 7502, r)
    check('HUNT-472: New Roast, Roast Again and schedule '
          'Roast refuse, workspace intact',
          r['newRoast']['State'] == 'Complete'
          and r['newRoast']['BatchNumber'] == 7502
          and r['roastAgain']['BeanName'] == 'R67 Unsaved'
          and r['schedule']['BeanName'] == 'R67 Unsaved'
          and r['schedule']['BatchNumber'] == 7502, r)
    check('HUNT-472: Quick Stage refuses and says why, '
          'identity untouched',
          r['quickStage']['BeanName'] == 'R67 Unsaved'
          and 'not saved' in r['stageNote'], r)
    check('HUNT-472: refusals arm Discard Unsaved',
          tag(ARMED) is True, tag(ARMED))
    sched_done = P.psql(
        'SELECT done FROM roast_schedule WHERE id = %d'
        % sched_id)
    check('HUNT-472: refused schedule roast leaves the '
          'row unchecked', sched_done in ('f', 'false'),
          sched_done)
    # discard: distinct action, then starters work again
    out = probe(FAKE + """
s = mk()
discarded = rb.discard_unsaved(s)
vals = rc.read_members(['State', 'DropElapsedSec'])
again = rb.discard_unsaved(mk())
RESULT = {'discarded': discarded, 'vals': vals,
          'note': s.view.custom.saveNote,
          'secondDiscard': again}
""")
    check('HUNT-472: Discard Unsaved resets the '
          'workspace once, second press is a no-op',
          out['discarded'] is True
          and out['vals']['State'] == 'Idle'
          and out['vals']['DropElapsedSec'] == -1
          and 'Discarded unsaved batch 7502' in out['note']
          and out['secondDiscard'] is False, out)
    check('HUNT-472: discard disarms',
          tag(ARMED) is False, tag(ARMED))
    # save path disarms too
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7503),
                  ('BeanName', 'R67 Save Arm')])
rc.charge(); rc.drop(); rc.finish()
s = mk(); rb.new_roast(s)
armed = system.tag.readBlocking(
    ['[default]Roastery/DiscardUnsavedArmed'])[0].value
s = mk(); rb.save_current_batch(s)
armed_after = system.tag.readBlocking(
    ['[default]Roastery/DiscardUnsavedArmed'])[0].value
RESULT = {'armed': armed, 'armedAfter': armed_after,
          'saved': rb.get_batch(7503) is not None}
""")
    check('HUNT-472: saving the held roast disarms',
          out['armed'] is True
          and out['armedAfter'] is False
          and out['saved'] is True, out)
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


def ui_checks(browser):
    # Stage an unsaved Complete workspace, armed, then
    # prove the Summary row at 360 dark and 320 light:
    # Discard enabled, Save enabled, same row, no overlap.
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7504),
                  ('BeanName', 'R67 UI Unsaved')])
rc.charge(); rc.drop(); rc.finish()
s = mk(); rb.new_roast(s)
RESULT = {'state': rc.read_members(['State'])['State']}
""")
    check('HUNT-472 UI staging: unsaved Complete held, '
          'armed', tag(B + 'State') == 'Complete'
          and tag(ARMED) is True)
    for w, theme in ((360, 'Dark'), (320, 'Light')):
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', theme)])
        time.sleep(0.4)
        ctx = browser.new_context(
            viewport={'width': w, 'height': 900})
        pg = ctx.new_page()
        try:
            pg.goto(BASE + '/', wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(5000)
            _dismiss(pg)
            pg.wait_for_timeout(1500)
            save = _btn(pg, 'Save Batch')
            disc = _btn(pg, 'Discard Unsaved')
            check('HUNT-472 UI: Save and Discard present '
                  'and enabled at %dpx %s' % (w, theme),
                  save.count() > 0 and disc.count() > 0
                  and save.is_enabled()
                  and disc.is_enabled())
            disc.scroll_into_view_if_needed()
            pg.wait_for_timeout(600)
            sb = save.bounding_box()
            db = disc.bounding_box()
            shot = '%s/r67-summary-discard-%d-%s.png' % (
                SHOTS, w, theme.lower())
            pg.screenshot(path=shot, full_page=False)
            check('HUNT-472 UI: one fixed row, no overlap, '
                  'inside %dpx %s' % (w, theme),
                  sb is not None and db is not None
                  and abs(sb['y'] - db['y']) < 2
                  and sb['x'] + sb['width'] <= db['x'] + 1
                  and db['x'] + db['width'] <= w + 1
                  and sb['height'] >= 40, (sb, db, shot))
        finally:
            ctx.close()
    # Undo Stamp enabled while Dropped, click takes Drop back
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7505),
                  ('BeanName', 'R67 UI Drop')])
rc.charge(); rc.drop()
RESULT = {'state': rc.read_members(['State'])['State']}
""")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    time.sleep(0.4)
    ctx = browser.new_context(
        viewport={'width': 360, 'height': 900})
    pg = ctx.new_page()
    try:
        pg.goto(BASE + '/', wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(5000)
        _dismiss(pg)
        pg.wait_for_timeout(1500)
        undo = _btn(pg, 'Undo Stamp')
        check('HUNT-471 UI: Undo Stamp enabled while '
              'Dropped at 360px dark',
              undo.count() > 0 and undo.is_enabled())
        pg.screenshot(
            path=SHOTS + '/r67-undo-drop-360-dark.png')
        undo.click(timeout=20000)
        t0 = time.time()
        state = None
        while time.time() - t0 < 25:
            state = tag(B + 'State')
            if state == 'Roasting':
                break
            time.sleep(0.6)
        check('HUNT-471 UI: Undo click returns the roast '
              'to Roasting, Drop stamp cleared',
              state == 'Roasting'
              and tag(B + 'DropElapsedSec') == -1, state)
        pg.wait_for_timeout(800)
        pg.screenshot(
            path=SHOTS + '/r67-after-undo-drop-360-dark.png')
    finally:
        ctx.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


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
        (ARMED, False),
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
          'discard disarmed',
          tag(B + 'State') == 'Idle'
          and int(tag(B + 'BatchNumber')) == 1042
          and tag(ARMED) is False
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
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    args=['--no-sandbox'])
                try:
                    ui_checks(browser)
                finally:
                    browser.close()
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
    print('R67 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
