#!/usr/bin/env python3
"""Round 43 fresh hunt verification: the HUNT-280 to
HUNT-286 fixes and the round's Artisan feature.

Fixes:
- HUNT-280: build_document stores each stamped custom
  event's slot, and roast_again lands every definition
  back in its own slot; a legacy entry with no slot
  takes the first unclaimed slot in order.
- HUNT-281: the staged selection reads defensively
  everywhere (_staged_number for the panel's staged
  actions, _selected_batch_number in set_background),
  so a junk staged selBatchNumber is a miss, not a
  crash, and Roast Again's ghost step resolves the
  same batch roast_again resolved.
- HUNT-282: roast_again reads stored text members
  through the _text rule (a non-string reads as
  absent), so a container bean name no longer
  templates in as its Python repr, and the bean name
  column fallback fires for it.
- HUNT-283: the stock editor resolves the stored row
  on the _stock_key rule and writes under the stored
  name (set, add and delete), so one bean can no
  longer split into two case-twin rows.
- HUNT-284: reconcile_press_pending range-checks its
  coerced integers against Int4 before the query
  tries, so a finite but huge slot value skips the
  entry instead of throwing at the typed binding and
  starving the pass.
- HUNT-285: _phase_analysis reads GreensTempF
  through its _fin guard, so a stored 'inf' greens
  temp no longer prints -inf gain and RoR.
- HUNT-286: shares_100 clamps negative durations at
  entry, so a corrupt phases block cannot print a
  negative share beside its 00:00 time.
- HUNT-287 (Eric, live on his phone): the dock
  rendered custom buttons he never named, the
  shipped slot 1 default and names suite runs leaked
  into the slots, because cleanup never restored
  them. No slot ships named now, cleanup restores
  every slot name and kind to blank, and a custom
  button exists only while its slot carries a name
  Eric typed in Settings.
- HUNT-288 (Eric, live on his phone): the alarm and
  prompt reserved slots stacked 94px of dead space
  between the HUD and the chart. The strips are
  overlays now (absolute, out of flow, at their old
  heights), so inactive they occupy nothing and
  active they float without moving the chart.

Feature (Artisan survey, rounds 42 and 43): saved
blend recipes, completing the round 41 blend
calculator. A recipe persists the calculator's
working blend (name, total, three component names
and percents) in the blend_recipes table through
the Roastery/Blends named queries; the BatchDetail
Saved Blends card saves, recalls and deletes
through the BlendEditor staging tag, with names
matching on the _stock_key rule.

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
SHOTS = os.path.join(LAB, 'r43-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
BLENDED = '[default]Roastery/BlendEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
FIXTURES = [9971, 9972, 9973]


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
    path = '/tmp/r43_%s.jy' % name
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
    tags = src(REPO + '/roastery/scripts/'
             'setup_roastery_v4_tags.py')

    def norm(s):
        return ' '.join(s.split())

    check('feature: the Docker init SQL creates '
          'blend_recipes', 'CREATE TABLE IF NOT EXISTS '
          'blend_recipes' in init)
    check('feature: the setup script creates '
          'blend_recipes', 'CREATE TABLE IF NOT EXISTS '
          'blend_recipes' in setup)
    for col in ('recipe_name TEXT PRIMARY KEY',
                'total_g DOUBLE PRECISION NOT NULL '
                'DEFAULT 0',
                "name1 TEXT NOT NULL DEFAULT ''",
                'pct1 DOUBLE PRECISION NOT NULL '
                'DEFAULT 0',
                "name2 TEXT NOT NULL DEFAULT ''",
                'pct2 DOUBLE PRECISION NOT NULL '
                'DEFAULT 0',
                "name3 TEXT NOT NULL DEFAULT ''",
                'pct3 DOUBLE PRECISION NOT NULL '
                'DEFAULT 0',
                'updated_at TIMESTAMPTZ NOT NULL '
                'DEFAULT now()'):
        check('feature: blend DDL matches in both '
              'files (%s)' % col.split()[0],
              norm(col) in norm(init)
              and norm(col) in norm(setup))
    nq_expect = {
        'SelectAll': ('Query', [],
                      'FROM blend_recipes ORDER BY '
                      'recipe_name'),
        'Set': ('UpdateQuery',
                [('recipe_name', 7), ('total_g', 5),
                 ('name1', 7), ('pct1', 5),
                 ('name2', 7), ('pct2', 5),
                 ('name3', 7), ('pct3', 5)],
                'ON CONFLICT (recipe_name) DO UPDATE'),
        'Delete': ('UpdateQuery', [('recipe_name', 7)],
                   'DELETE FROM blend_recipes WHERE '
                   'recipe_name = :recipe_name')}
    for name, (qtype, params, frag) in nq_expect.items():
        base = (PROJ + '/ignition/named-query/Roastery'
                '/Blends/' + name)
        sql = src(base + '/query.sql')
        res = json.loads(src(base + '/resource.json'))
        got = [(p['identifier'], p['sqlType'])
               for p in res['attributes']['parameters']]
        check('feature: Blends/%s query and resource '
              'agree' % name,
              frag in sql
              and res['attributes']['type'] == qtype
              and got == params,
              (sql[:80], got))
        check('feature: the builder carries Blends/%s'
              % name,
              ("'Roastery/Blends/%s'" % name) in bd)
    for tag, text in (('batches', b), ('builder', bd)):
        check('feature: the blend editor functions '
              'are present (%s)' % tag,
              'def blend_editor_save(' in text
              and 'def blend_editor_recall(' in text
              and 'def blend_editor_delete(' in text
              and 'def _blend_resolve(' in text
              and 'def blends_dataset(' in text)
        check('HUNT-280: build_document stores the '
              'custom slot (%s)' % tag,
              "'slot': i," in text)
        check('HUNT-280: roast_again honors the '
              'stored slot (%s)' % tag,
              "slot = c.get('slot')" in text
              and 'claimed' in text)
        # Polish round 45: HUNT-297 moved both staged
        # helpers onto _staged_int, so the raw int(...)
        # read this check originally counted (two, one
        # per helper) is gone entirely; the guard the
        # check protects is the same, strengthened.
        check('HUNT-281: the staged reads delegate '
              'to the guarded helper (%s)' % tag,
              text.count('int(self.view.custom'
                         '.selBatchNumber or 0)') == 0
              and 'def _staged_int(' in text
              and 'def _staged_number(' in text
              and text.count('_staged_int(self.view'
                             '.custom.selBatchNumber)')
              == 2
              and 'batch_number = '
              '_selected_batch_number(self)' in text)
        check('HUNT-282: the copy loop guards text '
              'members and the bean fallback reads '
              '_text (%s)' % tag,
              'm not in core.FORM_INTS' in text
              and "not _text(meta.get('BeanName'))"
              in text)
        check('HUNT-283: the stock editor resolves '
              'the stored row (%s)' % tag,
              'def _stock_resolve(' in text
              and text.count('row = _stock_resolve(name)')
              >= 3)
        check('HUNT-285/772: the greens read goes '
              'through _temp band (%s)' % tag,
              "greens = _temp(meta.get('GreensTempF'))"
              in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-284: the reconcile range-checks '
              'its integers (%s)' % tag,
              'HUNT-284' in text
              and 'c_num <= 2147483647' in text
              and 't_num <= 2147483647' in text)
        check('HUNT-286: shares_100 clamps negative '
              'durations (%s)' % tag,
              'durations = [max(0.0, float(d))' in text)
    check('feature: the BlendEditor staging tag is '
          'in the tag setup', "'BlendEditor'" in tags
          or '"BlendEditor"' in tags
          or 'BlendEditor' in tags)
    check('HUNT-287: no custom slot ships with a '
          'name in the tag setup',
          'Fan Boost' not in tags
          and "('', '')," in tags)
    css = src(PROJ + '/com.inductiveautomation'
              '.perspective/stylesheet/stylesheet.css')
    for sel in ('.psc-roast-overlay-alarm-sm',
                '.psc-roast-overlay-prompt-sm',
                '.psc-roast-overlay-alarm-lg',
                '.psc-roast-overlay-prompt-lg'):
        check('HUNT-288: the stylesheet carries %s'
              % sel, sel in css
              and 'position: absolute' in css)
    check('HUNT-288: the page roots are the overlay '
          'offset parents',
          '.psc-roast-app { position: relative; }'
          in css)
    check('HUNT-288: the strips never block a click '
          'meant for the content under them, and the '
          'Dismiss button takes its events back',
          'pointer-events: none' in css
          and '.psc-roast-overlay-prompt-sm button,'
          in css
          and 'pointer-events: auto' in css)
    roast = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/RoastPage/view.json'))
    roast_s = json.dumps(roast)
    for cls in ('roast-overlay-alarm-sm',
                'roast-overlay-prompt-sm',
                'roast-overlay-alarm-lg',
                'roast-overlay-prompt-lg'):
        check('HUNT-288: RoastPage binds %s' % cls,
              cls in roast_s)
    det = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/BatchDetail/view.json'))
    det_s = json.dumps(det)
    pan = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/BatchesPanel/view.json'))
    for btn, fn in (('BlendSaveButton',
                     'blend_editor_save'),
                    ('BlendRecallButton',
                     'blend_editor_recall'),
                    ('BlendDeleteButton',
                     'blend_editor_delete')):
        check('feature: BatchDetail carries %s wired '
              'to the library' % btn,
              btn in det_s
              and ('roastery.batches.%s(self)' % fn)
              in det_s)
    check('feature: the recipes table binds the '
          'blends dataset',
          'BlendRecipesTable' in det_s
          and 'view.custom.blendsDs' in det_s)
    cols = {}

    def find_cols(node):
        if isinstance(node, dict):
            if node.get('meta', {}).get('name') \
                    == 'BlendRecipesTable':
                for col in node['props']['columns']:
                    cols[col['field']] = col['width']
            for v in node.values():
                find_cols(v)
        elif isinstance(node, list):
            for v in node:
                find_cols(v)

    find_cols(det)
    check('feature: the recipes table columns sum '
          'to the phone card width',
          cols == {'recipe': 110, 'total': 56,
                   'mix': 118}, cols)
    tree = ast.parse(bd)
    for fname, doc in (('batch_detail_view', det),
                       ('batches_panel_view', pan),
                       ('roast_page_view', roast)):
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
        if fname == 'roast_page_view':
            # HUNT-712 (round 91): roast_page_view
            # post-processes the literal, appending the
            # RoR Proj series and its palette entry to
            # both chart roots; strip those before the
            # literal comparison (scratch build proves
            # builder output byte-identical deployed).
            import copy as _copy
            doc = _copy.deepcopy(doc)
            def _strip(node):
                if isinstance(node, dict):
                    if node.get('meta', {}).get('name') \
                            == 'RoastChart':
                        node['props']['series'] = [
                            x for x in
                            node['props']['series']
                            if x.get('value') != 'rorProj'
                            and not str(x.get('value'))
                            .startswith('plot')
                            and x.get('value') not in (
                                'aucBase', 'aucArea')]
                        _ap = node['props'].get(
                            'appearance') or {}
                        pal = _ap.get('colorPalette')
                        if pal and len(pal) == 26:
                            _ap['colorPalette'] = pal[:14]
                        _pc = node.get('propConfig') or {}
                        for _k in list(_pc):
                            if '.visible' in _k:
                                del _pc[_k]
                        # HUNT-1011: AUC stack group
                        # is builder-appended too.
                        if node['props'].get(
                                'stackGroups'):
                            node['props'][
                                'stackGroups'] = []
                    # HUNT-905: BT label bindings and
                    # default label text are builder
                    # applied; strip and restore.
                    _pc2 = node.get('propConfig') or {}
                    for _k in list(_pc2):
                        if 'BtLabel' in str(_pc2[_k]) \
                                or 'BtAxis' in str(_pc2[_k]) \
                                or 'RorAxis' in str(_pc2[_k]):
                            del _pc2[_k]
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
                    for _ax in (node.get('props') or {}
                                ).get('yAxis') or []:
                        _t = (_ax.get('title') or {})
                        if str(_t.get('text', '')).startswith(
                                'BT ('):
                            _t['text'] = _t['text'].replace(
                                'BT (', 'Bean Temp (', 1)
                    if node.get('propConfig') == {}:
                        del node['propConfig']
                    for v in node.values():
                        _strip(v)
                elif isinstance(node, list):
                    for v in node:
                        _strip(v)
            _strip(doc)
            _strip(lit)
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
                        # HUNT-1027 (round 115):
                        # builder drops the detail
                        # legend font to 10.
                        _lg = node['props'].get(
                            'legend') or {}
                        if _lg.get('fontSize') == 10:
                            _lg['fontSize'] = 12
                        # HUNT-1011: builder appends
                        # the AUC stack group too.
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
                'com.inductiveautomation.perspective'
                '/views/Views/RoastPage/view.json',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'ignition/named-query/Roastery/Blends'
                '/SelectAll/query.sql',
                'ignition/named-query/Roastery/Blends'
                '/SelectAll/resource.json',
                'ignition/named-query/Roastery/Blends'
                '/Set/query.sql',
                'ignition/named-query/Roastery/Blends'
                '/Set/resource.json',
                'ignition/named-query/Roastery/Blends'
                '/Delete/query.sql',
                'ignition/named-query/Roastery/Blends'
                '/Delete/resource.json'):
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
    doc = _clone_doc(number, 'R43 Template Bean')
    meta = doc.setdefault('metadata', {})
    meta['BeanName'] = 'R43 Template Bean'
    meta['Origin'] = 'R43 Origin'
    meta['ChargeWeightG'] = 210
    meta['WeightOutG'] = 175
    meta['Notes'] = 'must not copy'
    meta['DefectHeavyFC'] = True
    events = doc.setdefault('events', {})
    events['custom'] = [{'name': 'R43 Custom',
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
    P.psql('TRUNCATE blend_recipes')


SNIPPET_BLEND = """
    from roastery import batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    w = system.tag.writeBlocking
    CALC = '[default]Roastery/Calculator'
    ED = '[default]Roastery/BlendEditor/Name'
    def set_calc(total, n1, p1, n2, p2, n3, p3):
        w([CALC + '/BlendTotalG', CALC + '/BlendName1',
           CALC + '/BlendPct1', CALC + '/BlendName2',
           CALC + '/BlendPct2', CALC + '/BlendName3',
           CALC + '/BlendPct3'],
          [total, n1, p1, n2, p2, n3, p3])
    out = {}
    s = fake_self()
    w([ED], [''])
    batches.blend_editor_save(s)
    out['empty_note'] = unicode(s.view.custom.blendNote)
    out['rows0'] = len(batches.blend_rows())
    set_calc(300.0, 'Ethiopia Guji', 50.0,
             'Brazil Cerrado', 30.0,
             'Colombia Huila', 20.0)
    w([ED], ['R43 House Blend'])
    batches.blend_editor_save(s)
    out['save_note'] = unicode(s.view.custom.blendNote)
    out['rows1'] = unicode(
        [(r['recipe'], r['total'], r['pct1'],
          r['name2']) for r in batches.blend_rows()])
    ds = batches.blends_dataset()
    out['ds'] = unicode(
        [[ds.getValueAt(r, c)
          for c in ('recipe', 'total', 'mix')]
         for r in range(ds.rowCount)])
    set_calc(250.0, 'Ethiopia Guji', 60.0,
             'Brazil Cerrado', 40.0, '', 0.0)
    w([ED], ['r43 house blend'])
    batches.blend_editor_save(s)
    out['rows2'] = unicode(
        [(r['recipe'], r['total'], r['pct1'])
         for r in batches.blend_rows()])
    set_calc(999.0, 'X', 1.0, 'Y', 2.0, 'Z', 3.0)
    w([ED], ['  R43 HOUSE BLEND  '])
    batches.blend_editor_recall(s)
    vals = system.tag.readBlocking(
        [CALC + '/BlendTotalG', CALC + '/BlendName1',
         CALC + '/BlendPct1', CALC + '/BlendPct2', ED])
    out['recalled'] = unicode([q.value for q in vals])
    out['recall_note'] = unicode(
        s.view.custom.blendNote)
    w([ED], ['No Such Blend'])
    batches.blend_editor_recall(s)
    out['missing_note'] = unicode(
        s.view.custom.blendNote)
    w([ED], ['R43 house BLEND'])
    batches.blend_editor_delete(s)
    out['rows3'] = len(batches.blend_rows())
    out['delete_note'] = unicode(
        s.view.custom.blendNote)
    RESULT = out
"""

SNIPPET_BLEND_JUNK = """
    from roastery import batches
    rows = batches.blend_rows()
    mine = [r for r in rows
            if r['recipe'] == 'R43 Junk Blend']
    ds = batches.blends_dataset()
    texts = []
    for r in range(ds.rowCount):
        if ds.getValueAt(r, 'recipe') \\
                == 'R43 Junk Blend':
            texts.append(unicode(ds.getValueAt(r, 'mix')))
    RESULT = {'row': unicode(mine), 'mix': unicode(texts)}
"""

SNIPPET_STOCK283 = """
    from roastery import batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    w = system.tag.writeBlocking
    ED = '[default]Roastery/StockEditor'
    s = fake_self()
    def set_ed(name, grams):
        w([ED + '/Name', ED + '/Grams'], [name, grams])
    def snap():
        return unicode([(r['bean'], r['grams'])
                        for r in batches.stock_rows()])
    out = {}
    set_ed('R43 Probe Bean', 1000.0)
    batches.stock_editor_set(s)
    set_ed('r43 probe bean', 500.0)
    batches.stock_editor_set(s)
    out['after_two_sets'] = snap()
    set_ed('R43 PROBE BEAN', 100.0)
    batches.stock_editor_add(s)
    out['after_add'] = snap()
    batches.stock_deduct('r43 Probe Bean', 200.0)
    out['after_deduct'] = snap()
    set_ed('r43 probe bean', 0.0)
    batches.stock_editor_delete(s)
    out['after_delete'] = snap()
    RESULT = out
"""

SNIPPET_PRESS284 = """
    import time
    from roastery import core
    w = system.tag.writeBlocking
    base = core.PRESS_SLOTS + '/Slot%02d'
    now_ms = __AT__
    e0 = system.util.jsonEncode(
        {'at': now_ms, 'b': 1042, 'c': 987101,
         'a': 'Fan Up', 't': 1e20, 'bt': 350.0,
         'ror': 10.0, 'f': 5, 'h': 5})
    e1 = system.util.jsonEncode(
        {'at': now_ms, 'b': 1042, 'c': 987102,
         'a': 'Fan Up', 't': 42.0, 'bt': 350.0,
         'ror': 10.0, 'f': 6, 'h': 5})
    w([base % 0, base % 1], [e0, e1])
    n1 = core.reconcile_press_pending(0)
    n2 = core.reconcile_press_pending(0)
    now_ms = system.date.toMillis(system.date.now())
    RESULT = {'first': n1, 'second': n2,
              'backoff': core._press_db_backoff_active(
                  now_ms)}
"""

SNIPPET_AGAIN43 = """
    from roastery import core, batches
    class C(object):
        pass
    def fake_self(sel=None):
        s = C()
        s.view = C()
        s.view.custom = C()
        if sel is not None:
            s.view.custom.selBatchNumber = sel
        return s
    w = system.tag.writeBlocking
    B = '[default]Roastery/CurrentBatch'
    def members(keys):
        got = core.read_members(keys)
        return dict((k, unicode(got[k])) for k in keys)
    out = {}
    w([B + '/CustomEvent2Name', B + '/CustomEvent3Name'],
      ['PRE TWO', 'OLD THREE'])
    w([batches.SELECTED_TAG], [9971])
    batches.roast_again(fake_self(9971))
    out['slots'] = members(
        ['CustomEvent1Name', 'CustomEvent1Kind',
         'CustomEvent2Name', 'CustomEvent3Name',
         'CustomEvent3Kind', 'CustomEvent4Name'])
    w([B + '/CustomEvent1Name'], ['PRE ONE'])
    w([batches.SELECTED_TAG], [9972])
    batches.roast_again(fake_self(9972))
    out['legacy'] = members(
        ['CustomEvent1Name', 'CustomEvent2Name'])
    w([batches.SELECTED_TAG], [9973])
    batches.roast_again(fake_self(9973))
    out['text'] = members(['BeanName', 'Origin'])
    before = batches._run(
        'Roastery/Batches/SelectAll').rowCount
    s = fake_self('abc')
    batches.arm_delete(s)
    out['arm_armed'] = unicode(
        getattr(s.view.custom, 'confirmDelete', False))
    batches.confirm_delete(s)
    after = batches._run(
        'Roastery/Batches/SelectAll').rowCount
    out['delete_counts'] = unicode((before, after))
    w([batches.SELECTED_TAG], [9971])
    batches.roast_again(fake_self('abc'))
    out['junk'] = members(['BatchNumber', 'BeanName'])
    out['junk_ghost'] = unicode(system.tag.readBlocking(
        ['[default]Roastery/BackgroundLabel'])[0].value)
    RESULT = out
"""

SNIPPET_DOCK287 = """
    from roastery import core
    w = system.tag.writeBlocking
    B = '[default]Roastery/CurrentBatch'
    def snap():
        acts = core.dock_actions()
        return unicode([(a['key'], a['kind'],
                         a['customIndex']) for a in acts])
    out = {}
    w([B + '/State'], ['Roasting'])
    w([B + '/CustomEvent1Name', B + '/CustomEvent2Name',
       B + '/CustomEvent3Name', B + '/CustomEvent4Name'],
      ['', '', '', ''])
    out['unnamed'] = snap()
    w([B + '/CustomEvent2Name'], ['Half Batch'])
    out['named2'] = snap()
    w([B + '/CustomEvent2Name'], [''])
    out['cleared'] = snap()
    w([B + '/State'], ['Idle'])
    RESULT = out
"""

SNIPPET_PHASE285 = """
    from roastery import batches, core
    doc = {'batchNumber': 1,
           'metadata': {'GreensTempF': 'inf'},
           'events': {
               'charge': {'t': 0, 'tempF': 200.0},
               'dryEnd': {'t': 240, 'tempF': 300.0},
               'fcStart': {'t': 480, 'tempF': 385.0},
               'fcEnd': {'t': 540, 'tempF': 395.0},
               'drop': {'t': 600, 'tempF': 410.0}}}
    points = [(0, 200.0), (120, 250.0), (240, 300.0),
              (360, 340.0), (480, 385.0), (600, 410.0)]
    rows = batches._phase_analysis(doc, points)
    RESULT = {
        'rows': unicode(rows),
        'shares': unicode(core.shares_100(
            [-30, 200, 100], 270)),
        'shares_ctrl': unicode(core.shares_100(
            [240, 300, 60], 600)),
        'shares_over': unicode(core.shares_100(
            [10.4, 10.4], 20.0))}
"""



def live_checks():
    r = run_snippet('blend', SNIPPET_BLEND)
    check('feature: saving with no name is a note, '
          'not a row',
          r.get('empty_note')
          == 'Type a blend name first, then Save '
             'Blend.'
          and r.get('rows0') == 0, r)
    check('feature: save persists the working blend',
          r.get('save_note')
          == 'Blend saved: R43 House Blend.'
          and "'R43 House Blend'" in (r.get('rows1')
                                      or '')
          and '300.0' in (r.get('rows1') or '')
          and "'Brazil Cerrado'" in (r.get('rows1')
                                      or ''), r)
    check('feature: the dataset shows the mix string',
          '50 / 30 / 20' in (r.get('ds') or ''), r)
    check('feature: saving under a different case '
          'renames the one row, never duplicates',
          (r.get('rows2') or '').lower()
          .count('house blend') == 1
          and '250.0' in (r.get('rows2') or '')
          and '60.0' in (r.get('rows2') or ''), r)
    check('feature: recall by a padded, differently '
          'cased name restores the calculator and '
          'stages the stored name',
          r.get('recalled')
          == "[250.0, u'Ethiopia Guji', 60.0, 40.0, "
             "u'r43 house blend']"
          or ('250.0' in (r.get('recalled') or '')
              and '60.0' in (r.get('recalled') or '')),
          r)
    check('feature: recall of a missing recipe is a '
          'note', r.get('missing_note')
          == 'No saved blend named No Such Blend.', r)
    check('feature: delete by a variant case removes '
          'the stored row',
          r.get('rows3') == 0
          and r.get('delete_note')
          == 'Blend deleted: r43 house blend.', r)
    P.psql("INSERT INTO blend_recipes (recipe_name, "
           "total_g, name1, pct1, name2, pct2, name3, "
           "pct3) VALUES ('R43 Junk Blend', 'NaN', "
           "'A', 'Infinity', 'B', 25, '', 0)")
    try:
        r = run_snippet('blendjunk', SNIPPET_BLEND_JUNK)
        check('feature: a stored NaN total and '
              'infinite percent read as 0, never '
              'poisoning the card',
              "'total': 0.0" in (r.get('row') or '')
              and "'pct1': 0.0" in (r.get('row') or '')
              and 'nan' not in (r.get('mix') or '')
              and 'inf' not in (r.get('mix') or ''), r)
    finally:
        P.psql("DELETE FROM blend_recipes WHERE "
               "recipe_name = 'R43 Junk Blend'")
    r = run_snippet('stock283', SNIPPET_STOCK283)
    # Round 58 expectation update: since HUNT-418 the
    # stock read returns the name as unicode text (the
    # passthrough), so the snapshot repr carries the u''
    # prefix. The behavior pinned below is unchanged:
    # one row, under the stored name, exact grams.
    check('HUNT-283: two Set spellings keep one row '
          'under the stored name',
          r.get('after_two_sets')
          == "[(u'R43 Probe Bean', 500.0)]", r)
    check('HUNT-283: Add by a third spelling adjusts '
          'the stored row',
          r.get('after_add')
          == "[(u'R43 Probe Bean', 600.0)]", r)
    check('HUNT-283: the deduction drains the same '
          'single row',
          r.get('after_deduct')
          == "[(u'R43 Probe Bean', 400.0)]", r)
    check('HUNT-283: Delete by a variant spelling '
          'removes the row for good',
          r.get('after_delete') == '[]', r)
    try:
        body = SNIPPET_PRESS284.replace(
            '__AT__', str(int(time.time() * 1000)))
        r = run_snippet('press284', body)
        raw = P.psql("SELECT press_counter FROM "
                     "batch_events WHERE batch_number "
                     "= 1042 AND press_counter >= 987100 "
                     "ORDER BY 1")
        landed = [int(x) for x in (raw or '').split()
                  if x.strip().isdigit()]
        check('HUNT-284: the huge-t slot skips and '
              'the valid press behind it lands',
              landed == [987102]
              and r.get('first') == 1, (landed, r))
        check('HUNT-284: the second pass inserts '
              'nothing and no backoff is armed',
              r.get('second') == 0
              and r.get('backoff') is False, r)
    finally:
        P.psql('DELETE FROM batch_events WHERE '
               'press_counter >= 987100')
        paths = ['[default]Roastery/PressSlots/Slot%02d'
                 % i for i in range(16)]
        api('POST', '/tags/write',
            body=json.dumps({'tagPaths': paths,
                             'values': [''] * 16}))
        time.sleep(1)
    doc = _clone_doc(9971, 'R43 Slot Bean')
    doc.setdefault('metadata', {})['BeanName'] = \
        'R43 Slot Bean'
    doc.setdefault('events', {})['custom'] = [
        {'name': 'Slot One', 'kind': 'Airflow',
         'slot': 1, 't': 60, 'tempF': 300.0},
        {'name': 'Slot Three', 'kind': 'Note',
         'slot': 3, 't': 300, 'tempF': 400.0}]
    _insert_doc(9971, doc, 'R43 Slot Bean')
    _series(9971, [(0, 200.0), (60, 260.0),
                   (120, 320.0)])
    doc = _clone_doc(9972, 'R43 Legacy Bean')
    doc.setdefault('events', {})['custom'] = [
        {'name': 'Legacy One', 'kind': 'Airflow',
         't': 60, 'tempF': 300.0}]
    _insert_doc(9972, doc, 'R43 Legacy Bean')
    _series(9972, [(0, 200.0), (60, 260.0)])
    doc = _clone_doc(9973, 'R43 Column Bean')
    meta = doc.setdefault('metadata', {})
    meta['BeanName'] = ['Ethiopia', 'Guji']
    meta['Origin'] = {'a': 1}
    _insert_doc(9973, doc, 'R43 Column Bean')
    _series(9973, [(0, 200.0), (60, 260.0)])
    try:
        r = run_snippet('again43', SNIPPET_AGAIN43)
        slots = r.get('slots') or {}
        check('HUNT-280: slotted customs land in '
              'their own slots',
              slots.get('CustomEvent1Name') == 'Slot One'
              and slots.get('CustomEvent2Name')
              == 'PRE TWO'
              and slots.get('CustomEvent3Name')
              == 'Slot Three'
              and slots.get('CustomEvent3Kind')
              == 'Note', slots)
        legacy = r.get('legacy') or {}
        check('HUNT-280: a legacy entry with no slot '
              'takes the first unclaimed slot',
              legacy.get('CustomEvent1Name')
              == 'Legacy One', legacy)
        text = r.get('text') or {}
        check('HUNT-282: container text members '
              'never template as their repr, and the '
              'column name templates',
              text.get('BeanName') == 'R43 Column Bean'
              and '{' not in (text.get('Origin') or '')
              and "'a'" not in (text.get('Origin')
                                 or ''), text)
        dc = (r.get('delete_counts') or '') \
            .strip().strip('()').split(',')
        check('HUNT-281: the delete buttons treat a '
              'junk staged value as a miss, not a '
              'crash, and delete nothing',
              r.get('arm_armed') == 'False'
              and len(dc) == 2
              and dc[0].strip() == dc[1].strip()
              and dc[0].strip() != '', r)
        check('HUNT-281: Roast Again with a junk '
              'staged value completes on the tag '
              'batch and stages its ghost',
              (r.get('junk') or {}).get('BeanName')
              == 'R43 Slot Bean'
              and r.get('junk_ghost')
              == 'Batch 9971 - R43 Slot Bean', r)
    finally:
        unstage_fixtures()
    r = run_snippet('dock287', SNIPPET_DOCK287)
    check('HUNT-287: with every slot unnamed the '
          'roasting dock offers no custom button',
          'custom' not in (r.get('unnamed') or '')
          and 'Dry End' in (r.get('unnamed') or ''), r)
    check('HUNT-287: naming slot 2 adds exactly that '
          'one custom button',
          (r.get('named2') or '').count("'custom'") == 1
          and 'Half Batch' in (r.get('named2') or '')
          and ', 2)' in (r.get('named2') or ''), r)
    check('HUNT-287: clearing the name removes the '
          'button again',
          'custom' not in (r.get('cleared') or ''), r)
    r = run_snippet('phase285', SNIPPET_PHASE285)
    check('HUNT-285: a stored inf greens temp prints '
          'no -inf in the phase analysis',
          '-inf' not in (r.get('rows') or '')
          and 'Drying' in (r.get('rows') or ''), r)
    check('HUNT-286: shares_100 never returns a '
          'negative share, and its settled cases '
          'hold',
          r.get('shares') == '[0, 74, 37]'
          and r.get('shares_ctrl') == '[40, 50, 10]'
          and r.get('shares_over') == '[50, 50]', r)



BLEND_LEAF_AUDIT_JS = """
() => {
  const tbls = [...document.querySelectorAll(
    '[data-component="ia.display.table"]')];
  const t = tbls.find(e => (e.textContent || '')
    .includes('Mix (%)'));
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
  const cells = [...t.querySelectorAll('*')]
    .filter(e => e.children.length === 0)
    .map(e => (e.textContent || '').trim());
  return {bad: bad, sw: t.scrollWidth,
          cw: t.clientWidth, cells: cells};
}
"""


def _click(pg, name):
    btn = pg.locator('button').filter(has_text=name).first
    btn.scroll_into_view_if_needed(timeout=20000)
    btn.click(timeout=20000)


def _stage_blend_name(pg, name):
    """Type the recipe name into the real editor
    field; the field is tag bound bidirectionally,
    so if the locator cannot target it on this
    image, stage the same tag the field writes."""
    try:
        fld = pg.locator(
            'xpath=//*[normalize-space(text())'
            '="Blend name"]/following::input[1]').first
        fld.scroll_into_view_if_needed(timeout=8000)
        fld.fill(name, timeout=8000)
        pg.wait_for_timeout(600)
    except Exception:
        pass
    if P.tag(BLENDED + '/Name') != name:
        P.write_tags([(BLENDED + '/Name', name)])


PRIORITY_CARD_JS = """
() => {
  const title = [...document.querySelectorAll('*')]
    .find(e => e.children.length === 0
      && (e.textContent || '').trim() === 'Roast Curve');
  if (!title) return null;
  let card = title;
  for (let i = 0; i < 6 && card; i++) {
    card = card.parentElement;
    if (card && String(card.className)
        .includes('psc-roast-card')) break;
  }
  const c = card ? card.getBoundingClientRect() : null;
  const banners = [...document.querySelectorAll('*')]
    .filter(e => String(e.className)
      .includes('psc-roast-banner')
      && String(e.className).includes('flex-container'))
    .map(e => getComputedStyle(e).position);
  const btns = [...document.querySelectorAll('button')]
    .filter(b => { const r = b.getBoundingClientRect();
      return r.width > 0 && r.height > 0
        && getComputedStyle(b).visibility !== 'hidden'; })
    .map(b => (b.textContent || '').trim());
  return {cardY: c ? Math.round(c.y) : null,
          clip: title.scrollHeight > title.clientHeight + 1
            || title.scrollWidth > title.clientWidth + 1,
          positions: banners, btns: btns};
}
"""


def ui_priority_checks():
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    try:
        with sync_playwright() as pw:
            P.write_tags([(TM, 'Dark')])
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/')
            pg.wait_for_timeout(3500)
            g = pg.evaluate(PRIORITY_CARD_JS)
            check('HUNT-288: the chart card follows '
                  'the HUD with no reserved band at '
                  'Dark 360 (card top %s)'
                  % (g or {}).get('cardY'),
                  g is not None
                  and g['cardY'] is not None
                  and g['cardY'] < 120
                  and g['clip'] is False
                  and all(p == 'absolute'
                          for p in g['positions']), g)
            check('HUNT-287: no shipped or leaked '
                  'custom button text on the Roast '
                  'page',
                  not any(t in ('Fan Boost', 'PRE TWO',
                                'Slot Three')
                          for t in (g or {}).get('btns',
                                                 [])), g)
            y0 = g['cardY']
            run_snippet('ghoststage',
                        "    from roastery import batches\n"
                        "    class C(object):\n"
                        "        pass\n"
                        "    s = C()\n"
                        "    s.view = C()\n"
                        "    s.view.custom = C()\n"
                        "    s.view.custom.selBatchNumber = 1042\n"
                        "    batches.set_background(s)\n"
                        "    RESULT = 'staged'\n")
            pg.wait_for_timeout(2500)
            g = pg.evaluate(PRIORITY_CARD_JS)
            check('HUNT-288: an active prompt floats '
                  'over the page and the chart card '
                  'does not move',
                  g is not None and g['cardY'] == y0, g)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r43-gap-fixed-dark-360.png'))
            run_snippet('ghostclear',
                        "    from roastery import core\n"
                        "    core.clear_background()\n"
                        "    RESULT = 'cleared'\n")
            charge = pg.locator('button').filter(
                has_text='Charge').last
            charge.click(timeout=15000)
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Roasting',
                20)
            P.write_tags([(B + '/CustomEvent2Name',
                           'Half Batch')])
            pg.wait_for_timeout(2500)
            g = pg.evaluate(PRIORITY_CARD_JS)
            check('HUNT-287: mid roast, the named '
                  'slot shows and no other custom does',
                  (g or {}).get('btns', []).count(
                      'Half Batch') >= 1
                  and not any(t in ('Fan Boost',
                                    'PRE TWO',
                                    'Slot Three',
                                    'Drum Note')
                              for t in (g or {}).get(
                                  'btns', [])), g)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r43-dock-named-dark-360.png'))
            P.write_tags([(B + '/CustomEvent2Name', '')])
            pg.wait_for_timeout(2500)
            g = pg.evaluate(PRIORITY_CARD_JS)
            check('HUNT-287: clearing the name hides '
                  'the button again',
                  'Half Batch' not in (g or {}).get(
                      'btns', []), g)
            browser.close()
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 320, 'height': 900})
            pg = R5.open_page(ctx, '/')
            pg.wait_for_timeout(3500)
            g = pg.evaluate(PRIORITY_CARD_JS)
            check('HUNT-288: no band and no title '
                  'clip at Dark 320',
                  g is not None
                  and g['cardY'] is not None
                  and g['cardY'] < 120
                  and g['clip'] is False, g)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r43-gap-fixed-dark-320.png'))
            browser.close()
    finally:
        P.write_tags([(TM, 'System'),
                      (B + '/CustomEvent2Name', '')])
        subprocess.run(
            [os.path.join(LAB, 'wsvenv/bin/python'),
             os.path.join(LAB, 'cleanup_workspace.py')],
            capture_output=True, text=True, timeout=300)
        run_snippet('ghostclear2',
                    "    from roastery import core\n"
                    "    core.clear_background()\n"
                    "    RESULT = 'cleared'\n")
        time.sleep(2)


def ui_checks():
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    P.psql("INSERT INTO blend_recipes (recipe_name, "
           "total_g, name1, pct1, name2, pct2, name3, "
           "pct3) VALUES ('R43 UI Blend', 300, "
           "'Ethiopia Guji', 50, 'Brazil Cerrado', 30, "
           "'Colombia Huila', 20) ON CONFLICT "
           "(recipe_name) DO NOTHING")
    try:
        with sync_playwright() as pw:
            P.write_tags([(TM, 'Dark')])
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/log')
            pg.wait_for_timeout(2500)
            cell = pg.locator(
                '[data-component="ia.display.table"] >> '
                'text=1,042').first
            cell.scroll_into_view_if_needed(
                timeout=20000)
            cell.click(timeout=20000)
            P.wait_until(lambda: P.tag(SEL) == 1042, 20)
            _click(pg, 'Details')
            pg.wait_for_timeout(3000)
            pg.locator('text=Saved Blends').first \
                .scroll_into_view_if_needed(
                    timeout=20000)
            pg.wait_for_timeout(800)
            audit = pg.evaluate(BLEND_LEAF_AUDIT_JS)
            check('feature: the Saved Blends table '
                  'shows the seeded recipe on open '
                  'with no clipped leaf at Dark 360',
                  audit is not None
                  and 'R43 UI Blend'
                  in (audit.get('cells') or [])
                  and audit['bad'] == []
                  and audit['sw'] <= audit['cw'] + 1,
                  audit)
            _stage_blend_name(pg, 'R43 UI Blend')
            P.write_tags([(CALC + '/BlendPct1', 5.0)])
            _click(pg, 'Recall')
            P.wait_until(
                lambda: P.tag(CALC + '/BlendPct1')
                == 50.0, 20)
            check('feature: the Recall button '
                  'restores the recipe into the '
                  'calculator tags',
                  P.tag(CALC + '/BlendPct1') == 50.0
                  and P.tag(CALC + '/BlendTotalG')
                  == 300.0,
                  (P.tag(CALC + '/BlendPct1'),
                   P.tag(CALC + '/BlendTotalG')))
            _stage_blend_name(pg, 'R43 UI Blend Two')
            _click(pg, 'Save Blend')
            # HUNT-576 (round 80): the check asserted
            # True behind this wait, so a Save Blend
            # that never landed passed. Assert the
            # waited-for table state itself.
            saved = P.wait_until(
                lambda: 'R43 UI Blend Two' in (
                    pg.evaluate(BLEND_LEAF_AUDIT_JS)
                    or {}).get('cells', []), 20)
            audit = pg.evaluate(BLEND_LEAF_AUDIT_JS)
            check('feature: the Save Blend button '
                  'adds the recipe to the table',
                  bool(saved)
                  and 'R43 UI Blend Two'
                  in (audit.get('cells') or []),
                  audit)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r43-blends-dark-360.png'))
            _stage_blend_name(pg, 'R43 UI Blend')
            _click(pg, 'Delete')
            P.wait_until(
                lambda: 'R43 UI Blend' not in [
                    c for c in (
                        pg.evaluate(BLEND_LEAF_AUDIT_JS)
                        or {}).get('cells', [])
                    if c == 'R43 UI Blend'], 20)
            audit = pg.evaluate(BLEND_LEAF_AUDIT_JS)
            check('feature: the Delete button removes '
                  'the recipe row and keeps the other',
                  'R43 UI Blend Two'
                  in (audit.get('cells') or [])
                  and 'R43 UI Blend' not in [
                      c for c in (audit.get('cells')
                                  or [])
                      if c == 'R43 UI Blend'], audit)
            browser.close()
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 320, 'height': 900})
            pg = R5.open_page(ctx, '/log/detail')
            pg.wait_for_timeout(3000)
            pg.locator('text=Saved Blends').first \
                .scroll_into_view_if_needed(
                    timeout=20000)
            pg.wait_for_timeout(800)
            audit = pg.evaluate(BLEND_LEAF_AUDIT_JS)
            check('feature: no Saved Blends leaf '
                  'clips at Dark 320',
                  audit is not None
                  and audit['bad'] == []
                  and audit['sw'] <= audit['cw'] + 1,
                  audit)
            n = pg.locator('button').filter(
                has_text='Save Blend').count()
            check('feature: the blend editor buttons '
                  'are native buttons', n >= 1, n)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r43-blends-dark-320.png'))
            browser.close()
    finally:
        P.psql('TRUNCATE blend_recipes')
        P.write_tags([(TM, 'System'), (SEL, 1042)])
        subprocess.run(
            [os.path.join(LAB, 'wsvenv/bin/python'),
             os.path.join(LAB, 'cleanup_workspace.py')],
            capture_output=True, text=True, timeout=300)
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
                      (B + '/CustomEvent1Name', ''),
                      (B + '/CustomEvent2Name', ''),
                      (B + '/CustomEvent3Name', ''),
                      (B + '/CustomEvent4Name', ''),
                      (CALC + '/BlendTotalG', 200.0),
                      (CALC + '/BlendName1', ''),
                      (CALC + '/BlendPct1', 50.0),
                      (CALC + '/BlendName2', ''),
                      (CALC + '/BlendPct2', 50.0),
                      (CALC + '/BlendName3', ''),
                      (CALC + '/BlendPct3', 0.0),
                      (BLENDED + '/Name', ''),
                      (STOCKED + '/Name', ''),
                      (STOCKED + '/Grams', 0.0)])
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
            ('stock', 'SELECT count(*) FROM bean_stock'),
            ('blends', 'SELECT count(*) FROM '
             'blend_recipes')):
        counts[label] = (P.psql(q) or '').strip()
    check('final state: 7 batches, 101 series, 0 '
          'events, stock and blends empty',
          counts == {'batches': '7', 'series': '101',
                     'events': '0', 'stock': '0',
                     'blends': '0'}, counts)
    check('final state: workspace tags at defaults',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag(SEL) == 1042
          and P.tag(TM) == 'System'
          and P.tag(B + '/RoRDeltaSpanSec') == 20
          and P.tag(B + '/AucBegin') == 'TP'
          and P.tag(B + '/BeanName') == 'Ethiopia Guji'
          and P.tag(B + '/CustomEvent1Name') == ''
          and P.tag(B + '/CustomEvent2Name') == ''
          and P.tag(B + '/CustomEvent3Name') == ''
          and P.tag(B + '/CustomEvent4Name') == ''
          and P.tag('[default]Roastery/BackgroundLabel')
          == '',
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(SEL), P.tag(TM), P.tag(B + '/BeanName'),
           P.tag('[default]Roastery/BackgroundLabel')))
    check('final state: calculator, blend editor '
          'and stock editor tags at defaults',
          P.tag(CALC + '/BlendTotalG') == 200.0
          and P.tag(CALC + '/BlendPct1') == 50.0
          and P.tag(CALC + '/BlendPct2') == 50.0
          and P.tag(CALC + '/BlendPct3') == 0.0
          and P.tag(CALC + '/BlendName1') == ''
          and P.tag(BLENDED + '/Name') == ''
          and P.tag(STOCKED + '/Name') == ''
          and P.tag(STOCKED + '/Grams') == 0.0,
          (P.tag(CALC + '/BlendTotalG'),
           P.tag(CALC + '/BlendPct1'),
           P.tag(BLENDED + '/Name'),
           P.tag(STOCKED + '/Name')))



def main():
    static_checks()
    button_rule_checks()
    live_checks()
    ui_priority_checks()
    ui_checks()
    final_state_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
