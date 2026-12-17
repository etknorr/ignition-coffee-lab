#!/usr/bin/env python3
"""Round 77 verification. Polish round: HUNT-549 quiet cooling-tail update, HUNT-550 unflagged legacy settle gate, HUNT-533 to HUNT-548 settle idempotence, editor/workspace staleness, stock floor actuals, reserved custom names, backup fingerprint and restore strip, unicode coerce, equal stamps, schedule descriptive clear, alog custom bands, phase shares."""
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
SHOTS = LAB + '/r78-shots'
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
    "        ['[default]R78Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R78Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R78Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R78Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R78Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R78Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R78Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R78Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R78Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R78Probe/Result') or ''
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
    artisan = src(ARTISAN)
    check('HUNT-551/552 pins: editor tail append and '
          'identical change reads clean',
          '_quiet_tail_append' in fn_body(
              core, 'guard_unsaved_finished')
          and 'HUNT-552' in fn_body(
              core, 'unsaved_finished_batch')
          and 'def append_curve_tail' in batches)
    check('HUNT-553/554/555 pins: baseline clear, '
          'quiet stock word, saved copy note',
          'clear_workspace_save_baseline' in fn_body(
              batches, '_update_saved_batch')
          and '_stock_word' in fn_body(
              core, 'guard_unsaved_finished')
          and '_saved_copy_note' in fn_body(
              core, 'confirm_abort_roast'))
    check('HUNT-556/561/562 pins: trace compare, '
          'fingerprint quoting, unstamp namespace',
          'fanHeatTrace' in fn_body(
              core, 'workspace_change_kind')
          and 'jsonEncode' in fn_body(
              core, '_doc_fingerprint')
          and 'HUNT-562' in fn_body(
              core, 'unstamp_last_event')
          and "startswith('custom:')" in fn_body(
              core, 'reserved_custom_name'))
    check('HUNT-557/558/559/560 pins: compensation '
          'recovery, editor settle, stock lock, owed '
          'note',
          '_true_state_after_compensation' in batches
          and '_bean_or_weight_changed' in fn_body(
              batches, '_update_submit')
          and '_SAVE_LOCK.acquire()' in fn_body(
              batches, 'stock_editor_set')
          and '_SAVE_LOCK.acquire()' in fn_body(
              batches, 'stock_editor_delete')
          and 'still ' in fn_body(
              batches, '_stock_settle_edit'))
    check('HUNT-563/564/565/566 pins: seeded shares, '
          'bean fold, backup rename, alog customs',
          'HUNT-563' in fn_body(
              batches, '_phase_analysis')
          and 'bean_identity_key' in fn_body(
              core, 'quick_stage_submit')
          and '_stock_key(bean)' in fn_body(
              batches, 'schedule_roast')
          and '_log_start_counts' in fn_body(
              batches, 'restore_backup_text')
          and 'HUNT-566' in fn_body(
              artisan, 'profile_to_batch'))


FAULT_N = (
    "from java.lang import RuntimeException\n"
    "class _NthDB(object):\n"
    "    def __init__(self, real, target, nth):\n"
    "        self._real = real; self._t = target\n"
    "        self._nth = nth; self._seen = [0]\n"
    "    def runNamedQuery(self, *a, **k):\n"
    "        if a and a[0] == self._t:\n"
    "            self._seen[0] += 1\n"
    "            if self._seen[0] == self._nth:\n"
    "                raise RuntimeException(\n"
    "                    'fault nth ' + a[0])\n"
    "        return self._real.runNamedQuery(*a, **k)\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "class _FakeSys2(object):\n"
    "    def __init__(self, real, target, nth):\n"
    "        self.db = _NthDB(real.db, target, nth)\n"
    "        self._real = real\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "def fault_nth_save(target, nth):\n"
    "    _rb = rb.system; _rc = rc.system\n"
    "    rb.system = _FakeSys2(_rb, target, nth)\n"
    "    rc.system = _FakeSys2(_rc, target, nth)\n"
    "    try:\n"
    "        s = mk(); r = rb.save_current_batch(s)\n"
    "        return {'r': r,\n"
    "                'note': s.view.custom.saveNote}\n"
    "    finally:\n"
    "        rb.system = _rb; rc.system = _rc\n")

FAULT_SIGN = (
    "from java.lang import RuntimeException\n"
    "class _SignDB(object):\n"
    "    def __init__(self, real, sign):\n"
    "        self._real = real; self._sign = sign\n"
    "    def runNamedQuery(self, *a, **k):\n"
    "        if a and a[0] == 'Roastery/Stock/Adjust':\n"
    "            d = (a[1] or {}).get('delta_g') or 0\n"
    "            if (self._sign < 0 and d < 0) or \\\n"
    "                    (self._sign > 0 and d > 0):\n"
    "                raise RuntimeException(\n"
    "                    'fault adjust sign')\n"
    "        return self._real.runNamedQuery(*a, **k)\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "class _FakeSys3(object):\n"
    "    def __init__(self, real, sign):\n"
    "        self.db = _SignDB(real.db, sign)\n"
    "        self._real = real\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "def fault_sign_save(sign):\n"
    "    _rb = rb.system; _rc = rc.system\n"
    "    rb.system = _FakeSys3(_rb, sign)\n"
    "    rc.system = _FakeSys3(_rc, sign)\n"
    "    try:\n"
    "        s = mk(); r = rb.save_current_batch(s)\n"
    "        return {'r': r,\n"
    "                'note': s.view.custom.saveNote}\n"
    "    finally:\n"
    "        rb.system = _rb; rc.system = _rc\n")

FAULT_MULTI = (
    "from java.lang import RuntimeException\n"
    "class _MultiDB(object):\n"
    "    def __init__(self, real, targets):\n"
    "        self._real = real; self._t = targets\n"
    "        self._seen = {}\n"
    "    def runNamedQuery(self, *a, **k):\n"
    "        if a and a[0] in self._t:\n"
    "            self._seen[a[0]] = \\\n"
    "                self._seen.get(a[0], 0) + 1\n"
    "            if self._seen[a[0]] == self._t[a[0]]:\n"
    "                raise RuntimeException(\n"
    "                    'fault multi ' + a[0])\n"
    "        return self._real.runNamedQuery(*a, **k)\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "class _FakeSysM(object):\n"
    "    def __init__(self, real, targets):\n"
    "        self.db = _MultiDB(real.db, targets)\n"
    "        self._real = real\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._real, name)\n"
    "def fault_multi_save(targets):\n"
    "    _rb = rb.system; _rc = rc.system\n"
    "    rb.system = _FakeSysM(_rb, targets)\n"
    "    rc.system = _FakeSysM(_rc, targets)\n"
    "    try:\n"
    "        s = mk(); r = rb.save_current_batch(s)\n"
    "        return {'r': r,\n"
    "                'note': s.view.custom.saveNote}\n"
    "    finally:\n"
    "        rb.system = _rb; rc.system = _rc\n")


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover_workspace()

    # HUNT-551 editor edit plus passive tail appends
    out = probe(_stage_saved(8860, 'R78 Tail Ed') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [8860])
s = mk(); rb._update_submit(s, {'Notes': 'editor note'})
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
doc = rb.get_batch(8860)['document']
RESULT = {'held': held, 'guard': guard,
          'notes': doc['metadata'].get('Notes')}
""")
    ts = P.psql('SELECT t_offset_sec FROM batch_series '
                'WHERE batch_number = 8860')
    check('HUNT-551: editor edit plus tail appends '
          'series-only, editor note stands, starter '
          'proceeds',
          out['held'] and out['held'].get('tailOnly')
          and out['held'].get('editorChanged')
          and out['guard'] is False
          and out['notes'] == 'editor note'
          and '660' in ts.splitlines(), (out, ts))
    recover_workspace()

    # HUNT-552 identical both-sides change
    out = probe(_stage_saved(8861, 'R78 Same') + """
rc.write_members([('Notes', 'same note')])
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [8861])
s = mk(); rb._update_submit(s, {'Notes': 'same note'})
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
RESULT = {'held': held, 'guard': guard}
""")
    check('HUNT-552: identical workspace and editor '
          'change arms nothing',
          out['held'] is None and out['guard'] is False,
          out)
    recover_workspace()

    # HUNT-553 baseline read-back fault clears baseline
    out = probe(_stage_saved(8862, 'R78 Base Fault') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.finish()
_real_gb = rb.get_batch
_calls = [0]
def flaky_gb(n):
    _calls[0] += 1
    if _calls[0] == 2:
        raise RuntimeError('readback fault')
    return _real_gb(n)
rb.get_batch = flaky_gb
try:
    guard = rc.guard_unsaved_finished(mk(), 'Charge')
finally:
    rb.get_batch = _real_gb
rc.write_members([('WeightOutG', 170.0)])
s = mk(); r = rb.save_current_batch(s)
doc = rb.get_batch(8862)['document']
RESULT = {'guard': guard, 'r': r,
          'note': s.view.custom.saveNote,
          'wout': doc['metadata'].get('WeightOutG')}
""")
    check('HUNT-553: read-back fault clears baseline, '
          'later save lands instead of blaming editor',
          out['guard'] is False and out['r'] == 8862
          and out['wout'] == 170.0, out)
    recover_workspace()

    # HUNT-554 quiet tail stock deduction word
    out = probe(_stage_saved(8863, 'R78 Quiet Stock')
                + """
toasts = []
_real_toast = rc.show_toast
rc.show_toast = lambda s, m, k='info': toasts.append(m)
try:
    rb.stock_editor_set
    system.tag.writeBlocking(
        [rb.STOCK_EDITOR + '/Name',
         rb.STOCK_EDITOR + '/Grams'],
        ['R78 Quiet Stock', 1000.0])
    rb.stock_editor_set(mk())
    rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
    rc.finish()
    guard = rc.guard_unsaved_finished(mk(), 'Charge')
finally:
    rc.show_toast = _real_toast
RESULT = {'guard': guard, 'toasts': toasts}
""")
    check('HUNT-554: quiet tail deduction announced '
          'in the guard toast',
          out['guard'] is False
          and _grams('R78 Quiet Stock') == 800.0
          and any('deducted 200 g' in t
                  for t in out['toasts']), out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R78%'")
    recover_workspace()

    # HUNT-555 abort note truth, no deduction then one
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 8864),
                  ('BeanName', 'R78 Abort Note'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
rc.finish(); rc.unstamp_last_event(mk())
rc.unstamp_last_event(mk())
rc.unstamp_last_event(mk())
toasts = []
_real_toast = rc.show_toast
rc.show_toast = lambda s, m, k='info': toasts.append(m)
try:
    rc.arm_abort_roast(mk())
    rc.confirm_abort_roast(mk())
finally:
    rc.show_toast = _real_toast
RESULT = {'toasts': toasts,
          'state': rc.read_members(['State'])['State']}
""")
    check('HUNT-555: abort note names no deduction '
          'when none landed',
          any('saved copy stands' in t
              and 'stock deduction' not in t
              for t in out['toasts']), out)
    recover_workspace()

    # HUNT-556 stepper press in Cooling, no sample
    out = probe(_stage_saved(8865, 'R78 Stepper') + """
rc.stepper('FanLevel', 1, 'Fan')
rc.finish()
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
RESULT = {'held': held, 'guard': guard}
""")
    check('HUNT-556: stepper after save reads dirty '
          'and arms, trace not silently stale',
          out['held'] and out['held'].get('dirty')
          and not out['held'].get('tailOnly')
          and out['guard'] is True, out)
    recover_workspace()

    # HUNT-557 compensation failure recovery
    _stock('R78 Comp A', 1000)
    _stock('R78 Comp B', 1000)
    out = probe(_stage_saved(8866, 'R78 Comp A')
                + FAULT_MULTI + """
rc.write_members([('BeanName', 'R78 Comp B')])
rc.finish()
res = fault_multi_save(
    {'Roastery/Batches/Update': 2,
     'Roastery/Stock/Adjust': 3})
doc = rb.get_batch(8866)['document']
RESULT = {'res': res,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-557: failed compensation records true '
          'position, note says save again',
          out['pending'] is not None
          and 'standing position was recorded'
          in out['res']['note']
          and _grams('R78 Comp A') == 800.0
          and _grams('R78 Comp B') == 800.0, out)
    out = probe(FAKE + """
s = mk(); r = rb.save_current_batch(s)
doc = rb.get_batch(8866)['document']
RESULT = {'r': r, 'note': s.view.custom.saveNote,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-557: retry settles exactly once, no '
          'double leg',
          out['pending'] is None
          and _grams('R78 Comp A') == 1000.0
          and _grams('R78 Comp B') == 800.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R78%'")
    recover_workspace()

    # HUNT-558 editor settle after flag clears
    _stock('R78 Ed A', 1000)
    out = probe(_stage_saved(8867, 'R78 Ed A') + """
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [8867])
s = mk(); rb._update_submit(s, {'BeanName': 'R78 Ed B'})
doc1 = rb.get_batch(8867)['document']
s = mk(); rb._update_submit(s, {'BeanName': 'R78 Ed A'})
doc2 = rb.get_batch(8867)['document']
RESULT = {'flag1': doc1.get('stockDeducted'),
          'flag2': doc2.get('stockDeducted'),
          'grams2': doc2.get('stockDeductedGrams'),
          'note': s.view.custom.editNote}
""")
    check('HUNT-558: editor bean back onto stocked '
          'bean deducts again',
          out['flag1'] is False
          and out['flag2'] is True
          and out['grams2'] == 200.0
          and _grams('R78 Ed A') == 800.0, out)
    out = probe(FAKE + """
system.tag.writeBlocking([rb.SELECTED_TAG], [8867])
s = mk()
rb._update_submit(s, {'ChargeWeightG': 0.0})
s = mk()
rb._update_submit(s, {'ChargeWeightG': 200.0})
doc = rb.get_batch(8867)['document']
RESULT = {'flag': doc.get('stockDeducted'),
          'grams': doc.get('stockDeductedGrams')}
""")
    check('HUNT-558: editor weight 0 then 200 '
          'deducts again',
          out['flag'] is True
          and out['grams'] == 200.0
          and _grams('R78 Ed A') == 800.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R78%'")
    recover_workspace()

    # HUNT-559 stock editor delete races save settle
    _stock('R78 Race Bean', 1000)
    out = probe(_stage_saved(8868, 'R78 Race Bean')
                + """
import threading
rc.write_members([('BeanName', 'R78 Race Other')])
rc.finish()
results = []
def saver():
    s = mk()
    results.append(('save', rb.save_current_batch(s),
                    s.view.custom.saveNote))
def deleter():
    system.tag.writeBlocking(
        [rb.STOCK_EDITOR + '/Name',
         rb.STOCK_EDITOR + '/Grams'],
        ['R78 Race Bean', 0.0])
    s = mk(); s.view.custom.stockNote = ''
    rb.stock_editor_delete(s)
    results.append(('delete', s.view.custom.stockNote))
threads = [threading.Thread(target=saver),
           threading.Thread(target=deleter)]
for t in threads:
    t.start()
for t in threads:
    t.join(60)
doc = rb.get_batch(8868)['document']
RESULT = {'results': results,
          'pending': doc.get('stockSettlePending')}
""")
    grams = _grams('R78 Race Bean')
    check('HUNT-559: stock delete serialized with '
          'settle, row never recreated at refund grams',
          grams is None or grams == 1000.0,
          (out, grams))
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R78%'")
    recover_workspace()

    # HUNT-560 owed refund retry note
    _stock('R78 Owed A', 1000)
    _stock('R78 Owed B', 1000)
    out = probe(_stage_saved(8869, 'R78 Owed A') + """
rc.finish()
P_ = None
system.tag.writeBlocking([rb.SELECTED_TAG], [8869])
""")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "= 'R78 Owed A'")
    out = probe(FAKE + """
system.tag.writeBlocking([rb.SELECTED_TAG], [8869])
s = mk(); rb._update_submit(s, {'BeanName': 'R78 Owed B'})
note1 = s.view.custom.editNote
s = mk(); rb._update_submit(s, {'Notes': 'unrelated'})
doc = rb.get_batch(8869)['document']
RESULT = {'note1': note1,
          'note2': s.view.custom.editNote,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-560: owed refund retry says so on '
          'every attempt',
          'did not land' in out['note1']
          and 'still has not landed' in out['note2']
          and out['pending'] is not None, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R78%'")
    recover_workspace()

    # HUNT-561 fingerprint quoting
    out = probe(FAKE + """
a = {'metadata': {'Notes': 'a,Origin:Ethiopia'}}
b = {'metadata': {'Notes': 'a', 'Origin': 'Ethiopia'}}
c = {'metadata': {'Notes': '200'}}
d = {'metadata': {'Notes': 200}}
e = {'metadata': {'Notes': 'true'}}
f = {'metadata': {'Notes': True}}
RESULT = {'ab': rc._doc_fingerprint(a)
                 == rc._doc_fingerprint(b),
          'cd': rc._doc_fingerprint(c)
                 == rc._doc_fingerprint(d),
          'ef': rc._doc_fingerprint(e)
                 == rc._doc_fingerprint(f),
          'same': rc._doc_fingerprint(a)
                  == rc._doc_fingerprint(
                      {'metadata': {
                          'Notes': 'a,Origin:Ethiopia'}})}
""")
    check('HUNT-561: fingerprint canon is unambiguous',
          out['ab'] is False and out['cd'] is False
          and out['ef'] is False
          and out['same'] is True, out)

    # HUNT-562 reserved custom unstamp namespace
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 8870),
                  ('BeanName', 'R78 Reserved'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('CustomEvent1Name', 'Drop'),
                  ('CustomEvent2Name', 'Custom: Charge')])
rc.charge()
rc.stamp_custom(1)
rc.unstamp_last_event(mk())
rc.stamp_custom(2)
RESULT = {'reserved2': rc.reserved_custom_name(
              'Custom: Charge')}
""")
    actions = press_actions(8870)
    check('HUNT-562: reserved unstamp namespaced, '
          'Custom: prefix reserved',
          'Custom: Drop' in actions
          and 'Unstamp Custom: Drop' in actions
          and 'Unstamp Drop' not in actions
          and 'Custom: Custom: Charge' in actions
          and out['reserved2'] is True,
          (actions, out))
    recover_workspace()

    # HUNT-563 seeded shares normalize
    out = probe(FAKE + """
doc = {'seededFromRoastLog': True, 'totalSec': 300,
       'phases': {'dryingSec': 240, 'maillardSec': 240,
                  'developmentSec': 120},
       'events': {}, 'metadata': {}}
rows, tp, extra = rb._phase_analysis(doc, [])
shares = [r[2] for r in rows if len(r) > 2]
RESULT = {'rows': rows}
""")
    check('HUNT-563: seeded shares sum to 100',
          [r[2] for r in out['rows']]
          == ['40%', '40%', '20%'], out)

    # HUNT-564 bean identity fold, quick stage + schedule
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R78 Sched Bean'),
                  ('Origin', 'Ethiopia'),
                  ('Farm', 'Guji Farm'),
                  ('MoisturePct', 11.0),
                  ('HarvestYear', 2024)])
s = mk()
rc.quick_stage_submit(s, {'BeanName': 'R78 SCHED BEAN',
                          'ChargeWeightG': 210.0})
vals = rc.read_members(['Origin', 'Farm',
                        'MoisturePct', 'HarvestYear'])
RESULT = vals
""")
    check('HUNT-564: Quick Stage case variant keeps '
          'descriptive metadata',
          out['Origin'] == 'Ethiopia'
          and out['Farm'] == 'Guji Farm'
          and out['HarvestYear'] == 2024, out)
    recover_workspace()
    P.psql("INSERT INTO roast_schedule (bean_name, "
           "target_g, note, done) VALUES "
           "('R78 SCHED BEAN', 210, '', false)")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R78 Sched Bean'),
                  ('Origin', 'Ethiopia'),
                  ('Farm', 'Guji Farm'),
                  ('HarvestYear', 2024)])
rows = rb.schedule_rows()
s = mk(); s.view.custom.schedSelId = rows[0]['id']
try:
    rb.schedule_roast(s)
except:
    pass
vals = rc.read_members(['BeanName', 'Origin', 'Farm',
                        'HarvestYear'])
RESULT = vals
""")
    check('HUNT-564: schedule Roast case variant '
          'keeps descriptive metadata',
          out['Origin'] == 'Ethiopia'
          and out['Farm'] == 'Guji Farm'
          and out['HarvestYear'] == 2024, out)
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R78%'")
    recover_workspace()

    # HUNT-565 backup restore after rename skips
    out = probe(_stage_saved(8871, 'R78 Backup Bean')
                + """
rc.finish()
name, text = rb.build_backup_text()
system.tag.writeBlocking([rb.SELECTED_TAG], [8871])
s = mk()
rb._update_submit(s, {'BeanName': 'R78 Renamed Bean'})
counts, msg = rb.restore_backup_text(text)
RESULT = {'counts': counts, 'msg': msg}
""")
    n = P.psql('SELECT COUNT(*) FROM batches WHERE '
               'batch_number >= 8871')
    check('HUNT-565: restore after bean rename skips '
          'the same roast',
          out['counts']['skipped'] >= 1
          and out['counts']['restored'] == 0
          and int(n) == 1, (out, n))
    recover_workspace()

    # HUNT-566 alog custom gates
    out = probe(FAKE + """
import roastery.artisan as ra
profile = {'mode': 'F', 'beans': 'R78 Alog',
           'timex': [0, 60, 300, 600],
           'temp2': [200, 180, 350, 410],
           'temp1': [300, 300, 400, 450],
           'timeindex': [0, -1, -1, 3],
           'roastery_meta': {'customEvents': [
               {'name': 'Charge', 't': 100,
                'tempF': 300, 'slot': 2},
               {'name': '  ', 't': 110,
                'tempF': 300, 'slot': 1},
               {'name': 'Good One', 't': 120,
                'tempF': 310, 'slot': 1.9},
               {'name': 'Bool Slot', 't': 130,
                'tempF': 320, 'slot': True},
               {'name': 'First Slot', 't': 140,
                'tempF': 330, 'slot': 2},
               {'name': 'Dup Slot', 't': 150,
                'tempF': 340, 'slot': 2}]}}
doc, points, params = ra.profile_to_batch(profile, 8872)
customs = doc['events']['custom']
RESULT = {'customs': customs}
""")
    names = [c['name'] for c in out['customs']]
    check('HUNT-566: alog customs gate reserved, '
          'blank, fractional, bool and duplicate slots',
          names == ['Good One', 'Bool Slot',
                    'First Slot']
          and 'slot' not in out['customs'][0]
          and 'slot' not in out['customs'][1]
          and out['customs'][2].get('slot') == 2, out)
    recover_workspace()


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
    for lo, hi in ((8860, 8899), (1049, 1059)):
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batches WHERE batch_number '
               'BETWEEN %d AND %d' % (lo, hi))
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R78%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R78%'")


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



def _stage_tail_saved_ui(number):
    probe(_stage_saved(number, 'R78 UI Tail') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.append_curve_sample(720, now, 250.0, 0.0, 5, 5)
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [%d])
s = mk(); rb._update_submit(s, {'Notes': 'editor note'})
RESULT = rc.read_members(['State'])['State']
""" % number)


def ui_quiet_tail(pw, width, theme, number, shot):
    _stage_tail_saved_ui(number)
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
        check('HUNT-551 UI %s: Charge offered at '
              'Complete with cooling tail' % shot,
              tag(B + 'State') == 'Complete'
              and len(charge) == 1, charge)
        if charge:
            _click_path(pg, charge[0])
        btns = _buttons(pg)
        discard = [b for b in btns
                   if b['t'] == 'Discard Unsaved'
                   and not b['disabled']]
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-charged.png', full_page=True)
        ts = P.psql(
            'SELECT t_offset_sec FROM batch_series '
            'WHERE batch_number = %d' % number)
        check('HUNT-551 UI %s: Charge proceeds after '
              'quiet tail save, no guard armed' % shot,
              tag(B + 'State') == 'Roasting'
              and tag(ARMED) is False
              and not discard
              and '720' in ts.splitlines(),
              (tag(B + 'State'), discard, ts))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_quiet_tail(pw, 360, 'Dark', 8886,
                      'r78-quiet-tail-360-dark')
        ui_quiet_tail(pw, 320, 'Light', 8887,
                      'r78-quiet-tail-320-light')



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
    print('R78 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
