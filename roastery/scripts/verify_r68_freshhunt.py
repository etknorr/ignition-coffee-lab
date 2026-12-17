#!/usr/bin/env python3
"""Round 68 verification: pure testing round on round
67 recovery features. HUNT-473 Undo Drop refuses a
saved roast; HUNT-474 .alog import and HUNT-479 Add
Past Batch create skip the workspace claimed number;
HUNT-475 dock Reset refuses a live roast; HUNT-476
simulator rewind rate staging and press temp;
HUNT-477 suggestion latches re-arm on Undo Drop;
HUNT-478 turning point re-arms on Undo Drop;
HUNT-480 discard notes tell the truth; HUNT-481
cleared custom name saves with the fallback name;
HUNT-482 reset clears result members.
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
SHOTS = LAB + '/r68-shots'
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
    "        ['[default]R68Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R68Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R68Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R68Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R68Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R68Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R68Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R68Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R68Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R68Probe/Result') or ''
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
    core = src(CORE)
    batches = src(BATCHES)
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
    # HUNT-522 (polish round 76): the check is
    # identity gated now; a foreign saved batch or an
    # unknown answer still refuses.
    check('HUNT-473 pin superseded by HUNT-522: Undo '
          'Drop identity gates the log check',
          'def workspace_saved_identity' in core
          and '_undo_saved_refusal(self, vals,' in fn_body(
              core, 'unstamp_last_event')
          and 'already saved' in core)
    check('HUNT-474 pin: import numbering skips the '
          'workspace claim',
          'claimed' in fn_body(artisan, '_next_free_number')
          and "ws['State'] != 'Idle'" in fn_body(
              artisan, '_next_free_number'))
    check('HUNT-475 pin: dock Reset refuses live states '
          'at the routing layer',
          "intended == 'Reset'" in fn_body(core, 'dock_press')
          and "'Roasting', 'Dropped', 'Cooling'" in fn_body(
              core, 'dock_press'))
    check('HUNT-476 pin: rewind stages its opening rate '
          'by distance',
          'SIM_SEEK_APPROACH_RATE_MS' in fn_body(
              core, 'sim_rewind_roast')
          and 'SIM_SEEK_FAST_WINDOW' in fn_body(
              core, 'sim_rewind_roast'))
    check('HUNT-477/478 pin: Undo Drop re-arms '
          'suggestion latches and turning point',
          "'_DrySuggested', False" in fn_body(
              core, '_unstamp_drop')
          and '_rearm_turning_point()' in fn_body(
              core, '_unstamp_drop'))
    check('HUNT-479 pin: create refuses the workspace '
          'claimed number',
          'roast in the workspace' in fn_body(
              batches, '_create_submit'))
    check('HUNT-480 pin: discard notes distinguish '
          'unarmed-held and unknown',
          'was not armed' in fn_body(batches,
                                     'discard_unsaved')
          and "held['unknown']" in fn_body(
              batches, 'discard_unsaved'))
    check('HUNT-481 pin: document custom name falls '
          'back when cleared',
          "'Custom event %d' % i" in batches)
    check('HUNT-482 pin: reset clears result members',
          'RESULT_MEMBERS' in core
          and '_result_default' in fn_body(
              core, 'reset_batch'))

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
BBP = '[default]Roastery/Bbp/'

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
    "    return s\n")


def cleanup_rows():
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    for lo, hi in ((7800, 7899), (1049, 1059)):
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number BETWEEN %d AND %d' % (lo, hi))
        P.psql('DELETE FROM batches WHERE batch_number '
               'BETWEEN %d AND %d' % (lo, hi))
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R68%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R68%'")


def recover_workspace():
    try:
        probe(FAKE + "rc.reset_batch()\nRESULT = 1\n")
    except Exception:
        pass
    cleanup_rows()
    P.write_tags([(ARMED, False),
                  (B + 'CustomEvent1Name', ''),
                  (B + 'SimSeeking', False),
                  (B + 'State', 'Idle'),
                  (B + 'BatchNumber', 1042),
                  (B + 'BeanName', 'Ethiopia Guji')])
    time.sleep(0.6)


def press_actions(number):
    out = P.psql(
        'SELECT action FROM batch_events '
        'WHERE batch_number = %d ORDER BY id' % number)
    return [x for x in out.splitlines() if x]


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    check('discard arm starts False',
          tag(ARMED) is False, tag(ARMED))

    # ---- HUNT-473: save while Dropped, Undo Drop refuses
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7801),
                  ('BeanName', 'R68 Saved Drop')])
rc.charge(); rc.drop()
s = mk(); rb.save_current_batch(s)
save_note = s.view.custom.saveNote
s = mk()
undone = rc.unstamp_last_event(s)
vals = rc.read_members(['State', 'DropElapsedSec'])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'saveNote': save_note, 'undone': undone,
          'vals': vals,
          'secondNote': s.view.custom.saveNote,
          'saved': rb.get_batch(7801) is not None}
""")
    # HUNT-522: the identity matched saved roast
    # undoes; the re-save update makes it safe.
    check('HUNT-473 superseded by HUNT-522: Undo Drop '
          'reopens the identity matched saved roast, '
          're-save updates it',
          out['undone'] is True
          and out['vals']['State'] == 'Roasting'
          and out['vals']['DropElapsedSec'] == -1
          and 'Updated batch 7801' in out['secondNote']
          and out['saved'] is True, out)
    recover_workspace()

    # ---- HUNT-473 regression: unsaved Undo Drop works,
    # HUNT-477 latches, HUNT-478 TP re-arm
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7802),
                  ('BeanName', 'R68 Undo')])
rc.charge()
import time as _t; _t.sleep(2.0)
rc.write_members([('_DrySuggested', True),
                  ('_FcSuggested', True),
                  ('SuggestionText',
                   'BT crossed 300 F, stamp Dry End?'),
                  ('SuggestionActive', True),
                  ('SuggestionKind', 'DryEnd'),
                  ('TurningPointElapsedSec', 2),
                  ('TurningPointTempF', 390.7)])
rc.drop()
s = mk()
undone = rc.unstamp_last_event(s)
vals = rc.read_members(['State', 'DropElapsedSec',
                        '_DrySuggested', '_FcSuggested',
                        'TurningPointElapsedSec',
                        'TurningPointTempF'])
RESULT = {'undone': undone, 'vals': vals}
""")
    check('HUNT-473 regression: unsaved Undo Drop still '
          'returns to Roasting',
          out['undone'] is True
          and out['vals']['State'] == 'Roasting'
          and out['vals']['DropElapsedSec'] == -1, out)
    check('HUNT-477/487: only the suggestion showing '
          'at Drop re-arms on Undo Drop',
          out['vals']['_DrySuggested'] is False
          and out['vals']['_FcSuggested'] is True, out)
    check('HUNT-478: finalized TP does not survive Undo '
          'Drop unchanged',
          not (out['vals']['TurningPointElapsedSec'] == 2
               and abs(out['vals']['TurningPointTempF']
                       - 390.7) < 0.01), out)
    # HUNT-476: rewind landing + rate restore + press temp
    t0 = time.time()
    seeking = tag(B + 'SimSeeking')
    while seeking and time.time() - t0 < 40:
        time.sleep(0.5)
        seeking = tag(B + 'SimSeeking')
    # The rate restore can trail the landing by a beat
    # (a staging write from a concurrent advance handler
    # lands after the restore, then settles); poll for
    # the settled rate instead of reading it once.
    t0 = time.time()
    rate = tag('[default]Roastery/SimBaseRate')
    while int(rate or 0) != 1000 and time.time() - t0 < 10:
        time.sleep(0.5)
        rate = tag('[default]Roastery/SimBaseRate')
    counter = tag('[default]Roastery/SimProgramCounter')
    check('HUNT-476: rewind lands near the elapsed '
          'target with the base rate restored',
          seeking is False and counter is not None
          and int(counter) <= 20 and int(rate) == 1000,
          (seeking, counter, rate))
    try:
        P.drain_pending()
    except Exception:
        pass
    time.sleep(1.0)
    ptemp = P.psql(
        "SELECT bean_temp_f FROM batch_events WHERE "
        "batch_number = 7802 AND action = 'Unstamp Drop' "
        "ORDER BY id DESC LIMIT 1")
    check('HUNT-476: Unstamp Drop press row temp is a '
          'real reading, not the seek artifact',
          ptemp not in ('', None)
          and float(ptemp) > 300.0, ptemp)
    recover_workspace()

    # ---- HUNT-474: import skips the workspace claim
    with open(LAB + '/artisan-fixtures/sample-roast.alog') as f:
        alog = f.read()
    out = probe(FAKE + """
import roastery.artisan as ra
rc.reset_batch()
rc.write_members([('BatchNumber', 1049),
                  ('BeanName', 'R68 Import Claim')])
rc.charge()
profile = ra.parse_alog(%r)
number, msg = ra.import_profile(profile,
                                'sample-roast.alog')
vals = rc.read_members(['State', 'BatchNumber'])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
RESULT = {'importNumber': number, 'msg': msg,
          'vals': vals, 'note': s.view.custom.saveNote,
          'wsSaved': rb.get_batch(1049) is not None,
          'impSaved': rb.get_batch(number) is not None
                      if number else False}
""" % alog)
    check('HUNT-474: import renumbers around the live '
          'workspace claim and the roast still saves',
          out['importNumber'] not in (None, 1049)
          and out['vals']['BatchNumber'] == 1049
          and out['wsSaved'] is True
          and out['impSaved'] is True, out)
    recover_workspace()

    # ---- HUNT-475: dock Reset refuses live, works after
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7805),
                  ('BeanName', 'R68 Reset Guard')])
rc.charge()
res = {}
for label, params in (
        ('key', {'key': 'Reset', 'label': 'Reset',
                 'kind': 'standard'}),
        ('label', {'key': '',
                   'label': 'Reset / New Roast',
                   'kind': 'standard'})):
    s = mk(); s.view.params = params
    rc.dock_press(s)
    res[label] = rc.read_members(['State'])['State']
rc.drop()
s = mk(); s.view.params = {'key': 'Reset',
                           'label': 'Reset',
                           'kind': 'standard'}
rc.dock_press(s)
res['dropped'] = rc.read_members(['State'])['State']
rc.cool()
s = mk(); s.view.params = {'key': 'Reset',
                           'label': 'Reset',
                           'kind': 'standard'}
rc.dock_press(s)
res['cooling'] = rc.read_members(['State'])['State']
rc.finish()
s = mk(); rb.save_current_batch(s)
s = mk(); s.view.params = {'key': 'Reset',
                           'label': 'Reset',
                           'kind': 'standard'}
rc.dock_press(s)
res['completeSaved'] = rc.read_members(['State'])['State']
RESULT = res
""")
    check('HUNT-475: dock Reset refuses Roasting (key '
          'and label), Dropped and Cooling',
          out['key'] == 'Roasting'
          and out['label'] == 'Roasting'
          and out['dropped'] == 'Dropped'
          and out['cooling'] == 'Cooling', out)
    check('HUNT-475: dock Reset still works at Complete '
          'saved', out['completeSaved'] == 'Idle', out)
    recover_workspace()

    # ---- HUNT-479 + HUNT-480: held workspace corners
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7806),
                  ('BeanName', 'R68 Held')])
rc.charge(); rc.drop(); rc.finish()
res = {}
s = mk(); s.view.custom.editNote = ''
rb._create_submit(s, {'BatchNumber': 7806,
                      'BeanName': 'R68 Past'})
res['createNote'] = s.view.custom.editNote
res['created'] = rb.get_batch(7806) is not None
s = mk()
res['unarmedDiscard'] = rb.discard_unsaved(s)
res['unarmedNote'] = s.view.custom.saveNote
res['stateAfter'] = rc.read_members(['State'])['State']
# unknown held: patch the detector for one press
orig = rc.unsaved_finished_batch
try:
    rc.unsaved_finished_batch = lambda: {
        'number': 7806, 'bean': 'R68 Held',
        'unknown': True}
    rc.set_discard_unsaved_armed(True)
    s = mk()
    res['unknownDiscard'] = rb.discard_unsaved(s)
    res['unknownNote'] = s.view.custom.saveNote
finally:
    rc.unsaved_finished_batch = orig
res['finalState'] = rc.read_members(['State'])['State']
RESULT = res
""")
    check('HUNT-479: Add Past Batch create refuses the '
          'workspace claimed number',
          'workspace' in out['createNote']
          and out['created'] is False, out)
    check('HUNT-480: unarmed discard over a held roast '
          'says so truthfully',
          out['unarmedDiscard'] is False
          and 'not armed' in out['unarmedNote']
          and out['stateAfter'] == 'Complete', out)
    check('HUNT-480: unknown discard note does not call '
          'the roast unsaved',
          out['unknownDiscard'] is True
          and 'database did not answer'
          in out['unknownNote']
          and out['finalState'] == 'Idle', out)
    recover_workspace()

    # ---- HUNT-481: cleared custom name saves fallback
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7807),
                  ('BeanName', 'R68 Custom Name'),
                  ('CustomEvent1Name', 'R68 Slot')])
rc.charge()
rc.stamp_custom(1)
rc.write_members([('CustomEvent1Name', '')])
rc.drop(); rc.finish()
s = mk(); rb.save_current_batch(s)
doc = rb.get_batch(7807)
customs = (doc or {}).get('document', {}).get(
    'events', {}).get('custom', [])
RESULT = {'customs': customs,
          'note': s.view.custom.saveNote}
""")
    check('HUNT-481: cleared custom slot name saves as '
          'the Custom event N fallback',
          len(out['customs']) == 1
          and out['customs'][0].get('name')
          == 'Custom event 1', out)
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


def _btn(pg, name):
    return pg.get_by_role('button', name=name,
                          exact=True).first


def ui_checks(browser):
    # HUNT-473 UI superseded by HUNT-522: saved while
    # Dropped, Undo Stamp click reopens the identity
    # matched roast to Roasting (360 dark).
    probe(FAKE + """
rc.reset_batch()
rc.write_members([('BatchNumber', 7808),
                  ('BeanName', 'R68 UI Saved')])
rc.charge(); rc.drop()
s = mk(); rb.save_current_batch(s)
RESULT = {'state': rc.read_members(['State'])['State'],
          'note': s.view.custom.saveNote}
""")
    check('HUNT-473 UI staging: saved while Dropped',
          tag(B + 'State') == 'Dropped')
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    time.sleep(0.4)
    ctx = browser.new_context(
        viewport={'width': 360, 'height': 900})
    pg = ctx.new_page()
    try:
        pg.goto(BASE + '/', wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(5000)
        _dismiss(pg)
        pg.wait_for_timeout(1500)
        undo = _btn(pg, 'Undo Stamp')
        check('HUNT-473 UI: Undo Stamp present at 360px '
              'dark', undo.count() > 0)
        pg.screenshot(
            path=SHOTS + '/r68-saved-dropped-360-dark.png')
        if undo.count() > 0 and undo.is_enabled():
            undo.click(timeout=20000)
            pg.wait_for_timeout(2500)
        check('HUNT-522 UI: Undo click reopens the '
              'identity matched saved roast',
              tag(B + 'State') == 'Roasting'
              and tag(B + 'DropElapsedSec') == -1,
              tag(B + 'State'))
        pg.screenshot(
            path=SHOTS
            + '/r68-after-undo-identity-360-dark.png')
    finally:
        ctx.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover_workspace()

# ------------------------------------------------------------ main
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
        (B + 'BatchNumber', 1042),
        (B + 'BeanName', 'Ethiopia Guji'),
        (B + 'ActiveSource', 'Simulated'),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5),
        ('[default]Roastery/SelectedBatchNumber', 1042),
        ('[default]Roastery/RoastAgainSource', 0),
        ('[default]Roastery/RoastAgainOutcome', ''),
        (ARMED, False),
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
          'discard disarmed',
          tag(B + 'State') == 'Idle'
          and int(tag(B + 'BatchNumber')) == 1042
          and tag(ARMED) is False
          and tag(B + 'RoRDeltaSpanSec') == 20
          and tag(B + 'AucBegin') == 'TP'
          and tag(B + 'ChargeWeightG') == 200.0
          and tag(B + 'HarvestYear') == 2025
          and tag(B + 'RoasterHeating') == 0
          and tag(B + 'SimSeeking') is False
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
            recover_workspace()
    finally:
        probe_teardown()
    restore_baseline()
    final_checks()
    print('R68 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
