"""Round 40 fresh hunt verification: HUNT-266 to HUNT-269.

HUNT-266 (core.second_grid): the grid built one row per
30 s with no span bound, and stage_detail (stored totalSec
and series extent) and compare_dataset (bucketed series
extent) feed it stored values, so a foreign .alog with a
glitch tail timestamp (timex 900000) imported with
totalSec 900000 and staged 30,001 grid rows; a 1e8 tail
would stage about 3.3 million rows and hang BatchDetail
and Compare. The grid now caps at GRID_SPAN_MAX_SEC =
7200 (the HUNT-129 editor ceiling): a junk extent costs
the tail past two hours, never the page.

HUNT-267 (batches._update_submit): the bean name and drop
temp reached Batches/Update raw. _apply_form syncs
doc['beanName'] from the stored metadata verbatim and
doc['dropTempF'] keeps its stored value when the submit
does not touch the Drop event, so a list dropTempF raised
ClassCastException out of the handler (no editNote,
nothing saved) and a list bean name saved as its Python
repr in the bean_name column. Both params now read
through the module coercions and the Update is guarded
like _create_submit's Insert (HUNT-172).

HUNT-268 (core.shares_100): HUNT-250 fixed the under-100
handout but not the over case: when the durations sum to
slightly more than the total, the floors can already
exceed 100 and left goes negative, so [10.4, 10.4] of
20.0 returned [52, 52] (104) and [6, 6, 6] of 17.5
returned [34, 34, 34] (102) against the sum to 100
contract. Points now come back off in the reverse
remainder order. The fix is self-contained (math and
builtins only) because r10/r13/r14/r27 extract this
function by name into a bare namespace; the extraction
checks below pin that contract.

HUNT-269 (HudBar Phase tile, stylesheet): the Phase tile
is the HUD's one growing field, so its width followed
the widest label shown: "Development" measured 87px at
360px in Dark but "Second Crack" is wider, so at SC
Start the tile widened and the gear and probe buttons
shifted right for the rest of the roast. The tile now
carries roast-hud-phase and the advanced stylesheet
reserves 92px (border-box) on it, the HUNT-265 pattern;
the phase value's generic monospace advance varies with
the session's font fallback (hunt sessions measured the
Second Crack tile at 89px and at 92px), so the
reservation covers the widest measured rendering. Below
360 the reservation steps aside (the round 32 rules size
the tile from the 11px phase font, where Second Crack
already fits). The battery caught the first cut
overflowing the row at 360 in a wide font session
(365px of row in a 360px viewport, an inner scroller
on Roast, Compare and Detail), so the phone band
(max-width 599.98px) also tightens the HUD gaps and
side padding to the round 32 sub-360 values, winning
11px back, and max-width caps the tile at the
reservation. The UI checks below assert the tile and
gear boxes never change AND the HUD row never scrolls
sideways.

Run with wsvenv python from ~/workspace/ignition-lab.
"""
import ast
import json
import math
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
CSS = (PROJ + '/com.inductiveautomation.perspective'
       '/stylesheet/stylesheet.css')
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
FIXTURES = [9961, 9962, 9963]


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
    """Indent a flush-left snippet body (4 spaces per
    level) into the tab-indented form the scratch view's
    onStartup function body needs."""
    lines = body.strip('\n').splitlines()
    base = min((len(ln) - len(ln.lstrip(' '))
                for ln in lines if ln.strip()), default=0)
    out = []
    for ln in lines:
        n = max(0, len(ln) - len(ln.lstrip(' ')) - base)
        out.append('\t' * (1 + n // 4) + ln.lstrip(' '))
    return '\n'.join(out) + '\n'


def run_snippet(name, body):
    path = '/tmp/r40_%s.jy' % name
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


def extract_shares_100():
    """AST-extract shares_100 from the repo core into a
    bare namespace (math only), the r10/r13/r27 pattern:
    the HUNT-268 fix must not lean on module helpers."""
    tree = ast.parse(src(CORE))
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) \
                and n.name == 'shares_100':
            ns = {'math': math}
            exec(compile(ast.Module(body=[n],
                                    type_ignores=[]),
                         CORE, 'exec'), ns)
            return ns['shares_100']
    raise RuntimeError('shares_100 not found')


def static_checks():
    b = src(BATCHES)
    c = src(CORE)
    bd = src(BUILDER)
    css = src(CSS)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-266: grid span ceiling defined (%s)'
              % tag,
              'GRID_SPAN_MAX_SEC = 7200' in text
              and 'HUNT-266' in text)
        check('HUNT-266: second_grid clamps the top (%s)'
              % tag,
              'top = min(top, GRID_SPAN_MAX_SEC)' in text)
        check('HUNT-268: shares_100 downward correction '
              'present (%s)' % tag,
              'HUNT-268' in text
              and 'down = sorted(range(len(exact))' in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-267: update bean name coerced (%s)'
              % tag,
              "'bean_name': _text(doc.get('beanName'))"
              in text and 'HUNT-267' in text)
        check('HUNT-267: update drop temp coerced (%s)'
              % tag,
              "'drop_temp_f': float(_dtf)" in text
              and 'if core._finite(_dtf) else None' in text)
        check('HUNT-267: the raw update params are gone '
              '(%s)' % tag,
              "'bean_name': doc.get('beanName')," not in text
              and "'drop_temp_f': doc.get('dropTempF'),"
              not in text)
        check('HUNT-267: update guarded with a visible '
              'note (%s)' % tag,
              "'Save failed for batch %d.'" in text)
    for tag, text in (('stylesheet', css), ('builder', bd)):
        check('HUNT-269: the phase tile reservation is in '
              'the advanced stylesheet (%s)' % tag,
              '.psc-roast-hud-phase { min-width: 92px; '
              'max-width: 92px; }' in text
              and 'HUNT-269' in text)
        check('HUNT-269: the phone band wins the row '
              'space back (%s)' % tag,
              '@media (max-width: 599.98px)' in text
              and 'padding: 3px 2px !important' in text)
        check('HUNT-269: the reservation steps aside '
              'below 360 (%s)' % tag,
              '.psc-roast-hud-phase { min-width: 0; }'
              in text)
    check('HUNT-269: builder hud_view gives the Phase '
          'tile its own class',
          "classes='roast-hud-field roast-hud-phase'" in bd)
    hud = src(PROJ + '/com.inductiveautomation.perspective'
              '/views/Views/HudBar/view.json')
    check('HUNT-269: HudBar view Phase tile carries the '
          'class', 'roast-hud-field roast-hud-phase' in hud)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'com.inductiveautomation.perspective'
                '/views/Views/HudBar/view.json'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-1],
              src(os.path.join(PROJ, rel))
              == src(os.path.join(GW, rel)))
    # Extraction contract (round 27 lesson): shares_100
    # runs in a bare namespace with only math available.
    shares = extract_shares_100()
    check('HUNT-268: extracted shares_100 over case '
          '[10.4, 10.4] of 20 sums to 100',
          shares([10.4, 10.4], 20.0) == [50, 50],
          shares([10.4, 10.4], 20.0))
    got = shares([6, 6, 6], 17.5)
    check('HUNT-268: extracted shares_100 over case '
          '[6, 6, 6] of 17.5 sums to 100',
          sum(got) == 100 and max(got) - min(got) <= 1,
          got)
    check('HUNT-268: extracted shares_100 HUNT-63 '
          'control unchanged',
          shares([240, 180, 180], 600) == [40, 30, 30],
          shares([240, 180, 180], 600))
    check('HUNT-268: extracted shares_100 HUNT-250 '
          'under cases unchanged',
          shares([10, 10], 21) == [50, 50]
          and shares([10, 10, 0], 21) == [50, 50, 0],
          (shares([10, 10], 21), shares([10, 10, 0], 21)))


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


def stage_fixtures():
    """9961: clone of 1042 with totalSec 900000 and series
    points at t 0 and t 900000 (the foreign .alog glitch
    tail shape). 9962: clone whose metadata BeanName and
    document beanName are a list and whose dropTempF is a
    list with no drop event (the HUNT-267 kill shape).
    9963: the same editor shape with clean values (the
    control)."""
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)

    doc = json.loads(json.dumps(base))
    doc['batchNumber'] = 9961
    doc['totalSec'] = 900000
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data) SELECT"
           " 9961, roast_start, roast_end, bean_name,"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042" % payload)
    P.psql("INSERT INTO batch_series (batch_number,"
           " t_offset_sec, sample_ts, bean_temp_f) VALUES"
           " (9961, 0, now(), 392.0),"
           " (9961, 900000, now(), 420.0)")

    doc = json.loads(json.dumps(base))
    doc['batchNumber'] = 9962
    doc['beanName'] = ['Evil']
    doc['dropTempF'] = ['x']
    doc['metadata'] = dict(doc.get('metadata') or {})
    doc['metadata']['BeanName'] = ['Evil']
    ev = dict(doc.get('events') or {})
    ev['drop'] = None
    doc['events'] = ev
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data) SELECT"
           " 9962, roast_start, roast_end, bean_name,"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042" % payload)

    doc = json.loads(json.dumps(base))
    doc['batchNumber'] = 9963
    doc['beanName'] = 'Control Bean'
    doc['dropTempF'] = 410.0
    doc['metadata'] = dict(doc.get('metadata') or {})
    doc['metadata']['BeanName'] = 'Control Bean'
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data) SELECT"
           " 9963, roast_start, roast_end, bean_name,"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042" % payload)


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)


SNIPPET_LIVE = """
    from roastery import core, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:200],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    def grid_direct():
        rows = core.second_grid({}, ['bt'], 900000)
        return len(rows)
    def grid_placed():
        rows = core.second_grid(
            {'bt': {900000: 420.0}}, ['bt'], 0)
        return len(rows)
    def grid_control():
        rows = core.second_grid({}, ['bt'], 600)
        return len(rows)
    def compare_tail():
        res = batches.compare_dataset([('A', 9961)])
        return len(res[0])
    def detail_tail():
        batches.stage_detail(9961)
        ds = system.tag.readBlocking(
            [batches.DETAIL_DS])[0].value
        return ds.rowCount
    def update(n):
        system.tag.writeBlocking([batches.SELECTED_TAG],
                                 [n])
        s = fake_self()
        batches._update_submit(s, {})
        return s.view.custom.editNote
    attempt('grid_direct', grid_direct)
    attempt('grid_placed', grid_placed)
    attempt('grid_control', grid_control)
    attempt('compare_tail', compare_tail)
    attempt('detail_tail', detail_tail)
    attempt('shares_over1',
            lambda: core.shares_100([10.4, 10.4], 20.0))
    attempt('shares_over2',
            lambda: core.shares_100([6, 6, 6], 17.5))
    attempt('shares_ctrl',
            lambda: core.shares_100([240, 180, 180], 600))
    attempt('shares_under',
            lambda: core.shares_100([10, 10], 21))
    attempt('update_junk', lambda: update(9962))
    attempt('update_ctrl', lambda: update(9963))
    system.tag.writeBlocking([batches.SELECTED_TAG],
                             [1042])
    batches.stage_detail(1042)
    RESULT = out
"""


def live_checks():
    stage_fixtures()
    try:
        r = run_snippet('live', SNIPPET_LIVE)
        col_junk = P.psql(
            "SELECT bean_name || '|' || "
            "coalesce(drop_temp_f::text, 'NULL') "
            "FROM batches WHERE batch_number = 9962")
        col_ctrl = P.psql(
            "SELECT bean_name || '|' || "
            "coalesce(drop_temp_f::text, 'NULL') "
            "FROM batches WHERE batch_number = 9963")
        exp_drop = P.psql(
            "SELECT data->'events'->'drop'->>'tempF' "
            "FROM batches WHERE batch_number = 9963")
    finally:
        unstage_fixtures()
    check('HUNT-266: second_grid caps a 900000 s span at '
          '241 rows', r.get('grid_direct') == 'ok: 241',
          r.get('grid_direct'))
    check('HUNT-266: second_grid caps a placed tail '
          'sample at 241 rows',
          r.get('grid_placed') == 'ok: 241',
          r.get('grid_placed'))
    check('HUNT-266: a normal 600 s grid is unchanged '
          '(21 rows)', r.get('grid_control') == 'ok: 21',
          r.get('grid_control'))
    # HUNT-1026 (round 115): out-of-span samples cap at
    # 7200 s, so the glitch tail no longer stages.
    check('HUNT-266: compare_dataset on the glitch tail '
          'batch stages 2 rows',
          r.get('compare_tail') == 'ok: 2',
          r.get('compare_tail'))
    check('HUNT-266: stage_detail on the glitch tail '
          'batch stages a 7 row grid',
          r.get('detail_tail') == 'ok: 7',
          r.get('detail_tail'))
    check('HUNT-268: live shares_100 over case sums to '
          '100', r.get('shares_over1') == 'ok: [50, 50]',
          r.get('shares_over1'))
    got = r.get('shares_over2') or ''
    check('HUNT-268: live shares_100 [6, 6, 6] of 17.5 '
          'sums to 100', got.startswith('ok: [')
          and sum(int(x) for x in
                  got[5:].strip(']').split(',')) == 100,
          got)
    check('HUNT-268: live shares_100 control unchanged',
          r.get('shares_ctrl') == 'ok: [40, 30, 30]',
          r.get('shares_ctrl'))
    check('HUNT-268: live shares_100 under case '
          'unchanged', r.get('shares_under')
          == 'ok: [50, 50]', r.get('shares_under'))
    check('HUNT-267: the junk editor save completes with '
          'the saved note',
          r.get('update_junk') == 'ok: Saved batch 9962.',
          r.get('update_junk'))
    check('HUNT-267: the control editor save still '
          'saves', r.get('update_ctrl')
          == 'ok: Saved batch 9963.',
          r.get('update_ctrl'))
    check('HUNT-267: the junk save wrote no repr to the '
          'bean_name column and no drop temp',
          (col_junk or '').strip() == '|NULL', col_junk)
    # The control's drop temp is rewritten from its drop
    # event by _apply_events (the self-heal path), so the
    # expectation is the fixture's own stored event temp.
    _nm, _, _dv = (col_ctrl or '').strip().partition('|')
    try:
        _drop_ok = abs(float(_dv) - float(
            (exp_drop or '').strip())) < 1e-9
    except Exception:
        _drop_ok = False
    check('HUNT-267: the control save kept its bean name '
          'and drop temp',
          _nm == 'Control Bean' and _drop_ok,
          col_ctrl)


HUD_JS = """
() => {
  const hud = document.querySelector('.psc-roast-hud');
  if (!hud) return {kids: [], sw: 0, cw: 0};
  const kids = [...hud.children].map(el => {
    const r = el.getBoundingClientRect();
    return {cls: String(el.className).slice(0, 40),
      text: (el.textContent || '').trim().slice(0, 30),
      x: Math.round(r.x), w: Math.round(r.width)};
  });
  return {kids, sw: hud.scrollWidth, cw: hud.clientWidth};
}
"""


def _click(pg, name):
    btn = pg.locator('button').filter(has_text=name).first
    btn.scroll_into_view_if_needed(timeout=20000)
    btn.click(timeout=20000)


def ui_hud_checks():
    from playwright.sync_api import sync_playwright
    for theme, width in (('Dark', 360), ('Light', 360),
                         ('Dark', 320), ('Light', 320)):
        P.write_tags([(TM, theme)])
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                ctx = browser.new_context(
                    viewport={'width': width,
                              'height': 800})
                pg = R5.open_page(ctx, '/')
                pg.wait_for_timeout(2500)
                snaps = []
                texts = []
                widths = []
                _click(pg, 'Charge')
                P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Roasting', 30)
                pg.wait_for_timeout(1200)
                s = pg.evaluate(HUD_JS)
                snaps.append(s.get('kids'))
                widths.append((s.get('sw'), s.get('cw')))
                texts.append([k['text']
                                  for k in s.get('kids')])
                for label in ('Dry End', 'FC Start',
                              'FC End', 'SC Start',
                              'SC End'):
                    _click(pg, label)
                    pg.wait_for_timeout(1500)
                    s = pg.evaluate(HUD_JS)
                    snaps.append(s.get('kids'))
                    widths.append((s.get('sw'),
                                   s.get('cw')))
                    texts.append([k['text']
                                  for k in s.get('kids')])
                ok = all(len(s) >= 6 for s in snaps)
                check('HUNT-269: HUD measured at %s %dpx'
                      % (theme, width), ok, snaps[:1])
                if ok:
                    phase = [(s[4]['x'], s[4]['w'])
                             for s in snaps]
                    gear = [(s[5]['x'], s[5]['w'])
                            for s in snaps]
                    check('HUNT-269: the Phase tile box '
                          'never changes (%s %dpx)'
                          % (theme, width),
                          len(set(phase)) == 1, phase)
                    check('HUNT-269: the gear box never '
                          'changes (%s %dpx)'
                          % (theme, width),
                          len(set(gear)) == 1, gear)
                    flat = ' '.join(
                        t for snap in texts for t in snap)
                    check('HUNT-269: Second Crack was '
                          'reached (%s %dpx)'
                          % (theme, width),
                          'Second Crack' in flat, flat[:200])
                    check('HUNT-269: the HUD row never '
                          'scrolls sideways (%s %dpx)'
                          % (theme, width),
                          all(sw <= cw for sw, cw in widths),
                          widths)
                _click(pg, 'Drop')
                P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Dropped', 30)
                pg.wait_for_timeout(1000)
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
            P.write_tags([(TM, 'System')])
    paths = ['[default]Roastery/PressSlots/Slot%02d' % i
             for i in range(16)]
    api('POST', '/tags/write',
        body=json.dumps({'tagPaths': paths,
                         'values': [''] * 16}))
    time.sleep(2)
    P.psql('DELETE FROM batch_events WHERE '
           'batch_number = 1042')


def main():
    static_checks()
    button_rule_checks()
    live_checks()
    ui_hud_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
