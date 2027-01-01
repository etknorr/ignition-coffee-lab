"""Round 30 fresh hunt verification: HUNT-210 to HUNT-213.

HUNT-210 (batches._compare_events): rounds 27 to 29 read
every stored events member through _dict_or except this
one; it still did (doc or {}).get('events') or {} and
called .get on the result, so a batch whose stored
events member is a string or a list (a hand restored or
foreign written JSONB document) raised AttributeError
out of compare_dataset and broke the Compare button for
every selection including that batch, in either slot.
The member now reads through _dict_or: a junk member is
no stamped events, and the batch aligns on charge with
the usual fallback caption. Proven below on the pure
function, on compare_dataset in both slots, and end to
end through build_compare with a fake view.

HUNT-211 (artisan.profile_to_batch): the HUNT-127
no-samples rejection stopped at zero points, so a
profile collapsing to ONE point imported as a phantom
zero length batch (totalSec 0, all zero phases, one
series row, a 00:00 roast). Two shapes produce the
single point: a truncated recording (timex [0]) and a
descending timex whose samples all land before the
charge offset and are dropped by the t < 0 rule. The
rejection is now len(points) < 2 with the HUNT-127
message unchanged. One point derives nothing: no
duration, no RoR, no phases.

HUNT-212 (batches.build_csv_text): the CSV header
section is '#' comment lines, not CSV records, so the
HUNT-177 quoting cannot contain a line break there. A
newline inside a header text value (a bean name, from
typing or from an .alog import) split the comment and
landed in the file as a bare line ahead of the real
header, shaped exactly like a series data row to a
consumer that skips '#' lines. Header values now have
CR and LF flattened to spaces before quoting; the
series rows below are genuine records and keep the
HUNT-177 quoting.

HUNT-213 (Calculator ExpectedOutG expression tag,
setup_roastery_v4_tags.py): HUNT-90 clamped LossPct to
0..100 inside the expression, but ChargeG's sign flowed
straight through, so a negative charge weight (one typo
in the bidirectional BatchDetail calculator field) read
a negative ExpectedOutG and ExpectedOutOz. The
expression now carries the ActualLossPct guard shape
(HUNT-82): if ChargeG > 0, the product, else 0. The
live tag was updated by a targeted import at
Roastery/Calculator; the checks below read the live
expression back through the tag export and drive the
calculator tags.

Hunter B found no UI defect this round (90 DOM geometry
measurement passes: full simulated roasts at 360px in
both themes with a 95 character bean name and all four
custom events at 38 to 41 characters, alarm active,
mid-roast source switch, periscope off, ghost playback,
in-between widths 600/768/900, desktop spot checks;
zero non-sanctioned clipping, overflow or overlap).
The one observation, marker labels suppressed by the
chart when events are stamped seconds apart on the
fixed 12 minute axis, is the settled anti-overlap
behavior from rounds 17/23/26 (HUNT-195), not a defect.

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components; the
button_rule_checks below re-scan every view and fail
if any other component carries a DOM event handler.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0 events,
PressSlots empty, defaults restored, calculator tags
restored to their entry values).
"""
import json
import os
import subprocess
import sys
import time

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
TAGS = REPO + '/roastery/scripts/setup_roastery_v4_tags.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]
FIXTURES = [9930, 9931, 9932]
CALC = '[default]Roastery/Calculator'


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
    path = '/tmp/r30_%s.jy' % name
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
    tg = src(TAGS)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-210: _compare_events reads the events '
              'member through _dict_or (%s)' % tag,
              "events = _dict_or((doc or {}).get('events'))"
              in text)
        check('HUNT-212: CSV header values flatten CR/LF '
              '(%s)' % tag,
              "v.replace(chr(13), ' ')" in text
              and 'HUNT-212' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-211: import rejects a curve with '
              'fewer than two points (%s)' % tag,
              'if len(points) < 2:' in text
              and 'it has no temperature samples.' in text)
    check('HUNT-213: setup script guards ExpectedOutG on '
          'a positive charge',
          'if({[.]ChargeG} > 0 && {[.]ChargeG} '
          '<= 1000000000, {[.]ChargeG} * ' in tg
          and 'HUNT-213' in tg)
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


SNIPPET_PURE = """
    from roastery import batches, artisan
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:160],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    attempt('cmp_events_string',
            lambda: batches._compare_events(
                {'events': 'abc'}))
    attempt('cmp_events_list',
            lambda: batches._compare_events(
                {'events': [1, 2]}))
    attempt('cmp_events_ctrl',
            lambda: batches._compare_events(
                {'events': {'charge': {'t': 0},
                            'drop': {'t': 600}}}).get(
                'charge'))
    base = {'timex': [0, 30, 60, 90],
            'temp2': [400.0, 300.0, 350.0, 400.0],
            'temp1': [-1, -1, -1, -1],
            'timeindex': [0, 0, 0, 0, 0, 0, 3, 0],
            'mode': 'F'}
    attempt('import_ctrl',
            lambda: artisan.profile_to_batch(
                dict(base), 9901)[0]['batchNumber'])
    attempt('import_one_point',
            lambda: artisan.profile_to_batch(
                {'timex': [0], 'temp2': [400.0],
                 'temp1': [-1],
                 'timeindex': [0, 0, 0, 0, 0, 0, 0, 0],
                 'mode': 'F'}, 9901)[0]['batchNumber'])
    attempt('import_descending',
            lambda: artisan.profile_to_batch(
                {'timex': [90, 60, 30, 0],
                 'temp2': [400.0, 350.0, 300.0, 200.0],
                 'temp1': [-1, -1, -1, -1],
                 'timeindex': [0, 0, 0, 0, 0, 0, 3, 0],
                 'mode': 'F'}, 9901)[0]['batchNumber'])
    attempt('import_two_points',
            lambda: artisan.profile_to_batch(
                {'timex': [0, 30], 'temp2': [400.0, 350.0],
                 'temp1': [-1, -1],
                 'timeindex': [0, 0, 0, 0, 0, 0, 3, 0],
                 'mode': 'F'}, 9901)[0]['batchNumber'])
    RESULT = out
"""

SNIPPET_FIXTURES = """
    from roastery import batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:200],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    def cmp_rows(chosen):
        rows, caption, _ref, _info = (
            batches.compare_dataset(chosen))
        return 'rows=%d caption=%s' % (len(rows), caption)
    attempt('cmp_ctrl', lambda: cmp_rows(
        [('A', 1042), ('B', 1043)]))
    attempt('cmp_str_slot_a', lambda: cmp_rows(
        [('A', 9930), ('B', 1042)]))
    attempt('cmp_str_slot_b', lambda: cmp_rows(
        [('A', 1042), ('B', 9930)]))
    attempt('cmp_list_slot_a', lambda: cmp_rows(
        [('A', 9931), ('B', 1042)]))
    class C(object):
        pass
    def build_cmp(a, b):
        s = C()
        s.view = C()
        s.view.custom = C()
        cu = s.view.custom
        cu.cmpA = a
        cu.cmpB = b
        cu.cmpC = 0
        batches.build_compare(s)
        return 'rows=%d caption=%s' % (
            cu.compareDs.rowCount, cu.compareCaption)
    attempt('build_compare_junk', lambda: build_cmp(
        9930, 1042))
    attempt('build_compare_ctrl', lambda: build_cmp(
        1042, 1043))
    def csv_probe(n):
        name, text = batches.build_csv_text(n)
        lines = text.splitlines()
        hdr = [i for i, ln in enumerate(lines)
               if ln.startswith('time_sec,')]
        bare = [ln for ln in lines[:hdr[0]] if ln
                and not ln.startswith('#')] if hdr else ['?']
        return {'lines': len(lines), 'bare': bare,
                'beanline': [ln for ln in lines
                             if ln.startswith('# Bean')]}
    out['csv_ctrl'] = csv_probe(1042)
    out['csv_evil'] = csv_probe(9932)
    RESULT = out
"""


def stage_fixtures():
    """Copies of batch 1042's row (and series, for the
    compare fixtures) with one junk member each."""
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)

    def clone():
        return json.loads(json.dumps(base))

    variants = {}
    d = clone(); d['events'] = 'abc'; variants[9930] = d
    d = clone(); d['events'] = [1, 2]; variants[9931] = d
    d = clone()
    d['beanName'] = 'Evil\n0,0:00,999.0,99.0,9,9'
    variants[9932] = d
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
    for number in (9930, 9931, 9932):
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


def calc_checks():
    st, out = api('GET', '/tags/export',
                  params={'provider': 'default', 'type': 'json',
                          'path': 'Roastery/Calculator',
                          'recursive': 'true'})
    check('HUNT-213: Calculator folder exports', st == 200,
          st)

    def find(node, name):
        if isinstance(node, dict):
            if node.get('name') == name:
                return node.get('expression')
            for v in node.values():
                r = find(v, name)
                if r is not None:
                    return r
        elif isinstance(node, list):
            for v in node:
                r = find(v, name)
                if r is not None:
                    return r
        return None

    expr = find(out, 'ExpectedOutG') if st == 200 else None
    print('HUNT-213 live ExpectedOutG:', expr, flush=True)
    check('HUNT-213: live ExpectedOutG guards on a '
          'positive charge',
          expr is not None
          and expr.startswith('if({[.]ChargeG} > 0 && '
                            '{[.]ChargeG} <= 1000000000,'), expr)
    saved = dict((k, P.tag(CALC + '/' + k))
                 for k in ('ChargeG', 'LossPct', 'OutG'))
    try:
        P.write_tags([(CALC + '/ChargeG', -200.0),
                      (CALC + '/LossPct', 15.0)])
        time.sleep(2)
        got = P.tag(CALC + '/ExpectedOutG')
        got_oz = P.tag(CALC + '/ExpectedOutOz')
        check('HUNT-213: negative charge reads an '
              'expected out of 0.0', got == 0.0, got)
        check('HUNT-213: negative charge reads an '
              'expected out of 0.0 oz', got_oz == 0.0, got_oz)
        P.write_tags([(CALC + '/ChargeG', 200.0),
                      (CALC + '/LossPct', 15.0)])
        time.sleep(2)
        got = P.tag(CALC + '/ExpectedOutG')
        check('HUNT-213: control unchanged (200 g at 15 '
              'pct reads 170.0)', got == 170.0, got)
    finally:
        P.write_tags([(CALC + '/' + k, v)
                      for k, v in saved.items()])


def live_checks():
    r = run_snippet('pure', SNIPPET_PURE)
    check('HUNT-210: _compare_events reads a string '
          'events member as no stamped events',
          str(r.get('cmp_events_string', '')).startswith('ok'),
          r.get('cmp_events_string'))
    check('HUNT-210: _compare_events reads a list events '
          'member as no stamped events',
          str(r.get('cmp_events_list', '')).startswith('ok'),
          r.get('cmp_events_list'))
    check('HUNT-210: _compare_events control unchanged '
          '(charge reads 0.0)',
          r.get('cmp_events_ctrl') == 'ok: 0.0',
          r.get('cmp_events_ctrl'))
    check('HUNT-211: import control unchanged',
          r.get('import_ctrl') == 'ok: 9901',
          r.get('import_ctrl'))
    check('HUNT-211: a one point profile takes the '
          'designed no-samples rejection',
          str(r.get('import_one_point', '')).startswith(
              'raised ValueError: Not an Artisan roast '
              'profile'), r.get('import_one_point'))
    check('HUNT-211: a descending timex collapsing to '
          'one point takes the same rejection',
          str(r.get('import_descending', '')).startswith(
              'raised ValueError: Not an Artisan roast '
              'profile'), r.get('import_descending'))
    check('HUNT-211: a two point profile still imports',
          r.get('import_two_points') == 'ok: 9901',
          r.get('import_two_points'))

    stage_fixtures()
    try:
        r = run_snippet('fixtures', SNIPPET_FIXTURES)
        check('HUNT-210: compare control unchanged',
              str(r.get('cmp_ctrl', '')).startswith('ok'),
              r.get('cmp_ctrl'))
        for label in ('cmp_str_slot_a', 'cmp_str_slot_b',
                      'cmp_list_slot_a'):
            check('HUNT-210: compare survives a junk '
                  'events member (%s)' % label,
                  str(r.get(label, '')).startswith('ok'),
                  r.get(label))
        check('HUNT-210: the Compare button path '
              '(build_compare) survives the junk batch',
              str(r.get('build_compare_junk', ''))
              .startswith('ok'), r.get('build_compare_junk'))
        check('HUNT-210: build_compare control unchanged',
              str(r.get('build_compare_ctrl', ''))
              .startswith('ok'), r.get('build_compare_ctrl'))
        ctrl = r.get('csv_ctrl') or {}
        evil = r.get('csv_evil') or {}
        check('HUNT-212: CSV control has no bare lines '
              'above the table header', ctrl.get('bare') == [],
              ctrl)
        check('HUNT-212: a newline bean name adds no bare '
              'fake data row', evil.get('bare') == [], evil)
        check('HUNT-212: the export keeps the control '
              'line count', evil.get('lines')
              == ctrl.get('lines'),
              (evil.get('lines'), ctrl.get('lines')))
        bean = (evil.get('beanline') or [''])[0]
        check('HUNT-212: the bean name lands flattened '
              'on its own comment line',
              'Evil 0,0:00,999.0,99.0,9,9' in bean, bean)
    finally:
        unstage_fixtures()
    calc_checks()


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
