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
SHOTS = LAB + '/r73-shots'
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
    "        ['[default]R73Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R73Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R73Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R73Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R73Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R73Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R73Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R73Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R73Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R73Probe/Result') or ''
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
    check('HUNT-509 pin: finish records prior state, '
          'undo branch restores it, clears on charge '
          'and reset',
          '_set_finish_from_state(_prior)'
          in fn_body(core, 'finish')
          and 'def _undo_finish(' in core
          and '_undo_finish(self, vals)'
          in fn_body(core, 'unstamp_last_event')
          and "_set_finish_from_state('')"
          in fn_body(core, 'charge')
          and "_set_finish_from_state('')"
          in fn_body(core, 'reset_batch')
          and '_undo_saved_refusal'
          in fn_body(core, '_undo_finish'))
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
    setup = src(REPO + '/roastery/scripts'
                '/setup_roastery_v4_tags.py')
    check('HUNT-509 pin: FinishFromState root tag in '
          'setup, absent from backup allowlist',
          "mem('FinishFromState', 'String', ''" in setup
          and 'FinishFromState' not in core[
              core.index('SETTINGS_BACKUP_SPEC = ['):
              core.index('def backup_settings')])
    check('HUNT-504/508 pin: _dry_end_present beside '
          '_fc_start_present, applied in detail, '
          'outcome and phase analysis',
          'def _dry_end_present(' in batches
          and 'seededFromRoastLog' in fn_body(
              batches, '_dry_end_present')
          and '_dry_end_present(doc)' in fn_body(
              batches, 'detail_startup')
          and '_dry_end_present(doc)' in fn_body(
              batches, 'roast_again_outcome_text')
          and 'HUNT-504' in fn_body(
              batches, '_phase_analysis')
          and 'HUNT-508' in fn_body(
              batches, '_phase_analysis')
          and 'HUNT-508' in fn_body(core, '_phase_splits'))
    check('HUNT-505 pin: taken candidate jumps past '
          'max taken counter via SelectByBatch',
          'HUNT-505' in fn_body(core, '_record_press_impl')
          and 'NQ_EVENTS_SELECT_BY_BATCH'
          in fn_body(core, '_record_press_impl'))
    check('HUNT-506/507 pin: counterless join and '
          'overlap window proper',
          'HUNT-506' in fn_body(batches,
                                '_press_log_attempt')
          and 'HUNT-507' in fn_body(batches,
                                    '_press_log_attempt')
          and 'window_end + 120000'
          in fn_body(batches, '_press_log_attempt')
          and '7200000' not in fn_body(
              batches, '_press_log_attempt'))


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
           "LIKE 'R73%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R73%'")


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

    # HUNT-504 pre-Dry-End early drop, saved surfaces
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7981),
                  ('BeanName', 'R73 Early'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -129)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -129))])
rc.drop(); rc.update_stats_line()
res = {'live': rc.stats_line_text()}
rc.finish(); s = mk(); rb.save_current_batch(s)
rb.stage_detail(7981); s = mk(); rb.detail_startup(s)
res['detail'] = {'dPhases': s.view.custom.dPhases,
                 'dStats': s.view.custom.dStatsLine,
                 'analysis': [
                     [s.view.custom.analysisDs.getValueAt(r, c)
                      for c in range(3)]
                     for r in range(
                         s.view.custom.analysisDs.rowCount)]}
doc = rb.get_batch(7981)['document']
res['docPhases'] = doc.get('phases')
res['outcome'] = rb.roast_again_outcome_text(doc)
res['html'] = rb.build_summary_html(7981)[1]
RESULT = res
""")
    check('HUNT-504: saved early drop reads Dry whole, '
          'Mai absent, on detail, outcome, analysis, '
          'HTML; stored doc unchanged',
          'Dry 2:09 100%' in out['live']
          and 'Drying 02:09' in out['detail']['dPhases']
          and 'Maillard --:--' in out['detail']['dPhases']
          and 'Development --:--'
              in out['detail']['dPhases']
          and 'Dry 2:09 100%' in out['detail']['dStats']
          and 'Mai --:-- --' in out['detail']['dStats']
          and out['outcome'].endswith(
              'Dry/Mai/Dev 100/--/--')
          and ['Drying', '02:09', '100%']
              in out['detail']['analysis']
          and not any(r[0] == 'Maillard'
                      for r in out['detail']['analysis'])
          and '<td>Drying</td><td>02:09</td>'
              '<td>100%</td>' in out['html']
          and '<td>Maillard</td>' not in out['html']
          and out['docPhases']['dryingSec'] == 0
          and out['docPhases']['maillardSec'] == 129,
          out)
    recover_workspace()

    # HUNT-508 missed Dry End, FC Start stamped
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7982),
                  ('BeanName', 'R73 NoDry'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -510)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -510))])
rc.stamp_event('FirstCrackStart', 'First Crack Start')
res = {'roasting': rc.stats_line_text(),
       'sharesRoasting': rc.phase_share_pcts()}
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -630)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -630))])
rc.drop()
res['dropped'] = rc.stats_line_text()
res['shares'] = rc.phase_share_pcts()
rc.finish(); s = mk(); rb.save_current_batch(s)
rb.stage_detail(7982); s = mk(); rb.detail_startup(s)
res['detail'] = {'dPhases': s.view.custom.dPhases,
                 'dStats': s.view.custom.dStatsLine,
                 'analysis': [
                     [s.view.custom.analysisDs.getValueAt(r, c)
                      for c in range(3)]
                     for r in range(
                         s.view.custom.analysisDs.rowCount)]}
doc = rb.get_batch(7982)['document']
res['docPhases'] = doc.get('phases')
res['outcome'] = rb.roast_again_outcome_text(doc)
res['html'] = rb.build_summary_html(7982)[1]
RESULT = res
""")
    check('HUNT-508: missed Dry End reads Dry/Mai '
          'absent live and saved, Dev and DTR real',
          'Dry --:-- --' in out['roasting']
          and 'Mai --:-- --' in out['roasting']
          and 'Dry --:-- --' in out['dropped']
          and 'Mai --:-- --' in out['dropped']
          and 'Dev 2:00 19%' in out['dropped']
          and 'DTR 19%' in out['dropped']
          and out['shares'] == [-1, -1, 19]
          and 'Drying --:--' in out['detail']['dPhases']
          and 'Maillard --:--' in out['detail']['dPhases']
          and 'Development 02:00'
              in out['detail']['dPhases']
          and 'Dry --:-- --' in out['detail']['dStats']
          and 'Mai --:-- --' in out['detail']['dStats']
          and 'Dev 2:00 19%' in out['detail']['dStats']
          and 'Dry/Mai/Dev --/--/19' in out['outcome']
          and ['Development', '02:00', '19%']
              in out['detail']['analysis']
          and not any(r[0] in ('Drying', 'Maillard')
                      for r in out['detail']['analysis'])
          and '<td>Maillard</td>' not in out['html']
          and '81%' not in out['detail']['dStats']
          and out['docPhases']['maillardSec'] == 510,
          out)
    recover_workspace()

    # HUNT-509 Undo Finish from Cooling, series resume,
    # saved refusal
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7983),
                  ('BeanName', 'R73 UndoCool'),
                  ('PressCaptureMode', 'Library'),
                  ('SeriesCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.cool(); rc.finish()
res = {'state': rc.read_members(['State'])['State'],
       'from': rc._finish_from_state(),
       'samples': len(rc.curve_points())}
rc.write_members([('SimSeeking', False),
                  ('SimSeekTargetSec', -1)])
class CV:
    pass
cv = CV(); cv.value = 300.0
cv.timestamp = system.date.now()
rc.on_bean_temp('x', cv, False)
res['samplesComplete'] = len(rc.curve_points())
s = mk(); res['undo'] = rc.unstamp_last_event(s)
res['after'] = rc.read_members(['State'])['State']
res['fromAfter'] = rc._finish_from_state()
cv.timestamp = system.date.addSeconds(
    system.date.now(), 5)
rc.on_bean_temp('x', cv, False)
res['samplesCooling'] = len(rc.curve_points())
rc.finish()
res['fromAgain'] = rc._finish_from_state()
s = mk(); rb.save_current_batch(s)
s = mk(); res['undoSaved'] = rc.unstamp_last_event(s)
res['stateSaved'] = rc.read_members(['State'])['State']
res['log'] = presslog(7983)
RESULT = res
""")
    rows = press_actions(7983)
    # HUNT-522: the saved roast is identity matched,
    # so Undo Finish reopens it instead of refusing.
    check('HUNT-509: Undo Finish from Cooling restores '
          'Cooling, clears staging, series resumes, '
          'identity matched saved undo stands',
          out['state'] == 'Complete'
          and out['from'] == 'Cooling'
          and out['samplesComplete'] == out['samples']
          and out['undo'] is True
          and out['after'] == 'Cooling'
          and out['fromAfter'] == ''
          and out['samplesCooling']
              > out['samplesComplete']
          and out['fromAgain'] == 'Cooling'
          and out['undoSaved'] is True
          and out['stateSaved'] == 'Cooling'
          and rows.count('Finish') == 2
          and rows.count('Undo Finish') == 2
          and 'Undo Finish' in out['log'],
          (out, rows))
    recover_workspace()

    # HUNT-509 from Dropped, empty prior refusal,
    # clearing on charge, reset and abort
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7984),
                  ('BeanName', 'R73 UndoDrop'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
res = {'from': rc._finish_from_state()}
s = mk(); res['undo'] = rc.unstamp_last_event(s)
res['after'] = rc.read_members(['State'])['State']
rc.cool(); rc.finish()
res['fromCool'] = rc._finish_from_state()
rc._set_finish_from_state('')
s = mk(); res['undoEmpty'] = rc.unstamp_last_event(s)
res['stateEmpty'] = rc.read_members(['State'])['State']
rc.reset_batch()
res['fromReset'] = rc._finish_from_state()
rc._set_finish_from_state('Cooling')
rc.charge()
res['fromCharge'] = rc._finish_from_state()
rc._set_finish_from_state('Dropped')
s = mk(); rc.arm_abort_roast(s)
s = mk(); res['abort'] = rc.confirm_abort_roast(s)
res['fromAbort'] = rc._finish_from_state()
res['stateAbort'] = rc.read_members(['State'])['State']
RESULT = res
""")
    rows = press_actions(7984)
    check('HUNT-509: Undo Finish from Dropped, empty '
          'prior refusal, staging cleared on charge, '
          'reset and abort',
          out['from'] == 'Dropped'
          and out['undo'] is True
          and out['after'] == 'Dropped'
          and out['fromCool'] == 'Cooling'
          and out['undoEmpty'] is False
          and out['stateEmpty'] == 'Complete'
          and out['fromReset'] == ''
          and out['fromCharge'] == ''
          and out['abort'] is True
          and out['fromAbort'] == ''
          and out['stateAbort'] == 'Idle'
          and rows.count('Undo Finish') == 1,
          (out, rows))
    recover_workspace()

    # HUNT-505 sparse taken counters
    P.psql("INSERT INTO batch_events (batch_number, "
           "action, t_offset_sec, bean_temp_f, "
           "rate_of_rise_f, fan_level, heat_level, "
           "press_counter, pressed_at) VALUES "
           "(7985, 'Charge', 0, 200, 0, 5, 5, 5, "
           "now() - interval '1 day'), "
           "(7985, 'Fan +1', 10, 250, 0, 6, 5, 50, "
           "now() - interval '1 day'), "
           "(7985, 'Drop', 600, 400, 0, 6, 5, 51, "
           "now() - interval '1 day')")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('ActionCounter', 4),
                  ('BatchNumber', 7985),
                  ('BeanName', 'R73 Sparse'),
                  ('PressCaptureMode', 'Library')])
rc.charge(); now = system.date.now()
rc.write_members([('StartTime',
                   system.date.addSeconds(now, -600)),
                  ('ChargeTime',
                   system.date.addSeconds(now, -600))])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
res = {'log': presslog(7985)}
RESULT = res
""")
    counters = P.psql(
        'SELECT press_counter FROM batch_events '
        'WHERE batch_number = 7985 '
        'ORDER BY press_counter')
    check('HUNT-505: candidate in sparse taken set '
          'jumps past max, attempts do not interleave, '
          'saved log whole',
          out['log'] == ['Charge', 'Drop', 'Finish',
                         'Save Batch']
          and counters.splitlines() == [
              '5', '50', '51', '52', '53', '54', '55'],
          (out, counters))
    recover_workspace()

    # HUNT-506 and HUNT-507 segmentation shapes
    out = probe(FAKE + """
def row(a, t, at, c, i):
    return {'action': a, 't': t, 'at_ms': at,
            'counter': c, 'id': i}
start = 1000000000000; end = start + 600000
saved = [row('Charge', 0, start, 10, 10),
         row('Drop', 600, end, 11, 11),
         row('Finish', 605, end + 5000, 12, 12),
         row('Save Batch', 606, end + 6000, 13, 13)]
res = {}
res['abortPoison'] = [x['action'] for x in
    rb._press_log_attempt(
        saved + [row('Abort', 0, start - 60000,
                     None, 1)], start, end, 600)]
prior = [row('Charge', 0, start - 180000, 1, 1),
         row('Fan +1', 10, start - 90000, 2, 2),
         row('Abort', 20, start - 60000, None, 3)]
res['abortPreceding'] = [x['id'] for x in
    rb._press_log_attempt(prior + saved, start, end,
                          600)]
res['chargeBefore'] = [x['action'] for x in
    rb._press_log_attempt(
        [row('Charge', 0, start - 30000, None, 1),
         row('Fan +1', 5, start + 5000, 10, 10),
         row('Drop', 600, end, 11, 11),
         row('Finish', 605, end + 5000, 12, 12),
         row('Save Batch', 606, end + 6000, 13, 13)],
        start, end, 600)]
res['resetBefore'] = [x['action'] for x in
    rb._press_log_attempt(
        saved + [row('Reset', 0, start - 60000,
                     None, 1)], start, end, 600)]
foreign = [row('Charge', 0, end + 3600000, 20, 20),
           row('Drop', 600, end + 4200000, 21, 21),
           row('Finish', 605, end + 4205000, 22, 22),
           row('Save Batch', 606, end + 4206000, 23, 23)]
res['foreignLate'] = [x['action'] for x in
    rb._press_log_attempt(foreign, start, end, 600)]
res['savedPlusForeign'] = [x['id'] for x in
    rb._press_log_attempt(saved + foreign, start, end,
                          600)]
late = [row('Charge', 0, start, 10, 10),
        row('Drop', 600, end, 11, 11),
        row('Finish', 3600, end + 3600000, 12, 12),
        row('Save Batch', 3700, end + 3700000, 13, 13)]
res['lateFinishSave'] = [x['action'] for x in
    rb._press_log_attempt(late, start, end, 600)]
only_late = [row('Finish', 3600, end + 3600000, 12, 12),
             row('Save Batch', 3700, end + 3700000,
                 13, 13)]
res['onlyLate'] = [x['action'] for x in
    rb._press_log_attempt(only_late, start, end, 600)]
missing = [row('Fan +1', 0, start, 1, 1),
           row('Finish', 600, end, 2, 2),
           row('Save Batch', 600, end + 1000, 3, 3)]
res['missing'] = [x['action'] for x in
    rb._press_log_attempt(missing, start, end, 600)]
clfan = [row('Charge', 0, start, 10, 10),
         row('Fan +1', 5, start + 5000, None, 2),
         row('Drop', 600, end, 11, 11),
         row('Finish', 605, end + 5000, 12, 12),
         row('Save Batch', 606, end + 6000, 13, 13)]
res['counterlessFan'] = [x['action'] for x in
    rb._press_log_attempt(clfan, start, end, 600)]
RESULT = res
""")
    whole = ['Charge', 'Drop', 'Finish', 'Save Batch']
    check('HUNT-506: counterless Abort and Reset '
          'before first counted press do not poison '
          'the saved attempt',
          out['abortPoison'] == whole
          and out['resetBefore'] == whole
          and out['abortPreceding'] == [10, 11, 12, 13],
          out)
    check('HUNT-506: counterless Charge before first '
          'counted press stands alone, saved attempt '
          'still whole',
          out['chargeBefore'] == [
              'Fan +1', 'Drop', 'Finish', 'Save Batch'],
          out)
    check('HUNT-507: foreign attempt within 2h after '
          'roastEnd does not qualify on overlap',
          out['foreignLate'] == []
          and out['savedPlusForeign'] == [10, 11, 12, 13]
          and out['onlyLate'] == [], out)
    check('HUNT-507: late Finish and Save ride along '
          'once qualified; in-window missing Charge '
          'and Drop still qualifies',
          out['lateFinishSave'] == whole
          and out['missing'] == [
              'Fan +1', 'Finish', 'Save Batch']
          and out['counterlessFan'] == [
              'Charge', 'Fan +1', 'Drop', 'Finish',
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
                  ('BeanName', 'R73 UI'),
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
                 'r73-undo-finish-360-dark')
        ui_phone(pw, 320, 'Light', 7987,
                 'r73-undo-finish-320-light')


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
    print('R73 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
