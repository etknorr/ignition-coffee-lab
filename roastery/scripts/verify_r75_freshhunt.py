#!/usr/bin/env python3
"""Round 75 verification. Feature round: HUNT-515 re-save update from the workspace after an early save in Dropped or Cooling (identity gated, series tail append, stock delta settle, Update Batch press row)."""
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
SHOTS = LAB + '/r75-shots'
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
    "        ['[default]R75Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R75Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R75Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R75Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R75Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R75Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R75Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R75Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R75Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R75Probe/Result') or ''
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
    check('HUNT-515 pin: identity-gated re-save '
          'update, series tail append, stock settle',
          'HUNT-515' in fn_body(batches,
                                '_update_saved_batch')
          and 'Update Batch' in fn_body(
              batches, '_update_saved_batch')
          and '_stock_settle_edit' in fn_body(
              batches, '_update_saved_batch')
          and 'stored_start == _iso' in fn_body(
              batches, 'save_current_batch'))
    check('HUNT-517/518/519/520 pins present',
          'HUNT-517' in fn_body(core,
                                '_record_press_impl')
          and 'HUNT-518' in fn_body(batches,
                                    '_phase_analysis')
          and 'HUNT-519' in batches
          and 'HUNT-520' in fn_body(
              batches, '_press_log_attempt'))
    # HUNT-526 (polish round 76): the tail goes
    # through _insert_series and InsertBatch replaces
    # at written offsets; still no new named query.
    check('HUNT-515 pin: no Series delete query, '
          'count stays 24 by tail append',
          '_insert_series(number, core.curve_points())'
          in fn_body(batches, '_update_saved_batch')
          and 'DeleteByBatch' not in fn_body(
              batches, '_update_saved_batch'))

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
    for lo, hi in ((7900, 7999), (1049, 1059)):
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batches WHERE batch_number '
               'BETWEEN %d AND %d' % (lo, hi))
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R75%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R75%'")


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


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover_workspace()

    # HUNT-515 core: early save in Cooling, weigh output,
    # finish, save again updates the stored batch.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7950),
                  ('BeanName', 'R75 Early'),
                  ('PressCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
s = mk(); r1 = rb.save_current_batch(s)
note1 = s.view.custom.saveNote
rc.write_members([('WeightOutG', 170.0),
                  ('Notes', 'weighed in cooling')])
rc.finish()
s2 = mk(); r2 = rb.save_current_batch(s2)
note2 = s2.view.custom.saveNote
doc = rb.get_batch(7950)['document']
RESULT = {'r1': r1, 'note1': note1, 'r2': r2,
          'note2': note2,
          'weightOut': doc['metadata'].get('WeightOutG'),
          'notes': doc['metadata'].get('Notes'),
          'loss': doc.get('weightLossPct'),
          'log': presslog(7950)}
""")
    check('HUNT-515: early save then weighed output '
          'updates stored batch, loss 15 pct',
          out['r1'] == 7950 and out['r2'] == 7950
          and 'Saved batch 7950' in out['note1']
          and 'Updated batch 7950' in out['note2']
          and out['weightOut'] == 170.0
          and out['notes'] == 'weighed in cooling'
          and abs(out['loss'] - 15.0) < 0.01, out)
    check('HUNT-515: Update Batch press row rides the '
          'saved attempt press log',
          out['log'] == ['Charge', 'Drop', 'Cool',
                         'Save Batch', 'Finish',
                         'Update Batch'], out['log'])
    recover_workspace()

    # HUNT-515 identity: a different roast holding the
    # number keeps the refusal and is not overwritten.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7951),
                  ('BeanName', 'R75 First'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -3600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -3600))])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
rc.reset_batch()
rc.write_members([('BatchNumber', 7951),
                  ('BeanName', 'R75 Second'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('BatchNumber', 7951),
                  ('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
s2 = mk(); r = rb.save_current_batch(s2)
doc = rb.get_batch(7951)['document']
RESULT = {'r': r, 'note': s2.view.custom.saveNote,
          'bean': doc.get('beanName')}
""")
    check('HUNT-515: different roast on taken number '
          'refused, stored batch untouched',
          out['r'] == 7951
          and 'already in the log' in out['note']
          and out['bean'] == 'R75 First', out)
    recover_workspace()

    # HUNT-515 series tail: samples appended after the
    # early save land on update, no duplicates.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7952),
                  ('BeanName', 'R75 Tail'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.append_curve_sample(0, now, 200.0, 0.0, 5, 5)
rc.append_curve_sample(300, now, 350.0, 10.0, 5, 5)
rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
rc.append_curve_sample(660, now, 300.0, -20.0, 5, 5)
rc.append_curve_sample(720, now, 250.0, -20.0, 5, 5)
rc.finish()
s2 = mk(); rb.save_current_batch(s2)
RESULT = {'note': s2.view.custom.saveNote}
""")
    ts = P.psql('SELECT t_offset_sec FROM batch_series '
                'WHERE batch_number = 7952 '
                'ORDER BY t_offset_sec')
    check('HUNT-515: cooling series tail appended on '
          'update exactly once',
          'Updated batch 7952' in out['note']
          and ts.splitlines() == ['0', '300', '660',
                                  '720'], (out, ts))
    recover_workspace()

    # HUNT-515 stock: deduction recorded at early save,
    # charge weight correction settles only the delta.
    P.psql("INSERT INTO bean_stock (bean_name, stock_g) "
           "VALUES ('R75 Stock', 1000) "
           "ON CONFLICT (bean_name) DO UPDATE "
           "SET stock_g = 1000")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7953),
                  ('BeanName', 'R75 Stock'),
                  ('PressCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
rc.write_members([('ChargeWeightG', 250.0)])
rc.finish()
s2 = mk(); rb.save_current_batch(s2)
doc = rb.get_batch(7953)['document']
RESULT = {'note': s2.view.custom.saveNote,
          'flag': doc.get('stockDeducted'),
          'chargeW': doc['metadata'].get('ChargeWeightG')}
""")
    grams = P.psql("SELECT stock_g FROM bean_stock "
                   "WHERE bean_name = 'R75 Stock'")
    check('HUNT-515: stock delta settles on update, '
          'flag preserved, no double deduction',
          'Updated batch 7953' in out['note']
          and out['flag'] is True
          and out['chargeW'] == 250.0
          and float(grams) == 750.0, (out, grams))
    P.psql("DELETE FROM bean_stock "
           "WHERE bean_name = 'R75 Stock'")
    recover_workspace()

    # HUNT-515 repeat update is idempotent in shape:
    # a third save updates again, still one batch row.
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7954),
                  ('BeanName', 'R75 Twice'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop()
s = mk(); rb.save_current_batch(s)
rc.cool(); rc.finish()
s2 = mk(); rb.save_current_batch(s2)
rc.write_members([('Notes', 'third save note')])
s3 = mk(); r3 = rb.save_current_batch(s3)
doc = rb.get_batch(7954)['document']
RESULT = {'r3': r3, 'note': s3.view.custom.saveNote,
          'notes': doc['metadata'].get('Notes'),
          'log': presslog(7954)}
""")
    rows = P.psql('SELECT COUNT(*) FROM batches '
                  'WHERE batch_number = 7954')
    check('HUNT-515: third save updates again, one '
          'row, notes land',
          out['r3'] == 7954
          and 'Updated batch 7954' in out['note']
          and out['notes'] == 'third save note'
          and rows == '1'
          and out['log'][-2:] == ['Update Batch',
                                  'Update Batch'],
          (out, rows))
    recover_workspace()

    # HUNT-517 ceiling candidate taken wraps to free gap
    P.psql("INSERT INTO batch_events (batch_number, "
           "action, t_offset_sec, bean_temp_f, "
           "rate_of_rise_f, fan_level, heat_level, "
           "press_counter, pressed_at) VALUES "
           "(7955, 'Fan +1', 10, 250, 0, 6, 5, "
           "2147483647, now() - interval '1 day')")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('ActionCounter', 2147483646),
                  ('BatchNumber', 7955),
                  ('BeanName', 'R75 Ceil'),
                  ('PressCaptureMode', 'Library')])
rc.charge()
RESULT = {'counter': rc.read_members(
    ['ActionCounter'])['ActionCounter']}
""")
    rows = P.psql('SELECT action, press_counter FROM '
                  'batch_events WHERE batch_number = 7955 '
                  'ORDER BY press_counter')
    check('HUNT-517: candidate at taken ceiling wraps '
          'to free gap, capture lives',
          out['counter'] == 1
          and 'Charge|1' in rows, (out, rows))
    recover_workspace()

    # HUNT-518 negative stamp temps do not bound gains
    out = probe(FAKE + """
doc = {'totalSec': 600, 'seededFromRoastLog': False,
       'events': {'charge': {'t': 0, 'tempF': 200},
                  'dryEnd': {'t': -50, 'tempF': 300},
                  'drop': {'t': 600, 'tempF': 410}},
       'metadata': {}, 'phases': {}}
pts = [(0, 200.0), (300, 350.0), (600, 410.0)]
rows, tp, extra = rb._phase_analysis(doc, pts)
doc2 = {'totalSec': 600,
        'events': {'charge': {'t': 0, 'tempF': 200},
                   'dryEnd': {'t': 300, 'tempF': 320},
                   'fcStart': {'t': -50, 'tempF': 385},
                   'drop': {'t': 600, 'tempF': 410}},
        'metadata': {}, 'phases': {}}
rows2, tp2, extra2 = rb._phase_analysis(doc2, pts)
RESULT = {'dry': extra['phases'].get('Drying'),
          'mai': extra2['phases'].get('Maillard')}
""")
    check('HUNT-518: negative Dry End temp does not '
          'bound Drying gain (210 to Drop)',
          out['dry'] is not None
          and abs(out['dry']['deltaF'] - 210.0) < 0.01,
          out)
    check('HUNT-518: negative FC Start temp does not '
          'bound Maillard gain (90 to Drop)',
          out['mai'] is not None
          and abs(out['mai']['deltaF'] - 90.0) < 0.01,
          out)

    # HUNT-520 counterless after-range rows join
    out = probe(FAKE + """
S = 1000000000000
def row(a, t, at, c):
    return {'action': a, 't': t, 'at_ms': at,
            'counter': c, 'id': at}
rows = [row('Charge', 0, S, 1),
        row('Fan +1', 60, S + 60000, 2),
        row('Drop', 600, S + 600000, None),
        row('Finish', 840, S + 840000, None),
        row('Save Batch', 850, S + 850000, None)]
kept = rb._press_log_attempt(rows, S, S + 600000, 600)
rows2 = [row('Charge', 0, S, 1),
         row('Drop', 600, S + 600000, 2),
         row('Finish', 840, S + 840000, None),
         row('Save Batch', 850, S + 850000, None)]
kept2 = rb._press_log_attempt(rows2, S, S + 600000, 600)
RESULT = {'a': [r['action'] for r in kept],
          'b': [r['action'] for r in kept2]}
""")
    check('HUNT-520: counterless Drop/Finish/Save '
          'after counted range join the attempt',
          out['a'] == ['Charge', 'Fan +1', 'Drop',
                       'Finish', 'Save Batch'], out)
    check('HUNT-520: counterless Finish/Save after '
          'cooling wait join the attempt',
          out['b'] == ['Charge', 'Drop', 'Finish',
                       'Save Batch'], out)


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


def _stage_complete(number):
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', %d),
                  ('BeanName', 'R75 UI'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
RESULT = rc.read_members(['State'])['State']
""" % number)


def ui_phone_undo_finish(pw, width, theme, number, shot):
    _stage_complete(number)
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
        undo = [b for b in btns
                if b['t'] == 'Undo Finish']
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-509 UI %s: Undo Finish enabled in '
              'Complete' % shot,
              tag(B + 'State') == 'Complete'
              and len(undo) >= 1
              and all(not b['disabled'] for b in undo)
              and len([b for b in undo if b['dock']]) == 1,
              undo)
        before = [b for b in undo if b['dock']][0]
        _click_path(pg, before)
        btns = _buttons(pg)
        undo_cool = [b for b in btns
                     if b['t'] == 'Undo Cool' and b['dock']]
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-undone.png', full_page=True)
        after = undo_cool[0] if undo_cool else {}
        check('HUNT-509 UI %s: Undo Finish returns to '
              'Cooling, zero geometry change' % shot,
              tag(B + 'State') == 'Cooling'
              and len(undo_cool) == 1
              and abs(after.get('x', -1) - before['x']) <= 1
              and abs(after.get('y', -1) - before['y']) <= 1
              and abs(after.get('w', -1) - before['w']) <= 1
              and abs(after.get('h', -1) - before['h']) <= 1,
              (before, after))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def _stage_early_saved(number):
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', %d),
                  ('BeanName', 'R75 UI'),
                  ('PressCaptureMode', 'Library'),
                  ('ChargeWeightG', 200.0)])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool()
s = mk(); rb.save_current_batch(s)
rc.write_members([('WeightOutG', 170.0)])
rc.finish()
RESULT = rc.read_members(['State'])['State']
""" % number)


def ui_phone_resave(pw, width, theme, number, shot):
    _stage_early_saved(number)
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
        save = [b for b in btns
                if b['t'] == 'Save Batch']
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-515 UI %s: Save Batch offered at '
              'Complete after early save' % shot,
              tag(B + 'State') == 'Complete'
              and len(save) >= 1
              and all(not b['disabled'] for b in save),
              save)
        _click_path(pg, save[0])
        body = pg.evaluate(
            "() => document.body.innerText")
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-updated.png', full_page=True)
        check('HUNT-515 UI %s: update note reads, '
              'weight out landed' % shot,
              'Updated batch %d' % number in body
              and float(P.psql(
                  "SELECT (data->'metadata'->>"
                  "'WeightOutG')::float FROM batches "
                  "WHERE batch_number = %d" % number))
              == 170.0, body[-400:])
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    # HUNT-530 (polish round 76): ui_phone was defined
    # twice and the HUNT-509 Undo Finish UI checks in
    # the first definition were dead code. Both run
    # now, under distinct names.
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_phone_undo_finish(
            pw, 360, 'Dark', 7984,
            'r75-undo-finish-360-dark')
        ui_phone_undo_finish(
            pw, 320, 'Light', 7985,
            'r75-undo-finish-320-light')
        ui_phone_resave(pw, 360, 'Dark', 7986,
                        'r75-resave-360-dark')
        ui_phone_resave(pw, 320, 'Light', 7987,
                        'r75-resave-320-light')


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
    print('R75 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
