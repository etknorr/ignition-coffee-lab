# -*- coding: utf-8 -*-
"""Polish round 47 fresh hunt suite.

Round 47 hunts the older surfaces (BatchDetail,
Compare, the .alog/CSV/HTML paths, Settings and the
Config popup) after several rounds on the newest
features. Five fixes:

HUNT-308: core.config_submit skipped a field whose
value coerce could not read (a mistyped harvest
year, a '1e999' infinity) in silence and still
announced 'Batch details saved.', so the field kept
its old value behind a success message. The dropped
fields are now named in the saved note and toast.

HUNT-309: the .alog round trip lost the variable
length target plan points and the custom stamps'
slot and kind (roastery_meta carried only name, t
and tempF), so Roast Again on a reimported batch
restamped customs in list order with no kind. Both
ride in roastery_meta now and restore on import.

HUNT-310: stage_detail and _compare_points filtered
only None, so an out of band series temp (a -500 F
glitch sample) staged verbatim into the detail
dataset and the compare overlay and became the
.alog export's turning point. Every series consumer
now applies _bt_reading: finite and inside the
HUNT-182 0 to 700 F band; the export's carried
arrays read out of band temps as the missing
marker (_carried_temp).

HUNT-311: _phase_analysis ordered events against
each other (HUNT-121) but never against charge, so
a stored dryEnd at -50 s fabricated a Maillard
phase spanning -50 to FC Start, and a non-positive
stored totalSec won over the curve extent fallback.
Event times clamp at charge; a non-positive total
reads as absent.

HUNT-312: the BatchDetail title wrapped an extreme
bean name without bound (a 500 character name took
some 25 lines at 320px and pushed every control
below the fold). The title composes roast-ellipsis
(the HUNT-150 treatment) and truncates on one line
with the sanctioned ellipsis pattern; the full name
stays in the metadata card on the same page. (This
reverses the round 33 wrap expectation for the
title only; the r33 suite's HUNT-230 check is
updated to match.)

Also guarded: the Compare extreme-name pair through
the real dropdowns (hunter B's round 47 gap: the
slots could not be set from the Roast page's
background picker; the Compare panel's own dropdowns
on the Log page are the path), builder sync, the
button rule, and the clean final state.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r5_detail_span as R5  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r47-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
BLENDED = '[default]Roastery/BlendEditor'
SCHEDED = '[default]Roastery/ScheduleEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
FIXTURES = [9947, 9951, 9952]
LONG_NAME = 'Ethiopia Guji Highlands Reserve Lot ' * 15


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
    path = '/tmp/r47_%s.jy' % name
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
    P.psql('TRUNCATE roast_schedule')


def run_cleanup():
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=300)
    P.write_tags([(B + '/BeanName', 'Ethiopia Guji'),
                  (B + '/ChargeWeightG', 200.0),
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
                  (SCHEDED + '/Bean', ''),
                  (SCHEDED + '/TargetG', 0.0),
                  (SCHEDED + '/Note', ''),
                  (B + '/HarvestYear', 2025),
                  (B + '/RoasterHeating', 0),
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


def _builder_literal(name):
    import ast
    tree = ast.parse(src(BUILDER))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return ast.literal_eval(node.value)
    return None


def static_checks():
    b = src(BATCHES)
    c = src(CORE)
    a = src(ARTISAN)
    for label, rel, text in (
            ('batches', 'ignition/script-python/roastery'
             '/batches/code.py', b),
            ('core', 'ignition/script-python/roastery/core'
             '/code.py', c),
            ('artisan', 'ignition/script-python/roastery'
             '/artisan/code.py', a)):
        check('gateway copy identical to the repo (%s)'
              % label, src(os.path.join(GW, rel)) == text)
    check('builder sync: CORE_CODE, BATCHES_CODE and '
          'ARTISAN_CODE',
          _builder_literal('BATCHES_CODE') == b
          and _builder_literal('CORE_CODE') == c
          and _builder_literal('ARTISAN_CODE') == a)
    check('HUNT-308 shape: config_submit names dropped '
          'fields', 'HUNT-308' in c and 'dropped.append(k)'
          in c and 'kept the previous setting' in c)
    check('HUNT-309 shape: roastery_meta carries slot, '
          'kind and targetPoints both ways',
          a.count('HUNT-309') >= 3 and "'targetPoints'" in a
          and "_ce['slot']" in a and "_ce['kind']" in a)
    check('HUNT-310 shape: _bt_reading gates the series '
          'consumers and _carried_temp the export',
          'def _bt_reading' in b and '_bt_reading(bt)' in b
          and 'def _carried_temp' in a)
    check('HUNT-311/512 shape: phase analysis reads '
          'negative event times as unstamped',
          'HUNT-311' in b and 'HUNT-512' in b
          and 'dry_t = None' in b)
    view = src(PROJ + '/com.inductiveautomation.'
               'perspective/views/Views/BatchDetail/view.json')
    css = src(PROJ + '/com.inductiveautomation.'
              'perspective/stylesheet/stylesheet.css')
    check('HUNT-312 shape: the detail title composes '
          'roast-ellipsis and the stylesheet carries '
          'its span rule',
          'roast-title-sm roast-ellipsis' in view
          and '.psc-roast-ellipsis > span' in css
          and 'HUNT-312' in css)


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


SNIPPET_CONFIG = """
    from roastery import core
    class NS(object):
        pass
    def fake():
        s = NS()
        s.view = NS()
        s.view.custom = NS()
        return s
    B = '[default]Roastery/CurrentBatch'
    def rd(p):
        return system.tag.readBlocking([p])[0].value
    out = {}
    s = fake()
    core.config_submit(s, {'HarvestYear': 'not-a-year',
        'BeanName': 'CfgProbeBean', 'ChargeWeightG': '250'})
    out['bad_saved'] = unicode(s.view.custom.formSaved)
    out['bad_hy'] = rd(B + '/HarvestYear')
    out['bad_bean'] = rd(B + '/BeanName')
    out['bad_cw'] = rd(B + '/ChargeWeightG')
    s = fake()
    core.config_submit(s, {'HarvestYear': '1e999'})
    out['huge_saved'] = unicode(s.view.custom.formSaved)
    out['huge_hy'] = rd(B + '/HarvestYear')
    s = fake()
    core.config_submit(s, {'BeanName': 'CfgProbeBean'})
    out['clean_saved'] = unicode(s.view.custom.formSaved)
    system.tag.writeBlocking(
        [B + '/BeanName', B + '/ChargeWeightG',
         B + '/HarvestYear'],
        ['Ethiopia Guji', 200.0, 2025])
    RESULT = out
"""

SNIPPET_ROUNDTRIP = """
    from roastery import artisan, batches
    out = {}
    fn, txt = artisan.build_alog_text(9951)
    p = artisan.parse_alog(txt)
    meta = p.get('roastery_meta') or {}
    out['meta_points'] = meta.get('targetPoints')
    out['meta_customs'] = meta.get('customEvents')
    batches.delete_batch(9951)
    n2, msg = artisan.import_profile(p, fn)
    d = batches.get_batch(n2)['document']
    out['n2'] = n2
    out['points'] = (d.get('target') or {}).get('points')
    out['customs'] = (d.get('events') or {}).get('custom')
    batches.delete_batch(n2)
    RESULT = out
"""

SNIPPET_BAND = """
    from roastery import artisan, batches
    out = {}
    out['compare_points'] = batches._compare_points(9952)
    batches.stage_detail(9952)
    ds = system.tag.readBlocking(
        ['[default]Roastery/DetailDS'])[0].value
    vals = []
    for i in range(ds.rowCount):
        v = ds.getValueAt(i, 'bt')
        if v is not None:
            vals.append(float(v))
    out['detail_bt'] = sorted(set(vals))
    pts, rors = batches._detail_points()
    out['analyzer_points'] = pts
    fn, txt = artisan.build_alog_text(9952)
    p = artisan.parse_alog(txt)
    out['temp2'] = p.get('temp2')
    out['computed'] = p.get('computed')
    RESULT = out
"""

SNIPPET_PHASE = """
    from roastery import batches
    out = {}
    doc = {'batchNumber': 9953, 'beanName': 'NegEvents',
           'totalSec': -100,
           'events': {'charge': {'t': 0, 'tempF': 200},
                      'dryEnd': {'t': -50, 'tempF': 300},
                      'fcStart': {'t': 100, 'tempF': 380},
                      'drop': {'t': 50, 'tempF': 400}},
           'metadata': {}, 'phases': {}}
    rows, tp, extra = batches._phase_analysis(
        doc, [(0, 200.0), (60, 320.0), (120, 400.0)])
    out['neg_rows'] = rows
    doc2 = {'batchNumber': 9954, 'beanName': 'Normal',
            'totalSec': 630,
            'events': {'charge': {'t': 0, 'tempF': 200},
                       'dryEnd': {'t': 240, 'tempF': 300},
                       'fcStart': {'t': 510, 'tempF': 385},
                       'drop': {'t': 630, 'tempF': 415}},
            'metadata': {}, 'phases': {}}
    pts = [(t, 200.0 + t * 0.34) for t in range(0, 631, 30)]
    rows2, tp2, extra2 = batches._phase_analysis(doc2, pts)
    out['ok_rows'] = rows2
    RESULT = out
"""


def plant_fixtures():
    unstage_fixtures()
    # 9951: the round trip batch. Event temps sit on
    # its curve; the plan carries a mid point at 120 s
    # that is not an event; two customs with slot/kind.
    doc = {
        'batchNumber': 9951, 'beanName': 'Round Trip Bean',
        'totalSec': 630,
        'events': {
            'charge': {'t': 0, 'tempF': 200},
            'dryEnd': {'t': 240, 'tempF': 300},
            'fcStart': {'t': 510, 'tempF': 385},
            'drop': {'t': 630, 'tempF': 415},
            'custom': [
                {'name': 'Boost', 't': 120, 'tempF': 250,
                 'slot': 3, 'kind': 'fan'},
                {'name': 'Rest', 't': 400, 'tempF': 360,
                 'slot': 1, 'kind': 'heat'}]},
        'metadata': {'ChargeWeightG': 200,
                     'WeightOutG': 170},
        'target': {'chargeTempF': 200, 'dryEndSec': 240,
                   'dryEndTempF': 300, 'fcSec': 510,
                   'fcTempF': 385, 'dropSec': 630,
                   'dropTempF': 415,
                   'points': [[0, 200], [120, 260],
                              [240, 300], [510, 385],
                              [630, 415]]},
        'phases': {}}
    P.psql("INSERT INTO batches (batch_number, bean_name,"
           " data) VALUES (9951, 'Round Trip Bean', '%s')"
           % json.dumps(doc).replace("'", "''"))
    curve = [(0, 200), (60, 225), (120, 250), (180, 275),
             (240, 300), (300, 325), (360, 350), (420, 368),
             (480, 380), (510, 385), (540, 392), (600, 405),
             (630, 415)]
    P.psql('INSERT INTO batch_series (batch_number,'
           ' t_offset_sec, bean_temp_f, rate_of_rise_f)'
           ' VALUES ' + ', '.join(
               '(%d, %d, %s, 10)' % (9951, t, v)
               for t, v in curve))
    # 9952: the glitch series (the HUNT-310 family).
    doc2 = {'batchNumber': 9952, 'beanName': 'Glitch',
            'totalSec': 600, 'events': {}, 'metadata': {},
            'phases': {}}
    P.psql("INSERT INTO batches (batch_number, bean_name,"
           " data) VALUES (9952, 'Glitch', '%s')"
           % json.dumps(doc2).replace("'", "''"))
    P.psql("INSERT INTO batch_series (batch_number,"
           " t_offset_sec, bean_temp_f, rate_of_rise_f)"
           " VALUES (9952, 0, 200, 10),"
           " (9952, 60, 'Infinity', 10),"
           " (9952, 120, 'NaN', 10),"
           " (9952, 180, 300, 10),"
           " (9952, 240, -500, 10),"
           " (9952, 300, 10000, 10),"
           " (9952, 360, 320, 10)")
    # 9947: batch 1042's document under the extreme
    # name, with its series (the HUNT-312 UI fixture).
    raw = P.psql('SELECT data::text FROM batches WHERE'
                 ' batch_number = 1042')
    base = json.loads(raw)
    base['batchNumber'] = 9947
    base['beanName'] = LONG_NAME.strip()
    P.psql("INSERT INTO batches (batch_number, bean_name,"
           " data) VALUES (9947, '%s', '%s')"
           % (LONG_NAME.strip()[:60].replace("'", "''"),
              json.dumps(base).replace("'", "''")))
    P.psql('INSERT INTO batch_series (batch_number,'
           ' t_offset_sec, bean_temp_f, rate_of_rise_f,'
           ' fan_level, heat_level) SELECT 9947,'
           ' t_offset_sec, bean_temp_f, rate_of_rise_f,'
           ' fan_level, heat_level FROM batch_series'
           ' WHERE batch_number = 1042')


def live_checks():
    plant_fixtures()
    r = run_snippet('config', SNIPPET_CONFIG)
    check('HUNT-308: an un-coercible field is named in '
          'the saved note, not hidden behind success',
          # Round 53 (HUNT-371): the dropped field is
          # named by its form label now, not the
          # member name.
          'Harvest year' in r['bad_saved']
          and 'kept the previous setting' in r['bad_saved'],
          r)
    check('HUNT-308: the readable fields still saved '
          'and the dropped field kept its old value',
          r['bad_hy'] == 2025
          and r['bad_bean'] == 'CfgProbeBean'
          and r['bad_cw'] == 250.0, r)
    check('HUNT-308: a 1e999 harvest year is named as '
          'dropped too',
          'Harvest year' in r['huge_saved']
          and r['huge_hy'] == 2025, r)
    check('HUNT-308: a clean submit keeps the plain '
          'success note',
          r['clean_saved'] == 'Batch details saved.', r)
    run_cleanup()

    r = run_snippet('roundtrip', SNIPPET_ROUNDTRIP)
    mp = r['meta_points'] or []
    check('HUNT-309: the export carries the variable '
          'plan points in roastery_meta',
          [list(p) for p in mp] == [[0.0, 200.0],
                                    [120.0, 260.0],
                                    [240.0, 300.0],
                                    [510.0, 385.0],
                                    [630.0, 415.0]], r)
    mc = dict((c['name'], c) for c in (r['meta_customs']
                                      or []))
    check('HUNT-309: the export carries each custom '
          "stamp's slot and kind",
          mc.get('Boost', {}).get('slot') == 3
          and mc.get('Boost', {}).get('kind') == 'fan'
          and mc.get('Rest', {}).get('slot') == 1
          and mc.get('Rest', {}).get('kind') == 'heat', r)
    check('HUNT-309: the reimported batch restores '
          'the plan points on its target',
          [list(p) for p in (r['points'] or [])]
          == [[0.0, 200.0], [120.0, 260.0], [240.0, 300.0],
              [510.0, 385.0], [630.0, 415.0]], r)
    rc = dict((c['name'], c) for c in (r['customs'] or []))
    check('HUNT-309: the reimported customs keep their '
          'own slots and kinds',
          rc.get('Boost', {}).get('slot') == 3
          and rc.get('Boost', {}).get('kind') == 'fan'
          and rc.get('Rest', {}).get('slot') == 1
          and rc.get('Rest', {}).get('kind') == 'heat', r)

    r = run_snippet('band', SNIPPET_BAND)
    check('HUNT-310: compare points drop the glitch '
          'samples and keep the real ones',
          [list(p) for p in r['compare_points']]
          == [[0.0, 200.0], [180.0, 300.0], [360.0, 320.0]],
          r)
    check('HUNT-310: the staged detail dataset holds '
          'only in-band temps',
          r['detail_bt'] == [200.0, 300.0, 320.0], r)
    check('HUNT-310: the analyzer points match',
          [list(p) for p in r['analyzer_points']]
          == [[0.0, 200.0], [180.0, 300.0], [360.0, 320.0]],
          r)
    t2 = [v for v in (r['temp2'] or [])
          if v is not None and v != -1.0]
    check('HUNT-310: the exported curve holds only '
          'in-band temps',
          t2 and all(0.0 <= v <= 700.0 for v in t2), r)
    comp = r['computed'] or {}
    check('HUNT-310: the export turning point is the '
          'real minimum, not the glitch',
          comp.get('TP_BT') == 200.0, comp)

    r = run_snippet('phase', SNIPPET_PHASE)
    neg = dict((row[0], row) for row in r['neg_rows'])
    # HUNT-512 (polish round 74) supersedes the clamp:
    # a negative Dry End reads as unstamped, so with
    # FC Start stamped Dry and Mai are absent (the
    # HUNT-508 convention) instead of a Maillard row
    # fabricated from charge. FC Start at 100 clamps
    # to the 50 s Drop, so Development is zero length
    # and only the Cool row survives.
    check('HUNT-311/512: negative Dry End fabricates '
          'no Maillard row',
          'Maillard' not in neg
          and 'Drying' not in neg
          and all(row[1] != '01:40' for row in r['neg_rows']),
          r['neg_rows'])
    check('HUNT-311/512: only the Cool row survives '
          'the corrupt event set',
          list(neg) == ['Cool']
          and neg['Cool'][1] == '01:10', r['neg_rows'])
    ok = dict((row[0], row) for row in r['ok_rows'])
    shares = sum(int(row[2].rstrip('%'))
                 for row in r['ok_rows']
                 if row[2].endswith('%'))
    check('HUNT-311 regression: a normal batch keeps '
          'its phase rows and shares',
          ok['Drying'][1] == '04:00'
          and ok['Maillard'][1] == '04:30'
          and ok['Development'][1] == '02:00'
          and shares == 100, r['ok_rows'])
    unstage_fixtures()
    run_cleanup()


_TITLE_JS = """
() => {
  let leaf = null;
  document.querySelectorAll('*').forEach(el => {
    if (el.children.length === 0 &&
        (el.textContent || '').trim()
            .startsWith('Batch 9947 -')) {
      leaf = el;
    }
  });
  if (!leaf) return {found: false};
  const cs = getComputedStyle(leaf);
  const r = leaf.getBoundingClientRect();
  const btns = [...document.querySelectorAll('button')]
    .filter(x => (x.textContent || '').trim()
      === 'Use as Ghost');
  const gr = btns.length
    ? btns[0].getBoundingClientRect() : null;
  return {found: true, to: cs.textOverflow,
          ov: cs.overflow, h: r.height,
          sw: leaf.scrollWidth, cw: leaf.clientWidth,
          docW: document.documentElement.scrollWidth,
          vw: window.innerWidth,
          ghostTop: gr ? gr.top : -1,
          vh: window.innerHeight};
}
"""

_CAPTION_JS = """
() => {
  let leaf = null;
  document.querySelectorAll('*').forEach(el => {
    if (el.children.length === 0 &&
        (el.textContent || '').includes('Aligned on')) {
      leaf = el;
    }
  });
  if (!leaf) return {found: false};
  const cs = getComputedStyle(leaf);
  let card = leaf;
  while (card && !(typeof card.className === 'string' &&
        card.className.includes('psc-roast-card'))) {
    card = card.parentElement;
  }
  return {found: true, sw: leaf.scrollWidth,
          cw: leaf.clientWidth,
          ow: cs.overflowWrap,
          cardSw: card ? card.scrollWidth : -1,
          cardCw: card ? card.clientWidth : -1,
          docW: document.documentElement.scrollWidth,
          vw: window.innerWidth};
}
"""


def ui_checks():
    """HUNT-312 live proof (the detail title with the
    525 character name at 320 dark and 360 light: one
    line, sanctioned ellipsis, the header buttons in
    the first screen) and the Compare extreme pair
    through the panel's own dropdowns at 360 dark."""
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    plant_fixtures()
    try:
        with sync_playwright() as pw:
            for theme, width in (('Dark', 320),
                                 ('Light', 360)):
                P.write_tags([(TM, theme)])
                browser = R5.launch(pw)
                ctx = browser.new_context(
                    viewport={'width': width, 'height': 900},
                    timezone_id='America/Denver')
                try:
                    R5.stage_one(9947)
                    pg = R5.open_page(ctx, '/log/detail')
                    pg.wait_for_timeout(2500)
                    t = pg.evaluate(_TITLE_JS)
                    check('HUNT-312 %s %d: the detail '
                          'title is staged'
                          % (theme, width), t.get('found'), t)
                    if t.get('found'):
                        check('HUNT-312 %s %d: the title '
                              'truncates on one line with '
                              'the sanctioned ellipsis'
                              % (theme, width),
                              t['to'] == 'ellipsis'
                              and t['ov'] == 'hidden'
                              and t['h'] <= 34
                              and t['sw'] > t['cw'], t)
                        check('HUNT-312 %s %d: the header '
                              'buttons are in the first '
                              'screen and the page does '
                              'not overflow'
                              % (theme, width),
                              0 <= t['ghostTop'] < t['vh']
                              and t['docW'] <= t['vw'], t)
                    pg.screenshot(
                        path=os.path.join(
                            SHOTS, 'r47-title-%s-%d.png'
                            % (theme.lower(), width)),
                        timeout=60000)
                finally:
                    ctx.close()
                    browser.close()
            # Compare: the extreme pair through the
            # Compare panel's own dropdowns (the round
            # 47 hunter B gap).
            P.write_tags([(TM, 'Dark')])
            browser = R5.launch(pw)
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 900},
                timezone_id='America/Denver')
            try:
                pg = R5.open_page(ctx, '/log')
                pg.wait_for_timeout(2500)
                dds = pg.locator(
                    '[data-component="ia.input.dropdown"]')
                idxs = []
                for i in range(dds.count()):
                    if 'Batch' in dds.nth(i).inner_text():
                        idxs.append(i)
                check('Compare: two batch dropdowns found',
                      len(idxs) >= 2, idxs)
                if len(idxs) >= 2:
                    for pos, num in ((0, '9947'),
                                     (1, '1042')):
                        dds.nth(idxs[pos]).click(
                            timeout=15000)
                        pg.wait_for_timeout(800)
                        pg.locator(
                            'a.iaDropdownCommon_option',
                            has_text=num).first.click(
                            timeout=15000)
                        pg.wait_for_timeout(800)
                    pg.get_by_role(
                        'button', name='Compare',
                        exact=True).first.click(timeout=15000)
                    m = {}
                    ok = False
                    for _ in range(20):
                        pg.wait_for_timeout(1000)
                        m = pg.evaluate(_CAPTION_JS)
                        if m.get('found'):
                            ok = True
                            break
                    check('Compare: the caption builds for '
                          'the extreme pair', ok, m)
                    if ok:
                        check('Compare: the caption wraps '
                              'in its card, no page overflow',
                              m['sw'] <= m['cw'] + 1
                              and m['cardSw'] <= m['cardCw'] + 1
                              and m['docW'] <= m['vw'], m)
                    pg.screenshot(
                        path=os.path.join(
                            SHOTS, 'r47-compare-dark-360.png'),
                        timeout=60000)
            finally:
                ctx.close()
                browser.close()
    finally:
        P.write_tags([(TM, 'System')])
        R5.stage_one(1042)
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
             'blend_recipes'),
            ('schedule', 'SELECT count(*) FROM '
             'roast_schedule')):
        counts[label] = (P.psql(q) or '').strip()
    check('final state: 7 batches, 101 series, 0 '
          'events, stock, blends and schedule empty',
          counts == {'batches': '7', 'series': '101',
                     'events': '0', 'stock': '0',
                     'blends': '0', 'schedule': '0'},
          counts)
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
          and P.tag(B + '/HarvestYear') == 2025
          and P.tag(B + '/RoasterHeating') == 0
          and P.tag(B + '/TargetPlanJson') == ''
          and P.tag('[default]Roastery/BackgroundLabel')
          == '',
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(SEL), P.tag(TM), P.tag(B + '/BeanName'),
           P.tag('[default]Roastery/BackgroundLabel')))
    check('final state: calculator, editors at '
          'defaults including ScheduleEditor',
          P.tag(CALC + '/BlendTotalG') == 200.0
          and P.tag(CALC + '/BlendPct1') == 50.0
          and P.tag(CALC + '/BlendPct2') == 50.0
          and P.tag(CALC + '/BlendPct3') == 0.0
          and P.tag(CALC + '/BlendName1') == ''
          and P.tag(BLENDED + '/Name') == ''
          and P.tag(STOCKED + '/Name') == ''
          and P.tag(STOCKED + '/Grams') == 0.0
          and P.tag(SCHEDED + '/Bean') == ''
          and P.tag(SCHEDED + '/TargetG') == 0.0
          and P.tag(SCHEDED + '/Note') == '',
          (P.tag(CALC + '/BlendTotalG'),
           P.tag(BLENDED + '/Name'),
           P.tag(STOCKED + '/Name'),
           P.tag(SCHEDED + '/Bean'),
           P.tag(SCHEDED + '/TargetG')))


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
