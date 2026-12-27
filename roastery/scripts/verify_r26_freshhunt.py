"""Round 26 fresh hunt verification: HUNT-188 to HUNT-194.

HUNT-188 (core, every jsonDecode consumer): system.util
.jsonDecode throws a Java org.json.JSONException on
malformed JSON, which except Exception does not catch in
Jython (the HUNT-164 fact, proven there for system.date
.parse but never applied to the JSON consumers). Every
guard in core claimed an empty fallback it did not
deliver: alarm_definitions, background_events,
background_points, target_plan_points, _press_slot
_contexts, the alarm and playback fired set decodes, and
_ror_buffer, whose caller _live_ror sits unguarded at
the top of on_bean_temp, so one corrupt _RoRLiveJson
killed the whole temp change handler on every change.
build_overlays decoded the ghost JSON with no guard at
all, mid charge() and drop(). All decodes now sit under
bare except (the HUNT-36/164 pattern).

HUNT-189 (core.background_points, build_overlays): the
ghost entries were trusted, so one junk entry in a
valid BackgroundCurveJson list ('["junk"]', a short
pair, a null temp, a dict) raised ValueError, IndexError
or TypeError into the deviation tile, the analyzer,
BatchDetail and the overlay builder. Both readers now
go through _bg_pairs, which skips any entry whose time
or temp does not read as a finite number (the HUNT-181
entry rule).

HUNT-190 (core.validate_target_plan): the validator was
NaN blind (every comparison with NaN is false) and an
infinite time passed the order check, so
set_target_plan([(0,200),(60,NaN)]) reported success
while jsonEncode nulled the point and the stored plan
silently read back as the legacy fallback, and an Inf
time raised a raw OverflowError at the TargetDropSec
sync. Non-finite points are now rejected with a message,
like every other invalid plan.

HUNT-191 (artisan._profile_epoch_ms): a junk roastepoch
('abc', 'nan', 'inf') raised out of the epoch conversion
and rejected the whole import even when the same file
carried a valid roastisodate that imports fine on its
own. The epoch is coerced through _finite_float (the
HUNT-186 rule); an unreadable one falls through to the
isodate fallback.

HUNT-192 (artisan.profile_to_batch): a non-dict
roastery_meta raised AttributeError on _rm.get and
rejected the import, and custom event values inside it
were coerced with _num (junk default 0.0), fabricating
a charge time stamp with t=0 and tempF=0.0. A non-dict
meta now costs only the provenance, and custom event
times and temps read through _finite_float: an
unreadable time skips the entry, an unreadable temp
reads None.

HUNT-193 (batches._compare_events): event times were
coerced with an unguarded float(), so one batch document
with a string or NaN event time broke Compare for every
selection including it. An unreadable time is now an
unstamped event (None), the function's own convention,
via core._finite.

HUNT-194 (advanced stylesheet): the HUNT-49 fix dropped
HUD values to 15px only below 560px, but the HUD tiles
keep fixed bases at every width under 900 (the Phase
tile absorbs the extra room), so from 600 to 850px the
clock leaf stayed 47px wide while its 16px glyphs need
50px and the last digit was bisected by the Phase
divider in both themes (scrollWidth 50, clientWidth
47). The 15px rule now spans the HUD's whole range
(max-width 899.98px; the dock hides at 900 and up).

Dismissed this round (recorded in the closing docs):
Hunter B's clustered marker labels (the _ref_items
design record from rounds 17 and 23: a two row stagger
was tried and the component does not pass label offset,
distance or rotate through, proven live; a label that
would touch is dropped by design and the event strip
under the chart always carries the name), plus both
hunters' dismissal lists.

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
SHOTS = os.path.join(LAB, 'r26-screenshots')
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


def run_snippet(name, body):
    path = '/tmp/r26_%s.jy' % name
    with open(path, 'w', encoding='utf-8') as f:
        f.write(body)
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
    a = src(ARTISAN)
    b = src(BATCHES)
    bd = src(BUILDER)
    css = src(CSS)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-188: the JSON guard widening is '
              'recorded (%s)' % tag,
              'HUNT-188 (polish round 26)' in text)
        check('HUNT-189: _bg_pairs exists and the '
              'overlay builder uses it (%s)' % tag,
              'def _bg_pairs(raw):' in text
              and 'pairs = _bg_pairs(bg_json)' in text)
        check('HUNT-189: the unguarded overlay decode '
              'is gone (%s)' % tag,
              'jsonDecode(bg_json)' not in text)
        # Round 53 (HUNT-380): the refusal says the
        # same thing without the word 'finite'; the
        # pinned message is the new one.
        check('HUNT-190: the target plan validator '
              'rejects non-finite points (%s)' % tag,
              'Target plan points must be numbers.' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-191: the epoch is coerced through '
              '_finite_float (%s)' % tag,
              '_ef = _finite_float(epoch)' in text)
        check('HUNT-191: the unguarded epoch conversion '
              'is gone (%s)' % tag,
              'long(float(epoch) * 1000.0' not in text)
        check('HUNT-192: a non-dict roastery_meta is '
              'read as empty (%s)' % tag,
              'if not isinstance(_rm, dict):' in text)
        check('HUNT-192: custom event values read '
              'through _finite_float (%s)' % tag,
              "_tt = _finite_float(_c.get('t'))" in text
              and "_finite_float(_c.get('tempF'))" in text)
    for tag, text in (('batches', b), ('builder', bd)):
        # HUNT-529 (polish round 76): the coercion also
        # rejects negative stamps; the pin tracks the
        # exact guarded form.
        check('HUNT-193: compare event times coerce '
              'through core._finite (%s)' % tag,
              'float(t) if _metric_num(t)' in text
              and 'and 0 <= float(t) <= 7200' in text
              and 'HUNT-786' in text)
    for tag, text in (('stylesheet', css), ('builder', bd)):
        check('HUNT-194: HUD values are 15px across '
              'the whole HUD band (%s)' % tag,
              '@media (max-width: 899.98px) {\n'
              '  .psc-roast-hud-value { font-size: 15px'
              ' !important; } }' in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css'):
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


SNIPPET_JSON = """
\timport roastery.core as core
\tout = {}
\tBAD = '{bad json'
\tsaved = core.read_members(['AlarmDefsJson', 'TargetPlanJson',
\t    '_RoRLiveJson', '_AlarmFiredJson', 'State',
\t    'AlarmText', 'AlarmActive'])
\tsaved_bg = system.tag.readBlocking(
\t    [core.BACKGROUND_JSON])[0].value
\tsaved_bge = system.tag.readBlocking(
\t    [core.BACKGROUND_EVENTS_TAG])[0].value
\tslot0 = '%s/Slot%02d' % (core.PRESS_SLOTS, 0)
\tsaved_slot0 = system.tag.readBlocking([slot0])[0].value
\tsaved_start = core.read_members(['StartTime'])['StartTime']
\tdef attempt(label, fn):
\t    try:
\t        out[label] = fn()
\t    except:
\t        out[label] = 'raised'
\ttry:
\t    core.write_members([('AlarmDefsJson', BAD)])
\t    attempt('alarm_defs', lambda: core.alarm_definitions())
\t    core.write_members([('AlarmDefsJson', saved['AlarmDefsJson'])])
\t    system.tag.writeBlocking([core.BACKGROUND_EVENTS_TAG], [BAD])
\t    attempt('bg_events', lambda: core.background_events())
\t    system.tag.writeBlocking([core.BACKGROUND_JSON], [BAD])
\t    attempt('bg_points_bad', lambda: core.background_points())
\t    core.write_members([('StartTime', system.date.now())])
\t    attempt('overlays_bad', lambda: core.build_overlays())
\t    core.write_members([('TargetPlanJson', BAD)])
\t    attempt('plan_points', lambda: len(core.target_plan_points()))
\t    core.write_members([('TargetPlanJson', saved['TargetPlanJson'])])
\t    core.write_members([('_RoRLiveJson', BAD)])
\t    def _buf():
\t        s = core._ror_buffer(200.0, system.date.now().getTime())
\t        return len(s)
\t    attempt('ror_buffer', _buf)
\t    core.write_members([('_RoRLiveJson', saved['_RoRLiveJson'])])
\t    system.tag.writeBlocking([slot0], [BAD])
\t    attempt('slot_contexts', lambda: core._press_slot_contexts())
\t    system.tag.writeBlocking([slot0], [saved_slot0])
\t    core.write_members([('State', 'Complete'),
\t                        ('_AlarmFiredJson', BAD)])
\t    attempt('alarm_eval_complete', lambda: core.evaluate_alarms() or 'done')
\t    core.write_members([('State', saved['State']),
\t                        ('_AlarmFiredJson', saved['_AlarmFiredJson']),
\t                        ('AlarmText', saved['AlarmText']),
\t                        ('AlarmActive', saved['AlarmActive'])])
\t    # HUNT-189: junk entries in a valid ghost list.
\t    def bg(raw):
\t        system.tag.writeBlocking([core.BACKGROUND_JSON], [raw])
\t        return core.background_points()
\t    attempt('junk_str', lambda: bg('["junk"]'))
\t    out['junk_temp'] = bg('[[0,"abc"],[30,210]]')
\t    out['short_pair'] = bg('[[0,200],[30]]')
\t    out['null_temp'] = bg('[[0,200],[30,null]]')
\t    out['dict_json'] = bg('{"a": 1}')
\t    out['valid_ghost'] = bg('[[0,200],[30,210]]')
\t    # build_overlays over a staged StartTime and a
\t    # partly junk ghost: two honest pairs land.
\t    core.write_members([('StartTime', system.date.now())])
\t    system.tag.writeBlocking([core.BACKGROUND_JSON],
\t        ['["junk",[0,200],[30,210]]'])
\t    def _ov():
\t        core.build_overlays()
\t        ds = system.tag.readBlocking([core.BACKGROUND_DS])[0].value
\t        return ds.rowCount if ds is not None else -1
\t    attempt('overlays_rows', _ov)
\tfinally:
\t    core.write_members([('AlarmDefsJson', saved['AlarmDefsJson']),
\t        ('TargetPlanJson', saved['TargetPlanJson']),
\t        ('_RoRLiveJson', saved['_RoRLiveJson']),
\t        ('_AlarmFiredJson', saved['_AlarmFiredJson']),
\t        ('State', saved['State']),
\t        ('AlarmText', saved['AlarmText']),
\t        ('AlarmActive', saved['AlarmActive']),
\t        ('StartTime', saved_start)])
\t    system.tag.writeBlocking([core.BACKGROUND_JSON], [saved_bg])
\t    system.tag.writeBlocking([core.BACKGROUND_EVENTS_TAG], [saved_bge])
\t    system.tag.writeBlocking([slot0], [saved_slot0])
\tout['restored_state'] = core.read_members(['State'])['State']
\tRESULT = out
"""

SNIPPET_PLAYBACK_FIRED = """
\timport roastery.core as core
\tout = {}
\tmembers = ['PlaybackEnabled', 'State',
\t           '_PlaybackFiredJson', 'PlaybackActive',
\t           'PlaybackText']
\tsaved = core.read_members(members)
\tsaved_bg = system.tag.readBlocking(
\t    [core.BACKGROUND_EVENTS_TAG])[0].value
\tvalid = {'t': 50, 'kind': 'Fan', 'level': 7}
\ttry:
\t    system.tag.writeBlocking(
\t        [core.BACKGROUND_EVENTS_TAG],
\t        [system.util.jsonEncode([valid])])
\t    core.write_members([('PlaybackEnabled', True),
\t                        ('State', 'Roasting'),
\t                        ('PlaybackActive', False),
\t                        ('_PlaybackFiredJson', '{bad json'),
\t                        ('PlaybackText', '')])
\t    try:
\t        core.evaluate_playback(400.0, 100)
\t        out['badfiredjson'] = 'ok'
\t        out['badfiredjson_text'] = core.read_members(
\t            ['PlaybackText'])['PlaybackText']
\t    except:
\t        out['badfiredjson'] = 'raised'
\tfinally:
\t    core.write_members([(m, saved[m]) for m in members])
\t    system.tag.writeBlocking(
\t        [core.BACKGROUND_EVENTS_TAG], [saved_bg])
\tRESULT = out
"""

SNIPPET_PLAN = """
\timport roastery.core as core
\tout = {}
\tNAN = float('nan')
\tINF = float('inf')
\tsaved = core.read_members(['TargetPlanJson',
\t    'TargetChargeTempF', 'TargetDropSec',
\t    'TargetDropTempF'])
\ttry:
\t    out['nan_temp'] = core.validate_target_plan(
\t        [(0, 200), (60, NAN)])
\t    out['nan_time'] = core.validate_target_plan(
\t        [(0, 200), (NAN, 300), (120, 400)])
\t    out['inf_time'] = core.validate_target_plan(
\t        [(0, 200), (INF, 300)])
\t    out['valid'] = core.validate_target_plan(
\t        [(0, 200), (60, 300)])
\t    out['set_nan'] = core.set_target_plan(
\t        [(0, 200), (60, NAN)])
\t    out['set_inf'] = core.set_target_plan(
\t        [(0, 200), (INF, 300)])
\t    out['plan_after'] = core.read_members(
\t        ['TargetPlanJson'])['TargetPlanJson']
\tfinally:
\t    core.write_members([(m, saved[m]) for m in saved])
\tRESULT = out
"""

SNIPPET_IMPORT = """
\timport roastery.artisan as art
\tout = {}
\tdef prof(epoch_marker, meta_marker=None):
\t    timex = [float(30 * i) for i in range(21)]
\t    temp2 = [200.0 + 10.0 * i for i in range(21)]
\t    p = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t         'temp1': [-1.0] * 21,
\t         'timeindex': [2, 8, 14, 0, 0, 0, 20, 0],
\t         'roastisodate': '2026-01-01',
\t         'roasttime': '00:00:00', 'beans': 'EpochTest',
\t         'etypes': ['Fan', 'Drum', 'Damper', 'Heater',
\t                    '--']}
\t    if epoch_marker != 'ABSENT':
\t        p['roastepoch'] = epoch_marker
\t    if meta_marker is not None:
\t        p['roastery_meta'] = meta_marker
\t    return p
\tdef attempt(label, p):
\t    try:
\t        doc, _pts, _pr = art.profile_to_batch(p, 9963)
\t        out[label] = 'ok'
\t        out[label + '_doc'] = doc
\t    except:
\t        out[label] = 'raised'
\tattempt('num', prof(1767225600))
\tattempt('absent', prof('ABSENT'))
\tattempt('junk_abc', prof('abc'))
\tattempt('junk_nan', prof('nan'))
\tattempt('junk_inf', prof('inf'))
\tattempt('meta_str', prof(1767225600, 'junk'))
\tattempt('meta_list', prof(1767225600, [1, 2]))
\tattempt('meta_junk_events', prof(1767225600,
\t    {'customEvents': [{'name': 'X', 't': 'abc',
\t                       'tempF': 'def'}]}))
\tattempt('meta_bad_temp', prof(1767225600,
\t    {'customEvents': [{'name': 'Y', 't': 120,
\t                       'tempF': 'abc'}]}))
\tattempt('meta_good', prof(1767225600,
\t    {'Origin': 'Huila', 'customEvents': [
\t        {'name': 'Z', 't': 60, 'tempF': 210.5}]}))
\tRESULT = out
"""

SNIPPET_COMPARE = """
\timport roastery.batches as bt
\tout = {}
\tdef attempt(label, fn):
\t    try:
\t        out[label] = fn()
\t    except:
\t        out[label] = 'raised'
\tattempt('str_t', lambda: bt._compare_events(
\t    {'events': {'charge': {'t': 'abc'}}}))
\tattempt('nan_t', lambda: bt._compare_events(
\t    {'events': {'charge': {'t': float('nan')}}}))
\tattempt('numstr_t', lambda: bt._compare_events(
\t    {'events': {'charge': {'t': '120'}}}))
\tattempt('int_t', lambda: bt._compare_events(
\t    {'events': {'charge': {'t': 120}}}))
\tdef _align():
\t    ev_a = bt._compare_events(
\t        {'events': {'charge': {'t': 0}}})
\t    ev_b = bt._compare_events(
\t        {'events': {'charge': {'t': 'abc'}}})
\t    slots = [
\t        {'slot': 'A', 'number': 1, 'bean': 'A',
\t         'points': [(0, 200.0), (30, 210.0)],
\t         'rors': {}, 'events': ev_a},
\t        {'slot': 'B', 'number': 2, 'bean': 'B',
\t         'points': [(0, 190.0), (30, 205.0)],
\t         'rors': {}, 'events': ev_b}]
\t    res = bt.align_compare_slots(slots, 'charge')
\t    return [f[0] for f in res['fallbacks']]
\tattempt('align_fallbacks', _align)
\tRESULT = out
"""


def live_checks():
    r = run_snippet('json', SNIPPET_JSON)
    check('HUNT-188: malformed AlarmDefsJson reads as '
          'no definitions', r['alarm_defs'] == [], r)
    check('HUNT-188: malformed BackgroundEventsJson '
          'reads as no events', r['bg_events'] == [], r)
    check('HUNT-188: malformed BackgroundCurveJson '
          'reads as no ghost points',
          r['bg_points_bad'] == [], r)
    check('HUNT-188: build_overlays survives malformed '
          'ghost JSON', r['overlays_bad'] is None, r)
    check('HUNT-188: malformed TargetPlanJson falls '
          'back to the legacy four points',
          r['plan_points'] == 4, r)
    check('HUNT-188: a corrupt _RoRLiveJson reseeds '
          'the live RoR buffer instead of raising',
          r['ror_buffer'] == 1, r)
    check('HUNT-188: a malformed press slot reads as '
          'no context', r['slot_contexts'] == [], r)
    check('HUNT-188: evaluate_alarms in Complete '
          'survives a malformed fired set',
          r['alarm_eval_complete'] == 'done', r)
    check('HUNT-189: a string ghost entry is skipped',
          r['junk_str'] == [], r)
    check('HUNT-189: an unreadable temp skips only '
          'its pair', r['junk_temp'] == [[30.0, 210.0]], r)
    check('HUNT-189: a short pair is skipped',
          r['short_pair'] == [[0.0, 200.0]], r)
    check('HUNT-189: a null temp is skipped',
          r['null_temp'] == [[0.0, 200.0]], r)
    check('HUNT-189: a dict ghost reads as no points',
          r['dict_json'] == [], r)
    check('HUNT-189: a valid ghost is untouched',
          r['valid_ghost'] == [[0.0, 200.0], [30.0, 210.0]],
          r)
    check('HUNT-189: build_overlays lands the honest '
          'pairs from a partly junk ghost',
          r['overlays_rows'] == 2, r)
    check('HUNT-188/189: probe restored the lab state',
          r['restored_state'] == 'Idle', r)

    r = run_snippet('playbackfired', SNIPPET_PLAYBACK_FIRED)
    check('HUNT-188: a malformed playback fired set '
          'does not raise and the event still fires',
          r['badfiredjson'] == 'ok'
          and r['badfiredjson_text'] == 'Background: Fan 7',
          r)

    r = run_snippet('plan', SNIPPET_PLAN)
    check('HUNT-190: a NaN temp is rejected',
          r['nan_temp'] is not None
          and 'must be numbers' in r['nan_temp'], r)
    check('HUNT-190: a NaN time is rejected',
          r['nan_time'] is not None
          and 'must be numbers' in r['nan_time'], r)
    check('HUNT-190: an infinite time is rejected',
          r['inf_time'] is not None
          and 'must be numbers' in r['inf_time'], r)
    check('HUNT-190: a valid plan still validates',
          r['valid'] is None, r)
    check('HUNT-190: set_target_plan refuses the NaN '
          'plan with the message, storing nothing',
          r['set_nan'] is not None
          and 'must be numbers' in r['set_nan']
          and not r['plan_after'], r)
    check('HUNT-190: set_target_plan refuses the Inf '
          'plan with the message, no OverflowError',
          r['set_inf'] is not None
          and 'must be numbers' in r['set_inf'], r)

    r = run_snippet('import', SNIPPET_IMPORT)
    check('HUNT-191: numeric epoch control imports '
          'with the charge offset',
          r['num'] == 'ok'
          and r['num_doc']['roastStart']
          == '2026-01-01T00:01:00', r.get('num'))
    check('HUNT-191: no epoch imports on the isodate',
          r['absent'] == 'ok'
          and r['absent_doc']['roastStart']
          == '2026-01-01T00:00:00', r.get('absent'))
    for lbl in ('junk_abc', 'junk_nan', 'junk_inf'):
        check('HUNT-191: a junk epoch (%s) falls back '
              'to the isodate instead of rejecting '
              'the import' % lbl,
              r[lbl] == 'ok'
              and r[lbl + '_doc']['roastStart']
              == '2026-01-01T00:00:00', r.get(lbl))
    check('HUNT-192: a string roastery_meta costs '
          'only the provenance',
          r['meta_str'] == 'ok', r.get('meta_str'))
    check('HUNT-192: a list roastery_meta costs only '
          'the provenance',
          r['meta_list'] == 'ok', r.get('meta_list'))
    check('HUNT-192: a custom event with junk time '
          'and temp is skipped, not fabricated',
          r['meta_junk_events'] == 'ok'
          and r['meta_junk_events_doc']['events']
          ['custom'] == [],
          r.get('meta_junk_events'))
    check('HUNT-192: an unreadable custom temp reads '
          'None, the stamp itself is kept',
          r['meta_bad_temp'] == 'ok'
          and r['meta_bad_temp_doc']['events']['custom']
          == [{'name': 'Y', 't': 120, 'tempF': None}],
          r.get('meta_bad_temp'))
    check('HUNT-192: a valid meta still restores '
          'provenance and custom stamps',
          r['meta_good'] == 'ok'
          and r['meta_good_doc']['metadata'].get('Origin')
          == 'Huila'
          and r['meta_good_doc']['events']['custom']
          == [{'name': 'Z', 't': 60, 'tempF': 210.5}],
          r.get('meta_good'))

    r = run_snippet('compare', SNIPPET_COMPARE)
    check('HUNT-193: a string event time reads as '
          'unstamped', r['str_t'] != 'raised'
          and r['str_t']['charge'] is None, r)
    check('HUNT-193: a NaN event time reads as '
          'unstamped', r['nan_t'] != 'raised'
          and r['nan_t']['charge'] is None, r)
    check('HUNT-193: a numeric string time still '
          'coerces', r['numstr_t'] != 'raised'
          and r['numstr_t']['charge'] == 120.0, r)
    check('HUNT-193: an int time is untouched',
          r['int_t'] != 'raised'
          and r['int_t']['charge'] == 120.0, r)
    check('HUNT-193: alignment treats the junk batch '
          'as a fallback instead of raising',
          r['align_fallbacks'] == ['B'], r)


HUD_JS = """() => {
  const leaves = [...document.querySelectorAll('body *')]
    .filter(e => e.children.length === 0
      && (e.innerText || '').trim());
  const e = leaves.find(x => (x.innerText || '').trim()
    === '00:00');
  if (!e) return null;
  const s = getComputedStyle(e);
  return {sw: e.scrollWidth, cw: e.clientWidth,
          fs: s.fontSize};
}"""


def ui_checks():
    """HUNT-194 live proof: the HUD clock leaf at the
    widths Hunter B measured clipped (600 to 850),
    both themes, plus the 360 control. The clock reads
    00:00 at idle."""
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    TM = '[default]Roastery/AppSettings/ThemeMode'
    try:
        with sync_playwright() as pw:
            for width in (360, 600, 768, 850):
                for theme in ('Dark', 'Light'):
                    P.write_tags([(TM, theme)])
                    browser = R5.launch(pw)
                    ctx = browser.new_context(
                        viewport={'width': width,
                                  'height': 800},
                        timezone_id='America/Denver')
                    try:
                        page = R5.open_page(ctx, '/')
                        page.wait_for_timeout(1500)
                        m = page.evaluate(HUD_JS)
                        check('HUNT-194: HUD clock fits at '
                              '%dpx %s' % (width, theme),
                              m is not None
                              and m['sw'] <= m['cw'],
                              m)
                        if width == 768:
                            check('HUNT-194: HUD values '
                                  'render 15px at 768 %s'
                                  % theme,
                                  m is not None
                                  and m['fs'] == '15px', m)
                            page.screenshot(
                                path=os.path.join(
                                    SHOTS,
                                    'r26-hud-768-%s.png'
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
