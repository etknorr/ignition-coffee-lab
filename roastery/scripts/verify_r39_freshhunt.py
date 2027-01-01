"""Round 39 fresh hunt verification: HUNT-261 to HUNT-265.

HUNT-261 (batches.detail_startup): the events table
formatted a stored event tempF with '%.0f F' % _tf behind
a core._finite guard. _finite accepts a numeric string,
so the guard passed and the % format then applied to
the raw string, raising TypeError and killing the whole
BatchDetail startup (the empty shell shape). Both sites
(standard events and custom events) now format
float(_tf), like the dDropTemp site in the same
function.

HUNT-262 (batches.build_summary_html): the same
uncoerced % format at both Events table sites in the
HTML summary, the one export that died on a numeric
string temp while CSV, JSON and .alog exports of the
same batch all succeeded. Both sites now format
float(_tf).

HUNT-263 (batches._apply_events): the payload branch
read the stored temp raw when a payload edited only an
event's time. In Python 2 ordering any string reads as
over 700, so a time only Drop edit on a batch whose
stored tempF is the numeric string '410' was refused
with 'Event temps must be between 0 and 700 F' for a
temp the user never touched. The stored temp now reads
through the function's local _fin plus the 0 to 700
band, the HUNT-257 carry branch rule: a readable temp
coerces and the edit saves, an unreadable or out of
band temp carries as no temp.

HUNT-264 (core.dock_actions, Hunter B's B1): the dock
repeater sizes instances by grow distribution over the
whole set, so when Drop joined at FC Start the set grew
from two items to three and every persistent custom
button after it shifted and shrank (Fan Boost moved
34px and lost 34px at 360px). While Roasting the phase
actions now always occupy exactly two slots: the one
action states (before Dry End, before FC Start, after
SC End) carry an invisible spacer descriptor in the
second slot, rendered by the DockButton view with the
roast-reserve class (visibility hidden, the HUNT-245
pattern). The set's shape is constant through the
roast, so a custom button's box never changes.

HUNT-265 (Controls HeadRow, Hunter B's B2): the Mode
pill's text is the Mode tag (Off 41px, Roast 55px, Cool
48px), and the header row's natural width exactly
equals its container at Off, so the pill's growth in
Roast mode shrank the heading and the New Roast button
(the button moved 5px and lost 5px at Charge, and
moved again at Cool). The pill's advanced stylesheet
rule now reserves the widest label (min-width 55px,
text centered), so the header geometry is the
Mode=Roast geometry in every mode and nothing moves.
The reservation lives in the stylesheet, not the style
class: the Perspective style class compiler drops
minWidth (proven live, the computed value stayed 0px
with minWidth in style.json).
"""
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
CSS = (PROJ + '/com.inductiveautomation.perspective'
       '/stylesheet/stylesheet.css')
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CUSTOM_NAMES = [
    'Preheat Checkpoint Number One Verified',
    'Exhaust Temperature Safety Interlock',
    'Drum Pressure Equalization Point XY',
    'Second Crack Anticipation Marker Now',
]
FIXTURES = [9901, 9902]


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
    path = '/tmp/r39_%s.jy' % name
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
    b = src(BATCHES)
    c = src(CORE)
    bd = src(BUILDER)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-261/262: all four event temp formats '
              'coerce through float (%s)' % tag,
              text.count("'%.0f F' % float(_tf)") == 0
              and text.count(
                  "_tf = core._live_bt(") == 4,
              text.count("'%.0f F' % float(_tf)"))  # HUNT-860 print band
        check('HUNT-261/262: the raw string format is '
              'gone (%s)' % tag,
              text.count("'%.0f F' % _tf)") == 4)  # HUNT-981 banded _tf
        check('HUNT-261: marker comment present (%s)' % tag,
              'HUNT-981' in text)
        check('HUNT-262: marker comment present (%s)' % tag,
              'HUNT-860' in text)  # print band supersedes
        check('HUNT-263: the payload branch stored temp '
              'reads through _fin (%s)' % tag,
              '_tf = _fin(temp)' in text
              and 'HUNT-263' in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-264: the spacer descriptor exists '
              '(%s)' % tag,
              'def spacer():' in text
              and "'kind': 'spacer'" in text
              and 'HUNT-264' in text)
        # Round 71 checker maintenance (HUNT-493):
        # Drop took the spacer slot before Dry End and
        # before FC Start; only the after SC End
        # branch still carries the spacer.
        check('HUNT-264: the after SC End branch '
              'carries the spacer (%s)' % tag,
              text.count('spacer()] + customs()') == 1,
              text.count('spacer()] + customs()'))
    dockbtn = src(PROJ + '/com.inductiveautomation.'
                  'perspective/views/Views/DockButton'
                  '/view.json')
    check('HUNT-264: DockButton renders the spacer with '
          'the reserve class',
          "{view.params.kind} = 'spacer'" in dockbtn
          and 'roast-reserve' in dockbtn)
    css = src(CSS)
    for tag, text in (('stylesheet', css), ('builder', bd)):
        check('HUNT-265: the pill rule reserves 55px in '
              'the advanced stylesheet (%s)' % tag,
              '.psc-roast-mode-pill { white-space: nowrap;'
              ' min-width: 55px; text-align: center; }'
              in text and 'HUNT-265' in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'com.inductiveautomation.perspective'
                '/views/Views/DockButton/view.json',
                'com.inductiveautomation.perspective'
                '/style-classes/roast-mode-pill'
                '/style.json',
                'com.inductiveautomation.perspective'
                '/style-classes/roast-mode-pill'
                '/resource.json'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-1],
              src(os.path.join(PROJ, rel))
              == src(os.path.join(GW, rel)))


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native Ignition button components
    (ia.input.button) and standard components generally,
    never labels or other display components with DOM
    event handlers faking a button. Scans every view in
    the project: a component carrying an events.dom
    entry of any kind must be an ia.input.button.
    Component events (events.component, e.g. a table's
    own row events) are standard component behavior and
    are not DOM handlers; they are not flagged."""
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


EVENTS_STR = {
    'charge': {'t': 0, 'tempF': '392'},
    'dryEnd': {'t': 240, 'tempF': 300.0},
    'fcStart': {'t': 480, 'tempF': '385'},
    'fcEnd': {'t': 540, 'tempF': 395.0},
    'drop': {'t': 600, 'tempF': '410'},
    'custom': [{'name': 'ProbeCustom', 't': 500,
                'tempF': '395'}],
}
EVENTS_NUM = {
    'charge': {'t': 0, 'tempF': 392.0},
    'dryEnd': {'t': 240, 'tempF': 300.0},
    'fcStart': {'t': 480, 'tempF': 385.0},
    'fcEnd': {'t': 540, 'tempF': 395.0},
    'drop': {'t': 600, 'tempF': 410.0},
    'custom': [{'name': 'ProbeCustom', 't': 500,
                'tempF': 395.0}],
}


def stage_fixtures():
    """Clones of batch 1042's row whose stored event
    temps are numeric strings (9901) and the same values
    as numbers (9902, the control)."""
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)
    for number, events in ((9901, EVENTS_STR),
                           (9902, EVENTS_NUM)):
        doc = json.loads(json.dumps(base))
        doc['batchNumber'] = number
        doc['events'] = events
        doc['totalSec'] = 600
        doc['dropTempF'] = 410.0
        payload = json.dumps(doc).replace("'", "''")
        P.psql("INSERT INTO batches (batch_number, "
               "roast_start, roast_end, bean_name, "
               "drop_temp_f, data) SELECT %d, roast_start, "
               "roast_end, bean_name, drop_temp_f, "
               "'%s'::jsonb FROM batches "
               "WHERE batch_number = 1042"
               % (number, payload))


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)


SNIPPET_FIXTURES = """
    from roastery import batches, artisan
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
    def startup(n):
        system.tag.writeBlocking([batches.SELECTED_TAG],
                                 [n])
        batches.stage_detail(n)
        s = fake_self()
        batches.detail_startup(s)
        ds = s.view.custom.eventsDs
        py = system.dataset.toPyDataSet(ds)
        rows = {}
        for i in range(py.getRowCount()):
            rows[py.getValueAt(i, 'event')] = (
                py.getValueAt(i, 'temp'))
        return 'drop=%s custom=%s' % (
            rows.get('Drop'),
            rows.get('ProbeCustom'))
    def summ(n):
        name, text = batches.build_summary_html(n)
        return name + ' has410=%s has395=%s' % (
            '410 F' in text, '395 F' in text)
    def apply_case(temp_marker):
        doc = batches.get_batch(9901)['document']
        if temp_marker != 'stored':
            doc['events']['drop']['tempF'] = temp_marker
        err = batches._apply_events(
            doc, {'Ev_drop_t': '10:00'})
        ev = doc['events']['drop']
        return 'err=%s temp=%s' % (
            err, ev.get('tempF') if ev else None)
    attempt('startup_string_temps', lambda: startup(9901))
    attempt('startup_numeric_ctrl', lambda: startup(9902))
    attempt('summary_string_temps', lambda: summ(9901))
    attempt('summary_numeric_ctrl', lambda: summ(9902))
    attempt('apply_timeonly_stored_string',
            lambda: apply_case('stored'))
    attempt('apply_timeonly_abc',
            lambda: apply_case('abc'))
    attempt('apply_timeonly_list',
            lambda: apply_case(['x']))
    attempt('apply_timeonly_oob_string',
            lambda: apply_case('750'))
    attempt('apply_timeonly_ctrl',
            lambda: apply_case(410.0))
    system.tag.writeBlocking([batches.SELECTED_TAG],
                             [1042])
    batches.stage_detail(1042)
    RESULT = out
"""


SNIPPET_DOCK = """
    from roastery import core
    out = {}
    CB = '[default]Roastery/CurrentBatch/'
    members = ['State', 'DryEndElapsedSec',
               'FirstCrackStartElapsedSec',
               'FirstCrackEndElapsedSec',
               'SecondCrackStartElapsedSec',
               'SecondCrackEndElapsedSec']
    paths = [CB + m for m in members]
    orig = [system.tag.readBlocking([p])[0].value
            for p in paths]
    name_path = CB + 'CustomEvent1Name'
    orig_name = system.tag.readBlocking(
        [name_path])[0].value
    def stage(state, stamps):
        vals = []
        for m in members:
            if m == 'State':
                vals.append(state)
            else:
                vals.append(stamps.get(m, -1))
        system.tag.writeBlocking(paths, vals)
    def keys():
        return [(d['key'], d['kind'])
                for d in core.dock_actions()]
    try:
        # Round 43 HUNT-287: slots ship unnamed now, so this
        # fixture names slot 1 itself (restored in finally).
        system.tag.writeBlocking([name_path], ['Fan Boost'])
        stage('Roasting', {})
        out['pre_dry'] = unicode(keys())
        stage('Roasting', {'DryEndElapsedSec': 240})
        out['pre_fc'] = unicode(keys())
        stage('Roasting', {'DryEndElapsedSec': 240,
              'FirstCrackStartElapsedSec': 480})
        out['pre_fce'] = unicode(keys())
        stage('Roasting', {'DryEndElapsedSec': 240,
              'FirstCrackStartElapsedSec': 480,
              'FirstCrackEndElapsedSec': 540})
        out['pre_scs'] = unicode(keys())
        stage('Roasting', {'DryEndElapsedSec': 240,
              'FirstCrackStartElapsedSec': 480,
              'FirstCrackEndElapsedSec': 540,
              'SecondCrackStartElapsedSec': 570})
        out['pre_sce'] = unicode(keys())
        stage('Roasting', {'DryEndElapsedSec': 240,
              'FirstCrackStartElapsedSec': 480,
              'FirstCrackEndElapsedSec': 540,
              'SecondCrackStartElapsedSec': 570,
              'SecondCrackEndElapsedSec': 590})
        out['post_sce'] = unicode(keys())
        stage('Idle', {})
        out['idle'] = unicode(keys())
    finally:
        system.tag.writeBlocking(paths, orig)
        system.tag.writeBlocking([name_path], [orig_name])
    RESULT = out
"""


def live_checks():
    stage_fixtures()
    try:
        r = run_snippet('fixtures', SNIPPET_FIXTURES)
    finally:
        unstage_fixtures()
    check('HUNT-261: detail_startup renders string '
          'temps coerced (410 F, 395 F)',
          r.get('startup_string_temps')
          == 'ok: drop=410 F custom=395 F',
          r.get('startup_string_temps'))
    check('HUNT-261: numeric control startup unchanged',
          r.get('startup_numeric_ctrl')
          == 'ok: drop=410 F custom=395 F',
          r.get('startup_numeric_ctrl'))
    check('HUNT-262: the HTML summary renders string '
          'temps coerced',
          str(r.get('summary_string_temps', ''))
          .startswith('ok:')
          and 'has410=True' in str(
              r.get('summary_string_temps'))
          and 'has395=True' in str(
              r.get('summary_string_temps')),
          r.get('summary_string_temps'))
    check('HUNT-262: numeric control summary unchanged',
          str(r.get('summary_numeric_ctrl', ''))
          .startswith('ok:')
          and 'has410=True' in str(
              r.get('summary_numeric_ctrl')),
          r.get('summary_numeric_ctrl'))
    check('HUNT-263: a time only edit saves with a '
          'stored string temp, coerced to 410.0',
          r.get('apply_timeonly_stored_string')
          == 'ok: err=None temp=410.0',
          r.get('apply_timeonly_stored_string'))
    check('HUNT-263: a time only edit saves with an '
          'unreadable stored temp, carried as no temp',
          r.get('apply_timeonly_abc')
          == 'ok: err=None temp=None',
          r.get('apply_timeonly_abc'))
    check('HUNT-263: a time only edit saves with a '
          'container stored temp, carried as no temp',
          r.get('apply_timeonly_list')
          == 'ok: err=None temp=None',
          r.get('apply_timeonly_list'))
    check('HUNT-263: a time only edit saves with an '
          'out of band stored temp, carried as no temp',
          r.get('apply_timeonly_oob_string')
          == 'ok: err=None temp=None',
          r.get('apply_timeonly_oob_string'))
    check('HUNT-263: numeric control edit unchanged',
          r.get('apply_timeonly_ctrl')
          == 'ok: err=None temp=410.0',
          r.get('apply_timeonly_ctrl'))
    r = run_snippet('dock', SNIPPET_DOCK)
    for k in r:
        if isinstance(r[k], str):
            r[k] = r[k].replace("u'", "'").replace('u"', '"')
    # Round 71 checker maintenance (HUNT-493): the
    # second slot is Drop before FC Start now.
    check('HUNT-493: before Dry End the set is lead, '
          'Drop, customs',
          r.get('pre_dry') == "[('Dry End', 'primary'),"
          " ('Drop', 'secondary'), ('Fan Boost', 'custom')]",
          r.get('pre_dry'))
    check('HUNT-493: before FC Start the set is lead, '
          'Drop, customs',
          r.get('pre_fc')
          == "[('First Crack Start', 'primary'),"
          " ('Drop', 'secondary'), ('Fan Boost', 'custom')]",
          r.get('pre_fc'))
    check('HUNT-264: before FC End the set is lead, '
          'Drop, customs (no spacer)',
          r.get('pre_fce')
          == "[('First Crack End', 'primary'),"
          " ('Drop', 'secondary'),"
          " ('Fan Boost', 'custom')]",
          r.get('pre_fce'))
    check('HUNT-264: before SC Start the set is lead, '
          'Drop, customs (no spacer)',
          r.get('pre_scs')
          == "[('Second Crack Start', 'primary'),"
          " ('Drop', 'secondary'),"
          " ('Fan Boost', 'custom')]",
          r.get('pre_scs'))
    check('HUNT-264: before SC End the set is lead, '
          'Drop, customs (no spacer)',
          r.get('pre_sce')
          == "[('Second Crack End', 'primary'),"
          " ('Drop', 'secondary'),"
          " ('Fan Boost', 'custom')]",
          r.get('pre_sce'))
    check('HUNT-264: after SC End the set is lead, '
          'spacer, customs',
          r.get('post_sce') == "[('Drop', 'primary'),"
          " ('', 'spacer'), ('Fan Boost', 'custom')]",
          r.get('post_sce'))
    check('HUNT-264: the Idle set is unchanged '
          '(Charge alone, no spacer)',
          r.get('idle') == "[('Charge', 'primary')]",
          r.get('idle'))


DOCK_BOXES_JS = r"""
() => {
  const out = {};
  document.querySelectorAll('button').forEach(b => {
    if (b.offsetParent === null) return;
    let n = b, dock = false;
    for (let i = 0; i < 14 && n; i++) {
      if (String(n.className).includes('controldock')) {
        dock = true; break;
      }
      n = n.parentElement;
    }
    if (!dock) return;
    const r = b.getBoundingClientRect();
    if (r.width === 0) return;
    const t = (b.textContent || '').trim();
    out[t] = {x: Math.round(r.x), y: Math.round(r.y),
      w: Math.round(r.width), h: Math.round(r.height),
      vis: getComputedStyle(b).visibility};
  });
  return out;
}
"""


HDR_JS = r"""
() => {
  const btn = [...document.querySelectorAll('button')]
    .find(b => (b.textContent || '').trim() === 'New Roast'
          && b.offsetParent !== null);
  if (!btn) return {err: 'no btn'};
  let row = btn;
  for (let i = 0; i < 6 && row; i++) {
    row = row.parentElement;
    if (row && (row.textContent || '')
          .includes('Roaster Controls')
        && (row.textContent || '').includes('New Roast')
        && row.querySelectorAll(':scope > *').length
           === 3) break;
  }
  if (!row) return {err: 'no row'};
  const kids = [];
  row.querySelectorAll(':scope > *').forEach(el => {
    const r = el.getBoundingClientRect();
    kids.push({t: (el.textContent || '').trim()
      .slice(0, 18), x: Math.round(r.x),
      w: Math.round(r.width)});
  });
  return {kids};
}
"""


def _click(pg, name):
    btn = pg.locator('button').filter(has_text=name).first
    btn.scroll_into_view_if_needed(timeout=20000)
    btn.click(timeout=20000)


def ui_pill_checks():
    from playwright.sync_api import sync_playwright
    P.write_tags([(TM, 'Dark')])
    try:
        for width in (360, 320):
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                ctx = browser.new_context(
                    viewport={'width': width,
                              'height': 800})
                pg = R5.open_page(ctx, '/')
                pg.wait_for_timeout(2200)
                pg.evaluate("""() => {
                  const el = document.querySelector(
                    '.psc-roast-content');
                  if (el) el.scrollTop = 1500; }""")
                pg.wait_for_timeout(700)
                seen = {}
                for mode in ('Off', 'Roast', 'Cool'):
                    P.write_tags([(B + '/Mode', mode)])
                    pg.wait_for_timeout(900)
                    seen[mode] = pg.evaluate(
                        HDR_JS).get('kids')
                ok = all(seen[m] for m in seen)
                if ok:
                    pill = {m: seen[m][1] for m in seen}
                    btn = {m: seen[m][2] for m in seen}
                    head = {m: seen[m][0] for m in seen}
                    check('HUNT-265: the Mode pill reserves '
                          '55px in every mode (%dpx)'
                          % width,
                          all(pill[m]['w'] == 55
                              for m in pill), pill)
                    check('HUNT-265: the New Roast button '
                          'box is constant across modes '
                          '(%dpx)' % width,
                          len({(btn[m]['x'], btn[m]['w'])
                               for m in btn}) == 1, btn)
                    check('HUNT-265: the heading box is '
                          'constant across modes (%dpx)'
                          % width,
                          len({(head[m]['x'], head[m]['w'])
                               for m in head}) == 1, head)
                else:
                    check('HUNT-265: header measured '
                          '(%dpx)' % width, False, seen)
                browser.close()
    finally:
        P.write_tags([(B + '/Mode', 'Off'), (TM, 'System')])


def ui_dock_checks():
    from playwright.sync_api import sync_playwright
    pairs = []
    for i, nm in enumerate(CUSTOM_NAMES, start=1):
        pairs.append((B + '/CustomEvent%dName' % i, nm))
        pairs.append((B + '/CustomEvent%dEnabled' % i,
                      True))
    P.write_tags(pairs)
    P.write_tags([(TM, 'Dark')])
    try:
        for width in (360, 320):
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                ctx = browser.new_context(
                    viewport={'width': width,
                              'height': 800})
                pg = R5.open_page(ctx, '/')
                pg.wait_for_timeout(2500)
                _click(pg, 'Charge')
                P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Roasting', 30)
                pg.wait_for_timeout(2000)
                snaps = []
                snaps.append(pg.evaluate(DOCK_BOXES_JS))
                for label in ('Dry End', 'FC Start',
                              'FC End', 'SC Start',
                              'SC End'):
                    _click(pg, label)
                    pg.wait_for_timeout(1500)
                    snaps.append(pg.evaluate(
                        DOCK_BOXES_JS))
                for nm in CUSTOM_NAMES:
                    boxes = [s.get(nm) for s in snaps]
                    check('HUNT-264: custom %s... box '
                          'constant through the roast '
                          '(%dpx)' % (nm[:18], width),
                          all(b is not None for b in boxes)
                          and len({(b['x'], b['y'],
                                    b['w'], b['h'])
                                   for b in boxes}) == 1,
                          boxes)
                # Round 71 checker maintenance
                # (HUNT-493): Drop took the spacer
                # slot before Dry End and before FC
                # Start, so states 0 and 1 render Drop
                # visible in that box and only the
                # after SC End state carries the
                # hidden spacer.
                for i in (0, 1):
                    dr = snaps[i].get('Drop')
                    check('HUNT-493: Drop is rendered '
                          'visible in early state %d '
                          '(%dpx)' % (i, width),
                          dr is not None
                          and dr.get('vis') != 'hidden',
                          dr)
                sp = snaps[5].get('')
                check('HUNT-264: the spacer is '
                      'rendered hidden after SC End '
                      '(%dpx)' % width,
                      sp is not None
                      and sp.get('vis') == 'hidden',
                      sp)
                for i in (0, 1, 2, 3, 4):
                    check('HUNT-264: no spacer instance '
                          'in two action state %d (%dpx)'
                          % (i, width),
                          '' not in snaps[i],
                          list(snaps[i].keys()))
                _click(pg, 'Drop')
                P.wait_until(
                    lambda: P.tag(B + '/State')
                    == 'Dropped', 30)
                pg.wait_for_timeout(1200)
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
        undo = [(B + '/CustomEvent1Name', '')]
        for i in range(2, 5):
            undo.append((B + '/CustomEvent%dName' % i, ''))
        P.write_tags(undo)
        P.write_tags([(TM, 'System')])
        paths = ['[default]Roastery/PressSlots/Slot%02d'
                 % i for i in range(16)]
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
    ui_pill_checks()
    ui_dock_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
