#!/usr/bin/env python3
"""Round 44 fresh hunt verification: the HUNT-289 to
HUNT-293 fixes and the round's guards.

Fixes:
- HUNT-289: blend_editor_save refuses a recipe with a
  percent outside 0 to 100. The live calculator keeps
  its round 41 design (gram tags clamp for display,
  the sum readout shows the raw total), but a saved
  recipe at 50 / -25 / 175 recalled into surfaces
  that disagreed with each other (dataset printed the
  raw mix, the sum read 200, the clamped gram
  readouts summed to 300 g against a 200 g total).
- HUNT-290: _stock_resolve, _blend_resolve and
  stock_deduct prefer an exact stored name over a
  case folded key match. With case twins in a table
  (creatable by the round 41 editor before HUNT-283),
  the first key match in sort order won every
  operation, so a delete or recall typed with one
  twin's exact name hit the other twin.
- HUNT-291: stock_editor_add catches the Adjust
  query's fault. The query adds in SQL, so an add
  onto a huge balance overflows the Postgres double
  and the error escapes as a bare Java throwable
  (the HUNT-36 shape), faulting the handler with no
  note and no refresh.
- HUNT-292: _stock_key folds the German sharp s to
  ss after lowering. lower() alone leaves it
  unchanged while SS lowers to ss, so the two
  spellings of one name keyed differently and never
  met: a silent deduct miss and twin rows.
- HUNT-293 (Hunter B): naming a custom slot
  reflowed the fixed dock event buttons (FC End
  204 to 136 wide, Drop shifted 68 px at Dark 360),
  because the dock repeater transform distributed
  the row by grow factors across however many
  buttons the set held. The transform now sizes by
  percentage bases: the phase pair always splits
  its row 60/40, customs quarter the row underneath
  (four across at most, so the full set never needs
  a third row and the HUNT-260 two row reservation
  holds with every slot named), and a lone action
  takes the full row, so a fixed button's width
  depends only on its role. The stylesheet also
  pins the dock button height at 44px, so a second
  row no longer halves the first row's height.
- HUNT-294: on the desktop layout the prompt
  strip's Dismiss button sat exactly on the New
  Roast button's click point whenever a playback
  prompt was active (the strip spans the full page
  width and the Dismiss trailed at its right end,
  over the right rail's header), so the battery's
  v4 New Roast click died on it. The Dismiss now
  leads both prompt strips; its footprint floats
  over the chart's top left corner, and no rail
  control sits under it.
- HUNT-295: setup_roastery_artisan_tags.py, the
  UDT diff's repo of record, still carried the
  round 6 slot 1 defaults ('Fan Boost' / 'Airflow')
  that HUNT-287 retired, and the legacy v3 setup
  script still carried all four round 6 names.
  The live type had been corrected, so the diff
  failed on exactly those two members. Both setup
  scripts now default every slot blank.

Guards:
- HUNT-287: no slot ships named, 'Fan Boost'
  appears nowhere, a named slot shows exactly one
  custom button and clearing removes it.
- HUNT-288: the alarm and prompt strips stay
  overlays; the chart card top holds at y 86 with
  no reserved band, idle, ghost staged and roasting.

Interactions exercised: blend recall followed by
Roast Again (the calculator survives templating),
a templated roast saved through the real UI
deducting its charge weight from stock.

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
SHOTS = os.path.join(LAB, 'r44-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
BLENDED = '[default]Roastery/BlendEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
FIXTURES = [9971]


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
    path = '/tmp/r44_%s.jy' % name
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
    doc = _clone_doc(number, 'R44 Template Bean')
    meta = doc.setdefault('metadata', {})
    meta['BeanName'] = 'R44 Template Bean'
    meta['Origin'] = 'R44 Origin'
    meta['ChargeWeightG'] = 200
    meta['WeightOutG'] = 172
    meta['Notes'] = 'must not copy'
    meta['DefectHeavyFC'] = True
    events = doc.setdefault('events', {})
    events['custom'] = [{'name': 'R44 Custom',
                         'kind': 'Note', 'slot': 2}]
    doc['target'] = {
        'points': [[0, 390], [240, 300], [480, 395],
                   [600, 410]],
        'chargeTempF': 390, 'dryEndSec': 240,
        'dryEndTempF': 300, 'fcSec': 480, 'fcTempF': 395,
        'dropSec': 600, 'dropTempF': 410}
    return doc


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES + [9972])
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('TRUNCATE bean_stock')
    P.psql('TRUNCATE blend_recipes')


def run_cleanup():
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=300)
    # cleanup_workspace restores the batch number and
    # the state but not the bean name a Roast Again
    # staging left behind; the clean state carries
    # the seeded batch's bean.
    P.write_tags([(B + '/BeanName', 'Ethiopia Guji'),
                  (CALC + '/BlendTotalG', 200.0),
                  (CALC + '/BlendPct1', 50.0),
                  (CALC + '/BlendPct2', 50.0),
                  (CALC + '/BlendPct3', 0.0),
                  (CALC + '/BlendName1', ''),
                  (CALC + '/BlendName2', ''),
                  (CALC + '/BlendName3', ''),
                  (BLENDED + '/Name', ''),
                  (STOCKED + '/Name', ''),
                  (STOCKED + '/Grams', 0.0),
                  (SEL, 1042),
                  (B + '/TargetPlanJson', ''),
                  (B + '/TargetChargeTempF', 200),
                  (B + '/TargetDryEndSec', 240),
                  (B + '/TargetDryEndTempF', 300),
                  (B + '/TargetFcSec', 510),
                  (B + '/TargetFcTempF', 385),
                  (B + '/TargetDropSec', 630),
                  (B + '/TargetDropTempF', 415)])
    run_snippet('ghostclear',
                "    from roastery import core\n"
                "    core.clear_background()\n"
                "    RESULT = 'cleared'\n")
    time.sleep(2)


def static_checks():
    b = src(BATCHES)
    bd = src(BUILDER)
    tree = ast.parse(bd)
    code_const = None
    for n in tree.body:
        if isinstance(n, ast.Assign) \
                and getattr(n.targets[0], 'id', '') \
                == 'BATCHES_CODE':
            code_const = n.value.value
    check('builder: BATCHES_CODE reproduces the '
          'batches library byte for byte',
          code_const == b)
    check('HUNT-289: blend save refuses percents '
          'outside 0 to 100',
          'HUNT-289 (polish round 44)' in b
          and 'Blend percents must be between 0' in b
          and 'if p < 0 or p > 100:' in b)
    check('HUNT-290: the resolvers and the deduction '
          'prefer an exact stored name',
          b.count('HUNT-290 (polish round 44)') >= 3
          and "if s['bean'] == name:" in b
          and "if b['recipe'] == name:" in b
          and "if s['bean'] == bean_name:" in b)
    check('HUNT-291: stock add catches the Adjust '
          'fault and reports it',
          'HUNT-291 (polish round 44)' in b
          and 'Add failed: that amount is out of range'
          in b)
    check('HUNT-292: the stock key folds the sharp s',
          'HUNT-292 (polish round 44)' in b
          and "u'\\u00df'" in b)
    css_const = None
    for n in tree.body:
        if isinstance(n, ast.Assign) \
                and getattr(n.targets[0], 'id', '') \
                == 'STYLESHEET_CSS':
            css_const = n.value.value
    css = src(PROJ + '/com.inductiveautomation'
              '.perspective/stylesheet/stylesheet.css')
    check('builder: STYLESHEET_CSS reproduces the '
          'advanced stylesheet byte for byte',
          css_const == css)
    check('HUNT-293: the stylesheet pins the dock '
          'button height at 44px',
          'HUNT-293' in css and 'height: 44px' in css)
    rp = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/RoastPage/view.json'))

    def strip_kids(node, names):
        if isinstance(node, dict):
            nm = (node.get('meta') or {}).get('name')
            if nm in names:
                return [(c.get('meta') or {}).get('name')
                        for c in node.get('children', [])]
            for c in node.get('children', []) or []:
                r = strip_kids(c, names)
                if r:
                    return r
        return None

    check('HUNT-294: the prompt Dismiss leads both '
          'prompt strips, so its footprint sits over '
          'the chart and never over the right rail',
          strip_kids(rp['root'], ('PromptStrip',))
          == ['PromptStripDismiss', 'PromptStripText']
          and strip_kids(rp['root'],
                         ('PromptStripMobile',))
          == ['PromptStripMobileDismiss',
              'PromptStripMobileText'],
          (strip_kids(rp['root'], ('PromptStrip',)),
           strip_kids(rp['root'],
                      ('PromptStripMobile',))))
    rp_lit = None
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) \
                and n.name == 'roast_page_view':
            for m in ast.walk(n):
                if isinstance(m, ast.Call) \
                        and isinstance(m.func, ast.Attribute) \
                        and m.func.attr == 'loads':
                    rp_lit = json.loads(m.args[0].value)
    # HUNT-712 (round 91): strip the post-processed
    # RoR Proj series and palette entry (see r43).
    import copy as _copy
    rp = _copy.deepcopy(rp)
    def _strip(node):
        if isinstance(node, dict):
            if node.get('meta', {}).get('name') == 'RoastChart':
                node['props']['series'] = [
                    x for x in node['props']['series']
                    if x.get('value') != 'rorProj'
                    and not str(x.get('value'))
                    .startswith('plot')
                    and x.get('value') not in (
                        'aucBase', 'aucArea')]
                _ap = node['props'].get('appearance') or {}
                pal = _ap.get('colorPalette')
                if pal and len(pal) == 26:
                    _ap['colorPalette'] = pal[:14]
                _pc = node.get('propConfig') or {}
                for _k in list(_pc):
                    if '.visible' in _k:
                        del _pc[_k]
                # HUNT-1011: AUC stack group is
                # builder-appended too.
                if node['props'].get('stackGroups'):
                    node['props']['stackGroups'] = []
            # HUNT-905: BT label bindings and default
            # label text are builder applied.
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
                elif _sr.get('label') == 'Background BT':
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
    _strip(rp)
    _strip(rp_lit)
    check('builder literal reproduces roast_page_view',
          rp_lit == rp)
    artisan_tags = src(REPO + '/roastery/scripts'
                       '/setup_roastery_artisan_tags.py')
    v3_tags = src(REPO + '/roastery/scripts'
                  '/setup_roastery_v3_tags.py')
    check('HUNT-295: the tag setup scripts default '
          'every custom slot blank',
          "mem('CustomEvent1Name', 'String', '')"
          in artisan_tags
          and "mem('CustomEvent1Kind', 'String', '')"
          in artisan_tags
          and "('Fan Boost', 'Airflow')" not in v3_tags
          and 'HUNT-295' in artisan_tags
          and 'HUNT-295' in v3_tags)
    views = {}
    for view in ('Controls', 'ControlDock'):
        doc = json.loads(src(
            PROJ + '/com.inductiveautomation.perspective'
            '/views/Views/' + view + '/view.json'))
        views[view] = doc
        s = json.dumps(doc)
        check('HUNT-293: %s sizes dock buttons by '
              'percentage bases' % view,
              'calc(60% - 4px)' in s
              and 'calc(40% - 4px)' in s
              and 'calc(25% - 6px)' in s
              and "'basis': '100%'" in s
              and '108px' not in s
              and 'HUNT-293 (polish round 44)' in s)
    for fname, view in (('controls_view', 'Controls'),
                        ('controldock_view', 'ControlDock')):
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
        _doc = views[view]
        if fname == 'roast_page_view':
            _doc = _copy.deepcopy(_doc)
            _strip(_doc)
        check('builder literal reproduces %s' % fname,
              lit == _doc)
    for rel in ('ignition/script-python/roastery/batches'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/views/Views/Controls/view.json',
                'com.inductiveautomation.perspective'
                '/views/Views/ControlDock/view.json',
                'com.inductiveautomation.perspective'
                '/views/Views/RoastPage/view.json',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css'):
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


SNIPPET_BLEND289 = """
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
    def set_calc(total, p1, p2, p3):
        w([CALC + '/BlendTotalG', CALC + '/BlendPct1',
           CALC + '/BlendPct2', CALC + '/BlendPct3'],
          [total, p1, p2, p3])
    out = {}
    s = fake_self()
    w([ED], ['R44 Neg Probe'])
    set_calc(200.0, 50.0, -25.0, 175.0)
    batches.blend_editor_save(s)
    out['neg_note'] = unicode(s.view.custom.blendNote)
    out['rows_after_neg'] = len(batches.blend_rows())
    set_calc(200.0, 50.0, 125.0, 0.0)
    batches.blend_editor_save(s)
    out['over_note'] = unicode(s.view.custom.blendNote)
    out['rows_after_over'] = len(batches.blend_rows())
    set_calc(200.0, 50.0, 30.0, 20.0)
    batches.blend_editor_save(s)
    out['ok_note'] = unicode(s.view.custom.blendNote)
    out['rows_after_ok'] = len(batches.blend_rows())
    batches.blend_editor_delete(s)
    out['rows_after_delete'] = len(batches.blend_rows())
    w([CALC + '/BlendTotalG', CALC + '/BlendPct1',
       CALC + '/BlendPct2', CALC + '/BlendPct3',
       CALC + '/BlendName1', CALC + '/BlendName2',
       CALC + '/BlendName3', ED],
      [200.0, 50.0, 50.0, 0.0, '', '', '', ''])
    RESULT = out
"""

SNIPPET_TWINS = """
    from roastery import batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    w = system.tag.writeBlocking
    out = {}
    s = fake_self()
    def stock_snap():
        return unicode(sorted(
            [(r['bean'], r['grams'])
             for r in batches.stock_rows()]))
    batches.stock_deduct('twin bean', 100.0)
    out['after_deduct'] = stock_snap()
    w(['[default]Roastery/StockEditor/Name'], ['Twin Bean'])
    batches.stock_editor_delete(s)
    out['stock_note'] = unicode(s.view.custom.stockNote)
    out['after_delete'] = stock_snap()
    w(['[default]Roastery/BlendEditor/Name'],
      ['twin blend'])
    batches.blend_editor_recall(s)
    out['recall_note'] = unicode(s.view.custom.blendNote)
    out['recall_total'] = unicode(system.tag.readBlocking(
        ['[default]Roastery/Calculator/BlendTotalG']
        )[0].value)
    w(['[default]Roastery/BlendEditor/Name'],
      ['Twin Blend'])
    batches.blend_editor_delete(s)
    out['blend_note'] = unicode(s.view.custom.blendNote)
    out['recipes_left'] = unicode(
        [r['recipe'] for r in batches.blend_rows()])
    w(['[default]Roastery/Calculator/BlendTotalG',
       '[default]Roastery/Calculator/BlendPct1',
       '[default]Roastery/Calculator/BlendPct2',
       '[default]Roastery/Calculator/BlendPct3',
       '[default]Roastery/BlendEditor/Name',
       '[default]Roastery/StockEditor/Name'],
      [200.0, 50.0, 50.0, 0.0, '', ''])
    RESULT = out
"""

SNIPPET_OVERFLOW291 = """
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
    out = {}
    s = fake_self()
    w([ED + '/Name', ED + '/Grams'],
      ['Overflow Bean', 1e308])
    batches.stock_editor_set(s)
    out['set_note_ok'] = unicode(
        s.view.custom.stockNote).startswith('Stock set:')
    rows = batches.stock_rows()
    out['after_set'] = unicode(
        [(r['bean'], r['grams']) for r in rows])
    batches.stock_editor_add(s)
    out['add_note'] = unicode(s.view.custom.stockNote)
    rows = batches.stock_rows()
    out['after_add'] = unicode(
        [(r['bean'], r['grams']) for r in rows])
    batches.stock_editor_delete(s)
    out['after_delete'] = unicode(batches.stock_rows())
    w([ED + '/Name', ED + '/Grams'], ['', 0.0])
    RESULT = out
"""

SNIPPET_KEY292 = """
    from roastery import batches
    out = {}
    sharp = u'Kaffee Stra' + unichr(223) + u'e'
    out['k_upper'] = batches._stock_key(u'Kaffee STRASSE')
    out['k_sharp'] = batches._stock_key(sharp)
    batches.stock_deduct(sharp, 200.0)
    out['rows'] = unicode(
        [(r['bean'], r['grams'])
         for r in batches.stock_rows()])
    RESULT = out
"""

SNIPPET_INTERACT = """
    from roastery import core, batches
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
    out = {}
    s = fake_self()
    w([CALC + '/BlendTotalG', CALC + '/BlendName1',
       CALC + '/BlendPct1', CALC + '/BlendName2',
       CALC + '/BlendPct2', CALC + '/BlendName3',
       CALC + '/BlendPct3'],
      [300.0, 'Ethiopia Guji', 50.0, 'Brazil Cerrado',
       30.0, 'Colombia Huila', 20.0])
    w([ED], ['R44 House Blend'])
    batches.blend_editor_save(s)
    out['blend_saved'] = unicode(s.view.custom.blendNote)
    w([CALC + '/BlendTotalG', CALC + '/BlendPct1'],
      [999.0, 5.0])
    w([ED], ['  r44 house blend  '])
    batches.blend_editor_recall(s)
    vals = system.tag.readBlocking(
        [CALC + '/BlendTotalG', CALC + '/BlendPct1'])
    out['recalled'] = unicode([q.value for q in vals])
    w([batches.SELECTED_TAG], [9971])
    batches.roast_again(fake_self())
    keys = ['BatchNumber', 'BeanName', 'ChargeWeightG',
            'WeightOutG', 'Notes', 'CustomEvent2Name',
            'State']
    got = core.read_members(keys)
    out['workspace'] = unicode(
        dict((k, got[k]) for k in keys))
    vals = system.tag.readBlocking(
        [CALC + '/BlendTotalG', CALC + '/BlendPct1'])
    out['calc_after_again'] = unicode(
        [q.value for q in vals])
    out['ghost'] = unicode(system.tag.readBlocking(
        ['[default]Roastery/BackgroundLabel'])[0].value)
    w(['[default]Roastery/StockEditor/Name',
       '[default]Roastery/StockEditor/Grams'],
      ['R44 Template Bean', 1000.0])
    batches.stock_editor_set(fake_self())
    batches.stock_deduct(got['BeanName'],
                         got['ChargeWeightG'])
    out['stock'] = unicode(
        [(r['bean'], r['grams'])
         for r in batches.stock_rows()])
    RESULT = out
"""


def live_checks():
    r = run_snippet('blend289', SNIPPET_BLEND289)
    check('HUNT-289: a negative percent refuses the '
          'save and stores nothing',
          r.get('neg_note')
          == 'Blend percents must be between 0 and 100.'
          and r.get('rows_after_neg') == 0, r)
    check('HUNT-289: a percent over 100 refuses the '
          'save and stores nothing',
          r.get('over_note')
          == 'Blend percents must be between 0 and 100.'
          and r.get('rows_after_over') == 0, r)
    check('HUNT-289: an in-range blend still saves '
          'and deletes (control)',
          r.get('ok_note') == 'Blend saved: R44 Neg Probe.'
          and r.get('rows_after_ok') == 1
          and r.get('rows_after_delete') == 0, r)
    P.psql("INSERT INTO bean_stock (bean_name, stock_g) "
           "VALUES ('Twin Bean', 500), ('twin bean', 300)")
    P.psql("INSERT INTO blend_recipes (recipe_name, "
           "total_g) VALUES ('Twin Blend', 111), "
           "('twin blend', 222)")
    try:
        r = run_snippet('twins', SNIPPET_TWINS)
        check('HUNT-290: the deduction drains the '
              'exact named stock twin, not the sort '
              'first one',
              r.get('after_deduct')
              == "[(u'Twin Bean', 500.0), "
                 "(u'twin bean', 200.0)]"
              or ('500.0' in (r.get('after_deduct') or '')
                  and '200.0' in (r.get('after_deduct')
                                  or '')), r)
        check('HUNT-290: delete by exact name removes '
              'that stock twin',
              r.get('stock_note')
              == 'Removed Twin Bean from stock.'
              and 'twin bean' in (r.get('after_delete')
                                  or '')
              and 'Twin Bean' not in (
                  r.get('after_delete') or ''), r)
        check('HUNT-290: recall by exact name recalls '
              'that blend twin',
              r.get('recall_note')
              == 'Recalled blend: twin blend.'
              and r.get('recall_total') == '222.0', r)
        check('HUNT-290: delete by exact name removes '
              'that blend twin and leaves the other',
              r.get('blend_note')
              == 'Blend deleted: Twin Blend.'
              and r.get('recipes_left')
              # Round 58 expectation update: since
              # HUNT-418 the blend read returns the
              # recipe name as unicode text, so the
              # list repr carries the u'' prefix. The
              # pinned behavior is unchanged.
              == "[u'twin blend']", r)
    finally:
        P.psql('TRUNCATE bean_stock')
        P.psql('TRUNCATE blend_recipes')
    r = run_snippet('overflow291', SNIPPET_OVERFLOW291)
    # Round 102 (HUNT-842): the 100000 g house cap
    # refuses the huge set and add up front, so no
    # overflowing balance can be stored at all.
    check('HUNT-291: a huge set and add refuse at '
          'the house cap instead of faulting',
          r.get('set_note_ok') is False
          and 'at most 100000' in (r.get('add_note')
                                   or '')
          and r.get('after_add') == '[]'
          and r.get('after_delete') == '[]', r)
    P.psql("INSERT INTO bean_stock (bean_name, stock_g) "
           "VALUES ('Kaffee STRASSE', 500)")
    try:
        r = run_snippet('key292', SNIPPET_KEY292)
        check('HUNT-292: the two spellings of a sharp s '
              'name share one key',
              r.get('k_upper') == 'kaffee strasse'
              and r.get('k_sharp') == 'kaffee strasse', r)
        check('HUNT-292: a deduction under the sharp s '
              'spelling drains the stored row',
              '300.0' in (r.get('rows') or ''), r)
    finally:
        P.psql('TRUNCATE bean_stock')
    unstage_fixtures()
    doc = _template_doc(9971)
    _insert_doc(9971, doc, 'R44 Template Bean')
    _series(9971, [(0, 390.0), (60, 320.0), (120, 300.0)])
    try:
        r = run_snippet('interact', SNIPPET_INTERACT)
        ws = r.get('workspace') or ''
        check('interaction: blend recall restores the '
              'calculator, then Roast Again templates '
              'the fixture and leaves the blend alone',
              r.get('blend_saved')
              == 'Blend saved: R44 House Blend.'
              and '300.0' in (r.get('recalled') or '')
              and '50.0' in (r.get('recalled') or '')
              and 'R44 Template Bean' in ws
              and '9972' in ws
              and 'R44 Custom' in ws
              and r.get('calc_after_again')
              == '[300.0, 50.0]', r)
        check('interaction: the templated roast stages '
              'the ghost and its save weight deducts '
              'from the templated bean stock',
              r.get('ghost')
              == 'Batch 9971 - R44 Template Bean'
              and '800.0' in (r.get('stock') or ''), r)
    finally:
        unstage_fixtures()
    run_cleanup()


def _click(pg, name):
    btn = pg.locator('button').filter(has_text=name).first
    btn.scroll_into_view_if_needed(timeout=20000)
    btn.click(timeout=20000)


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

DOCK_JS = """
() => {
  const out = {};
  const all = [...document.querySelectorAll('button')]
    .filter(b => { const r = b.getBoundingClientRect();
      return r.width > 0 && r.height > 0
        && getComputedStyle(b).visibility !== 'hidden'; });
  for (const b of all) {
    const t = (b.textContent || '').trim();
    const r = b.getBoundingClientRect();
    const key = t + '|' + Math.round(r.y);
    if (!(key in out)) {
      out[key] = [Math.round(r.x), Math.round(r.y),
                  Math.round(r.width),
                  Math.round(r.height)];
    }
  }
  return out;
}
"""


def _dock_rects(dock, text):
    """Every visible button rect with this exact text,
    topmost first. The Roast page renders the action
    set twice (the in-flow controls card and the
    bottom dock), so a text can have several rects;
    the fix must hold for all of them."""
    hits = []
    for key, rect in dock.items():
        t, y = key.rsplit('|', 1)
        if t == text:
            hits.append((int(y), rect))
    hits.sort()
    return [rect for _, rect in hits]


def _xwh(rects):
    """The position independent part of a rect list:
    x, width and height per rect. The in-flow controls
    card can ride down when the summary event list
    gains the named slot's row (that list is data and
    the named event must appear in it), so the card's
    y is not part of the HUNT-293 contract; the sticky
    dock's y is, and is asserted separately."""
    return [(r[0], r[2], r[3]) for r in rects]


def _wait_dock(pg, text, want, timeout=25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        dock = pg.evaluate(DOCK_JS)
        if bool(_dock_rects(dock, text)) == want:
            return dock
        pg.wait_for_timeout(700)
    return pg.evaluate(DOCK_JS)


def ui_priority_checks():
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    try:
        with sync_playwright() as pw:
            P.write_tags([(TM, 'Dark')])
            for width in (360, 320):
                browser = pw.chromium.launch()
                ctx = browser.new_context(
                    viewport={'width': width, 'height': 900})
                pg = R5.open_page(ctx, '/')
                pg.wait_for_timeout(3500)
                idle = P.wait_until(
                    lambda: P.tag(B + '/State') == 'Idle',
                    30)
                check('workspace idle at the Dark %d '
                      'pass' % width, bool(idle),
                      P.tag(B + '/State'))
                g = pg.evaluate(PRIORITY_CARD_JS)
                check('HUNT-288 guard: no reserved band '
                      'and no title clip at Dark %d' % width,
                      g is not None
                      and g['cardY'] is not None
                      and g['cardY'] < 120
                      and g['clip'] is False
                      and all(p == 'absolute'
                              for p in g['positions']), g)
                check('HUNT-287 guard: no shipped or '
                      'leaked custom button text at '
                      'Dark %d' % width,
                      not any(t in ('Fan Boost', 'PRE TWO',
                                    'Slot Three')
                              for t in (g or {}).get(
                                  'btns', [])), g)
                _click(pg, 'Charge')
                P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Roasting', 20)
                _click(pg, 'Dry End')
                _wait_dock(pg, 'FC Start', True)
                _click(pg, 'FC Start')
                dock0 = _wait_dock(pg, 'FC End', True)
                base_fc = _dock_rects(dock0, 'FC End')
                base_drop = _dock_rects(dock0, 'Drop')
                check('HUNT-293: the FC stage dock is '
                      'up at Dark %d' % width,
                      bool(base_fc) and bool(base_drop)
                      and len(base_fc) == len(base_drop),
                      (base_fc, base_drop))
                P.write_tags([(B + '/CustomEvent3Name',
                               'R44 Slot Three')])
                dock1 = _wait_dock(pg, 'R44 Slot Three',
                                   True)
                cust = _dock_rects(dock1, 'R44 Slot Three')
                fc1 = _dock_rects(dock1, 'FC End')
                drop1 = _dock_rects(dock1, 'Drop')
                check('HUNT-293: naming a slot adds the '
                      'custom on its own row and the '
                      'fixed buttons keep their size '
                      'and dock position at Dark %d'
                      % width,
                      len(cust) == len(base_fc)
                      and _xwh(fc1) == _xwh(base_fc)
                      and _xwh(drop1) == _xwh(base_drop)
                      and fc1[-1][1] == base_fc[-1][1]
                      and drop1[-1][1] == base_drop[-1][1]
                      and all(c[1] > f[1] for c, f
                              in zip(cust, fc1)),
                      (base_fc, base_drop, cust, fc1,
                       drop1))
                pg.screenshot(path=os.path.join(
                    SHOTS,
                    'r44-dock-named-dark-%d.png' % width))
                P.write_tags([(B + '/CustomEvent3Name',
                               '')])
                dock2 = _wait_dock(pg, 'R44 Slot Three',
                                   False)
                check('HUNT-293: clearing the name '
                      'restores the fixed rects at '
                      'Dark %d' % width,
                      _dock_rects(dock2, 'FC End') == base_fc
                      and _dock_rects(dock2, 'Drop')
                      == base_drop,
                      (_dock_rects(dock2, 'FC End'),
                       _dock_rects(dock2, 'Drop'), base_fc,
                       base_drop))
                _click(pg, 'FC End')
                _wait_dock(pg, 'Drop', True)
                _click(pg, 'Drop')
                P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Dropped', 20)
                _click(pg, 'Finish')
                P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Complete', 20)
                _click(pg, 'Reset')
                # HUNT-472 (round 67): discard the
                # unsaved roast Reset refused.
                if not P.wait_until(
                        lambda: P.tag(B + '/State')
                        == 'Idle', 6):
                    _click(pg, 'Discard Unsaved')
                P.wait_until(
                    lambda: P.tag(B + '/State') == 'Idle',
                    20)
                browser.close()
    finally:
        P.write_tags([(TM, 'System'),
                      (B + '/CustomEvent3Name', ''),
                      (B + '/BeanName', 'Ethiopia Guji')])
        run_cleanup()


def ui_hunt294_checks():
    """HUNT-294: with a playback prompt active on the
    desktop layout, the prompt strip's Dismiss must
    not cover the New Roast button (before the fix it
    sat exactly on the button's click point and the
    battery's v4 New Roast click died on it). The
    playback members are written directly; the
    playback evaluator only touches them while
    Roasting, so the staged prompt holds at Idle."""
    from playwright.sync_api import sync_playwright
    P.write_tags([(B + '/PlaybackText',
                   'Background: Fan 6'),
                  (B + '/PlaybackActive', True)])
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 1600, 'height': 900})
            pg = R5.open_page(ctx, '/')
            pg.wait_for_timeout(4000)
            out = None
            t0 = time.time()
            while time.time() - t0 < 25:
                out = pg.evaluate(HUNT294_JS)
                if out and out.get('dismiss') \
                        and out.get('newRoast'):
                    break
                pg.wait_for_timeout(700)
            d = (out or {}).get('dismiss')
            nr = (out or {}).get('newRoast')
            overlap = bool(
                d and nr
                and d[0] < nr[0] + nr[2]
                and nr[0] < d[0] + d[2]
                and d[1] < nr[1] + nr[3]
                and nr[1] < d[1] + d[3])
            check('HUNT-294: the active prompt Dismiss '
                  'does not overlap New Roast on '
                  'desktop',
                  bool(d) and bool(nr) and not overlap,
                  out)
            check('HUNT-294: the New Roast click point '
                  'hits New Roast, not the prompt',
                  bool((out or {}).get('hitOk')), out)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r44-prompt-desktop-1600.png'))
            browser.close()
    finally:
        P.write_tags([(B + '/PlaybackText', ''),
                      (B + '/PlaybackActive', False)])
        run_cleanup()


HUNT294_JS = """
() => {
  const all = [...document.querySelectorAll('*')];
  const dis = all.find(e => e.children.length === 0
    && (e.textContent || '').trim() === 'Dismiss');
  let d = null;
  if (dis) {
    let el = dis;
    for (let i = 0; i < 5 && el; i++) {
      const r = el.getBoundingClientRect();
      if (r.width > 30 && r.height > 10) {
        d = [Math.round(r.x), Math.round(r.y),
             Math.round(r.width), Math.round(r.height)];
        break;
      }
      el = el.parentElement;
    }
  }
  const btn = [...document.querySelectorAll('button')]
    .find(b => (b.textContent || '').trim()
      === 'New Roast'
      && b.getBoundingClientRect().width > 0);
  let nr = null, hitOk = false;
  if (btn) {
    const r = btn.getBoundingClientRect();
    nr = [Math.round(r.x), Math.round(r.y),
          Math.round(r.width), Math.round(r.height)];
    const hit = document.elementFromPoint(
      r.x + r.width / 2, r.y + r.height / 2);
    hitOk = !!hit && (hit === btn || btn.contains(hit));
  }
  return {dismiss: d, newRoast: nr, hitOk: hitOk};
}
"""


def ui_checks():
    """The round's interaction through the real UI
    (Hunter B's flow): stock set for the fixture bean,
    Roast Again on the fixture, drive the templated
    roast, Save Batch at Complete, and the stock card
    math lands exactly."""
    from playwright.sync_api import sync_playwright
    unstage_fixtures()
    doc = _template_doc(9971)
    _insert_doc(9971, doc, 'R44 Template Bean')
    _series(9971, [(0, 390.0), (60, 320.0), (120, 300.0)])
    run_snippet('uisetup',
                "    from roastery import batches\n"
                "    class C(object):\n"
                "        pass\n"
                "    s = C()\n"
                "    s.view = C()\n"
                "    s.view.custom = C()\n"
                "    w = system.tag.writeBlocking\n"
                "    w(['[default]Roastery/StockEditor"
                "/Name', '[default]Roastery/StockEditor"
                "/Grams'], ['R44 Template Bean', 1000.0])\n"
                "    batches.stock_editor_set(s)\n"
                "    w([batches.SELECTED_TAG], [9971])\n"
                "    batches.roast_again(s)\n"
                "    RESULT = 'staged'\n")
    try:
        with sync_playwright() as pw:
            P.write_tags([(TM, 'Dark')])
            browser = pw.chromium.launch()
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/')
            pg.wait_for_timeout(3500)
            _click(pg, 'Charge')
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Roasting',
                20)
            _click(pg, 'Dry End')
            _wait_dock(pg, 'FC Start', True)
            _click(pg, 'FC Start')
            _wait_dock(pg, 'Drop', True)
            _click(pg, 'Drop')
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Dropped',
                20)
            _click(pg, 'Finish')
            P.wait_until(
                lambda: P.tag(B + '/State') == 'Complete',
                20)
            save = pg.locator('button').filter(
                has_text='Save Batch').first
            save.scroll_into_view_if_needed(timeout=20000)
            save.click(timeout=20000)
            P.wait_until(
                lambda: (P.psql(
                    "SELECT count(*) FROM batches WHERE "
                    "batch_number = 9972") or '').strip()
                == '1', 25)
            grams = (P.psql(
                "SELECT stock_g FROM bean_stock WHERE "
                "bean_name = 'R44 Template Bean'")
                or '').strip()
            check('interaction: saving the templated '
                  'roast deducts its 200 g charge from '
                  'the fixture bean stock',
                  grams == '800', grams)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r44-saved-dark-360.png'))
            browser.close()
    finally:
        P.write_tags([(TM, 'System'), (SEL, 1042),
                      (B + '/BeanName', 'Ethiopia Guji')])
        unstage_fixtures()
        run_cleanup()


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
          and P.tag(B + '/ChargeWeightG') == 200.0
          and P.tag(B + '/TargetPlanJson') == ''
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
    ui_hunt294_checks()
    ui_checks()
    final_state_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
