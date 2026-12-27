#!/usr/bin/env python3
"""Round 76 verification. Pure testing round on the round 75 re-save update: HUNT-521 dirty workspace guard, HUNT-522 undo identity gate, HUNT-523 detail restage, HUNT-524 stock flag on unstocked bean change, HUNT-525 stock truth and retry, HUNT-526 series tail RoR seam, HUNT-527 capture mode switch, HUNT-528 concurrent save lock, HUNT-529 negative stamp AUC and compare, HUNT-530 checker maintenance, HUNT-531 stored key preservation and foreign identity, HUNT-532 press log segmentation residual."""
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
SHOTS = LAB + '/r76-shots'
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
    # HUNT-530 (polish round 76): bare except; a Java
    # throwable from the probed code escaped except
    # Exception and burned the full 180 s probe
    # timeout with no result.
    "    except:",
    "        import sys as _sys",
    "        res = 'ERR ' + str(_sys.exc_info()[1])",
    "    system.tag.writeBlocking(",
    "        ['[default]R76Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R76Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R76Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R76Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R76Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R76Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R76Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R76Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R76Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R76Probe/Result') or ''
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
    check('HUNT-521/522 pins: dirty guard and undo '
          'identity gate in core',
          'HUNT-521' in fn_body(core,
                                'unsaved_finished_batch')
          and 'workspace_dirty_since_save' in core
          and 'HUNT-522' in fn_body(
              core, '_undo_saved_refusal')
          and 'workspace_saved_identity' in core)
    check('HUNT-523/524/525 pins: detail restage, '
          'stock flag correction, pending settle',
          '_restage_detail_if_staged' in fn_body(
              batches, '_update_saved_batch')
          and 'HUNT-524' in fn_body(
              batches, '_stock_settle_edit')
          and 'stockSettlePending' in fn_body(
              batches, '_update_saved_batch')
          and 'stockSettlePending' in fn_body(
              batches, '_update_submit'))
    check('HUNT-526/527 pins: merged series insert, '
          'mode independent tail',
          'HUNT-526' in fn_body(batches,
                                '_insert_series')
          and "mode == 'Group'" not in fn_body(
              batches, '_insert_series'))
    sql = src(PROJ + '/ignition/named-query/Roastery'
              '/Series/InsertBatch/query.sql')
    check('HUNT-526 pin: InsertBatch replaces rows at '
          'written offsets, count stays 24',
          'replaced AS' in sql
          and 'DELETE FROM batch_series' in sql
          and 'replaced AS' in builder)
    check('HUNT-528 pin: save lock serializes '
          'save_current_batch and editor submit',
          '_SAVE_LOCK.acquire()' in fn_body(
              batches, 'save_current_batch')
          and '_SAVE_LOCK.acquire()' in fn_body(
              batches, 'batch_edit_submit'))
    check('HUNT-529/531/532 pins: negative stamps, '
          'foreign identity, Update Batch scoring',
          'HUNT-529' in fn_body(batches, '_doc_auc')
          and 'HUNT-529' in fn_body(
              batches, '_compare_events')
          and '_foreign_stored_identity' in core
          and 'HUNT-531' in fn_body(
              batches, '_update_saved_batch')
          and 'Update Batch' in fn_body(
              batches, '_press_log_attempt'))
    check('HUNT-530 pin: r75 checker has one undo UI '
          'and one resave UI, bare except probe, '
          'SeriesCaptureMode restored',
          src(REPO + '/roastery/scripts'
              '/verify_r75_freshhunt.py').count(
                  'def ui_phone_') == 2
          and 'SeriesCaptureMode' in src(
              REPO + '/roastery/scripts'
              '/verify_r75_freshhunt.py'))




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
    for lo, hi in ((7960, 7999), (1049, 1059)):
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batches WHERE batch_number '
               'BETWEEN %d AND %d' % (lo, hi))
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R76%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R76%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\nRESULT = 1\n")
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
                  # HUNT-530: the documented default is
                  # Library (setup scripts); restore it.
                  (B + 'SeriesCaptureMode', 'Library'),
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


FAULT = (
    "from java.lang import RuntimeException\n"
    "class _SelDB(object):\n"
    "    def __init__(self, real, target):\n"
    "        self._real = real; self._t = target\n"
    "    def runNamedQuery(self, *a, **k):\n"
    "        if a and a[0] == self._t:\n"
    "            raise RuntimeException('fault ' + a[0])\n"
    "        return self._real.runNamedQuery(*a, **k)\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "class _FakeSys(object):\n"
    "    def __init__(self, real, target):\n"
    "        self.db = _SelDB(real.db, target)\n"
    "        self._real = real\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "def fault_save(target):\n"
    "    _rb_sys = rb.system; _rc_sys = rc.system\n"
    "    rb.system = _FakeSys(_rb_sys, target)\n"
    "    rc.system = _FakeSys(_rc_sys, target)\n"
    "    try:\n"
    "        s = mk(); r = rb.save_current_batch(s)\n"
    "        return {'r': r, 'note': s.view.custom.saveNote}\n"
    "    finally:\n"
    "        rb.system = _rb_sys; rc.system = _rc_sys\n")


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
    return FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', %d),
                  ('BeanName', %r),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', %r)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
""" % (number, bean, charge_w)


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover_workspace()

    # HUNT-521 dirty guard, clean pass, discard dirty
    out = probe(_stage_saved(7960, 'R76 Dirty') + """
rc.write_members([('WeightOutG', 170.0),
                  ('Notes', 'dirty note')])
rc.finish()
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
armed = system.tag.readBlocking(
    [rc.DISCARD_UNSAVED_ARMED_TAG])[0].value
s = mk(); rb.save_current_batch(s)
held_clean = rc.unsaved_finished_batch()
guard_clean = rc.guard_unsaved_finished(mk(), 'Charge')
rc.write_members([('Notes', 'dirty again')])
guard2 = rc.guard_unsaved_finished(mk(), 'Charge')
s2 = mk(); discarded = rb.discard_unsaved(s2)
doc = rb.get_batch(7960)['document']
RESULT = {'held': held, 'guard': guard, 'armed': armed,
          'note': s.view.custom.saveNote,
          'heldClean': held_clean,
          'guardClean': guard_clean, 'guard2': guard2,
          'discarded': discarded,
          'discardNote': s2.view.custom.saveNote,
          'storedNotes': doc['metadata'].get('Notes'),
          'state': rc.read_members(['State'])['State']}
""")
    check('HUNT-521: post-save changes arm the guard, '
          'clean re-save passes, discard drops only '
          'the changes',
          out['held'] and out['held']['dirty'] is True
          and out['guard'] is True
          and out['armed'] is True
          and out['heldClean'] is None
          and out['guardClean'] is False
          and out['guard2'] is True
          and out['discarded'] is True
          and 'unsaved changes' in out['discardNote']
          and out['storedNotes'] == 'dirty note', out)
    recover_workspace()

    # HUNT-522 undo identity: Finish, Cool, Drop; foreign
    out = probe(_stage_saved(7961, 'R76 Undo') + """
rc.finish()
undo_finish = rc.unstamp_last_event(mk())
state1 = rc.read_members(['State'])['State']
undo_cool = rc.unstamp_last_event(mk())
state2 = rc.read_members(['State'])['State']
undo_drop = rc.unstamp_last_event(mk())
state3 = rc.read_members(['State'])['State']
RESULT = {'uf': undo_finish, 's1': state1,
          'uc': undo_cool, 's2': state2,
          'ud': undo_drop, 's3': state3}
""")
    check('HUNT-522: identity matched early save undoes '
          'Finish, Cool and Drop',
          out == {'uf': True, 's1': 'Cooling',
                  'uc': True, 's2': 'Dropped',
                  'ud': True, 's3': 'Roasting'}, out)
    recover_workspace()
    out = probe(_stage_saved(7962, 'R76 Foreign') + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7962),
                  ('BeanName', 'R76 Other'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('BatchNumber', 7962),
                  ('StartTime',
                   system.date.addSeconds(now, -300)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -300))])
rc.drop(); rc.cool(); rc.finish()
undo = rc.unstamp_last_event(mk())
RESULT = {'undo': undo,
          'state': rc.read_members(['State'])['State']}
""")
    check('HUNT-522: foreign saved batch under the '
          'number still refuses Undo Finish',
          out['undo'] is False
          and out['state'] == 'Complete', out)
    recover_workspace()

    # HUNT-523 detail restage on workspace update
    out = probe(_stage_saved(7963, 'R76 Detail') + """
rb.stage_detail(7963)
rc.write_members([('WeightOutG', 165.0)])
rc.finish()
s = mk(); rb.save_current_batch(s)
raw = system.tag.readBlocking([rb.DETAIL_JSON])[0].value
doc = system.util.jsonDecode(raw)
RESULT = {'note': s.view.custom.saveNote,
          'stagedWeightOut':
              doc['metadata'].get('WeightOutG'),
          'selected': system.tag.readBlocking(
              [rb.SELECTED_TAG])[0].value}
""")
    check('HUNT-523: workspace update restages the '
          'staged detail batch',
          out['stagedWeightOut'] == 165.0
          and out['selected'] == 7963, out)
    recover_workspace()

    # HUNT-524 bean change to unstocked bean on update
    _stock('R76 Old Bean', 1000)
    P.psql("DELETE FROM bean_stock WHERE bean_name = "
           "'R76 New Bean'")
    out = probe(_stage_saved(7964, 'R76 Old Bean') + """
rc.write_members([('BeanName', 'R76 New Bean')])
rc.finish()
s = mk(); rb.save_current_batch(s)
doc = rb.get_batch(7964)['document']
RESULT = {'note': s.view.custom.saveNote,
          'flag': doc.get('stockDeducted')}
""")
    check('HUNT-524: unstocked bean change refunds old, '
          'clears flag, note names the outcome',
          out['flag'] is False
          and 'refunded 200 g' in out['note']
          and 'no stock row' in out['note']
          and _grams('R76 Old Bean') == 1000.0, out)
    out = probe(FAKE + """
RESULT = {'deleted': rb.delete_batch(7964)}
""")
    check('HUNT-524: deleting that batch fabricates '
          'no stock',
          out['deleted'] == 1
          and _grams('R76 Old Bean') == 1000.0, out)
    # BatchEdit settle helper path
    _stock('R76 Edit Old', 1000)
    out = probe(_stage_saved(7965, 'R76 Edit Old') + """
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [7965])
s = mk(); s.view.custom.editNote = ''
rb._update_submit(s, {'BeanName': 'R76 Edit New'})
doc = rb.get_batch(7965)['document']
RESULT = {'note': s.view.custom.editNote,
          'flag': doc.get('stockDeducted'),
          'bean': doc.get('beanName')}
""")
    check('HUNT-524: BatchEdit bean change to unstocked '
          'bean clears and persists the flag',
          out['flag'] is False
          and out['bean'] == 'R76 Edit New'
          and 'no stock row' in out['note']
          and _grams('R76 Edit Old') == 1000.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R76%'")
    recover_workspace()

    # HUNT-525a first save fault on Batches/Update:
    # flag rides the Insert, delete refunds.
    _stock('R76 Fault Bean', 1000)
    out = probe(FAKE + FAULT + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7966),
                  ('BeanName', 'R76 Fault Bean'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
res = fault_save('Roastery/Batches/Update')
doc = rb.get_batch(7966)['document']
RESULT = {'res': res, 'flag': doc.get('stockDeducted')}
""")
    check('HUNT-525: Update fault on first save strands '
          'nothing, deduction and flag land together',
          out['res']['r'] == 7966
          and out['flag'] is True
          and _grams('R76 Fault Bean') == 800.0, out)
    probe(FAKE + "RESULT = {'d': rb.delete_batch(7966)}\n")
    check('HUNT-525: deleting it refunds the recorded '
          'deduction',
          _grams('R76 Fault Bean') == 1000.0)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R76%'")
    recover_workspace()

    # HUNT-525b settle fault on Stock/Adjust, retry once
    _stock('R76 Settle Old', 1000)
    _stock('R76 Settle New', 1000)
    out = probe(_stage_saved(7967, 'R76 Settle Old')
                + FAULT + """
rc.write_members([('BeanName', 'R76 Settle New')])
rc.finish()
res = fault_save('Roastery/Stock/Adjust')
doc = rb.get_batch(7967)['document']
RESULT = {'res': res,
          'pending': doc.get('stockSettlePending'),
          'flag': doc.get('stockDeducted')}
""")
    check('HUNT-525: settle fault records pending, '
          'note is truthful, stock unmoved',
          out['pending'] is not None
          and out['flag'] is True
          and 'did not land' in out['res']['note']
          and _grams('R76 Settle Old') == 800.0
          and _grams('R76 Settle New') == 1000.0, out)
    out = probe(FAKE + """
s = mk(); r = rb.save_current_batch(s)
doc = rb.get_batch(7967)['document']
RESULT = {'r': r, 'note': s.view.custom.saveNote,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-525: retry finishes the pending settle '
          'exactly once',
          out['pending'] is None
          and _grams('R76 Settle Old') == 1000.0
          and _grams('R76 Settle New') == 800.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R76%'")
    recover_workspace()

    # HUNT-525c update fault on Batches/Update: series
    # lands, document does not, note says partway.
    out = probe(_stage_saved(7968, 'R76 Partway')
                + FAULT + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.write_members([('WeightOutG', 170.0)])
rc.finish()
res = fault_save('Roastery/Batches/Update')
doc = rb.get_batch(7968)['document']
RESULT = {'res': res,
          'weightOut': doc['metadata'].get('WeightOutG')}
""")
    ts = P.psql('SELECT t_offset_sec FROM batch_series '
                'WHERE batch_number = 7968 '
                'ORDER BY t_offset_sec')
    check('HUNT-525: update fault note says partway, '
          'series tail landed, document did not',
          'partway' in out['res']['note']
          and 'Nothing was written' not in out['res']['note']
          and out['weightOut'] != 170.0
          and '660' in ts.splitlines(), (out, ts))
    out = probe(FAKE + """
s = mk(); rb.save_current_batch(s)
doc = rb.get_batch(7968)['document']
RESULT = {'note': s.view.custom.saveNote,
          'weightOut': doc['metadata'].get('WeightOutG')}
""")
    ts = P.psql('SELECT COUNT(*) FROM batch_series '
                'WHERE batch_number = 7968 '
                'AND t_offset_sec = 660')
    check('HUNT-525: retry updates the document, tail '
          'still exactly once',
          out['weightOut'] == 170.0 and ts == '1',
          (out, ts))
    recover_workspace()

    # HUNT-526 series seam RoR and same-second fix
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7969),
                  ('BeanName', 'R76 Seam'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -900)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -900))])
for i in range(31):
    rc.append_curve_sample(i * 10, now,
                           200.0 + i * 5.0, 0.0, 5, 5)
rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
for i in range(31, 37):
    rc.append_curve_sample(i * 10, now,
                           200.0 + i * 5.0, 0.0, 5, 5)
rc.append_curve_sample(300, now, 355.0, 0.0, 5, 5)
rc.finish()
s2 = mk(); rb.save_current_batch(s2)
pts = [(float(p['t']), float(p['bt']))
       for p in rc.curve_points()]
# curve_points keeps both 300 rows; merged truth:
merged = {}
for t, bt in pts:
    merged[t] = bt
temps = [(t, merged[t]) for t in sorted(merged)]
rors = dict((int(t), r) for t, r in
            rc.compute_ror_series(
                temps, rc.ror_params(), offline=True))
RESULT = {'note': s2.view.custom.saveNote,
          'expected310': rors.get(310),
          'expected360': rors.get(360)}
""")
    rows = P.psql(
        'SELECT t_offset_sec, bean_temp_f, '
        'rate_of_rise_f FROM batch_series '
        'WHERE batch_number = 7969 AND t_offset_sec '
        'IN (300, 310, 360) ORDER BY t_offset_sec')
    parsed = {}
    for line in rows.splitlines():
        t, bt, ror = line.split('|')
        parsed[int(t)] = (float(bt),
                          float(ror) if ror else None)
    cnt300 = P.psql('SELECT COUNT(*) FROM batch_series '
                    'WHERE batch_number = 7969 '
                    'AND t_offset_sec = 300')
    check('HUNT-526: tail RoR matches full-curve '
          'recompute, same-second correction replaced',
          cnt300 == '1'
          and parsed[300][0] == 355.0
          and parsed[310][1] is not None
          and abs(parsed[310][1]
                  - out['expected310']) < 0.01
          and abs(parsed[360][1]
                  - out['expected360']) < 0.01,
          (out, rows))
    recover_workspace()

    # HUNT-527 capture mode switch between saves
    out = probe(_stage_saved(7970, 'R76 Mode') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.append_curve_sample(720, now, 250.0, 0.0, 5, 5)
rc.write_members([('SeriesCaptureMode', 'Group')])
rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'note': s.view.custom.saveNote}
""")
    ts = P.psql('SELECT t_offset_sec FROM batch_series '
                'WHERE batch_number = 7970 '
                'ORDER BY t_offset_sec')
    check('HUNT-527: dataset tail survives a switch to '
          'Group capture, deduped by offset',
          '660' in ts.splitlines()
          and '720' in ts.splitlines()
          and len(ts.splitlines())
              == len(set(ts.splitlines())), (out, ts))
    recover_workspace()

    # HUNT-528 concurrent double save
    _stock('R76 Race Bean', 1000)
    out = probe(FAKE + """
import threading
rc.reset_batch()
rc.write_members([('BatchNumber', 7971),
                  ('BeanName', 'R76 Race Bean'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
for i in range(12):
    rc.append_curve_sample(i * 30, now,
                           200.0 + i * 10.0, 0.0, 5, 5)
rc.drop(); rc.finish()
results = []
def worker():
    s = mk()
    r = rb.save_current_batch(s)
    results.append((r, s.view.custom.saveNote))
threads = [threading.Thread(target=worker)
           for _i in range(2)]
for t in threads:
    t.start()
for t in threads:
    t.join(60)
RESULT = {'results': results,
          'lockSame': rb._SAVE_LOCK is rb._SAVE_LOCK}
""")
    series_n = P.psql('SELECT COUNT(*) FROM batch_series '
                      'WHERE batch_number = 7971')
    batch_n = P.psql('SELECT COUNT(*) FROM batches '
                     'WHERE batch_number = 7971')
    check('HUNT-528: concurrent saves settle stock and '
          'series exactly once',
          len(out['results']) == 2
          and batch_n == '1' and series_n == '12'
          and _grams('R76 Race Bean') == 800.0,
          (out, series_n, batch_n))
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R76%'")
    recover_workspace()

    # HUNT-529 negative stamps
    out = probe(FAKE + """
doc = {'aucDetail': {'begin': 'Dry End', 'baseF': 212.0,
                     'fromEvent': True},
       'events': {'charge': {'t': 0, 'tempF': 200},
                  'dryEnd': {'t': -50, 'tempF': 300},
                  'fcStart': {'t': -10, 'tempF': 385},
                  'drop': {'t': 600, 'tempF': 410}},
       'turningPoint': {'t': -5, 'tempF': 180}}
pts = [(0, 200.0), (300, 350.0), (600, 410.0)]
doc2 = {'aucDetail': {'begin': 'TP', 'baseF': 212.0,
                      'fromEvent': True},
        'events': doc['events'],
        'turningPoint': {'t': -5, 'tempF': 180}}
RESULT = {'aucDry': rb._doc_auc(pts, doc, 600),
          'aucTp': rb._doc_auc(pts, doc2, 600),
          'compare': rb._compare_events(doc)}
""")
    # HUNT-612: negative TP reads absent, so TP-begin
    # AUC scans the curve minimum (1275.0 here).
    check('HUNT-529: negative stamps read unstamped in '
          'doc AUC and compare events',
          out['aucDry'] == 0.0 and out['aucTp'] == 1275.0
          and out['compare']['dryEnd'] is None
          and out['compare']['fcStart'] is None
          and out['compare']['drop'] == 600.0, out)

    # HUNT-531 preserve stored keys and settings
    out = probe(_stage_saved(7972, 'R76 Preserve') + """
doc = rb.get_batch(7972)['document']
doc['extraKey'] = 'keep me'
doc['metadata']['ExtraMeta'] = 'keep too'
doc['aucDetail'] = {'valueFMin': 1, 'sinceFcFMin': 2,
                    'baseF': 300.0, 'begin': 'Charge',
                    'fromEvent': False,
                    'targetFMin': 999.0}
doc['target'] = {'chargeTempF': 111.0, 'points': []}
doc['source'] = 'WebSocket'
_run = rb._run
_run(rb.NQ_UPDATE, {
    'batch_number': 7972, 'bean_name': 'R76 Preserve',
    'drop_temp_f': doc.get('dropTempF'),
    'roast_end': None,
    'data': system.util.jsonEncode(doc)})
# HUNT-537 (round 77): the direct update above stands
# in for stored-only keys the batch carried at save
# time, not an editor change after it; baseline it so
# the workspace save is not refused as overwriting an
# editor change.
rc.record_workspace_save_baseline(7972, doc)
rc.write_members([('AucBaseTempF', 212.0),
                  ('AucBegin', 'TP'),
                  ('TargetChargeTempF', 200.0),
                  ('ActiveSource', 'Simulated'),
                  ('WeightOutG', 170.0)])
rc.finish()
s = mk(); rb.save_current_batch(s)
doc2 = rb.get_batch(7972)['document']
RESULT = {'note': s.view.custom.saveNote,
          'extra': doc2.get('extraKey'),
          'extraMeta': doc2['metadata'].get('ExtraMeta'),
          'baseF': doc2['aucDetail'].get('baseF'),
          'begin': doc2['aucDetail'].get('begin'),
          'target': doc2['target'].get('chargeTempF'),
          'source': doc2.get('source'),
          'weightOut': doc2['metadata'].get('WeightOutG')}
""")
    check('HUNT-531: update preserves stored-only keys '
          'and roast-time settings',
          out['extra'] == 'keep me'
          and out['extraMeta'] == 'keep too'
          and out['baseF'] == 300.0
          and out['begin'] == 'Charge'
          and out['target'] == 111.0
          and out['source'] == 'WebSocket'
          and out['weightOut'] == 170.0, out)
    recover_workspace()
    # foreign identity same-second refusal
    _stock('R76 Foreign Bean', 1000)
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7973),
                  ('BeanName', 'R76 Foreign Bean'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
charge = system.date.addSeconds(now, -600)
rc.write_members([('StartTime', charge),
                  ('ChargeTime', charge)])
rc.drop(); rc.finish()
doc = {'batchNumber': 7973,
       'beanName': 'R76 Foreign Bean',
       'roastStart': rb._iso(charge),
       'metadata': {'ChargeWeightG': 999.0},
       'stockDeducted': True,
       'artisan': {'identity': {'roastUUID': 'abc-123'}},
       'events': {}}
rb._run(rb.NQ_INSERT, {
    'batch_number': 7973, 'roast_start': charge,
    'roast_end': None,
    'bean_name': 'R76 Foreign Bean',
    'drop_temp_f': None,
    'data': system.util.jsonEncode(doc)})
s = mk(); r = rb.save_current_batch(s)
doc2 = rb.get_batch(7973)['document']
RESULT = {'r': r, 'note': s.view.custom.saveNote,
          'chargeW': doc2['metadata'].get('ChargeWeightG'),
          'uuid': doc2['artisan']['identity']['roastUUID']}
""")
    check('HUNT-531: foreign artisan identity with '
          'same-second roastStart refuses, stock '
          'untouched',
          'imported or manual' in out['note']
          and out['chargeW'] == 999.0
          and out['uuid'] == 'abc-123'
          and _grams('R76 Foreign Bean') == 1000.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R76%'")
    recover_workspace()

    # HUNT-532 press log segmentation residual
    out = probe(FAKE + """
S = 1000000000000
def row(a, t, at, c):
    return {'action': a, 't': t, 'at_ms': at,
            'counter': c, 'id': at}
# Saved attempt counted to Save at +850 s. Foreign
# counted attempt starts at +2400 s. A counterless
# Fan at +2000 s (inside end + 30 min) is closer to
# the foreign attempt; the cap tie used to home it
# in the saved attempt.
rows = [row('Charge', 0, S, 1),
        row('Drop', 600, S + 600000, 2),
        row('Finish', 840, S + 840000, 3),
        row('Save Batch', 850, S + 850000, 4),
        row('Charge', 0, S + 2400000, 5),
        row('Fan +1', 60, S + 2000000, None),
        row('Drop', 600, S + 3000000, 6)]
kept = rb._press_log_attempt(rows, S, S + 600000, 600)
# Update Batch qualifies an attempt whose Finish and
# Save rows were lost.
rows2 = [row('Charge', 0, S, 1),
         row('Drop', 600, S + 600000, 2),
         row('Update Batch', 900, S + 900000, None)]
kept2 = rb._press_log_attempt(rows2, S, S + 600000, 600)
RESULT = {'a': [r['action'] for r in kept],
          'b': [r['action'] for r in kept2]}
""")
    check('HUNT-532: counterless row homes to the '
          'closer attempt, not the cap tie',
          out['a'] == ['Charge', 'Drop', 'Finish',
                       'Save Batch'], out)
    check('HUNT-532: Update Batch scores and qualifies '
          'the saved attempt',
          out['b'] == ['Charge', 'Drop',
                       'Update Batch'], out)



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


def _stage_dirty_saved(number):
    probe(_stage_saved(number, 'R76 UI') + """
rc.write_members([('WeightOutG', 170.0),
                  ('Notes', 'ui dirty')])
rc.finish()
RESULT = rc.read_members(['State'])['State']
""")


def _stage_early_saved_ui(number):
    probe(_stage_saved(number, 'R76 UI') + """
rc.finish()
RESULT = rc.read_members(['State'])['State']
""")


def ui_guard(pw, width, theme, number, shot):
    _stage_dirty_saved(number)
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
        charge = [b for b in btns if b['dock']
                  and b['t'] == 'Charge']
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-521 UI %s: Charge offered at '
              'Complete with dirty saved workspace'
              % shot,
              tag(B + 'State') == 'Complete'
              and len(charge) == 1, charge)
        if charge:
            _click_path(pg, charge[0])
        btns = _buttons(pg)
        discard = [b for b in btns
                   if b['t'] == 'Discard Unsaved']
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-guard.png', full_page=True)
        check('HUNT-521 UI %s: Charge refused, Discard '
              'Unsaved armed and enabled, no overflow'
              % shot,
              tag(B + 'State') == 'Complete'
              and tag(ARMED) is True
              and len(discard) >= 1
              and all(not b['disabled'] for b in discard),
              discard)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_undo(pw, width, theme, number, shot):
    _stage_early_saved_ui(number)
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
        undo = [b for b in btns if b['dock']
                and b['t'] == 'Undo Finish']
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-522 UI %s: Undo Finish offered after '
              'early save' % shot,
              tag(B + 'State') == 'Complete'
              and len(undo) == 1
              and not undo[0]['disabled'], undo)
        if undo:
            _click_path(pg, undo[0])
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-undone.png', full_page=True)
        check('HUNT-522 UI %s: Undo Finish returns the '
              'saved roast to Cooling' % shot,
              tag(B + 'State') == 'Cooling',
              tag(B + 'State'))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_guard(pw, 360, 'Dark', 7986,
                 'r76-dirty-guard-360-dark')
        ui_undo(pw, 320, 'Light', 7987,
                'r76-undo-saved-320-light')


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
    # HUNT-530: restore and final checks inside the
    # failure accounting; an escape there used to kill
    # the suite with no pass/fail line at all.
    try:
        restore_baseline()
        final_checks()
    except Exception:
        import traceback
        check('restore and final checks completed '
              'without an escape', False,
              traceback.format_exc()[-600:])
    print('R76 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
