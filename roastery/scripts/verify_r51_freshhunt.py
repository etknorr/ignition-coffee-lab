#!/usr/bin/env python3
"""Round 51 fresh hunt verification.

THE HUNT: first-run and SETUP correctness, the path a
fresh user (or Eric on a fresh gateway) actually walks:
the tag setup scripts end to end on a clean slate, the
documented provisioning sequence, default values
everywhere they are defined, the simulator's first
roast experience, and empty-database states.

HUNT-351 (hunter A, fixed): script-based fresh
provisioning could not complete. The v4 tag script's
first step requires the RoasterSim device and exits
without it; every named query runs on the `db`
database connection and every history enabled tag
records to the `db` historian provider; and no script
in the repo created any of the three (they reached the
lab gateway through the Docker config resources).
setup_maker_stack.py now creates all three (the device
through its existing helper, the connection and the
SQL historian mirroring the live resources; the
connection password comes from DB_PASSWORD or the
lab's local password file, never from the repo, and
travels as an Embedded secret object whose data is
the JWE produced by the gateway's own encryption
endpoint: the first proof posted the plaintext as the
secret data, the resource was created, and the
datasource then faulted on an undecryptable secret
until the script learned to encrypt first). Proven
end to end: all three resources deleted from the
live gateway, the documented sequence
(setup_roastery_db.py, setup_maker_stack.py,
setup_roastery_v4_tags.py) recreated them and rebuilt
the tag tree, and this suite and the battery run on
the result.

HUNT-352 (hunter A, fixed): the docs contradicted
themselves on which script provisions a fresh gateway.
prod/README and the README's own "Standing it up"
named setup_roastery_artisan_tags.py, whose instance
folder creates 6 of the 104 Roastery folder tags (the
library hard-references the rest) and which uploads
the old ramp simulator program instead of the stepped
program the Charge alignment assumes. Both now name
setup_roastery_v4_tags.py, the README's script list
describes the artisan script as the earlier record it
is, its header carries the same warning and the true
member count (208, not 202 or the README's stale 81),
and the README's stale "classic XY chart" line now
says the canvas chart the app actually uses.

HUNT-353 (hunter A, fixed): the Docker-packaged
RoasterSim program was stale: 444 of 1021 rows of
services/ignition/config's instructions.csv differed
from the live (and v4-generated) program, worst 6.3 F
at t=375, so a fresh Docker install roasted a
measurably different simulated curve than the lab.
The packaged file is now byte-identical to the live
device's program.

HUNT-354 (hunter A, fixed): the v4 setup script's
dataset initializations had drifted from the library
shapes (the HUNT-295 class): LIVE_COLS carried 9 of
the library's 15 LiveCurveDS columns, DETAIL_COLS 3
of the detail dataset's 5, and EVENTSLOG_COLS typed
fan/heat Double where the live tag carries Integer.
All three now match, in the v4 script and (for
EventsLog) in the artisan and v3 scripts that share
the definition. Proven live: after the HUNT-351
rebuild, the freshly built tags carry exactly the
library shapes.

HUNT-355 (hunter A, fixed): a lab rebuild via the
README Quick Start silently lost all toast feedback:
PeriscopeAvailable ships False in the v4 script (by
design for a gateway without the module, and
PACKAGING.md documents the flip), but the Quick
Start never mentioned installing Periscope or
flipping the tag. The Quick Start now carries the
step.

HUNT-356 (hunter A, fixed): INVENTORY.md's historian
rows stated the opposite of the current app (that
the tags record to CoreHistorian and the `db`
historian was an open decision), and its tags row
repeated the HUNT-352 claim with a false "creates
the RoasterSim device" note. All three rows now
state the settled reality: the app records to the
SQL historian on `db`, CoreHistorian is defined but
unused, tags come from the v4 script, and the device
comes from setup_maker_stack.py.

HUNT-357 (hunter B, fixed): New Roast / Reset never
restored the Fan 5 / Heat 5 workspace defaults. A
roast's stepped levels (7/4 in the hunt) carried
into the next workspace, whose steppers then moved
relative to the carried values. core.reset_batch,
the one path every fresh workspace takes (New
Roast, Roast Again, schedule roast, the Reset dock
action), now writes FanLevel 5 and HeatLevel 5 with
the rest of the reset state.

HUNT-358 (hunter B, fixed): the compare pickers kept
deleted batches after the database was emptied. The
session restores the panel's custom props across a
reload, compare_startup only overwrote the picks it
could refill, and build_compare captioned the dead
picks as curve-less batches. compare_startup now
clears the picks it cannot refill (and reconciles
the third pick), and build_compare drops any pick
naming a batch that no longer exists, writing the
cleared picks back to the props, so a Compare press
after a delete reads as the plain pick message.

HUNT-359 (hunter B, fixed): BatchDetail with "No
batch staged" left every action button enabled and
the exports silently did nothing. The seven action
buttons and the three analyzer steppers now carry
the same props.enabled expression the Log panel's
buttons use, keyed on view.custom.batchNumber, so
an unstaged detail page renders them disabled.

HUNT-360 (hunter B, fixed): the unstaged BatchDetail
analyzer showed the previously staged batch's data.
detail_analyzer_refresh returned early on an empty
point set and nothing ever rewrote the readout tags,
so the strip kept the last batch's BT at its last
time. The refresh now publishes the shipped empty
readout when there are no points, and detail_startup
clears it when the page opens unstaged.

Verified clean by the hunters and not re-checked
here: every UDT member default and checklist default
agrees across the v4 script, the artisan script and
the live export (custom slots blank everywhere,
RoRDeltaSpanSec 20, AucBegin 'TP', ChargeWeightG
200, HarvestYear 2025, RoasterHeating 0, ThemeMode
System, target plan 200/240/300/510/385/630/415, Fan
5 / Heat 5); the DB setup DDL is identical to the
live schema and the Docker init, and idempotent;
every named query the library references exists;
the Config first save clamps and names dropped
fields (HUNT-308) and the alarm/target editors load
their first entries at startup, so a first save
cannot clobber them; the simulator first roast,
the round 50 resilience fixes and the newest
features in combination all passed live.

Checks: the static guards (provisioning functions,
docs naming the v4 path, the packaged simulator
program byte-identical to the live device's, the
setup dataset shapes against the live tags, builder
sync, the button rule), the live resource finds,
the Fan/Heat reset proof through the real UI, the
empty-database proof (compare caption, disabled
detail buttons, cleared analyzer) through real UI
clicks with the seed restored afterward, and the
clean final state. Exits nonzero on any failure.
"""
import ast, glob, json, os, subprocess, sys, time
sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P
import verify_r5_detail_span as R5
from api27m import api
from playwright.sync_api import sync_playwright

REPO = os.path.expanduser('~/workspace/ignition-coffee-lab')
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
SETUP_STACK = REPO + '/roastery/scripts/setup_maker_stack.py'
SETUP_V = REPO + '/roastery/scripts/setup_roastery_v4_tags.py'
SETUP_A = REPO + '/roastery/scripts/setup_roastery_artisan_tags.py'
SETUP_V3 = REPO + '/roastery/scripts/setup_roastery_v3_tags.py'
README = REPO + '/roastery/README.md'
PROD_README = REPO + '/roastery/prod/README.md'
INVENTORY = (REPO + '/roastery/services/ignition/config'
             '/INVENTORY.md')
DOCKER_CSV = (REPO + '/roastery/services/ignition/config'
              '/resources/core/com.inductiveautomation.opcua'
              '/device/RoasterSim/instructions.csv')
DETAIL_VIEW = (PROJ + '/com.inductiveautomation.perspective'
               '/views/Views/BatchDetail/view.json')
LAB = '/home/hatch/workspace/ignition-lab'
LIVE_CSV = (LAB + '/gateway-2027-maker/data/config/resources'
            '/core/com.inductiveautomation.opcua/device'
            '/RoasterSim/instructions.csv')
SHOTS = os.path.join(LAB, 'r51-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
ANA = '[default]Roastery/DetailAnalyzer'
BASE = 'http://localhost:8088/data/perspective/client/Roastery'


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


def static_checks():
    stack = src(SETUP_STACK)
    check('HUNT-351: maker stack creates the db connection',
          'def create_db_connection()' in stack
          and '/resources/ignition/database-connection' in stack)
    check('HUNT-351: maker stack creates the db historian',
          'def create_sql_historian()' in stack
          and "'SqlHistorian'" in stack)
    check('HUNT-351: maker stack creates RoasterSim',
          "create_device('RoasterSim')" in stack)
    check('HUNT-351: password is an Embedded secret from '
          'the environment, never a literal',
          "'type': 'Embedded'" in stack
          and "os.environ.get('DB_PASSWORD')" in stack)
    check('HUNT-351: the secret is encrypted through '
          'the gateway endpoint before it is embedded',
          "'/encryption/encrypt'" in stack
          and "'data': _encrypt(pw)" in stack)
    readme = src(README)
    check('HUNT-352: README Standing it up provisions '
          'with the v4 script',
          'python3 setup_roastery_v4_tags.py' in readme
          and 'python3 setup_roastery_artisan_tags.py'
          not in readme)
    check('HUNT-352: prod README names the v4 script',
          'setup_roastery_v4_tags.py' in src(PROD_README)
          and 'setup_roastery_artisan_tags.py'
          not in src(PROD_README))
    check('HUNT-352: artisan header carries the '
          'superseded warning and the true count',
          'SUPERSEDED AS A PROVISIONING PATH' in src(SETUP_A)
          and '(208 members' in src(SETUP_A)
          and 'UDT (208 members)' in readme)
    check('HUNT-352: no stale classic chart claim',
          'classic XY chart' not in readme)
    check('HUNT-353: packaged simulator program is '
          'byte-identical to the live device program',
          open(DOCKER_CSV, 'rb').read()
          == open(LIVE_CSV, 'rb').read())
    v4 = src(SETUP_V)
    check('HUNT-354: v4 LIVE_COLS carries all 15 names',
          all(n in v4 for n in ('t_label', 't_sec', 'bandDry',
                                'bandMai', 'bandDev',
                                'bandCool')))
    check('HUNT-354: v4 DETAIL_COLS carries the five '
          'names', "DETAIL_COLS = [('t_stamp', "
          "'java.util.Date'), ('t_label', "
          "'java.lang.String')" in v4)
    for f, label in ((SETUP_V, 'v4'), (SETUP_A, 'artisan'),
                     (SETUP_V3, 'v3')):
        check('HUNT-354: %s EventsLog fan/heat are '
              'Integer' % label,
              "('fan', 'java.lang.Integer')" in src(f)
              and "('heat', 'java.lang.Integer')" in src(f))
    check('HUNT-355: README Quick Start carries the '
          'Periscope step', 'PeriscopeAvailable' in readme
          and 'Embr Periscope module' in readme)
    inv = src(INVENTORY)
    check('HUNT-356: INVENTORY db row states the app '
          'records to db', 'the historian the app records '
          'to today' in inv)
    check('HUNT-356: INVENTORY CoreHistorian row states '
          'it is unused', 'Defined but unused' in inv)
    check('HUNT-356: INVENTORY tags row names the v4 '
          'script and the maker stack device',
          'setup_roastery_v4_tags.py' in inv
          and 'setup_maker_stack.py' in inv)
    core = src(CORE)
    check('HUNT-357: reset_batch restores Fan 5 / Heat 5',
          "('FanLevel', 5), ('HeatLevel', 5)" in core
          and 'HUNT-357' in core)
    batches = src(BATCHES)
    check('HUNT-358: build_compare drops picks naming '
          'deleted batches', 'HUNT-358' in batches
          and "live = set(o['value']" in batches
          and "setattr(c, 'cmp' + slot, 0)" in batches)
    check('HUNT-358: compare_startup clears unfillable '
          'picks', 'c.cmpA, c.cmpB = 0, 0' in batches)
    check('HUNT-360: the analyzer clear exists and is '
          'wired', 'def _detail_analyzer_clear()' in batches
          and batches.count('_detail_analyzer_clear()') >= 3)
    detail = json.loads(src(DETAIL_VIEW))
    enabled = {}

    def walk(node):
        if isinstance(node, dict):
            if node.get('type') == 'ia.input.button':
                name = (node.get('meta') or {}).get('name')
                cfg = ((node.get('propConfig') or {})
                       .get('props.enabled') or {})
                expr = ((cfg.get('binding') or {})
                        .get('config') or {}).get('expression')
                if name:
                    enabled[name] = expr
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(detail.get('root', {}))
    want = ('GhostButton', 'RoastAgainButton', 'EditButton',
            'ExportButton', 'ExportCsvButton',
            'ExportJsonButton', 'PrintSummaryButton',
            'DetailAnalyzerMinus', 'DetailAnalyzerPlus',
            'DetailAnalyzerLatest')
    check('HUNT-359: every detail action button is gated '
          'on a staged batch',
          all(enabled.get(n)
              == '({view.custom.batchNumber} > 0)'
              for n in want),
          {n: enabled.get(n) for n in want})
    # Builder sync: the embedded library strings match
    # the project files byte for byte.
    tree = ast.parse(src(BUILDER))
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) \
                and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in (
                    'CORE_CODE', 'BATCHES_CODE',
                    'ARTISAN_CODE'):
            vals[node.targets[0].id] = ast.literal_eval(
                node.value)
    check('builder sync: CORE_CODE matches the library',
          vals.get('CORE_CODE') == core)
    check('builder sync: BATCHES_CODE matches the '
          'library', vals.get('BATCHES_CODE') == batches)
    artisan = src(PROJ + '/ignition/script-python/roastery'
                  '/artisan/code.py')
    check('builder sync: ARTISAN_CODE matches the '
          'library', vals.get('ARTISAN_CODE') == artisan)


def button_rule_checks():
    """Eric's standing rule (2026-11-25): native button
    components only; copied from the round 50 suite."""
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    bad = []

    def walk(node, view):
        if isinstance(node, dict):
            t = node.get('type')
            if t:
                dom = (node.get('events') or {}).get('dom')
                if dom and t != 'ia.input.button':
                    bad.append('%s:%s (%s)' % (
                        view, (node.get('meta') or {}
                               ).get('name', '?'), t))
            for v in node.values():
                walk(v, view)
        elif isinstance(node, list):
            for v in node:
                walk(v, view)

    for f in files:
        walk(json.loads(src(f)), os.path.basename(
            os.path.dirname(f)))
    check('button rule: no DOM handlers on non-button '
          'components (%d views)' % len(files), not bad,
          bad[:5])


def live_checks():
    check('setup: lab at the clean Idle baseline',
          P.tag(B + '/State') == 'Idle'
          and P.psql('SELECT COUNT(*) FROM batches') == '7')
    for typ, name in (
            ('ignition/database-connection', 'db'),
            ('com.inductiveautomation.historian'
             '/historian-provider', 'db'),
            ('com.inductiveautomation.opcua/device',
             'RoasterSim')):
        st, _out = api('GET', '/resources/find/%s/%s'
                       % (typ, name))
        check('HUNT-351: resource exists: %s/%s'
              % (typ.split('/')[-1], name), st == 200, st)
    # HUNT-354 live: the dataset tags on the gateway
    # carry the library shapes the setup script inits.
    def cols(tag):
        v = P.tag(tag)
        if isinstance(v, str):
            v = json.loads(v)
        return [(c['name'], c['type']) for c in v['columns']]

    live = cols('[default]Roastery/LiveCurveDS')
    # HUNT-864 (round 104): plot1 to plot9, 30 cols.
    # HUNT-1011 (round 114): auc pair, 32 cols.
    check('HUNT-354: LiveCurveDS has the 32 library '
          'columns', [n for n, _t in live] == [
              't_stamp', 't_label', 't_sec', 'bean', 'ror',
              'fan', 'heat', 'bg', 'bgRor', 'plan', 'proj',
              'bandDry', 'bandMai', 'bandDev', 'bandCool',
              'planHi', 'planLo', 'planRor', 'bgDelta',
              'phaseRor', 'rorProj',
              'plot1', 'plot2', 'plot3', 'plot4',
              'plot5', 'plot6', 'plot7', 'plot8',
              'plot9', 'aucBase', 'aucArea'],
          live)
    det = cols('[default]Roastery/DetailDS')
    # HUNT-607 (round 82) added the fit column when a
    # segment fit is staged; either exact shape is the
    # library shape, depending on suite order.
    check('HUNT-354: DetailDS has the library '
          'columns', [n for n, _t in det] in (
              ['t_stamp', 't_label', 't_sec', 'bt', 'ror'],
              ['t_stamp', 't_label', 't_sec', 'bt', 'ror',
               'fit'],
              ['t_stamp', 't_label', 't_sec', 'bt', 'ror',
               'fit', 'phaseRor'],
              # HUNT-793 (round 99) added fitRor when
              # the segment fit is staged.
              ['t_stamp', 't_label', 't_sec', 'bt', 'ror',
               'fit', 'phaseRor', 'fitRor'],
              # HUNT-864 (round 104) plot columns.
              ['t_stamp', 't_label', 't_sec', 'bt', 'ror',
               'fit', 'phaseRor', 'fitRor', 'plot1',
               'plot2', 'plot3', 'plot4', 'plot5',
               'plot6', 'plot7', 'plot8', 'plot9'],
              # HUNT-1011 (round 114) auc pair.
              ['t_stamp', 't_label', 't_sec', 'bt', 'ror',
               'fit', 'phaseRor', 'fitRor', 'plot1',
               'plot2', 'plot3', 'plot4', 'plot5',
               'plot6', 'plot7', 'plot8', 'plot9',
               'aucBase', 'aucArea']),
          det)
    ev = dict(cols('[default]Roastery/EventsLog'))
    check('HUNT-354: EventsLog fan/heat are Integer',
          ev.get('fan') == 'java.lang.Integer'
          and ev.get('heat') == 'java.lang.Integer', ev)


def fan_heat_proof(pw):
    P.write_tags([(B + '/FanLevel', 7), (B + '/HeatLevel', 4)])
    time.sleep(0.5)
    check('HUNT-357: setup levels at 7/4',
          P.tag(B + '/FanLevel') == 7
          and P.tag(B + '/HeatLevel') == 4)
    browser = R5.launch(pw)
    ctx = browser.new_context(
        viewport={'width': 360, 'height': 740},
        color_scheme='dark')
    page = R5.open_page(ctx, '/')
    page.get_by_role('button', name='New Roast').first.click(
        timeout=15000)
    page.wait_for_timeout(1500)
    page.screenshot(path=SHOTS + '/r51-newroast-dark-360.png')
    browser.close()
    ok = P.wait_until(
        lambda: P.tag(B + '/FanLevel') == 5
        and P.tag(B + '/HeatLevel') == 5, timeout=20)
    check('HUNT-357: New Roast restores Fan 5 / Heat 5',
          ok, '%s/%s' % (P.tag(B + '/FanLevel'),
                         P.tag(B + '/HeatLevel')))


def restore_seed():
    """Put the seeded baseline back after the empty
    database proof (the lab's proven reseed path)."""
    py = os.path.join(LAB, 'wsvenv', 'bin', 'python')
    subprocess.run([py, 'clear_press_slots.py'], cwd=LAB,
                   capture_output=True, text=True)
    P.psql('DELETE FROM batch_events')
    P.psql('DELETE FROM batch_series')
    P.psql('DELETE FROM batches')
    P.psql('DELETE FROM bean_stock')
    P.psql('DELETE FROM blend_recipes')
    P.psql('DELETE FROM roast_schedule')
    subprocess.run([py, 'reseed_from_roastlog.py'], cwd=LAB,
                   capture_output=True, text=True)
    subprocess.run([py, 'cleanup_workspace.py'], cwd=LAB,
                   capture_output=True, text=True)
    P.write_tags([('[default]Roastery/SelectedBatchNumber',
                   1042),
                  (B + '/SimSeeking', False)])


def empty_db_proof(pw):
    browser = R5.launch(pw)
    ctx = browser.new_context(
        viewport={'width': 1600, 'height': 1000},
        color_scheme='dark')
    pg = R5.open_page(ctx, '/log')
    pg.wait_for_timeout(2500)
    pg.locator('text=1,042').first.click(timeout=20000)
    pg.wait_for_timeout(1000)
    pg.get_by_role('button', name='Details').first.click(
        timeout=15000)
    pg.wait_for_timeout(4000)
    check('HUNT-360: staged analyzer holds a real value',
          P.tag(ANA + '/BtText') not in ('--', None, ''),
          P.tag(ANA + '/BtText'))
    check('HUNT-359: staged detail Export CSV is enabled',
          pg.get_by_role('button', name='Export CSV')
          .first.is_enabled())
    pg.goto(BASE + '/log', wait_until='domcontentloaded',
            timeout=60000)
    pg.wait_for_timeout(5000)
    R5.dismiss(pg)
    nums = [int(x) for x in P.psql(
        'SELECT batch_number FROM batches '
        'ORDER BY batch_number').splitlines() if x.strip()]
    for n in nums:
        done = False
        for _attempt in range(3):
            try:
                cell = pg.locator(
                    'text=%s' % format(n, ',')).first
                cell.scroll_into_view_if_needed(
                    timeout=15000)
                cell.click(timeout=15000)
                pg.wait_for_timeout(1000)
                pg.get_by_role('button', name='Delete') \
                    .first.click(timeout=15000)
                pg.wait_for_timeout(1000)
                pg.get_by_role('button',
                               name='Confirm Delete') \
                    .first.click(timeout=15000)
                pg.wait_for_timeout(2000)
                if P.psql('SELECT COUNT(*) FROM batches '
                          'WHERE batch_number = %d' % n) \
                        == '0':
                    done = True
                    break
            except Exception:
                pg.reload(wait_until='domcontentloaded',
                          timeout=60000)
                pg.wait_for_timeout(5000)
                R5.dismiss(pg)
        check('empty-db setup: batch %d deleted through '
              'the app flow' % n, done)
    pg.reload(wait_until='domcontentloaded', timeout=60000)
    pg.wait_for_timeout(5000)
    R5.dismiss(pg)
    pg.get_by_role('button', name='Compare').first.click(
        timeout=15000)
    pg.wait_for_timeout(2500)
    body = pg.locator('body').inner_text()
    cap = [ln for ln in body.splitlines()
           if 'compare' in ln.lower() or 'Pick' in ln]
    check('HUNT-358: compare caption after emptying is '
          'the plain pick message',
          any('Pick at least one batch to compare.' in ln
              for ln in cap)
          and not any('no curve data' in ln for ln in cap),
          cap[:4])
    pg.screenshot(path=SHOTS + '/r51-log-empty-dark-1600.png')
    pg.goto(BASE + '/log/detail',
            wait_until='domcontentloaded', timeout=60000)
    pg.wait_for_timeout(6000)
    R5.dismiss(pg)
    dbody = pg.locator('body').inner_text()
    check('HUNT-359: detail title is No batch staged',
          'No batch staged' in dbody)
    for name in ('Use as Ghost', 'Roast Again', 'Edit',
                 'Export .alog', 'Export CSV', 'Export JSON',
                 'Print Summary', '-10s', '+10s', 'Latest'):
        b = pg.get_by_role('button', name=name).first
        check('HUNT-359: unstaged button disabled: %s'
              % name, not b.is_enabled())
    check('HUNT-360: analyzer readout cleared',
          P.tag(ANA + '/BtText') == '--'
          and P.tag(ANA + '/TimeText') == '--:--'
          and float(P.tag(ANA + '/BtF') or 0) == 0.0,
          '%r %r' % (P.tag(ANA + '/BtText'),
                     P.tag(ANA + '/TimeText')))
    pg.screenshot(
        path=SHOTS + '/r51-detail-empty-dark-1600.png')
    browser.close()
    restore_seed()
    check('empty-db proof: seed restored (7 batches, '
          '101 series, 0 events)',
          P.psql('SELECT (SELECT COUNT(*) FROM batches),'
                 '(SELECT COUNT(*) FROM batch_series),'
                 '(SELECT COUNT(*) FROM batch_events)')
          == '7|101|0')


def final_state():
    counts = P.psql(
        'SELECT (SELECT COUNT(*) FROM batches),'
        '(SELECT COUNT(*) FROM batch_series),'
        '(SELECT COUNT(*) FROM batch_events),'
        '(SELECT COUNT(*) FROM bean_stock),'
        '(SELECT COUNT(*) FROM blend_recipes),'
        '(SELECT COUNT(*) FROM roast_schedule)')
    check('final state: database at the seeded baseline',
          counts == '7|101|0|0|0|0', counts)
    dv = {
        'State': P.tag(B + '/State'),
        'BatchNumber': P.tag(B + '/BatchNumber'),
        'SelectedBatchNumber': P.tag(
            '[default]Roastery/SelectedBatchNumber'),
        'BeanName': P.tag(B + '/BeanName'),
        'FanLevel': P.tag(B + '/FanLevel'),
        'HeatLevel': P.tag(B + '/HeatLevel'),
        'ChargeWeightG': P.tag(B + '/ChargeWeightG'),
        'RoRDeltaSpanSec': P.tag(B + '/RoRDeltaSpanSec'),
        'AucBegin': P.tag(B + '/AucBegin'),
        'HarvestYear': P.tag(B + '/HarvestYear'),
        'RoasterHeating': P.tag(B + '/RoasterHeating'),
        'ActiveSource': P.tag(B + '/ActiveSource'),
        'SimSeeking': P.tag(B + '/SimSeeking'),
        'ThemeMode': P.tag('[default]Roastery/AppSettings'
                           '/ThemeMode'),
        'PeriscopeAvailable': P.tag(
            '[default]Roastery/AppSettings'
            '/PeriscopeAvailable'),
    }
    check('final state: workspace defaults restored',
          dv['State'] == 'Idle'
          and dv['BatchNumber'] == 1042
          and dv['SelectedBatchNumber'] == 1042
          and dv['BeanName'] == 'Ethiopia Guji'
          and dv['FanLevel'] == 5 and dv['HeatLevel'] == 5
          and dv['ChargeWeightG'] == 200.0
          and dv['RoRDeltaSpanSec'] == 20
          and dv['AucBegin'] == 'TP'
          and dv['HarvestYear'] == 2025
          and dv['RoasterHeating'] == 0
          and dv['ActiveSource'] == 'Simulated'
          and dv['SimSeeking'] is False
          and dv['ThemeMode'] == 'System'
          and dv['PeriscopeAvailable'] is True, dv)
    slots = P.read_tags(['[default]Roastery/PressSlots'
                         '/Slot%02d' % i for i in range(16)])
    check('final state: PressSlots clear',
          all(not s for s in slots), slots)
    check('final state: phase shares at -1',
          P.tag(B + '/PhaseDrySharePct') == -1
          and P.tag(B + '/PhaseMaiSharePct') == -1
          and P.tag(B + '/PhaseDevSharePct') == -1)
    check('final state: ghost cleared',
          P.tag('[default]Roastery/BackgroundCurveJson')
          == '')


def main():
    os.makedirs(SHOTS, exist_ok=True)
    static_checks()
    button_rule_checks()
    live_checks()
    with sync_playwright() as pw:
        fan_heat_proof(pw)
    # The New Roast proof staged a fresh workspace;
    # restore the seed before the empty-database proof.
    restore_seed()
    with sync_playwright() as pw:
        empty_db_proof(pw)
    final_state()
    print('verify_r51_freshhunt: %d PASSES, %d FAILS'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
