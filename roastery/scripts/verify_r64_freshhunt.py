#!/usr/bin/env python3
"""Round 64 fresh-hunt verification: the pure testing
round that hunted round 63's two features (HUNT-447
mid-roast event unstamp, HUNT-448 whole-log backup and
restore) under real use and in combination. Eight
defects confirmed and fixed:

HUNT-449: UNSTAMP_EVENTS covered only Dry End, FC
Start and FC End. With SC Start stamped (the actual
latest stamp) Undo ignored it and cleared FC End
beneath it: the phase label still read Second Crack
while the dock re-offered FC End, and a second Undo
left an SC Start no flow short of Reset could remove.
Second Crack Start and End join the set, and the
ControlDock Undo enable expression carries the same
five elapsed members.

HUNT-450: the unstamp publisher set missed
update_live_auc, so the AUC readouts kept integrating
from the removed stamp until the next BeanTempF
change. Unstamp now republishes the AUC after the TP
re-arm.

HUNT-451: an elapsed tie between two stamps inside
one second broke by phase order, undoing the earlier
press in the out-of-order correction the feature
exists for. The stamp Time (millisecond press order)
breaks the tie; phase order is the last resort.

HUNT-452: _rearm_turning_point rebuilt TP state only
from the curve dataset and zeroed a confirmed TP and
the live scratch minimum when the dataset was empty
(the SeriesCaptureMode 'Group' shape, where the
dataset append is skipped by design). The empty
branch now re-derives the published TP from the live
scratch and leaves the scratch untouched.

HUNT-453: a restore during a live roast could take
the live batch's number (claimed in the tags at
Charge, not yet in the database), and the finished
roast's save was then refused as a duplicate.
restore_backup_text seeds its taken set with the
workspace BatchNumber whenever the state is not Idle.

HUNT-454: the backup fingerprint (bean, start, end)
collapsed to (bean, None, None) when both timestamps
were missing, so distinct no-UUID roasts of one bean
skipped as duplicates and were lost. A fingerprint
with a missing timestamp is now no fingerprint: it
never skips and is never registered.

HUNT-455: restore planning validated presence and
type but not the value ranges the editors enforce:
negative stock grams, blend totals and percents
outside the editor rules (and non-numeric blend
fields silently coerced to 0), schedule targets at
or below 0 or above the maximum, negative series
elapsed, Fan and Heat levels outside 0 to 9, a drop
temperature outside the readable band, and batches
with no readable bean name (including the empty {}
ghost document) all landed verbatim. The plan now
applies the editor rules and refuses the bundle.
The series bean temp is deliberately NOT band
checked: stored series legitimately carry glitch
samples, every consumer treats them as missing
(HUNT-310), and a backup must stay faithful.

HUNT-456: renumber targets were assigned during the
insert loop, so a conflict at the INTEGER maximum
computed 2147483648 and the Insert query threw a raw
ClassCastException mid-restore, leaving earlier
batches written behind a 'Restore refused' message.
Every batch's fate is now decided in memory before
the first insert; a renumber with no legal target is
a plain validation refusal with zero writes.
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
SHOTS = '/tmp/r64-shots'
os.makedirs(SHOTS, exist_ok=True)
PASSES = [0]
FAILS = []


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
    "        ['[default]R64Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R64Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R64Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R64Probe', 'tagType': 'Folder',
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
    _seq[0] = int(P.tag('[default]R64Probe/ResultSeq')
                  or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R64Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=120):
    P.write_tags([('[default]R64Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R64Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R64Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R64Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: '
                                   + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


def set_ws(**kw):
    pairs = [(B + k, v) for k, v in kw.items()]
    P.write_tags(pairs)
    time.sleep(0.4)


def members(*names):
    return probe(
        "RESULT = {'m': {n: v.value for n, v in "
        "zip(%r, system.tag.readBlocking(%r))}}\n"
        % (list(names), [B + n for n in names]))['m']


FAKE = (
    "class _C(object):\n    pass\n"
    "def fake():\n    s = _C(); s.view = _C();"
    " s.view.custom = _C(); s.session = _C();"
    " s.session.custom = _C(); s.session.props = _C();"
    " s.session.props.theme = 'dark'; return s\n")


def unstamp():
    return probe(
        "import roastery.core as rc\n" + FAKE +
        "RESULT = {'ret': rc.unstamp_last_event(fake())}\n"
        )['ret']


def stage_stamps(spec):
    """spec: [(stem, elapsed, time_offset_ms)] staged in
    one gateway exec, publishers refreshed after."""
    lines = ["import roastery.core as rc\n",
             "import java.util as ju\n",
             "w = system.tag.writeBlocking\n",
             "CB = '[default]Roastery/CurrentBatch'\n",
             "base = system.date.now()\n"]
    for stem, elapsed, off in spec:
        lines.append(
            "w([CB + '/%sTime', CB + '/%sTempF', "
            "CB + '/%sElapsedSec'], "
            "[ju.Date(base.getTime() + %d), "
            "350.0, %d])\n" % (stem, stem, stem, off,
                               elapsed))
    lines.append("rc.build_marks(); rc.update_phase_label();"
                 " rc.update_dock_actions();"
                 " rc.update_stats_line()\n")
    lines.append("RESULT = 1\n")
    return probe(''.join(lines))


def stage_roast():
    return probe(
        "import roastery.core as rc\n"
        "w = system.tag.writeBlocking\n"
        "CB = '[default]Roastery/CurrentBatch'\n"
        "now = system.date.now()\n"
        "start = system.date.addSeconds(now, -1000)\n"
        "w([CB + '/BatchNumber'], [1090])\n"
        "w([CB + '/State', CB + '/StartTime', "
        "CB + '/ChargeTime'], ['Roasting', start, start])\n"
        "rc._clear_events(); rc._reset_live_analytics();"
        " rc.clear_curve_samples(); rc._clear_log()\n"
        "rc.build_marks(); rc.update_phase_label();"
        " rc.update_dock_actions(); rc.update_stats_line()\n"
        "RESULT = 1\n")


# ------------------------------------------------------------ static
def builder_regen_checks():
    tree = ast.parse(src(BUILDER))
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


def button_rule_checks():
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    buttons = [0]
    bad = []
    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in walk_dicts(doc):
            if isinstance(o, dict) and 'type' in o:
                t = o.get('type')
                if t == 'ia.input.button':
                    buttons[0] += 1
                dom = (o.get('events') or {}).get('dom')
                if dom and t != 'ia.input.button':
                    bad.append('%s in %s' % (
                        o.get('meta', {}).get('name'),
                        path))
    check('BUTTON RULE: no non-button component '
          'carries a DOM event', not bad, bad[:5])
    check('BUTTON RULE: native buttons present',
          buttons[0] >= 50, buttons[0])


def static_checks():
    core = src(CORE)
    batches = src(BATCHES)
    builder_regen_checks()
    button_rule_checks()

    uns = fn_body(core, 'unstamp_last_event')
    check('HUNT-449 pin: the unstamp event table '
          'carries Second Crack Start and End',
          "('SecondCrackStart', 'Second Crack Start')"
          in core and "('SecondCrackEnd', "
          "'Second Crack End')" in core)
    dock = load_view('ControlDock')
    undo = find_comp(dock, 'UndoStampButton')
    expr = ''
    try:
        expr = undo['propConfig']['props.enabled'][
            'binding']['config']['expression']
    except Exception:
        pass
    check('HUNT-449 pin: the Undo enable expression '
          'carries all five elapsed members',
          all(s in expr for s in (
              'DryEndElapsedSec', 'FirstCrackStartElapsedSec',
              'FirstCrackEndElapsedSec',
              'SecondCrackStartElapsedSec',
              'SecondCrackEndElapsedSec')), expr)
    check('HUNT-450 pin: unstamp republishes the live '
          'AUC', 'update_live_auc(' in uns)
    check('HUNT-451 pin: unstamp tie breaks on the '
          'stamp Time', "long(t.getTime())" in uns
          and "'Time'" in uns or 'getTime' in uns)
    rearm = fn_body(core, '_rearm_turning_point')
    check('HUNT-452 pin: the TP rearm empty branch '
          'reads the live scratch instead of zeroing it',
          'HUNT-452' in rearm
          and "('_TpMinTempF', 0.0)" not in rearm)
    rst = fn_body(batches, 'restore_backup_text')
    check('HUNT-453 pin: restore seeds the taken set '
          'with the live workspace number',
          'HUNT-453' in rst
          and "core.read_members(['State', 'BatchNumber',"
          in rst)
    fp = fn_body(batches, '_backup_fingerprint')
    check('HUNT-454 pin: a fingerprint with a missing '
          'timestamp is None', 'return None' in fp
          and 'HUNT-454' in fp)
    plan = fn_body(batches, '_plan_backup')
    check('HUNT-455 pin: the restore plan applies the '
          'editor range rules',
          'SCHEDULE_TARGET_MAX_G' in plan
          and 'no bean name' in plan
          and 'malformed series' in plan)
    check('HUNT-456 pin: restore decides every batch '
          'before the first insert',
          'jobs' in rst and 'no free batch number' in rst)


# ------------------------------------------------- unstamp (live)
def unstamp_checks():
    stage_roast()
    names = ('DryEndElapsedSec', 'FirstCrackStartElapsedSec',
             'FirstCrackEndElapsedSec',
             'SecondCrackStartElapsedSec',
             'SecondCrackEndElapsedSec', 'PhaseLabel')
    # HUNT-449: the full chain including Second Crack.
    stage_stamps([('DryEnd', 100, 0),
                  ('FirstCrackStart', 300, 1000),
                  ('FirstCrackEnd', 400, 2000),
                  ('SecondCrackStart', 500, 3000),
                  ('SecondCrackEnd', 550, 4000)])
    m = members(*names)
    check('HUNT-449 setup: the phase reads Second Crack '
          'with the full chain stamped',
          m['PhaseLabel'] == 'Second Crack', m)
    r = unstamp()
    m = members(*names)
    check('HUNT-449: the first Undo clears SC End, the '
          'latest stamp', r is True
          and m['SecondCrackEndElapsedSec'] == -1
          and m['SecondCrackStartElapsedSec'] == 500, m)
    r = unstamp()
    m = members(*names)
    check('HUNT-449: the second Undo clears SC Start '
          'and the phase leaves Second Crack',
          r is True and m['SecondCrackStartElapsedSec'] == -1
          and m['PhaseLabel'] != 'Second Crack'
          and m['FirstCrackEndElapsedSec'] == 400, m)
    r = unstamp()
    m = members(*names)
    check('HUNT-449: the third Undo clears FC End, the '
          'chain order is intact', r is True
          and m['FirstCrackEndElapsedSec'] == -1
          and m['FirstCrackStartElapsedSec'] == 300, m)

    # HUNT-451: same-second tie, FC Start pressed first,
    # Dry End a beat later; Undo must take the Dry End.
    stage_roast()
    stage_stamps([('FirstCrackStart', 200, 0),
                  ('DryEnd', 200, 500)])
    r = unstamp()
    m = members(*names)
    check('HUNT-451: an elapsed tie breaks by press '
          'order (the Dry End just pressed clears, the '
          'earlier FC Start stays)', r is True
          and m['DryEndElapsedSec'] == -1
          and m['FirstCrackStartElapsedSec'] == 200, m)

    # HUNT-450: AUC republishes inside the unstamp.
    stage_roast()
    r = probe(
        "import roastery.core as rc\n" + FAKE +
        "now = system.date.now()\n"
        "rows = [[float(t), now, float(bt), 0.0, 5, 5]\n"
        "        for t, bt in [(0, 200.0), (60, 190.0),\n"
        "        (120, 210.0), (180, 260.0), (240, 320.0),\n"
        "        (300, 360.0), (360, 390.0)]]\n"
        "ds = system.dataset.toDataSet(rc.CURVE_COLS, rows)\n"
        "system.tag.writeBlocking([rc.CURVE_SAMPLES], [ds])\n"
        "w = system.tag.writeBlocking\n"
        "CB = '[default]Roastery/CurrentBatch'\n"
        "w([CB + '/AucBegin'], ['FC Start'])\n"
        "w([CB + '/FirstCrackStartTime', "
        "CB + '/FirstCrackStartTempF', "
        "CB + '/FirstCrackStartElapsedSec'], "
        "[now, 360.0, 300])\n"
        "rc.update_live_auc(10.0)\n"
        "rd = system.tag.readBlocking\n"
        "before = [q.value for q in rd([CB + '/AucLiveFMin',"
        " CB + '/AucSinceFcFMin'])]\n"
        "ret = rc.unstamp_last_event(fake())\n"
        "after = [q.value for q in rd([CB + '/AucLiveFMin',"
        " CB + '/AucSinceFcFMin', "
        "CB + '/FirstCrackStartElapsedSec'])]\n"
        "RESULT = {'before': before, 'ret': ret, "
        "'after': after}\n")
    check('HUNT-450: the AUC readouts zero inside the '
          'unstamp itself, with no temp change between',
          r['ret'] is True and r['before'][0] > 0
          and r['after'][0] == 0.0 and r['after'][1] == 0.0
          and r['after'][2] == -1, r)
    set_ws(AucBegin='TP')

    # HUNT-452: empty curve, confirmed TP in the scratch.
    stage_roast()
    r = probe(
        "import roastery.core as rc\n" + FAKE +
        "w = system.tag.writeBlocking\n"
        "CB = '[default]Roastery/CurrentBatch'\n"
        "w([CB + '/_TpMinTempF', CB + '/_TpMinElapsedSec',"
        " CB + '/TurningPointTempF',"
        " CB + '/TurningPointElapsedSec',"
        " CB + '/BeanTempF'], [250.0, 100, 250.0, 100, 300.0])\n"
        "w([CB + '/FirstCrackStartTime', "
        "CB + '/FirstCrackStartTempF', "
        "CB + '/FirstCrackStartElapsedSec'], "
        "[system.date.now(), 360.0, 300])\n"
        "ret = rc.unstamp_last_event(fake())\n"
        "rd = system.tag.readBlocking\n"
        "vals = [q.value for q in rd(["
        "CB + '/TurningPointElapsedSec', "
        "CB + '/TurningPointTempF', CB + '/_TpMinTempF', "
        "CB + '/_TpMinElapsedSec', CB + '/_FcSuggested'])]\n"
        "RESULT = {'ret': ret, 'vals': vals}\n")
    check('HUNT-452: an FC Start unstamp over an empty '
          'curve keeps the confirmed turning point and '
          'the live scratch', r['ret'] is True
          and r['vals'][0] == 100 and r['vals'][1] == 250.0
          and r['vals'][2] == 250.0 and r['vals'][3] == 100,
          r)

    # Regression: the plain chain still ends in a no-op.
    stage_roast()
    stage_stamps([('DryEnd', 100, 0)])
    r1 = unstamp()
    r2 = unstamp()
    check('HUNT-447 regression: one stamp unstamps '
          'once, the second press is a plain no-op',
          r1 is True and r2 is False, (r1, r2))
    # My press rows and events leave with the workspace
    # cleanup; drop the staged roast back to Idle here.
    recover_workspace()


# ------------------------------------------------- restore (live)
def _restore(text):
    return probe(
        "import roastery.batches as rb\n"
        "try:\n"
        "    counts, msg = rb.restore_backup_text(TEXT)\n"
        "    RESULT = {'ok': True, 'counts': counts, "
        "'msg': msg}\n"
        "except Exception as e:\n"
        "    RESULT = {'ok': False, 'err': str(e)}\n"
        .replace('TEXT', repr(text)), timeout=180)


def _bundle(batches, stock=None, blends=None, sched=None):
    return json.dumps({
        'roasteryBackup': 1,
        'exportedAt': '2026-12-09T00:00:00.000-07:00',
        'batches': batches, 'beanStock': stock or [],
        'blendRecipes': blends or [],
        'roastSchedule': sched or []})


def _batch(number, bean, start='2026-12-01T10:00:00.000-07:00',
           end='2026-12-01T10:12:00.000-07:00', doc=None,
           series=None, drop=410.0):
    d = doc if doc is not None else {
        'batchNumber': number, 'beanName': bean,
        'totalSec': 720, 'dropTempF': drop}
    return {'batchNumber': number, 'beanName': bean,
            'roastStart': start, 'roastEnd': end,
            'dropTempF': drop, 'document': d,
            'series': series if series is not None else [
                {'t': 0, 'bt': 200.0, 'ror': 0.0,
                 'fan': 5, 'heat': 5},
                {'t': 60, 'bt': 300.0, 'ror': 20.0,
                 'fan': 5, 'heat': 5}]}


def _counts():
    return {
        'batches': int(P.psql('SELECT COUNT(*) FROM batches')),
        'stock': int(P.psql('SELECT COUNT(*) FROM bean_stock')),
        'blends': int(P.psql(
            'SELECT COUNT(*) FROM blend_recipes')),
        'sched': int(P.psql(
            'SELECT COUNT(*) FROM roast_schedule')),
        'series': int(P.psql(
            'SELECT COUNT(*) FROM batch_series'))}


def _delete_batch(number):
    return probe(
        "import roastery.batches as rb\n"
        "RESULT = {'r': rb.delete_batch(%d, "
        "settle_stock=False)}\n" % number)


def restore_checks():
    # HUNT-448 regression: the baseline backup restores
    # onto itself as all skips.
    r = probe(
        "import roastery.batches as rb\n"
        "fn, text = rb.build_backup_text()\n"
        "RESULT = {'text': text}\n", timeout=180)
    base = _counts()
    rr = _restore(r['text'])
    check('HUNT-448 regression: the baseline backup '
          'restores onto itself with every batch skipped',
          rr['ok'] and rr['counts']['restored'] == 0
          and rr['counts']['skipped'] == base['batches'],
          rr.get('counts') or rr)
    check('HUNT-448 regression: the self restore wrote '
          'nothing', _counts() == base, _counts())

    # HUNT-454: two distinct no-UUID roasts, one bean,
    # both timestamps null: both must land.
    b1 = _batch(1095, 'Null Time Bean', start=None,
                end=None, doc={'batchNumber': 1095,
                               'beanName': 'Null Time Bean',
                               'totalSec': 100,
                               'dropTempF': 410.0})
    b2 = _batch(1096, 'Null Time Bean', start=None,
                end=None, doc={'batchNumber': 1096,
                               'beanName': 'Null Time Bean',
                               'totalSec': 999,
                               'dropTempF': 300.0})
    rr = _restore(_bundle([b1, b2]))
    got = P.psql('SELECT COUNT(*) FROM batches WHERE '
                 'batch_number IN (1095, 1096)')
    check('HUNT-454: two distinct no-timestamp roasts '
          'of one bean both restore, none skipped as a '
          'false duplicate', rr['ok']
          and rr['counts']['restored'] == 2
          and rr['counts']['skipped'] == 0
          and got == '2', (rr, got))
    _delete_batch(1095)
    _delete_batch(1096)

    # HUNT-455: the hostile family, each refused whole.
    hostiles = {
        'negative stock grams': _bundle(
            [], stock=[{'beanName': 'X Bean',
                        'stockG': -500}]),
        'blend percent 250': _bundle(
            [], blends=[{'recipe': 'Bad Blend',
                         'total': 200, 'name1': 'A',
                         'pct1': 250, 'name2': '',
                         'pct2': 0, 'name3': '',
                         'pct3': 0}]),
        'blend total not a number': _bundle(
            [], blends=[{'recipe': 'Bad Blend',
                         'total': 'lots', 'name1': 'A',
                         'pct1': 50, 'name2': '',
                         'pct2': 0, 'name3': '',
                         'pct3': 0}]),
        'blend percent not a number': _bundle(
            [], blends=[{'recipe': 'Bad Blend',
                         'total': 200, 'name1': 'A',
                         'pct1': 'x', 'name2': '',
                         'pct2': 0, 'name3': '',
                         'pct3': 0}]),
        'schedule target zero': _bundle(
            [], sched=[{'beanName': 'X Bean',
                        'targetG': 0, 'note': ''}]),
        'schedule target above max': _bundle(
            [], sched=[{'beanName': 'X Bean',
                        'targetG': 200000, 'note': ''}]),
        'series negative elapsed': _bundle([_batch(
            1201, 'Hostile Bean',
            series=[{'t': -30, 'bt': 300.0}])]),
        'series fan level 99': _bundle([_batch(
            1201, 'Hostile Bean',
            series=[{'t': 0, 'bt': 300.0, 'fan': 99}])]),
        'batch with no bean name': _bundle([{
            'batchNumber': 1201, 'beanName': 123,
            'roastStart': None, 'roastEnd': None,
            'dropTempF': 410.0,
            'document': {'batchNumber': 1201,
                         'beanName': 456}, 'series': []}]),
        'ghost empty document': _bundle([{
            'batchNumber': 1201, 'beanName': None,
            'roastStart': None, 'roastEnd': None,
            'dropTempF': None, 'document': {},
            'series': []}]),
        'drop temp outside the band': _bundle([
            _batch(1201, 'Hostile Bean', drop=-50.0)]),
    }
    before = _counts()
    refused = {}
    for label, text in hostiles.items():
        rr = _restore(text)
        refused[label] = (not rr['ok'])
    check('HUNT-455: every hostile bundle is refused',
          all(refused.values()), refused)
    check('HUNT-455: the hostile family wrote nothing',
          _counts() == before, _counts())

    # A valid control still restores after the refusals.
    rr = _restore(_bundle([_batch(1201, 'Control Bean')]))
    check('HUNT-455 control: a valid bundle still '
          'restores', rr['ok']
          and rr['counts']['restored'] == 1, rr)
    _delete_batch(1201)

    # HUNT-453: the live workspace number is taken.
    set_ws(State='Roasting', BatchNumber=1049)
    try:
        rr = _restore(_bundle([_batch(
            1049, 'Restored Usurper Bean')]))
        rows = P.psql('SELECT batch_number FROM batches '
                      'WHERE batch_number IN (1049, 1050) '
                      'ORDER BY batch_number')
        check('HUNT-453: a restore during a live roast '
              'renumbers around the live number instead '
              'of taking it', rr['ok']
              and rr['counts']['restored'] == 1
              and rr['counts']['renumbered'] == 1
              and rows == '1050', (rr, rows))
    finally:
        set_ws(State='Idle', BatchNumber=1042)
    _delete_batch(1050)

    # HUNT-453 refinement: at Complete with the number
    # absent from the log, a DIFFERENT roast in the
    # bundle still renumbers around the unsaved finished
    # roast, but the SAME roast (the backup, delete,
    # restore round trip) lands at its own number.
    r = probe(
        "import roastery.core as rc\n"
        "w = system.tag.writeBlocking\n"
        "CB = '[default]Roastery/CurrentBatch'\n"
        "charge = system.date.parse("
        "'2026-12-01 10:00:00.000', 'yyyy-MM-dd HH:mm:ss.SSS')\n"
        "drop = system.date.parse("
        "'2026-12-01 10:12:00.000', 'yyyy-MM-dd HH:mm:ss.SSS')\n"
        "w([CB + '/State', CB + '/BatchNumber', "
        "CB + '/BeanName', CB + '/ChargeTime', "
        "CB + '/DropTime'], ['Complete', 1049, "
        "'Finished Bean', charge, drop])\n"
        "RESULT = 1\n")
    try:
        rr = _restore(_bundle([_batch(
            1049, 'Other Finished Bean')]))
        rows = P.psql('SELECT batch_number FROM batches '
                      'WHERE batch_number IN (1049, 1050) '
                      'ORDER BY batch_number')
        check('HUNT-453: at Complete, a different roast '
              'in the bundle renumbers around the unsaved '
              'finished roast', rr['ok']
              and rr['counts']['renumbered'] == 1
              and rows == '1050', (rr, rows))
        _delete_batch(1050)
        # The bundle entry timestamps carry -07:00; the
        # staged ChargeTime/DropTime parse in gateway
        # time. Build the same-roast entry from the
        # workspace instants instead: back the workspace
        # roast up by hand through the entry shape.
        r = probe(
            "import roastery.batches as rb\n"
            "r = system.tag.readBlocking\n"
            "CB = '[default]Roastery/CurrentBatch'\n"
            "charge = r([CB + '/ChargeTime'])[0].value\n"
            "drop = r([CB + '/DropTime'])[0].value\n"
            "RESULT = {'start': rb._ts_text(charge), "
            "'end': rb._ts_text(drop)}\n")
        same = _batch(1049, 'Finished Bean',
                      start=r['start'], end=r['end'])
        rr = _restore(_bundle([same]))
        rows = P.psql('SELECT batch_number FROM batches '
                      'WHERE batch_number IN (1049, 1050) '
                      'ORDER BY batch_number')
        check('HUNT-453: at Complete, the same roast in '
              'the bundle lands at its own number (the '
              'round trip stays byte-identical)',
              rr['ok'] and rr['counts']['restored'] == 1
              and rr['counts']['renumbered'] == 0
              and rows == '1049', (rr, rows))
        _delete_batch(1049)
    finally:
        set_ws(State='Idle', BatchNumber=1042,
               BeanName='Ethiopia Guji')

    # HUNT-456: a conflict at the INTEGER maximum.
    rr = _restore(_bundle([_batch(2147483647, 'Max Bean')]))
    check('HUNT-456 setup: the maximum batch number '
          'restores', rr['ok']
          and rr['counts']['restored'] == 1, rr)
    before = _counts()
    rr = _restore(_bundle(
        [_batch(2105, 'Innocent Bean'),
         _batch(2147483647, 'Other Max Bean')],
        sched=[{'beanName': 'Innocent Bean',
                'targetG': 200, 'note': 'r64'}]))
    check('HUNT-456: a renumber past the INTEGER '
          'maximum refuses plainly before any insert',
          not rr['ok']
          and 'no free batch number' in rr.get('err', ''),
          rr)
    check('HUNT-456: the refused restore wrote nothing, '
          'not even its valid first batch or its '
          'schedule row', _counts() == before, _counts())
    _delete_batch(2147483647)


# ------------------------------------------------------------ UI
def _dismiss(pg, timeout=25):
    """Dismiss the Maker Personal Use modal: its
    'AGREE & CLOSE' control is a plain div (no button
    role), so click it by its text and confirm the
    modal actually leaves."""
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


def _open(browser, path, w, h):
    ctx = browser.new_context(
        viewport={'width': w, 'height': h})
    pg = ctx.new_page()
    pg.goto(BASE + path, wait_until='domcontentloaded',
            timeout=60000)
    pg.wait_for_timeout(5000)
    _dismiss(pg)
    pg.wait_for_timeout(1500)
    return ctx, pg


def _btn(pg, name):
    return pg.get_by_role('button', name=name,
                          exact=True).first


def ui_checks(browser):
    # Stage first, then open: the dock binds the staged
    # state on load, and no mid-session reload is needed
    # (a reload re-raises the Personal Use modal over
    # the dock and eats the click).
    stage_roast()
    stage_stamps([('FirstCrackStart', 300, 0),
                  ('SecondCrackStart', 500, 1000)])
    ctx, pg = _open(browser, '/', 360, 800)
    try:
        # HUNT-492 (round 70): the Controls rail carries
        # its own Undo Stamp too, earlier in the DOM at
        # mobile widths; the dock button is the one in
        # the sticky dock, highest on screen.
        undo = pg.evaluate("""() => {
          let best = null;
          for (const b of document.querySelectorAll(
              'button')) {
            if ((b.innerText || '').trim()
                !== 'Undo Stamp') continue;
            const r = b.getBoundingClientRect();
            if (r.width > 0 && (!best
                || r.y < best.y)) {
              best = {x: r.x, y: r.y,
                      width: r.width,
                      height: r.height,
                      disabled: !!b.disabled};
            }
          }
          return best;
        }""")
        undo_btn = _btn(pg, 'Undo Stamp')
        check('HUNT-449 UI: Undo is enabled with only '
              'FC Start and SC Start stamped (SC counts)',
              undo is not None
              and not undo['disabled'])
        box = undo
        pg.screenshot(path=SHOTS + '/r64-undo-sc-360-dark.png')
        pg.mouse.click(box['x'] + box['width'] / 2,
                       box['y'] + box['height'] / 2)
        t0 = time.time()
        val = None
        while time.time() - t0 < 25:
            val = P.tag(B + 'SecondCrackStartElapsedSec')
            if val == -1:
                break
            time.sleep(0.6)
        m = members('FirstCrackStartElapsedSec')
        check('HUNT-449 UI: the Undo click clears SC '
              'Start and leaves FC Start stamped',
              val == -1
              and m['FirstCrackStartElapsedSec'] == 300,
              (val, m))
        # HUNT-483 (round 69): UndoRow splits into two
        # fixed halves, Undo Stamp and the Abort slot,
        # so the Undo box is 189x49 at 360px and stays
        # put across stamps. HUNT-704 (round 90): the
        # restored 8px UndoRow gap comes out of the
        # two halves, 189 to 185.
        check('HUNT-449 UI: the Undo box stays 185x49 '
              'at 360px', box is not None
              and abs(box['width'] - 185) < 1.5
              and abs(box['height'] - 49) < 1.5, box)
    finally:
        ctx.close()
        recover_workspace()


def recover_workspace():
    """Return the staged workspace to Idle after a
    section, even one that escaped mid-way: clear the
    live event state, drop my press rows (PressSlots
    cleared first, the HUNT-53 lesson), and restage
    Idle on 1042."""
    try:
        probe("import roastery.core as rc\n"
              "rc._clear_events(); rc._reset_live_analytics();"
              " rc.clear_curve_samples(); rc._clear_log()\n"
              "RESULT = 1\n")
    except Exception:
        pass
    try:
        P.drain_pending()
    except Exception:
        pass
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    P.psql('DELETE FROM batch_events '
           'WHERE batch_number = 1090')
    set_ws(State='Idle', BatchNumber=1042)


# ------------------------------------------------------------ main
def restore_baseline():
    r = subprocess.run(
        [sys.executable, LAB + '/cleanup_workspace.py'],
        capture_output=True, timeout=600)
    check('baseline: cleanup_workspace.py exits clean',
          r.returncode == 0,
          (r.stdout or b'')[-300:]
          + (r.stderr or b'')[-300:])
    P.write_tags([
        (B + 'RoRDeltaSpanSec', 20), (B + 'AucBegin', 'TP'),
        (B + 'ChargeWeightG', 200),
        (B + 'WeightOutG', 0.0),
        (B + 'DefectsWeightG', 0.0),
        (B + 'MoisturePct', 10.5),
        (B + 'RoastedMoisturePct', 0.0),
        (B + 'HarvestYear', 2025), (B + 'RoasterHeating', 0),
        (B + 'SimSeeking', False), (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'BeanName', 'Ethiopia Guji'),
        (B + 'BeanSizeMinMm', 0.0),
        (B + 'BeanSizeMaxMm', 0.0),
        (B + 'TargetChargeTempF', 200.0),
        (B + 'TargetDryEndSec', 240),
        (B + 'TargetDryEndTempF', 300.0),
        (B + 'TargetFCSec', 510),
        (B + 'TargetFCTempF', 385.0),
        (B + 'TargetDropSec', 630),
        (B + 'TargetDropTempF', 415.0),
        (B + 'TargetPlanJson', ''),
        ('[default]Roastery/SelectedBatchNumber', 1042),
        ('[default]Roastery/RoastAgainSource', 0),
        ('[default]Roastery/RoastAgainOutcome', ''),
        ('[default]Roastery/Calculator/BlendTotalG',
         200.0),
        ('[default]Roastery/Calculator/BlendName1', ''),
        ('[default]Roastery/Calculator/BlendPct1', 50.0),
        ('[default]Roastery/Calculator/BlendName2', ''),
        ('[default]Roastery/Calculator/BlendPct2', 50.0),
        ('[default]Roastery/Calculator/BlendName3', ''),
        ('[default]Roastery/Calculator/BlendPct3', 0.0),
        ('[default]Roastery/StockEditor/Name', ''),
        ('[default]Roastery/StockEditor/Grams', 0.0),
        ('[default]Roastery/BlendEditor/Name', ''),
        ('[default]Roastery/ScheduleEditor/Bean', ''),
        ('[default]Roastery/ScheduleEditor/TargetG', 0.0),
        ('[default]Roastery/ScheduleEditor/Note', ''),
        ('[default]Roastery/AppSettings/'
         'PeriscopeAvailable', True),
        ('[default]Roastery/AppSettings/ThemeMode',
         'System')])
    time.sleep(1.0)


def final_checks():
    check('final: 7 batches',
          P.psql('SELECT COUNT(*) FROM batches') == '7')
    check('final: batches are 1042 to 1048',
          P.psql('SELECT MIN(batch_number) FROM batches')
          == '1042'
          and P.psql('SELECT MAX(batch_number) FROM '
                     'batches') == '1048')
    check('final: 101 series',
          P.psql('SELECT COUNT(*) FROM batch_series')
          == '101')
    check('final: 0 events',
          P.psql('SELECT COUNT(*) FROM batch_events')
          == '0')
    check('final: side tables empty',
          P.psql('SELECT COUNT(*) FROM bean_stock') == '0'
          and P.psql('SELECT COUNT(*) FROM '
                     'blend_recipes') == '0'
          and P.psql('SELECT COUNT(*) FROM '
                     'roast_schedule') == '0')
    check('final: workspace Idle on 1042',
          P.tag(B + 'State') == 'Idle'
          and int(P.tag(B + 'BatchNumber')) == 1042)
    check('final: SimSeeking False',
          P.tag(B + 'SimSeeking') is False)


def main():
    static_checks()
    probe_setup()
    try:
        for section in (unstamp_checks, restore_checks):
            try:
                section()
            except Exception:
                import traceback
                check('%s completed without an escape'
                      % section.__name__, False,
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
    finally:
        probe_teardown()
    restore_baseline()
    final_checks()
    print('R64 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
