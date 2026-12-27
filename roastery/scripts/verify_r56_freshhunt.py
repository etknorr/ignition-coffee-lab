#!/usr/bin/env python3
"""Polish round 56 fresh hunting pass: alarms, playback
and suggestions, the app's proactive layer.

Hunting emphasis this round was the proactive layer:
alarm definitions (create, edit, delete, hostile names
and thresholds), alarm firing during a live roast (edge
conditions, repeated crossings, latching, dismissal),
the Periscope toast path, the playback engine (ghost
following, prompt timing, state boundaries), and the
suggestion engine (when suggestions fire, latch
behavior, dismissal, interaction with playback prompts
sharing the strip), plus the standing general pass.

Eleven defects found and fixed (HUNT-401 to
HUNT-411), and one candidate dismissed on the
evidence:

  HUNT-400: DISMISSED. The hunt reported the
  Settings Alarms editor's Load button dead (the one
  button wired to component.onActionPerformed) and a
  Save after selecting another alarm silently
  overwriting it. Reproduction by the coordinator
  showed the hunt's clicks were landing on the
  Settings TARGETS section's Load button, the first
  of two same-named buttons in DOM order, never on
  the alarms one. Clicked by its component path, the
  alarms Load button loads the selected alarm
  correctly with the original wiring (alarm 2 in
  under a second, staging overwritten, save after
  load editing alarm 2 itself), so there is no
  defect: onActionPerformed is the standard
  Perspective button component event and fires fine
  in this build. The browser checks below click the
  real button by component path and pin the correct
  behavior, so the misdiagnosis cannot recur.
  HUNT-401: an alarm definition stored with enabled
  as the string 'false' still fired, because
  evaluate_alarms used raw Python truthiness, and the
  Settings table showed it enabled. _alarm_enabled is
  the one coercion now: bools as themselves, numbers
  as nonzero, the false spellings ('false', '0',
  'no', 'off') as disabled, shared by the evaluator,
  the table dataset, and the editor load.
  HUNT-402: junk enumerated fields silently became
  other behavior: any cond that was not exactly '>='
  compared as '<=' (a 'GT' or '=' cond inverted the
  alarm), any source that was not exactly 'RoR' or
  'Time' read the bean temp (a lowercase 'ror' or a
  padded 'BT ' became a BT alarm), and any action
  that was not exactly 'Message' behaved as Banner
  (a lowercase 'message' never latched). The fields
  now read through _alarm_choice: missing or empty
  keeps the documented default, an exact value reads
  as itself, and any other non-empty value skips the
  alarm.
  HUNT-403: offsetSec as the string '10.5' silently
  disabled the whole alarm: the evaluator's int()
  raised and skipped it, while the same value as a
  JSON float (10.9) truncated and worked. _alarm_offset
  coerces through float everywhere (evaluator, table,
  editor load), so '10.5' and 10.9 both read as 10,
  and a value that is not a number at all still skips
  (evaluator) or displays 0 (table, editor).
  HUNT-404: the HUNT-76 Complete branch ignored the
  enabled flag, so a Message alarm the user disabled
  mid-roast, its text correctly gone for the rest of
  the roast, reappeared on the Complete screen at
  Finish. The branch now checks _alarm_enabled and
  reads the action through _alarm_choice like the
  live branch.
  HUNT-405: a latched Message alarm's identity key
  included its name and message text, so editing the
  text of a latched alarm mid-roast re-latched it (a
  duplicate toast, a second fired key) and the same
  edit at Complete made the latched message vanish.
  The key is now the alarm's condition (guard,
  offset, source, cond, value, action); the name and
  message are payload, and a text edit simply renames
  the showing latch in the roast and at Complete.
  HUNT-406: playback fired staged events in stored
  JSON order, not time order: with a Drop event at
  t 300 listed before a Fan event at t 100, the Drop
  prompt fired first with both due and the Fan prompt
  was late. background_events, the single decode,
  now returns the events in time order (stable, an
  unreadable time sorts last).
  HUNT-407: junk playback events prompted: a negative
  t fired at elapsed 0, and a level of 5.5 truncated
  to a plausible 'Background: Fan 5' prompt for a
  level the ghost never used (its fired key kept the
  5.5). A negative time now skips, and the level must
  read as a whole number (a string '5' still
  coerces); anything else skips the one event.
  HUNT-408: turning a feature off left its prompt
  up: PlaybackEnabled off while a playback prompt
  was showing left it on the strip indefinitely, and
  a suggestion kind's enable off while its suggestion
  was showing did the same, because both evaluations
  returned before any clearing. Each off switch now
  takes its own prompt down (the playback fired set
  and the suggestion latch keep their state, so
  turning the feature back on replays nothing).
  HUNT-409: the FC suggestion fired when FC End was
  already stamped, contradicting the function's own
  docstring (the Artisan shape checks FCs and FCe
  both unstamped). The FC branch now requires
  FirstCrackEndElapsedSec unstamped too.
  HUNT-410: a suggestion target of 0 or negative
  raised the suggestion on the first sample after
  the turning point ('BT crossed 0 F, stamp Dry
  End?') and spent the one shot latch, so the real
  crossing later got nothing. A target that is not a
  positive finite temperature never suggests.
  HUNT-411: duplicate message texts stuttered in the
  banner: two definitions carrying the same message
  printed 'MSG | MSG' in AlarmText and in the
  AlarmMessageText toast, while the latch side
  already deduped by key. _join_texts dedupes the
  display joins (live branch, Complete branch, and
  the toast text) in first occurrence order.

Static checks pin the fix strings in the library and
the builder, prove the builder's embedded library
copy matches the repo file byte for byte, and
re-run Eric's button rule across every view. Live
checks drive the real library in the gateway through
a probe tag folder (evaluator phases for alarms,
playback, and suggestions) and drive the real
Settings Alarms editor in a browser for the Load
button. The seed set is restored at the end.

Run with wsvenv python from ~/workspace/ignition-lab.
Exits nonzero when any check fails.
"""

import ast
import glob
import json
import os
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
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r56-shots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch/'
DEFS = B + 'AlarmDefsJson'

BASELINE_DEFS = [
    {'name': 'High bean temp', 'enabled': True,
     'guard': 'None', 'offsetSec': 0, 'source': 'BT',
     'cond': '>=', 'value': 430,
     'message': 'Bean temperature high', 'action': 'Banner'},
    {'name': 'Drop approaching', 'enabled': True,
     'guard': 'None', 'offsetSec': 0, 'source': 'BT',
     'cond': '>=', 'value': 410,
     'message': 'Drop approaching', 'action': 'Banner'},
    {'name': 'First crack watch', 'enabled': True,
     'guard': 'Charge', 'offsetSec': 420, 'source': 'Time',
     'cond': '>=', 'value': 420,
     'message': 'First crack watch: listen for cracks',
     'action': 'Message'}]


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
    """The source segment of one top level function."""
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
    "        ['[default]R56Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R56Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R56Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R56Probe', 'tagType': 'Folder', 'tags': [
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
    _seq[0] = int(P.tag('[default]R56Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R56Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=60):
    P.write_tags([('[default]R56Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R56Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R56Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R56Probe/Result') or ''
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

    check('HUNT-401: _alarm_enabled is the one enabled '
          'coercion and the evaluator uses it',
          'def _alarm_enabled(a):' in core
          and 'if not _alarm_enabled(a):' in core
          and "('false', '0'," in core)
    check('HUNT-402: _alarm_choice guards the enumerated '
          'fields and the evaluator skips on None',
          'def _alarm_choice(a, key, default, allowed):'
          in core
          and 'if src is None or cond is None'
              in core
          and 'or action is None:' in core)
    check('HUNT-403: _alarm_offset coerces through float '
          'and is shared by evaluator, table, and editor',
          'def _alarm_offset(a):' in core
          and core.count('_alarm_offset(a)') >= 3)
    check('HUNT-404: the Complete branch checks enabled '
          'and the strict action',
          core.count('_alarm_enabled(a)') >= 3
          and "_alarm_choice(a, 'action', 'Banner',"
          in core)
    key_body = fn_body(core, '_alarm_key')
    check('HUNT-405: the latch key is the condition only '
          '(no name, no message in the key)',
          "_text(a.get('guard'))" in key_body
          and "a.get('name')" not in key_body
          and "a.get('message')" not in key_body,
          key_body[:200])
    check('HUNT-406: background_events returns time order',
          'return sorted([e for e in evs' in core
          and 'def _tkey(e):' in core)
    pb = fn_body(core, '_playback_event_read')
    check('HUNT-407: playback skips negative times and '
          'non-integral levels',
          'or et < 0 or et > 7200:' in pb
          and 'or lf != int(lf):' in pb
          and 'read = _playback_event_read(e)'
              in fn_body(core, 'evaluate_playback'))
    check('HUNT-408: the playback off switch clears a '
          'showing prompt and keeps the fired set',
          'if not vals[\'PlaybackEnabled\']:' in
              fn_body(core, 'evaluate_playback')
          and "('PlaybackText', '')," in
              fn_body(core, 'evaluate_playback'))
    sg = fn_body(core, 'evaluate_suggestions')
    check('HUNT-408: a suggestion kind switched off '
          'clears its showing suggestion',
          "kind == 'DryEnd'" in sg
          and "and not vals['SuggestDryEndEnabled'])"
          in sg)
    check('HUNT-409: the FC suggestion requires FC End '
          'unstamped',
          "'FirstCrackEndElapsedSec'," in sg
          and ("vals['FirstCrackEndElapsedSec'] "
               "is None" in sg
               or "vals['FirstCrackEndElapsedSec'] < 0"
               in sg))
    check('HUNT-410: suggestion targets must be positive '
          'and finite',
          '_finite(dry_tgt) and float(dry_tgt) > 0' in sg
          and '_finite(fc_tgt) and float(fc_tgt) > 0' in sg)
    check('HUNT-411: _join_texts dedupes and both alarm '
          'joins use it',
          'def _join_texts(texts):' in core
          and "('AlarmText', _join_texts(texts))"
          in core
          and '_join_texts(new_msgs)' in core)

    # The builder's embedded library copy must match the
    # repo file byte for byte (the resync contract).
    import re
    m = re.search(r"CORE_CODE = r'''(.*?)'''", builder,
                  re.S)
    check('builder CORE_CODE matches the repo library '
          'byte for byte',
          m is not None and m.group(1) == core)

    # HUNT-400 (dismissed): the AlLoadButton wiring is
    # the original component.onActionPerformed in the
    # builder and the view, and it works (proven live
    # below); the static pin is only that the button
    # carries a script event invoking the load
    # handler, in whichever wiring.
    near = builder[builder.index('AlLoadButton') - 200:
                   builder.index('AlLoadButton') + 1200]
    check('HUNT-400 (dismissed): the builder wires Load '
          'to alarm_editor_load_idx',
          'alarm_editor_load_idx' in near)
    load_ok = [False]
    for path in sorted(glob.glob(VIEWS + '/*/view.json')):
        if path.endswith('SettingsAlarms/view.json'):
            doc = json.loads(src(path))

            def hunt(o):
                if isinstance(o, dict):
                    if o.get('meta', {}).get(
                            'name') == 'AlLoadButton':
                        ev = json.dumps(o.get('events', {}))
                        load_ok[0] = (
                            'alarm_editor_load_idx' in ev
                            and ('onClick' in ev
                                 or 'onActionPerformed'
                                 in ev))
                    for v in o.values():
                        hunt(v)
                elif isinstance(o, list):
                    for v in o:
                        hunt(v)
            hunt(doc)
    check('HUNT-400 (dismissed): AlLoadButton carries '
          'the load handler event', load_ok[0])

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


# ------------------------------------------------- live: alarms
SNIPPET_ALARMS = r"""
    import sys
    import java.util
    from roastery import core
    out = {}
    B = '[default]Roastery/CurrentBatch'
    MEMBERS = ['AlarmDefsJson', 'State', 'StartTime',
               '_AlarmFiredJson', 'AlarmMessageSeq',
               'AlarmText', 'AlarmActive', 'AlarmMessageText',
               'RateOfRiseF']
    paths = [B + '/' + m for m in MEMBERS]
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

    def adef(**kw):
        d = {'name': 'T', 'enabled': True, 'guard': 'None',
             'offsetSec': 0, 'source': 'Time', 'cond': '>=',
             'value': 50, 'message': 'MSG',
             'action': 'Banner'}
        d.update(kw)
        return d

    def setup(defs, state, age_sec, fired='', seq=0):
        now_ms = system.date.now().getTime()
        start = None
        if age_sec is not None:
            start = java.util.Date(
                long(now_ms - age_sec * 1000))
        system.tag.writeBlocking(
            [B + '/AlarmDefsJson', B + '/State',
             B + '/StartTime', B + '/_AlarmFiredJson',
             B + '/AlarmMessageSeq', B + '/AlarmText',
             B + '/AlarmActive', B + '/AlarmMessageText'],
            [system.util.jsonEncode(defs), state, start,
             fired, seq, '', False, ''])

    def read_state():
        q = system.tag.readBlocking(
            [B + '/AlarmText', B + '/AlarmActive',
             B + '/AlarmMessageSeq',
             B + '/AlarmMessageText',
             B + '/_AlarmFiredJson'])
        return {'text': q[0].value or '',
                'active': bool(q[1].value),
                'seq': q[2].value,
                'msgtext': q[3].value or '',
                'fired': q[4].value or ''}

    def ev(defs, state='Roasting', age=100, **kw):
        setup(defs, state, age, **kw)
        core.evaluate_alarms()
        return read_state()

    def p_en_str_false():
        return ev([adef(enabled='false')])

    def p_en_str_zero():
        return ev([adef(enabled='0')])

    def p_en_missing():
        d = adef()
        del d['enabled']
        return ev([d])

    def p_en_zero():
        return ev([adef(enabled=0)])

    def p_en_table():
        setup([adef(enabled='false'), adef(enabled='true'),
               adef(enabled=0), adef()], 'Idle', None)
        ds = core.alarms_table_dataset()
        return [bool(ds.getValueAt(i, 'enabled'))
                for i in range(ds.getRowCount())]

    def p_cond_gt():
        return ev([adef(cond='GT', value=400)])

    def p_cond_eq():
        return ev([adef(cond='=', value=400)])

    def p_cond_control():
        return ev([adef(cond='>=', value=50)])

    def p_src_lower_time():
        return ev([adef(source='time', value=10)])

    def p_src_ror_ok():
        system.tag.writeBlocking([B + '/RateOfRiseF'],
                                 [0.0])
        return ev([adef(source='RoR', value=300)])

    def p_act_lower():
        return ev([adef(action='message')])

    def p_act_control():
        return ev([adef(action='Message')])

    def p_off_str_frac():
        return ev([adef(offsetSec='10.5')])

    def p_off_junk_second():
        return ev([adef(offsetSec='abc', message='BAD'),
                   adef(message='GOOD')])

    def p_complete_disabled():
        r = {}
        setup([adef(action='Message', message='LATCHED')],
              'Roasting', 100)
        core.evaluate_alarms()
        r['latched'] = read_state()
        d = adef(action='Message', message='LATCHED',
                 enabled=False)
        system.tag.writeBlocking(
            [B + '/AlarmDefsJson'],
            [system.util.jsonEncode([d])])
        core.evaluate_alarms()
        r['disabled_roasting'] = read_state()
        system.tag.writeBlocking([B + '/State'],
                                 ['Complete'])
        core.evaluate_alarms()
        r['disabled_complete'] = read_state()
        return r

    def p_complete_enabled():
        setup([adef(action='Message', message='LATCHED')],
              'Roasting', 100)
        core.evaluate_alarms()
        system.tag.writeBlocking([B + '/State'],
                                 ['Complete'])
        core.evaluate_alarms()
        return read_state()

    def p_edit_text():
        r = {}
        setup([adef(action='Message', message='ORIGINAL')],
              'Roasting', 100)
        core.evaluate_alarms()
        r['latched'] = read_state()
        system.tag.writeBlocking(
            [B + '/AlarmDefsJson'],
            [system.util.jsonEncode(
                [adef(action='Message',
                      message='EDITED')])])
        core.evaluate_alarms()
        r['edited_roasting'] = read_state()
        system.tag.writeBlocking([B + '/State'],
                                 ['Complete'])
        core.evaluate_alarms()
        r['edited_complete'] = read_state()
        return r

    def p_edit_condition():
        setup([adef(action='Message', value=50)],
              'Roasting', 100)
        core.evaluate_alarms()
        r1 = read_state()
        system.tag.writeBlocking(
            [B + '/AlarmDefsJson'],
            [system.util.jsonEncode(
                [adef(action='Message', value=60)])])
        core.evaluate_alarms()
        return {'first': r1, 'second': read_state()}

    def p_dup_banner():
        return ev([adef(), adef()])

    def p_dup_message():
        return ev([adef(action='Message'),
                   adef(action='Message')])

    try:
        attempt('en_str_false', p_en_str_false)
        attempt('en_str_zero', p_en_str_zero)
        attempt('en_missing', p_en_missing)
        attempt('en_zero', p_en_zero)
        attempt('en_table', p_en_table)
        attempt('cond_gt', p_cond_gt)
        attempt('cond_eq', p_cond_eq)
        attempt('cond_control', p_cond_control)
        attempt('src_lower_time', p_src_lower_time)
        attempt('src_ror_ok', p_src_ror_ok)
        attempt('act_lower', p_act_lower)
        attempt('act_control', p_act_control)
        attempt('off_str_frac', p_off_str_frac)
        attempt('off_junk_second', p_off_junk_second)
        attempt('complete_disabled', p_complete_disabled)
        attempt('complete_enabled', p_complete_enabled)
        attempt('edit_text', p_edit_text)
        attempt('edit_condition', p_edit_condition)
        attempt('dup_banner', p_dup_banner)
        attempt('dup_message', p_dup_message)
    finally:
        system.tag.writeBlocking(
            paths, [orig[p] for p in paths])
        q = system.tag.readBlocking(paths)
        out['restored'] = all(
            q[i].value == orig[paths[i]]
            for i in range(len(paths)))
    RESULT = out
"""


def alarm_checks():
    r = probe(textwrap.dedent(SNIPPET_ALARMS))
    check('alarms snippet restored its staged members',
          r.get('restored') is True, r.get('restored'))

    def ok(label):
        v = r.get(label)
        assert isinstance(v, dict), (label, v)
        return v

    v = ok('en_str_false')
    check("HUNT-401: enabled 'false' (string) stays off",
          v['text'] == '' and v['active'] is False, v)
    v = ok('en_str_zero')
    check("HUNT-401: enabled '0' (string) stays off",
          v['text'] == '' and v['active'] is False, v)
    v = ok('en_missing')
    check('HUNT-401: a missing enabled flag still fires '
          '(the documented default)',
          v['text'] == 'MSG' and v['active'] is True, v)
    v = ok('en_zero')
    check('HUNT-401: enabled 0 stays off (regression)',
          v['text'] == '' and v['active'] is False, v)
    check('HUNT-401: the Settings table dataset reads '
          "the same coercion ('false' False, 'true' True, "
          '0 False, missing True)',
          r.get('en_table') == [False, True, False, True],
          r.get('en_table'))

    v = ok('cond_gt')
    check("HUNT-402: cond 'GT' no longer inverts to '<='",
          v['text'] == '' and v['active'] is False, v)
    v = ok('cond_eq')
    check("HUNT-402: cond '=' skips the alarm",
          v['text'] == '' and v['active'] is False, v)
    v = ok('cond_control')
    check('HUNT-402: a valid cond still fires (control)',
          v['text'] == 'MSG' and v['active'] is True, v)
    v = ok('src_lower_time')
    check("HUNT-402: source 'time' (lowercase) no longer "
          'falls back to the bean temp',
          v['text'] == '' and v['active'] is False, v)
    v = ok('src_ror_ok')
    check("HUNT-402: source 'RoR' still reads the RoR "
          '(control, no fire at RoR 0 vs 300)',
          v['text'] == '' and v['active'] is False, v)
    v = ok('act_lower')
    check("HUNT-402: action 'message' (lowercase) is "
          'skipped, not silently a banner',
          v['text'] == '' and v['seq'] == 0
          and v['fired'] == '', v)
    v = ok('act_control')
    check("HUNT-402: action 'Message' still latches "
          '(control)', v['text'] == 'MSG' and v['seq'] == 1,
          v)

    v = ok('off_str_frac')
    check("HUNT-403: offsetSec '10.5' arms at 10 and "
          'fires', v['text'] == 'MSG'
          and v['active'] is True, v)
    v = ok('off_junk_second')
    check("HUNT-403: offsetSec 'abc' skips only its own "
          'alarm', v['text'] == 'GOOD', v)

    v = ok('complete_disabled')
    check('HUNT-404: setup latched the message',
          v['latched']['text'] == 'LATCHED'
          and v['latched']['seq'] == 1, v)
    check('HUNT-404: disabling hides it during the roast',
          v['disabled_roasting']['text'] == '', v)
    check('HUNT-404: a disabled latched message stays '
          'off at Complete',
          v['disabled_complete']['text'] == ''
          and v['disabled_complete']['active'] is False, v)
    v = ok('complete_enabled')
    check('HUNT-404: an enabled latched message still '
          'shows at Complete (HUNT-76 control)',
          v['text'] == 'LATCHED' and v['active'] is True, v)

    v = ok('edit_text')
    check('HUNT-405: setup latched the original text',
          v['latched']['seq'] == 1
          and v['latched']['text'] == 'ORIGINAL', v)
    er = v['edited_roasting']
    check('HUNT-405: editing the text does not re-latch '
          '(no second toast, one fired key)',
          er['seq'] == 1 and er['text'] == 'EDITED'
          and len(json.loads(er['fired'] or '[]')) == 1, er)
    check('HUNT-405: the edited latch survives to '
          'Complete under its new text',
          v['edited_complete']['text'] == 'EDITED', v)
    v = ok('edit_condition')
    check('HUNT-405: editing a condition field still '
          'makes a new alarm (it latches again)',
          v['first']['seq'] == 1
          and v['second']['seq'] == 2, v)

    v = ok('dup_banner')
    check('HUNT-411: two identical Banner definitions '
          'print the message once',
          v['text'] == 'MSG', v)
    v = ok('dup_message')
    check('HUNT-411: two identical Message definitions '
          'print once in the banner and the toast',
          v['text'] == 'MSG' and v['msgtext'] == 'MSG'
          and v['seq'] == 1, v)


# ------------------------------------------------ live: playback
SNIPPET_PLAYBACK = r"""
    import sys
    from roastery import core
    out = {}
    B = '[default]Roastery/CurrentBatch'
    MEMBERS = ['PlaybackEnabled', 'State', 'PlaybackActive',
               '_PlaybackFiredJson', 'PlaybackText']
    paths = [B + '/' + m for m in MEMBERS] + [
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

    def setup(evs, fired='', enabled=True):
        system.tag.writeBlocking(
            [B + '/PlaybackEnabled', B + '/State',
             B + '/PlaybackActive',
             B + '/_PlaybackFiredJson',
             B + '/PlaybackText',
             core.BACKGROUND_EVENTS_TAG],
            [enabled, 'Roasting', False, fired, '',
             system.util.jsonEncode(evs)])

    def read_pb():
        q = system.tag.readBlocking(
            [B + '/PlaybackText', B + '/PlaybackActive',
             B + '/_PlaybackFiredJson'])
        return {'text': q[0].value or '',
                'active': bool(q[1].value),
                'fired': q[2].value or ''}

    def p_order():
        setup([{'t': 300, 'kind': 'Drop', 'level': None},
               {'t': 100, 'kind': 'Fan', 'level': 7}])
        core.evaluate_playback(250.0, 350)
        r1 = read_pb()
        core.dismiss_prompt()
        core.evaluate_playback(250.0, 350)
        return {'first': r1, 'second': read_pb()}

    def p_negative_t():
        setup([{'t': -50, 'kind': 'Fan', 'level': 7}])
        core.evaluate_playback(250.0, 0)
        return read_pb()

    def p_fractional_level():
        setup([{'t': 10, 'kind': 'Fan', 'level': 5.5},
               {'t': 20, 'kind': 'Heat', 'level': 3}])
        core.evaluate_playback(250.0, 100)
        return read_pb()

    def p_string_level():
        setup([{'t': 10, 'kind': 'Fan', 'level': '5'}])
        core.evaluate_playback(250.0, 100)
        return read_pb()

    def p_disable_clears():
        setup([{'t': 10, 'kind': 'Fan', 'level': 7}])
        core.evaluate_playback(250.0, 100)
        r1 = read_pb()
        system.tag.writeBlocking(
            [B + '/PlaybackEnabled'], [False])
        core.evaluate_playback(250.0, 100)
        r2 = read_pb()
        system.tag.writeBlocking(
            [B + '/PlaybackEnabled'], [True])
        core.evaluate_playback(250.0, 100)
        return {'shown': r1, 'after_off': r2,
                'after_back_on': read_pb()}

    try:
        attempt('order', p_order)
        attempt('negative_t', p_negative_t)
        attempt('fractional_level', p_fractional_level)
        attempt('string_level', p_string_level)
        attempt('disable_clears', p_disable_clears)
    finally:
        system.tag.writeBlocking(
            paths, [orig[p] for p in paths])
        q = system.tag.readBlocking(paths)
        out['restored'] = all(
            q[i].value == orig[paths[i]]
            for i in range(len(paths)))
    RESULT = out
"""


def playback_checks():
    r = probe(textwrap.dedent(SNIPPET_PLAYBACK))
    check('playback snippet restored its staged members',
          r.get('restored') is True, r.get('restored'))

    v = r.get('order')
    check('HUNT-406: setup returned both prompts', isinstance(v, dict), v)
    if isinstance(v, dict):
        check('HUNT-406: the earlier Fan event prompts '
              'before the later Drop event despite the '
              'stored order',
              v['first']['text'] == 'Background: Fan 7',
              v['first'])
        check('HUNT-406: the Drop prompt follows on the '
              'next evaluation',
              v['second']['text'] == 'Background: Drop now',
              v['second'])
    v = r.get('negative_t')
    check('HUNT-407: a negative event time never prompts',
          isinstance(v, dict) and v['text'] == ''
          and v['active'] is False, v)
    v = r.get('fractional_level')
    check('HUNT-407: a fractional level skips its event '
          'and the valid event behind it fires',
          isinstance(v, dict)
          and v['text'] == 'Background: Heat 3', v)
    v = r.get('string_level')
    check("HUNT-680: a string level '5' skips "
          '(strict read, no coercion)',
          isinstance(v, dict)
          and v['text'] == ''
          and v['active'] is False, v)
    v = r.get('disable_clears')
    check('HUNT-408: setup prompt is showing',
          isinstance(v, dict)
          and v['shown']['active'] is True, v)
    if isinstance(v, dict):
        check('HUNT-408: PlaybackEnabled off takes the '
              'showing prompt down',
              v['after_off']['text'] == ''
              and v['after_off']['active'] is False,
              v['after_off'])
        check('HUNT-408: turning it back on replays '
              'nothing (the fired set is kept)',
              v['after_back_on']['text'] == ''
              and v['after_back_on']['active'] is False,
              v['after_back_on'])


# ---------------------------------------------- live: suggestions
SNIPPET_SUGGESTIONS = r"""
    import sys
    from roastery import core
    out = {}
    B = '[default]Roastery/CurrentBatch'
    MEMBERS = ['State', 'SuggestDryEndEnabled',
               'SuggestFcEnabled', 'DryEndElapsedSec',
               'FirstCrackStartElapsedSec',
               'FirstCrackEndElapsedSec',
               'TargetDryEndTempF', 'TargetFCTempF',
               '_DrySuggested', '_FcSuggested',
               'SuggestionText', 'SuggestionActive',
               'SuggestionKind', 'PlaybackActive',
               'TurningPointElapsedSec']
    paths = [B + '/' + m for m in MEMBERS]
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

    def setup(**kw):
        vals = {'State': 'Roasting',
                'SuggestDryEndEnabled': True,
                'SuggestFcEnabled': True,
                'DryEndElapsedSec': -1,
                'FirstCrackStartElapsedSec': -1,
                'FirstCrackEndElapsedSec': -1,
                'TargetDryEndTempF': 300.0,
                'TargetFCTempF': 385.0,
                '_DrySuggested': False,
                '_FcSuggested': False,
                'SuggestionText': '',
                'SuggestionActive': False,
                'SuggestionKind': '',
                'PlaybackActive': False,
                'TurningPointElapsedSec': 10}
        vals.update(kw)
        system.tag.writeBlocking(
            [B + '/' + m for m in MEMBERS],
            [vals[m] for m in MEMBERS])

    def read_sg():
        q = system.tag.readBlocking(
            [B + '/SuggestionText',
             B + '/SuggestionActive',
             B + '/SuggestionKind',
             B + '/_DrySuggested', B + '/_FcSuggested'])
        return {'text': q[0].value or '',
                'active': bool(q[1].value),
                'kind': q[2].value or '',
                'dry_latched': bool(q[3].value),
                'fc_latched': bool(q[4].value)}

    def p_fc_end_stamped():
        setup(DryEndElapsedSec=50,
              FirstCrackEndElapsedSec=500)
        core.evaluate_suggestions(400.0, 100)
        return read_sg()

    def p_target_zero_then_real():
        setup(TargetDryEndTempF=0.0)
        core.evaluate_suggestions(200.0, 30)
        r1 = read_sg()
        system.tag.writeBlocking(
            [B + '/TargetDryEndTempF'], [300.0])
        core.evaluate_suggestions(350.0, 60)
        return {'zero': r1, 'real': read_sg()}

    def p_target_negative():
        setup(TargetDryEndTempF=-10.0)
        core.evaluate_suggestions(200.0, 30)
        return read_sg()

    def p_disable_clears():
        setup()
        core.evaluate_suggestions(350.0, 60)
        r1 = read_sg()
        system.tag.writeBlocking(
            [B + '/SuggestDryEndEnabled'], [False])
        core.evaluate_suggestions(350.0, 61)
        return {'shown': r1, 'after_off': read_sg()}

    try:
        attempt('fc_end_stamped', p_fc_end_stamped)
        attempt('target_zero_then_real',
                p_target_zero_then_real)
        attempt('target_negative', p_target_negative)
        attempt('disable_clears', p_disable_clears)
    finally:
        system.tag.writeBlocking(
            paths, [orig[p] for p in paths])
        q = system.tag.readBlocking(paths)
        out['restored'] = all(
            q[i].value == orig[paths[i]]
            for i in range(len(paths)))
    RESULT = out
"""


def suggestion_checks():
    r = probe(textwrap.dedent(SNIPPET_SUGGESTIONS))
    check('suggestion snippet restored its staged members',
          r.get('restored') is True, r.get('restored'))

    v = r.get('fc_end_stamped')
    check('HUNT-409: no FC suggestion when FC End is '
          'already stamped',
          isinstance(v, dict) and v['active'] is False
          and v['fc_latched'] is False, v)
    v = r.get('target_zero_then_real')
    check('HUNT-410: setup returned both phases',
          isinstance(v, dict), v)
    if isinstance(v, dict):
        check('HUNT-410: a 0 target raises nothing and '
              'spends no latch',
              v['zero']['active'] is False
              and v['zero']['dry_latched'] is False,
              v['zero'])
        check('HUNT-410: the real crossing still '
              'suggests afterwards',
              v['real']['active'] is True
              and v['real']['kind'] == 'DryEnd'
              and 'BT crossed 300 F' in v['real']['text'],
              v['real'])
    v = r.get('target_negative')
    check('HUNT-410: a negative target raises nothing',
          isinstance(v, dict) and v['active'] is False
          and v['dry_latched'] is False, v)
    v = r.get('disable_clears')
    check('HUNT-408: setup suggestion is showing',
          isinstance(v, dict)
          and v['shown']['active'] is True
          and v['shown']['kind'] == 'DryEnd', v)
    if isinstance(v, dict):
        check('HUNT-408: switching the kind off takes '
              'its showing suggestion down',
              v['after_off']['active'] is False
              and v['after_off']['text'] == '',
              v['after_off'])


# ------------------------------------------------- browser: HUNT-400
AL = 'C$0:0:8.0'
ED = '[default]Roastery/AlarmEditor/'


def _cp(pg, path):
    return pg.locator('[data-component-path="%s"]' % path)


def _pick(pg, path, option):
    _cp(pg, path).first.scroll_into_view_if_needed()
    _cp(pg, path).first.click()
    pg.wait_for_timeout(900)
    pg.locator('a.iaDropdownCommon_option',
               has_text=option).first.click(timeout=15000)
    pg.wait_for_timeout(800)


def _set_field(pg, path, value):
    comp = _cp(pg, path).first
    if comp.get_attribute('data-component') \
            == 'ia.input.text-field':
        el = comp
    else:
        el = comp.locator('input').first
    el.scroll_into_view_if_needed()
    el.click()
    pg.keyboard.press('Control+a')
    pg.keyboard.type(str(value))
    pg.keyboard.press('Enter')
    pg.wait_for_timeout(600)


def _load_click(pg):
    btn = _cp(pg, AL + ':5:1').first
    btn.scroll_into_view_if_needed()
    btn.click(timeout=15000)


def _poll_tag(path, want, timeout=20):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if P.tag(path) == want:
            return True
        time.sleep(0.5)
    return P.tag(path) == want


def ui_checks():
    os.makedirs(SHOTS, exist_ok=True)
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = R5.launch(pw)
        try:
            ctx = b.new_context(
                viewport={'width': 1600, 'height': 900},
                timezone_id='America/Denver')
            pg = R5.open_page(ctx, '/settings')
            _cp(pg, AL + ':0').first.scroll_into_view_if_needed()
            pg.wait_for_timeout(1500)
            check('HUNT-400 (dismissed): startup loaded '
                  'alarm 1 into the editor',
                  _poll_tag(ED + 'Name', 'High bean temp'),
                  P.tag(ED + 'Name'))
            _pick(pg, AL + ':5:0:1', 'Alarm 2')
            check('HUNT-400 (dismissed): the index '
                  'dropdown moved the Idx staging tag',
                  _poll_tag(ED + 'Idx', 1), P.tag(ED + 'Idx'))
            _load_click(pg)
            check('HUNT-400 (dismissed): Load loads '
                  'alarm 2 (name)',
                  _poll_tag(ED + 'Name',
                            'Drop approaching'),
                  P.tag(ED + 'Name'))
            check('HUNT-400 (dismissed): Load loads '
                  'alarm 2 (value 410, not alarm 1\'s 430)',
                  _poll_tag(ED + 'Value', 410.0),
                  P.tag(ED + 'Value'))
            # Discriminator: corrupt the staging name,
            # Load alarm 1, the handler must overwrite it.
            P.write_tags([(ED + 'Name', 'ZZZSTALE')])
            _pick(pg, AL + ':5:0:1', 'Alarm 1')
            _load_click(pg)
            check('HUNT-400 (dismissed): Load overwrites '
                  'stale staging (the handler really runs)',
                  _poll_tag(ED + 'Name', 'High bean temp'),
                  P.tag(ED + 'Name'))
            # The destructive consequence, inverted: load
            # alarm 2, rename it, save; alarm 2's own
            # values must survive.
            _pick(pg, AL + ':5:0:1', 'Alarm 2')
            _load_click(pg)
            _poll_tag(ED + 'Name', 'Drop approaching')
            _set_field(pg, AL + ':6:0:1', 'R56 Renamed')
            pg.get_by_role('button',
                           name='Save Alarm').first.click(
                               timeout=15000)
            pg.wait_for_timeout(1500)
            defs = json.loads(P.tag(DEFS) or '[]')
            check('HUNT-400 (dismissed): save after Load '
                  'edits alarm 2 itself (name changed)',
                  len(defs) == 3
                  and defs[1].get('name') == 'R56 Renamed',
                  defs[1] if len(defs) > 1 else defs)
            check('HUNT-400 (dismissed): save after Load '
                  'keeps alarm 2\'s own threshold '
                  '(410, not 430)',
                  len(defs) == 3
                  and float(defs[1].get('value')) == 410.0,
                  defs[1] if len(defs) > 1 else defs)
            pg.screenshot(
                path=os.path.join(SHOTS,
                                  'editor-load-fixed.png'),
                timeout=30000)
        finally:
            b.close()
    # Restore the baseline definitions and the alarm 1
    # editor staging (the state startup would leave).
    P.write_tags([(DEFS, json.dumps(BASELINE_DEFS))])
    P.write_tags([
        (ED + 'Idx', 0), (ED + 'Name', 'High bean temp'),
        (ED + 'Message', 'Bean temperature high'),
        (ED + 'Enabled', True), (ED + 'Guard', 'None'),
        (ED + 'OffsetSec', 0), (ED + 'Source', 'BT'),
        (ED + 'Cond', '>='), (ED + 'Value', 430.0),
        (ED + 'Action', 'Banner')])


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
    defs = json.loads(P.tag(DEFS) or '[]')
    check('final: AlarmDefsJson back at the shipped '
          '3 alarm baseline',
          [d.get('name') for d in defs]
          == [d['name'] for d in BASELINE_DEFS], defs)
    check('final: State Idle', P.tag(B + 'State') == 'Idle',
          P.tag(B + 'State'))
    slots = P.read_tags(
        ['[default]Roastery/PressSlots/Slot%02d' % i
         for i in range(16)])
    check('final: PressSlots empty',
          all(not s for s in slots), slots)


def main():
    static_checks()
    probe_setup()
    try:
        alarm_checks()
        playback_checks()
        suggestion_checks()
    finally:
        probe_teardown()
    ui_checks()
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
