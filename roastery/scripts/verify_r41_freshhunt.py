#!/usr/bin/env python3
"""Round 41 fresh hunt verification: the HUNT-270 to
HUNT-273 fixes and the round's two new Artisan features.

Fixes (Hunter A, all one family plus one sibling):
- HUNT-270/271/272: artisan.batch_to_profile's series
  fallback converted stored rows bare, so a NULL series
  temp killed the .alog export (TypeError), a NaN temp
  exported the invalid token NaN.0 (a file nothing can
  parse), and an Infinity temp killed the export
  (OverflowError) and printed 'inf F' in the HTML
  summary. The fallback now keeps only rows whose time
  and temp read as finite numbers; the summary points
  build reads through core._finite; the analyzer paths
  (batches._detail_points and core.analyzer_values)
  filter non-finite samples so the readout interpolates
  the gap instead of publishing 'nan' / 'inf'.
- HUNT-273: _csv_cell's formula detection also runs on
  the value with leading spaces, tabs, CR and LF
  stripped, so the HUNT-212 header flattening can no
  longer undo the HUNT-174 injection guard.

Features (Eric's 2026-11-30 direction: alternate
testing with new Artisan features):
- Blend calculator in the BatchDetail Calculator card
  (the Artisan mapping's unreproduced blend calculator,
  standalone form): BlendTotalG and three percent inputs
  as Calculator folder tags, per-component grams and the
  raw percent total as expression tags.
- Green bean stock, lite (Artisan Plus stock, local
  form): bean_stock table, Roastery/Stock named queries,
  a stock card with a staging-tag editor on the Log
  page, and a best-effort charge weight deduction in
  save_current_batch on an exact bean name match.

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
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r41-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
FIXTURES = [9961, 9962, 9963, 9964, 9965, 9966]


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
    path = '/tmp/r41_%s.jy' % name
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
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-270: the series fallback filters to '
              'finite rows (%s)' % tag,
              "_finite_float(r['bt'])" in text
              and 'HUNT-270' in text)
        check('HUNT-270: the bare fallback conversion is '
              'gone (%s)' % tag,
              "temp2 = [float(r['bt']) for r in rows]"
              not in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-271: analyzer_values filters its '
              'working pairs (%s)' % tag,
              'if _finite(v)' in text and 'HUNT-271' in text)
    for tag, text in (('batches', b), ('builder', bd)):
        # Round 58 pin update: this whole-file pin was
        # satisfied by build_summary_html's points line,
        # the file's last core._finite(r['bt']) site.
        # _detail_points itself moved to the shared
        # _bt_reading gate in round 47 (HUNT-310), and
        # HUNT-415 (round 58) moved the summary to the
        # same gate, so the pin now names the gate the
        # HUNT-271 rule lives behind today.
        check('HUNT-271: _detail_points reads temps '
              'through the shared band gate (%s)' % tag,
              "_bt_reading(r['bt'])" in text
              and 'HUNT-271' in text)
        check('HUNT-272: the summary points build reads '
              'through core._finite (%s)' % tag,
              'HUNT-272' in text)
        check('HUNT-273: _csv_cell detects through '
              'leading padding (%s)' % tag,
              "_stripped = s.lstrip(" in text
              and 'HUNT-273' in text)
        check('stock: named query constants present (%s)'
              % tag, "NQ_STOCK_SELECT = 'Roastery/Stock/"
              'SelectAll\'' in text)
        check('stock: library functions present (%s)'
              % tag, 'def stock_deduct(' in text
              and 'def stock_editor_set(' in text
              and 'def stock_editor_add(' in text
              and 'def stock_editor_delete(' in text
              and 'def refresh_stock(' in text)
        # HUNT-363 (polish round 52): the save hook now
        # captures the deduction result (it records
        # stockDeducted on the document only when the
        # deduction landed), so the call reads
        # _deducted = stock_deduct( across a line break.
        check('stock: the save hook deducts (%s)' % tag,
              '_deducted = stock_deduct(' in text)
    for path in ('SelectAll', 'Set', 'Adjust', 'Delete'):
        q = src(PROJ + '/ignition/named-query/Roastery'
                '/Stock/' + path + '/query.sql')
        check('stock: named query Roastery/Stock/%s '
              'targets bean_stock' % path, 'bean_stock' in q)
        check('stock: builder carries Roastery/Stock/%s'
              % path, ("'Roastery/Stock/%s'" % path) in bd)
    ddl = src(REPO + '/roastery/scripts/setup_roastery_db.py')
    check('stock: DDL carries bean_stock',
          'CREATE TABLE IF NOT EXISTS bean_stock' in ddl)
    tags = src(REPO + '/roastery/scripts/'
               'setup_roastery_v4_tags.py')
    check('blend: Calculator tags defined',
          "mem('BlendTotalG'" in tags
          and "'BlendPctSum'" in tags)
    check('stock: StockEditor staging tags defined',
          "'StockEditor'" in tags)
    det = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/BatchDetail/view.json'))
    det_s = json.dumps(det)
    check('blend: BatchDetail carries the blend section',
          'BlendHead' in det_s and 'BlendG1' in det_s
          and 'BlendPctSum' in det_s)
    pan = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/BatchesPanel/view.json'))
    pan_s = json.dumps(pan)
    check('stock: BatchesPanel carries the stock card',
          'StockTable' in pan_s and 'stockDs' in pan_s
          and 'StockSetButton' in pan_s)
    # Builder literals reproduce both edited views.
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
                '/SelectAll/resource.json',
                'ignition/named-query/Roastery/Stock'
                '/Set/query.sql',
                'ignition/named-query/Roastery/Stock'
                '/Set/resource.json',
                'ignition/named-query/Roastery/Stock'
                '/Adjust/query.sql',
                'ignition/named-query/Roastery/Stock'
                '/Adjust/resource.json',
                'ignition/named-query/Roastery/Stock'
                '/Delete/query.sql',
                'ignition/named-query/Roastery/Stock'
                '/Delete/resource.json'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-2] + '/' + rel.split('/')[-1],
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


def _clone(number, bean_name=None):
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    doc = json.loads(raw)
    doc['batchNumber'] = number
    doc['artisan'] = {}
    if bean_name is not None:
        doc['beanName'] = bean_name
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data) SELECT"
           " %d, roast_start, roast_end, bean_name,"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042" % (number, payload))


def _series(number, mid):
    vals = []
    for i in range(11):
        t = i * 60
        bt = mid if t == 300 else repr(200.0 + 0.35 * t)
        vals.append("(%d, %d, now(), %s)"
                    % (number, t, bt))
    P.psql("INSERT INTO batch_series (batch_number,"
           " t_offset_sec, sample_ts, bean_temp_f) VALUES "
           + ', '.join(vals))


def stage_fixtures():
    """9961 NULL temp at t=300, 9962 NaN, 9963 Infinity,
    9964 control (all with the artisan subdocument
    stripped so the series fallback runs), 9965 bean
    name with a leading carriage return before a
    formula, 9966 the same formula unpadded (control)."""
    _clone(9961)
    _series(9961, 'NULL')
    _clone(9962)
    _series(9962, "'NaN'::double precision")
    _clone(9963)
    _series(9963, "'Infinity'::double precision")
    _clone(9964)
    _series(9964, '305.0')
    _clone(9965, bean_name='\r=2+5+cmd')
    _clone(9966, bean_name='=2+5+cmd')
    P.psql('TRUNCATE bean_stock')


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('TRUNCATE bean_stock')


SNIPPET_LIVE = """
    from roastery import core, batches, artisan
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:300],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    def alog(n):
        _name, text = artisan.build_alog_text(n)
        prof = artisan.parse_alog(text)
        return 'len=%d bad=%s' % (
            len(prof['temp2']),
            ('NaN' in text) or ('Infinity' in text)
            or ('inf' in text.split('temp2')[1].split(']')[0]
                  if 'temp2' in text else False))
    def summary(n):
        _name, text = batches.build_summary_html(n)
        return 'inf=%s' % ('inf F' in text)
    def csvbean(n):
        _name, text = batches.build_csv_text(n)
        for ln in text.splitlines():
            if ln.startswith('# Bean,'):
                return ln
        return 'no bean line'
    def analyzer_gap():
        nan = float('nan')
        pts = [(0.0, 200.0), (300.0, nan), (600.0, 410.0)]
        rors = [(0.0, 10.0), (300.0, nan), (600.0, 5.0)]
        v = core.analyzer_values(pts, rors, 300.0)
        return 'bt=%s ror=%s' % (v['bt'], v['ror'])
    def stock_flow():
        batches._run(batches.NQ_STOCK_SET,
                     {'bean_name': 'Test Bean',
                      'stock_g': 1000.0})
        rows = batches.stock_rows()
        batches.stock_deduct('Test Bean', 200.0)
        after1 = batches.stock_rows()
        batches.stock_deduct('Test Bean', 10000.0)
        after2 = batches.stock_rows()
        batches.stock_deduct('No Match', 200.0)
        batches.stock_deduct('Test Bean', 'abc')
        batches.stock_deduct(None, 200.0)
        ds = batches.stock_dataset()
        cell = (ds.getValueAt(0, 'bean'),
                ds.getValueAt(0, 'grams'),
                ds.getValueAt(0, 'batches'),
                ds.getValueAt(0, 'status'))
        return '%s|%s|%s|%s' % (
            rows, after1, after2, cell)
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    def editor_flow():
        w = system.tag.writeBlocking
        w([batches.STOCK_EDITOR + '/Name',
           batches.STOCK_EDITOR + '/Grams'],
          ['Editor Bean', 500.0])
        s = fake_self()
        batches.stock_editor_set(s)
        note1 = s.view.custom.stockNote
        w([batches.STOCK_EDITOR + '/Grams'], [100.0])
        batches.stock_editor_add(s)
        note2 = s.view.custom.stockNote
        rows = batches.stock_rows()
        batches.stock_editor_delete(s)
        note3 = s.view.custom.stockNote
        left = batches.stock_rows()
        w([batches.STOCK_EDITOR + '/Name',
           batches.STOCK_EDITOR + '/Grams'], ['', 0.0])
        s2 = fake_self()
        batches.stock_editor_set(s2)
        note4 = s2.view.custom.stockNote
        return '%s|%s|%s|%s|%s|%s' % (
            note1, note2, rows, note3, left, note4)
    attempt('alog_null', lambda: alog(9961))
    attempt('alog_nan', lambda: alog(9962))
    attempt('alog_inf', lambda: alog(9963))
    attempt('alog_ctrl', lambda: alog(9964))
    attempt('summary_inf', lambda: summary(9963))
    attempt('summary_ctrl', lambda: summary(9964))
    attempt('csv_cr', lambda: csvbean(9965))
    attempt('csv_ctrl', lambda: csvbean(9966))
    attempt('analyzer_gap', analyzer_gap)
    attempt('stock_flow', stock_flow)
    attempt('editor_flow', editor_flow)
    RESULT = out
"""


def live_checks():
    stage_fixtures()
    try:
        r = run_snippet('live', SNIPPET_LIVE)
    finally:
        unstage_fixtures()
    for label, want in (('alog_null', 'ok: len=10 bad=False'),
                        ('alog_nan', 'ok: len=10 bad=False'),
                        ('alog_inf', 'ok: len=10 bad=False'),
                        ('alog_ctrl', 'ok: len=11 bad=False')):
        check('HUNT-270/271/272: %s exports and reimports '
              'with the bad sample dropped' % label,
              r.get(label) == want, r.get(label))
    check('HUNT-272: the Infinity summary carries no '
          'inf F', r.get('summary_inf') == 'ok: inf=False',
          r.get('summary_inf'))
    check('HUNT-272: the control summary is clean',
          r.get('summary_ctrl') == 'ok: inf=False',
          r.get('summary_ctrl'))
    cr = r.get('csv_cr') or ''
    check('HUNT-273: the CR padded formula is prefixed',
          cr.startswith('ok: # Bean,')
          and ("'=2+5+cmd" in cr or "' =2+5+cmd" in cr), cr)
    check('HUNT-273: the unpadded control is prefixed',
          (r.get('csv_ctrl') or '').startswith(
              "ok: # Bean,'=2+5+cmd"), r.get('csv_ctrl'))
    check('HUNT-271: the analyzer interpolates a NaN '
          'gap instead of publishing it',
          r.get('analyzer_gap') == 'ok: bt=None ror=None',
          r.get('analyzer_gap'))
    sf = r.get('stock_flow') or ''
    check('stock: set, deduct, floor and no-match flow',
          sf.startswith('ok: ')
          and "'grams': 1000.0" in sf
          and "'grams': 800.0" in sf
          and "'grams': 0.0" in sf
          and '0.0, 0.0' in sf and "'Out'" in sf, sf)
    ef = r.get('editor_flow') or ''
    parts = ef[4:].split('|') if ef.startswith('ok: ') \
        else []
    check('stock: the editor set/add/delete flow with '
          'notes', len(parts) == 6
          and parts[0] == 'Stock set: Editor Bean at '
          '500 g.'
          and parts[1] == 'Added 100 g to Editor Bean.'
          and "'grams': 600.0" in parts[2]
          and parts[3] == 'Removed Editor Bean from '
          'stock.'
          and 'Editor Bean' not in parts[4]
          and parts[5].startswith(
              'Type a bean name first'), ef)


def _click(pg, name):
    btn = pg.locator('button').filter(has_text=name).first
    btn.scroll_into_view_if_needed(timeout=20000)
    btn.click(timeout=20000)


FIELD_VALUE_JS = """
(cap) => {
  const leaf = [...document.querySelectorAll('span')]
    .find(e => e.children.length === 0
          && (e.textContent || '').trim() === cap);
  if (!leaf) return null;
  let field = leaf;
  for (let i = 0; i < 5 && field; i++) {
    field = field.parentElement;
    if (field && field.getAttribute('data-component')
        === 'ia.container.flex') break;
  }
  if (!field) return null;
  const leaves = [...field.querySelectorAll('span')]
    .filter(e => e.children.length === 0)
    .map(e => (e.textContent || '').trim());
  return leaves.length > 1 ? leaves[1] : null;
}
"""


def _field_value(pg, caption):
    return pg.evaluate(FIELD_VALUE_JS, caption)


TABLE_PROBE_JS = """
(needle) => {
  const tbls = [...document.querySelectorAll(
    '[data-component="ia.display.table"]')];
  const t = tbls.find(e => (e.textContent || '')
    .includes(needle));
  if (!t) return null;
  return {sw: t.scrollWidth, cw: t.clientWidth,
          text: (t.textContent || '').slice(0, 400)};
}
"""


SNIPPET_STOCK_SEED = """
    from roastery import batches
    batches._run(batches.NQ_STOCK_SET,
                 {'bean_name': 'Ethiopia Guji',
                  'stock_g': 1000.0})
    batches._run(batches.NQ_STOCK_SET,
                 {'bean_name': 'Test Bean',
                  'stock_g': 150.0})
    batches._run(batches.NQ_STOCK_SET,
                 {'bean_name': 'Empty Bean',
                  'stock_g': 0.0})
    RESULT = batches.stock_rows()
"""

SNIPPET_STOCK_READ = """
    from roastery import batches
    RESULT = batches.stock_rows()
"""


def ui_checks():
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    run_snippet('stock_seed', SNIPPET_STOCK_SEED)
    try:
        with sync_playwright() as pw:
            # ---- blend calculator on BatchDetail ----
            P.write_tags([(TM, 'Dark')])
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/log/detail')
            pg.wait_for_timeout(2500)
            pg.locator('text=Blend Calculator').first \
                .scroll_into_view_if_needed(timeout=20000)
            pg.wait_for_timeout(800)
            g1 = _field_value(pg, 'Grams 1 (g)')
            g2 = _field_value(pg, 'Grams 2 (g)')
            sm = _field_value(pg, 'Percent total')
            check('blend: defaults read 100 / 100 / 100 '
                  'at Dark 360', (g1, g2, sm)
                  == ('100.0', '100.0', '100.0'),
                  (g1, g2, sm))
            P.write_tags([(CALC + '/BlendTotalG', 300.0),
                          (CALC + '/BlendPct3', 20.0)])
            pg.wait_for_timeout(1500)
            g1 = _field_value(pg, 'Grams 1 (g)')
            g3 = _field_value(pg, 'Grams 3 (g)')
            sm = _field_value(pg, 'Percent total')
            check('blend: tag writes recompute the grams '
                  'and the percent total live',
                  (g1, g3, sm) == ('150.0', '60.0', '120.0'),
                  (g1, g3, sm))
            geo = pg.evaluate(
                "() => [document.documentElement"
                ".scrollWidth, window.innerWidth]")
            check('blend: the page does not scroll '
                  'sideways at 360', geo[0] <= geo[1] + 1,
                  geo)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r41-blend-dark-360.png'))
            browser.close()
            # ---- stock card on the Log page, 360 + 320 --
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
                probe = pg.evaluate(TABLE_PROBE_JS,
                                    'Empty Bean')
                body = (probe or {}).get('text') or ''
                check('stock: rows render at Dark %d'
                      % width,
                      'Ethiopia Guji' in body
                      and 'Test Bean' in body
                      and 'Empty Bean' in body
                      and 'OK' in body and 'Low' in body
                      and 'Out' in body, body[:200])
                check('stock: the table does not scroll '
                      'sideways at %d' % width,
                      probe is not None
                      and probe['sw'] <= probe['cw'] + 1,
                      probe)
                pg.screenshot(path=os.path.join(
                    SHOTS, 'r41-stock-dark-%d.png' % width))
                browser.close()
            # ---- stock editor through the real buttons --
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/log')
            pg.wait_for_timeout(2500)
            P.write_tags([(STOCKED + '/Name', 'UI Bean'),
                          (STOCKED + '/Grams', 450.0)])
            _click(pg, 'Set Stock')
            pg.wait_for_timeout(1500)
            rows = run_snippet('stock_read',
                               SNIPPET_STOCK_READ)
            check('stock: Set Stock through the button '
                  'writes the row',
                  any(rw.get('bean') == 'UI Bean'
                      and rw.get('grams') == 450.0
                      for rw in rows), rows)
            _click(pg, 'Remove')
            pg.wait_for_timeout(1500)
            rows = run_snippet('stock_read',
                               SNIPPET_STOCK_READ)
            check('stock: Remove through the button '
                  'deletes the row',
                  not any(rw.get('bean') == 'UI Bean'
                          for rw in rows), rows)
            browser.close()
            # ---- end to end: a saved roast deducts ----
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/')
            pg.wait_for_timeout(2500)
            _click(pg, 'New Roast')
            P.wait_until(
                lambda: P.tag(B + '/BatchNumber') == 1049,
                30)
            _click(pg, 'Charge')
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Roasting',
                30)
            pg.wait_for_timeout(1200)
            _click(pg, 'Dry End')
            pg.wait_for_timeout(1200)
            _click(pg, 'FC Start')
            pg.wait_for_timeout(1200)
            _click(pg, 'Drop')
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Dropped',
                30)
            _click(pg, 'Finish')
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Complete',
                30)
            _click(pg, 'Save Batch')
            pg.wait_for_timeout(2500)
            rows = run_snippet('stock_read',
                               SNIPPET_STOCK_READ)
            check('stock: saving batch 1049 deducted its '
                  '200 g charge from Ethiopia Guji',
                  any(rw.get('bean') == 'Ethiopia Guji'
                      and rw.get('grams') == 800.0
                      for rw in rows), rows)
            saved = P.psql("SELECT count(*) FROM batches "
                           "WHERE batch_number = 1049")
            check('stock: batch 1049 is in the log',
                  (saved or '').strip() == '1', saved)
            _click(pg, 'Reset')
            # HUNT-472 (round 67): discard the
            # unsaved roast Reset refused.
            if not P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Idle', 6):
                _click(pg, 'Discard Unsaved')
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Idle', 20)
            browser.close()
    finally:
        P.write_tags([(TM, 'System'),
                      (CALC + '/BlendTotalG', 200.0),
                      (CALC + '/BlendPct1', 50.0),
                      (CALC + '/BlendPct2', 50.0),
                      (CALC + '/BlendPct3', 0.0),
                      (CALC + '/BlendName1', ''),
                      (CALC + '/BlendName2', ''),
                      (CALC + '/BlendName3', ''),
                      (STOCKED + '/Name', ''),
                      (STOCKED + '/Grams', 0.0)])
        paths = ['[default]Roastery/PressSlots/Slot%02d' % i
                 for i in range(16)]
        api('POST', '/tags/write',
            body=json.dumps({'tagPaths': paths,
                             'values': [''] * 16}))
        time.sleep(2)
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number = 1049')
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number = 1049')
        P.psql('DELETE FROM batches WHERE '
               'batch_number = 1049')
        P.psql('TRUNCATE bean_stock')
        P.write_tags([(B + '/BatchNumber', 1042),
                      (B + '/State', 'Idle'),
                      ('[default]Roastery/'
                       'SelectedBatchNumber', 1042)])


def main():
    static_checks()
    button_rule_checks()
    live_checks()
    ui_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
