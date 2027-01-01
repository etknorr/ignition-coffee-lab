#!/usr/bin/env python3
"""Round 42 fresh hunt verification: the HUNT-274 to
HUNT-279 fixes and the round's Artisan feature.

Fixes:
- HUNT-274: the Docker init SQL now creates bean_stock
  with the same DDL the setup script uses, so the round
  41 stock feature works in Docker local mode.
- HUNT-275: stock_deduct matches the typed bean name
  stripped and case-insensitively (the exact stored row
  still takes the deduction, never a partial or fuzzy
  match), and the editor +/- path adjusts the stored
  row under its stored name.
- HUNT-276: reconcile_press_pending coerces a slotted
  entry's stamp fields before the insert try, so one
  unreadable stamp can no longer break the pass for
  every later slot or arm the database backoff.
- HUNT-277: artisan._pct_from_internal maps the whole
  closed band [-1, 1] to 0, matching Artisan 5.0.0's
  events_internal_to_external_value; sub-1-percent
  Artisan events no longer import as phantom 1 to 9
  Fan/Heat levels.
- HUNT-278: calculator_seed reads weights through
  core._finite and the metadata through _dict_or, so a
  stored 'inf' / '1e999' charge weight can no longer
  seed Infinity into the Calculator tags.
- HUNT-279: the stock table's Status column is wide
  enough for its header (64) and the Bean column gives
  the room (100); the header no longer clips mid letter
  without the sanctioned ellipsis.

Feature (Artisan survey, round 42): Roast Again, the
Artisan Plus template route (plus/roast.py getTemplate):
template a fresh workspace on the selected saved batch.
Green-side metadata, stamped custom event definitions
and the target plan copy; results never do; the source
stages as the ghost when it has a stored curve; the
action refuses while a roast is live.

Run with wsvenv python from ~/workspace/ignition-lab.
"""
import ast
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P
import verify_r5_detail_span as R5
from api27m import api

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
INITSQL = (REPO + '/roastery/services/db/init/'
           '02-roastery-app-tables.sql')
SETUPDB = REPO + '/roastery/scripts/setup_roastery_db.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r42-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
FIXTURES = [9961, 9962, 9963, 9965]


def check(name, cond, detail=''):
    PASSES[0] += 1 if cond else 0
    print(('PASS' if cond else 'FAIL'), '|', name,
          ('| ' + str(detail)[:220]) if (detail and not cond)
          else '', flush=True)
    if not cond:
        FAILS.append(name)


def src(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def _jy(body):
    lines = body.strip('\n').splitlines()
    base = min((len(ln) - len(ln.lstrip(' '))
                for ln in lines if ln.strip()), default=0)
    out = []
    for ln in lines:
        n = max(0, len(ln) - len(ln.lstrip(' ')) - base)
        out.append('\t' * (1 + n // 4) + ln.lstrip(' '))
    return '\n'.join(out) + '\n'


def run_snippet(name, body):
    path = '/tmp/r42_%s.jy' % name
    with open(path, 'w', encoding='utf-8') as f:
        f.write(_jy(body))
    out = subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'scratch_run.py'), path],
        capture_output=True, text=True, timeout=300)
    lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError('snippet %s produced no output: %s'
                           % (name, out.stderr[-400:]))
    return json.loads(lines[-1])


def static_checks():
    a = src(ARTISAN)
    b = src(BATCHES)
    c = src(CORE)
    bd = src(BUILDER)
    init = src(INITSQL)
    setup = src(SETUPDB)

    def norm(s):
        return ' '.join(s.split())

    check('HUNT-274: the Docker init SQL creates '
          'bean_stock', 'CREATE TABLE IF NOT EXISTS '
          'bean_stock' in init)
    for col in ('bean_name TEXT PRIMARY KEY',
                'stock_g DOUBLE PRECISION NOT NULL '
                'DEFAULT 0',
                'updated_at TIMESTAMPTZ NOT NULL '
                'DEFAULT now()'):
        check('HUNT-274: init DDL matches the setup '
              'script (%s)' % col.split()[0],
              norm(col) in norm(init)
              and norm(col) in norm(setup))
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-275: _stock_key normalizes the '
              'deduct match (%s)' % tag,
              'def _stock_key(' in text
              and 'want = _stock_key(bean_name)' in text)
        check('HUNT-275: the editor adjusts the stored '
              'row under its stored name (%s)' % tag,
              "'bean_name': row['bean']" in text)
        check('HUNT-275: the stale exact-name wording '
              'is gone (%s)' % tag,
              'exact bean name' not in text)
        check('HUNT-278: calculator_seed reads weights '
              'through core._finite (%s)' % tag,
              'HUNT-278' in text
              and 'not core._finite(raw)'
              in text)
        check('roast again: the action and its skip set '
              'are present (%s)' % tag,
              'def roast_again(' in text
              and 'ROAST_AGAIN_SKIP' in text
              and 'def _selected_batch_number(' in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-276: the reconcile coerces slot '
              'stamps before the insert (%s)' % tag,
              'an unreadable one skips' in norm(text)
              and "if not _finite(e.get('t')):" in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-277: the percent band is the closed '
              '[-1, 1] (%s)' % tag,
              'closed band [-1, 1] maps to 0'
              in norm(text)
              and 'if -1.0 <= v <= 1.0:' in text)
        check('HUNT-277: the old sub-0.5 identity leg '
              'is gone (%s)' % tag,
              'if v < 0.5:\n\t\t\treturn v' not in text
              and 'if v < 0.5:\n            return v'
              not in text)
    det = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/BatchDetail/view.json'))
    det_s = json.dumps(det)
    pan = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/BatchesPanel/view.json'))
    pan_s = json.dumps(pan)
    check('roast again: BatchDetail carries the button '
          'wired to the library',
          'RoastAgainButton' in det_s
          and 'roastery.batches.roast_again(self)' in det_s)
    check('roast again: BatchesPanel carries the button '
          'wired to the library',
          'RoastAgainButton' in pan_s
          and 'roastery.batches.roast_again(self)' in pan_s)
    cols = {}

    def find_cols(node):
        if isinstance(node, dict):
            if node.get('meta', {}).get('name') \
                    == 'StockTable':
                for col in node['props']['columns']:
                    cols[col['field']] = col['width']
            for v in node.values():
                find_cols(v)
        elif isinstance(node, list):
            for v in node:
                find_cols(v)

    find_cols(pan)
    check('HUNT-279: the stock Status column fits its '
          'header and Bean gives the room',
          cols.get('status') == 64
          and cols.get('bean') == 100, cols)
    check('HUNT-275: the stock help text matches the '
          'match rule', 'exact bean name' not in pan_s
          and 'same bean name' in pan_s)
    tree = ast.parse(bd)
    for fname, doc in (('batch_detail_view', det),
                       ('batches_panel_view', pan)):
        lit = None
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) \
                    and n.name == fname:
                for m in ast.walk(n):
                    if isinstance(m, ast.Call) \
                            and isinstance(m.func,
                                           ast.Attribute) \
                            and m.func.attr == 'loads':
                        lit = json.loads(m.args[0].value)
        if fname in ('batch_detail_view',
                     'batches_panel_view'):
            # HUNT-864/865/870 (round 104): the
            # builder post-processes the literal,
            # appending plot series and the Plotter
            # card and refitting segment bases;
            # strip those before comparison.
            import copy as _copy
            doc = _copy.deepcopy(doc)
            def _strip104(node):
                if isinstance(node, dict):
                    nm = node.get('meta', {}).get('name')
                    if nm in ('DetailChart',
                              'DetailChartPhone'):
                        node['props']['series'] = [
                            x for x in
                            node['props']['series']
                            if not str(x.get('value'))
                            .startswith('plot')
                            and x.get('value') not in (
                                'aucBase', 'aucArea')]
                        _pc = node.get('propConfig') or {}
                        for _k in list(_pc):
                            if '.visible' in _k:
                                del _pc[_k]
                        _ap = node['props'].get(
                            'appearance') or {}
                        _pal = _ap.get('colorPalette')
                        if _pal and len(_pal) == 15:
                            _ap['colorPalette'] = _pal[:4]
                        # HUNT-1011: builder appends
                        # the AUC stack group too.
                        # HUNT-1027 (round 115):
                        # builder drops the detail
                        # legend font to 10.
                        _lg = node['props'].get(
                            'legend') or {}
                        if _lg.get('fontSize') == 10:
                            _lg['fontSize'] = 12
                        if node['props'].get(
                                'stackGroups'):
                            node['props'][
                                'stackGroups'] = []
                    if nm == 'SegmentCard':
                        node['position']['basis'] = '696px'
                    if nm == 'SegmentSummary':
                        node['position']['basis'] = '32px'
                    if nm in ('SegFitCustomButton',
                              'SegStartCustomButton'):
                        # HUNT-921: builder relabels
                        # the +180s buttons Custom.
                        node['props']['text'] = '+180s'
                    if 'children' in node:
                        # HUNT-906: calc rows 9-12 and
                        # the volume head/note are
                        # builder-appended too.
                        node['children'] = [
                            c for c in node['children']
                            if c.get('meta', {}).get(
                                'name') not in (
                                    'PlotterCard',
                                    'CalcRow9', 'CalcRow10',
                                    'CalcRow11', 'CalcRow12',
                                    'VolumeCalcHead',
                                    'VolumeCalcNote',
                                    'SegmentOffsetRow',
                                    'SegmentOffsetNote')]
                    # HUNT-905: BtLabel and axis range
                    # bindings are builder-applied;
                    # strip them and restore the
                    # literal axis title text.
                    _pc2 = node.get('propConfig') or {}
                    for _k in list(_pc2):
                        if 'BtLabel' in str(_pc2[_k]) \
                                or 'BtAxis' in str(_pc2[_k]) \
                                or 'RorAxis' in str(_pc2[_k]):
                            del _pc2[_k]
                    # HUNT-905: default series and
                    # tile labels read BT now.
                    for _sr in (node.get('props') or {}
                                ).get('series') or []:
                        if _sr.get('label') == 'BT':
                            _sr['label'] = 'Bean Temp'
                        elif _sr.get('label') == \
                                'Background BT':
                            _sr['label'] = 'Background'
                    _prm = (node.get('props') or {}
                            ).get('params') or {}
                    if _prm.get('title') == 'BT':
                        _prm['title'] = 'Bean Temp'
                    if node.get('propConfig') == {}:
                        del node['propConfig']
                    _ya = (node.get('props') or {}).get(
                        'yAxis') or []
                    for _ax in _ya:
                        _t = (_ax.get('title') or {})
                        if str(_t.get('text', '')).startswith(
                                'BT ('):
                            _t['text'] = _t['text'].replace(
                                'BT (', 'Bean Temp (', 1)
                    for v in node.values():
                        _strip104(v)
                elif isinstance(node, list):
                    for v in node:
                        _strip104(v)
            _strip104(doc)
            _strip104(lit)
            for _k in list(doc.get('custom', {})):
                if _k.startswith('plot') or _k in (
                        'segAnalysisOffset',
                        'segFitOffset'):
                    del doc['custom'][_k]
        check('builder literal reproduces %s' % fname,
              lit == doc)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/views/Views/BatchDetail/view.json',
                'com.inductiveautomation.perspective'
                '/views/Views/BatchesPanel/view.json',
                'ignition/named-query/Roastery/Stock'
                '/SelectAll/query.sql',
                'ignition/named-query/Roastery/Stock'
                '/Set/query.sql',
                'ignition/named-query/Roastery/Stock'
                '/Adjust/query.sql',
                'ignition/named-query/Roastery/Stock'
                '/Delete/query.sql'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-1],
              src(os.path.join(PROJ, rel))
              == src(os.path.join(GW, rel)))


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native Ignition button components
    (ia.input.button), never labels or other display
    components with DOM event handlers faking a button.
    Scans every view in the project."""
    import glob
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    buttons = [0]
    handlers = [0]
    bad = []

    def walk(node, view):
        if isinstance(node, dict):
            t = node.get('type')
            if t:
                if t == 'ia.input.button':
                    buttons[0] += 1
                dom = (node.get('events') or {}).get('dom')
                if dom:
                    handlers[0] += len(dom)
                    if t != 'ia.input.button':
                        bad.append('%s:%s (%s: %s)' % (
                            view,
                            (node.get('meta') or {}
                             ).get('name', '?'), t,
                            ','.join(sorted(dom.keys()))))
            for v in node.values():
                walk(v, view)
        elif isinstance(node, list):
            for v in node:
                walk(v, view)

    for f in files:
        walk(json.loads(src(f)), os.path.basename(
            os.path.dirname(f)))
    check('button rule: no DOM handlers on non-button '
          'components (%d views, %d handlers)'
          % (len(files), handlers[0]), not bad, bad[:5])
    check('button rule: native buttons in use',
          buttons[0] >= 60, buttons[0])


def _clone_doc(number, bean_name=None):
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    doc = json.loads(raw)
    doc['batchNumber'] = number
    doc['artisan'] = {}
    if bean_name is not None:
        doc['beanName'] = bean_name
    return doc


def _insert_doc(number, doc, bean_name):
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data)"
           " SELECT %d, roast_start, roast_end, '%s',"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042"
           % (number, bean_name.replace("'", "''"), payload))


def _series(number, points):
    vals = ["(%d, %d, now(), %s)" % (number, t, repr(bt))
            for t, bt in points]
    P.psql("INSERT INTO batch_series (batch_number,"
           " t_offset_sec, sample_ts, bean_temp_f) VALUES "
           + ', '.join(vals))


def _template_doc(number):
    doc = _clone_doc(number, 'R42 Template Bean')
    meta = doc.setdefault('metadata', {})
    meta['BeanName'] = 'R42 Template Bean'
    meta['Origin'] = 'R42 Origin'
    meta['ChargeWeightG'] = 210
    meta['WeightOutG'] = 175
    meta['Notes'] = 'must not copy'
    meta['DefectHeavyFC'] = True
    events = doc.setdefault('events', {})
    events['custom'] = [{'name': 'R42 Custom',
                         'kind': 'Airflow'}]
    doc['target'] = {
        'points': [[0, 390], [240, 300], [480, 395],
                   [600, 410]],
        'chargeTempF': 390, 'dryEndSec': 240,
        'dryEndTempF': 300, 'fcSec': 480, 'fcTempF': 395,
        'dropSec': 600, 'dropTempF': 410}
    return doc


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('TRUNCATE bean_stock')


SNIPPET_STOCK = """
    from roastery import batches
    out = {}
    def attempt(label, fn):
        try:
            out[label] = 'ok: %s' % (unicode(fn())[:300],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    def flow():
        batches._run(batches.NQ_STOCK_SET,
                     {'bean_name': 'R42 Probe Bean',
                      'stock_g': 1000.0})
        batches.stock_deduct('r42 probe bean ', 200.0)
        after1 = batches.stock_rows()
        batches.stock_deduct('R42 Probe', 200.0)
        after2 = batches.stock_rows()
        batches.stock_deduct('R42 Probe Bean', 10000.0)
        after3 = batches.stock_rows()
        batches._run(batches.NQ_STOCK_DELETE,
                     {'bean_name': 'R42 Probe Bean'})
        return '%s|%s|%s' % (after1, after2, after3)
    def edges():
        res = []
        for grams in (199.0, 399.0, 400.0, 0.0):
            batches._run(batches.NQ_STOCK_SET,
                         {'bean_name': 'R42 Edge Bean',
                          'stock_g': grams})
            ds = batches.stock_dataset()
            for r in range(ds.rowCount):
                if ds.getValueAt(r, 'bean') \\
                        == 'R42 Edge Bean':
                    res.append('%s:%s' % (
                        grams,
                        ds.getValueAt(r, 'status')))
        batches._run(batches.NQ_STOCK_DELETE,
                     {'bean_name': 'R42 Edge Bean'})
        return ','.join(res)
    attempt('deduct', flow)
    attempt('edges', edges)
    RESULT = out
"""

SNIPPET_PCT = """
    from roastery import artisan
    vals = [0.0, 0.5, 0.7, -0.5, 1.0, -1.0, 1.1, -1.1,
            5.9, 6.0, -6.0, 105.9, 106.0, 'x', None]
    RESULT = [[unicode(v), artisan._pct_from_internal(v)]
              for v in vals]
"""

SNIPPET_PRESS = """
    import time
    from roastery import core
    w = system.tag.writeBlocking
    base = core.PRESS_SLOTS + '/Slot%02d'
    now_ms = __AT__
    e0 = system.util.jsonEncode(
        {'at': now_ms, 'b': 1042, 'c': 987001,
         'a': 'Fan Up', 't': 'abc', 'bt': 350.0,
         'ror': 10.0, 'f': 5, 'h': 5})
    e1 = system.util.jsonEncode(
        {'at': now_ms, 'b': 1042, 'c': 987002,
         'a': 'Fan Up', 't': 42.0, 'bt': 350.0,
         'ror': 10.0, 'f': 6, 'h': 5})
    e2 = system.util.jsonEncode(
        {'at': now_ms, 'b': 1042, 'c': 987003,
         'a': 'Heat Up', 't': 43.0, 'bt': [1],
         'ror': 11.0, 'f': 6, 'h': 6})
    w([base % 0, base % 1, base % 2], [e0, e1, e2])
    n1 = core.reconcile_press_pending(0)
    n2 = core.reconcile_press_pending(0)
    now_ms = system.date.toMillis(system.date.now())
    RESULT = {'first': n1, 'second': n2,
              'backoff': core._press_db_backoff_active(
                  now_ms)}
"""

SNIPPET_SEED = """
    from roastery import batches
    out = {}
    def attempt(label, fn):
        try:
            out[label] = 'ok: %s' % (unicode(fn())[:200],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    def seed(n):
        b = batches.get_batch(n)
        batches.calculator_seed(b['document'])
        return 'seeded'
    attempt('junk', lambda: seed(9961))
    attempt('ctrl', lambda: seed(9962))
    attempt('junkdoc', lambda: batches.calculator_seed(
        {'metadata': 'junk'}))
    attempt('nodoc', lambda: batches.calculator_seed(None))
    RESULT = out
"""

SNIPPET_AGAIN = """
    from roastery import core, batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    w = system.tag.writeBlocking
    w([batches.SELECTED_TAG], [9963])
    batches.roast_again(fake_self())
    keys = ['BatchNumber', 'BeanName', 'ChargeWeightG',
            'WeightOutG', 'Notes', 'DefectHeavyFC',
            'CustomEvent1Name', 'TargetPlanJson', 'State']
    got = core.read_members(keys)
    out = dict((k, unicode(got[k])) for k in keys)
    out['BackgroundLabel'] = unicode(system.tag
        .readBlocking(['[default]Roastery/'
                       'BackgroundLabel'])[0].value)
    w([core.path('State')], ['Roasting'])
    batches.roast_again(fake_self())
    out['guard_batch'] = unicode(
        core.read_members(['BatchNumber'])['BatchNumber'])
    out['guard_bean'] = unicode(
        core.read_members(['BeanName'])['BeanName'])
    w([core.path('State')], ['Idle'])
    RESULT = out
"""


def live_checks():
    r = run_snippet('stock', SNIPPET_STOCK)
    d = r.get('deduct') or ''
    check('HUNT-275: a case and whitespace variant of '
          'the bean name deducts the stored row, a '
          'partial name does not, and the floor holds',
          d.startswith('ok: ')
          and d.count("'grams': 800.0") >= 2
          and "'grams': 0.0" in d, d)
    check('stock edges: under two batches reads Low, '
          'two batches OK, 0 g Out', r.get('edges')
          == 'ok: 199.0:Low,399.0:Low,400.0:OK,0.0:Out',
          r.get('edges'))
    rows = run_snippet('pct', SNIPPET_PCT)
    want = {'0.0': 0.0, '0.5': 0.0, '0.7': 0.0,
            '-0.5': 0.0, '1.0': 0.0, '-1.0': 0.0,
            '5.9': 49.0, '-6.0': -50.0, '106.0': 1050.0,
            'x': 0.0, 'None': 0.0}
    got = dict((k, v) for k, v in rows)
    bad = ['%s=%s want %s' % (k, got.get(k), v)
           for k, v in want.items()
           if got.get(k) is None
           or abs(got[k] - v) > 1e-9]
    near = [('%s=%s' % (k, got.get(k)))
            for k in ('1.1', '-1.1', '6.0', '105.9')
            if got.get(k) is None or abs(
                got[k] - {'1.1': 1.0, '-1.1': -1.0,
                          '6.0': 50.0,
                          '105.9': 1049.0}[k]) > 0.15]
    check('HUNT-277: the deployed percent conversion '
          'matches Artisan across the band',
          not bad and not near, bad + near)
    try:
        body = SNIPPET_PRESS.replace(
            '__AT__', str(int(time.time() * 1000)))
        r = run_snippet('press', body)
        raw = P.psql("SELECT press_counter FROM "
                     "batch_events WHERE batch_number "
                     "= 1042 AND press_counter >= 987000 "
                     "ORDER BY 1")
        landed = [int(x) for x in (raw or '').split()
                  if x.strip().isdigit()]
        check('HUNT-276: the corrupt stamp slot does '
              'not break the pass; the valid and the '
              'junk-temp presses land, the corrupt one '
              'does not', landed == [987002, 987003],
              (landed, r))
        check('HUNT-276: the second pass inserts '
              'nothing and no backoff is armed',
              r.get('second') == 0
              and r.get('backoff') is False, r)
    finally:
        P.psql('DELETE FROM batch_events WHERE '
               'press_counter >= 987000')
        paths = ['[default]Roastery/PressSlots/Slot%02d'
                 % i for i in range(16)]
        api('POST', '/tags/write',
            body=json.dumps({'tagPaths': paths,
                             'values': [''] * 16}))
        time.sleep(1)
    # HUNT-278 fixtures.
    doc = _clone_doc(9961)
    doc.setdefault('metadata', {})['ChargeWeightG'] \
        = '1e999'
    _insert_doc(9961, doc, 'Ethiopia Guji')
    doc = _clone_doc(9962)
    doc.setdefault('metadata', {})['ChargeWeightG'] = 222
    _insert_doc(9962, doc, 'Ethiopia Guji')
    # Roast Again fixture.
    _insert_doc(9963, _template_doc(9963),
                'R42 Template Bean')
    _series(9963, [(0, 200.0), (60, 260.0), (120, 320.0)])
    try:
        P.write_tags([(CALC + '/ChargeG', 111.0)])
        r = run_snippet('seed', SNIPPET_SEED)
        check('HUNT-278: seeding from a junk charge '
              'weight is a clean no-op, the control '
              'seeds, junk documents never raise',
              r.get('junk', '').startswith('ok: ')
              and r.get('ctrl', '').startswith('ok: ')
              and r.get('junkdoc', '').startswith('ok: ')
              and r.get('nodoc', '').startswith('ok: '),
              r)
        check('HUNT-278: the control seed landed 222 '
              'in the Calculator ChargeG tag',
              P.tag(CALC + '/ChargeG') == 222.0,
              P.tag(CALC + '/ChargeG'))
        r = run_snippet('again', SNIPPET_AGAIN)
        plan = []
        try:
            plan = json.loads(r.get('TargetPlanJson')
                              or '[]')
        except Exception:
            plan = []
        check('roast again: the workspace templates on '
              'the source batch',
              r.get('BatchNumber') == '9964'
              and r.get('BeanName') == 'R42 Template Bean'
              and r.get('ChargeWeightG') == '210.0'
              and r.get('CustomEvent1Name')
              == 'R42 Custom'
              and r.get('BackgroundLabel')
              == 'Batch 9963 - R42 Template Bean'
              and r.get('State') == 'Idle', r)
        check('roast again: results never copy',
              r.get('WeightOutG') == '0.0'
              and r.get('Notes') == ''
              and r.get('DefectHeavyFC') == 'False', r)
        check('roast again: the target plan copies',
              plan == [[0.0, 390.0], [240.0, 300.0],
                       [480.0, 395.0], [600.0, 410.0]],
              plan)
        check('roast again: the live roast guard '
              'refuses and changes nothing',
              r.get('guard_batch') == '9964'
              and r.get('guard_bean')
              == 'R42 Template Bean', r)
    finally:
        unstage_fixtures()
        subprocess.run(
            [os.path.join(LAB, 'wsvenv/bin/python'),
             os.path.join(LAB, 'cleanup_workspace.py')],
            capture_output=True, text=True, timeout=300)
        P.write_tags([(SEL, 1042)])
        P.write_tags([(SEL, 1042),
                      (B + '/ChargeWeightG', 200.0),
                      (B + '/TargetChargeTempF', 200.0),
                      (B + '/TargetDryEndSec', 240),
                      (B + '/TargetDryEndTempF', 300.0),
                      (B + '/TargetFCSec', 510),
                      (B + '/TargetFCTempF', 385.0),
                      (B + '/TargetDropSec', 630),
                      (B + '/TargetDropTempF', 415.0),
                      (B + '/TargetPlanJson', ''),
                      (B + '/BeanName', 'Ethiopia Guji'),
                      (B + '/CustomEvent1Name', '')])
        run_snippet('bgclear',
                    "    from roastery import core\n"
                    "    core.clear_background()\n"
                    "    RESULT = 'cleared'\n")
        time.sleep(2)


STOCK_LEAF_AUDIT_JS = """
() => {
  const tbls = [...document.querySelectorAll(
    '[data-component="ia.display.table"]')];
  const t = tbls.find(e => (e.textContent || '')
    .includes('Empty Bean'));
  if (!t) return null;
  const bad = [];
  const leaves = [...t.querySelectorAll('*')]
    .filter(e => e.children.length === 0
          && (e.textContent || '').trim());
  for (const e of leaves) {
    const cs = getComputedStyle(e);
    if (e.scrollWidth > e.clientWidth + 1
        && cs.textOverflow !== 'ellipsis') {
      bad.push({text: (e.textContent || '').trim()
        .slice(0, 30), sw: e.scrollWidth,
        cw: e.clientWidth, to: cs.textOverflow});
    }
  }
  return {bad: bad, sw: t.scrollWidth,
          cw: t.clientWidth};
}
"""

SNIPPET_STOCK_SEED = """
    from roastery import batches
    batches._run(batches.NQ_STOCK_SET,
                 {'bean_name': 'Ethiopia Guji',
                  'stock_g': 1000.0})
    batches._run(batches.NQ_STOCK_SET,
                 {'bean_name': 'Empty Bean',
                  'stock_g': 0.0})
    RESULT = batches.stock_rows()
"""


def _click(pg, name):
    btn = pg.locator('button').filter(has_text=name).first
    btn.scroll_into_view_if_needed(timeout=20000)
    btn.click(timeout=20000)


def ui_checks():
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    run_snippet('stock_seed', SNIPPET_STOCK_SEED)
    _insert_doc(9965, _template_doc(9965),
                'R42 Template Bean')
    _series(9965, [(0, 200.0), (60, 260.0), (120, 320.0)])
    try:
        with sync_playwright() as pw:
            P.write_tags([(TM, 'Dark')])
            for width in (360, 320):
                browser = pw.chromium.launch()
                ctx = browser.new_context(
                    viewport={'width': width,
                              'height': 900})
                pg = R5.open_page(ctx, '/log')
                pg.wait_for_timeout(2500)
                pg.locator('text=Green Bean Stock').first \
                    .scroll_into_view_if_needed(
                        timeout=20000)
                pg.wait_for_timeout(800)
                audit = pg.evaluate(STOCK_LEAF_AUDIT_JS)
                check('HUNT-279: no stock table leaf '
                      'clips without the sanctioned '
                      'ellipsis at Dark %d' % width,
                      audit is not None
                      and audit['bad'] == []
                      and audit['sw'] <= audit['cw'] + 1,
                      audit)
                pg.screenshot(path=os.path.join(
                    SHOTS, 'r42-stock-dark-%d.png' % width))
                browser.close()
            # Roast Again through the real Log button.
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/log')
            pg.wait_for_timeout(2500)
            cell = pg.locator(
                '[data-component="ia.display.table"] >> '
                'text=9,965').first
            cell.scroll_into_view_if_needed(timeout=20000)
            cell.click(timeout=20000)
            P.wait_until(lambda: P.tag(SEL) == 9965, 20)
            _click(pg, 'Roast Again')
            P.wait_until(
                lambda: P.tag(B + '/BatchNumber') == 9966,
                30)
            P.wait_until(
                lambda: P.tag(B + '/BeanName')
                == 'R42 Template Bean', 20)
            check('roast again: the Log button templates '
                  'the workspace on batch 9965',
                  P.tag(B + '/BatchNumber') == 9966
                  and P.tag(B + '/BeanName')
                  == 'R42 Template Bean'
                  and P.tag('[default]Roastery/'
                            'BackgroundLabel')
                  == 'Batch 9965 - R42 Template Bean',
                  (P.tag(B + '/BatchNumber'),
                   P.tag(B + '/BeanName'),
                   P.tag('[default]Roastery/'
                         'BackgroundLabel')))
            pg.wait_for_timeout(1500)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r42-roast-again-dark-360.png'))
            browser.close()
            # The BatchDetail button exists and is native.
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/log/detail')
            pg.wait_for_timeout(2500)
            n = pg.locator('button').filter(
                has_text='Roast Again').count()
            check('roast again: BatchDetail carries the '
                  'native button', n >= 1, n)
            browser.close()
    finally:
        P.write_tags([(TM, 'System'), (SEL, 1042)])
        unstage_fixtures()
        subprocess.run(
            [os.path.join(LAB, 'wsvenv/bin/python'),
             os.path.join(LAB, 'cleanup_workspace.py')],
            capture_output=True, text=True, timeout=300)
        P.write_tags([(SEL, 1042)])
        P.write_tags([(SEL, 1042),
                      (B + '/ChargeWeightG', 200.0),
                      (B + '/TargetChargeTempF', 200.0),
                      (B + '/TargetDryEndSec', 240),
                      (B + '/TargetDryEndTempF', 300.0),
                      (B + '/TargetFCSec', 510),
                      (B + '/TargetFCTempF', 385.0),
                      (B + '/TargetDropSec', 630),
                      (B + '/TargetDropTempF', 415.0),
                      (B + '/TargetPlanJson', ''),
                      (B + '/BeanName', 'Ethiopia Guji'),
                      (B + '/CustomEvent1Name', '')])
        run_snippet('bgclear',
                    "    from roastery import core\n"
                    "    core.clear_background()\n"
                    "    RESULT = 'cleared'\n")
        time.sleep(2)


def final_state_checks():
    counts = {}
    for label, q in (
            ('batches', 'SELECT count(*) FROM batches'),
            ('series', 'SELECT count(*) FROM '
             'batch_series'),
            ('events', 'SELECT count(*) FROM '
             'batch_events'),
            ('stock', 'SELECT count(*) FROM bean_stock')):
        counts[label] = (P.psql(q) or '').strip()
    check('final state: 7 batches, 101 series, 0 '
          'events, stock empty',
          counts == {'batches': '7', 'series': '101',
                     'events': '0', 'stock': '0'}, counts)
    check('final state: workspace tags at defaults',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag(SEL) == 1042
          and P.tag(TM) == 'System'
          and P.tag(B + '/RoRDeltaSpanSec') == 20
          and P.tag(B + '/AucBegin') == 'TP'
          and P.tag(B + '/BeanName') == 'Ethiopia Guji'
          and P.tag(B + '/CustomEvent1Name') == ''
          and P.tag('[default]Roastery/BackgroundLabel')
          == '',
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(SEL), P.tag(TM), P.tag(B + '/BeanName'),
           P.tag('[default]Roastery/BackgroundLabel')))


def main():
    static_checks()
    button_rule_checks()
    live_checks()
    ui_checks()
    final_state_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
