# -*- coding: utf-8 -*-
"""Polish round 46 fresh hunt suite.

Round 46 is the testing side of the alternation: no
new feature. Two hunters swept the newest features
in combination (roast schedule lite from round 45
against Roast Again, stock deduction and blend
recipes; corrupt and extreme stored schedule rows;
the schedule card at 360 and 320 in both themes
with 13 rows and long names; the movement audit).
Neither found a confirmed defect. The one fix:

HUNT-307: the stock and schedule editor notes
announced their amounts with %.0f, so a fractional
entry read rounded ('Stock set: X at 200 g' for
199.6 g, 'Scheduled: X at 0 g' for 0.001 g) while
the stored value stayed exact. The notes now state
the amount the way it was entered, through
_g_label.

Recorded, not fixed (see the round 46 docs):
roasting a second schedule row while a first row's
template is still staged and unsaved leaves the
first row marked done (the untaken-number template
semantics New Roast and Roast Again already have);
the editor fields keep their typed values after an
add (the established pattern on both editors,
duplicates allowed by design); the tag layer drops
NaN writes to the editor tags silently (platform
behavior, the library guards are sound).

Checks: the HUNT-307 note proofs live, the schedule
interaction chain as regression guards (roast,
save, deduct exactly once, already-saved guard,
done-row and live-roast refusals, Roast Again from
a schedule-created batch), corrupt stored schedule
rows, the schedule card grid fit at 360 dark and
320 light through the real UI, builder sync, the
button rule guard, and the clean final state.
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
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r46-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
BLENDED = '[default]Roastery/BlendEditor'
SCHEDED = '[default]Roastery/ScheduleEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
FIXTURES = [1049]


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
    path = '/tmp/r46_%s.jy' % name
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
    check('gateway copy identical to the repo for the '
          'round 46 library file',
          src(os.path.join(
              GW, 'ignition/script-python/roastery/batches'
              '/code.py')) == b)
    check('builder sync: BATCHES_CODE and CORE_CODE',
          _builder_literal('BATCHES_CODE') == b
          and _builder_literal('CORE_CODE') == c)
    check('HUNT-307 shape: _g_label formats the editor '
          'notes',
          'def _g_label' in b and 'HUNT-307' in b
          and "'Scheduled: %s at %s g.'" in b
          and "'Stock set: %s at %s g.'" in b
          and "'Added %s g to %s.'" in b
          and "'at %.0f g.'" not in b
          and "'Added %.0f g" not in b)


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


SNIPPET_NOTES = """
    from roastery import batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    w = system.tag.writeBlocking
    ED = '[default]Roastery/ScheduleEditor'
    SE = '[default]Roastery/StockEditor'
    out = {}
    s = fake_self()
    w([ED + '/Bean', ED + '/TargetG', ED + '/Note'],
      ['Note Bean', 199.6, ''])
    batches.schedule_editor_add(s)
    out['sched_frac'] = unicode(s.view.custom.schedNote)
    rows = [r for r in batches.schedule_rows()
            if r['bean'] == 'Note Bean']
    out['stored_target'] = rows[0]['target']
    w([ED + '/TargetG'], [0.001])
    batches.schedule_editor_add(s)
    out['sched_tiny'] = unicode(s.view.custom.schedNote)
    w([ED + '/TargetG'], [250.0])
    batches.schedule_editor_add(s)
    out['sched_whole'] = unicode(s.view.custom.schedNote)
    for r in batches.schedule_rows():
        s.view.custom.schedSelId = r['id']
        batches.schedule_delete(s)
    out['sched_rows'] = len(batches.schedule_rows())
    w([SE + '/Name', SE + '/Grams'], ['Note Bean', 199.6])
    batches.stock_editor_set(s)
    out['stock_set'] = unicode(s.view.custom.stockNote)
    w([SE + '/Grams'], [0.5])
    batches.stock_editor_add(s)
    out['stock_add'] = unicode(s.view.custom.stockNote)
    srows = [r for r in batches.stock_rows()
             if r['bean'] == 'Note Bean']
    out['stock_val'] = srows[0]['grams']
    w([SE + '/Grams'], [2000.0])
    batches.stock_editor_set(s)
    out['stock_whole'] = unicode(s.view.custom.stockNote)
    batches.stock_editor_delete(s)
    out['stock_rows'] = len(batches.stock_rows())
    w([ED + '/Bean', ED + '/TargetG', ED + '/Note'],
      ['', 0.0, ''])
    w([SE + '/Name', SE + '/Grams'], ['', 0.0])
    RESULT = out
"""

SNIPPET_CHAIN = """
    from roastery import batches
    class C(object):
        pass
    def fake_self(v=0):
        s = C()
        s.view = C()
        s.view.custom = C()
        s.view.custom.selBatchNumber = v
        return s
    w = system.tag.writeBlocking
    r = system.tag.readBlocking
    ED = '[default]Roastery/ScheduleEditor'
    SE = '[default]Roastery/StockEditor'
    CB = '[default]Roastery/CurrentBatch'
    SEL = '[default]Roastery/SelectedBatchNumber'
    out = {}
    s = fake_self()
    w([SE + '/Name', SE + '/Grams'], ['Chain Bean', 1000.0])
    batches.stock_editor_set(s)
    w([ED + '/Bean', ED + '/TargetG', ED + '/Note'],
      ['Chain Bean', 200.0, 'chain'])
    batches.schedule_editor_add(s)
    row = batches.schedule_rows()[0]
    s.view.custom.schedSelId = row['id']
    batches.schedule_roast(s)
    vals = r([CB + '/BatchNumber', CB + '/BeanName',
              CB + '/ChargeWeightG'])
    out['ws'] = unicode([q.value for q in vals])
    out['row_done'] = [x['done'] for x in
                       batches.schedule_rows()
                       if x['id'] == row['id']]
    # HUNT-485 (round 69): Save Batch refuses before
    # Drop, so stage the finished roast the save
    # represents instead of saving a staged workspace.
    now = system.date.now()
    w([CB + '/State', CB + '/DropElapsedSec',
       CB + '/ChargeTime', CB + '/DropTime',
       CB + '/DropTempF'],
      ['Complete', 600,
       system.date.addMinutes(now, -10), now, 410.0])
    out['save_ret'] = batches.save_current_batch(s)
    out['save_note'] = unicode(
        getattr(s.view.custom, 'saveNote', ''))
    srows = [x for x in batches.stock_rows()
             if x['bean'] == 'Chain Bean']
    out['stock_after_save'] = srows[0]['grams']
    out['save2_ret'] = batches.save_current_batch(s)
    out['save2_note'] = unicode(
        getattr(s.view.custom, 'saveNote', ''))
    srows = [x for x in batches.stock_rows()
             if x['bean'] == 'Chain Bean']
    out['stock_after_save2'] = srows[0]['grams']
    s.view.custom.schedSelId = row['id']
    batches.schedule_roast(s)
    out['done_note'] = unicode(
        getattr(s.view.custom, 'schedNote', ''))
    vals = r([CB + '/BatchNumber', CB + '/BeanName'])
    out['ws_after_done'] = unicode([q.value for q in vals])
    batches.schedule_editor_add(s)
    row2 = [x for x in batches.schedule_rows()
            if not x['done']][0]
    w([CB + '/State'], ['Roasting'])
    s.view.custom.schedSelId = row2['id']
    batches.schedule_roast(s)
    out['row2_done_live'] = [x['done'] for x in
                             batches.schedule_rows()
                             if x['id'] == row2['id']]
    vals = r([CB + '/BeanName'])
    out['ws_after_live'] = unicode([q.value for q in vals])
    w([CB + '/State'], ['Idle'])
    w([SEL], [1049])
    batches.roast_again(fake_self(1049))
    vals = r([CB + '/BatchNumber', CB + '/BeanName',
              CB + '/ChargeWeightG'])
    out['again_ws'] = unicode([q.value for q in vals])
    for x in batches.schedule_rows():
        s.view.custom.schedSelId = x['id']
        batches.schedule_delete(s)
    s.view.custom.selBatchNumber = 1049
    w([SE + '/Name', SE + '/Grams'], ['Chain Bean', 0.0])
    batches.stock_editor_delete(s)
    out['stock_rows'] = len(batches.stock_rows())
    out['sched_rows'] = len(batches.schedule_rows())
    w([ED + '/Bean', ED + '/TargetG', ED + '/Note'],
      ['', 0.0, ''])
    w([SE + '/Name', SE + '/Grams'], ['', 0.0])
    RESULT = out
"""

SNIPPET_CORRUPT = """
    from roastery import batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    CB = '[default]Roastery/CurrentBatch'
    out = {}
    s = fake_self()
    def ws():
        vals = system.tag.readBlocking(
            [CB + '/BatchNumber', CB + '/BeanName',
             CB + '/ChargeWeightG'])
        return unicode([q.value for q in vals])
    out['ws_before'] = ws()
    rows = batches.schedule_rows()
    out['row_count'] = len(rows)
    out['beans'] = unicode(sorted(
        [r['bean'][:12] for r in rows]))
    out['ds_rows'] = batches.schedule_dataset().rowCount
    by_bean = dict((r['bean'], r) for r in rows)
    for key, bean in (('zero', 'Zero Bean'),
                      ('neg', 'Neg Bean'),
                      ('inf', 'Inf Bean')):
        row = by_bean.get(bean)
        if row is None:
            out[key + '_note'] = 'ROW MISSING'
            continue
        s.view.custom.schedSelId = row['id']
        batches.schedule_roast(s)
        out[key + '_note'] = unicode(
            getattr(s.view.custom, 'schedNote', ''))
        out[key + '_done'] = [r['done'] for r in
                              batches.schedule_rows()
                              if r['id'] == row['id']]
    out['ws_mid'] = ws()
    uni = [r for r in rows if r['target'] == 199.6]
    if uni:
        s.view.custom.schedSelId = uni[0]['id']
        batches.schedule_roast(s)
    out['ws_after'] = ws()
    RESULT = out
"""


def live_checks():
    unstage_fixtures()
    r = run_snippet('notes', SNIPPET_NOTES)
    check('HUNT-307: the schedule note states a '
          'fractional target exactly',
          r['sched_frac'] == 'Scheduled: Note Bean at '
          '199.6 g.' and r['stored_target'] == 199.6, r)
    check('HUNT-307: the schedule note states a tiny '
          'target instead of 0 g',
          r['sched_tiny'] == 'Scheduled: Note Bean at '
          '0.001 g.', r)
    check('HUNT-307: a whole target keeps the plain '
          'integer form',
          r['sched_whole'] == 'Scheduled: Note Bean at '
          '250 g.', r)
    check('HUNT-307: the stock set note states a '
          'fractional amount exactly',
          r['stock_set'] == 'Stock set: Note Bean at '
          '199.6 g.', r)
    check('HUNT-307: the stock add note states a '
          'fractional amount exactly',
          r['stock_add'] == 'Added 0.5 g to Note Bean.'
          and abs(r['stock_val'] - 200.1) < 1e-6, r)
    check('HUNT-307: a whole stock amount keeps the '
          'plain integer form',
          r['stock_whole'] == 'Stock set: Note Bean at '
          '2000 g.', r)
    check('HUNT-307: snippet cleanup empties both '
          'tables', r['sched_rows'] == 0
          and r['stock_rows'] == 0, r)
    run_cleanup()

    r = run_snippet('chain', SNIPPET_CHAIN)
    check('chain: schedule roast stages the workspace',
          r['ws'] == "[1049, u'Chain Bean', 200.0]"
          and r['row_done'] == [True], r)
    check('chain: saving the templated batch deducts '
          'the charge weight exactly once',
          r['save_ret'] == 1049
          and r['stock_after_save'] == 800.0, r)
    # Round 75 suite maintenance: HUNT-515 makes a
    # second save of the same workspace roast an
    # update of the stored batch, not a refusal. It
    # must still deduct nothing a second time.
    check('chain: a second save updates the saved '
          'batch and deducts nothing again',
          r['save2_ret'] == 1049
          and 'Updated batch 1049' in r['save2_note']
          and r['stock_after_save2'] == 800.0, r)
    check('chain: a done row refuses to re-roast and '
          'the workspace is untouched',
          'already done' in r['done_note']
          and r['ws_after_done'] == "[1049, u'Chain Bean']",
          r)
    check('chain: a live roast refuses a schedule '
          'roast, row stays open, workspace untouched',
          r['row2_done_live'] == [False]
          and r['ws_after_live'] == "[u'Chain Bean']", r)
    check('chain: Roast Again templates from the '
          'schedule-created batch',
          r['again_ws'] == "[1050, u'Chain Bean', 200.0]",
          r)
    check('chain: snippet cleanup empties both tables',
          r['stock_rows'] == 0 and r['sched_rows'] == 0, r)
    unstage_fixtures()
    run_cleanup()

    # Corrupt and extreme rows straight into the table
    # (hunter A's round 46 fixtures).
    P.psql("INSERT INTO roast_schedule (id, bean_name,"
           " target_g, note, done) VALUES "
           "(611, 'Café ☕ Bean', 199.6, '', false), "
           "(612, '''; DROP TABLE batches; --', 200, '',"
           " false), "
           "(613, '=cmd', 200, '', false), "
           "(614, '%s', 200, '', false), "
           "(615, 'Zero Bean', 0, '', false), "
           "(616, 'Neg Bean', -50, '', false), "
           "(617, 'Inf Bean', 'Infinity', '', false)"
           % ('L' * 500))
    r = run_snippet('corrupt', SNIPPET_CORRUPT)
    check('corrupt: every stored row reads back, no '
          'fault, dataset builds',
          r['row_count'] == 7 and r['ds_rows'] == 7, r)
    check('corrupt: zero, negative and infinite '
          'targets all refuse and stay open',
          all('no usable target weight' in r[k + '_note']
              and r[k + '_done'] == [False]
              for k in ('zero', 'neg', 'inf')), r)
    check('corrupt: the workspace is untouched by '
          'every refusal',
          r['ws_before'] == r['ws_mid']
          and 'Ethiopia Guji' in r['ws_mid'], r)
    check('corrupt: the unicode row roasts and stages '
          'its exact fractional target',
          '199.6' in r['ws_after']
          and '1049' in r['ws_after'], r)
    check('corrupt: the batches table survives the '
          'injection-shaped bean',
          (P.psql('SELECT count(*) FROM batches')
           or '').strip() == '7')
    P.psql('TRUNCATE roast_schedule')
    run_cleanup()


_GRID_JS = """
() => {
  const heads=[...document.querySelectorAll('*')]
    .filter(e=>e.children.length===0
      &&(e.textContent||'').trim()==='Roast Schedule');
  const docY=el=>{let y=0,n=el;while(n){y+=n.offsetTop;
    n=n.offsetParent;}return y;};
  const hy=docY(heads[0]);
  const tbl=[...document.querySelectorAll(
    '[data-component="ia.display.table"]')].find(
    t=>t.getBoundingClientRect().width>10&&docY(t)>=hy-4);
  const grid=tbl.querySelector('.tablerss-grid')||tbl;
  const states=[...tbl.querySelectorAll('*')].filter(
    e=>e.children.length===0
    &&['To roast','Done'].includes(
      (e.textContent||'').trim()));
  return {sw: grid.scrollWidth, cw: grid.clientWidth,
          docsw: document.documentElement.scrollWidth,
          iw: window.innerWidth,
          states: states.map(e=>e.textContent.trim())};
}
"""


def ui_checks():
    """Hunter B's round 46 geometry pass as a guard:
    the schedule card with 13 rows (a 220-char bean, a
    300-char note, extreme targets) fits its grid with
    no page-level horizontal scroll, Dark at 360 and
    Light at 320."""
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    P.psql('TRUNCATE roast_schedule')
    rows = []
    for i in range(13):
        bean = 'Geo Bean %d' % (700 + i)
        target = '200'
        note = 'geo note'
        if i == 0:
            bean = 'LongBeanName' * 20
            target = '123456789'
            note = 'word ' * 60
        rows.append("(%d, '%s', %s, '%s', false)"
                    % (700 + i, bean, target, note))
    P.psql("INSERT INTO roast_schedule (id, bean_name,"
           " target_g, note, done) VALUES "
           + ', '.join(rows))
    try:
        with sync_playwright() as pw:
            b = R5.launch(pw)
            P.write_tags([(TM, 'Dark')])
            ctx = b.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/log')
            pg.wait_for_timeout(3000)
            g = pg.evaluate(_GRID_JS)
            check('UI: schedule grid fits at 360 dark '
                  'with 13 rows, no page scroll',
                  g['sw'] <= g['cw']
                  and g['docsw'] <= g['iw']
                  and 'To roast' in g['states'], g)
            pg.screenshot(
                path=os.path.join(
                    SHOTS, 'r46-suite-sched-dark-360.png'))
            ctx.close()
            P.write_tags([(TM, 'Light')])
            ctx2 = b.new_context(
                viewport={'width': 320, 'height': 900})
            pg2 = R5.open_page(ctx2, '/log')
            pg2.wait_for_timeout(3000)
            g2 = pg2.evaluate(_GRID_JS)
            check('UI: schedule grid fits at 320 light '
                  'with 13 rows, no page scroll',
                  g2['sw'] <= g2['cw']
                  and g2['docsw'] <= g2['iw']
                  and 'To roast' in g2['states'], g2)
            pg2.screenshot(
                path=os.path.join(
                    SHOTS, 'r46-suite-sched-light-320.png'))
            ctx2.close()
            b.close()
    finally:
        P.psql('TRUNCATE roast_schedule')
        P.write_tags([(TM, 'System')])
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
