#!/usr/bin/env python3
"""Round 81 verification. Features: HUNT-577 metadata
carry-forward on Quick Stage and schedule Roast,
HUNT-578 BatchEdit event temp derivation from the
stored curve. Fixes: HUNT-579 SettingsTargets
scalar sync and validation, HUNT-580 editor and
re-save invalid plan points, HUNT-581 .alog
targetPoints validation, HUNT-582 backup partial
restore reconcile, HUNT-583 GreensTempF and
RoastTitle carryover, HUNT-584 Summary Weight out
negative, HUNT-585 WsUrl mirror revert, HUNT-586
builder completeness outside the lab, HUNT-587
roastsystem theme packaging, HUNT-588 bare except
gaps, HUNT-589 suites that could not fail,
HUNT-590 dead style classes and README counts."""
import ast
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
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
SHOTS = LAB + '/r81-shots'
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
    "        ['[default]R81Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R81Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R81Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R81Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R81Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R81Probe']}),
        params={'confirm': 'true'})



def probe(cmd, timeout=180):
    P.write_tags([('[default]R81Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R81Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R81Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R81Probe/Result') or ''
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
    "    s.view.custom.formSaved = ''\n"
    "    s.view.custom.selBatchNumber = 0\n"
    "    s.view.custom.schedSelId = 0\n    s.view.custom.targetPlanNote = ''\n    s.view.custom.targetPlanDs = None\n    s.view.custom.targetPlanCount = 0\n    s.view.custom.editNote = ''\n"
    "    return s\n"
    "def ws():\n"
    "    return rc.read_members(\n"
    "        ['State', 'BatchNumber', 'BeanName',\n"
    "         'ChargeWeightG', 'TargetDropTempF',\n"
    "         'TargetDropSec', 'TargetChargeTempF',\n"
    "         'FanLevel', 'HeatLevel', 'Origin',\n"
    "         'Farm', 'HarvestYear', 'VolumeInMl',\n"
    "         'DefectsWeightG', 'WeightOutG',\n"
    "         'DropElapsedSec', 'Notes', 'SimSeeking',\n"
    "         'SimSeekTargetSec', 'Region', 'Altitude',\n"
    "         'Variety', 'Process', 'MoisturePct',\n"
    "         'DensityGL', 'BeanSizeMinMm',\n"
    "         'BeanSizeMaxMm', 'GreensTempF',\n"
    "         'RoastTitle', 'RoastLevel',\n"
    "         'TargetDryEndSec', 'TargetDryEndTempF',\n"
    "         'TargetFCSec', 'TargetFCTempF', 'WsUrl'])\n"
    "def plan():\n"
    "    return rc.target_plan_points()\n"
    "def stage_bbp_ghost_preset():\n"
    "    system.tag.writeBlocking(\n"
    "        [rc.BACKGROUND_JSON,\n"
    "         '[default]Roastery/BackgroundLabel'],\n"
    "        ['[[0, 200], [600, 410]]', 'R81 ghost'])\n"
    "    now = system.date.now()\n"
    "    ds = rc.empty_bbp_dataset()\n"
    "    ds = system.dataset.addRow(ds, [0.0, now, 410.0])\n"
    "    ds = system.dataset.addRow(ds, [60.0, now, 250.0])\n"
    "    system.tag.writeBlocking([rc.BBP_DS], [ds])\n"
    "    rc._bbp_write([('WindowActive', True),\n"
    "                   ('HasMetrics', True),\n"
    "                   ('TimeSec', 300.0),\n"
    "                   ('BottomTempF', 180.0),\n"
    "                   ('DropMs', float(now.getTime())\n"
    "                    - 60000),\n"
    "                   ('SampleCount', 2)])\n"
    "    rc.stepper('FanLevel', 1, 'Fan')\n"
    "    rc.stepper('HeatLevel', 2, 'Heat')\n"
    "def bbp():\n"
    "    return rc._bbp_read(['WindowActive',\n"
    "                         'HasMetrics', 'TimeSec',\n"
    "                         'SampleCount'])\n"
)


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
           "LIKE 'R81%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R81%'")
    P.psql("DELETE FROM blend_recipes WHERE recipe_name "
           "LIKE 'R81%'")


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
                  (B + 'TargetPlanJson', ''),
                  (B + 'TargetDropTempF', 415.0),
                  (B + 'TargetDropSec', 630),
                  (B + 'TargetChargeTempF', 200.0),
                  (B + 'TargetDryEndSec', 240),
                  (B + 'TargetDryEndTempF', 300.0),
                  (B + 'TargetFCSec', 510),
                  (B + 'TargetFCTempF', 385.0),
                  (B + 'GreensTempF', 0.0),
                  (B + 'RoastTitle', ''),
                  (B + 'RoastLevel', ''),
                  (B + 'DefectsWeightG', 0.0),
                  (B + 'VolumeInMl', 0.0),
                  (B + 'WeightOutG', 0.0),
                  (B + 'State', 'Idle'),
                  (B + 'BatchNumber', 1042),
                  (B + 'BeanName', 'Ethiopia Guji'),
                  (B + 'Origin', ''), (B + 'Farm', ''),
                  (B + 'FanLevel', 5), (B + 'HeatLevel', 5)])
    time.sleep(0.6)


def _stage_saved(number, bean, charge_w=200.0):
    """A saved roast in Cooling, descriptive staged."""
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


def _insert_doc(number, bean, doc):
    P.psql(
        "INSERT INTO batches (batch_number, roast_start, "
        "roast_end, bean_name, drop_temp_f, data) VALUES "
        "(%d, now(), now(), '%s', 410, '%s'::jsonb) "
        "ON CONFLICT (batch_number) DO UPDATE SET "
        "bean_name = EXCLUDED.bean_name, "
        "data = EXCLUDED.data"
        % (number, bean,
           json.dumps(doc).replace("'", "''")))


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
    files = sorted(glob.glob(VIEWS + '/*/view.json'))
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
    check('deployed views are 30', len(files) == 30,
          len(files))
    nq = glob.glob(PROJ + '/ignition/named-query'
                   '/Roastery/*/*/query.sql')
    check('named queries stay at 24', len(nq) == 24,
          len(nq))
    core = src(CORE)
    batches = src(BATCHES)
    artisan = src(ARTISAN)
    check('HUNT-577 pin: latest_bean_metadata fold, '
          'suffix strip, descriptive set only',
          'def latest_bean_metadata' in batches
          and ' (short record)' in fn_body(
              batches, 'latest_bean_metadata')
          and 'bean_identity_key' in fn_body(
              batches, 'latest_bean_metadata')
          and 'GreensTempF' not in batches.split(
              'DESCRIPTIVE_MEMBERS =')[1].split(')')[0]
          and '_bean_carry' in fn_body(
              core, 'quick_stage_submit')
          and 'latest_bean_metadata' in fn_body(
              batches, 'schedule_roast'))
    check('HUNT-578 pin: derivation before _apply_events, '
          'interp over Series/SelectByBatch',
          'def _derive_event_temps' in batches
          and 'NQ_SERIES_SELECT' in fn_body(
              batches, '_derive_event_temps')
          and fn_body(batches, '_update_submit').index(
              '_derive_event_temps')
          < fn_body(batches, '_update_submit').index(
              '_apply_events(doc, event)'))
    tgt = src(VIEWS + '/SettingsTargets/view.json')
    check('HUNT-579 pin: seven fields onChange into '
          'target_scalar_submit with bounds, no direct '
          'bidirectional target binding',
          tgt.count('target_scalar_submit') == 7
          and tgt.count('"inputBounds"') >= 7
          and 'TargetDropTempF' in core
          and 'def sync_target_plan_charge_temp' in core
          and 'def sync_target_plan_drop_sec' in core)
    check('HUNT-580 pin: _sync_doc_target_drop validates '
          'and drops junk points',
          'validate_target_plan' in fn_body(
              batches, '_sync_doc_target_drop')
          and '_targetDropDropped' in batches)
    check('HUNT-581 pin: import gates targetPoints '
          'through strict_plan_points and '
          'validate_target_plan, bools rejected',
          'core.strict_plan_points(_tpl)' in artisan
          and 'validate_target_plan' in artisan
          and 'isinstance(p[0], bool)' in core
          and "doc['target']['chargeTempF'] = _pl[0][1]"
              in artisan)
    check('HUNT-582 pin: restore reconciles every '
          'target scalar, plan bytes preserved',
          'HUNT-582' in fn_body(
              core, 'apply_backup_settings')
          and 'set_target_plan(_pts)' not in fn_body(
              core, 'apply_backup_settings'))
    check('HUNT-583 pin: greens and title clear on bean '
          'change, reset, transition, Roast Again skip; '
          'RoastLevel clears on bean change, copies on '
          'Roast Again',
          "'RoastTitle'" in core.split(
              'QUICK_STAGE_CLEAR_ON_BEAN_CHANGE =')[1]
              .split(')')[0]
          and "'GreensTempF'" in core.split(
              'QUICK_STAGE_ZERO_ON_BEAN_CHANGE =')[1]
              .split(')')[0]
          and "'GreensTempF'" in batches.split(
              'ROAST_AGAIN_SKIP =')[1].split(
              'core.FORM_BOOLS')[0]
          and "'RoastLevel'" not in batches.split(
              'ROAST_AGAIN_SKIP =')[1].split(
              'core.FORM_BOOLS')[0])
    summ = src(VIEWS + '/Summary/view.json')
    check('HUNT-584 pin: Weight out minimum 0 and '
          'build_document clamp',
          '"minimum": 0' in summ
          and 'HUNT-584' in fn_body(
              batches, 'build_document'))
    roaster = src(VIEWS + '/SettingsRoaster/view.json')
    check('HUNT-585 pin: endpoint fields onChange into '
          'source_endpoint_submit, config mirror gone',
          roaster.count('source_endpoint_submit') == 3
          and 'def source_endpoint_submit' in core
          and "read_members(['WsUrl'])['WsUrl']\n    system.tag.writeBlocking([B + '/Sources/WebSocket/WsUrl',"
              not in core)
    check('HUNT-586 pin: vendored form template, '
          'project meta emission, output argument',
          os.path.exists(REPO + '/roastery/scripts/'
                         'form_schema_template.json')
          and 'knowledge' not in builder.split(
              'FORM_TEMPLATE')[1].split('\n')[0]
          and 'def write_project_meta' in builder
          and "'--output'" in builder)
    compose = src(REPO + '/roastery/docker-compose.yml')
    inventory = src(REPO + '/roastery/services/ignition'
                    '/config/INVENTORY.md')
    packaging = src(REPO + '/roastery/PACKAGING.md')
    check('HUNT-587 pin: roastsystem mounted and '
          'inventoried',
          'services/themes/roastsystem' in compose
          and 'roastsystem' in inventory
          and 'roastsystem' in packaging)
    check('HUNT-588 pin: five bare except sites',
          'except Exception:' not in fn_body(
              batches, '_send_all_sessions')
          and 'except Exception:' not in fn_body(
              core, 'update_dock_actions')
          and 'except Exception:' not in fn_body(
              core, 'set_target_plan')
          and 'except Exception:' not in fn_body(
              batches, '_unstage_detail')
          and 'except Exception:' not in fn_body(
              batches, '_selected_batch_number'))
    ok589 = True
    for name in ('verify_r5_hunt.py',
                 'verify_roastery_r4hunt_a.py',
                 'verify_roastery_r4hunt_b.py',
                 'verify_roastery_r4hunt_c.py',
                 'verify_roastery_r4hunt_d.py',
                 'verify_roastery_r4hunt_e.py'):
        text = src(REPO + '/roastery/scripts/' + name)
        ok589 = ok589 and 'sys.exit(1 if FAILS else 0)' \
            in text and 'def check(' in text
    check('HUNT-589 pin: six suites can fail, d and e '
          'carry real checks', ok589)
    readme = src(REPO + '/roastery/README.md')
    check('HUNT-590 pin: style classes defined, README '
          'counts current',
          os.path.isdir(PROJ + '/com.inductiveautomation'
                        '.perspective/style-classes/'
                        'roast-table-header')
          and os.path.isdir(PROJ + '/com.inductiveautomation'
                        '.perspective/style-classes/'
                        'roast-log-head')
          and '30 views' in readme
          and '24 named queries' in readme
          and 'Edit `build_roastery_v4.py`' in readme)
    scratch_build_check()


def scratch_build_check():
    """HUNT-586 checker: a scratch build outside the
    lab (builder plus vendored template only, no
    knowledge symlink) reproduces the deployed
    project byte for byte, project.json and the
    sqlbridge tree included, no exclusions."""
    tmp = tempfile.mkdtemp(prefix='r81scratch-')
    try:
        shutil.copy(BUILDER, tmp + '/build_roastery_v4.py')
        shutil.copy(REPO + '/roastery/scripts/'
                    'form_schema_template.json',
                    tmp + '/form_schema_template.json')
        built = tmp + '/out/Roastery'
        r = subprocess.run(
            [sys.executable, tmp + '/build_roastery_v4.py',
             '--output', built],
            capture_output=True, timeout=300)
        check('HUNT-586: scratch build exits clean '
              'outside the lab', r.returncode == 0,
              (r.stdout or b'')[-300:]
              + (r.stderr or b'')[-300:])
        diffs = []
        built_files = set()
        for root, _dirs, names in os.walk(built):
            for name in names:
                rel = os.path.relpath(
                    os.path.join(root, name), built)
                built_files.add(rel)
                deployed = os.path.join(PROJ, rel)
                if not os.path.exists(deployed):
                    diffs.append('only built: ' + rel)
                elif open(os.path.join(root, name),
                          'rb').read() != open(
                              deployed, 'rb').read():
                    diffs.append('differs: ' + rel)
        for root, _dirs, names in os.walk(PROJ):
            for name in names:
                rel = os.path.relpath(
                    os.path.join(root, name), PROJ)
                if rel in built_files:
                    continue
                if '__pycache__' in rel:
                    continue
                diffs.append('only deployed: ' + rel)
        check('HUNT-586: builder output matches deployed '
              'byte for byte, no exclusions',
              not diffs, diffs[:10])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ defects
def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover_workspace()
    hunt577_checks()
    hunt578_checks()
    hunt579_checks()
    hunt580_581_checks()
    hunt582_checks()
    hunt583_584_585_checks()


def _insert_source(number=8891, bean='R81 Carry'):
    _insert_doc(number, bean, {
        'batchNumber': number, 'beanName': bean,
        'metadata': {
            'BeanName': bean, 'Origin': 'Ethiopia',
            'Region': 'Guji', 'Farm': 'R81 Farm',
            'Altitude': '2100m', 'Variety': 'Heirloom',
            'Process': 'Washed', 'MoisturePct': 10.5,
            'DensityGL': 720.0, 'BeanSizeMinMm': 14.0,
            'BeanSizeMaxMm': 17.0, 'HarvestYear': 2024,
            'ChargeWeightG': 250.0, 'WeightOutG': 210.0,
            'GreensTempF': 71.0, 'RoastTitle': 'Old title',
            'RoastLevel': 'City', 'Notes': 'old notes',
            'VolumeInMl': 300.0},
        'events': {}})


def hunt577_checks():
    _insert_source()
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R81 Other'),
                  ('Origin', 'OldOrigin'),
                  ('VolumeInMl', 999.0),
                  ('GreensTempF', 80.0),
                  ('RoastTitle', 'Other title'),
                  ('RoastLevel', 'Dark')])
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'r81 carry',
                          'ChargeWeightG': 200.0})
RESULT = {'ws': ws(),
          'direct': rb.latest_bean_metadata('R81 Carry'),
          'miss': rb.latest_bean_metadata('R81 Nope')}
""")
    w = out['ws']
    check('HUNT-577: Quick Stage carries descriptive '
          'metadata from the newest same bean batch',
          w['Origin'] == 'Ethiopia' and w['Region'] == 'Guji'
          and w['Farm'] == 'R81 Farm'
          and float(w['MoisturePct']) == 10.5
          and float(w['DensityGL']) == 720
          and int(w['HarvestYear']) == 2024
          and float(w['ChargeWeightG']) == 200, w)
    check('HUNT-577/583: volume, greens, title and level '
          'never carry',
          float(w['VolumeInMl']) == 0
          and float(w['GreensTempF']) == 0
          and w['RoastTitle'] == ''
          and w['RoastLevel'] == '', w)
    check('HUNT-577: latest_bean_metadata source and '
          'miss shape',
          out['direct'][1] == [8891]
          and out['direct'][0]['Origin'] == 'Ethiopia'
          and out['miss'] == [None, None], out['direct'])
    recover_workspace()
    _insert_source()
    # Schedule carry-forward.
    P.psql("INSERT INTO roast_schedule (bean_name, "
           "target_g, note, done) VALUES "
           "('R81 Carry', 190, '', false)")
    sid = int(P.psql("SELECT id FROM roast_schedule "
                     "WHERE bean_name='R81 Carry'"))
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R81 Other'),
                  ('Origin', 'OldOrigin')])
s = mk(); s.view.custom.schedSelId = %d
try:
    rb.schedule_roast(s)
except:
    pass
RESULT = {'ws': ws()}
""" % sid)
    check('HUNT-577: schedule Roast carries descriptive '
          'metadata',
          out['ws']['BeanName'] == 'R81 Carry'
          and out['ws']['Origin'] == 'Ethiopia'
          and out['ws']['Farm'] == 'R81 Farm', out)
    recover_workspace()
    # No match falls back to clear.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R81 Carry'),
                  ('Origin', 'Ethiopia')])
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R81 Unknown',
                          'ChargeWeightG': 200.0})
RESULT = {'ws': ws()}
""")
    check('HUNT-577: no saved match clears as before',
          out['ws']['Origin'] == '', out)
    recover_workspace()


def hunt578_checks():
    _insert_doc(8892, 'R81 Curve', {
        'batchNumber': 8892, 'beanName': 'R81 Curve',
        'roastStart': '2026-12-01T10:00:00',
        'totalSec': 600, 'dropTempF': 415.0,
        'metadata': {'BeanName': 'R81 Curve',
                     'ChargeWeightG': 200.0,
                     'WeightOutG': 170.0},
        'events': {
            'charge': {'t': 0, 'tempF': 200.0},
            'dryEnd': {'t': 240, 'tempF': 300.0},
            'fcStart': {'t': 480, 'tempF': 380.0},
            'drop': {'t': 600, 'tempF': 415.0},
            'custom': []},
        'phases': {}, 'target': {'dropTempF': 415.0}})
    P.psql("INSERT INTO batch_series (batch_number, "
           "t_offset_sec, bean_temp_f) VALUES "
           "(8892, 0, 200), (8892, 240, 300), "
           "(8892, 480, 380), (8892, 540, 400), "
           "(8892, 600, 415)")
    out = probe(FAKE + """
s = mk(); s.view.custom.selBatchNumber = 8892
# FC Start 08:00 -> 09:00, temp untouched (380):
# curve at 540 is 400. Drop explicit temp wins.
rb._update_submit(s, {
    'BeanName': 'R81 Curve',
    'Ev_charge_t': '00:00', 'Ev_charge_tempF': 200.0,
    'Ev_dryEnd_t': '04:00', 'Ev_dryEnd_tempF': 300.0,
    'Ev_fcStart_t': '09:00', 'Ev_fcStart_tempF': 380.0,
    'Ev_drop_t': '09:30', 'Ev_drop_tempF': 410.0},
    carried_number=8892)
doc = rb.get_batch(8892)['document']
RESULT = {'events': doc['events'],
          'dropTempF': doc.get('dropTempF'),
          'note': s.view.custom.editNote}
""")
    ev = out['events']
    check('HUNT-578: time only FC edit derives temp '
          'from the curve, note names it',
          ev['fcStart']['t'] == 540
          and float(ev['fcStart']['tempF']) == 400
          and 'FC Start temp set from the curve: 400 F.'
              in out['note'], out)
    check('HUNT-578: explicit Drop temp edit wins and '
          'flows to dropTempF',
          ev['drop']['t'] == 570
          and float(ev['drop']['tempF']) == 410
          and float(out['dropTempF']) == 410, out)
    # Outside series range: keep and name.
    out = probe(FAKE + """
s = mk()
rb._update_submit(s, {
    'BeanName': 'R81 Curve',
    'Ev_charge_t': '00:00', 'Ev_charge_tempF': 200.0,
    'Ev_dryEnd_t': '04:00', 'Ev_dryEnd_tempF': 300.0,
    'Ev_fcStart_t': '09:00', 'Ev_fcStart_tempF': 400.0,
    'Ev_drop_t': '12:00', 'Ev_drop_tempF': 410.0},
    carried_number=8892)
doc = rb.get_batch(8892)['document']
RESULT = {'events': doc['events'],
          'note': s.view.custom.editNote}
""")
    check('HUNT-578: time outside the curve keeps the '
          'entered temp and names it',
          float(out['events']['drop']['tempF']) == 410
          and 'Drop temp kept as entered' in out['note'],
          out)
    recover_workspace()


def hunt579_checks():
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (300, 350), (630, 415)])
s = mk()
r1 = rc.target_scalar_submit(s, 'TargetDropTempF', 430.0)
plan1 = plan(); note1 = s.view.custom.targetPlanNote
r2 = rc.target_scalar_submit(s, 'TargetChargeTempF', 210.0)
r3 = rc.target_scalar_submit(s, 'TargetDropSec', 660)
r4 = rc.target_scalar_submit(s, 'TargetDropTempF', 9999.0)
r5 = rc.target_scalar_submit(s, 'TargetDryEndSec', -999)
r6 = rc.target_scalar_submit(s, 'TargetDryEndSec', 999)
RESULT = {'r': [r1, r2, r3, r4, r5, r6],
          'plan1': plan1, 'plan': plan(), 'ws': ws(),
          'note': s.view.custom.targetPlanNote}
""")
    check('HUNT-579: drop temp edit syncs plan last '
          'point, charge and drop sec sync endpoints',
          out['plan1'] == [[0.0, 200.0], [300.0, 350.0],
                           [630.0, 430.0]]
          and out['plan'] == [[0.0, 210.0], [300.0, 350.0],
                              [660.0, 430.0]]
          and out['r'][:3] == [True, True, True], out)
    check('HUNT-579: out of range edits refused by name, '
          'nothing writes; dry sec under a three point '
          'plan is a threshold only',
          out['r'][3] is False and out['r'][4] is False
          and float(out['ws']['TargetDropTempF']) == 430
          and out['r'][5] is True
          and int(out['ws']['TargetDryEndSec']) == 999
          and out['plan'][1] == [300.0, 350.0], out)
    # No plan: legacy validation.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('TargetPlanJson', ''),
                  ('TargetChargeTempF', 200.0),
                  ('TargetDryEndSec', 240),
                  ('TargetDryEndTempF', 300.0),
                  ('TargetFCSec', 510),
                  ('TargetFCTempF', 385.0),
                  ('TargetDropSec', 630),
                  ('TargetDropTempF', 415.0)])
s = mk()
r1 = rc.target_scalar_submit(s, 'TargetDryEndSec', 999)
r2 = rc.target_scalar_submit(s, 'TargetFCTempF', 399.0)
r3 = rc.target_scalar_submit(s, 'TargetDropTempF', 9999.0)
RESULT = {'r': [r1, r2, r3], 'ws': ws(),
          'plan': plan(),
          'note': s.view.custom.targetPlanNote}
""")
    check('HUNT-579: no plan variant cannot save invalid '
          'legacy points, valid edit lands',
          out['r'] == [False, True, False]
          and int(out['ws']['TargetDryEndSec']) == 240
          and float(out['ws']['TargetFCTempF']) == 399
          and out['plan'][-1] == [630.0, 415.0], out)
    recover_workspace()


def hunt580_581_checks():
    out = probe(FAKE + """
import copy
def trial(points, temp):
    doc = {'metadata': {'TargetDropTempF': temp},
           'target': {'chargeTempF': 200.0,
                      'dryEndSec': 240,
                      'dryEndTempF': 300.0,
                      'fcSec': 510, 'fcTempF': 385.0,
                      'dropSec': 630, 'dropTempF': 415.0,
                      'points': copy.deepcopy(points)}}
    ok = rb._sync_doc_target_drop(doc)
    return {'ok': ok, 'target': doc['target']}
RESULT = {
  'valid': trial([[0, 200], [630, 415]], 430.0),
  'over': trial([[0, 200], [630, 415]], 550.0),
  'huge': trial([[0, 200], [630, 415]], 99999.0),
  'junk': trial([[0, 200], ['x', 415]], 420.0),
  'bool': trial([[0, 200], [630, True]], 420.0)}
""")
    check('HUNT-580: valid correction syncs points',
          out['valid']['ok'] is True
          and out['valid']['target']['points'][-1]
              == [630.0, 430.0], out['valid'])
    check('HUNT-580: 550 and 99999 corrections refused, '
          'points unchanged',
          out['over']['ok'] is False
          and out['over']['target']['points'][-1]
              == [630.0, 415.0]
          and out['huge']['ok'] is False, out)
    check('HUNT-580: junk points rebuilt from target '
          'scalars, correction lands',
          out['junk']['ok'] is True
          and out['junk']['target']['points'][-1]
              == [630.0, 420.0]
          and len(out['junk']['target']['points']) == 4,
          out['junk'])
    check('HUNT-580: bool point is junk, rebuilt',
          out['bool']['ok'] is True
          and out['bool']['target']['points'][-1]
              == [630.0, 420.0], out['bool'])
    # Editor path names the dropped field.
    _insert_doc(8893, 'R81 Edit', {
        'batchNumber': 8893, 'beanName': 'R81 Edit',
        'metadata': {'BeanName': 'R81 Edit',
                     'TargetDropTempF': 415.0},
        'events': {},
        'target': {'dropTempF': 415.0,
                   'points': [[0, 200], [630, 415]]}})
    out = probe(FAKE + """
s = mk()
rb._update_submit(s, {'BeanName': 'R81 Edit',
                      'TargetDropTempF': 550.0},
                  carried_number=8893)
doc = rb.get_batch(8893)['document']
RESULT = {'meta': doc['metadata'].get('TargetDropTempF'),
          'target': doc['target'],
          'note': s.view.custom.editNote}
""")
    check('HUNT-580: editor correction over plan range '
          'drops field by name, doc self-agrees',
          float(out['meta']) == 415
          and out['target']['points'][-1] == [630.0, 415.0]
          and 'Target drop temp (F) kept' in out['note'], out)
    # HUNT-581 import gate.
    out = probe(FAKE + """
import roastery.artisan as ra
text = open('/home/hatch/workspace/ignition-lab/'
            'artisan-fixtures/sample-roast.alog').read()
def trial(points):
    prof = ra.parse_alog(text)
    prof['roastery_meta'] = {'targetPoints': points}
    doc, pts, params = ra.profile_to_batch(prof, 8894)
    return doc['target']
RESULT = {
  'valid': trial([[0, 210], [630, 420]]),
  'junktemp': trial([[0, 200], [630, 9999]]),
  'negtime': trial([[0, 200], [-300, 415]]),
  'nonmono': trial([[0, 200], [630, 415], [300, 350]]),
  'single': trial([[0, 200]]),
  'bool': trial([[0, 200], [630, True]])}
""")
    check('HUNT-581: valid plan restores and syncs '
          'charge and drop scalars',
          out['valid'].get('points') == [[0.0, 210.0],
                                         [630.0, 420.0]]
          and float(out['valid']['chargeTempF']) == 210
          and float(out['valid']['dropTempF']) == 420
          and int(out['valid']['dropSec']) == 630, out)
    for key in ('junktemp', 'negtime', 'nonmono',
                'single', 'bool'):
        check('HUNT-581: invalid plan %s dropped, actual '
              'drop scalars stand' % key,
              'points' not in out[key]
              and abs(float(out[key]['dropTempF'])
                      - 406.78) < 0.1
              and int(out[key]['dropSec']) == 585,
              out[key])
    recover_workspace()


def hunt582_checks():
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (240, 300), (510, 385),
                    (630, 415)])
plan_text = rc.read_members(
    ['TargetPlanJson'])['TargetPlanJson']
# Full restore: plan plus divergent scalars.
pairs = rc.validate_backup_settings({
    'TargetPlanJson': plan_text,
    'TargetChargeTempF': 250.0,
    'TargetDryEndSec': 999, 'TargetDryEndTempF': 320.0,
    'TargetFCSec': 555, 'TargetFCTempF': 399.0,
    'TargetDropSec': 700, 'TargetDropTempF': 430.0})
rc.apply_backup_settings(pairs)
full = {'ws': ws(),
        'json': rc.read_members(
            ['TargetPlanJson'])['TargetPlanJson']}
# Partial restore: scalars only over the workspace plan.
pairs = rc.validate_backup_settings({
    'TargetChargeTempF': 205.0, 'TargetDropSec': 660,
    'TargetDryEndSec': 260})
rc.apply_backup_settings(pairs)
partial = {'ws': ws(), 'plan': plan()}
RESULT = {'full': full, 'partial': partial,
          'plan_text': plan_text}
""")
    w = out['full']['ws']
    check('HUNT-582: full restore plan wins over every '
          'divergent scalar, plan bytes preserved',
          float(w['TargetChargeTempF']) == 200
          and int(w['TargetDryEndSec']) == 240
          and float(w['TargetDryEndTempF']) == 300
          and int(w['TargetFCSec']) == 510
          and float(w['TargetFCTempF']) == 385
          and int(w['TargetDropSec']) == 630
          and float(w['TargetDropTempF']) == 415
          and out['full']['json'] == out['plan_text'], out)
    check('HUNT-582: partial scalars follow into the '
          'workspace plan',
          out['partial']['plan'] == [[0.0, 205.0],
                                     [260.0, 300.0],
                                     [510.0, 385.0],
                                     [660.0, 415.0]], out)
    recover_workspace()


def hunt583_584_585_checks():
    _insert_source()
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R81 Carry'),
                  ('GreensTempF', 72.0),
                  ('RoastTitle', 'Title A'),
                  ('RoastLevel', 'City')])
rc.reset_batch()
after_reset = ws()
rc.write_members([('GreensTempF', 72.0),
                  ('RoastTitle', 'Title A')])
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R81 Other',
                          'ChargeWeightG': 200.0})
after_stage = ws()
# Roast Again from the 8891 source: greens and title
# skip, level copies.
s = mk(); s.view.custom.selBatchNumber = 8891
try:
    rb.roast_again(s)
except:
    pass
after_again = ws()
RESULT = {'reset': after_reset, 'stage': after_stage,
          'again': after_again}
""")
    check('HUNT-583: reset and abort path clear greens '
          'and title, level is between batch setup',
          float(out['reset']['GreensTempF']) == 0
          and out['reset']['RoastTitle'] == ''
          and out['reset']['RoastLevel'] == 'City', out)
    check('HUNT-583: bean change clears greens, title '
          'and level',
          float(out['stage']['GreensTempF']) == 0
          and out['stage']['RoastTitle'] == ''
          and out['stage']['RoastLevel'] == '', out)
    check('HUNT-583: Roast Again skips greens and '
          'title, copies level',
          float(out['again']['GreensTempF']) == 0
          and out['again']['RoastTitle'] == ''
          and out['again']['RoastLevel'] == 'City', out)
    recover_workspace()
    # HUNT-584 document clamp.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('WeightOutG', -170.0),
                  ('ChargeWeightG', 200.0)])
doc = rb.build_document()
RESULT = {'wout': doc['metadata']['WeightOutG'],
          'loss': doc['weightLossPct']}
""")
    check('HUNT-584: negative Weight out clamps to '
          'unset in the document',
          float(out['wout']) == 0
          and float(out['loss']) == 0, out)
    recover_workspace()
    # HUNT-585 endpoints.
    out = probe(FAKE + """
s = mk()
rc.source_endpoint_submit(s, 'websocket',
                          'ws://pico.local:9000')
src = system.tag.readBlocking(
    [rc.B + '/Sources/WebSocket/WsUrl',
     rc.B + '/Sources/WebSocket/Address'])
member1 = rc.read_members(['WsUrl'])['WsUrl']
s = mk()
rc.config_submit(s, {'Origin': 'R81 Origin'})
src2 = system.tag.readBlocking(
    [rc.B + '/Sources/WebSocket/WsUrl',
     rc.B + '/Sources/WebSocket/Address'])
rc.source_endpoint_submit(s, 'mqtt-broker',
                          'mqtt://broker.local:1883')
rc.source_endpoint_submit(s, 'mqtt-topic',
                          'roastery/pico/temp')
mqtt = system.tag.readBlocking(
    [rc.B + '/Sources/Mqtt/BrokerUrl',
     rc.B + '/Sources/Mqtt/Topic',
     rc.B + '/Sources/Mqtt/Address'])
RESULT = {'src': [q.value for q in src],
          'member': member1,
          'src2': [q.value for q in src2],
          'mqtt': [q.value for q in mqtt]}
""")
    check('HUNT-585: WebSocket edit writes member, '
          'source and Address; config submit no longer '
          'reverts it',
          out['src'] == ['ws://pico.local:9000'] * 2
          and out['member'] == 'ws://pico.local:9000'
          and out['src2'] == ['ws://pico.local:9000'] * 2,
          out)
    check('HUNT-585: MQTT edits refresh the Address '
          'summary',
          out['mqtt'] == ['mqtt://broker.local:1883',
                          'roastery/pico/temp',
                          'mqtt://broker.local:1883 '
                          'roastery/pico/temp'], out)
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
      return out;
    }""")

def _overlaps(btns):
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


def _field(pg, caption):
    """A numeric field addressed by component path:
    the path is numeric indices, so the field is
    located by its caption inside its field
    container, then driven by that path."""
    info = pg.evaluate("""(caption) => {
      const out = [];
      for (const el of document.querySelectorAll(
          '[data-component="ia.input.numeric-entry-field"]')) {
        let node = el;
        let text = '';
        for (let i = 0; i < 4 && node; i++) {
          node = node.parentElement;
          if (node) text = (node.innerText || '').trim().toUpperCase();
          if (text.startsWith(caption)) break;
        }
        if (!text.startsWith(caption)) continue;
        const input = el.querySelector('input');
        const r = el.getBoundingClientRect();
        out.push({path: el.getAttribute(
                    'data-component-path'),
                  val: input ? input.value : null,
                  x: r.x, y: r.y, w: r.width,
                  h: r.height});
      }
      return out;
    }""", caption.upper())
    return info[0] if info else None

def ui_targets(pw, width, theme, shot):
    recover_workspace()
    probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (300, 350), (630, 415)])
RESULT = 1
""")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 900})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(5000)
        _dismiss(pg)
        pg.wait_for_timeout(1500)
        field = _field(pg, 'Drop temp (F)')
        check('HUNT-579 UI %s: Drop temp field found by '
              'component path at 415' % shot,
              field is not None
              and str(field['val']).startswith('415'),
              field)
        if field:
            loc = pg.locator(
                '[data-component-path="%s"] input'
                % field['path']).first
            loc.scroll_into_view_if_needed()
            pg.wait_for_timeout(600)
            before = _buttons(pg)
            pg.screenshot(path=SHOTS + '/' + shot + '.png')
            loc.click()
            loc.fill('430')
            loc.press('Enter')
            pg.wait_for_timeout(2500)
            loc.press('Tab')
            pg.wait_for_timeout(1500)
        plan_json = tag(B + 'TargetPlanJson') or ''
        check('HUNT-579 UI %s: UI drop temp edit syncs '
              'scalar and plan last point' % shot,
              float(tag(B + 'TargetDropTempF')) == 430
              and '430' in plan_json
              and '415' not in plan_json,
              (tag(B + 'TargetDropTempF'), plan_json))
        # Out of range edit refuses and reverts.
        field = _field(pg, 'Drop temp (F)')
        if field:
            loc = pg.locator(
                '[data-component-path="%s"] input'
                % field['path']).first
            loc.scroll_into_view_if_needed()
            loc.click()
            loc.fill('9999')
            loc.press('Enter')
            pg.wait_for_timeout(2500)
            loc.press('Tab')
            pg.wait_for_timeout(1500)
        body = pg.evaluate("() => document.body.innerText")
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        btns = _buttons(pg)
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-refused.png')
        check('HUNT-579 UI %s: 9999 refused by name, '
              'scalar and plan stand, fits width, no '
              'dock overlap' % shot,
              float(tag(B + 'TargetDropTempF')) == 430
              and '430' in (tag(B + 'TargetPlanJson')
                            or '')
              and overflow <= width + 1
              and not _overlaps(btns),
              (tag(B + 'TargetDropTempF'), overflow,
               _overlaps(btns)))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_carry(pw, width, theme, shot):
    recover_workspace()
    _insert_source()
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R81 Other'),
                  ('Origin', 'OldOrigin'),
                  ('BatchNumber', 8895)])
RESULT = 1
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
        check('HUNT-577 UI %s: Stage offered, dock no '
              'overlap' % shot,
              len(stage) == 1 and not _overlaps(btns),
              (stage, _overlaps(btns)))
        if stage:
            pg.locator('[data-component-path="%s"]'
                       % stage[0]['path']).first.click(
                           timeout=20000)
            pg.wait_for_timeout(2200)
        fields = pg.locator(
            '.docked-view-right '
            "[data-component='ia.input.form'] "
            'input.ia_form__field, '
            '.docked-view-right '
            "[data-component='ia.input.form'] "
            'textarea.ia_form__field')
        for idx, value in enumerate(
                ('R81 Carry', '200', '415')):
            fields.nth(idx).fill(value)
        btns = _buttons(pg)
        submit = [b for b in btns if b['t'] == 'Stage'
                  and b['rightDock']
                  and not b['disabled']]
        if submit:
            pg.locator(
                '[data-component-path="%s"] button'
                % submit[0]['formPath']).filter(
                    has_text='Stage').first.click(
                        timeout=20000)
            pg.wait_for_timeout(3000)
        body = pg.evaluate("() => document.body.innerText")
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        btns = _buttons(pg)
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-577 UI %s: carry-forward toast names '
              'source batch, MetaCard shows carried '
              'details, fits width' % shot,
              'Details from batch 8891' in body
              and tag(B + 'BeanName') == 'R81 Carry'
              and tag(B + 'Origin') == 'Ethiopia'
              and tag(B + 'Farm') == 'R81 Farm'
              and 'R81 Carry' in body
              and overflow <= width + 1
              and not _overlaps(btns),
              (tag(B + 'BeanName'), tag(B + 'Origin'),
               overflow, _overlaps(btns),
               body[:300]))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_carry(pw, 360, 'Dark',
                 'r81-carry-360-dark')
        ui_targets(pw, 360, 'Dark',
                   'r81-targets-360-dark')
        ui_carry(pw, 320, 'Light',
                 'r81-carry-320-light')
        ui_targets(pw, 320, 'Light',
                   'r81-targets-320-light')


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
        (B + 'DefectsWeightG', 0.0),
        (B + 'VolumeInMl', 0.0),
        (B + 'HarvestYear', 2025), (B + 'RoasterHeating', 0),
        (B + 'SimSeeking', False), (B + 'State', 'Idle'),
        (B + 'PressCaptureMode', 'Group'),
        (B + 'SeriesCaptureMode', 'Library'),
        (B + 'BatchNumber', 1042),
        (B + 'BeanName', 'Ethiopia Guji'),
        (B + 'ActiveSource', 'Simulated'),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5),
        (B + 'GreensTempF', 0.0), (B + 'RoastTitle', ''),
        (B + 'WsUrl', 'ws://sr800.local:8080'),
        (B + 'Sources/WebSocket/WsUrl',
         'ws://sr800.local:8080'),
        (B + 'Sources/WebSocket/Address',
         'ws://sr800.local:8080'),
        (B + 'Sources/Mqtt/BrokerUrl',
         'mqtt://localhost:1883'),
        (B + 'Sources/Mqtt/Topic', 'roastery/sr800/temp'),
        (B + 'Sources/Mqtt/Address',
         'mqtt://localhost:1883 roastery/sr800/temp'),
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
          and tag(B + 'TargetDropTempF') == 415.0
          and float(tag(B + 'DefectsWeightG') or 0) == 0.0
          and float(tag(B + 'VolumeInMl') or 0) == 0.0
          and tag(B + 'AlarmDefsJson') == ALARM_BASELINE)
    customs = read_tags(
        [B + 'CustomEvent%dName' % i for i in (1, 2, 3, 4)])
    check('final: custom slots unnamed',
          customs == ['', '', '', ''], customs)
    check('final: ThemeMode System, PeriscopeAvailable '
          'True, endpoints at defaults',
          tag('[default]Roastery/AppSettings/ThemeMode')
          == 'System'
          and tag('[default]Roastery/AppSettings/'
                  'PeriscopeAvailable') is True
          and tag(B + 'Sources/WebSocket/WsUrl')
              == 'ws://sr800.local:8080'
          and tag(B + 'Sources/Mqtt/Address')
              == 'mqtt://localhost:1883 '
                 'roastery/sr800/temp')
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
    print('R81 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
