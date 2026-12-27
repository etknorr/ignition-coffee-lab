"""Round 38 fresh hunt verification: HUNT-256 to HUNT-260.

HUNT-256 (artisan._computed_for): the phase AUC writes
gated dry_phase_AUC on FC Start as well as Dry End, but
Artisan's computedProfileInformation computes the dry
AUC as ts(timeindex[0], DRY_time_idx) in its own try
block, from Charge and Dry End alone. A roast that
stamped Dry End and Drop but missed FC Start exported
no dry AUC. The dry write now gates on dry_idx alone;
the mid and finish gates keep both of their bounds
(the HUNT-91 rule).

HUNT-257 (batches._apply_events): an untouched event's
tempF rode verbatim through the carry branch, and the
drop branch fed a carried Drop temp to roast_degree's
bare float(), so a stored junk temp ('abc', a list) on
an event the edit never touched raised out of the
editor submit with nothing saved. The carried temp now
reads through the same finite and band guards the
payload branch applies and carries as no temp when it
does not read as a finite number inside 0 to 700 F.

HUNT-258 (batches.curve_auc): the charge temp base was
never coerced, and _update_submit passes the stored
charge tempF raw. In Jython's Python 2 ordering a
number is never greater than a string or a list, so
any string base (even the numeric '350' every sibling
consumer coerces) silently zeroed the integral, and
one editor save overwrote a correct stored AUC with
0.0. The base now reads through a local finite
coercion; an unreadable base takes the HUNT-143 first
sample fallback.

HUNT-259 (artisan.import_profile): the foreign file's
roastbatchnr rode verbatim into the import success
message, so a container value printed its Python repr
("(Artisan batch ['x'])") in the note and toast. It
now formats only when it reads as a number (as an int)
or as text; a container omits the parenthetical.

HUNT-260 (Roast dock actions repeater): the repeater
in Views/Controls and Views/ControlDock holds one row
of buttons outside a roast and two rows while
Roasting, so its box grew 49px to 96px at Charge and
shrank back at Drop, shifting the steppers and
everything below the Controls card by 47px in the
scroll content and riding the dock's own buttons 47px
up the screen. The repeater now carries the
roast-dock-repeater class (minHeight 96px, with the
matching advanced stylesheet rule), reserving the two
row height at all times, the HUNT-245 pattern.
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
CUSTOM_NAMES = [
    'Preheat Checkpoint Number One Verified',
    'Exhaust Temperature Safety Interlock',
    'Drum Pressure Equalization Point XY',
    'Second Crack Anticipation Marker Now',
]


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
    path = '/tmp/r38_%s.jy' % name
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
    a = src(ARTISAN)
    bd = src(BUILDER)
    css = src(CSS)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-256: dry AUC gates on dry_idx alone (%s)'
              % tag,
              "if dry_idx:\n        c['dry_phase_AUC']"
              in text and 'HUNT-256' in text)
        check('HUNT-256: mid AUC keeps both bounds (%s)'
              % tag,
              "if dry_idx and fc_idx:\n        "
              "c['mid_phase_AUC']" in text)
        check('HUNT-259: the import source number reads '
              'through the gates (%s)' % tag,
              '_nr = _finite_float(src_nr)' in text
              and 'HUNT-259' in text)
        check('HUNT-259: the verbatim message format is '
              'gone (%s)' % tag,
              "if src_nr:\n        msg += ' (Artisan batch "
              "%s)' % src_nr" not in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-257: the carried temp reads through '
              '_fin (%s)' % tag,
              "_tf = _fin(_e.get('tempF'))" in text
              and 'HUNT-257' in text)
        check('HUNT-258: the curve_auc base reads through '
              'a finite coercion (%s)' % tag,
              'base = _band(charge_temp_f)' in text  # HUNT-855
              and 'HUNT-258' in text)
        check('HUNT-258: the raw base read is gone (%s)'
              % tag,
              'base = charge_temp_f if charge_temp_f else ('
              not in text)
    check('HUNT-260: the builder STYLES dict carries the '
          'repeater reservation',
          "'roast-dock-repeater': {'minHeight': '96px'}"
          in bd)
    check('HUNT-260: both builder DockRepeaters carry '
          'the reservation class',
          bd.count('"classes": "roast-gap-8 '
                   'roast-dock-repeater"') == 2
          and 'HUNT-260' in bd)
    check('HUNT-260: the stylesheet reserves the two row '
          'height',
          '.psc-roast-dock-repeater { min-height: 96px; }'
          in css and 'HUNT-260' in css)
    for view in ('Controls', 'ControlDock'):
        rel = ('com.inductiveautomation.perspective/views'
               '/Views/%s/view.json' % view)
        text = src(os.path.join(PROJ, rel))
        check('HUNT-260: the %s repeater carries the '
              'reservation class' % view,
              '"classes": "roast-gap-8 roast-dock-repeater"'
              in text)
        check('deployment: gateway copy identical (%s)'
              % view,
              text == src(os.path.join(GW, rel)))
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'com.inductiveautomation.perspective'
                '/style-classes/roast-dock-repeater'
                '/style.json',
                'com.inductiveautomation.perspective'
                '/style-classes/roast-dock-repeater'
                '/resource.json'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-1],
              src(os.path.join(PROJ, rel))
              == src(os.path.join(GW, rel)))
    sj = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/style-classes/roast-dock-repeater/style.json'))
    check('HUNT-260: the style class carries minHeight '
          '96px',
          sj.get('base', {}).get('style', {}).get(
              'minHeight') == '96px', sj)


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


SNIPPET_LIB = """
    import sys
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            out[label] = 'ok: %s' % (unicode(fn())[:600],)
        except:
            out[label] = 'raised: %s' % (
                unicode(sys.exc_info()[1])[:250],)
    n = 200
    timex = [i * 3.0 for i in range(n)]
    def bt(i):
        if i <= 30:
            return 380.0 - 210.0 * i / 30.0
        if i <= 90:
            return 170.0 + 130.0 * (i - 30) / 60.0
        if i <= 150:
            return 300.0 + 85.0 * (i - 90) / 60.0
        if i <= 195:
            return 385.0 + 25.0 * (i - 150) / 45.0
        return 410.0
    temp2 = [bt(i) for i in range(n)]
    temp1 = [-1.0] * n
    doc = {'aucDetail': {'begin': 'TP', 'baseF': 212.0, 'fromEvent': False}, 'metadata': {}}
    def comp(ti):
        c = artisan._computed_for({}, timex, temp1, temp2, ti, 'F', doc)
        return dict((k, c.get(k)) for k in ('dry_phase_AUC', 'mid_phase_AUC', 'finish_phase_AUC'))
    attempt('no_fc', lambda: comp([0, 90, 0, 0, 0, 0, 195, 0]))
    attempt('ctrl', lambda: comp([0, 90, 150, 0, 0, 0, 195, 0]))
    attempt('no_dry', lambda: comp([0, 0, 150, 0, 0, 0, 195, 0]))
    BASE_C = (212.0 - 32.0) * 5.0 / 9.0
    def calc_auc(i):
        if i <= 0 or i >= len(timex):
            return 0.0
        dt = timex[i] - timex[i - 1]
        t1 = (temp2[i] - 32.0) * 5.0 / 9.0
        t2 = (temp2[i - 1] - 32.0) * 5.0 / 9.0
        ta = (max(0.0, t1) + max(0.0, t2)) / 2.0
        return max(0.0, ta - BASE_C) * dt
    def ts(a, b):
        return int(round(sum(calc_auc(i) for i in range(a, min(len(timex), b))) / 60.0))
    attempt('artisan_dry', lambda: ts(0, 90))
    attempt('artisan_mid', lambda: ts(90, 150))
    def mkdoc(drop_temp):
        return {'events': {'charge': {'t': 0, 'tempF': 392.0}, 'dryEnd': {'t': 240, 'tempF': 300.0}, 'fcStart': {'t': 480, 'tempF': 385.0}, 'drop': {'t': 600, 'tempF': drop_temp}}, 'totalSec': 600, 'phases': {}, 'metadata': {}, 'roastStart': '2026-01-01T00:00:00'}
    def apply_case(drop_temp):
        d = mkdoc(drop_temp)
        err = batches._apply_events(d, {'Ev_fcStart_t': '08:10'})
        return {'err': err, 'dropTempF': d.get('dropTempF'), 'degree': d.get('roastDegree'), 'ev_temp': (d['events'].get('drop') or {}).get('tempF')}
    attempt('junk_str', lambda: apply_case('abc'))
    attempt('junk_list', lambda: apply_case(['x']))
    attempt('num_str', lambda: apply_case('410'))
    attempt('ctrl410', lambda: apply_case(410.0))
    pts = [{'t': float(i * 10), 'bt': 300.0 + i * 2.0} for i in range(61)]
    attempt('auc_num', lambda: batches.curve_auc(pts, 350.0, None))
    attempt('auc_strnum', lambda: batches.curve_auc(pts, '350', None))
    attempt('auc_abc', lambda: batches.curve_auc(pts, 'abc', None))
    attempt('auc_list', lambda: batches.curve_auc(pts, ['x'], None))
    attempt('auc_none', lambda: batches.curve_auc(pts, None, None))
    def do_import(nr, uuid):
        timex2 = [i * 3.0 for i in range(20)]
        temp2b = [380.0 - i * 2.0 if i < 5 else 370.0 + (i - 5) * 3.0 for i in range(20)]
        p = {'mode': 'F', 'timex': timex2, 'temp2': temp2b, 'temp1': [-1.0] * 20, 'timeindex': [0, 0, 0, 0, 0, 0, 0, 0], 'beans': 'Probe Bean', 'roastbatchnr': nr, 'roastUUID': uuid}
        number, msg = artisan.import_profile(p, 'probe.alog')
        try:
            return {'number': number, 'msg': msg}
        finally:
            if number is not None:
                batches.delete_batch(number)
    attempt('imp_list', lambda: do_import(['x'], 'r38suite-uuid-0001'))
    attempt('imp_num', lambda: do_import(7, 'r38suite-uuid-0002'))
    RESULT = out
"""


def _ok_dict(text):
    """Parse the 'ok: {...}' payload of an attempt line
    back into a dict (Jython dict repr is Python repr)."""
    if not text.startswith('ok: '):
        return None
    try:
        return eval(text[4:], {'__builtins__': {}}, {})
    except Exception:
        return None


def live_checks():
    r = run_snippet('lib', SNIPPET_LIB)
    dry_ts = _ok_dict(r['artisan_dry'])
    check('HUNT-256 setup: Artisan ts replication runs',
          isinstance(dry_ts, int) and dry_ts > 0, r['artisan_dry'])
    no_fc = _ok_dict(r['no_fc'])
    check('HUNT-256: dry AUC present with Dry End and '
          'Drop stamped but no FC',
          no_fc is not None
          and no_fc.get('dry_phase_AUC') == dry_ts,
          r['no_fc'])
    check('HUNT-256: mid AUC still omitted without FC '
          '(HUNT-91 rule)',
          no_fc is not None
          and no_fc.get('mid_phase_AUC') is None,
          r['no_fc'])
    ctrl = _ok_dict(r['ctrl'])
    mid_ts = _ok_dict(r['artisan_mid'])
    check('HUNT-256: fully stamped control unchanged '
          '(dry and mid match Artisan)',
          ctrl is not None
          and ctrl.get('dry_phase_AUC') == dry_ts
          and ctrl.get('mid_phase_AUC') == mid_ts,
          r['ctrl'])
    no_dry = _ok_dict(r['no_dry'])
    check('HUNT-256: no Dry End still omits the dry AUC '
          '(settled HUNT-91 shape)',
          no_dry is not None
          and no_dry.get('dry_phase_AUC') is None,
          r['no_dry'])
    for label in ('junk_str', 'junk_list'):
        res = _ok_dict(r[label])
        check('HUNT-257: an untouched junk Drop temp '
              '(%s) saves cleanly as no temp' % label,
              res is not None and res.get('err') is None
              and res.get('ev_temp') is None,
              r[label])
    res = _ok_dict(r['num_str'])
    check('HUNT-257: a numeric string Drop temp coerces '
          'and sets the degree',
          res is not None and res.get('err') is None
          and res.get('dropTempF') == 410.0
          and res.get('degree') == 'City+',
          r['num_str'])
    res = _ok_dict(r['ctrl410'])
    check('HUNT-257: control Drop temp unchanged',
          res is not None and res.get('err') is None
          and res.get('dropTempF') == 410.0
          and res.get('degree') == 'City+',
          r['ctrl410'])

    def _num(label):
        t = r[label]
        if not t.startswith('ok: '):
            return None
        try:
            return float(t[4:])
        except Exception:
            return None

    auc_num = _num('auc_num')
    check('HUNT-258: numeric base control (204.17)',
          auc_num is not None and abs(auc_num - 204.17) < 0.5,
          r['auc_num'])
    auc_str = _num('auc_strnum')
    check('HUNT-258: a numeric string base coerces to '
          'the same AUC',
          auc_str is not None and auc_num is not None
          and abs(auc_str - auc_num) < 0.01,
          r['auc_strnum'])
    auc_none = _num('auc_none')
    for label in ('auc_abc', 'auc_list'):
        v = _num(label)
        check('HUNT-258: an unreadable base (%s) takes '
              'the first sample fallback, not 0.0' % label,
              v is not None and auc_none is not None
              and abs(v - auc_none) < 0.01 and v > 0,
              r[label])
    imp = _ok_dict(r['imp_list'])
    check('HUNT-259: a container roastbatchnr imports '
          'with no repr in the message',
          imp is not None and imp.get('number') is not None
          and "['x']" not in imp.get('msg', '')
          and '(Artisan batch' not in imp.get('msg', ''),
          r['imp_list'])
    imp = _ok_dict(r['imp_num'])
    check('HUNT-259: a numeric roastbatchnr still names '
          'the source batch',
          imp is not None
          and '(Artisan batch 7)' in imp.get('msg', ''),
          r['imp_num'])


MEASURE_REPEATERS = r"""
() => {
  const out = [];
  document.querySelectorAll(
    'div.psc-roast-dock-repeater').forEach(el => {
    if (el.offsetParent === null) return;
    const r = el.getBoundingClientRect();
    let kind = null;
    let n = el;
    for (let i = 0; i < 14 && n; i++) {
      const c = String(n.className);
      if (c.includes('controldock')) kind = 'dock';
      if (c.includes('scrollcol')) kind = 'page';
      n = n.parentElement;
    }
    if (!kind) return;
    out.push({kind: kind, h: Math.round(r.height)});
  });
  return out;
}
"""

SCROLL_TOP_JS = r"""
() => {
  const el = document.querySelector('.psc-roast-content');
  if (el) el.scrollTop = 0;
  window.scrollTo(0, 0);
}
"""

MEASURE_STEPPERS = r"""
() => {
  const out = {};
  document.querySelectorAll(
    'div.psc-roast-dock-repeater').forEach(el => {
    if (el.offsetParent === null) return;
    let kind = null;
    let n = el;
    for (let i = 0; i < 14 && n; i++) {
      const c = String(n.className);
      if (c.includes('controldock')) kind = 'dock';
      if (c.includes('scrollcol')) kind = 'page';
      n = n.parentElement;
    }
    if (!kind) return;
    let card = el;
    for (let i = 0; i < 4 && card; i++) {
      if (String(card.className).includes('psc-roast-card')
          || String(card.className).includes(
               'psc-roast-controldock')) break;
      card = card.parentElement;
    }
    if (!card) return;
    card.querySelectorAll('button').forEach(b => {
      if ((b.textContent || '').trim() !== '-') return;
      const r = b.getBoundingClientRect();
      out[kind] = Math.round(r.top);
    });
  });
  return out;
}
"""


def _heights(pg):
    rows = pg.evaluate(MEASURE_REPEATERS)
    out = {}
    for row in rows:
        out[row['kind']] = row['h']
    return out


def _measure(pg):
    """Scroll-controlled measurement: the Roast page
    scrolls inside .psc-roast-content, so force it to
    the top before reading positions (the round 36/37
    scroll artifact lesson)."""
    pg.evaluate(SCROLL_TOP_JS)
    pg.wait_for_timeout(600)
    return _heights(pg), pg.evaluate(MEASURE_STEPPERS)


def _click(pg, name):
    btn = pg.locator('button').filter(has_text=name).first
    btn.scroll_into_view_if_needed(timeout=20000)
    btn.click(timeout=20000)


def ui_checks():
    from playwright.sync_api import sync_playwright
    pairs = []
    for i, nm in enumerate(CUSTOM_NAMES, start=1):
        pairs.append((B + '/CustomEvent%dName' % i, nm))
        pairs.append((B + '/CustomEvent%dEnabled' % i, True))
    P.write_tags(pairs)
    try:
        for width in (320, 360):
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                ctx = browser.new_context(
                    viewport={'width': width, 'height': 800})
                pg = R5.open_page(ctx, '/')
                pg.wait_for_timeout(2500)
                idle, y_idle = _measure(pg)
                check('HUNT-260: both repeaters reserve '
                      '96px at Idle (%dpx)' % width,
                      idle.get('page') == 96
                      and idle.get('dock') == 96, idle)
                _click(pg, 'Charge')
                ok = P.wait_until(
                    lambda: P.tag(B + '/State') == 'Roasting',
                    30)
                pg.wait_for_timeout(2000)
                roasting, y_roast = _measure(pg)
                check('HUNT-260: repeater heights unchanged '
                      'at Charge (%dpx)' % width,
                      bool(ok) and roasting == idle,
                      roasting)
                check('HUNT-260: the steppers do not move '
                      'at Charge (%dpx)' % width,
                      y_idle.get('page') is not None
                      and y_roast == y_idle,
                      (y_idle, y_roast))
                _click(pg, 'Dry End')
                pg.wait_for_timeout(1200)
                _click(pg, 'FC Start')
                pg.wait_for_timeout(1200)
                _click(pg, 'Drop')
                P.wait_until(
                    lambda: P.tag(B + '/State') == 'Dropped',
                    30)
                pg.wait_for_timeout(1500)
                dropped, y_drop = _measure(pg)
                check('HUNT-260: repeater heights unchanged '
                      'at Drop (%dpx)' % width,
                      dropped == idle, dropped)
                check('HUNT-260: the steppers do not move '
                      'at Drop (%dpx)' % width,
                      y_drop == y_idle, (y_idle, y_drop))
                try:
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
                except Exception as e:
                    print(' ui cleanup drive:', str(e)[:120],
                          flush=True)
                browser.close()
    finally:
        undo = [(B + '/CustomEvent1Name', '')]
        for i in range(2, 5):
            undo.append((B + '/CustomEvent%dName' % i, ''))
        P.write_tags(undo)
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
    ui_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
