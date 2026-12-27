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
SHOTS = LAB + '/r77-shots'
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
    "        ['[default]R77Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R77Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R77Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R77Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R77Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R77Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R77Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R77Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R77Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R77Probe/Result') or ''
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
    check('HUNT-549 pins: tail classification and quiet '
          'update in the guard',
          'HUNT-549' in fn_body(core,
                                'workspace_change_kind')
          and 'by_t[p[' in fn_body(
              core, 'workspace_change_kind')
          and '_quiet_tail_update' in fn_body(
              core, 'guard_unsaved_finished'))
    check('HUNT-533/534/535 pins: position settle, '
          'compensation, delete refunds position only',
          '_stock_position' in batches
          and '_compensate_settle' in fn_body(
              batches, '_update_saved_batch')
          and '_compensate_settle' in fn_body(
              batches, '_update_submit')
          and '_stock_position(doc)' in fn_body(
              batches, '_delete_batch_locked'))
    check('HUNT-536 pins: delete under the save lock, '
          'update rowcount checked',
          '_SAVE_LOCK.acquire()' in fn_body(
              batches, 'delete_batch')
          and 'vanished' in fn_body(
              batches, '_update_saved_batch')
          and '_rows == 0' in fn_body(
              batches, '_update_submit'))
    check('HUNT-537/538 pins: save baseline refusal and '
          'editor opened fingerprint',
          'stored_changed_since_workspace_save' in
          fn_body(batches, '_update_saved_batch')
          and 'opened_fingerprint' in fn_body(
              batches, '_update_submit')
          and '_doc_fingerprint' in fn_body(
              batches, 'editor_refresh'))
    check('HUNT-539/542/544/545 pins: abort note, '
          'unicode coerce, equal stamps, schedule clear',
          'HUNT-539' in fn_body(
              core, 'confirm_abort_roast')
          and 'HUNT-542' in fn_body(core, 'coerce')
          and 'HUNT-544' in fn_body(
              batches, '_apply_events')
          and 'QUICK_STAGE_CLEAR_ON_BEAN_CHANGE' in
          fn_body(batches, 'schedule_roast'))
    check('HUNT-540/541/543 pins: restore strip, '
          'bean+start fingerprint, actual grams',
          "doc.pop('stockSettlePending', None)" in
          fn_body(batches, 'restore_backup_text')
          and 'HUNT-541' in fn_body(
              batches, '_backup_fingerprint')
          and 'stockDeductedGrams' in batches)
    check('HUNT-543 pin: stock_deduct returns actual',
          'HUNT-543' in fn_body(batches, 'stock_deduct')
          and 'stockDeductedGrams' in batches)
    check('HUNT-550 pin: legacy unset position invents '
          'only for flagged documents',
          'HUNT-550' in fn_body(
              batches, '_stock_settle_edit')
          and "if new_doc.get('stockDeducted'):" in
          fn_body(batches, '_stock_settle_edit'))
    check('HUNT-546/547/548 pins: reserved names, alog '
          'custom bands, phase total normalize',
          'reserved_custom_name' in fn_body(
              core, 'validate_backup_settings')
          and 'Custom: ' in fn_body(
              core, 'stamp_custom')
          and 'HUNT-547' in fn_body(
              artisan, 'profile_to_batch')
          and 'HUNT-548' in fn_body(
              batches, '_phase_analysis'))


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


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover_workspace()

    # HUNT-549 quiet tail, then real change arms
    out = probe(_stage_saved(7960, 'R77 Tail') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.append_curve_sample(720, now, 250.0, 0.0, 5, 5)
rc.finish()
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
armed = system.tag.readBlocking(
    [rc.DISCARD_UNSAVED_ARMED_TAG])[0].value
held_after = rc.unsaved_finished_batch()
rc.write_members([('Notes', 'real change')])
guard2 = rc.guard_unsaved_finished(mk(), 'Charge')
RESULT = {'held': held, 'guard': guard,
          'armed': armed, 'heldAfter': held_after,
          'guard2': guard2}
""")
    ts = P.psql('SELECT t_offset_sec FROM batch_series '
                'WHERE batch_number = 7960 '
                'ORDER BY t_offset_sec')
    check('HUNT-549: passive tail quietly re-saves, '
          'starter proceeds, real change still arms',
          out['held'] and out['held'].get('tailOnly')
          and out['guard'] is False
          and out['armed'] is False
          and out['heldAfter'] is None
          and out['guard2'] is True
          and '660' in ts.splitlines()
          and '720' in ts.splitlines(), (out, ts))
    recover_workspace()
    # HUNT-549 follow-up: save in Dropped (the tier2
    # shape), then Cool, Finish and a starter. The curve
    # carries a same-second pair, two temp changes in
    # one elapsed second; the save stores the last of
    # the pair, so the workspace read dirty immediately
    # after saving and Reset armed the guard on the
    # passive cooling tail. The kind read collapses by
    # offset, last wins, like the save. A real WeightOut
    # edit after the quiet update still arms.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7988),
                  ('BeanName', 'R77 Dup Tail'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.append_curve_sample(500, now, 300.0, 0.0, 5, 5)
rc.append_curve_sample(500, now, 305.0, 0.0, 5, 5)
rc.append_curve_sample(560, now, 340.0, 0.0, 5, 5)
rc.drop()
s = mk(); rb.save_current_batch(s)
status, doc = rc._stored_batch_doc(7988)
kind_saved = rc.workspace_change_kind(7988, doc)
rc.cool()
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.finish()
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Reset')
armed = system.tag.readBlocking(
    [rc.DISCARD_UNSAVED_ARMED_TAG])[0].value
rc.write_members([('WeightOutG', 170.0)])
guard2 = rc.guard_unsaved_finished(mk(), 'Reset')
RESULT = {'kindSaved': kind_saved, 'held': held,
          'guard': guard, 'armed': armed,
          'guard2': guard2}
""")
    rows = P.psql('SELECT t_offset_sec, bean_temp_f '
                  'FROM batch_series '
                  'WHERE batch_number = 7988 '
                  'ORDER BY t_offset_sec')
    check('HUNT-549: save in Dropped with a same-second '
          'pair, Cool and Finish, starter quietly '
          're-saves the tail, WeightOut still arms',
          out['kindSaved'] == 'clean'
          and out['held'] and out['held'].get('tailOnly')
          and out['guard'] is False
          and out['armed'] is False
          and out['guard2'] is True
          and '500|305' in rows.splitlines()
          and '660|300' in rows.splitlines(),
          (out, rows))
    recover_workspace()
    # HUNT-549 quiet update fault falls back to guard
    out = probe(_stage_saved(7961, 'R77 Tail Fault')
                + FAULT + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.finish()
_rb = rb.system; _rc = rc.system
rb.system = _FakeSys(_rb, 'Roastery/Batches/Update')
rc.system = _FakeSys(_rc, 'Roastery/Batches/Update')
try:
    guard = rc.guard_unsaved_finished(mk(), 'Charge')
finally:
    rb.system = _rb; rc.system = _rc
armed = system.tag.readBlocking(
    [rc.DISCARD_UNSAVED_ARMED_TAG])[0].value
guard2 = rc.guard_unsaved_finished(mk(), 'Charge')
RESULT = {'guard': guard, 'armed': armed,
          'guard2': guard2}
""")
    check('HUNT-549: faulted quiet update arms the '
          'guard, retry proceeds',
          out['guard'] is True and out['armed'] is True
          and out['guard2'] is False, out)
    recover_workspace()

    # HUNT-533 bean change, 2nd Update fault, retry once
    _stock('R77 A Bean', 1000)
    _stock('R77 B Bean', 1000)
    out = probe(_stage_saved(7962, 'R77 A Bean')
                + FAULT_N + """
rc.write_members([('BeanName', 'R77 B Bean')])
rc.finish()
res = fault_nth_save('Roastery/Batches/Update', 2)
doc = rb.get_batch(7962)['document']
RESULT = {'res': res,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-533: settle record fault reverses the '
          'legs, pending stands pre-settle',
          out['pending'] is not None
          and 'reversed' in out['res']['note']
          and _grams('R77 A Bean') == 800.0
          and _grams('R77 B Bean') == 1000.0, out)
    out = probe(FAKE + """
s = mk(); r = rb.save_current_batch(s)
doc = rb.get_batch(7962)['document']
RESULT = {'r': r, 'note': s.view.custom.saveNote,
          'pending': doc.get('stockSettlePending'),
          'grams': doc.get('stockDeductedGrams')}
""")
    check('HUNT-533: retry settles bean change exactly '
          'once',
          out['pending'] is None
          and out['grams'] == 200.0
          and _grams('R77 A Bean') == 1000.0
          and _grams('R77 B Bean') == 800.0, out)
    recover_workspace()
    # HUNT-533 same-bean delta variant
    _stock('R77 Delta Bean', 1000)
    out = probe(_stage_saved(7963, 'R77 Delta Bean')
                + FAULT_N + """
rc.write_members([('ChargeWeightG', 250.0)])
rc.finish()
res = fault_nth_save('Roastery/Batches/Update', 2)
RESULT = {'res': res}
""")
    mid = _grams('R77 Delta Bean')
    out = probe(FAKE + """
s = mk(); rb.save_current_batch(s)
doc = rb.get_batch(7963)['document']
RESULT = {'note': s.view.custom.saveNote,
          'pending': doc.get('stockSettlePending'),
          'grams': doc.get('stockDeductedGrams')}
""")
    check('HUNT-533: same-bean delta fault reverses, '
          'retry deducts the delta once',
          mid == 800.0 and out['pending'] is None
          and out['grams'] == 250.0
          and _grams('R77 Delta Bean') == 750.0,
          (mid, out))
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-534 deduct leg faulted, bean changes pre-retry
    _stock('R77 Old Bean', 1000)
    _stock('R77 Mid Bean', 1000)
    _stock('R77 New Bean', 1000)
    out = probe(_stage_saved(7964, 'R77 Old Bean')
                + FAULT_SIGN + """
rc.write_members([('BeanName', 'R77 Mid Bean')])
rc.finish()
res = fault_sign_save(-1)
doc = rb.get_batch(7964)['document']
RESULT = {'res': res,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-534: refund landed, deduct faulted, '
          'pending position is none',
          out['pending'] is not None
          and _grams('R77 Old Bean') == 1000.0
          and _grams('R77 Mid Bean') == 1000.0, out)
    out = probe(FAKE + """
rc.write_members([('BeanName', 'R77 New Bean')])
s = mk(); rb.save_current_batch(s)
doc = rb.get_batch(7964)['document']
RESULT = {'note': s.view.custom.saveNote,
          'pending': doc.get('stockSettlePending'),
          'bean': doc.get('beanName')}
""")
    check('HUNT-534: bean changed before retry deducts '
          'the current bean, note truthful',
          out['pending'] is None
          and out['bean'] == 'R77 New Bean'
          and 'deducted 200 g' in out['note'], out)
    check('HUNT-534: balances after retry',
          _grams('R77 Old Bean') == 1000.0
          and _grams('R77 Mid Bean') == 1000.0
          and _grams('R77 New Bean') == 800.0,
          [_grams('R77 Old Bean'),
           _grams('R77 Mid Bean'),
           _grams('R77 New Bean')])
    probe(FAKE + "RESULT = {'d': rb.delete_batch(7964)}\n")
    check('HUNT-534: delete refunds the deducted bean',
          _grams('R77 New Bean') == 1000.0)
    recover_workspace()
    # HUNT-534/535 owed refund + deducted leg, then delete
    _stock('R77 Old Bean', 1000)
    _stock('R77 Mid Bean', 1000)
    out = probe(_stage_saved(7965, 'R77 Old Bean')
                + FAULT_SIGN + """
rc.write_members([('BeanName', 'R77 Mid Bean')])
rc.finish()
res = fault_sign_save(1)
doc = rb.get_batch(7965)['document']
RESULT = {'res': res,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-535: refund faulted, deduct landed, '
          'pending carries owed refund and position',
          out['pending'] is not None
          and _grams('R77 Old Bean') == 800.0
          and _grams('R77 Mid Bean') == 800.0, out)
    probe(FAKE + "RESULT = {'d': rb.delete_batch(7965)}\n")
    check('HUNT-535: delete refunds position and owed '
          'refund, each once',
          _grams('R77 Old Bean') == 1000.0
          and _grams('R77 Mid Bean') == 1000.0)
    # HUNT-535 delete with deduct never landed
    _stock('R77 Old Bean', 1000)
    _stock('R77 Mid Bean', 1000)
    out = probe(_stage_saved(7966, 'R77 Old Bean')
                + FAULT_SIGN + """
rc.write_members([('BeanName', 'R77 Mid Bean')])
rc.finish()
res = fault_sign_save(-1)
RESULT = {'res': res}
""")
    probe(FAKE + "RESULT = {'d': rb.delete_batch(7966)}\n")
    check('HUNT-535: delete after refund-only settle '
          'fabricates nothing',
          _grams('R77 Old Bean') == 1000.0
          and _grams('R77 Mid Bean') == 1000.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-536 concurrent save and delete settle once
    _stock('R77 Race Bean', 1000)
    out = probe(_stage_saved(7967, 'R77 Race Bean') + """
import threading
rc.write_members([('WeightOutG', 170.0)])
rc.finish()
results = []
def saver():
    s = mk()
    results.append(('save', rb.save_current_batch(s),
                    s.view.custom.saveNote))
def deleter():
    results.append(('delete', rb.delete_batch(7967),
                    ''))
threads = [threading.Thread(target=saver),
           threading.Thread(target=deleter)]
for t in threads:
    t.start()
for t in threads:
    t.join(60)
RESULT = {'results': results,
          'exists': rb.get_batch(7967) is not None}
""")
    grams = _grams('R77 Race Bean')
    check('HUNT-536: concurrent save and delete settle '
          'stock exactly once',
          (out['exists'] and grams == 800.0)
          or (not out['exists'] and grams == 1000.0),
          (out, grams))
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-533 editor settle record fault variant
    _stock('R77 Ed Old', 1000)
    _stock('R77 Ed New', 1000)
    out = probe(_stage_saved(7978, 'R77 Ed Old')
                + FAULT_N + """
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [7978])
_rb = rb.system; _rc = rc.system
rb.system = _FakeSys2(_rb, 'Roastery/Batches/Update', 2)
rc.system = _FakeSys2(_rc, 'Roastery/Batches/Update', 2)
s = mk()
try:
    rb._update_submit(s, {'BeanName': 'R77 Ed New'})
finally:
    rb.system = _rb; rc.system = _rc
doc = rb.get_batch(7978)['document']
RESULT = {'note': s.view.custom.editNote,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-533: editor settle record fault '
          'reverses legs, pending stands',
          out['pending'] is not None
          and 'reversed' in out['note']
          and _grams('R77 Ed Old') == 800.0
          and _grams('R77 Ed New') == 1000.0, out)
    out = probe(FAKE + """
system.tag.writeBlocking([rb.SELECTED_TAG], [7978])
s = mk()
rb._update_submit(s, {'BeanName': 'R77 Ed New'})
doc = rb.get_batch(7978)['document']
RESULT = {'note': s.view.custom.editNote,
          'pending': doc.get('stockSettlePending')}
""")
    check('HUNT-533: editor retry settles exactly once',
          out['pending'] is None
          and _grams('R77 Ed Old') == 1000.0
          and _grams('R77 Ed New') == 800.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-536 row vanished under the update
    _stock('R77 Vanish Bean', 1000)
    out = probe(_stage_saved(7979, 'R77 Vanish Bean')
                + """
class _VanishDB(object):
    def __init__(self, real):
        self._real = real; self._done = [False]
    def runNamedQuery(self, *a, **k):
        if a and a[0] == 'Roastery/Batches/Update' \
                and not self._done[0]:
            self._done[0] = True
            self._real.runNamedQuery(
                'Roastery/Batches/Delete',
                {'batch_number': 7979})
        return self._real.runNamedQuery(*a, **k)
    def __getattr__(self, name):
        return getattr(self._real, name)
class _VanishSys(object):
    def __init__(self, real):
        self.db = _VanishDB(real.db)
        self._real = real
    def __getattr__(self, name):
        return getattr(self._real, name)
rc.write_members([('BeanName', 'R77 Vanish Other'),
                  ('WeightOutG', 170.0)])
rc.finish()
_rb = rb.system; _rc = rc.system
rb.system = _VanishSys(_rb); rc.system = _VanishSys(_rc)
s = mk()
try:
    r = rb.save_current_batch(s)
finally:
    rb.system = _rb; rc.system = _rc
RESULT = {'r': r, 'note': s.view.custom.saveNote,
          'exists': rb.get_batch(7979) is not None}
""")
    check('HUNT-536: vanished row fails truthfully, '
          'stock not settled',
          out['exists'] is False
          and 'deleted from the log' in out['note']
          and _grams('R77 Vanish Bean') == 800.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-537 editor change after early save
    out = probe(_stage_saved(7968, 'R77 Editor') + """
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [7968])
s = mk()
rb._update_submit(s, {'BeanName': 'R77 Editor',
                      'Notes': 'editor note'})
held = rc.unsaved_finished_batch()
guard = rc.guard_unsaved_finished(mk(), 'Charge')
s2 = mk(); r = rb.save_current_batch(s2)
doc = rb.get_batch(7968)['document']
RESULT = {'editNote': s.view.custom.editNote,
          'held': held, 'guard': guard, 'r': r,
          'saveNote': s2.view.custom.saveNote,
          'storedNotes': doc['metadata'].get('Notes')}
""")
    check('HUNT-537: editor-only change does not arm '
          'the guard, workspace save refuses to '
          'overwrite it',
          out['held'] is None and out['guard'] is False
          and 'Log editor' in out['saveNote']
          and out['storedNotes'] == 'editor note', out)
    out = probe(FAKE + """
rc.write_members([('Notes', 'workspace note')])
held = rc.unsaved_finished_batch()
RESULT = {'held': held}
""")
    check('HUNT-537: workspace plus editor changes hold '
          'with editor attribution',
          out['held'] and out['held'].get('editorChanged')
          and out['held'].get('dirty'), out)
    recover_workspace()

    # HUNT-538 stale editor submit
    out = probe(_stage_saved(7969, 'R77 Stale') + """
system.tag.writeBlocking([rb.SELECTED_TAG], [7969])
s = mk()
form = rb.edit_form_data_for(s)
fp = rc._doc_fingerprint(
    rb.get_batch(7969)['document'])
s.view.custom.editorCarried = 'edit:7969:' + fp
rc.write_members([('WeightOutG', 165.0)])
rc.finish()
s2 = mk(); rb.save_current_batch(s2)
rb.batch_edit_submit(s, form)
doc = rb.get_batch(7969)['document']
RESULT = {'editNote': s.view.custom.editNote,
          'weightOut': doc['metadata'].get('WeightOutG')}
""")
    check('HUNT-538: stale full-form submit refuses, '
          'workspace re-save stands',
          'changed since you opened' in out['editNote']
          and out['weightOut'] == 165.0, out)
    out = probe(FAKE + """
system.tag.writeBlocking([rb.SELECTED_TAG], [7969])
s = mk()
fp = rc._doc_fingerprint(
    rb.get_batch(7969)['document'])
s.view.custom.editorCarried = 'edit:7969:' + fp
rb.batch_edit_submit(s, {'BeanName': 'R77 Stale',
                         'Notes': 'one'})
note1 = s.view.custom.editNote
rb.batch_edit_submit(s, {'BeanName': 'R77 Stale',
                         'Notes': 'two'})
doc = rb.get_batch(7969)['document']
RESULT = {'note1': note1,
          'note2': s.view.custom.editNote,
          'notes': doc['metadata'].get('Notes')}
""")
    check('HUNT-538: own submit refreshes the snapshot, '
          'second submit lands',
          out['notes'] == 'two'
          and 'Saved batch' in out['note2'], out)
    recover_workspace()

    # HUNT-539 abort after undo drop of early save
    _stock('R77 Abort Bean', 1000)
    out = probe(_stage_saved(7970, 'R77 Abort Bean') + """
undo1 = rc.unstamp_last_event(mk())
undo2 = rc.unstamp_last_event(mk())
state = rc.read_members(['State'])['State']
toasts = []
# HUNT-685 (round 88 finisher): the capture patch
# must restore in a finally. The library module is
# shared in gateway scope, so leaving the lambda
# installed silently killed every later toast in
# every session (r81 carry-forward and r4hunt_b
# import failure checks) until a library reload.
_orig_toast = rc.show_toast
rc.show_toast = lambda self, msg, kind='info': \\
    toasts.append(msg)
try:
    armed = rc.arm_abort_roast(mk())
    done = rc.confirm_abort_roast(mk())
finally:
    rc.show_toast = _orig_toast
RESULT = {'undo1': undo1, 'undo2': undo2,
          'state': state, 'done': done,
          'toasts': toasts,
          'exists': rb.get_batch(7970) is not None}
""")
    check('HUNT-539: abort note says saved copy and '
          'deduction stand, both do',
          out['done'] is True and out['exists']
          and any('saved copy' in t
                  and 'stock deduction' in t
                  for t in out['toasts'])
          and _grams('R77 Abort Bean') == 800.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-539 dock Reset note in Roasting
    _stock('R77 Abort Bean', 1000)
    out = probe(_stage_saved(7980, 'R77 Abort Bean') + """
rc.unstamp_last_event(mk())
rc.unstamp_last_event(mk())
toasts = []
_orig = rc.show_toast
rc.show_toast = lambda self, msg, kind='info': \
    toasts.append(msg)
s = mk()
s.view.params = {'key': 'Reset',
                 'label': 'Reset / New Roast',
                 'kind': '', 'customIndex': 0}
try:
    rc.dock_press(s)
finally:
    rc.show_toast = _orig
RESULT = {'toasts': toasts,
          'state': rc.read_members(['State'])['State']}
""")
    check('HUNT-539: dock Reset refusal names the '
          'standing saved copy and deduction',
          out['state'] == 'Roasting'
          and any('saved copy' in t
                  and 'stock deduction' in t
                  for t in out['toasts']), out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-540/541 backup strip and fingerprint
    out = probe(_stage_saved(7971, 'R77 Backup') + """
rc.finish()
_name, text = rb.build_backup_text()
bundle = system.util.jsonDecode(text)
entry = [e for e in bundle['batches']
         if e['batchNumber'] == 7971][0]
# Move roastEnd in the log after the backup.
doc = rb.get_batch(7971)['document']
doc['roastEnd'] = '2030-01-01T00:00:00'
rb._run(rb.NQ_UPDATE, {
    'batch_number': 7971, 'bean_name': 'R77 Backup',
    'drop_temp_f': doc.get('dropTempF'),
    'roast_end': system.date.parse(
        '2030-01-01T00:00:00', "yyyy-MM-dd'T'HH:mm:ss"),
    'data': system.util.jsonEncode(doc)})
counts, msg = rb.restore_backup_text(
    system.util.jsonEncode(
        {'roasteryBackup': 2, 'batches': [entry],
         'beanStock': [], 'blendRecipes': [],
         'roastSchedule': []}))
RESULT = {'counts': counts, 'msg': msg}
""")
    check('HUNT-541: earlier backup skips after '
          'roastEnd moved',
          out['counts']['skipped'] == 1
          and out['counts']['restored'] == 0, out)
    out = probe(FAKE + """
_name, text = rb.build_backup_text()
bundle = system.util.jsonDecode(text)
entry = [e for e in bundle['batches']
         if e['batchNumber'] == 7971][0]
entry['batchNumber'] = 7972
entry['document']['batchNumber'] = 7972
entry['document']['stockDeducted'] = True
entry['document']['stockDeductedGrams'] = 200.0
entry['document']['stockSettlePending'] = {
    'oldBean': 'R77 Backup', 'oldGrams': 200.0,
    'state': {'positionBean': 'R77 Backup',
              'positionGrams': 200.0}}
entry['roastStart'] = '2020-05-05T10:00:00'
entry['roastEnd'] = '2020-05-05T10:10:00'
counts, msg = rb.restore_backup_text(
    system.util.jsonEncode(
        {'roasteryBackup': 2, 'batches': [entry],
         'beanStock': [], 'blendRecipes': [],
         'roastSchedule': []}))
doc = rb.get_batch(7972)['document']
RESULT = {'counts': counts,
          'flag': doc.get('stockDeducted'),
          'pending': doc.get('stockSettlePending'),
          'grams': doc.get('stockDeductedGrams')}
""")
    check('HUNT-540: restore strips pending settle, '
          'flag and grams',
          out['counts']['restored'] == 1
          and out['flag'] is False
          and out['pending'] is None
          and out['grams'] is None, out)
    recover_workspace()

    # HUNT-542 unicode coerce paths
    out = probe(FAKE + u"""
name = u'Caf\\u00e9 Stra\\u00dfe'
coerced = rc.coerce('BeanName', name)
doc = {'beanName': '', 'metadata': {}}
rb._apply_form(doc, {'BeanName': name})
s = mk()
rc.quick_stage_submit(s, {'BeanName': name,
                          'ChargeWeightG': 200.0})
staged = rc.read_members(['BeanName'])['BeanName']
RESULT = {'coerced': coerced,
          'applied': doc.get('beanName'),
          'staged': staged, 'name': name}
""")
    check('HUNT-542: accented names survive coerce, '
          'editor apply and Quick Stage',
          out['coerced'] == out['name']
          and out['applied'] == out['name']
          and out['staged'] == out['name'], out)
    recover_workspace()

    # HUNT-543 stock floor actuals
    _stock('R77 Floor Bean', 50)
    out = probe(_stage_saved(7973, 'R77 Floor Bean') + """
rc.finish()
doc = rb.get_batch(7973)['document']
RESULT = {'flag': doc.get('stockDeducted'),
          'grams': doc.get('stockDeductedGrams')}
""")
    check('HUNT-543: floored deduction records actual '
          '50 g',
          out['flag'] is True and out['grams'] == 50.0
          and _grams('R77 Floor Bean') == 0.0, out)
    probe(FAKE + "RESULT = {'d': rb.delete_batch(7973)}\n")
    check('HUNT-543: delete refunds actual, fabricates '
          'nothing',
          _grams('R77 Floor Bean') == 50.0)
    _stock('R77 Floor New', 1000)
    out = probe(_stage_saved(7974, 'R77 Floor Bean') + """
rc.finish()
system.tag.writeBlocking([rb.SELECTED_TAG], [7974])
s = mk()
rb._update_submit(s, {'BeanName': 'R77 Floor New'})
doc = rb.get_batch(7974)['document']
RESULT = {'note': s.view.custom.editNote,
          'grams': doc.get('stockDeductedGrams')}
""")
    check('HUNT-543: editor bean change refunds actual '
          '50, deducts new charge',
          _grams('R77 Floor Bean') == 50.0
          and _grams('R77 Floor New') == 800.0
          and out['grams'] == 200.0, out)
    # Legacy flagged doc, no amount: full charge refund
    _stock('R77 Legacy Bean', 1000)
    out = probe(FAKE + """
doc = {'batchNumber': 7975, 'beanName': 'R77 Legacy Bean',
       'roastStart': '2020-01-01T10:00:00',
       'metadata': {'ChargeWeightG': 200.0},
       'stockDeducted': True, 'events': {}}
rb._run(rb.NQ_INSERT, {
    'batch_number': 7975,
    'roast_start': system.date.parse(
        '2020-01-01T10:00:00', "yyyy-MM-dd'T'HH:mm:ss"),
    'roast_end': None, 'bean_name': 'R77 Legacy Bean',
    'drop_temp_f': None,
    'data': system.util.jsonEncode(doc)})
RESULT = {'d': rb.delete_batch(7975)}
""")
    check('HUNT-543: legacy flagged doc refunds full '
          'charge weight',
          _grams('R77 Legacy Bean') == 1200.0, out)
    # HUNT-550 (casualty rerun): a legacy direct settle
    # call on an unflagged document (the restored-batch
    # shape: flag cleared, grams stripped, or grams
    # present without the flag) settles nothing; the
    # invented old position must not defeat the flag
    # gate and refund grams never deducted.
    out = probe(FAKE + """
rb._stock_settle_edit('R77 Legacy Bean', 200.0,
    {'beanName': 'R77 Legacy Bean',
     'stockDeducted': False,
     'metadata': {'ChargeWeightG': 150.0}})
rb._stock_settle_edit('R77 Legacy Bean', 200.0,
    {'beanName': 'R77 Legacy Bean',
     'stockDeducted': False,
     'stockDeductedGrams': 200.0,
     'metadata': {'ChargeWeightG': 150.0}})
RESULT = {'ok': 1}
""")
    check('HUNT-550: edit settle on an unflagged doc '
          'refunds nothing',
          out['ok'] == 1
          and _grams('R77 Legacy Bean') == 1200.0, out)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-544 equal stamps editable, decreasing refused
    out = probe(FAKE + """
doc = {'events': {
    'charge': {'t': 0, 'tempF': 200},
    'fcStart': {'t': 600, 'tempF': 385},
    'drop': {'t': 600, 'tempF': 410}},
    'roastStart': '2020-01-01T10:00:00',
    'metadata': {}}
err_equal = rb._apply_events(doc, {'Notes': 'x'})
doc2 = {'events': {
    'charge': {'t': 0, 'tempF': 200},
    'fcStart': {'t': 700, 'tempF': 385},
    'drop': {'t': 600, 'tempF': 410}},
    'roastStart': '2020-01-01T10:00:00',
    'metadata': {}}
err_dec = rb._apply_events(doc2, {'Notes': 'x'})
RESULT = {'equal': err_equal, 'dec': err_dec,
          'total': doc.get('totalSec')}
""")
    check('HUNT-544: equal FC and Drop stamps save, '
          'decreasing still refuses',
          out['equal'] is None and out['dec'] is not None
          and out['total'] == 600, out)

    # HUNT-545 schedule descriptive clear
    P.psql("INSERT INTO roast_schedule (bean_name, "
           "target_g, note, done) VALUES "
           "('R77 Sched Bean', 200, 'r77', false)")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([
    ('BeanName', 'R77 Previous Bean'),
    ('Origin', 'Ethiopia'), ('Farm', 'Old Farm'),
    ('MoisturePct', 11.0), ('HarvestYear', 2024),
    ('DensityGL', 700.0), ('BeanSizeMinMm', 15.0)])
rows = rb.schedule_rows()
row = [r for r in rows
       if r['bean'] == 'R77 Sched Bean'][0]
s = mk(); s.view.custom.schedSelId = row['id']
err = ''
try:
    rb.schedule_roast(s)
except:
    import sys as _s
    err = str(_s.exc_info()[1])
vals = rc.read_members(
    ['BeanName', 'Origin', 'Farm', 'MoisturePct',
     'HarvestYear', 'DensityGL', 'BeanSizeMinMm',
     'State'])
RESULT = {'vals': vals, 'err': err,
          'note': s.view.custom.schedNote}
""")
    check('HUNT-545: schedule roast to a different bean '
          'clears descriptive metadata',
          out['vals']['BeanName'] == 'R77 Sched Bean'
          and out['vals']['Origin'] == ''
          and out['vals']['Farm'] == ''
          and out['vals']['MoisturePct'] == 0.0
          and out['vals']['HarvestYear'] == 0
          and out['vals']['DensityGL'] == 0.0
          and out['vals']['BeanSizeMinMm'] == 0.0, out)
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R77%'")
    recover_workspace()

    # HUNT-546 reserved custom names
    out = probe(FAKE + """
err = ''
try:
    rc.validate_backup_settings(
        {'CustomEvent1Name': 'Charge'})
except ValueError as e:
    err = str(e)
rc.write_members([('CustomEvent1Name', 'Abort')])
settings = rc.backup_settings()
rc.write_members([('CustomEvent1Name', '')])
RESULT = {'err': err,
          'inBackup': 'CustomEvent1Name' in settings,
          'reserved': rc.reserved_custom_name(' drop '),
          'free': rc.reserved_custom_name('Airflow')}
""")
    check('HUNT-546: backup refuses reserved name, own '
          'backup omits it, free names stay free',
          'reserved' in out['err']
          and out['inBackup'] is False
          and out['reserved'] is True
          and out['free'] is False, out)
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([
    ('BatchNumber', 7976), ('BeanName', 'R77 Custom'),
    ('PressCaptureMode', 'Library'),
    ('CustomEvent1Name', 'Charge'),
    ('CustomEvent1Enabled', True)])
rc.charge()
stamped = rc.stamp_custom(1)
RESULT = {'stamped': stamped}
""")
    actions = press_actions(7976)
    check('HUNT-546: reserved custom press action is '
          'namespaced',
          out['stamped'] is True
          and 'Custom: Charge' in actions
          and actions.count('Charge') == 1,
          (out, actions))
    recover_workspace()

    # HUNT-547 alog custom bands
    out = probe(FAKE + """
import roastery.artisan as ra
profile = {
    'mode': 'F', 'beans': 'R77 Alog',
    'timex': [0, 60, 300, 600],
    'temp2': [200, 180, 350, 410],
    'temp1': [300, 300, 400, 450],
    'timeindex': [0, -1, -1, 3],
    'roastery_meta': {'customEvents': [
        {'name': 'neg', 't': -50, 'tempF': 300},
        {'name': 'huge', 't': 999999, 'tempF': 300},
        {'name': 'hot', 't': 500, 'tempF': 9999},
        {'name': 'good', 't': 480, 'tempF': 390,
         'slot': 1}]},
}
doc, points, params = ra.profile_to_batch(profile, 7977)
RESULT = {'customs': doc['events']['custom']}
""")
    customs = out['customs']
    check('HUNT-547: alog customs banded like other '
          'events',
          [c['name'] for c in customs] == ['hot', 'good']
          and customs[0]['tempF'] is None
          and customs[1]['tempF'] == 390.0, out)

    # HUNT-548 phase shares normalized
    out = probe(FAKE + """
doc = {'totalSec': 300,
       'events': {'charge': {'t': 0, 'tempF': 200},
                  'dryEnd': {'t': 240, 'tempF': 300},
                  'fcStart': {'t': 480, 'tempF': 385},
                  'drop': {'t': 600, 'tempF': 410}}}
pts = [(0, 200.0), (240, 300.0), (480, 385.0),
       (600, 410.0)]
rows, tp, extra = rb._phase_analysis(doc, pts)
RESULT = {'rows': rows,
          'shares': [extra['phases'][k]['sharePct']
                     for k in ('Drying', 'Maillard',
                               'Development')]}
""")
    check('HUNT-548: foreign totalSec shares sum to '
          '100, none over',
          abs(sum(out['shares']) - 100.0) < 0.01
          and max(out['shares']) <= 100.0, out)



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
           "LIKE 'R77%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R77%'")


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
    probe(_stage_saved(number, 'R77 UI Tail') + """
rc.append_curve_sample(660, now, 300.0, 0.0, 5, 5)
rc.append_curve_sample(720, now, 250.0, 0.0, 5, 5)
rc.finish()
RESULT = rc.read_members(['State'])['State']
""")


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
        check('HUNT-549 UI %s: Charge offered at '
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
        check('HUNT-549 UI %s: Charge proceeds after '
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
        ui_quiet_tail(pw, 360, 'Dark', 7986,
                      'r77-quiet-tail-360-dark')
        ui_quiet_tail(pw, 320, 'Light', 7987,
                      'r77-quiet-tail-320-light')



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
    print('R77 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
