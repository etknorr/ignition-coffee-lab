#!/usr/bin/env python3
"""Round 72 verification. Pure testing round: early Drop and Undo Cool combinations, seek corrected temps, press log segmentation. HUNT-497 live phase close at Drop and PhasesBar sentinel; HUNT-498 saved DTR display; HUNT-499 New Roast enablement; HUNT-500 re-Drop seek target; HUNT-501 alarm seek artifact and source gate; HUNT-502 segmentation foreign/tie/counterless/missing; HUNT-503 counter reset collision."""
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
SHOTS = LAB + '/r72-shots'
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
    "        ['[default]R72Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R72Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R72Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R72Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R72Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R72Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R72Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R72Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R72Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R72Probe/Result') or ''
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
    check('HUNT-497 pin: _phase_splits closes the '
          'in-progress phase at Drop',
          'HUNT-497' in fn_body(core, '_phase_splits')
          and 'i == current' in fn_body(core, '_phase_splits'))
    phases = load_view('PhasesBar')
    blob = json.dumps(phases)
    check('HUNT-497 pin: PhasesBar DEV detail gates on '
          'FC Start, no sentinel arithmetic',
          'DevSegDetail' in blob
          and "FirstCrackStartElapsedSec} >= 0" in blob
          and 'HUNT-497' in builder)
    summary = json.dumps(load_view('Summary'))
    check('HUNT-497 pin: Summary card closes Drying '
          'and Maillard at Drop',
          'Maillard' in summary
          and summary.count('DropElapsedSec') >= 3)
    check('HUNT-498 pin: saved DTR surfaces gate on '
          '_fc_start_present, seeded exception kept',
          'def _fc_start_present(' in batches
          and 'seededFromRoastLog' in fn_body(
              batches, '_fc_start_present')
          and '_fc_start_present(doc)' in fn_body(
              batches, 'detail_startup')
          and '_fc_start_present(doc)' in fn_body(
              batches, 'roast_again_outcome_text')
          and '_fc_start_present(doc)' in fn_body(
              batches, 'build_summary_html'))
    query = src(PROJ + '/ignition/named-query/Roastery'
                '/Batches/SelectAll/query.sql')
    check('HUNT-498 pin: Log DTR query gates on FC '
          'Start or seeded splits',
          "seededFromRoastLog" in query
          and "fcStart" in query)
    for view_name in ('Controls', 'LogPage'):
        view = load_view(view_name)
        btn = find_comp(view, 'NewRoastButton')
        blob = json.dumps(btn)
        check('HUNT-499 pin: %s New Roast native and '
              'enabled only Idle/Complete' % view_name,
              btn is not None
              and btn.get('type') == 'ia.input.button'
              and "= 'Idle'" in blob
              and "= 'Complete'" in blob
              and "!= 'Roasting'" not in blob, blob[:300])
    check('HUNT-500 pin: Drop seeks from stamped '
          'DropTempF, not raw BeanTempF',
          "read_members(['DropTempF'])['DropTempF']"
          in fn_body(core, 'drop')
          and 'HUNT-500' in fn_body(core, 'drop'))
    check('HUNT-501 pin: alarm BT seek corrected and '
          'helper gated to Simulated source',
          '_seek_corrected_temp(' in fn_body(
              core, 'evaluate_alarms')
          and "'Simulated'" in fn_body(
              core, '_seek_corrected_temp'))
    check('HUNT-502 pin: segmentation overlap '
          'qualification, tie, counterless join',
          'HUNT-502' in fn_body(
              batches, '_press_log_attempt')
          and 'score > best_score' in fn_body(
              batches, '_press_log_attempt'))
    check('HUNT-503 pin: record_press steps past '
          'taken counters for the batch',
          'HUNT-503' in fn_body(
              core, '_record_press_impl')
          and 'NQ_EVENTS_SELECT_BY_COUNTER' in fn_body(
              core, '_record_press_impl'))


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
           "LIKE 'R72%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R72%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\nRESULT = 1\n")
    except Exception:
        pass
    cleanup_rows()
    P.write_tags([(ARMED, False), (ABORT_ARMED, False),
                  (AT_DROP, ''), (LAST_TEMP, 0.0),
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

    # HUNT-497/498 pre-Dry-End early drop
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7971),
                  ('BeanName', 'R72 Early'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -129)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -129))])
res = {'before': rc.stats_line_text()}
rc.drop(); rc.update_stats_line()
res['after'] = rc.stats_line_text()
res['shares'] = rc.phase_share_pcts()
rc.finish(); s = mk(); rb.save_current_batch(s)
rb.stage_detail(7971); s = mk(); rb.detail_startup(s)
res['detail'] = {'dDtr': s.view.custom.dDtr,
                 'dPhases': s.view.custom.dPhases,
                 'dStats': s.view.custom.dStatsLine}
doc = rb.get_batch(7971)['document']
res['docPhases'] = doc.get('phases')
res['outcome'] = rb.roast_again_outcome_text(doc)
res['html'] = rb.build_summary_html(7971)[1]
RESULT = res
""")
    check('HUNT-497: pre-Dry-End Drop keeps Dry 2:09 '
          '100%, Dev and DTR absent',
          'Dry 2:09 100%' in out['after']
          and 'Dev --:-- --' in out['after']
          and 'DTR --' in out['after']
          and out['shares'] == [100, -1, -1], out)
    check('HUNT-498: saved early drop detail, outcome '
          'and HTML read DTR --, stored doc unchanged',
          out['detail']['dDtr'] == '--'
          and 'Development --:--' in out['detail']['dPhases']
          and 'Dev --:-- --' in out['detail']['dStats']
          and 'DTR --' in out['detail']['dStats']
          and out['outcome'].endswith(
              'Dry/Mai/Dev 100/--/--')
          and 'DTR' not in out['outcome']
          and '<td>Dev ratio (DTR)</td><td>--</td>'
              in out['html']
          and out['docPhases']['dtrPct'] == 0.0, out)
    rows = P.psql(
        "SELECT dtr_pct FROM (SELECT CASE WHEN "
        "(data->>'seededFromRoastLog' = 'true' OR "
        "data->'events'->'fcStart'->>'t' ~ "
        "'^([0-9]+([.][0-9]*)?|[.][0-9]+)$') "
        "THEN (data->'phases'->>'dtrPct')::float END "
        "AS dtr_pct FROM batches WHERE batch_number "
        "IN (7971, 1042) ORDER BY batch_number) x")
    check('HUNT-498: Log DTR gate nulls early drop, '
          'seeded batch keeps stored DTR',
          rows.splitlines()[0] != ''
          and float(rows.splitlines()[0]) > 0
          and len(rows.splitlines()) == 1, rows)
    recover_workspace()

    # HUNT-497 pre-FC
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7972),
                  ('BeanName', 'R72 PreFC'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -240)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -240))])
rc.stamp_event('DryEnd', 'Dry End')
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -400)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -400))])
res = {'before': rc.stats_line_text()}
rc.drop()
res['after'] = rc.stats_line_text()
res['shares'] = rc.phase_share_pcts()
RESULT = res
""")
    check('HUNT-497: pre-FC Drop closes Maillard at '
          'Drop, stats unchanged across Drop',
          out['before'] == out['after']
          and 'Mai 2:40 40%' in out['after']
          and out['shares'] == [60, 40, -1], out)
    recover_workspace()

    # HUNT-502 segmentation unit shapes
    out = probe(FAKE + """
def row(a, t, at, c, i):
    return {'action': a, 't': t, 'at_ms': at,
            'counter': c, 'id': i}
start = 1000000000000; end = start + 600000
foreign = [row('Charge', 0, start - 86400000, 1, 1),
           row('Fan +1', 0, start - 86399000, 2, 2),
           row('Drop', 600, start - 85800000, 3, 3),
           row('Finish', 600, start - 85799000, 4, 4),
           row('Reset', 600, start - 85798000, 5, 5)]
res = {'foreign': [x['action'] for x in
                   rb._press_log_attempt(
                       foreign, start, end, 600)]}
missing = [row('Fan +1', 0, start, 1, 1),
           row('Finish', 600, end, 2, 2),
           row('Save Batch', 600, end + 1000, 3, 3)]
res['missing'] = [x['action'] for x in
                  rb._press_log_attempt(
                      missing, start, end, 600)]
cl = [row('Charge', 0, start, None, 1),
      row('Fan +1', 0, start + 1000, 10, 2),
      row('Drop', 600, end, 11, 3),
      row('Finish', 600, end + 1000, 12, 4),
      row('Save Batch', 600, end + 2000, 13, 5)]
res['counterlessCharge'] = [x['action'] for x in
                            rb._press_log_attempt(
                                cl, start, end, 600)]
cl2 = [row('Charge', 0, start, 10, 1),
       row('Fan +1', 0, start + 1000, None, 2),
       row('Drop', 600, end, 11, 3),
       row('Finish', 600, end + 1000, 12, 4),
       row('Save Batch', 600, end + 2000, 13, 5),
       row('Reset', 601, end + 3000, 14, 6)]
res['counterlessFan'] = [x['action'] for x in
                         rb._press_log_attempt(
                             cl2, start, end, 600)]
saved = [row('Charge', 0, start, 1, 1),
         row('Drop', 600, end, 2, 2),
         row('Finish', 600, end + 1000, 3, 3),
         row('Reset', 601, end + 2000, 4, 4)]
later = [row('Charge', 0, end + 3600000, 5, 5),
         row('Drop', 600, end + 4200000, 6, 6),
         row('Finish', 600, end + 4201000, 7, 7),
         row('Reset', 601, end + 4202000, 8, 8)]
res['tie'] = [x['id'] for x in rb._press_log_attempt(
    saved + later, start, end, 600)]
RESULT = res
""")
    check('HUNT-502: foreign finished attempt with no '
          'window overlap reads empty',
          out['foreign'] == [], out)
    check('HUNT-502: missing Charge and Drop with '
          'Finish, Save and overlap qualifies',
          out['missing'] == ['Fan +1', 'Finish',
                             'Save Batch'], out)
    # HUNT-506 (round 73): a counterless Charge before
    # the first counted press stands alone now; the
    # counterless Fan inside the attempt still joins.
    check('HUNT-502/506: counterless Fan joins its '
          'counted attempt, counterless Charge before '
          'it stands alone',
          out['counterlessCharge'] == [
              'Fan +1', 'Drop', 'Finish',
              'Save Batch']
          and out['counterlessFan'] == [
              'Charge', 'Fan +1', 'Drop', 'Finish',
              'Save Batch', 'Reset'], out)
    check('HUNT-502: tied later foreign attempt does '
          'not displace the saved attempt',
          out['tie'] == [1, 2, 3, 4], out)

    # HUNT-503 counter reset, Library and Group
    for mode, number in (('Library', 7973),
                         ('Group', 7974)):
        recover_workspace()
        out = probe(FAKE + ("""
rc.reset_batch()
system.tag.writeBlocking(
    ['[default]Roastery/PressSlots/Slot%%02d' %% i
     for i in range(16)], [''] * 16)
rc.write_members([('ActionCounter', 1000),
                  ('BatchNumber', %d),
                  ('BeanName', 'R72 Counter'),
                  ('PressCaptureMode', '%s')])
rc.charge(); rc.stepper('FanLevel', 1, 'Fan')
s = mk(); rc.arm_abort_roast(s)
s = mk(); res = {'abort': rc.confirm_abort_roast(s)}
import time as _t; _t.sleep(4)
rc.reconcile_press_pending(0)
system.tag.writeBlocking(
    ['[default]Roastery/PressSlots/Slot%%02d' %% i
     for i in range(16)], [''] * 16)
rc.write_members([('ActionCounter', 1000),
                  ('BatchNumber', %d),
                  ('BeanName', 'R72 Counter'),
                  ('PressCaptureMode', '%s'),
                  ('State', 'Idle')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
res['saveNote'] = s.view.custom.saveNote
_t.sleep(4); rc.reconcile_press_pending(0)
res['log'] = presslog(%d)
RESULT = res
""" % (number, mode, number, mode, number)))
        rows = press_actions(number)
        check('HUNT-503 %s: counter reset steps past '
              'taken counters, saved log whole, aborted '
              'audit preserved' % mode,
              out['log'] == ['Charge', 'Drop', 'Finish',
                             'Save Batch']
              and 'Abort' in rows and 'Fan +1' in rows,
              (out, rows))
    recover_workspace()

    # HUNT-500/501 real rewind race, staged from Python
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7975),
                  ('BeanName', 'R72 Seek'),
                  ('PressCaptureMode', 'Group'),
                  ('AlarmDefsJson',
                   '[{"name":"Low","enabled":true,'
                   '"guard":"None","offsetSec":0,'
                   '"source":"BT","cond":"<=",'
                   '"value":300,"message":"LOW LATCHED",'
                   '"action":"Message"}]')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop()
res = {'drop': rc.read_members(
    ['DropTempF', 'SimSeekTargetSec'])}
rc.cool(); s = mk(); rc.unstamp_last_event(s)
s = mk(); rc.unstamp_last_event(s)
RESULT = res
""")
    mid_temp = None
    for _i in range(30):
        vals = read_tags([B + 'BeanTempF',
                          B + 'SimSeeking'])
        if vals[1] and vals[0] is not None \
                and vals[0] < 300:
            mid_temp = vals[0]
            break
        time.sleep(0.5)
    out2 = probe(FAKE + """
res = {'mid': rc.read_members(
    ['BeanTempF', 'SimSeeking', 'AlarmText'])}
rc.stamp_event('DryEnd', 'Dry End')
res['after'] = rc.read_members(
    ['BeanTempF', 'DryEndTempF', 'AlarmText',
     'AlarmActive', '_AlarmFiredJson'])
rc.drop()
res['redrop'] = rc.read_members(
    ['DropTempF', 'SimSeekTargetSec', 'BeanTempF'])
res['expected'] = rc._sim_cool_target_sec(
    res['after']['DryEndTempF'])
RESULT = res
""")
    check('HUNT-501: stamp in rewind race does not '
          'latch BT alarm on seek artifact',
          mid_temp is not None and mid_temp < 300
          and out2['after']['AlarmText'] == ''
          and out2['after']['AlarmActive'] is False
          and not out2['after']['_AlarmFiredJson'],
          (mid_temp, out2))
    check('HUNT-500: re-Drop in rewind race arms '
          'cooling seek from stamped DropTempF',
          out2['redrop']['SimSeekTargetSec']
          == out2['expected']
          == out['drop']['SimSeekTargetSec'],
          (out, out2))
    recover_workspace()
    reset_settings()

    # HUNT-501 non-simulated stale seeking flag
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7976),
                  ('BeanName', 'R72 Source Gate'),
                  ('PressCaptureMode', 'Library')])
rc.charge()
system.tag.writeBlocking(
    ['[default]Roastery/LastActionTempF'], [415.0])
rc.write_members([('ActiveSource', 'WebSocket'),
                  ('SimSeeking', True),
                  ('BeanTempF', 350.0)])
# Round 84: BeanTempF is an expression over the
# active source; on slower images it settles after
# the stamp reads it, and the check compares the
# stamp against the settled value. Wait for settle.
import time as _time
_time.sleep(2)
rc.stamp_event('DryEnd', 'Dry End')
RESULT = rc.read_members(['DryEndTempF', 'BeanTempF',
                          'ActiveSource'])
""")
    check('HUNT-501: stale seeking flag on WebSocket '
          'source does not correct the stamp',
          out['DryEndTempF'] == out['BeanTempF'] and out['DryEndTempF'] != 415.0, out)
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


def _stage(number, stage):
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', %d),
                  ('BeanName', 'R72 UI')])
rc.charge()
%s
RESULT = rc.read_members(['State'])['State']
""" % (number, stage))


def ui_phone(pw, width, theme, number, stage, shot,
             expect_dry, expect_mai):
    _stage(number, stage)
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
        btns = _dock_btns(pg)
        drop = [b for b in btns if b['t'] == 'Drop'][0]
        _click_path(pg, drop)
        pg.wait_for_timeout(1200)
        text = pg.evaluate(
            "() => document.body.innerText")
        btns = [b for b in _buttons(pg) if b['t']]
        new_roast = [b for b in btns
                     if b['t'] == 'New Roast']
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-497 UI %s: PhasesBar closes current '
              'phase, DEV target, no 100%% sentinel'
              % shot,
              tag(B + 'State') == 'Dropped'
              and expect_dry in text
              and expect_mai in text
              and 'DEV\ntarget' in text
              and '101%' not in text,
              text[text.find('PHASES'):
                   text.find('PHASES') + 220])
        check('HUNT-499 UI %s: New Roast disabled in '
              'Dropped' % shot,
              len(new_roast) >= 1
              and all(b['disabled'] for b in new_roast),
              new_roast)
        dock = _dock_btns(pg)
        cool = [b for b in dock if b['t'] == 'Cool'][0]
        _click_path(pg, cool)
        btns = [b for b in _buttons(pg) if b['t']]
        undo = [b for b in btns if b['t'] == 'Undo Cool']
        new_roast = [b for b in btns
                     if b['t'] == 'New Roast']
        pg.screenshot(path=SHOTS + '/' + shot
                      + '-cooling.png', full_page=True)
        check('HUNT-494/499 UI %s: Undo Cool enabled, '
              'New Roast disabled in Cooling' % shot,
              tag(B + 'State') == 'Cooling'
              and len([b for b in undo if b['dock']]) == 1
              and all(not b['disabled'] for b in undo)
              and all(b['disabled'] for b in new_roast),
              (undo, new_roast))
        _click_path(pg, undo[0])
        check('HUNT-494 UI %s: Undo Cool returns to '
              'Dropped' % shot,
              tag(B + 'State') == 'Dropped',
              tag(B + 'State'))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_desktop(pw):
    _stage(7979, '')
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
        btns = [b for b in _buttons(pg) if b['t']]
        drop = [b for b in btns if b['t'] == 'Drop'][0]
        _click_path(pg, drop)
        pg.wait_for_timeout(1200)
        text = pg.evaluate(
            "() => document.body.innerText")
        btns = [b for b in _buttons(pg) if b['t']]
        cool = [b for b in btns if b['t'] == 'Cool'][0]
        _click_path(pg, cool)
        btns = [b for b in _buttons(pg) if b['t']]
        undo = [b for b in btns if b['t'] == 'Undo Cool']
        new_roast = [b for b in btns
                     if b['t'] == 'New Roast']
        pg.screenshot(path=SHOTS
                      + '/r72-early-drop-1280-dark.png',
                      full_page=True)
        check('HUNT-497/499 UI desktop: DEV target after '
              'early Drop, Undo Cool enabled, New Roast '
              'disabled in Cooling',
              'DEV\ntarget' in text
              and '101%' not in text
              and len(undo) >= 1
              and not undo[0]['disabled']
              and all(b['disabled'] for b in new_roast),
              (undo, new_roast))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_phone(pw, 360, 'Dark', 7977, '',
                 'r72-early-drop-360-dark',
                 'DRYING\n', 'MAILLARD\ntarget')
        ui_phone(pw, 320, 'Light', 7978,
                 "now = system.date.now()\n"
                 "rc.write_members([('StartTime', "
                 "system.date.addSeconds(now, -240)), "
                 "('ChargeTime', "
                 "system.date.addSeconds(now, -240))])\n"
                 "rc.stamp_event('DryEnd', 'Dry End')\n"
                 "rc.write_members([('StartTime', "
                 "system.date.addSeconds(now, -400)), "
                 "('ChargeTime', "
                 "system.date.addSeconds(now, -400))])",
                 'r72-prefc-drop-320-light',
                 'DRYING\n04:00', 'MAILLARD\n02:')
        ui_desktop(pw)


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
    print('R72 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
