#!/usr/bin/env python3
"""Round 66 verification: the settings backup hunt.

A testing round per the alternation. Two hunters
probed round 65's complete whole-log backup (settings
in bundle version 2, the freshness line) and the
round 65 fixes under combination; nine confirmed
defects, HUNT-462 to HUNT-470, all fixed here.

HUNT-462: the app's own backup could be
unrestorable. The Settings editors do not enforce
the restore ranges (clearing the RoR Span field
writes 0), backup_settings carried the stored values
verbatim, and restoring that file refused the whole
bundle, batches included. backup_settings now
sanitizes each member to its spec row: numbers clamp
into range, text truncates to its cap with NULs and
lone surrogates stripped, and a value with no
restorable reading (null, a choice outside its set,
a JSON member its validator refuses) is omitted,
since a member the file does not carry is simply not
restored. A file the app writes always restores; a
hand-edited file is still refused, never clamped.

HUNT-463: settings applied at Complete and rewrote
the unsaved roast's document, because
build_document reads custom slot names, targets and
AUC settings from the tags at Save. Complete with a
batch number not in the log now holds settings like
the live states; Complete with the number already
saved applies.

HUNT-464: the settings skip note instructs a second
restore when idle, and that restore duplicated every
schedule row the first one added. Schedule rows now
dedupe on restore by bean (stock fold), target and
note, against the schedule on hand and rows added
earlier in the same restore; the counts gain
scheduleKept and the message names it.

HUNT-465: an empty settings object earned a
"Settings restored." note at Idle and the
restore-again note while live, though nothing was
carried; and a version 1 file carrying a settings
member dropped it silently. Empty settings earn no
note either way, and the version 1 member is named
as ignored.

HUNT-466: string numbers passed the strict-types
settings validation through float coercion, and
persisted verbatim inside AlarmDefsJson and
TargetPlanJson. Strings are refused in the scalar,
alarm offset and value, and plan point positions.

HUNT-467: an alarm extra key rode verbatim with no
size cap (a 2 MB extra restored and taxed every
alarm parse on every temp tick), and an unknown
setting key was echoed whole into the refusal.
AlarmDefsJson text is capped at 32768 characters and
the unknown-key echo at 40, control characters
stripped.

HUNT-468: a whole-string lone surrogate in a batch
document decoded cleanly, passed the plan, and
threw inside the insert loop's jsonEncode after
earlier batches had landed, a partial restore behind
a raw refusal; in a schedule note it stored as a
question mark. The plan now walks the whole bundle
for unpaired surrogates, the _has_nul twin, and
refuses plainly with zero writes. A valid pair, an
emoji, restores.

HUNT-469: a NUL or lone surrogate inside an alarm
name or message rode the outer AlarmDefsJson string
as a JSON escape the settings walk could not see.
The parsed definitions are checked in
_validate_alarm_defs_text.

HUNT-470: the freshness line read "no batches
since" when batches had been deleted after the
backup, implying the log still matched it. A stamped
count above the current count now reads "log changed
since".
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
SHOTS = LAB + '/r66-shots'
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
    "        ['[default]R66Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R66Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R66Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R66Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R66Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R66Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R66Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R66Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R66Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R66Probe/Result') or ''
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
    panel = load_view('BatchesPanel')
    m = re.search(r"json\.loads\(r'''(.*?)'''\)",
                  builder[builder.index(
                      'def batches_panel_view'):], re.S)

    def _strip905(node):
        # HUNT-905 pin move: BtLabel bindings and
        # the BT axis title are builder applied.
        if isinstance(node, dict):
            _pc = node.get('propConfig') or {}
            _had_pc = bool(_pc)
            for _k in list(_pc):
                if 'BtLabel' in str(_pc[_k]) \
                        or 'BtAxis' in str(_pc[_k]) \
                        or 'RorAxis' in str(_pc[_k]):
                    del _pc[_k]
            if node.get('propConfig') == {} \
                    and _had_pc \
                    and node.get('meta', {}).get('name'):
                del node['propConfig']
            for _ax in (node.get('props') or {}
                        ).get('yAxis') or []:
                _t = _ax.get('title') or {}
                if str(_t.get('text', '')).startswith(
                        'BT ('):
                    _t['text'] = _t['text'].replace(
                        'BT (', 'Bean Temp (', 1)
            for _v in node.values():
                _strip905(_v)
        elif isinstance(node, list):
            for _v in node:
                _strip905(_v)
    _strip905(panel)
    check('builder BatchesPanel literal matches view.json',
          m is not None and json.loads(m.group(1)) == panel)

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

    check('HUNT-462 pin: backup_settings sanitizes '
          'each member to its spec row',
          '_sanitize_backup_value(' in fn_body(
              core, 'backup_settings')
          and 'def _sanitize_backup_value' in core
          and 'def _clean_backup_text' in core)
    rst = fn_body(batches, 'restore_backup_text')
    check('HUNT-463 pin: Complete with an unsaved '
          'number holds settings',
          "ws['State'] == 'Complete'" in rst
          and 'live_n not in numbers' in rst
          and 'settings_hold' in rst)
    check('HUNT-464 pin: schedule dedupe by key, '
          'scheduleKept counted and named',
          'def _schedule_key' in batches
          and "counts['scheduleKept'] += 1" in rst
          and 'already on the schedule' in rst)
    plan = fn_body(batches, '_plan_backup')
    check('HUNT-465 pin: empty settings earn no note, '
          'version 1 settings named as ignored',
          "if plan['settings']:" in rst
          and 'settingsV1Ignored' in plan
          and 'Settings in a version 1 backup file were '
              in rst
          and 'ignored.' in rst)
    val = fn_body(core, 'validate_backup_settings')
    check('HUNT-466 pin: string numbers refused in '
          'scalar, alarm and plan positions',
          val.count('isinstance(v, basestring)') >= 2
          and 'isinstance(offset, basestring)' in core
          and 'isinstance(value, basestring)' in core
          and 'isinstance(p[0], basestring)' in core
          and 'isinstance(p[1], basestring)' in core)
    check('HUNT-467 pin: AlarmDefsJson capped, '
          'unknown-key echo capped at 40',
          'len(raw) > ALARM_DEFS_TEXT_MAX' in core
          and 'ALARM_DEFS_TEXT_MAX = 32768' in core
          and "u''.join(echo)[:40]" in core)
    check('HUNT-468 pin: the plan walks the bundle '
          'for unpaired surrogates',
          '_has_unpaired_surrogate(bundle)' in plan
          and 'def _has_unpaired_surrogate' in core)
    check('HUNT-469 pin: parsed alarm definitions '
          'checked for NUL and surrogates',
          '_settings_has_nul(defs)' in core
          and '_has_unpaired_surrogate(defs)' in core)
    label = find_comp(panel, 'LastBackupLabel')
    expr = ''
    try:
        expr = label['propConfig']['props.text'][
            'binding']['config']['expression']
    except Exception:
        pass
    check('HUNT-470 pin: the freshness expression '
          'reads log changed since below the stamped '
          'count',
          'log changed since' in expr
          and 'no batches since' in expr
          and 'batches since' in expr, expr)


# ------------------------------------------------------------ restore
def _restore(text):
    return probe(
        "import roastery.batches as rb\n"
        "try:\n"
        "    counts, msg = rb.restore_backup_text(TEXT)\n"
        "    RESULT = {'ok': True, 'counts': counts, "
        "'msg': msg}\n"
        "except Exception as e:\n"
        "    RESULT = {'ok': False, 'err': str(e)[:400]}\n"
        .replace('TEXT', repr(text)), timeout=180)


def _bundle(batches=None, sched=None, version=2,
            settings=None):
    doc = {'roasteryBackup': version,
           'exportedAt': '2026-12-10T00:00:00.000-07:00',
           'batches': batches or [], 'beanStock': [],
           'blendRecipes': [],
           'roastSchedule': sched or []}
    if settings is not None:
        doc['settings'] = settings
    return json.dumps(doc)


def _batch(number, bean='R66 Bean'):
    return {'batchNumber': number, 'beanName': bean,
            'roastStart': '2026-12-01T10:00:00.000-07:00',
            'roastEnd': '2026-12-01T10:12:00.000-07:00',
            'dropTempF': 410.0,
            'document': {
                'batchNumber': number, 'beanName': bean,
                'totalSec': 720, 'dropTempF': 410.0,
                'metadata': {'ChargeWeightG': 200.0}},
            'series': [{'t': 0, 'bt': 200.0, 'ror': 0.0,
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
            'SELECT COUNT(*) FROM batch_series')),
        'events': int(P.psql(
            'SELECT COUNT(*) FROM batch_events'))}


BASE_COUNTS = {'batches': 7, 'stock': 0, 'blends': 0,
               'sched': 0, 'series': 101, 'events': 0}

ALARM = {'name': 'R66 alarm', 'enabled': True,
         'guard': 'None', 'offsetSec': 0, 'source': 'BT',
         'cond': '>=', 'value': 430, 'message': 'hot',
         'action': 'Banner'}


def cleanup_rows():
    P.psql('DELETE FROM batches WHERE batch_number '
           'BETWEEN 7400 AND 7499')
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'BETWEEN 7400 AND 7499')
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R66%' OR bean_name LIKE 'r66%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R66%'")
    P.psql("DELETE FROM blend_recipes WHERE recipe_name "
           "LIKE 'R66%'")


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    check('deployed library carries the new helpers',
          probe("import roastery.core as rc\n"
                "RESULT = {'surr': hasattr(rc, "
                "'_has_unpaired_surrogate'), "
                "'san': hasattr(rc, "
                "'_sanitize_backup_value')}\n")
          == {'surr': True, 'san': True})

    # ---------- HUNT-462 own backup always restorable
    bad_alarm = dict(ALARM, name='x' * 201)
    set_ws(RoRDeltaSpanSec=0, RoRCurveFilter=9,
           DTRTargetPct=140.0, RoRClipHighF=5000.0,
           TargetChargeTempF=0.0,
           CustomEvent1Name='y' * 201,
           CustomEvent2Name=None, AucBegin='Bogus',
           AlarmDefsJson=json.dumps([bad_alarm]),
           TargetPlanJson='[[0, "200"], [60, 300]]')
    got = probe(
        "import roastery.core as rc\n"
        "import roastery.batches as rb\n"
        "fn, text = rb.build_backup_text()\n"
        "RESULT = {'settings': rc.backup_settings(),"
        " 'text': text}\n")
    st = got['settings']
    check('HUNT-462: numbers clamped into range',
          st.get('RoRDeltaSpanSec') == 1
          and st.get('RoRCurveFilter') == 5
          and st.get('DTRTargetPct') == 100.0
          and st.get('RoRClipHighF') == 1000.0
          and st.get('TargetChargeTempF') == 50.0, st)
    check('HUNT-462: text truncated, null, choice and '
          'JSON members omitted',
          len(st.get('CustomEvent1Name') or '') == 200
          and 'CustomEvent2Name' not in st
          and 'AucBegin' not in st
          and 'AlarmDefsJson' not in st
          and 'TargetPlanJson' not in st,
          sorted(st.keys()))
    reset_settings()
    r = _restore(got['text'])
    check('HUNT-462: own backup restores whole, '
          'batches too',
          r['ok'] and r['counts']['skipped'] == 7
          and r['counts']['settingsApplied'] == len(st)
          and 'Settings restored.' in r['msg'], r)
    check('HUNT-462: clamped values landed, omitted '
          'kept defaults',
          tag(B + 'RoRDeltaSpanSec') == 1
          and tag(B + 'AucBegin') == 'TP'
          and tag(B + 'AlarmDefsJson') == ALARM_BASELINE
          and tag(B + 'CustomEvent2Name') == '')
    reset_settings()

    # ---------- HUNT-463 Complete unsaved vs saved
    set_ws(State='Complete', BatchNumber=7499,
           CustomEvent1Name='R66 Orig')
    r = _restore(_bundle(settings={
        'CustomEvent1Name': 'R66 Renamed',
        'TargetDropSec': 999}))
    check('HUNT-463: Complete unsaved skips settings',
          r['ok'] and r['counts']['settingsApplied'] == 0
          and r['counts']['settingsSkipped'] == 2
          and 'Settings were not restored' in r['msg']
          and tag(B + 'CustomEvent1Name') == 'R66 Orig'
          and tag(B + 'TargetDropSec') == 630, r)
    set_ws(BatchNumber=1042)
    r = _restore(_bundle(settings={
        'CustomEvent1Name': 'R66 Renamed',
        'TargetDropSec': 999}))
    check('HUNT-463: Complete saved applies settings',
          r['ok'] and r['counts']['settingsApplied'] == 2
          and tag(B + 'CustomEvent1Name') == 'R66 Renamed'
          and tag(B + 'TargetDropSec') == 999, r)
    set_ws(State='Idle', BatchNumber=1042)
    reset_settings()

    # ---------- HUNT-464 schedule dedupe
    row = {'beanName': 'R66 Bean', 'targetG': 200,
           'note': 'first'}
    sched = [row, dict(row),
             {'beanName': 'r66 bean', 'targetG': 200.0,
              'note': 'first'},
             {'beanName': 'R66 Bean', 'targetG': 250,
              'note': 'first'}]
    text = _bundle(sched=sched,
                   settings={'RoRDeltaSpanSec': 44})
    r1 = _restore(text)
    check('HUNT-464: first restore adds distinct rows, '
          'keeps duplicates',
          r1['ok'] and r1['counts']['scheduleAdded'] == 2
          and r1['counts']['scheduleKept'] == 2
          and '2 schedule rows added (2 already on the '
              'schedule)' in r1['msg'], r1)
    r2 = _restore(text)
    check('HUNT-464: the instructed second restore '
          'adds none and applies the settings',
          r2['ok'] and r2['counts']['scheduleAdded'] == 0
          and r2['counts']['scheduleKept'] == 4
          and _counts()['sched'] == 2
          and tag(B + 'RoRDeltaSpanSec') == 44, r2)
    cleanup_rows()
    reset_settings()

    # ---------- HUNT-465 empty and v1 settings notes
    r = _restore(_bundle(settings={}))
    check('HUNT-465: empty settings at Idle, no note',
          r['ok'] and 'Settings' not in r['msg']
          and r['counts']['settingsApplied'] == 0
          and r['counts']['settingsSkipped'] == 0, r)
    set_ws(State='Roasting', BatchNumber=7498)
    r = _restore(_bundle(settings={}))
    check('HUNT-465: empty settings live, no note',
          r['ok'] and 'Settings' not in r['msg'], r)
    set_ws(State='Idle', BatchNumber=1042)
    r = _restore(_bundle(version=1, settings={
        'RoRDeltaSpanSec': 33}))
    check('HUNT-465: version 1 settings member named '
          'as ignored, nothing applied',
          r['ok'] and 'Settings in a version 1 backup '
          'file were ignored.' in r['msg']
          and tag(B + 'RoRDeltaSpanSec') == 20, r)

    # ---------- HUNT-466 strict numeric types
    cases = [
        ('span string', {'RoRDeltaSpanSec': '33'}),
        ('DTR string', {'DTRTargetPct': '22.5'}),
        ('alarm offset string', {'AlarmDefsJson':
            json.dumps([dict(ALARM, offsetSec='45')])}),
        ('alarm value string', {'AlarmDefsJson':
            json.dumps([dict(ALARM, value='400')])}),
        ('plan point string', {'TargetPlanJson':
            '[[0, "200"], [60, 300]]'}),
    ]
    for name, settings in cases:
        before = _counts()
        r = _restore(_bundle(settings=settings))
        check('HUNT-466: %s refused, zero writes' % name,
              not r['ok'] and 'malformed' in r['err']
              and _counts() == before
              and tag(B + 'RoRDeltaSpanSec') == 20, r)

    # ---------- HUNT-467 caps and echo
    big = dict(ALARM, extra='z' * 40000)
    r = _restore(_bundle(settings={
        'AlarmDefsJson': json.dumps([big])}))
    check('HUNT-467: oversized AlarmDefsJson refused, '
          'baseline kept',
          not r['ok'] and 'malformed' in r['err']
          and tag(B + 'AlarmDefsJson') == ALARM_BASELINE,
          r)
    r = probe(
        "import roastery.core as rc\n"
        "out = []\n"
        "for key in ('k' * 5000, 'a\\nb\\rc'):\n"
        "    try:\n"
        "        rc.validate_backup_settings({key: 1})\n"
        "        out.append('accepted')\n"
        "    except Exception as e:\n"
        "        out.append(str(e))\n"
        "RESULT = {'errs': out}\n")
    e1, e2 = r['errs']
    check('HUNT-467: unknown key echo capped at 40, '
          'no control characters',
          len(e1) < 120 and 'k' * 41 not in e1
          and '\n' not in e2 and '\r' not in e2
          and '(abc)' in e2, r)

    # ---------- HUNT-468 bundle surrogate walk
    good, bad = _batch(7401), _batch(7402)
    bad['document']['note'] = 'SURR'
    raw = _bundle([good, bad]).replace('SURR', '\\ud800')
    before = _counts()
    r = _restore(raw)
    check('HUNT-468: lone surrogate in a document '
          'refuses plainly, zero writes, the good '
          'batch not landed',
          not r['ok'] and 'invalid character' in r['err']
          and 'unpaired surrogate' not in r['err']
          and _counts() == before, r)
    raw = _bundle(sched=[{'beanName': 'R66 Bean',
                          'targetG': 200,
                          'note': 'SURR'}]
                  ).replace('SURR', '\\ud800')
    r = _restore(raw)
    check('HUNT-468: lone surrogate schedule note '
          'refused, not mangled to a question mark',
          not r['ok'] and _counts() == before, r)
    emoji = _batch(7403)
    emoji['document']['note'] = 'Cafe \u2615 \U0001f600'
    r = _restore(_bundle([emoji]))
    stored = P.psql("SELECT data->>'note' FROM batches "
                    'WHERE batch_number=7403')
    check('HUNT-468: a valid surrogate pair, an emoji, '
          'restores',
          r['ok'] and r['counts']['restored'] == 1
          and '\U0001f600' in stored, (r, stored))
    cleanup_rows()

    # ---------- HUNT-469 alarm inner NUL and surrogate
    nul_alarm = dict(ALARM, message='a\x00b')
    r = _restore(_bundle(settings={'AlarmDefsJson':
                                   json.dumps(
                                       [nul_alarm])}))
    check('HUNT-469: NUL inside an alarm message '
          'refused',
          not r['ok'] and 'invalid character' in r['err']
          and tag(B + 'AlarmDefsJson') == ALARM_BASELINE,
          r)
    surr_text = json.dumps(
        [dict(ALARM, message='SURR')]).replace(
            'SURR', '\\ud800')
    r = _restore(_bundle(settings={
        'AlarmDefsJson': surr_text}))
    check('HUNT-469: lone surrogate inside an alarm '
          'refused',
          not r['ok'] and 'invalid character' in r['err']
          and tag(B + 'AlarmDefsJson') == ALARM_BASELINE,
          r)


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


def _fresh_label(pg):
    loc = pg.locator('text=/No backup taken yet|Last backup/')
    return loc.first if loc.count() else None


def ui_checks(browser):
    # HUNT-470: stamped count 9 above the 7 batches on
    # hand, the log changed since the backup.
    probe("when = system.date.parse('2026-12-01 10:00:00',"
          " 'yyyy-MM-dd HH:mm:ss')\n"
          "system.tag.writeBlocking("
          "['[default]Roastery/LastBackupAt',"
          " '[default]Roastery/LastBackupBatchCount'],"
          " [when, 9])\nRESULT = {'ok': 1}\n")
    for w, theme in ((320, 'Dark'), (360, 'Light')):
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', theme)])
        time.sleep(0.4)
        ctx = browser.new_context(
            viewport={'width': w, 'height': 900})
        pg = ctx.new_page()
        try:
            pg.goto(BASE + '/log',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(5000)
            _dismiss(pg)
            pg.wait_for_timeout(1500)
            loc = _fresh_label(pg)
            text = loc.inner_text().strip() if loc else ''
            box = loc.bounding_box() if loc else None
            if loc:
                loc.scroll_into_view_if_needed()
                pg.wait_for_timeout(600)
                box = loc.bounding_box()
            shot = '%s/r66-fresh-changed-%d-%s.png' % (
                SHOTS, w, theme.lower())
            pg.screenshot(path=shot, full_page=False)
            check('HUNT-470 UI: overcount reads log '
                  'changed since at %dpx %s'
                  % (w, theme),
                  text == 'Last backup 2026-12-01, log '
                          'changed since', (text, shot))
            check('HUNT-470 UI: one line inside %dpx %s'
                  % (w, theme),
                  box is not None and box['x'] >= 0
                  and box['x'] + box['width'] <= w + 1
                  and box['height'] <= 24, box)
        finally:
            ctx.close()
    reset_freshness()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'System')])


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
    check('final: workspace Idle on 1042, defaults held',
          tag(B + 'State') == 'Idle'
          and int(tag(B + 'BatchNumber')) == 1042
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
    check('final: freshness tags back to unset',
          tag('[default]Roastery/LastBackupAt') is None
          and tag('[default]Roastery/'
                  'LastBackupBatchCount') == 0)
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
            cleanup_rows()
            reset_settings()
            set_ws(State='Idle', BatchNumber=1042)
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
    print('R66 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
