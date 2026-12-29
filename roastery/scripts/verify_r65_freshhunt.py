#!/usr/bin/env python3
"""Round 65 verification: complete whole-log backup
plus the four Hunter A defects on round 63/64's
backup/restore.

HUNT-461 (feature): bundle version 2 carries an
optional settings object from the explicit allowlist
in roastery.core (SETTINGS_BACKUP_SPEC: alarm
definitions, phase and DTR targets, legacy target
points and TargetPlanJson, RoR parameters, AUC
settings, display options, playback and suggestion
switches, custom slot names, kinds and enabled
flags, CompareAlignEvent, PhaseFromBg; never State,
live temps, ActiveSource, per-roast metadata or
batch staging). Restore validates settings in the
whole-bundle plan before any write, reusing the
editor clamps and alarm validation; hostile
settings refuse the bundle with zero writes.
Version 1 files restore exactly as before. Settings
apply only when no roast is live (Roasting,
Dropped, Cooling: skipped with a truthful note,
batches still restore). Freshness: the root memory
tags LastBackupAt and LastBackupBatchCount, written
by the download handler on success only, read by
one fixed line in the BatchesPanel backup row
('No backup taken yet' / 'Last backup <date>, no
batches since' / 'N batch(es) since'), fitting
320px and 360px in both themes.

HUNT-457: a restored batch kept its document
stockDeducted flag though restore deducts nothing,
so deleting or editing it fabricated stock. Restore
clears the flag beside the batchNumber rewrite.

HUNT-458: plan validation missed values Postgres
rejects (series ts calendar validity, NUL in
document and stock strings), so restore wrote
partially then reported refusal with a raw Postgres
error. The plan now refuses impossible series and
roast timestamps and any NUL anywhere in the
bundle, before any insert.

HUNT-459: series t past the INTEGER maximum was
silently dropped by the InsertBatch guard while
restore reported success. The plan refuses it.

HUNT-460: NFC and NFD spellings of one bean name
duplicated batch and stock on restore. _stock_key,
_filter_fold and the backup fingerprint normalize
to NFC (Jython unicodedata, verified live); stored
display names are unchanged and the sharp-s fold
still holds.
"""
import ast
import glob
import json
import os
import re
import subprocess
import sys
import time
import unicodedata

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
SETUP = REPO + '/roastery/scripts/setup_roastery_v4_tags.py'
BASE = ('http://localhost:8088/data/perspective/client'
        '/Roastery')
SHOTS = LAB + '/r65-shots'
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
    "        ['[default]R65Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R65Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R65Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R65Probe', 'tagType': 'Folder',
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
    _seq[0] = int(tag('[default]R65Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R65Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=180):
    P.write_tags([('[default]R65Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R65Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(tag('[default]R65Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = tag('[default]R65Probe/Result') or ''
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

    spec = core[core.index('SETTINGS_BACKUP_SPEC = ['):]
    spec = spec[:spec.index('def backup_settings')]
    for member in ('AlarmDefsJson', 'PhaseDryTargetSec',
                   'DTRTargetPct', 'TargetPlanJson',
                   'RoRDeltaSpanSec', 'AucBegin',
                   'DispBtWidth', 'PlaybackEnabled',
                   'SuggestFcEnabled', 'CompareAlignEvent',
                   'PhaseFromBg'):
        check('HUNT-461 pin: allowlist carries %s' % member,
              ("'%s'" % member) in spec)
    for member in ('State', 'ActiveSource', 'BeanTempF',
                   'BatchNumber', 'ChargeWeightG',
                   'FanLevel', 'ThemeMode',
                   'PeriscopeAvailable'):
        check('HUNT-461 pin: allowlist excludes %s' % member,
              ("'%s'" % member) not in spec)
    check('HUNT-461 pin: bundle version 2, version 1 '
          'still read',
          'BACKUP_VERSION = 2' in batches
          and 'BACKUP_VERSIONS = (1, 2)' in batches)
    plan = fn_body(batches, '_plan_backup')
    check('HUNT-461 pin: settings validate in the plan',
          'validate_backup_settings' in plan)
    check('HUNT-458 pin: the plan refuses NUL anywhere '
          'and impossible series timestamps',
          '_has_nul(bundle)' in plan
          and '_valid_backup_ts' in plan)
    check('HUNT-459 pin: the plan bounds series t at '
          'the INTEGER maximum',
          "float(row['t']) > 2147483647" in plan)
    rst = fn_body(batches, 'restore_backup_text')
    check('HUNT-457 pin: restore clears stockDeducted',
          "doc['stockDeducted'] = False" in rst
          # HUNT-540 (round 77): grams and pending strip
          # beside the flag clear.
          and "doc.pop('stockDeductedGrams', None)" in rst
          and "doc.pop('stockSettlePending', None)" in rst)
    check('HUNT-461 pin: settings skip while a roast '
          'is live, with the note',
          "'Roasting', 'Dropped', 'Cooling'" in rst
          and 'Settings were not restored' in rst)
    check('HUNT-460 pin: stock key and fingerprint '
          'normalize to NFC',
          'unicodedata.normalize' in batches
          and '_nfc(bean_name' in batches)
    dl = fn_body(batches, 'backup_download')
    check('HUNT-461 pin: freshness tags write after '
          'the download, on success only',
          dl.index('perspective.download')
          < dl.index('LAST_BACKUP_AT_TAG'))
    setup = src(SETUP)
    check('HUNT-461 pin: setup script creates the '
          'freshness root tags',
          "mem('LastBackupAt', 'DateTime'" in setup
          and "mem('LastBackupBatchCount', 'Int4', 0"
          in setup)
    label = find_comp(panel, 'LastBackupLabel')
    row = find_comp(panel, 'BackupRow')
    check('HUNT-461 pin: the freshness line lives in '
          'the backup row with note and ellipsis classes',
          label is not None and row is not None
          and label in row.get('children', [])
          and label['props']['style']['classes']
          == 'roast-note roast-ellipsis')
    expr = ''
    try:
        expr = label['propConfig']['props.text'][
            'binding']['config']['expression']
    except Exception:
        pass
    check('HUNT-461 pin: the freshness expression '
          'carries never, zero and N wording',
          'No backup taken yet' in expr
          and 'no batches since' in expr
          and 'batches since' in expr
          and 'LastBackupAt' in expr, expr)


# ------------------------------------------------------------ restore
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


def _bundle(batches, stock=None, blends=None, sched=None,
            version=1, settings=None):
    doc = {'roasteryBackup': version,
           'exportedAt': '2026-12-09T00:00:00.000-07:00',
           'batches': batches, 'beanStock': stock or [],
           'blendRecipes': blends or [],
           'roastSchedule': sched or []}
    if settings is not None:
        doc['settings'] = settings
    return json.dumps(doc)


def _batch(number, bean, start='2026-12-01T10:00:00.000-07:00',
           end='2026-12-01T10:12:00.000-07:00', doc=None,
           series=None, drop=410.0):
    d = doc if doc is not None else {
        'batchNumber': number, 'beanName': bean,
        'totalSec': 720, 'dropTempF': drop,
        'metadata': {'ChargeWeightG': 200.0}}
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


def _delete_batch(number, settle=False):
    return probe(
        "import roastery.batches as rb\n"
        "RESULT = {'r': rb.delete_batch(%d, "
        "settle_stock=%s)}\n" % (number, settle))


def _stock_g(bean):
    v = P.psql("SELECT stock_g FROM bean_stock "
               "WHERE bean_name = '%s'" % bean)
    return float(v) if v else None


def _drop_stock(bean):
    P.psql("DELETE FROM bean_stock WHERE bean_name = '%s'"
           % bean)


def settings_checks():
    reset_settings()
    # The built bundle is version 2 and carries exactly
    # the allowlist.
    r = probe(
        "import roastery.batches as rb\n"
        "fn, text = rb.build_backup_text()\n"
        "b = system.util.jsonDecode(text)\n"
        "RESULT = {'version': b.get('roasteryBackup'), "
        "'keys': sorted(b.keys()), "
        "'settings': sorted((b.get('settings') or {})"
        ".keys())}\n", timeout=180)
    names = settings_now()['names']
    check('HUNT-461: the backup bundle is version 2 '
          'with a settings object',
          r['version'] == 2 and 'settings' in r['keys'], r)
    check('HUNT-461: bundle settings are exactly the '
          'core allowlist',
          r['settings'] == sorted(names),
          (r['settings'], names))

    # Non-default round trip, byte identical.
    alarms = json.dumps([
        {'name': 'R65 watch', 'enabled': False,
         'guard': 'FC Start', 'offsetSec': 45,
         'source': 'RoR', 'cond': '<=', 'value': 6.5,
         'message': 'RoR low', 'action': 'Message'},
        {'name': 'R65 high', 'enabled': True,
         'guard': 'None', 'offsetSec': 0, 'source': 'BT',
         'cond': '>=', 'value': 425,
         'message': 'Too hot', 'action': 'Banner'}])
    plan_json = ('[[0, 195.0], [250, 305.0], '
                 '[520, 388.0], [640, 418.0]]')
    nondefault = {
        'AlarmDefsJson': alarms,
        'PhaseDryTargetSec': 300,
        'PhaseMaillardTargetSec': 200,
        'PhaseDevTargetSec': 170,
        'DTRTargetPct': 22.5,
        'TargetChargeTempF': 195.0,
        'TargetDryEndSec': 250,
        'TargetDryEndTempF': 305.0,
        'TargetFCSec': 520,
        'TargetFCTempF': 388.0,
        'TargetDropSec': 640,
        'TargetDropTempF': 418.0,
        'TargetPlanJson': plan_json,
        'RoRDeltaSpanSec': 25,
        'RoRCurveFilter': 2,
        'RoRDeltaFilter': 5,
        'RoRSmoothSpikes': False,
        'RoRPolyfit': True,
        'RoROptimalSmoothing': True,
        'RoRClipLowF': -12.0,
        'RoRClipHighF': 70.0,
        'AucBegin': 'FC Start',
        'AucBaseTempF': 220.0,
        'AucBaseFromEvent': True,
        'AucTargetFMin': 1200.0,
        'AucGuideEnabled': False,
        'ProjectionEnabled': False,
        'ProjectionMode': 'Quadratic',
        'DisplaySmoothing': 3,
        'DispBtWidth': 4,
        'DispBtStyle': 'dashed',
        'DispRorWidth': 1,
        'DispRorStyle': 'dotted',
        'DispGhostWidth': 5,
        'DispGhostStyle': 'dashed',
        'DispRorFill': True,
        'DispMarkerSize': 8,
        'DispAxisFormat': 'mm:ss',
        'PlaybackEnabled': False,
        'PlaybackSound': True,
        'SuggestDryEndEnabled': False,
        'SuggestFcEnabled': False,
        'CustomEvent1Name': 'Airflow Check',
        'CustomEvent1Kind': 'Airflow',
        'CustomEvent1Enabled': False,
        'CustomEvent2Name': 'Bean Note',
        'CustomEvent2Kind': 'Note',
        'CompareAlignEvent': 'fcStart',
        'PhaseFromBg': True,
    }
    P.write_tags([(B + k, v) for k, v in nondefault.items()])
    time.sleep(0.6)
    snap = settings_now()['s']
    r = probe(
        "import roastery.batches as rb\n"
        "fn, text = rb.build_backup_text()\n"
        "RESULT = {'text': text}\n", timeout=180)
    reset_settings()
    rr = _restore(r['text'])
    after = settings_now()['s']
    check('HUNT-461: non-default settings restore '
          'byte-identical (alarms, targets, plan, '
          'custom names included)',
          rr['ok'] and after == snap
          and after['AlarmDefsJson'] == alarms
          and after['TargetPlanJson'] == plan_json
          and after['CustomEvent1Name'] == 'Airflow Check',
          (rr, {k: (snap.get(k), after.get(k))
                for k in snap if snap.get(k) != after.get(k)}))
    check('HUNT-461: the restore counts and names the '
          'applied settings',
          rr['ok']
          and rr['counts']['settingsApplied'] == len(names)
          and rr['counts']['settingsSkipped'] == 0
          and 'Settings restored.' in rr['msg'], rr)
    reset_settings()

    # Version 1 restores exactly as before: no settings
    # touched, no settings note.
    set_ws(RoRDeltaSpanSec=33)
    rr = _restore(_bundle(
        [_batch(1210, 'R65 V1 Bean')],
        stock=[{'beanName': 'R65 V1 Bean', 'stockG': 600}],
        version=1))
    check('HUNT-461: a version 1 bundle restores as '
          'before and touches no settings',
          rr['ok'] and rr['counts']['restored'] == 1
          and rr['counts']['settingsApplied'] == 0
          and 'Settings' not in rr['msg']
          and tag(B + 'RoRDeltaSpanSec') == 33, rr)
    _delete_batch(1210)
    _drop_stock('R65 V1 Bean')
    set_ws(RoRDeltaSpanSec=20)

    # Hostile settings refuse the whole bundle.
    hostiles = {
        'span out of range': {'RoRDeltaSpanSec': 999},
        'span wrong type': {'RoRDeltaSpanSec': 'fast'},
        'bool wrong type': {'PlaybackEnabled': 'yes'},
        'alarm junk JSON': {'AlarmDefsJson': 'not json {'},
        'alarm bad cond': {'AlarmDefsJson': json.dumps([
            {'name': 'X', 'enabled': True, 'guard': 'None',
             'offsetSec': 0, 'source': 'BT', 'cond': 'GT',
             'value': 400, 'message': 'm',
             'action': 'Banner'}])},
        'alarm missing field': {'AlarmDefsJson': json.dumps([
            {'name': 'X', 'enabled': True}])},
        'custom name NUL': {
            'CustomEvent1Name': 'Bad\u0000Name'},
        'unknown setting': {'State': 'Roasting'},
        'align choice junk': {'CompareAlignEvent': 'middle'},
        'plan invalid': {
            'TargetPlanJson': '[[0, 200.0], [0, 300.0]]'},
        'display width junk': {'DispBtWidth': 99},
        'auc begin junk': {'AucBegin': 'Drop'},
        'dtr out of range': {'DTRTargetPct': 140.0},
    }
    before = _counts()
    refused = {}
    for label, settings in hostiles.items():
        rr = _restore(_bundle(
            [_batch(1211, 'R65 Hostile Bean')],
            version=2, settings=settings))
        refused[label] = (not rr['ok'])
    rr = _restore(_bundle([], version=2, settings='junk'))
    refused['settings not an object'] = (not rr['ok'])
    check('HUNT-461: every hostile settings bundle is '
          'refused', all(refused.values()), refused)
    check('HUNT-461: hostile settings wrote nothing, '
          'not even the valid batch beside them',
          _counts() == before, _counts())
    check('HUNT-461: hostile settings changed no tag',
          tag(B + 'RoRDeltaSpanSec') == 20
          and tag(B + 'AlarmDefsJson') == ALARM_BASELINE
          and tag(B + 'CustomEvent1Name') == '')

    # Settings skipped while a roast is live; batches
    # still restore.
    for state in ('Roasting', 'Dropped', 'Cooling'):
        set_ws(State=state, BatchNumber=1049)
        rr = _restore(_bundle(
            [], version=2,
            settings={'RoRDeltaSpanSec': 44}))
        check('HUNT-461: settings skip with a truthful '
              'note while %s' % state,
              rr['ok']
              and rr['counts']['settingsApplied'] == 0
              and rr['counts']['settingsSkipped'] == 1
              and 'Settings were not restored' in rr['msg']
              and tag(B + 'RoRDeltaSpanSec') == 20, rr)
    set_ws(State='Roasting', BatchNumber=1049)
    rr = _restore(_bundle(
        [_batch(1212, 'R65 Live Bean')], version=2,
        settings={'RoRDeltaSpanSec': 44}))
    check('HUNT-461: batches still restore while the '
          'settings are held back',
          rr['ok'] and rr['counts']['restored'] == 1
          and tag(B + 'RoRDeltaSpanSec') == 20, rr)
    set_ws(State='Idle', BatchNumber=1042)
    _delete_batch(1212)
    # And the same settings land once idle.
    rr = _restore(_bundle(
        [], version=2, settings={'RoRDeltaSpanSec': 44}))
    check('HUNT-461: the held-back settings apply on '
          'an idle restore',
          rr['ok'] and rr['counts']['settingsApplied'] == 1
          and tag(B + 'RoRDeltaSpanSec') == 44, rr)
    set_ws(RoRDeltaSpanSec=20)


def defect_checks():
    # HUNT-457: delete and edit after restore fabricate
    # nothing.
    bean = 'R65 Stock Bean'
    # HUNT-540 (round 77): the bundle document also
    # carries the actual grams and a pending settle;
    # restore strips both beside the flag.
    doc = {'batchNumber': 1213, 'beanName': bean,
           'totalSec': 720, 'dropTempF': 410.0,
           'stockDeducted': True,
           'stockDeductedGrams': 200.0,
           'stockSettlePending': {
               'oldBean': bean, 'oldGrams': 200.0,
               'state': {'positionBean': bean,
                         'positionGrams': 200.0,
                         'settledChargeGrams': 200.0,
                         'owedRefunds': []}},
           'metadata': {'ChargeWeightG': 200.0}}
    rr = _restore(_bundle(
        [_batch(1213, bean, doc=doc)],
        stock=[{'beanName': bean, 'stockG': 800}]))
    flag = P.psql(
        "SELECT (data->>'stockDeducted') || '|' || "
        "(data ? 'stockDeductedGrams') || '|' || "
        "(data ? 'stockSettlePending') FROM batches "
        "WHERE batch_number = 1213")
    check('HUNT-457: the restored document no longer '
          'claims a deduction',
          rr['ok'] and flag == 'false|false|false'
          and _stock_g(bean) == 800.0, (rr, flag))
    _delete_batch(1213, settle=True)
    check('HUNT-457: deleting the restored batch '
          'fabricates no stock',
          _stock_g(bean) == 800.0, _stock_g(bean))
    rr = _restore(_bundle([_batch(1213, bean, doc=doc)]))
    probe(
        "import roastery.batches as rb\n"
        "b = rb.get_batch(1213)\n"
        "d = dict(b['document'])\n"
        "d['metadata'] = dict(d['metadata'])\n"
        "d['metadata']['ChargeWeightG'] = 150.0\n"
        "rb._stock_settle_edit(%r, 200.0, d)\n"
        "RESULT = {'ok': 1}\n" % bean)
    check('HUNT-457: an edit settle on the restored '
          'batch refunds nothing',
          rr['ok'] and _stock_g(bean) == 800.0,
          _stock_g(bean))
    _delete_batch(1213, settle=True)
    _drop_stock(bean)

    # HUNT-458: impossible series timestamps and NULs
    # refuse whole, plainly, with zero writes.
    bad_ts = ['2026-02-30T10:00:00.000+0000',
              '0000-01-01T10:00:00.000+0000',
              '2026-01-01T99:00:00.000+0000',
              '2026-13-01T10:00:00.000+0000',
              '2025-02-29T10:00:00.000+0000',
              '2026-01-01T10:60:00.000+0000',
              'not-a-timestamp']
    before = _counts()
    refused = {}
    for ts in bad_ts:
        rr = _restore(_bundle([
            _batch(1214, 'R65 Good Bean'),
            _batch(1215, 'R65 Bad Ts Bean',
                   series=[{'t': 0, 'ts': ts,
                            'bt': 200.0}])],
            stock=[{'beanName': 'R65 Side Bean',
                    'stockG': 100}]))
        refused[ts] = (not rr['ok']
                       and 'PSQLException' not in rr['err']
                       and 'not a real date' in rr['err'])
    check('HUNT-458: every impossible series timestamp '
          'refuses plainly, no raw Postgres error',
          all(refused.values()), refused)
    check('HUNT-458: the refused bundles wrote nothing '
          '(no partial first batch, no stock row)',
          _counts() == before, _counts())
    # A real leap day still restores.
    rr = _restore(_bundle([_batch(
        1215, 'R65 Leap Bean',
        series=[{'t': 0,
                 'ts': '2024-02-29T10:00:00.000+0000',
                 'bt': 200.0}])]))
    check('HUNT-458 control: a real leap-day series '
          'timestamp restores',
          rr['ok'] and rr['counts']['restored'] == 1, rr)
    _delete_batch(1215)

    nul_doc = {'batchNumber': 1216, 'beanName': 'R65 Nul',
               'totalSec': 720, 'dropTempF': 410.0,
               'notes': 'bad\u0000note',
               'metadata': {'ChargeWeightG': 200.0}}
    nul_cases = {
        'document string': _bundle([
            _batch(1214, 'R65 Good Bean'),
            _batch(1216, 'R65 Nul Bean', doc=nul_doc)]),
        'stock bean name': _bundle(
            [_batch(1214, 'R65 Good Bean')],
            stock=[{'beanName': 'R65\u0000Bean',
                    'stockG': 100}]),
        'blend name': _bundle(
            [], blends=[{'recipe': 'R65\u0000Blend',
                         'total': 200, 'name1': 'A',
                         'pct1': 100, 'name2': '',
                         'pct2': 0, 'name3': '',
                         'pct3': 0}]),
        'schedule note': _bundle(
            [], sched=[{'beanName': 'R65 Bean',
                        'targetG': 200,
                        'note': 'x\u0000y'}]),
        'batch bean name': _bundle([
            _batch(1214, 'R65\u0000Bean')]),
    }
    before = _counts()
    refused = {}
    for label, text in nul_cases.items():
        rr = _restore(text)
        refused[label] = (not rr['ok']
                          and 'PSQLException' not in rr['err'])
    check('HUNT-458: a NUL anywhere refuses plainly',
          all(refused.values()), refused)
    check('HUNT-458: the NUL bundles wrote nothing',
          _counts() == before, _counts())

    # HUNT-459: t past the INTEGER maximum refuses; the
    # maximum itself still restores.
    before = _counts()
    rr = _restore(_bundle([_batch(
        1217, 'R65 T Bean',
        series=[{'t': 0, 'bt': 200.0},
                {'t': 3000000000, 'bt': 300.0}])]))
    check('HUNT-459: series t past the INTEGER maximum '
          'refuses instead of silently dropping',
          not rr['ok'] and _counts() == before, rr)
    rr = _restore(_bundle([_batch(
        1217, 'R65 T Bean',
        series=[{'t': 2147483647, 'bt': 200.0}])]))
    stored = P.psql('SELECT t_offset_sec FROM batch_series '
                    'WHERE batch_number = 1217')
    check('HUNT-459 control: t at the INTEGER maximum '
          'restores',
          rr['ok'] and stored == '2147483647',
          (rr, stored))
    _delete_batch(1217)

    # HUNT-460: NFD twin dedupes batch and stock; the
    # stored display name keeps its spelling.
    nfc = unicodedata.normalize(
        'NFC', u'Caf\u00e9 R65 Bean')
    nfd = unicodedata.normalize('NFD', nfc)
    assert nfc != nfd
    rr1 = _restore(_bundle(
        [_batch(1218, nfc)],
        stock=[{'beanName': nfc, 'stockG': 500}]))
    rr2 = _restore(_bundle(
        [_batch(1218, nfd)],
        stock=[{'beanName': nfd, 'stockG': 500}]))
    rows = P.psql("SELECT COUNT(*) FROM batches WHERE "
                  "batch_number >= 1218")
    stock_rows = P.psql('SELECT COUNT(*) FROM bean_stock')
    check('HUNT-460: the NFD twin skips as the same '
          'roast and keeps the one stock row',
          rr1['ok'] and rr2['ok']
          and rr2['counts']['restored'] == 0
          and rr2['counts']['skipped'] == 1
          and rr2['counts']['stockKept'] == 1
          and rows == '1' and stock_rows == '1',
          (rr1, rr2, rows, stock_rows))
    stored_name = P.psql(
        'SELECT bean_name FROM batches '
        'WHERE batch_number = 1218')
    check('HUNT-460: the stored display name is '
          'unchanged (NFC as first stored)',
          stored_name == nfc, repr(stored_name))
    # The stock key itself, including the sharp-s fold.
    def _uesc(text):
        return "u'" + ''.join(
            '\\u%04x' % ord(c) for c in text) + "'"
    r = probe(
        "import roastery.batches as rb\n"
        "RESULT = {'nfd': rb._stock_key(%s), "
        "'nfc': rb._stock_key(%s), "
        "'sharp': rb._stock_key(u'Stra\\u00dfe Bean'), "
        "'ss': rb._stock_key('STRASSE Bean')}\n"
        % (_uesc(nfd), _uesc(nfc)))
    check('HUNT-460: _stock_key folds NFC/NFD together '
          'and keeps the sharp-s fold',
          r['nfd'] == r['nfc'] and r['sharp'] == r['ss'], r)
    _delete_batch(1218)
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'Caf%'")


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


def _open_log(browser, w, theme):
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    ctx = browser.new_context(
        viewport={'width': w, 'height': 900})
    pg = ctx.new_page()
    pg.goto(BASE + '/log', wait_until='domcontentloaded',
            timeout=60000)
    pg.wait_for_timeout(5000)
    _dismiss(pg)
    pg.wait_for_timeout(1500)
    return ctx, pg


def _fresh_label(pg):
    loc = pg.locator('text=/No backup taken yet|Last backup/')
    return loc.first if loc.count() else None


def _stage_freshness(count):
    if count is None:
        reset_freshness()
        return
    probe(
        "when = system.date.parse('2026-12-01 10:00:00', "
        "'yyyy-MM-dd HH:mm:ss')\n"
        "system.tag.writeBlocking("
        "['[default]Roastery/LastBackupAt', "
        "'[default]Roastery/LastBackupBatchCount'], "
        "[when, %d])\n"
        "RESULT = {'ok': 1}\n" % count)
    time.sleep(0.4)


def ui_checks(browser):
    cases = [
        # (staged count, width, theme, expected text)
        (None, 360, 'Dark', 'No backup taken yet'),
        (5, 320, 'Dark',
         'Last backup 2026-12-01, 2 batches since'),
        (5, 360, 'Light',
         'Last backup 2026-12-01, 2 batches since'),
        (6, 320, 'Light',
         'Last backup 2026-12-01, 1 batch since'),
        (7, 320, 'Dark',
         'Last backup 2026-12-01, no batches since'),
        (7, 360, 'Light',
         'Last backup 2026-12-01, no batches since'),
    ]
    for count, w, theme, want in cases:
        _stage_freshness(count)
        ctx, pg = _open_log(browser, w, theme)
        try:
            loc = _fresh_label(pg)
            text = loc.inner_text().strip() if loc else ''
            box = loc.bounding_box() if loc else None
            if loc:
                loc.scroll_into_view_if_needed()
                pg.wait_for_timeout(600)
                box = loc.bounding_box()
            shot = '%s/r65-fresh-%s-%d-%s.png' % (
                SHOTS, 'never' if count is None else count,
                w, theme.lower())
            pg.screenshot(path=shot, full_page=False)
            check('HUNT-461 UI: freshness reads %r at '
                  '%dpx %s' % (want, w, theme),
                  text == want, (text, shot))
            check('HUNT-461 UI: the freshness line fits '
                  'one line inside %dpx %s' % (w, theme),
                  box is not None and box['x'] >= 0
                  and box['x'] + box['width'] <= w + 1
                  and box['height'] <= 24, box)
        finally:
            ctx.close()
    # The download handler writes the freshness pair on
    # success, and the line follows live.
    reset_freshness()
    ctx, pg = _open_log(browser, 360, 'Dark')
    try:
        btn = pg.get_by_role('button', name='Backup Log',
                             exact=True).first
        with pg.expect_download(timeout=30000) as dl:
            btn.click(timeout=20000)
        download = dl.value
        name = download.suggested_filename
        t0 = time.time()
        at = None
        while time.time() - t0 < 20:
            at = tag('[default]Roastery/LastBackupAt')
            if at:
                break
            time.sleep(0.5)
        cnt = tag('[default]Roastery/LastBackupBatchCount')
        pg.wait_for_timeout(1500)
        loc = _fresh_label(pg)
        text = loc.inner_text().strip() if loc else ''
        if loc:
            loc.scroll_into_view_if_needed()
            pg.wait_for_timeout(600)
        pg.screenshot(path=SHOTS + '/r65-fresh-after-'
                      'download-360-dark.png')
        check('HUNT-461 UI: Backup Log downloads the '
              'bundle and stamps the freshness tags',
              name.startswith('roastery-backup-')
              and bool(at) and cnt == 7,
              (name, at, cnt))
        check('HUNT-461 UI: the line updates to no '
              'batches since after the download',
              text.startswith('Last backup ')
              and text.endswith(', no batches since'),
              text)
    finally:
        ctx.close()
        reset_freshness()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])


# ------------------------------------------------------------ main
def restore_baseline():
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
    check('final: 7 batches 1042 to 1048',
          P.psql('SELECT COUNT(*) FROM batches') == '7'
          and P.psql('SELECT MIN(batch_number) FROM batches')
          == '1042'
          and P.psql('SELECT MAX(batch_number) FROM '
                     'batches') == '1048')
    check('final: 101 series, 0 events',
          P.psql('SELECT COUNT(*) FROM batch_series')
          == '101'
          and P.psql('SELECT COUNT(*) FROM batch_events')
          == '0')
    check('final: side tables empty',
          P.psql('SELECT COUNT(*) FROM bean_stock') == '0'
          and P.psql('SELECT COUNT(*) FROM '
                     'blend_recipes') == '0'
          and P.psql('SELECT COUNT(*) FROM '
                     'roast_schedule') == '0')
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


def main():
    static_checks()
    probe_setup()
    try:
        for section in (settings_checks, defect_checks):
            try:
                section()
            except Exception:
                import traceback
                check('%s completed without an escape'
                      % section.__name__, False,
                      traceback.format_exc()[-600:])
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
    print('R65 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
