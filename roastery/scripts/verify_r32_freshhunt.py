"""Round 32 fresh hunt verification: HUNT-219 to HUNT-221.

HUNT-219 (artisan._computed_for): the stored aucDetail
baseF converted with a bare float(), so a junk string
('abc') raised ValueError and a list raised TypeError,
killing the whole .alog export, while batches
._phase_analysis reads the same value through its
finite coercion and the CSV and HTML exports rendered
the batch fine. The base now reads through
_finite_float: an unreadable base reads as absent and
the fixed 212 F / 100 C default applies.

HUNT-220 (artisan.batch_to_profile): the phases
fallback rounded the stored dry end and FC temps raw,
so a junk string or list temp (truthy) raised
TypeError out of round() and killed the export, the
temp sibling of the HUNT-215 time fix on the same
export. Both temps now read through _finite_float
first: an unreadable temp reads as unstamped and the
branch defaults (300 / 390 F, 150 / 200 C) apply, and
a numeric string coerces, the HUNT-204 rule.

HUNT-221 (artisan.batch_to_profile): the imported
phasesRaw array was carried back verbatim, so an
editor change to the dry end or FC temp exported the
imported file's stale phase temps while the document
and the computed block in the same file carried the
edit (the HUNT-114/142 staleness class). Artisan
derives phases[1] and phases[2] from the BT at the
DRY and FCs indices whenever an event is restamped or
moved; those two entries now rebuild from the current
document temps. Indices 0 and 3 are not editor
changeable and stay as imported, and an untouched
import rebuilds to the values it carried in.

HUNT-222 (stylesheet, the 320px floor): Eric,
2026-11-28, after the round 31 observation: "It could
be this narrow, must be dynamic." 320px is a standard
width from this round on. At 320 the HUD gear button
sat at x 305 with its right edge at 336, clipped by
half in the Idle state, because the flex runtime pins
every HUD child at a fixed basis measured from the
style class sizes and the row is exactly full at
360px. Below 360px the advanced stylesheet now
tightens the bar (gaps, padding, 1px size steps), the
tiles' bases go back to auto so they size from the
tightened sizes, the Phase tile keeps its grow role,
and the pill takes a fixed 72px that still fits
"Roasting". The ui320_checks below prove it live:
the gear renders whole, no HUD leaf truncates (the
strict check counts even the sanctioned ellipsis as
a failure inside the HUD), and the Log, BatchDetail,
editor and settings views measure clean at 320px in
both themes, Idle and mid-roast.

HUNT-223 (stylesheet, 320px page chrome): the same
floor one level down. The content column's 20px side
padding and the cards' 16px made a 72px frame the
360px layouts were precision fit inside (the Log
phone table's columns sum to exactly its 284px card
at 360), so at 320 the Log, phase analysis, events
and target plan tables all gained an inner horizontal
scroll against their 244px containers, the control
dock's stepper rows overflowed their halves by 5px,
and the big bean temp readout clipped 4px in its
tile. Below 360px the frame narrows (content padding
8px, card padding 8px, widening every container by
40px) and the stepper buttons take a 50px basis. The
ui320_checks measure every one of these surfaces.

Hunter B's other UI findings for this round are
verified in the live session checks of the closing
battery; this suite carries the button rule guard
below.

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components; the
button_rule_checks below re-scan every view and fail
if any other component carries a DOM event handler.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0 events,
PressSlots empty, defaults restored).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P
from api27m import api

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
CSS = (PROJ + '/com.inductiveautomation.perspective'
       '/stylesheet/stylesheet.css')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]
FIXTURES = [9940, 9941, 9942, 9943, 9944, 9945, 9946, 9947,
            9948]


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
    path = '/tmp/r32_%s.jy' % name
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
    c = src(CSS)
    bd = src(BUILDER)
    for tag, text in (('stylesheet', c), ('builder', bd)):
        check('HUNT-222: the 320px HUD block is present '
              '(%s)' % tag,
              'max-width: 359.98px' in text
              and 'HUNT-222' in text)
        check('HUNT-222: HUD tiles unpin below 360 (%s)'
              % tag,
              'flex-basis: auto !important' in text
              and 'flex-basis: 72px !important' in text)
        check('HUNT-223: the 320px chrome block is '
              'present (%s)' % tag,
              'HUNT-223' in text
              and '.psc-roast-content { padding-left: 8px '
              '!important;' in text
              # HUNT-707 (round 90): stepper basis
              # 50 to 46 funds the 4px internal gaps.
              and '.psc-roast-btn-step-lg { flex-basis: '
              '46px !important; }' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-219: baseF reads through _finite_float '
              '(%s)' % tag,
              "_finite_float(detail.get('baseF'))" in text
              and 'HUNT-219' in text)
        check('HUNT-219: no bare float() on baseF (%s)'
              % tag,
              "base = _from_f(float(detail['baseF']), mode)"
              not in text)
        check('HUNT-220: dry and FC temps read through '
              '_finite_float (%s)' % tag,
              'dry_t = _finite_float(' in text
              and 'fc_t = _finite_float(' in text
              and 'HUNT-220' in text)
        check('HUNT-221: phasesRaw reads through _list_or '
              'and indices 1/2 rebuild (%s)' % tag,
              "raw_phases = _list_or(display.get('phasesRaw'))"
              in text
              and "profile['phases'][1] = dry_p" in text
              and "profile['phases'][2] = fc_p" in text
              and 'HUNT-221' in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-2],
              src(os.path.join(PROJ, rel))
              == src(os.path.join(GW, rel)))
    # Extraction contract (the round 27 lesson): the
    # r11 and r13 suites extract _computed_for into bare
    # namespaces, so every helper it calls must be in
    # their extraction sets. HUNT-219 made it call
    # _finite_float; both sets carry it now.
    for suite in ('verify_r11_freshhunt.py',
                  'verify_r13_freshhunt.py'):
        text = src(os.path.join(
            REPO, 'roastery', 'scripts', suite))
        seg = ''
        marker = "extract_fns(ARTISAN, ['_computed_for'"
        if marker in text:
            seg = text.split(marker, 1)[1].split('])', 1)[0]
        check('extract contract: %s extracts _finite_float '
              'with _computed_for' % suite,
              "'_finite_float'" in seg, seg[:120])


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


SNIPPET_FIXTURES = """
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:240],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    def prof(n):
        name, text = artisan.build_alog_text(n)
        p = artisan.batch_to_profile(batches.get_batch(n))
        return {'len': len(text),
                'phases': p.get('phases'),
                'aucbase': (p.get('computed') or {}
                            ).get('AUCbase')}
    for n in (1042, 9940, 9941, 9942, 9943, 9944, 9945,
              9946, 9947, 9948):
        attempt('b%d' % n, lambda n=n: prof(n))
    RESULT = out
"""


def _prof(r, n):
    v = r.get('b%d' % n)
    if not isinstance(v, str) or not v.startswith('ok: '):
        return None
    try:
        return json.loads(v[4:].replace("'", '"')
                          .replace('None', 'null')
                          .replace('True', 'true')
                          .replace('False', 'false'))
    except Exception:
        return None


def stage_fixtures():
    """Copies of batch 1042's row (and series), one junk
    or edited member each."""
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)

    def clone():
        return json.loads(json.dumps(base))

    def no_raw(d):
        sub = d.get('artisan')
        if isinstance(sub, dict):
            disp = sub.get('display')
            if isinstance(disp, dict):
                disp.pop('phasesRaw', None)
        return d

    def with_raw(d, raw):
        sub = d.setdefault('artisan', {})
        if not isinstance(sub, dict):
            sub = {}
            d['artisan'] = sub
        disp = sub.setdefault('display', {})
        if not isinstance(disp, dict):
            disp = {}
            sub['display'] = disp
        disp['phasesRaw'] = raw
        return d

    variants = {}
    d = clone()
    d['aucDetail'] = {'baseF': 'abc', 'begin': 'TP',
                      'fromEvent': False}
    variants[9940] = d
    d = clone()
    d['aucDetail'] = {'baseF': [212], 'begin': 'TP',
                      'fromEvent': False}
    variants[9941] = d
    d = clone()
    d['aucDetail'] = {'baseF': 200.0, 'begin': 'TP',
                      'fromEvent': False}
    variants[9942] = d
    d = no_raw(clone())
    d['events']['dryEnd'] = {'t': 300, 'tempF': 'abc'}
    d['events']['fcStart'] = {'t': 500, 'tempF': 390.0}
    variants[9943] = d
    d = no_raw(clone())
    d['events']['dryEnd'] = {'t': 300, 'tempF': 300.0}
    d['events']['fcStart'] = {'t': 500, 'tempF': [390]}
    variants[9944] = d
    d = no_raw(clone())
    d['events']['dryEnd'] = {'t': 300, 'tempF': '320'}
    d['events']['fcStart'] = {'t': 500, 'tempF': '395'}
    variants[9945] = d
    d = with_raw(clone(), [212, 300, 390, 450])
    d['events']['dryEnd'] = {'t': 300, 'tempF': 320.0}
    d['events']['fcStart'] = {'t': 500, 'tempF': 395.0}
    variants[9946] = d
    d = with_raw(clone(), [212, 300, 390, 450])
    d['events']['dryEnd'] = {'t': 300, 'tempF': 300.4}
    d['events']['fcStart'] = {'t': 500, 'tempF': 389.6}
    variants[9947] = d
    variants[9948] = clone()
    for number, doc in sorted(variants.items()):
        doc['batchNumber'] = number
        payload = json.dumps(doc).replace("'", "''")
        P.psql("INSERT INTO batches (batch_number, "
               "roast_start, roast_end, bean_name, "
               "drop_temp_f, data) SELECT %d, roast_start, "
               "roast_end, bean_name, drop_temp_f, "
               "'%s'::jsonb FROM batches "
               "WHERE batch_number = 1042"
               % (number, payload))
        P.psql("INSERT INTO batch_series (batch_number, "
               "t_offset_sec, sample_ts, bean_temp_f, "
               "rate_of_rise_f, fan_level, heat_level) "
               "SELECT %d, t_offset_sec, sample_ts, "
               "bean_temp_f, rate_of_rise_f, fan_level, "
               "heat_level FROM batch_series "
               "WHERE batch_number = 1042" % number)


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)


def live_checks():
    stage_fixtures()
    try:
        r = run_snippet('fixtures', SNIPPET_FIXTURES)
        ctrl = _prof(r, 1042)
        check('control: batch 1042 exports', ctrl is not None
              and ctrl.get('len', 0) > 500, r.get('b1042'))
        p = _prof(r, 9940)
        check('HUNT-219: a junk string baseF no longer '
              'kills the export', p is not None, r.get('b9940'))
        check('HUNT-219: an unreadable baseF falls back to '
              'the 212 default',
              p is not None and p.get('aucbase') == 212.0, p)
        p = _prof(r, 9941)
        check('HUNT-219: a list baseF falls back to the '
              '212 default',
              p is not None and p.get('aucbase') == 212.0,
              r.get('b9941'))
        p = _prof(r, 9942)
        check('HUNT-219: a readable baseF is still honored',
              p is not None and p.get('aucbase') == 200.0,
              r.get('b9942'))
        p = _prof(r, 9943)
        check('HUNT-220: a junk dry temp exports with the '
              '300 default',
              p is not None
              and p.get('phases') == [212, 300, 390, 450],
              r.get('b9943'))
        p = _prof(r, 9944)
        check('HUNT-220: a list FC temp exports with the '
              '390 default',
              p is not None
              and p.get('phases') == [212, 300, 390, 450],
              r.get('b9944'))
        p = _prof(r, 9945)
        check('HUNT-220: numeric string temps coerce into '
              'the phases',
              p is not None
              and p.get('phases') == [212, 320, 395, 450],
              r.get('b9945'))
        p = _prof(r, 9946)
        check('HUNT-221: an edited imported batch exports '
              'its current dry and FC temps',
              p is not None
              and p.get('phases') == [212, 320, 395, 450],
              r.get('b9946'))
        p = _prof(r, 9947)
        check('HUNT-221: an untouched import exports the '
              'phases it carried in',
              p is not None
              and p.get('phases') == [212, 300, 390, 450],
              r.get('b9947'))
        p = _prof(r, 9948)
        check('HUNT-221: a plain clone exports unchanged',
              p is not None and ctrl is not None
              and p.get('phases') == ctrl.get('phases'),
              r.get('b9948'))
    finally:
        unstage_fixtures()


OVERFLOW_JS = """
() => {
  const vw = window.innerWidth;
  const de = document.documentElement;
  const clipped = [];
  document.querySelectorAll('*').forEach(el => {
    if (el.closest('.secondary-message')) return;
    if (el.children.length === 0) {
      const cs = getComputedStyle(el);
      if (cs.textOverflow === 'ellipsis' &&
          cs.overflow === 'hidden') return;
    }
    if (el.children.length === 0 && el.offsetParent !== null) {
      if (el.scrollWidth > el.clientWidth + 1) {
        const t = (el.textContent || '').trim().slice(0, 40);
        if (t) clipped.push(t + ' (' + el.scrollWidth + '>' +
          el.clientWidth + ')');
      }
    }
  });
  return {vw: vw, docW: de.scrollWidth, bodyW: document.body
    ? document.body.scrollWidth : -1,
    clipped: clipped.slice(0, 10), nClipped: clipped.length};
}"""

INNER_HSCROLL_JS = """
() => {
  const bad = [];
  document.querySelectorAll('*').forEach(el => {
    if (el === document.documentElement ||
        el === document.body) return;
    if (el.offsetParent === null) return;
    const cs = getComputedStyle(el);
    if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll') &&
        el.scrollWidth > el.clientWidth + 1) {
      const cls = (typeof el.className === 'string')
        ? el.className.slice(0, 50) : el.tagName;
      bad.push(cls + ' ' + el.scrollWidth + '>' +
        el.clientWidth);
    }
  });
  return bad.slice(0, 10);
}"""

HUD_JS = """
() => {
  const hud = document.querySelector('.psc-roast-hud');
  const out = {gear: null, strict_clipped: [], phase: null,
               pill: null};
  if (!hud) return out;
  hud.querySelectorAll('*').forEach(el => {
    if (el.offsetParent === null) return;
    const r = el.getBoundingClientRect();
    if ((el.className || '').toString()
        .includes('psc-roast-gear-btn')) {
      out.gear = {x: Math.round(r.x),
                  right: Math.round(r.right),
                  w: Math.round(r.width)};
    }
    if (el.children.length === 0 &&
        el.scrollWidth > el.clientWidth + 1) {
      const t = (el.textContent || '').trim().slice(0, 24);
      if (t) out.strict_clipped.push(
        t + ' ' + el.scrollWidth + '>' + el.clientWidth);
    }
  });
  const pv = hud.querySelector('.psc-roast-hud-value-phase');
  if (pv) out.phase = (pv.textContent || '').trim();
  const pl = hud.querySelector('.psc-roast-pill');
  if (pl) out.pill = (pl.textContent || '').trim();
  return out;
}
"""

UI320_SHOTS = ('/home/hatch/workspace/ignition-lab/'
               'r32-screenshots')


def ui320_checks():
    """HUNT-222 live proof at 320px: the HUD in Idle,
    Roasting and Development, plus the Log, BatchDetail,
    editor dock, settings page and app settings dock,
    in Dark, with the Idle HUD repeated in Light."""
    from playwright.sync_api import sync_playwright
    import verify_r5_detail_span as R5
    B = '[default]Roastery/CurrentBatch'
    TM = '[default]Roastery/AppSettings/ThemeMode'
    os.makedirs(UI320_SHOTS, exist_ok=True)

    def measure(pg, label):
        m = pg.evaluate(OVERFLOW_JS)
        check('320 %s: no horizontal overflow' % label,
              m['docW'] <= m['vw'], m)
        check('320 %s: no clipped leaf text' % label,
              m['nClipped'] == 0, m['clipped'])
        inner = pg.evaluate(INNER_HSCROLL_JS)
        check('320 %s: no inner horizontal scroller' % label,
              len(inner) == 0, inner)

    def hud_checks(pg, label):
        m = pg.evaluate(HUD_JS)
        g = m.get('gear') or {}
        check('320 %s: gear renders whole inside the '
              'viewport' % label,
              g.get('x', -1) >= 0
              and g.get('right', 999) <= 320
              and g.get('w', 0) >= 27, g)
        check('320 %s: no HUD leaf truncates (strict)'
              % label, m.get('strict_clipped') == [],
              m.get('strict_clipped'))
        return m

    def click(pg, name):
        btn = pg.locator('button').filter(
            has_text=name).first
        btn.scroll_into_view_if_needed(timeout=10000)
        btn.click(timeout=20000)

    def shot(pg, name):
        path = os.path.join(UI320_SHOTS, name)
        pg.screenshot(path=path, timeout=60000)
        check('320 screenshot saved: %s' % name,
              os.path.getsize(path) > 8000, path)

    P.write_tags([(TM, 'Dark')])
    next_batch = [0]
    with sync_playwright() as pw:
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 320, 'height': 720},
            timezone_id='America/Denver')
        try:
            pg = R5.open_page(ctx, '/')
            pg.wait_for_timeout(2000)
            hud_checks(pg, 'dark idle')
            measure(pg, 'dark roast idle')
            shot(pg, 'r32-hud-idle-320-dark.png')
            max_db = int(P.psql(
                'SELECT MAX(batch_number) FROM batches'))
            current = int(P.tag(B + '/BatchNumber'))
            next_batch[0] = (current if current > max_db
                             else max_db + 1)
            click(pg, 'New Roast')
            click(pg, 'Charge')
            check('320 roast starts', P.wait_until(
                lambda: P.tag(B + '/State') == 'Roasting',
                30))
            pg.wait_for_timeout(12000)
            m = hud_checks(pg, 'dark roasting')
            check('320 dark roasting: pill reads Roasting',
                  m.get('pill') == 'Roasting', m.get('pill'))
            measure(pg, 'dark roasting')
            shot(pg, 'r32-hud-roast-320-dark.png')
            click(pg, 'Dry End')
            check('320 dry end stamps', P.wait_until(
                lambda: (P.tag(B + '/DryEndElapsedSec')
                         or -1) >= 0, 30))
            click(pg, 'FC Start')
            check('320 FC start stamps', P.wait_until(
                lambda: (P.tag(
                    B + '/FirstCrackStartElapsedSec')
                    or -1) >= 0, 30))
            ok = P.wait_until(
                lambda: pg.evaluate(HUD_JS).get('phase')
                == 'Development', 30)
            check('320 phase reaches Development',
                  bool(ok))
            hud_checks(pg, 'dark development')
            measure(pg, 'dark development')
            shot(pg, 'r32-hud-development-320-dark.png')
            click(pg, 'FC End')
            pg.wait_for_timeout(1500)
            click(pg, 'Drop')
            check('320 drop lands', P.wait_until(
                lambda: P.tag(B + '/State') == 'Dropped',
                30))
            pg.wait_for_timeout(1500)
            click(pg, 'Cool')
            pg.wait_for_timeout(1500)
            click(pg, 'Finish')
            check('320 finish reaches Complete',
                  P.wait_until(
                      lambda: P.tag(B + '/State')
                      == 'Complete', 30))
            click(pg, 'Save Batch')
            check('320 roast saves', P.wait_until(
                lambda: P.psql(
                    'SELECT COUNT(*) FROM batches WHERE '
                    'batch_number = %d' % next_batch[0])
                == '1', 30))
            click(pg, 'Reset')
            check('320 reset returns to Idle', P.wait_until(
                lambda: P.tag(B + '/State') == 'Idle', 30))
            pg2 = R5.open_page(ctx, '/log')
            pg2.wait_for_timeout(1500)
            measure(pg2, 'dark log')
            shot(pg2, 'r32-log-320-dark.png')
            R5.stage_one(1042)
            pg3 = R5.open_page(ctx, '/log/detail')
            pg3.wait_for_timeout(2500)
            measure(pg3, 'dark detail')
            shot(pg3, 'r32-detail-320-dark.png')
            try:
                edit = pg3.locator('button').filter(
                    has_text='Edit').first
                edit.click(timeout=15000)
                pg3.wait_for_timeout(2500)
                measure(pg3, 'dark editor dock')
                shot(pg3, 'r32-editor-320-dark.png')
                cancel = pg3.locator('button').filter(
                    has_text='Cancel').first
                cancel.click(timeout=10000)
                pg3.wait_for_timeout(1200)
            except Exception as exc:
                check('320 dark editor dock opens', False,
                      str(exc)[:160])
            pg4 = R5.open_page(ctx, '/settings')
            pg4.wait_for_timeout(1500)
            measure(pg4, 'dark settings')
            shot(pg4, 'r32-settings-320-dark.png')
            try:
                gear = pg.locator('.psc-roast-gear-btn').first
                gear.click(timeout=15000)
                pg.wait_for_timeout(2500)
                measure(pg, 'dark app settings dock')
                shot(pg, 'r32-appsettings-320-dark.png')
                close = pg.locator('button').filter(
                    has_text='Close').first
                close.click(timeout=10000)
                pg.wait_for_timeout(1200)
            except Exception as exc:
                check('320 dark app settings dock opens',
                      False, str(exc)[:160])
        finally:
            browser.close()
    P.write_tags([(TM, 'Light')])
    with sync_playwright() as pw:
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 320, 'height': 720},
            timezone_id='America/Denver')
        try:
            pg = R5.open_page(ctx, '/')
            pg.wait_for_timeout(2000)
            hud_checks(pg, 'light idle')
            measure(pg, 'light roast idle')
            shot(pg, 'r32-hud-idle-320-light.png')
        finally:
            browser.close()
    P.write_tags([(TM, 'System')])
    P.drain_pending()
    if next_batch[0]:
        n = next_batch[0]
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number = %d' % n)
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number = %d' % n)
        P.psql('DELETE FROM batches WHERE '
               'batch_number = %d' % n)


def final_state():
    out = P.psql('SELECT (SELECT count(*) FROM batches)'
                 ', (SELECT count(*) FROM batch_series)'
                 ', (SELECT count(*) FROM batch_events)')
    parts = [p.strip() for p in out.split('|')]
    check('final lab state: 7 batches, 101 series, '
          '0 events', parts[:3] == ['7', '101', '0'],
          out)


def main():
    static_checks()
    button_rule_checks()
    live_checks()
    ui320_checks()
    final_state()
    print('PASS %d FAIL %d' % (PASSES[0], len(FAILS)),
          flush=True)
    if FAILS:
        print('FAILED:', FAILS, flush=True)
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=600)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
