#!/usr/bin/env python3
"""Polish round 57 fresh hunting pass: a FEATURE
round. A fresh survey of Artisan 5.0.0 against the
app, plus the standing general pass (round 56's
alarm, playback and suggestion fixes under
regression, the live roast flow, chart and numbers
suites).

THE SURVEY (Hunter A, read in full against the
Artisan source at ~/workspace/artisan-src and the
docs survey of items 1 to 50): parity is effectively
complete for the SR800 setup. The ranked remainder:

  1. Manual per-curve time nudge in Compare
     (comparator.py setTimeoffset): Compare already
     aligns on a chosen event (round 8); a free nudge
     covers the missing-alignment-event case.
     Occasional use, small build. NOT BUILT: Eric's
     call whether it earns its place; recorded in
     the docs as the survey's one open candidate.
  2. Value-bearing event annotations on chart
     markers (canvas.py parseSpecialeventannotation):
     display polish that fights the standing
     no-overlapping-text rule at 360px. NOT BUILT.
  3. Profile Transposer (transposer.py): warping a
     foreign profile onto this roaster. Novelty for
     a roaster whose ghosts are his own batches, and
     the largest build on the list. NOT BUILT.
  4. Roast simulator training mode (simulator.py):
     rehearsing presses against a replayed profile.
     A training wheel; RoasterSim already covers
     the test-fixture need. NOT BUILT.
  5. Two-point rate-of-change calculator
     (calculator.py): the analyzer crosshair and
     per-phase average RoR already cover the need.
     NOT BUILT.

Checked and rejected in the survey: event
quantifiers (they would move Fan/Heat automatically,
against the manual-control design), autosave
(collides with the deliberate Save Batch flow and
its stock deduction), recent-roast quick access
(covered by Roast Again plus the schedule), phases
and AUC LCD modes (covered by the stats line, phase
bar and AUC tile), the ComputedProfileInformation
statistics block (every BT field already built; the
rest is ET or meter fields, settled skips), keyboard
shortcuts (no keyboard in the phone-remote loop),
tray notifications (Plus channel; banners cover it),
and the sampling interval dialog (the feed is push,
there is no polling interval to expose). Settled
skips stay skipped: ET and second-probe features,
PID, auto CHARGE/DROP, cupping, Extraction Yield,
Plus cloud.

One defect found and fixed:

  HUNT-412: evaluate_playback validated that a
  playback level is a whole number (HUNT-407) but
  never validated the level's RANGE or the event
  KIND, so junk staged into the hand-editable
  BackgroundEventsJson tag prompted impossible
  instructions mid-roast: 'Background: Fan -3',
  'Background: Fan 99', 'Background: Bogus 5',
  'Background: fan 5' (lowercase), and a boolean
  level True coerced to 'Background: Fan 1'. Each
  also spent the event's fired key. The evaluator
  now reads the kind through _text and requires
  exactly 'Fan', 'Heat' or 'Drop'; a Fan/Heat level
  must be a non-boolean whole number inside the
  SR800 range 1 to 9 (the stepper's clamp domain,
  and the domain the .alog import maps onto).
  Anything else skips the one event; valid events
  behind it still fire, and a skipped event spends
  no fired key.

The general pass (Hunter B) re-ran the round 56,
55, 53 and 52 suites live (73, 48, 72 and 54 checks,
all passing) and a full 360px simulated roast
(verify_r16_roast360, 55 checks), and probed extra
alarm and suggestion edges clean; this suite pins
HUNT-412 statically and live, re-runs the button
rule across every view, and verifies the clean
seed state at the end.

Run with wsvenv python from ~/workspace/ignition-lab.
Exits nonzero when any check fails.
"""

import ast
import glob
import json
import os
import re
import sys
import textwrap
import time

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402
from api27m import api  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery'
        '/core/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch/'
DEFS = B + 'AlarmDefsJson'

BASELINE_NAMES = ['High bean temp', 'Drop approaching',
                  'First crack watch']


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


def fn_body(text, name):
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) \
                and node.name == name:
            return ast.get_source_segment(text, node)
    return ''


# ------------------------------------------------------------ probe
PROBE_LINES = [
    "import system",
    "cmd = currentValue.value",
    "if cmd:",
    "    g = {'system': system}",
    "    res = None",
    "    try:",
    "        exec(cmd, g)",
    "        res = 'OK ' + system.util.jsonEncode(",
    "            g.get('RESULT'))",
    "    except Exception as e:",
    "        res = 'ERR ' + str(e)",
    "    system.tag.writeBlocking(",
    "        ['[default]R57Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R57Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R57Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R57Probe', 'tagType': 'Folder', 'tags': [
        {'name': 'Cmd', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'String',
         'value': '',
         'eventScripts': [{'eventid': 'valueChanged',
                           'script': PROBE_SCRIPT}]},
        {'name': 'Result', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'String',
         'value': ''},
        {'name': 'ResultSeq', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'Int4',
         'value': 0},
    ]}
    st, out = api('POST', '/tags/import',
                  body=json.dumps(folder),
                  params={'provider': 'default', 'type': 'json',
                          'collisionPolicy': 'Overwrite'},
                  ctype='application/octet-stream')
    assert st == 200, (st, out)
    _seq[0] = int(P.tag('[default]R57Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R57Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=60):
    P.write_tags([('[default]R57Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R57Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R57Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R57Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: ' + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


# ------------------------------------------------------- static pins
def static_checks():
    core = src(CORE)
    builder = src(BUILDER)
    pb = fn_body(core, '_playback_event_read')

    check('HUNT-412: the kind reads through _text before '
          'any branch',
          "kind = _text(e.get('kind'))" in pb
          and "if kind == 'Drop':" in pb)
    check('HUNT-412: kinds other than Fan/Heat/Drop skip '
          'the event',
          "if kind not in ('Fan', 'Heat'):" in pb)
    check('HUNT-412: a boolean level skips (float(True) '
          'used to prompt Fan 1)',
          'isinstance(raw_level, bool)' in pb
          and 'isinstance(raw_level, basestring)' in pb
          and 'lf = float(raw_level)' in pb)
    check('HUNT-412: the level must sit in the SR800 '
          'range 1 to 9',
          'if lvl < 1 or lvl > 9:' in pb)
    check('HUNT-407/680: fractional and string levels '
          'still skip (strict read)',
          'or lf != int(lf):' in pb
          and 'isinstance(raw_level, basestring)' in pb)
    check('HUNT-406 (kept): background_events returns '
          'time order',
          'return sorted([e for e in evs' in core
          and 'def _tkey(e):' in core)
    check('builder: build_background_events only ever '
          'generates Fan, Heat and Drop kinds',
          "ev = {'t': float(t), 'kind': 'Fan',"
          in core
          and "ev = {'t': float(t), 'kind': 'Heat',"
          in core
          and "ev = {'t': drop_t, 'kind': 'Drop',"
          in core)

    m = re.search(r"CORE_CODE = r'''(.*?)'''", builder,
                  re.S)
    check('builder CORE_CODE matches the repo library '
          'byte for byte',
          m is not None and m.group(1) == core)

    button_rule_checks()


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native ia.input.button components;
    a component carrying an events.dom entry of any kind
    must be an ia.input.button."""
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    buttons = [0]
    bad = []

    def walk(o):
        yield o
        if isinstance(o, dict):
            for v in o.values():
                for x in walk(v):
                    yield x
        elif isinstance(o, list):
            for v in o:
                for x in walk(v):
                    yield x

    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in walk(doc):
            if isinstance(o, dict) and 'type' in o:
                t = o.get('type')
                if t == 'ia.input.button':
                    buttons[0] += 1
                dom = (o.get('events') or {}).get('dom')
                if dom and t != 'ia.input.button':
                    bad.append('%s in %s' % (
                        o.get('meta', {}).get('name'), path))
    check('BUTTON RULE: no non-button component carries a '
          'dom event', not bad, bad[:3])
    check('BUTTON RULE: native buttons present across the '
          'views', buttons[0] >= 60, buttons[0])


# ------------------------------------------------- live: playback
SNIPPET_PLAYBACK = r"""
    import sys
    from roastery import core
    out = {}
    B = '[default]Roastery/CurrentBatch'
    MEM = ['PlaybackEnabled', 'State', 'PlaybackActive',
           '_PlaybackFiredJson', 'PlaybackText',
           'SimSeeking']
    paths = [B + '/' + m for m in MEM] + [
        core.BACKGROUND_EVENTS_TAG]
    orig = {}
    for pth, qv in zip(paths,
                       system.tag.readBlocking(paths)):
        orig[pth] = qv.value

    def attempt(label, fn):
        try:
            out[label] = fn()
        except:
            out[label] = 'raised: ' + str(
                sys.exc_info()[1])[:250]

    def setup(evs, fired=''):
        system.tag.writeBlocking(
            paths,
            [True, 'Roasting', False, fired, '',
             False,  # round 69: never restore a
             # leaked SimSeeking True from a prior suite
             system.util.jsonEncode(evs)])

    def read():
        q = system.tag.readBlocking(
            [B + '/PlaybackText', B + '/PlaybackActive',
             B + '/_PlaybackFiredJson'])
        return {'text': q[0].value or '',
                'active': bool(q[1].value),
                'fired': q[2].value or ''}

    def pb(evs, el=100):
        setup(evs)
        core.evaluate_playback(250.0, el)
        return read()

    def p_neg_level():
        return pb([{'t': 10, 'kind': 'Fan', 'level': -3}])

    def p_big_level():
        return pb([{'t': 10, 'kind': 'Fan', 'level': 99}])

    def p_zero_level():
        return pb([{'t': 10, 'kind': 'Fan', 'level': 0}])

    def p_ten_level():
        return pb([{'t': 10, 'kind': 'Heat', 'level': 10}])

    def p_bogus_kind():
        return pb([{'t': 10, 'kind': 'Bogus', 'level': 5}])

    def p_lower_kind():
        return pb([{'t': 10, 'kind': 'fan', 'level': 5}])

    def p_lower_drop():
        return pb([{'t': 10, 'kind': 'drop', 'level': None}])

    def p_container_kind():
        return pb([{'t': 10, 'kind': ['Fan'], 'level': 5}])

    def p_bool_level():
        return pb([{'t': 10, 'kind': 'Fan', 'level': True}])

    def p_valid_fan():
        return pb([{'t': 10, 'kind': 'Fan', 'level': 5}])

    def p_string_level():
        return pb([{'t': 10, 'kind': 'Fan', 'level': '5'}])

    def p_heat_bounds():
        setup([{'t': 10, 'kind': 'Heat', 'level': 9}])
        core.evaluate_playback(250.0, 100)
        r1 = read()
        setup([{'t': 10, 'kind': 'Heat', 'level': 1}])
        core.evaluate_playback(250.0, 100)
        r2 = read()
        return {'nine': r1, 'one': r2}

    def p_junk_then_valid():
        return pb([{'t': 10, 'kind': 'Fan', 'level': -3},
                   {'t': 20, 'kind': 'Heat', 'level': 3}])

    def p_drop_exact():
        return pb([{'t': 10, 'kind': 'Drop', 'level': None}])

    def p_drop_frac_level():
        return pb([{'t': 10, 'kind': 'Drop', 'level': 5.5}])

    def p_junk_spends_nothing():
        setup([{'t': 10, 'kind': 'Fan', 'level': 99}])
        core.evaluate_playback(250.0, 100)
        r1 = read()
        system.tag.writeBlocking(
            [core.BACKGROUND_EVENTS_TAG],
            [system.util.jsonEncode(
                [{'t': 10, 'kind': 'Fan', 'level': 5}])])
        core.evaluate_playback(250.0, 100)
        r2 = read()
        return {'after_junk': r1, 'after_valid': r2}

    for label, fn in [
            ('neg_level', p_neg_level),
            ('big_level', p_big_level),
            ('zero_level', p_zero_level),
            ('ten_level', p_ten_level),
            ('bogus_kind', p_bogus_kind),
            ('lower_kind', p_lower_kind),
            ('lower_drop', p_lower_drop),
            ('container_kind', p_container_kind),
            ('bool_level', p_bool_level),
            ('valid_fan', p_valid_fan),
            ('string_level', p_string_level),
            ('heat_bounds', p_heat_bounds),
            ('junk_then_valid', p_junk_then_valid),
            ('drop_exact', p_drop_exact),
            ('drop_frac_level', p_drop_frac_level),
            ('junk_spends_nothing', p_junk_spends_nothing)]:
        attempt(label, fn)
    system.tag.writeBlocking(
        paths, [orig[pth] for pth in paths])
    RESULT = out
"""


def _no_prompt(r):
    return isinstance(r, dict) and r.get('text') == '' \
        and r.get('active') is False


def playback_checks():
    out = probe(textwrap.dedent(SNIPPET_PLAYBACK))
    check('HUNT-412 live: Fan level -3 prompts nothing',
          _no_prompt(out.get('neg_level')), out.get('neg_level'))
    check('HUNT-412 live: Fan level 99 prompts nothing',
          _no_prompt(out.get('big_level')), out.get('big_level'))
    check('HUNT-412 live: Fan level 0 prompts nothing '
          '(outside the 1 to 9 domain)',
          _no_prompt(out.get('zero_level')),
          out.get('zero_level'))
    check('HUNT-412 live: Heat level 10 prompts nothing',
          _no_prompt(out.get('ten_level')), out.get('ten_level'))
    check('HUNT-412 live: kind Bogus prompts nothing',
          _no_prompt(out.get('bogus_kind')),
          out.get('bogus_kind'))
    check('HUNT-412 live: lowercase kind fan prompts '
          'nothing',
          _no_prompt(out.get('lower_kind')),
          out.get('lower_kind'))
    check('HUNT-412 live: lowercase kind drop prompts '
          'nothing',
          _no_prompt(out.get('lower_drop')),
          out.get('lower_drop'))
    check('HUNT-412 live: container kind prompts nothing',
          _no_prompt(out.get('container_kind')),
          out.get('container_kind'))
    check('HUNT-412 live: boolean level True prompts '
          'nothing (no Fan 1 coercion)',
          _no_prompt(out.get('bool_level')),
          out.get('bool_level'))
    r = out.get('valid_fan') or {}
    check('HUNT-412 live: a valid Fan 5 still prompts',
          r.get('text') == 'Background: Fan 5'
          and r.get('active') is True, r)
    r = out.get('string_level') or {}
    check('HUNT-680 live: string level 5 prompts '
          'nothing (strict read)',
          _no_prompt(out.get('string_level')),
          out.get('string_level'))
    r = out.get('heat_bounds') or {}
    check('HUNT-412 live: boundary levels 9 and 1 still '
          'fire',
          (r.get('nine') or {}).get('text')
          == 'Background: Heat 9'
          and (r.get('one') or {}).get('text')
          == 'Background: Heat 1', r)
    r = out.get('junk_then_valid') or {}
    check('HUNT-412 live: a valid event behind a junk '
          'event still fires',
          r.get('text') == 'Background: Heat 3', r)
    r = out.get('drop_exact') or {}
    check('playback live (kept): an exact Drop prompts '
          'Drop now',
          r.get('text') == 'Background: Drop now', r)
    r = out.get('drop_frac_level') or {}
    check('playback live (kept): Drop ignores its level '
          '(carries none by design)',
          r.get('text') == 'Background: Drop now', r)
    r = out.get('junk_spends_nothing') or {}
    check('HUNT-412 live: a skipped junk event spends no '
          'fired key and does not block the valid event '
          'staged after it',
          _no_prompt(r.get('after_junk'))
          and (r.get('after_junk') or {}).get('fired') == ''
          and (r.get('after_valid') or {}).get('text')
          == 'Background: Fan 5', r)


# ------------------------------------------------------------ main
def final_state_checks():
    check('final: 7 batches',
          P.psql('SELECT COUNT(*) FROM batches') == '7')
    check('final: 101 series',
          P.psql('SELECT COUNT(*) FROM batch_series')
          == '101')
    check('final: 0 events',
          P.psql('SELECT COUNT(*) FROM batch_events')
          == '0')
    check('final: bean_stock empty',
          P.psql('SELECT COUNT(*) FROM bean_stock') == '0')
    check('final: blend_recipes empty',
          P.psql('SELECT COUNT(*) FROM blend_recipes')
          == '0')
    check('final: roast_schedule empty',
          P.psql('SELECT COUNT(*) FROM roast_schedule')
          == '0')
    defs = json.loads(P.tag(DEFS) or '[]')
    check('final: AlarmDefsJson at the 3 alarm baseline',
          [d.get('name') for d in defs] == BASELINE_NAMES,
          defs)
    check('final: State Idle', P.tag(B + 'State') == 'Idle',
          P.tag(B + 'State'))
    check('final: RoRDeltaSpanSec 20',
          P.tag(B + 'RoRDeltaSpanSec') == 20,
          P.tag(B + 'RoRDeltaSpanSec'))
    check('final: AucBegin TP',
          P.tag(B + 'AucBegin') == 'TP', P.tag(B + 'AucBegin'))
    check('final: SimSeeking False',
          P.tag(B + 'SimSeeking') in (False, 0),
          P.tag(B + 'SimSeeking'))
    slots = P.read_tags(
        ['[default]Roastery/PressSlots/Slot%02d' % i
         for i in range(16)])
    check('final: PressSlots empty',
          all(not s for s in slots), slots)
    names = P.read_tags(
        [B + 'CustomEvent%dName' % i for i in range(1, 5)])
    check('final: custom event slots unnamed',
          all(not n for n in names), names)


def main():
    static_checks()
    probe_setup()
    try:
        playback_checks()
    finally:
        probe_teardown()
    final_state_checks()
    print('PASSES: %d, FAILURES: %d'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILED CHECKS:')
        for f in FAILS:
            print(' -', f)
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
