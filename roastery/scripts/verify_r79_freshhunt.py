#!/usr/bin/env python3
"""Round 79 verification. Defect round (Artisan parity
complete, no feature forced): HUNT-568 Quick Stage at
Complete saved-clean staged the next bean onto the
finished batch's workspace (State and saved number
untouched), arming Discard on dock Charge, letting the
Save remedy overwrite the saved identity and settle
stock across beans, letting Undo Finish/Cool/Drop
reopen the saved roast under the staged bean, and
refusing a second Quick Stage back through its own
guard. The fix transitions a saved-clean Complete
workspace to the next roast's Idle workspace before
the staged pairs land, preserving the between-batch
setup Charge from Complete preserves (Fan/Heat
presets, the open BBP window and staged metrics, the
background ghost). HUNT-569: a Fan/Heat stepper preset
at Complete appended a trace row and armed Discard;
it is now a next-roast preset with no trace or dirt.
HUNT-570: reserved_custom_name missed the dock labels
'Reset / New Roast', 'Abort Roast' and 'Confirm
Abort'."""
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
SHOTS = LAB + '/r79-shots'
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
        print('FAIL', name, str(detail)[:700], flush=True)


def src(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def fn_body(text, name):
    m = re.search(r'\ndef %s\(.*?(?=\ndef |\nclass |\Z)'
                  % re.escape(name), text, re.S)
    return m.group(0) if m else ''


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
    "    except:",
    "        import sys as _sys",
    "        res = 'ERR ' + str(_sys.exc_info()[1])",
    "    system.tag.writeBlocking(",
    "        ['[default]R79Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R79Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R79Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R79Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R79Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R79Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R79Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R79Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R79Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R79Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: '
                                   + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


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
    "def ws():\n"
    "    return rc.read_members(\n"
    "        ['State', 'BatchNumber', 'BeanName',\n"
    "         'ChargeWeightG', 'TargetDropTempF',\n"
    "         'FanLevel', 'HeatLevel', 'Origin',\n"
    "         'Farm', 'HarvestYear',\n"
    "         'DropElapsedSec', 'WeightOutG',\n"
    "         'Notes'])\n"
    "def trace_rows():\n"
    "    ds = system.tag.readBlocking(\n"
    "        [rc.EVENTS_LOG])[0].value\n"
    "    if ds is None:\n"
    "        return []\n"
    "    return [(ds.getValueAt(r, 'kind'),\n"
    "             ds.getValueAt(r, 'label'))\n"
    "            for r in range(ds.rowCount)\n"
    "            if ds.getValueAt(r, 'kind') == 'stepper']\n")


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
FINISH_FROM = '[default]Roastery/FinishFromState'


def cleanup_rows():
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    for lo, hi in ((8890, 8899), (1049, 1059)):
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batches WHERE batch_number '
               'BETWEEN %d AND %d' % (lo, hi))
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R79%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R79%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\n"
              "rc.clear_background()\nRESULT = 1\n")
    except Exception:
        pass
    cleanup_rows()
    P.write_tags([(ARMED, False), (ABORT_ARMED, False),
                  (AT_DROP, ''), (LAST_TEMP, 0.0),
                  (FINISH_FROM, ''),
                  (B + 'CustomEvent1Name', ''),
                  (B + 'CustomEvent1Enabled', True),
                  (B + 'CustomEvent2Name', ''),
                  (B + 'CustomEvent2Enabled', True),
                  (B + 'CustomEvent3Name', ''),
                  (B + 'CustomEvent3Enabled', True),
                  (B + 'CustomEvent4Name', ''),
                  (B + 'CustomEvent4Enabled', True),
                  (B + 'PressCaptureMode', 'Group'),
                  (B + 'SeriesCaptureMode', 'Library'),
                  (B + 'SimSeeking', False),
                  (B + 'SimSeekTargetSec', -1),
                  (B + 'State', 'Idle'),
                  (B + 'BatchNumber', 1042),
                  (B + 'BeanName', 'Ethiopia Guji'),
                  (B + 'Origin', ''), (B + 'Farm', ''),
                  (B + 'FanLevel', 5), (B + 'HeatLevel', 5)])
    time.sleep(0.6)


def press_actions(number):
    out = P.psql(
        'SELECT action FROM batch_events '
        'WHERE batch_number = %d '
        'ORDER BY press_counter, id' % number)
    return [x for x in out.splitlines() if x]


def _stock(bean, grams):
    P.psql("INSERT INTO bean_stock (bean_name, stock_g) "
           "VALUES ('%s', %s) ON CONFLICT (bean_name) "
           "DO UPDATE SET stock_g = %s"
           % (bean, grams, grams))


def _grams(bean):
    v = P.psql("SELECT stock_g FROM bean_stock "
               "WHERE bean_name = '%s'" % bean)
    return float(v) if v else None


def _stage_saved(number, bean, charge_w=200.0):
    """A saved roast in Cooling (save lands there, the
    early-save shape), descriptive members staged."""
    return FAKE + """
rc.reset_batch()
rc.clear_background()
rc.write_members([('BatchNumber', %d),
                  ('BeanName', %r),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', %r),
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
                  ('Notes', 'first notes')])
s = mk(); rb.save_current_batch(s)
""" % (number, bean, charge_w)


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
    qs = fn_body(core, 'quick_stage_submit')
    check('HUNT-568 pin: Complete transition before '
          'staged pairs, guard first',
          '_transition_complete_to_next()' in qs
          and qs.index('guard_unsaved_finished')
          < qs.index('_transition_complete_to_next()')
          < qs.index('write_members(pairs)')
          and 'def _transition_complete_to_next' in core)
    tr = fn_body(core, '_transition_complete_to_next')
    check('HUNT-568 pin: transition preserves Fan/Heat, '
          'BBP and ghost (no reset_batch, no clears)',
          'reset_batch()' not in tr
          and '_bbp_clear_all' not in tr
          and 'clear_background' not in tr
          and "'FanLevel'" not in tr
          and "'HeatLevel'" not in tr
          and '_advance_number_if_taken' in tr
          and '_clear_events' in tr
          and 'RESULT_MEMBERS' in tr)
    st = fn_body(core, 'stepper')
    check('HUNT-569 pin: stepper at Complete presets '
          'only, before the trace append',
          "vals['State'] == 'Complete'" in st
          and st.index("vals['State'] == 'Complete'")
          < st.index('append_log'))
    check('HUNT-570 pin: dock labels reserved',
          "'reset / new roast'" in core
          and "'abort roast'" in core
          and "'confirm abort'" in core)
    check('HUNT-568 pin: BBP capture and seek landing '
          'accept Idle',
          "'Idle'" in fn_body(core, '_bbp_capture')
          and "'Idle'" in fn_body(core, 'sim_seek_advance'))


# ------------------------------------------------------------ defects
def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover_workspace()

    # HUNT-568 + 569 main flow: saved-clean Complete,
    # stepper preset, BBP window and ghost staged,
    # Quick Stage a different bean, dock Charge, save.
    _stock('R79 First', 1000)
    _stock('R79 Second', 1000)
    out = probe(_stage_saved(8890, 'R79 First') + """
rc.finish()
doc0 = rb.get_batch(8890)['document']
# ghost + open BBP window with two samples
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON,
     '[default]Roastery/BackgroundLabel'],
    ['[[0, 200], [600, 410]]', 'R79 ghost'])
ds = rc.empty_bbp_dataset()
ds = system.dataset.addRow(ds, [0.0, now, 410.0])
ds = system.dataset.addRow(ds, [60.0, now, 250.0])
system.tag.writeBlocking([rc.BBP_DS], [ds])
rc._bbp_write([('WindowActive', True),
               ('DropMs', float(now.getTime()) - 60000),
               ('SampleCount', 2)])
# HUNT-569 preset at Complete
trace_before = trace_rows()
rc.stepper('FanLevel', 1, 'Fan')
rc.stepper('HeatLevel', 2, 'Heat')
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
preset = {'ws': ws(), 'held': held, 'guard': guard,
          'trace_same': trace_rows() == trace_before}
# HUNT-568 stage the next bean
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R79 Second',
                          'ChargeWeightG': 180.0,
                          'TargetDropTempF': 418.0})
staged = ws()
bbp = rc._bbp_read(['WindowActive', 'SampleCount'])
ghost = rc.background_points()
held2 = rc.unsaved_finished_batch()
# BBP capture keeps accruing at Idle
rc._bbp_capture(240.0, system.date.now(),
                long(system.date.now().getTime()))
bbp_after = rc._bbp_read(['WindowActive',
                          'SampleCount'])
# undo chain cannot reopen the finished roast
undo = rc.unstamp_last_event(mk())
after_undo = ws()
# dock Charge proceeds, no guard arm
s = mk()
s.view.params = {'key': 'Charge', 'label': 'Charge',
                 'kind': 'standard', 'customIndex': 0}
rc.dock_press(s)
charged = ws()
bbp_final = rc._bbp_read(['WindowActive',
                          'HasMetrics'])
doc1 = rb.get_batch(8890)['document']
RESULT = {'preset': preset, 'staged': staged,
          'bbp': bbp, 'bbp_after': bbp_after,
          'ghost': ghost, 'held2': held2,
          'undo': undo, 'after_undo': after_undo,
          'charged': charged, 'bbp_final': bbp_final,
          'doc0_bean': doc0.get('beanName'),
          'doc1_bean': doc1.get('beanName'),
          'doc1_notes': doc1['metadata'].get('Notes'),
          'doc1_trace': doc1.get('fanHeatTrace'),
          'finish_from': rc._finish_from_state()}
""")
    check('HUNT-569: stepper preset at Complete moves '
          'levels, no trace, no dirt, no guard arm',
          out['preset']['ws']['FanLevel'] == 6
          and out['preset']['ws']['HeatLevel'] == 7
          and out['preset']['trace_same'] is True
          and out['preset']['held'] is None
          and out['preset']['guard'] is False
          and tag(ARMED) is False, out['preset'])
    check('HUNT-568: stage at Complete lands Idle on '
          'the next number with the staged bean, '
          'descriptive cleared, results cleared',
          out['staged']['State'] == 'Idle'
          and out['staged']['BatchNumber'] == 8891
          and out['staged']['BeanName'] == 'R79 Second'
          and float(out['staged']['ChargeWeightG']) == 180
          and float(out['staged']['TargetDropTempF']) == 418
          and out['staged']['Origin'] == ''
          and out['staged']['Farm'] == ''
          and out['staged']['HarvestYear'] == 0
          and out['staged']['DropElapsedSec'] == -1
          and float(out['staged']['WeightOutG']) == 0
          and out['staged']['Notes'] == ''
          and out['held2'] is None
          and out['finish_from'] == '', out['staged'])
    check('HUNT-568: Fan/Heat preset, BBP window and '
          'ghost survive the transition; BBP capture '
          'continues at Idle',
          out['staged']['FanLevel'] == 6
          and out['staged']['HeatLevel'] == 7
          and out['bbp']['WindowActive'] is True
          and out['bbp']['SampleCount'] == 2
          and out['bbp_after']['SampleCount'] == 3
          and out['ghost'] == [[0.0, 200.0],
                               [600.0, 410.0]],
          (out['bbp'], out['bbp_after'], out['ghost']))
    check('HUNT-568: Undo after staging cannot reopen '
          'the finished roast',
          out['undo'] is False
          and out['after_undo']['State'] == 'Idle'
          and out['after_undo']['BatchNumber'] == 8891
          and out['after_undo']['BeanName'] == 'R79 Second',
          out['after_undo'])
    check('HUNT-568: dock Charge proceeds roasting the '
          'staged bean at the preset levels, BBP '
          'finalizes, saved batch untouched',
          out['charged']['State'] == 'Roasting'
          and out['charged']['BatchNumber'] == 8891
          and out['charged']['BeanName'] == 'R79 Second'
          and out['charged']['FanLevel'] == 6
          and out['charged']['HeatLevel'] == 7
          and out['bbp_final']['WindowActive'] is False
          and out['bbp_final']['HasMetrics'] is True
          and out['doc1_bean'] == 'R79 First'
          and out['doc1_notes'] == 'first notes'
          and tag(ARMED) is False, out['charged'])
    # finish and save the second roast: stock settles
    # per bean, BBP metrics ride into its document
    out = probe(FAKE + """
now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
s = mk(); r = rb.save_current_batch(s)
rc.finish()
doc = rb.get_batch(8891)['document']
RESULT = {'r': r, 'bean': doc.get('beanName'),
          'bbp': doc.get('bbp'),
          'trace': doc.get('fanHeatTrace')}
""")
    check('HUNT-568: next save deducts the staged bean '
          'only, BBP metrics in its document',
          out['r'] == 8891
          and out['bean'] == 'R79 Second'
          and _grams('R79 First') == 800.0
          and _grams('R79 Second') == 820.0
          and isinstance(out['bbp'], dict)
          and out['bbp'].get('time_sec', 0) > 0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R79%'")
    recover_workspace()

    # Variants: same bean/weight/target, weight-only,
    # target-only, case variant, re-stage.
    out = probe(_stage_saved(8892, 'R79 Same') + """
rc.finish()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R79 Same',
                          'ChargeWeightG': 200.0,
                          'TargetDropTempF': 415.0})
same = ws()
RESULT = {'same': same}
""")
    check('HUNT-568: identical stage at Complete still '
          'transitions, descriptive kept',
          out['same']['State'] == 'Idle'
          and out['same']['BatchNumber'] == 8893
          and out['same']['BeanName'] == 'R79 Same'
          and out['same']['Origin'] == 'Ethiopia'
          and out['same']['HarvestYear'] == 2024,
          out['same'])
    recover_workspace()

    out = probe(_stage_saved(8892, 'R79 Weight') + """
rc.finish()
s = mk()
rc.quick_stage_submit(s, {'ChargeWeightG': 175.0})
weight_only = ws()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R79 WEIGHT',
                          'ChargeWeightG': 175.0})
case_variant = ws()
RESULT = {'weight_only': weight_only,
          'case_variant': case_variant}
""")
    check('HUNT-568: weight-only stage transitions, '
          'bean and descriptive kept',
          out['weight_only']['State'] == 'Idle'
          and out['weight_only']['BatchNumber'] == 8893
          and out['weight_only']['BeanName'] == 'R79 Weight'
          and float(out['weight_only']['ChargeWeightG'])
          == 175
          and out['weight_only']['Origin'] == 'Ethiopia',
          out['weight_only'])
    check('HUNT-568: re-stage at Idle works, case '
          'variant keeps descriptive, number untaken',
          out['case_variant']['State'] == 'Idle'
          and out['case_variant']['BatchNumber'] == 8893
          and out['case_variant']['BeanName']
          == 'R79 WEIGHT'
          and out['case_variant']['Origin'] == 'Ethiopia'
          and out['case_variant']['HarvestYear'] == 2024,
          out['case_variant'])
    recover_workspace()

    out = probe(_stage_saved(8892, 'R79 Target') + """
rc.finish()
s = mk()
rc.quick_stage_submit(s, {'TargetDropTempF': 420.0})
target_only = ws()
# re-stage a different bean from the transitioned
# Idle workspace (the old second-stage trap)
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R79 Other',
                          'ChargeWeightG': 190.0})
restaged = ws()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
try:
    rb.new_roast(mk())
except:
    pass
after_new = ws()
RESULT = {'target_only': target_only,
          'restaged': restaged, 'guard': guard,
          'after_new': after_new}
""")
    check('HUNT-568: target-only stage transitions',
          out['target_only']['State'] == 'Idle'
          and out['target_only']['BatchNumber'] == 8893
          and float(out['target_only']['TargetDropTempF'])
          == 420, out['target_only'])
    check('HUNT-568: second stage back works and '
          'starters are not blocked after staging',
          out['restaged']['BeanName'] == 'R79 Other'
          and out['restaged']['Origin'] == ''
          and out['guard'] is False
          and out['after_new']['State'] == 'Idle'
          and out['after_new']['BatchNumber'] == 8893
          and tag(ARMED) is False,
          (out['restaged'], out['after_new']))
    recover_workspace()

    # Unsaved Complete still refuses (HUNT-472 kept)
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 8892),
                  ('BeanName', 'R79 Unsaved'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R79 Other',
                          'ChargeWeightG': 180.0})
RESULT = {'ws': ws(), 'note': s.view.custom.stageNote}
""")
    check('HUNT-568: unsaved Complete stage still '
          'refused, identity intact, Discard armed',
          out['ws']['State'] == 'Complete'
          and out['ws']['BatchNumber'] == 8892
          and out['ws']['BeanName'] == 'R79 Unsaved'
          and 'not saved' in out['note']
          and tag(ARMED) is True, out)
    recover_workspace()

    # Passive tail then stage; editor + tail then stage
    out = probe(_stage_saved(8892, 'R79 Tail') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.finish()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R79 Tail Next',
                          'ChargeWeightG': 200.0})
doc = rb.get_batch(8892)['document']
RESULT = {'ws': ws(), 'doc_bean': doc.get('beanName')}
""")
    ts = P.psql('SELECT t_offset_sec FROM batch_series '
                'WHERE batch_number = 8892')
    check('HUNT-568: passive tail quietly re-saved, '
          'then stage transitions',
          out['ws']['State'] == 'Idle'
          and out['ws']['BatchNumber'] == 8893
          and out['ws']['BeanName'] == 'R79 Tail Next'
          and out['doc_bean'] == 'R79 Tail'
          and '660' in ts.splitlines()
          and tag(ARMED) is False, (out, ts))
    recover_workspace()

    out = probe(_stage_saved(8892, 'R79 Ed Tail') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [8892])
s = mk(); rb._update_submit(s, {'Notes': 'editor note'})
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R79 Ed Next',
                          'ChargeWeightG': 200.0})
doc = rb.get_batch(8892)['document']
RESULT = {'ws': ws(),
          'notes': doc['metadata'].get('Notes'),
          'doc_bean': doc.get('beanName')}
""")
    ts = P.psql('SELECT t_offset_sec FROM batch_series '
                'WHERE batch_number = 8892')
    check('HUNT-568: editor edit plus tail appends, '
          'editor stands, stage transitions',
          out['ws']['State'] == 'Idle'
          and out['ws']['BeanName'] == 'R79 Ed Next'
          and out['notes'] == 'editor note'
          and out['doc_bean'] == 'R79 Ed Tail'
          and '660' in ts.splitlines()
          and tag(ARMED) is False, (out, ts))
    recover_workspace()

    # HUNT-569 Cooling stepper still traces and arms,
    # forth and back included (HUNT-556 kept)
    out = probe(_stage_saved(8892, 'R79 Cooling') + """
trace_before = trace_rows()
rc.stepper('FanLevel', 1, 'Fan')
rc.stepper('FanLevel', -1, 'Fan')
rc.finish()
held = rc.unsaved_finished_batch()
RESULT = {'held': held,
          'trace_grew': len(trace_rows())
          - len(trace_before),
          'fan': ws()['FanLevel']}
""")
    check('HUNT-569: Cooling stepper forth-and-back '
          'still traces and reads dirty',
          out['fan'] == 5 and out['trace_grew'] == 2
          and out['held'] and out['held'].get('dirty')
          and not out['held'].get('tailOnly'), out)
    recover_workspace()

    # HUNT-569 Idle preset carries into the roast with
    # no trace row in the saved document
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 8892),
                  ('BeanName', 'R79 Idle Preset'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library')])
rc.stepper('FanLevel', 1, 'Fan')
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
rc.finish()
doc = rb.get_batch(8892)['document']
RESULT = {'fan': ws()['FanLevel'],
          'trace': doc.get('fanHeatTrace')}
""")
    check('HUNT-569: Idle preset carries into roast, '
          'no preset trace in saved document',
          out['fan'] == 6
          and not [e for e in (out['trace'] or [])
                   if e.get('label') == 'Fan'], out)
    recover_workspace()

    # HUNT-570 reserved dock labels
    out = probe(FAKE + """
labels = sorted(rc.DOCK_LABEL_KEYS.keys())
RESULT = {
    'dock_labels': labels,
    'all_reserved': [rc.reserved_custom_name(x)
                     for x in labels],
    'reset_new': rc.reserved_custom_name(
        'Reset / New Roast'),
    'abort_roast': rc.reserved_custom_name(
        ' abort roast '),
    'confirm_abort': rc.reserved_custom_name(
        'CONFIRM ABORT'),
    'free': rc.reserved_custom_name('Airflow')}
""")
    check('HUNT-570: every dock label and the Abort '
          'pair are reserved, free names stay free',
          all(out['all_reserved'])
          and out['reset_new'] is True
          and out['abort_roast'] is True
          and out['confirm_abort'] is True
          and out['free'] is False, out)
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 8892),
                  ('BeanName', 'R79 Reserved'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('CustomEvent1Name', 'Abort Roast'),
                  ('CustomEvent1Enabled', True)])
rc.charge()
stamped = rc.stamp_custom(1)
err = ''
try:
    rc.validate_backup_settings(
        {'CustomEvent1Name': 'Reset / New Roast'})
except ValueError as e:
    err = str(e)
settings = rc.backup_settings()
RESULT = {'stamped': stamped, 'err': err,
          'in_backup': 'CustomEvent1Name' in settings}
""")
    actions = press_actions(8892)
    check('HUNT-570: reserved dock label presses '
          'namespaced, backup refuses and omits it',
          out['stamped'] is True
          and 'Custom: Abort Roast' in actions
          and 'Abort Roast' not in actions
          and 'reserved' in out['err']
          and out['in_backup'] is False,
          (actions, out))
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
                    '.psc-roast-controldock'),
                  rightDock: !!b.closest(
                    '.docked-view-right'),
                  formPath: (b.closest(
                    '[data-component-path]') || {})
                    .getAttribute
                    ? b.closest('[data-component-path]')
                        .getAttribute(
                          'data-component-path')
                    : null});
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


def _dock_overlaps(btns):
    dock = [b for b in btns if b['dock'] and b['t']]
    bad = []
    for i in range(len(dock)):
        for j in range(i + 1, len(dock)):
            a, b = dock[i], dock[j]
            if (a['x'] < b['x'] + b['w'] - 1
                    and b['x'] < a['x'] + a['w'] - 1
                    and a['y'] < b['y'] + b['h'] - 1
                    and b['y'] < a['y'] + a['h'] - 1):
                bad.append((a['t'], b['t']))
    return bad


def ui_stage_at_complete(pw, width, theme, number, shot):
    probe(_stage_saved(number, 'R79 UI First') + """
rc.finish()
RESULT = rc.read_members(['State'])['State']
""")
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
        btns = _buttons(pg)
        stage = [b for b in btns if b['t'] == 'Stage'
                 and not b['rightDock']
                 and not b['disabled']]
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-568 UI %s: Stage offered at '
              'Complete saved-clean, dock no overlap'
              % shot,
              tag(B + 'State') == 'Complete'
              and len(stage) == 1
              and not _dock_overlaps(btns),
              (stage, _dock_overlaps(btns)))
        if stage:
            _click_path(pg, stage[0])
        body = pg.evaluate("() => document.body.innerText")
        fields = pg.locator(
            '.docked-view-right '
            "[data-component='ia.input.form'] "
            'input.ia_form__field, '
            '.docked-view-right '
            "[data-component='ia.input.form'] "
            'textarea.ia_form__field')
        check('HUNT-568 UI %s: Quick Stage dock opens '
              'with three fields' % shot,
              'Stage Next Roast' in body
              and fields.count() == 3, fields.count())
        for idx, value in enumerate(
                ('R79 UI Second', '185', '419')):
            fields.nth(idx).fill(value)
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-dock.png', full_page=True)
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        btns = _buttons(pg)
        submit = [b for b in btns if b['t'] == 'Stage'
                  and b['rightDock']
                  and not b['disabled']]
        check('HUNT-568 UI %s: dock fits width, submit '
              'by component path' % shot,
              overflow <= width and len(submit) == 1,
              (overflow, submit))
        if submit:
            # The form's own submit button carries no
            # component path of its own; drive it as
            # the Stage button inside the QuickStageForm
            # component, addressed by that path.
            pg.locator(
                '[data-component-path="%s"] button'
                % submit[0]['formPath']).filter(
                    has_text='Stage').first.click(
                        timeout=20000)
            pg.wait_for_timeout(2200)
        btns = _buttons(pg)
        charge = [b for b in btns if b['dock']
                  and b['t'] == 'Charge'
                  and not b['disabled']]
        discard = [b for b in btns
                   if b['t'] == 'Discard Unsaved'
                   and not b['disabled']]
        body = pg.evaluate("() => document.body.innerText")
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-staged.png', full_page=True)
        check('HUNT-568 UI %s: submit lands Idle next '
              'number staged bean, Charge offered, no '
              'Discard, no overlap' % shot,
              tag(B + 'State') == 'Idle'
              and int(tag(B + 'BatchNumber')) == number + 1
              and tag(B + 'BeanName') == 'R79 UI Second'
              and float(tag(B + 'ChargeWeightG')) == 185
              and 'R79 UI Second' in body
              and len(charge) == 1 and not discard
              and tag(ARMED) is False
              and not _dock_overlaps(btns),
              (tag(B + 'State'), tag(B + 'BatchNumber'),
               charge, discard, _dock_overlaps(btns)))
        if charge:
            _click_path(pg, charge[0])
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-charged.png', full_page=True)
        check('HUNT-568 UI %s: Charge roasts the staged '
              'bean, saved batch keeps its bean' % shot,
              tag(B + 'State') == 'Roasting'
              and int(tag(B + 'BatchNumber')) == number + 1
              and tag(B + 'BeanName') == 'R79 UI Second'
              and P.psql(
                  'SELECT bean_name FROM batches WHERE '
                  'batch_number = %d' % number)
              == 'R79 UI First'
              and tag(ARMED) is False,
              (tag(B + 'State'), tag(B + 'BeanName')))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_stage_at_complete(pw, 360, 'Dark', 8894,
                             'r79-stage-complete-360-dark')
        ui_stage_at_complete(pw, 320, 'Light', 8896,
                             'r79-stage-complete-320-light')


# ------------------------------------------------------------ restore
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
        (B + 'SeriesCaptureMode', 'Library'),
        (B + 'BatchNumber', 1042),
        (B + 'BeanName', 'Ethiopia Guji'),
        (B + 'ActiveSource', 'Simulated'),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5),
        ('[default]Roastery/SelectedBatchNumber', 1042),
        ('[default]Roastery/RoastAgainSource', 0),
        ('[default]Roastery/RoastAgainOutcome', ''),
        (ARMED, False), (ABORT_ARMED, False),
        (AT_DROP, ''), (LAST_TEMP, 0.0),
        (FINISH_FROM, ''),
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
          and tag(FINISH_FROM) == ''
          and tag(B + 'RoRDeltaSpanSec') == 20
          and tag(B + 'AucBegin') == 'TP'
          and tag(B + 'ChargeWeightG') == 200.0
          and tag(B + 'HarvestYear') == 2025
          and tag(B + 'RoasterHeating') == 0
          and tag(B + 'SimSeeking') is False
          and tag(B + 'PressCaptureMode') == 'Group'
          and tag(B + 'SeriesCaptureMode') == 'Library'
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
                  traceback.format_exc()[-700:])
            recover_workspace()
        try:
            ui_checks()
        except Exception:
            import traceback
            check('ui section completed without an '
                  'escape', False,
                  traceback.format_exc()[-700:])
            recover_workspace()
    finally:
        probe_teardown()
    try:
        restore_baseline()
        final_checks()
    except Exception:
        import traceback
        check('restore and final checks completed '
              'without an escape', False,
              traceback.format_exc()[-700:])
    print('R79 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
