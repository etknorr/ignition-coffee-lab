#!/usr/bin/env python3
"""Round 74 verification. Pure testing round: Undo Finish combinations, press counter gaps, counterless segmentation, foreign negative event stamps, discard arm lifecycle. HUNT-510 counter gap interleave; HUNT-511 counterless join and qualification; HUNT-512 negative event stamp reads unstamped; HUNT-513 discard arm spent on Undo Finish; HUNT-514 counter ceiling."""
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
SHOTS = LAB + '/r74-shots'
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
    "        ['[default]R74Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R74Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R74Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R74Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R74Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R74Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R74Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R74Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R74Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R74Probe/Result') or ''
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
    check('HUNT-510/514 pin: candidate at or below '
          'batch max jumps past it, ceiling gap fallback',
          'HUNT-510' in fn_body(core, '_record_press_impl')
          and 'HUNT-514' in fn_body(core,
                                    '_record_press_impl')
          and 'counter <= _batch_max'
          in fn_body(core, '_record_press_impl')
          and '2147483647'
          in fn_body(core, '_record_press_impl'))
    check('HUNT-511 pin: counterless start/close '
          'stands alone inside range, window join, '
          'ended qualification',
          'HUNT-511' in fn_body(batches,
                                '_press_log_attempt')
          and '_ended' in fn_body(batches,
                                  '_press_log_attempt'))
    check('HUNT-512 pin: negative event stamp reads '
          'unstamped in phase analysis',
          'HUNT-512' in fn_body(batches,
                                '_phase_analysis')
          and 'dry_t = None' in fn_body(
              batches, '_phase_analysis'))
    check('HUNT-513 pin: Undo Finish spends discard '
          'arm, discard note names unfinished roast',
          'HUNT-513' in fn_body(core, '_undo_finish')
          and 'set_discard_unsaved_armed(False)'
          in fn_body(core, '_undo_finish')
          and 'HUNT-513' in fn_body(batches,
                                    'discard_unsaved'))
    for view_name in ('ControlDock', 'Controls'):
        btn = find_comp(load_view(view_name),
                        'UndoStampButton')
        blob = json.dumps(btn)
        check('HUNT-509 pin: %s Undo native, Complete '
              'enable clause and Undo Finish label'
              % view_name,
              btn is not None
              and btn.get('type') == 'ia.input.button'
              and "= 'Complete'" in blob
              and 'Undo Finish' in blob
              and 'DropElapsedSec} >= 0' in blob,
              blob[:300])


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
           "LIKE 'R74%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R74%'")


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

    # HUNT-510 gap below sparse max: old 50/51, counter 48
    P.psql("INSERT INTO batch_events (batch_number, "
           "action, t_offset_sec, bean_temp_f, "
           "rate_of_rise_f, fan_level, heat_level, "
           "press_counter, pressed_at) VALUES "
           "(7923, 'Charge', 0, 200, 0, 5, 5, 50, "
           "now() - interval '1 day'), "
           "(7923, 'Abort', 20, 250, 0, 5, 5, 51, "
           "now() - interval '1 day')")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('ActionCounter', 48),
                  ('BatchNumber', 7923),
                  ('BeanName', 'R74 Gap'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'log': presslog(7923)}
""")
    counters = P.psql(
        'SELECT press_counter FROM batch_events '
        'WHERE batch_number = 7923 '
        'ORDER BY press_counter')
    check('HUNT-510: candidate in free gap below '
          'sparse max jumps past it, saved log whole',
          out['log'] == ['Charge', 'Drop', 'Finish',
                         'Save Batch']
          and counters.splitlines() == [
              '50', '51', '52', '53', '54', '55'],
          (out, counters))
    recover_workspace()

    # HUNT-510 lone foreign row above new attempt
    P.psql("INSERT INTO batch_events (batch_number, "
           "action, t_offset_sec, bean_temp_f, "
           "rate_of_rise_f, fan_level, heat_level, "
           "press_counter, pressed_at) VALUES "
           "(7924, 'Fan +1', 10, 250, 0, 6, 5, 50, "
           "now() - interval '1 day')")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('ActionCounter', 4),
                  ('BatchNumber', 7924),
                  ('BeanName', 'R74 Foreign'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'log': presslog(7924)}
""")
    check('HUNT-510: lone foreign row above the new '
          'attempt does not join its press log',
          out['log'] == ['Charge', 'Drop', 'Finish',
                         'Save Batch'], out)
    recover_workspace()

    # HUNT-510 normal monotonic flow does not jump
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('ActionCounter', 1000),
                  ('BatchNumber', 7925),
                  ('BeanName', 'R74 Mono'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'log': presslog(7925)}
""")
    counters = P.psql(
        'SELECT press_counter FROM batch_events '
        'WHERE batch_number = 7925 '
        'ORDER BY press_counter')
    check('HUNT-510: monotonic counter above batch '
          'max stays sequential, no jump',
          out['log'] == ['Charge', 'Drop', 'Finish',
                         'Save Batch']
          and counters.splitlines() == [
              '1001', '1002', '1003', '1004'],
          (out, counters))
    recover_workspace()

    # HUNT-514 ceiling: foreign maxint row, capture lives
    P.psql("INSERT INTO batch_events (batch_number, "
           "action, t_offset_sec, bean_temp_f, "
           "rate_of_rise_f, fan_level, heat_level, "
           "press_counter, pressed_at) VALUES "
           "(7926, 'Fan +1', 10, 250, 0, 6, 5, "
           "2147483647, now() - interval '1 day')")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('ActionCounter', 4),
                  ('BatchNumber', 7926),
                  ('BeanName', 'R74 Ceiling'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'note': s.view.custom.saveNote,
          'counter': rc.read_members(
              ['ActionCounter'])['ActionCounter']}
""")
    rows = press_actions(7926)
    check('HUNT-514: maxint foreign counter does not '
          'kill capture, gap counters used',
          rows.count('Charge') == 1
          and rows.count('Drop') == 1
          and rows.count('Finish') == 1
          and rows.count('Save Batch') == 1
          and int(out['counter']) < 2147483647,
          (out, rows))
    recover_workspace()

    # HUNT-511 segmentation shapes
    out = probe(FAKE + """
def row(a, t, at, c, i):
    return {'action': a, 't': t, 'at_ms': at,
            'counter': c, 'id': i}
start = 1000000000000; end = start + 600000
res = {}
rows = [row('Charge', 0, start, None, 1),
        row('Fan +1', 10, start + 10000, 10, 10),
        row('Finish', 605, end + 5000, 11, 11),
        row('Save Batch', 606, end + 6000, 12, 12)]
res['clChargeMissingDrop'] = [x['action'] for x in
    rb._press_log_attempt(rows, start, end, 600)]
rows2 = [row('Charge', 0, start, None, 1),
         row('Fan +1', 10, start + 10000, None, 2),
         row('Drop', 600, end, 10, 10),
         row('Finish', 605, end + 5000, 11, 11),
         row('Save Batch', 606, end + 6000, 12, 12)]
res['clFanSparse'] = [x['action'] for x in
    rb._press_log_attempt(rows2, start, end, 600)]
saved = [row('Charge', 0, start, 10, 10),
         row('Drop', 600, end, 11, 11),
         row('Finish', 605, end + 5000, 12, 12),
         row('Save Batch', 606, end + 6000, 13, 13)]
for name, act in (('clAbortInside', 'Abort'),
                  ('clChargeInside', 'Charge'),
                  ('clResetInside', 'Reset')):
    res[name] = [x['action'] for x in
        rb._press_log_attempt(
            saved + [row(act, 300, start + 300000,
                         None, 99)], start, end, 600)]
res['clAbortAfter'] = [x['action'] for x in
    rb._press_log_attempt(
        saved + [row('Abort', 700, end + 60000,
                     None, 99)], start, end, 600)]
# r73 regression shapes still hold
res['abortPoison'] = [x['action'] for x in
    rb._press_log_attempt(
        saved + [row('Abort', 0, start - 60000,
                     None, 1)], start, end, 600)]
res['chargeBefore'] = [x['action'] for x in
    rb._press_log_attempt(
        [row('Charge', 0, start - 30000, None, 1),
         row('Fan +1', 5, start + 5000, 10, 10),
         row('Drop', 600, end, 11, 11),
         row('Finish', 605, end + 5000, 12, 12),
         row('Save Batch', 606, end + 6000, 13, 13)],
        start, end, 600)]
RESULT = res
""")
    whole = ['Charge', 'Drop', 'Finish', 'Save Batch']
    check('HUNT-511: standalone counterless Charge '
          'cannot outscore the saved attempt',
          out['clChargeMissingDrop'] == [
              'Fan +1', 'Finish', 'Save Batch'], out)
    check('HUNT-511: counterless Fan inside window '
          'joins sparse counted attempt',
          out['clFanSparse'] == [
              'Fan +1', 'Drop', 'Finish', 'Save Batch'],
          out)
    check('HUNT-511: counterless Abort, Charge and '
          'Reset inside range stand alone',
          out['clAbortInside'] == whole
          and out['clChargeInside'] == whole
          and out['clResetInside'] == whole
          and out['clAbortAfter'] == whole, out)
    check('HUNT-506 regression: prior counterless '
          'Abort and Charge stay out',
          out['abortPoison'] == whole
          and out['chargeBefore'] == [
              'Fan +1', 'Drop', 'Finish', 'Save Batch'],
          out)
    recover_workspace()

    # HUNT-512 negative event stamps, foreign document
    doc = {
        'batchNumber': 7932, 'beanName': 'R74 NegDry',
        'totalSec': 600,
        'roastStart': '2026-12-01T10:00:00.000-0700',
        'roastEnd': '2026-12-01T10:10:00.000-0700',
        'dropTempF': 410.0,
        'phases': {'dryingSec': 0, 'maillardSec': 510,
                   'developmentSec': 90,
                   'dtrPct': 15.0},
        'events': {'charge': {'t': 0, 'tempF': 200.0},
                   'dryEnd': {'t': -50,
                              'tempF': 300.0},
                   'fcStart': {'t': 510,
                               'tempF': 385.0},
                   'drop': {'t': 600,
                            'tempF': 410.0}},
        'metadata': {'BeanName': 'R74 NegDry',
                     'ChargeWeightG': 200.0}}
    P.psql("INSERT INTO batches (batch_number, "
           "roast_start, roast_end, bean_name, "
           "drop_temp_f, data) VALUES (7932, "
           "'2026-12-01 10:00-07', "
           "'2026-12-01 10:10-07', 'R74 NegDry', 410, "
           "'%s'::jsonb)"
           % json.dumps(doc).replace("'", "''"))
    out = probe(FAKE + """
rb.stage_detail(7932); s = mk(); rb.detail_startup(s)
res = {'dPhases': s.view.custom.dPhases,
       'dStats': s.view.custom.dStatsLine,
       'analysis': [
           [s.view.custom.analysisDs.getValueAt(r, c)
            for c in range(3)]
           for r in range(
               s.view.custom.analysisDs.rowCount)]}
doc = rb.get_batch(7932)['document']
res['outcome'] = rb.roast_again_outcome_text(doc)
html = rb.build_summary_html(7932)[1]
res['htmlRows'] = [x for x in ('Drying', 'Maillard',
                               'Development')
                   if ('<td>' + x + '</td>') in html]
RESULT = res
""")
    check('HUNT-512: negative Dry End reads absent on '
          'detail, analysis, HTML and outcome alike',
          'Drying --:--' in out['dPhases']
          and 'Maillard --:--' in out['dPhases']
          and 'Development 01:30' in out['dPhases']
          and out['analysis'] == [
              ['Development', '01:30', '15%']]
          and out['htmlRows'] == ['Development']
          and 'Dry/Mai/Dev --/--/15' in out['outcome'],
          out)
    cleanup_rows()
    recover_workspace()

    # HUNT-513 discard arm spent on Undo Finish
    out = probe(FAKE + """
import roastery.core as _c
rc.reset_batch()
rc.write_members([('BatchNumber', 7933),
                  ('BeanName', 'R74 Arm'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
s = mk(); res = {'guard': rc.guard_unsaved_finished(
    s, 'Charge')}
res['armed'] = system.tag.readBlocking(
    [_c.DISCARD_UNSAVED_ARMED_TAG])[0].value
s = mk(); res['undoFinish'] = rc.unstamp_last_event(s)
res['stateCooling'] = rc.read_members(['State'])['State']
res['armedCooling'] = system.tag.readBlocking(
    [_c.DISCARD_UNSAVED_ARMED_TAG])[0].value
s = mk(); res['discardCooling'] = rb.discard_unsaved(s)
res['noteCooling'] = s.view.custom.saveNote
rc.finish()
res['armedRefinish'] = system.tag.readBlocking(
    [_c.DISCARD_UNSAVED_ARMED_TAG])[0].value
s = mk(); res['discardRefinish'] = rb.discard_unsaved(s)
res['stateRefinish'] = rc.read_members(['State'])['State']
s = mk(); res['guard2'] = rc.guard_unsaved_finished(
    s, 'Charge')
s = mk(); res['discardArmed'] = rb.discard_unsaved(s)
res['stateFinal'] = rc.read_members(['State'])['State']
RESULT = res
""")
    check('HUNT-513: Undo Finish spends the discard '
          'arm, re-Finish needs a fresh refusal',
          out['guard'] is True and out['armed'] is True
          and out['undoFinish'] is True
          and out['stateCooling'] == 'Cooling'
          and out['armedCooling'] is False
          and out['discardCooling'] is False
          and 'not finished' in out['noteCooling']
          and out['armedRefinish'] is False
          and out['discardRefinish'] is False
          and out['stateRefinish'] == 'Complete'
          and out['guard2'] is True
          and out['discardArmed'] is True
          and out['stateFinal'] == 'Idle', out)
    recover_workspace()

    # Undo Finish chain regression: double tap chain,
    # re-roast and save, press log whole
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7934),
                  ('BeanName', 'R74 Chain'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
s = mk(); res = {'undoFinish': rc.unstamp_last_event(s)}
res['state1'] = rc.read_members(['State'])['State']
s = mk(); res['undoCool'] = rc.unstamp_last_event(s)
res['state2'] = rc.read_members(['State'])['State']
s = mk(); res['undoDrop'] = rc.unstamp_last_event(s)
res['state3'] = rc.read_members(['State'])['State']
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -660)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -660))])
rc.drop(); rc.cool(); rc.finish()
s = mk(); rb.save_current_batch(s)
res['note'] = s.view.custom.saveNote
res['log'] = presslog(7934)
RESULT = res
""")
    check('Undo Finish chain regression: Finish, Cool '
          'and Drop taken back, re-roast saves whole',
          out['undoFinish'] is True
          and out['state1'] == 'Cooling'
          and out['undoCool'] is True
          and out['state2'] == 'Dropped'
          and out['undoDrop'] is True
          and out['state3'] == 'Roasting'
          and out['log'] == [
              'Charge', 'Drop', 'Cool', 'Finish',
              'Undo Finish', 'Undo Cool',
              'Unstamp Drop', 'Drop', 'Cool', 'Finish',
              'Save Batch'], out)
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
                  ('BeanName', 'R74 UI'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
RESULT = rc.read_members(['State'])['State']
""" % number)


def ui_phone(pw, width, theme, number, shot):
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


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_phone(pw, 360, 'Dark', 7986,
                 'r74-undo-finish-360-dark')
        ui_phone(pw, 320, 'Light', 7987,
                 'r74-undo-finish-320-light')
        ui_desktop(pw)


def ui_desktop(pw):
    _stage_complete(7988)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': 1280, 'height': 900})
        pg = ctx.new_page()
        pg.goto(BASE + '/', wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(5000)
        _dismiss(pg)
        pg.wait_for_timeout(1500)
        btns = _buttons(pg)
        undo = [b for b in btns
                if b['t'] == 'Undo Finish']
        pg.screenshot(path=SHOTS
                      + '/r74-undo-finish-1280-dark.png',
                      full_page=True)
        check('HUNT-509 UI 1280 dark: Undo Finish '
              'enabled in Complete on desktop Controls',
              tag(B + 'State') == 'Complete'
              and len(undo) >= 1
              and all(not b['disabled'] for b in undo),
              undo)
        _click_path(pg, undo[0])
        btns = _buttons(pg)
        undo_cool = [b for b in btns
                     if b['t'] == 'Undo Cool']
        check('HUNT-509 UI 1280 dark: Undo Finish '
              'returns to Cooling, Undo Cool reads',
              tag(B + 'State') == 'Cooling'
              and len(undo_cool) >= 1,
              undo_cool)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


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
        (FINISH_FROM, ''),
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
    print('R74 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
