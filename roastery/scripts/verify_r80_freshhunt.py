#!/usr/bin/env python3
"""Round 80 verification. Defect round (Artisan parity
complete, no feature forced): HUNT-571 a Quick Stage
or config TargetDropTempF write diverged from a
stored target plan, so the saved document's
target.dropTempF and target.points disagreed; the
scalar now follows into the plan's last point (and
the editor, Roast Again, backup restore and .alog
import writers reconcile the same way). HUNT-572
Discard Unsaved ran plain reset_batch and destroyed
the BBP window, Fan/Heat preset and deferred seek
the staging flow preserves; it now runs the
transition-style discard. HUNT-573 Summary Save and
Weight out enabled on the Drop stamp alone, outside
the save guard's states. HUNT-574 DefectsWeightG and
VolumeInMl missed the carryover-clear tuples.
HUNT-575 the builder lacked three deployed views and
two named queries. HUNT-576 hygiene: transition
docstring, duplicate builder main, style.json
trailing newlines, two dead checks."""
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
SHOTS = LAB + '/r80-shots'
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
    "        ['[default]R80Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R80Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R80Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R80Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R80Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R80Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R80Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R80Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R80Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R80Probe/Result') or ''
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
    "    s.view.custom.schedSelId = 0\n"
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
    "         'SimSeekTargetSec'])\n"
    "def plan():\n"
    "    return rc.target_plan_points()\n"
    "def stage_bbp_ghost_preset():\n"
    "    system.tag.writeBlocking(\n"
    "        [rc.BACKGROUND_JSON,\n"
    "         '[default]Roastery/BackgroundLabel'],\n"
    "        ['[[0, 200], [600, 410]]', 'R80 ghost'])\n"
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
           "LIKE 'R80%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R80%'")
    P.psql("DELETE FROM blend_recipes WHERE recipe_name "
           "LIKE 'R80%'")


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
    check('HUNT-571 pin: sync helper rewrites last '
          'point through set_target_plan, stored plan '
          'only',
          'def sync_target_plan_drop_temp' in core
          and '_stored_target_plan()' in fn_body(
              core, 'sync_target_plan_drop_temp')
          and 'set_target_plan(pts)' in fn_body(
              core, 'sync_target_plan_drop_temp'))
    check('HUNT-571 pin: Quick Stage and config sync '
          'before their writes',
          'sync_target_plan_drop_temp' in fn_body(
              core, 'quick_stage_submit')
          and 'sync_target_plan_drop_temp' in fn_body(
              core, 'config_submit')
          and fn_body(core, 'config_submit').index(
              'sync_target_plan_drop_temp')
          < fn_body(core, 'config_submit').index(
              'system.tag.writeBlocking(paths, values)'))
    check('HUNT-571 pin: restore, editor, Roast Again '
          'and import reconcile',
          'HUNT-599' in fn_body(
              core, 'apply_backup_settings')
          and 'HUNT-582' in fn_body(
              core, 'apply_backup_settings')
          and '_sync_doc_target_drop(doc)' in fn_body(
              batches, '_apply_form')
          and '_sync_doc_target_drop(doc)' in fn_body(
              batches, '_update_saved_batch')
          and 'sync_target_plan_drop_temp' in fn_body(
              batches, 'roast_again')
          and 'HUNT-571' in artisan)
    check('HUNT-572 pin: discard runs the transition '
          'discard, reset_batch semantics unchanged',
          'core.discard_finished_workspace()' in fn_body(
              batches, 'discard_unsaved')
          and 'core.reset_batch()' not in fn_body(
              batches, 'discard_unsaved')
          and '_transition_complete_to_next()' in fn_body(
              core, 'discard_finished_workspace')
          and "record_press('Reset')" in fn_body(
              core, 'discard_finished_workspace')
          and '_bbp_clear_all()' in fn_body(
              core, 'reset_batch')
          and "('FanLevel', 5)" in fn_body(
              core, 'reset_batch'))
    summ = src(VIEWS + '/Summary/view.json')
    check('HUNT-573 pin: Summary Save and Weight out '
          'carry the save guard states',
          summ.count("State} = 'Dropped'") >= 2
          and summ.count("State} = 'Cooling'") >= 2
          and summ.count("State} = 'Complete'") >= 3,
          (summ.count("State} = 'Dropped'"),
           summ.count("State} = 'Cooling'"),
           summ.count("State} = 'Complete'")))
    check('HUNT-574 pin: carryover tuples carry the '
          'missed members',
          "'DefectsWeightG'" in core.split(
              'RESULT_MEMBERS =')[1].split('FORM_BOOLS')[0]
          and "'DefectsWeightG'" in batches.split(
              'ROAST_AGAIN_SKIP =')[1].split(
              'core.FORM_BOOLS')[0]
          and "'VolumeInMl'" in core.split(
              'QUICK_STAGE_ZERO_ON_BEAN_CHANGE =')[1]
          .split(')')[0])
    check('HUNT-575 pin: three view builders and two '
          'queries in the builder',
          'def app_settings_view' in builder
          and 'def dock_button_view' in builder
          and 'def settings_background_view' in builder
          and "'Roastery/Events/DeleteByBatch'" in builder
          and "'Roastery/Events/SelectByCounter'"
          in builder)
    check('HUNT-576 pin: docstring, single main, '
          'style newline set, dead checks gone',
          'reset_batch destroys the first three'
          not in core
          and builder.count("if __name__ == '__main__':")
          == 1
          and 'STYLE_TRAILING_NEWLINE' in builder
          and '.inner_text() or True' not in src(
              REPO + '/roastery/scripts/'
              'verify_roastery_polish2.py')
          and "'adds the recipe to the table',\n"
              '                  True)' not in src(
              REPO + '/roastery/scripts/'
              'verify_r43_freshhunt.py'))
    scratch_build_check()


def scratch_build_check():
    """HUNT-575 checker: a scratch build of the
    builder must reproduce the deployed project byte
    for byte, file set included. The only deployed
    files the builder does not write are project.json
    and the sqlbridge transaction group."""
    tmp = tempfile.mkdtemp(prefix='r80scratch-')
    try:
        shutil.copy(BUILDER, tmp + '/build_roastery_v4.py')
        shutil.copy(REPO + '/roastery/scripts/'
                    'form_schema_template.json',
                    tmp + '/form_schema_template.json')
        os.symlink(LAB + '/knowledge', tmp + '/knowledge')
        r = subprocess.run(
            [sys.executable, tmp + '/build_roastery_v4.py'],
            capture_output=True, timeout=300)
        check('HUNT-575: scratch build exits clean',
              r.returncode == 0,
              (r.stdout or b'')[-300:]
              + (r.stderr or b'')[-300:])
        built = (tmp + '/gateway-2027-maker/data'
                 '/projects/Roastery')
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
                if rel == 'project.json' \
                        or rel.startswith(
                            'com.inductiveautomation'
                            '.sqlbridge/') \
                        or '__pycache__' in rel:
                    continue
                diffs.append('only deployed: ' + rel)
        check('HUNT-575: builder output matches deployed '
              'byte for byte (views, queries, styles, '
              'library, page config)',
              not diffs, diffs[:10])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ defects
def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover_workspace()
    hunt571_checks()
    hunt572_checks()
    hunt574_checks()


def hunt571_checks():
    # Quick Stage over a stored plan, then save: the
    # document must be self-consistent.
    out = probe(FAKE + """
rc.reset_batch()
rc.clear_background()
rc.set_target_plan([(0, 200), (300, 350), (630, 415)])
rc.write_members([('BatchNumber', 8890),
                  ('BeanName', 'R80 Plan'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library')])
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R80 Plan',
                          'ChargeWeightG': 200.0,
                          'TargetDropTempF': 430.0})
staged = {'ws': ws(), 'plan': plan(),
          'note': s.view.custom.stageNote}
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
s = mk(); r = rb.save_current_batch(s)
doc = rb.get_batch(8890)['document']
RESULT = {'staged': staged, 'r': r,
          'target': doc.get('target'),
          'meta_target': doc['metadata'].get(
              'TargetDropTempF')}
""")
    check('HUNT-571: Quick Stage drop temp follows '
          'into the plan last point, times preserved',
          float(out['staged']['ws']['TargetDropTempF'])
          == 430
          and out['staged']['plan'] == [[0.0, 200.0],
                                        [300.0, 350.0],
                                        [630.0, 430.0]],
          out['staged'])
    check('HUNT-571: saved document target, points and '
          'metadata agree',
          out['r'] == 8890
          and float(out['target']['dropTempF']) == 430
          and out['target']['points'][-1] == [630.0, 430.0]
          and float(out['meta_target']) == 430, out)
    recover_workspace()

    # Config submit, refusal over the plan range, and
    # the no-plan form range.
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (630, 415)])
rc.write_members([('BatchNumber', 8890),
                  ('BeanName', 'R80 Config')])
s = mk()
rc.config_submit(s, {'TargetDropTempF': 425.0})
after_config = {'ws': ws(), 'plan': plan(),
                'note': s.view.custom.formSaved}
s = mk()
rc.quick_stage_submit(s, {'TargetDropTempF': 550.0})
after_qs_refuse = {'ws': ws(), 'plan': plan(),
                   'note': s.view.custom.stageNote}
s = mk()
rc.config_submit(s, {'TargetDropTempF': 550.0,
                     'Origin': 'R80 Origin'})
after_cfg_drop = {'ws': ws(), 'plan': plan(),
                  'note': s.view.custom.formSaved}
rc.write_members([('TargetPlanJson', '')])
s = mk()
rc.quick_stage_submit(s, {'TargetDropTempF': 550.0})
after_no_plan = {'ws': ws(), 'plan': plan(),
                 'json': rc.read_members(
                     ['TargetPlanJson'])['TargetPlanJson']}
RESULT = {'config': after_config,
          'qs_refuse': after_qs_refuse,
          'cfg_drop': after_cfg_drop,
          'no_plan': after_no_plan}
""")
    check('HUNT-571: config drop temp follows into '
          'the plan',
          float(out['config']['ws']['TargetDropTempF'])
          == 425
          and out['config']['plan'][-1] == [630.0, 425.0],
          out['config'])
    check('HUNT-571: Quick Stage over the plan range '
          'refuses by name, nothing staged',
          float(out['qs_refuse']['ws']['TargetDropTempF'])
          == 425
          and out['qs_refuse']['plan'][-1] == [630.0, 425.0]
          and 'outside the range'
          in out['qs_refuse']['note'], out['qs_refuse'])
    check('HUNT-571: config over the plan range drops '
          'the field by name, other fields land',
          float(out['cfg_drop']['ws']['TargetDropTempF'])
          == 425
          and out['cfg_drop']['plan'][-1] == [630.0, 425.0]
          and out['cfg_drop']['ws']['Origin']
          == 'R80 Origin'
          and 'Target drop temp' in out['cfg_drop']['note'],
          out['cfg_drop'])
    # HUNT-601 (round 82): one 500 F cap, plan or no
    # plan; 550 refuses by name on the no-plan path too.
    check('HUNT-571/601: no stored plan, over-cap temp '
          'refuses and no plan materializes',
          float(out['no_plan']['ws']['TargetDropTempF'])
          == 425
          and out['no_plan']['json'] == '',
          out['no_plan'])
    recover_workspace()

    # Complete metadata correction, then re-save; then
    # the Log editor correction on the same batch.
    out = probe(_stage_saved(8890, 'R80 Complete') + """
rc.set_target_plan([(0, 200), (630, 415)])
rc.finish()
s = mk()
rc.config_submit(s, {'TargetDropTempF': 432.0})
corrected = {'ws': ws(), 'plan': plan()}
s = mk(); r = rb.save_current_batch(s)
doc = rb.get_batch(8890)['document']
RESULT = {'corrected': corrected, 'r': r,
          'target': doc.get('target'),
          'meta_target': doc['metadata'].get(
              'TargetDropTempF')}
""")
    check('HUNT-571: Complete correction syncs plan '
          'and re-saved document agrees',
          float(out['corrected']['ws']['TargetDropTempF'])
          == 432
          and out['corrected']['plan'][-1] == [630.0, 432.0]
          and float(out['target']['dropTempF']) == 432
          and out['target']['points'][-1] == [630.0, 432.0]
          and float(out['meta_target']) == 432, out)
    out = probe(FAKE + """
system.tag.writeBlocking([rb.SELECTED_TAG], [8890])
s = mk(); rb._update_submit(s, {'TargetDropTempF': 428.0})
doc = rb.get_batch(8890)['document']
RESULT = {'target': doc.get('target'),
          'meta_target': doc['metadata'].get(
              'TargetDropTempF')}
""")
    check('HUNT-571: Log editor correction syncs the '
          'stored target and points',
          float(out['target']['dropTempF']) == 428
          and out['target']['points'][-1] == [630.0, 428.0]
          and float(out['meta_target']) == 428, out)
    recover_workspace()

    # Backup restore: divergent pair, scalar only,
    # plan only.
    out = probe(FAKE + """
rc.reset_batch()
pairs = rc.validate_backup_settings(
    {'TargetDropTempF': 430.0,
     'TargetPlanJson': '[[0, 200], [630, 415]]'})
rc.apply_backup_settings(pairs)
divergent = {'ws': ws(), 'plan': plan()}
pairs = rc.validate_backup_settings(
    {'TargetDropTempF': 422.0})
rc.apply_backup_settings(pairs)
scalar_only = {'ws': ws(), 'plan': plan()}
pairs = rc.validate_backup_settings(
    {'TargetPlanJson': '[[0, 210], [600, 418]]'})
rc.apply_backup_settings(pairs)
plan_only = {'ws': ws(), 'plan': plan()}
RESULT = {'divergent': divergent,
          'scalar_only': scalar_only,
          'plan_only': plan_only}
""")
    check('HUNT-571: restore divergent pair, plan wins',
          float(out['divergent']['ws']['TargetDropTempF'])
          == 415
          and out['divergent']['plan'][-1] == [630.0, 415.0],
          out['divergent'])
    check('HUNT-571: restore scalar only follows into '
          'the workspace plan',
          float(out['scalar_only']['ws']['TargetDropTempF'])
          == 422
          and out['scalar_only']['plan'][-1]
          == [630.0, 422.0], out['scalar_only'])
    check('HUNT-571: restore plan only syncs scalars',
          float(out['plan_only']['ws']['TargetDropTempF'])
          == 418
          and int(out['plan_only']['ws']['TargetDropSec'])
          == 600
          and float(
              out['plan_only']['ws']['TargetChargeTempF'])
          == 210, out['plan_only'])
    recover_workspace()

    # Roast Again: metadata-only source and divergent
    # source.
    _insert_doc(8895, 'R80 Meta Only', {
        'batchNumber': 8895, 'beanName': 'R80 Meta Only',
        'metadata': {'BeanName': 'R80 Meta Only',
                     'ChargeWeightG': 200.0,
                     'TargetDropTempF': 428.0},
        'events': {}})
    _insert_doc(8896, 'R80 Divergent', {
        'batchNumber': 8896, 'beanName': 'R80 Divergent',
        'metadata': {'BeanName': 'R80 Divergent',
                     'ChargeWeightG': 200.0,
                     'TargetDropTempF': 430.0},
        'target': {'chargeTempF': 200.0, 'dropSec': 630,
                   'dropTempF': 430.0,
                   'points': [[0, 200], [630, 420]]},
        'events': {}})
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (630, 415)])
s = mk(); s.view.custom.selBatchNumber = 8895
try:
    rb.roast_again(s)
except:
    pass  # navigate has no session in a tag probe
meta_only = {'ws': ws(), 'plan': plan()}
rc.set_target_plan([(0, 200), (630, 415)])
s = mk(); s.view.custom.selBatchNumber = 8896
try:
    rb.roast_again(s)
except:
    pass
divergent = {'ws': ws(), 'plan': plan()}
RESULT = {'meta_only': meta_only,
          'divergent': divergent}
""")
    check('HUNT-571: Roast Again metadata-only source '
          'syncs the workspace plan',
          float(out['meta_only']['ws']['TargetDropTempF'])
          == 428
          and out['meta_only']['plan'][-1] == [630.0, 428.0],
          out['meta_only'])
    check('HUNT-571: Roast Again divergent source, '
          'points win',
          float(out['divergent']['ws']['TargetDropTempF'])
          == 420
          and out['divergent']['plan'][-1] == [630.0, 420.0],
          out['divergent'])
    recover_workspace()

    # .alog import: restored points sync the scalars.
    out = probe(FAKE + """
import roastery.artisan as ra
p = {'mode': 'F', 'beans': 'R80 Import',
     'timex': [0, 300, 600],
     'temp1': [200, 300, 410],
     'temp2': [200, 320, 410],
     'timeindex': [0, -1, -1, -1, -1, -1, 2, -1],
     'roastery_meta': {'targetPoints':
                       [[0, 200], [630, 415]]}}
doc, points, params = ra.profile_to_batch(p, 8897)
RESULT = {'target': doc.get('target'),
          'meta_target': doc['metadata'].get(
              'TargetDropTempF'),
          'drop_temp': doc.get('dropTempF')}
""")
    check('HUNT-571: .alog import restored points sync '
          'target and metadata scalars',
          float(out['target']['dropTempF']) == 415
          and out['target']['points'][-1] == [630.0, 415.0]
          and float(out['meta_target']) == 415
          and float(out['drop_temp']) == 410, out)
    recover_workspace()


def hunt572_checks():
    # Unsaved whole: guard remedy flow end to end.
    out = probe(FAKE + """
rc.reset_batch()
rc.clear_background()
rc.write_members([('BatchNumber', 8890),
                  ('BeanName', 'R80 Discard'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
rc.write_members([('WeightOutG', 170.0),
                  ('DefectsWeightG', 9.0)])
rc.finish()
stage_bbp_ghost_preset()
preset = ws()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R80 Next',
                          'ChargeWeightG': 180.0})
refused = {'ws': ws(), 'note': s.view.custom.stageNote}
s = mk(); discarded = rb.discard_unsaved(s)
after = {'ws': ws(), 'bbp': bbp(),
         'ghost': rc.background_points(),
         'note': s.view.custom.saveNote}
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R80 Next',
                          'ChargeWeightG': 180.0})
staged = ws()
rc.charge()
charged = {'ws': ws(), 'bbp': bbp()}
RESULT = {'preset': preset, 'refused': refused,
          'discarded': discarded, 'after': after,
          'staged': staged, 'charged': charged}
""")
    check('HUNT-572: unsaved discard preserves BBP '
          'window and metrics, preset and ghost; number '
          'reused, results cleared',
          out['discarded'] is True
          and out['after']['ws']['State'] == 'Idle'
          and out['after']['ws']['BatchNumber'] == 8890
          and out['after']['ws']['FanLevel'] == 6
          and out['after']['ws']['HeatLevel'] == 7
          and float(out['after']['ws']['WeightOutG']) == 0
          and float(out['after']['ws']['DefectsWeightG'])
          == 0
          and out['after']['bbp']['WindowActive'] is True
          and out['after']['bbp']['SampleCount'] == 2
          and out['after']['bbp']['HasMetrics'] is True
          and out['after']['ghost'] == [[0.0, 200.0],
                                        [600.0, 410.0]]
          and tag(ARMED) is False, out['after'])
    check('HUNT-572: stage after discard lands, Charge '
          'finalizes the preserved window at the preset',
          out['staged']['State'] == 'Idle'
          and out['staged']['BeanName'] == 'R80 Next'
          and out['charged']['ws']['State'] == 'Roasting'
          and out['charged']['ws']['FanLevel'] == 6
          and out['charged']['ws']['HeatLevel'] == 7
          and out['charged']['bbp']['WindowActive']
          is False
          and out['charged']['bbp']['HasMetrics'] is True,
          (out['staged'], out['charged']))
    recover_workspace()

    # Dirty saved: number advances, saved doc stands.
    out = probe(_stage_saved(8890, 'R80 Dirty') + """
rc.finish()
rc.write_members([('Notes', 'dirty notes')])
stage_bbp_ghost_preset()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R80 Next',
                          'ChargeWeightG': 180.0})
s = mk(); discarded = rb.discard_unsaved(s)
doc = rb.get_batch(8890)['document']
RESULT = {'discarded': discarded, 'ws': ws(),
          'bbp': bbp(), 'ghost': rc.background_points(),
          'doc_notes': doc['metadata'].get('Notes'),
          'doc_bean': doc.get('beanName')}
""")
    check('HUNT-572: dirty-saved discard preserves '
          'between-batch setup, advances the taken '
          'number, saved batch untouched',
          out['discarded'] is True
          and out['ws']['State'] == 'Idle'
          and out['ws']['BatchNumber'] == 8891
          and out['ws']['FanLevel'] == 6
          and out['ws']['HeatLevel'] == 7
          and out['bbp']['WindowActive'] is True
          and out['bbp']['SampleCount'] == 2
          and out['ghost'] == [[0.0, 200.0],
                               [600.0, 410.0]]
          and out['doc_notes'] == 'first notes'
          and out['doc_bean'] == 'R80 Dirty'
          and tag(ARMED) is False, out)
    recover_workspace()

    # Deferred seek: discard keeps it, landing opens
    # the window at Idle.
    out = probe(FAKE + """
rc.reset_batch()
rc.clear_background()
rc.write_members([('BatchNumber', 8890),
                  ('BeanName', 'R80 Seek'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
rc._bbp_close_window()
rc.stepper('FanLevel', 1, 'Fan')
rc.write_members([('SimSeeking', True),
                  ('SimSeekTargetSec', 999999)])
rc.set_discard_unsaved_armed(True)
s = mk(); discarded = rb.discard_unsaved(s)
after = {'ws': ws(), 'bbp': bbp()}
rc.write_members([('SimSeekTargetSec', 0)])
rc.sim_seek_advance()
landed = {'ws': ws(), 'bbp': bbp()}
RESULT = {'discarded': discarded, 'after': after,
          'landed': landed}
""")
    check('HUNT-572: discard preserves the deferred '
          'seek and preset; landing opens the BBP '
          'window at Idle',
          out['discarded'] is True
          and out['after']['ws']['State'] == 'Idle'
          and out['after']['ws']['SimSeeking'] is True
          and int(out['after']['ws']['SimSeekTargetSec'])
          == 999999
          and out['after']['ws']['FanLevel'] == 6
          and out['after']['bbp']['WindowActive'] is False
          and out['landed']['ws']['SimSeeking'] is False
          and out['landed']['bbp']['WindowActive']
          is True, out)
    recover_workspace()


def hunt574_checks():
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R80 Carry'),
                  ('DefectsWeightG', 12.0),
                  ('VolumeInMl', 300.0),
                  ('FanLevel', 7), ('HeatLevel', 8)])
rc.reset_batch()
after_reset = ws()
rc.write_members([('VolumeInMl', 300.0),
                  ('DefectsWeightG', 12.0)])
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R80 Carry',
                          'ChargeWeightG': 200.0})
same_bean = ws()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R80 Other',
                          'ChargeWeightG': 190.0})
other_bean = ws()
rc.write_members([('DefectsWeightG', 12.0),
                  ('BatchNumber', 8890),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library')])
rc.charge()
after_charge = ws()
RESULT = {'reset': after_reset, 'same': same_bean,
          'other': other_bean, 'charge': after_charge}
""")
    check('HUNT-574: reset clears defects, keeps the '
          'same-bean green volume, levels reset',
          float(out['reset']['DefectsWeightG']) == 0
          and float(out['reset']['VolumeInMl']) == 300
          and out['reset']['FanLevel'] == 5
          and out['reset']['HeatLevel'] == 5, out['reset'])
    check('HUNT-574: Quick Stage same bean keeps '
          'volume, bean change zeroes it',
          float(out['same']['VolumeInMl']) == 300
          and float(out['other']['VolumeInMl']) == 0
          and out['other']['BeanName'] == 'R80 Other',
          (out['same'], out['other']))
    check('HUNT-574: Charge clears defects',
          float(out['charge']['DefectsWeightG']) == 0
          and out['charge']['State'] == 'Roasting',
          out['charge'])
    recover_workspace()

    # Schedule bean change zeroes volume.
    P.psql("INSERT INTO roast_schedule (bean_name, "
           "target_g, note, done) VALUES "
           "('R80 Sched', 190, '', false)")
    sid = int(P.psql("SELECT id FROM roast_schedule "
                     "WHERE bean_name='R80 Sched'"))
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R80 Carry'),
                  ('VolumeInMl', 300.0)])
s = mk(); s.view.custom.schedSelId = %d
try:
    rb.schedule_roast(s)
except:
    pass  # navigate has no session in a tag probe
RESULT = {'ws': ws()}
""" % sid)
    check('HUNT-574: schedule bean change zeroes '
          'volume',
          out['ws']['BeanName'] == 'R80 Sched'
          and float(out['ws']['VolumeInMl']) == 0, out)
    recover_workspace()

    # Roast Again: defects skip, green volume copies.
    _insert_doc(8895, 'R80 Again', {
        'batchNumber': 8895, 'beanName': 'R80 Again',
        'metadata': {'BeanName': 'R80 Again',
                     'ChargeWeightG': 200.0,
                     'DefectsWeightG': 15.0,
                     'VolumeInMl': 280.0,
                     'WeightOutG': 170.0},
        'events': {}})
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('DefectsWeightG', 12.0)])
s = mk(); s.view.custom.selBatchNumber = 8895
try:
    rb.roast_again(s)
except:
    pass  # navigate has no session in a tag probe
RESULT = {'ws': ws()}
""")
    check('HUNT-574: Roast Again skips defects, '
          'copies green volume',
          float(out['ws']['DefectsWeightG']) == 0
          and float(out['ws']['VolumeInMl']) == 280
          and float(out['ws']['WeightOutG']) == 0, out)
    recover_workspace()

    # Complete transition clears defects (staged
    # before the save, so the workspace is saved-clean
    # at the stage).
    out = probe(FAKE + """
rc.reset_batch()
rc.clear_background()
rc.write_members([('BatchNumber', 8890),
                  ('BeanName', 'R80 Trans'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
rc.write_members([('WeightOutG', 170.0),
                  ('DefectsWeightG', 9.0)])
s = mk(); rb.save_current_batch(s)
rc.finish()
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R80 Trans',
                          'ChargeWeightG': 200.0})
RESULT = {'ws': ws()}
""")
    check('HUNT-574: Complete transition clears '
          'defects',
          out['ws']['State'] == 'Idle'
          and float(out['ws']['DefectsWeightG']) == 0
          and float(out['ws']['WeightOutG']) == 0, out)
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


def _summary_controls(pg):
    """Save Batch button and Weight out input state
    and geometry, by component path."""
    return pg.evaluate("""() => {
      const out = {save: null, wout: null, dock: []};
      for (const b of document.querySelectorAll('button')) {
        const r = b.getBoundingClientRect();
        if (b.offsetParent === null || r.width === 0)
          continue;
        const item = {t: (b.innerText || '').trim(),
                      x: r.x, y: r.y, w: r.width,
                      h: r.height, disabled: !!b.disabled,
                      path: b.getAttribute(
                        'data-component-path')};
        if (item.t === 'Save Batch') out.save = item;
        if (b.closest('.psc-roast-controldock'))
          out.dock.push(item);
      }
      // The Summary Weight out field is the Roast
      // page's only numeric entry field.
      for (const el of document.querySelectorAll(
          '[data-component="ia.input.numeric-entry-field"]')) {
        const input = el.querySelector('input') || el;
        const r = el.getBoundingClientRect();
        out.wout = {path: el.getAttribute(
                      'data-component-path'),
                    x: r.x, y: r.y, w: r.width,
                    h: r.height,
                    disabled: !!input.disabled};
      }
      out.scrollW = document.documentElement.scrollWidth;
      out.clientW = document.documentElement.clientWidth;
      return out;
    }""")


def _dock_overlaps(dock):
    dock = [b for b in dock if b['t']]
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


def ui_summary_enable(pw, width, theme, shot):
    recover_workspace()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme),
                  (B + 'State', 'Idle'),
                  (B + 'DropElapsedSec', 600),
                  (B + 'DropTempF', 415.0)])
    time.sleep(0.5)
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
        idle = _summary_controls(pg)
        pg.evaluate("""() => {
          for (const b of document.querySelectorAll('button'))
            if ((b.innerText || '').trim() === 'Save Batch')
              b.scrollIntoView({block: 'center'});
        }""")
        pg.wait_for_timeout(800)
        pg.screenshot(path=SHOTS + '/' + shot + '.png')
        check('HUNT-573 UI %s: Idle over a stale Drop '
              'stamp, Save and Weight out disabled, no '
              'dock overlap, fits width' % shot,
              idle['save'] is not None
              and idle['save']['disabled'] is True
              and idle['wout'] is not None
              and idle['wout']['disabled'] is True
              and not _dock_overlaps(idle['dock'])
              and idle['scrollW'] <= width + 1,
              (idle, _dock_overlaps(idle['dock'])))
        P.write_tags([(B + 'State', 'Roasting')])
        pg.wait_for_timeout(2500)
        roasting = _summary_controls(pg)
        check('HUNT-573 UI %s: Roasting over a stale '
              'Drop stamp, Save and Weight out disabled'
              % shot,
              roasting['save'] is not None
              and roasting['save']['disabled'] is True
              and roasting['wout'] is not None
              and roasting['wout']['disabled'] is True,
              roasting)
        P.write_tags([(B + 'State', 'Dropped')])
        pg.wait_for_timeout(2500)
        dropped = _summary_controls(pg)
        pg.evaluate("""() => {
          for (const b of document.querySelectorAll('button'))
            if ((b.innerText || '').trim() === 'Save Batch')
              b.scrollIntoView({block: 'center'});
        }""")
        pg.wait_for_timeout(800)
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-dropped.png')
        check('HUNT-573 UI %s: Dropped with a Drop '
              'stamp, Save and Weight out enabled' % shot,
              dropped['save'] is not None
              and dropped['save']['disabled'] is False
              and dropped['wout'] is not None
              and dropped['wout']['disabled'] is False
              and not _dock_overlaps(dropped['dock']),
              (dropped, _dock_overlaps(dropped['dock'])))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_summary_enable(pw, 360, 'Dark',
                          'r80-summary-360-dark')
        ui_summary_enable(pw, 320, 'Light',
                          'r80-summary-320-light')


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
    print('R80 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
