"""Round 28 fresh hunt verification: HUNT-201 to HUNT-203.

HUNT-201 (core._ror_buffer): HUNT-188 guarded the
_RoRLiveJson decode, but the decoded shape was still
trusted. A non-list ({"a": 1}, "hello", 123) or a junk
entry ([123], [[now]], [[now, "xyz"]]) raised out of
_live_ror, which on_bean_temp calls unguarded, and the
raise landed before the buffer rewrite, so the corrupt
value re-raised on every BeanTempF change for the rest
of the roast. The buffer now sanitizes with the
HUNT-189 _bg_pairs rule: a non-list reads as an empty
buffer, and an entry counts only when both its time
and its temp read as finite numbers.

HUNT-202 (core.evaluate_alarms): HUNT-187 gave the
playback fired set an isinstance guard; the alarm
fired set, decoded twice (Complete and Roasting
branches), never got it. A decoded string, object or
number raised on the membership test or append, and
because evaluate_alarms sits mid-_live_analytics,
every publisher behind it (bg deviation, playback,
suggestions, analyzer, RoR display, phase label, dock
actions, stats line) froze for the rest of the roast.
Both decodes now read a non-list as an empty set.

HUNT-203 (batches.detail_startup,
batches._detail_reference_lines): both decoded
DetailDocJson with no guard at all. This build's
jsonDecode returns plain non-JSON scalars as-is (the
isinstance checks handled those), but a brace-malformed
string ('{bad') throws a Java JSONException, which
only a bare except catches (the HUNT-164 fact), and
HUNT-188's widening covered core only. Both sites now
decode under a bare except and read a failure as an
empty document, and detail_startup's header falls back
to the selected batch number when the staged document
carries none (a foreign empty document printed
'Batch None').

Hunter B found no UI defect this round (40+ measured
passes, full simulated roasts at 360px in both themes
with a 55-character bean name and a 35-character
custom event name, alarm-active, source switch and
periscope-off mid-roast, ghost playback prompt, empty
curve detail; zero non-sanctioned clipping, zero
overflow, zero leaf overlap). The ui_checks below
prove the HUNT-203 BatchDetail page renders end to
end in a real session at 360px in both themes with a
brace-malformed staged document.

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
SHOTS = os.path.join(LAB, 'r28-screenshots')
FAILS = []
PASSES = [0]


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
    path = '/tmp/r28_%s.jy' % name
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
    c = src(CORE)
    b = src(BATCHES)
    bd = src(BUILDER)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-201: _ror_buffer reads a non-list '
              'buffer as empty (%s)' % tag,
              'if not isinstance(samples, list):' in text)
        check('HUNT-201: _ror_buffer keeps only finite '
              'number pairs (%s)' % tag,
              'and _finite(s[0]) and _finite(s[1])]'
              in text)
        check('HUNT-202: evaluate_alarms guards both '
              'fired decodes (%s)' % tag,
              # HUNT-255 (polish round 37): both alarm
              # branches (and playback) now read the
              # fired set through _fired_keys, which
              # carries the HUNT-188 bare except and
              # this non-list rule in one place; the
              # coverage of both decodes is unchanged.
              'if not isinstance(fired, list):' in text
              and text.count('_fired_keys(vals[') >= 2)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-203: both DetailDocJson decodes are '
              'guarded (%s)' % tag,
              text.count('HUNT-203 (polish round 28)')
              >= 3)
        check('HUNT-203: detail header falls back to '
              'the selected number (%s)' % tag,
              # HUNT-249 (polish round 36) reads the
              # number through _scalar_or, so a container
              # batchNumber falls back too; the fallback
              # to the selected number is unchanged.
              "_scalar_or(doc.get('batchNumber')) or number"
              in text)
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


SNIPPET_ROR = """
    from roastery import core
    out = {}
    now = long(system.date.now().getTime())
    def trial(label, raw):
        system.tag.writeBlocking(
            [core.B + '/_RoRLiveJson'], [raw])
        try:
            out[label] = repr(core._live_ror(300.0, now))
        except BaseException as e:
            out[label] = 'raised %s' % type(e).__name__
    trial('ctrl', system.util.jsonEncode(
        [[now-5000, 290.0], [now, 295.0]]))
    trial('dict', '{"a": 1}')
    trial('string', '"hello"')
    trial('number', '123')
    trial('entry_number', '[123]')
    trial('entry_string_temp', system.util.jsonEncode(
        [[now, 'xyz']]))
    trial('entry_short', system.util.jsonEncode([[now]]))
    trial('entry_dict', '[{"t": 1}]')
    trial('mixed_junk', system.util.jsonEncode(
        [[now-5000, 290.0], [now, 'xyz']]))
    raw = system.tag.readBlocking(
        [core.B + '/_RoRLiveJson'])[0].value
    dec = system.util.jsonDecode(raw)
    out['healed'] = isinstance(dec, list) and all(
        isinstance(s, list) and len(s) == 2
        and core._finite(s[0]) and core._finite(s[1])
        for s in dec)
    system.tag.writeBlocking(
        [core.B + '/_RoRLiveJson'], [''])
    RESULT = out
"""

SNIPPET_ALARM = """
    from roastery import core
    out = {}
    defs = [{'name': 'MsgHit', 'enabled': True,
             'guard': 'None', 'offsetSec': 0,
             'source': 'BT', 'cond': '>=', 'value': 0,
             'message': 'HitMsg', 'action': 'Message'}]
    snap = {}
    for t in ('AlarmDefsJson', 'State', 'StartTime',
              '_AlarmFiredJson', 'AlarmText',
              'AlarmActive'):
        snap[t] = system.tag.readBlocking(
            [core.B + '/' + t])[0].value
    system.tag.writeBlocking(
        [core.B + '/AlarmDefsJson'],
        [system.util.jsonEncode(defs)])
    system.tag.writeBlocking(
        [core.B + '/State', core.B + '/StartTime'],
        ['Roasting', system.date.now()])
    def trial(label, raw):
        system.tag.writeBlocking(
            [core.B + '/_AlarmFiredJson'], [raw])
        try:
            core.evaluate_alarms()
            out[label] = repr(system.tag.readBlocking(
                [core.B + '/AlarmText'])[0].value)
        except BaseException as e:
            out[label] = 'raised %s' % type(e).__name__
    trial('ctrl_empty', '')
    trial('ctrl_list', '[0]')
    trial('string_fired', '"x"')
    trial('dict_fired', '{"0": true}')
    trial('number_fired', '123')
    system.tag.writeBlocking([core.B + '/State'],
                             ['Complete'])
    def trial_c(label, raw):
        system.tag.writeBlocking(
            [core.B + '/_AlarmFiredJson'], [raw])
        try:
            core.evaluate_alarms()
            out[label] = repr(system.tag.readBlocking(
                [core.B + '/AlarmText'])[0].value)
        except BaseException as e:
            out[label] = 'raised %s' % type(e).__name__
    trial_c('complete_string', '"x"')
    trial_c('complete_number', '123')
    trial_c('complete_dict', '{"0": true}')
    for t, v in snap.items():
        system.tag.writeBlocking([core.B + '/' + t], [v])
    RESULT = out
"""

SNIPPET_DETAIL = """
    from roastery import batches
    out = {}
    snap = system.tag.readBlocking(
        [batches.DETAIL_JSON])[0].value
    class FakeSelf(object):
        pass
    class V(object):
        pass
    class CV(object):
        pass
    def mk():
        s = FakeSelf()
        s.view = V()
        s.view.custom = CV()
        return s
    def attempt(label, fn):
        try:
            out[label] = repr(fn())
        except BaseException as e:
            out[label] = 'raised %s' % type(e).__name__
    attempt('ctrl_ref_count',
            lambda: len(batches.detail_reference_lines()))
    system.tag.writeBlocking([batches.DETAIL_JSON],
                             ['{bad'])
    attempt('ref_lines',
            lambda: batches.detail_reference_lines())
    attempt('ref_lines_compact',
            lambda: batches.detail_reference_lines_compact())
    s = mk()
    attempt('startup',
            lambda: batches.detail_startup(s)
            or s.view.custom.titleText)
    system.tag.writeBlocking(
        [batches.DETAIL_JSON],
        [system.util.jsonEncode({})])
    s2 = mk()
    attempt('startup_empty_doc',
            lambda: batches.detail_startup(s2)
            or s2.view.custom.titleText)
    system.tag.writeBlocking([batches.DETAIL_JSON],
                             [snap])
    RESULT = out
"""


def live_checks():
    r = run_snippet('ror', SNIPPET_ROR)
    ctrl = r.get('ctrl', '')
    check('HUNT-201: control buffer still derives RoR',
          ctrl.startswith('47.5'), ctrl)
    for label in ('dict', 'string', 'number',
                  'entry_number', 'entry_string_temp',
                  'entry_short', 'entry_dict'):
        check('HUNT-201: junk buffer %s reads as empty'
              % label, r.get(label) == 'None',
              r.get(label))
    mixed = r.get('mixed_junk', '')
    check('HUNT-201: mixed buffer derives from the '
          'surviving pair', mixed.startswith('41.1'),
          mixed)
    check('HUNT-201: the buffer heals on the next '
          'temp change', r.get('healed') is True,
          r.get('healed'))

    r = run_snippet('alarm', SNIPPET_ALARM)
    for label in ('ctrl_empty', 'ctrl_list',
                  'string_fired', 'dict_fired',
                  'number_fired'):
        check('HUNT-202: Roasting latch publishes '
              '(%s)' % label,
              'HitMsg' in str(r.get(label)),
              r.get(label))
    for label in ('complete_string', 'complete_number',
                  'complete_dict'):
        check('HUNT-202: Complete branch survives '
              '(%s)' % label,
              not str(r.get(label)).startswith('raised'),
              r.get(label))

    run_snippet('stage1042', """
        from roastery import batches
        batches.stage_detail(1042)
        RESULT = {'staged': True}
    """)
    r = run_snippet('detail', SNIPPET_DETAIL)
    check('HUNT-203: control staged document yields '
          'reference lines', r.get('ctrl_ref_count')
          == '2', r.get('ctrl_ref_count'))
    check('HUNT-203: brace-malformed doc, reference '
          'lines read empty', r.get('ref_lines') == '[]',
          r.get('ref_lines'))
    check('HUNT-203: brace-malformed doc, compact '
          'reference lines read empty',
          r.get('ref_lines_compact') == '[]',
          r.get('ref_lines_compact'))
    check('HUNT-203: brace-malformed doc, startup '
          'completes with the selected number',
          r.get('startup') == "'Batch 1042 - '",
          r.get('startup'))
    check('HUNT-203: empty staged doc, header falls '
          'back to the selected number',
          r.get('startup_empty_doc') == "'Batch 1042 - '",
          r.get('startup_empty_doc'))


def ui_checks():
    """HUNT-203 end to end: BatchDetail renders in a
    real session at 360px in both themes with a
    brace-malformed DetailDocJson staged (the startup
    and both chart transforms run on it)."""
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    TM = '[default]Roastery/AppSettings/ThemeMode'
    DJ = '[default]Roastery/DetailDocJson'
    run_snippet('stage1042ui', """
        from roastery import batches
        batches.stage_detail(1042)
        RESULT = {'staged': True}
    """)
    snap = run_snippet('snapdoc', """
        out = system.tag.readBlocking(
            ['[default]Roastery/DetailDocJson'])[0].value
        RESULT = {'raw': out}
    """)['raw']
    try:
        P.write_tags([(DJ, '{bad')])
        with sync_playwright() as pw:
            for theme in ('Dark', 'Light'):
                P.write_tags([(TM, theme)])
                browser = R5.launch(pw)
                ctx = browser.new_context(
                    viewport={'width': 360, 'height': 740},
                    timezone_id='America/Denver')
                try:
                    page = R5.open_page(
                        ctx, '/log/detail')
                    page.wait_for_timeout(1800)
                    text = page.evaluate(
                        "document.body.innerText")
                    check('HUNT-203: BatchDetail renders '
                          'with a brace-malformed staged '
                          'doc at 360 %s' % theme,
                          'Batch 1042' in text,
                          (text or '')[:160])
                    page.screenshot(
                        path=os.path.join(
                            SHOTS,
                            'r28-detail-bracebad-360-%s.png'
                            % theme.lower()),
                        timeout=60000)
                finally:
                    try:
                        ctx.close()
                    except Exception:
                        pass
                    try:
                        browser.close()
                    except Exception:
                        pass
    finally:
        P.write_tags([(DJ, snap)])
        P.write_tags([(TM, 'System')])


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
    ui_checks()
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
