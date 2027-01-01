"""Round 25 fresh hunt verification: HUNT-184 to HUNT-187.

HUNT-184 (core._median_filter): the spike filter's
window shrank at the edges instead of extending, so
the last samples of every stored curve were filtered
from a truncated window and a linear ramp bent flat
at the tail. With spikes on (the shipped default) the
stored RoR at Drop read 18.34 (delta), 16.58 (polyfit)
or 11.25 (SG) on a true 20.0 F/min curve, while spikes
off read exactly 20.0 on all three methods and
_sg_series in isolation was exact. Artisan's medfilt
(util.py) extends the boundaries by repeating the
endpoints, which preserves a ramp exactly; the window
indices are now clamped to the ends the same way.

HUNT-185 (artisan._fan_heat_series): sorting the
(t, pct) event tuples reordered two slider presses
inside one sample by percent, so the import stored
the highest percent as the running level regardless
of press order while the fanHeatTrace label took the
lowest, the two contradicting each other. Artisan
orders its events by (index, original position)
(main.py); the events now sort on t alone (stable,
file order inside a tie) and the trace label names
the last press at the time, the level in effect.

HUNT-186 (artisan._profile_epoch_ms): the charge
index and sample were read uncoerced. A string
timeindex ('2') failed the isinstance check, the
charge offset was silently dropped, and every
absolute timestamp of the import (roastStart, event
and series ts, the roast_start column) landed early
by the charge offset while the elapsed times stayed
right; a float timeindex (2.0, the JSON round trip
shape) raised 'list indices must be integers' and
rejected the import outright. The values are now
coerced through _finite_float, the HUNT-173 rule
profile_to_batch already followed.

HUNT-187 (core.background_events, evaluate_playback):
the playback JSON consumers trusted their entries,
so a non-dict entry raised AttributeError, a string
t raised ValueError and a null level raised TypeError
out of evaluate_playback, silently freezing the
analytics behind it in _live_analytics for the rest
of the roast, the HUNT-181 shape in a second JSON
consumer. background_events now filters to dict
entries (the alarm_definitions rule), an unreadable
event time or level skips the one event while the
valid events behind it still fire, and a decoded
non-list fired set is read as empty.

Dismissed this round (recorded in the closing docs):
Hunter B found no new visual defects (desktop sweeps
at 1280 and 1024 in both themes, a full live roast at
360px in both themes with worst-case inputs, BatchDetail
fixtures with press rows and long metadata, three-slot
Compare, the editor in its validation state; the two
overlay flags were wide page leaves passing under
opaque panels, the editor dock and the dropdown list,
the settled occlusion class). Hunter A's dismissals:
duplicate timestamps, out-of-order inputs (no stored
path produces them), single and empty series, interior
method disagreement on an accelerating curve (the
documented smoothing-lag difference), the spike filter
on a genuine step, AUC pre-charge counting (unreachable
from any caller), charge-less and drop-less imports
(Artisan parity), missing optional sections, the
equipment round trip, the Series/InsertBatch casts
(every producer emits safe shapes), the delete
cascade, editor recompute with missing series, and
ror_params junk.

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components; the
button_rule_checks below re-scan every view and fail
if any other component carries a DOM event handler.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0 events,
ThemeMode System, batch 1042 staged).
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
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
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
    path = '/tmp/r25_%s.jy' % name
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
    bd = src(BUILDER)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-184: median window clamps to the '
              'endpoints (%s)' % tag,
              'window = [values[min(n - 1, max(0, j))]' in text)
        check('HUNT-184: the shrinking edge window is '
              'gone (%s)' % tag,
              'values[max(0, i - half):' not in text)
        check('HUNT-187: background events filter to '
              'dicts (%s)' % tag,
              # Polish round 56 (HUNT-406): the filter
              # now feeds the time sort inside
              # background_events; entries still pass
              # isinstance(e, dict) before use.
              'return sorted([e for e in evs' in text
              and 'isinstance(e, dict)], key=_tkey)'
              in text)
        check('HUNT-187: a non-list fired set reads as '
              'empty (%s)' % tag,
              'if not isinstance(fired, list):' in text)
        check('HUNT-187: playback level conversion is '
              'guarded (%s)' % tag,
              # Polish round 56 (HUNT-407): the level
              # coerces through float under a guard and
              # must land on a whole number before
              # int().
              # Polish round 57 (HUNT-412): the read
              # moved into raw_level behind the boolean
              # guard; the coercion shape is unchanged.
              "lf = float(raw_level)" in text
              and 'lvl = int(lf)' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-185: slider events sort on t alone '
              '(%s)' % tag,
              'fan_events.sort(key=lambda e: e[0])' in text
              and 'heat_events.sort(key=lambda e: e[0])'
              in text)
        # HUNT-1004 pin move: bisect one-pass trace
        # labels read the last press maps.
        check('HUNT-185: the trace label names the last '
              'press (%s)' % tag,
              "'Fan %g%%' % _fan_last[t]" in text
              and "'Heat %g%%' % _heat_last[t]" in text)
        check('HUNT-186: charge index and sample are '
              'coerced (%s)' % tag,
              '_ci = _finite_float(ti[0])' in text
              and '_tv = _finite_float(timex[_i])' in text)
        check('HUNT-186: the uncoerced isinstance read '
              'is gone (%s)' % tag,
              'isinstance(ti[0], (int, float))' not in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py'):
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
\timport roastery.core as core
\tout = {}
\tbase = core.ror_params()
\ttemps = [200.0 + float(i * 10) for i in range(16)]
\tpts = [(float(30 * i), temps[i]) for i in range(16)]
\tout['medfilt_tail'] = core._median_filter(temps, 5)[-4:]
\tout['medfilt_head'] = core._median_filter(temps, 5)[:3]
\tfor name, kw in (('delta', {'polyfit': False}),
\t                 ('polyfit', {'polyfit': True,
\t                              'optimal': False}),
\t                 ('sg', {'polyfit': True,
\t                         'optimal': True})):
\t    for sp in (True, False):
\t        p = dict(base)
\t        p.update(kw)
\t        p['span'] = 20
\t        p['spikes'] = sp
\t        s = core.compute_ror_series(pts, p, offline=True)
\t        out['%s_spikes_%s_tail' % (name, sp)] = \\
\t            [r for _t, r in s[10:]]
\tRESULT = out
"""

SNIPPET_IMPORT = """
\timport roastery.artisan as art
\tout = {}
\tdef prof(ti, spec=None, stys=None, svals=None):
\t    timex = [float(30 * i) for i in range(21)]
\t    temp2 = [200.0 + 10.0 * i for i in range(21)]
\t    p = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t         'temp1': [-1.0] * 21, 'timeindex': ti,
\t         'roastepoch': 1767225600,
\t         'roastisodate': '2026-01-01',
\t         'roasttime': '00:00:00', 'beans': 'TieTest',
\t         'etypes': ['Fan', 'Drum', 'Damper', 'Heater',
\t                    '--']}
\t    if spec is not None:
\t        p['specialevents'] = spec
\t        p['specialeventstype'] = stys
\t        p['specialeventsvalue'] = svals
\t        p['specialeventsStrings'] = ['x'] * len(spec)
\t    return p
\tpA = prof([2, 8, 14, 0, 0, 0, 20, 0], spec=[5, 5],
\t          stys=[0, 0], svals=[11.0, 0.0])
\tdocA, ptsA, _pa = art.profile_to_batch(pA, 9962)
\tout['tie_100_0_fan'] = [pt['fan'] for pt in ptsA
\t                        if pt['t'] == 120]
\tout['tie_100_0_trace'] = docA['fanHeatTrace']
\tpB = prof([2, 8, 14, 0, 0, 0, 20, 0], spec=[5, 5],
\t          stys=[0, 0], svals=[0.0, 11.0])
\tdocB, ptsB, _pb = art.profile_to_batch(pB, 9962)
\tout['tie_0_100_fan'] = [pt['fan'] for pt in ptsB
\t                        if pt['t'] == 120]
\tout['tie_0_100_trace'] = docB['fanHeatTrace']
\tpN = prof([2, 8, 14, 0, 0, 0, 20, 0])
\tdocN, _pn, _ppn = art.profile_to_batch(pN, 9962)
\tout['num_roastStart'] = docN['roastStart']
\tpS = prof(['2', '8', '14', '0', '0', '0', '20', '0'])
\tdocS, _ps, _pps = art.profile_to_batch(pS, 9962)
\tout['str_roastStart'] = docS['roastStart']
\tout['str_charge_ts'] = (docS['events']['charge']
\t                        or {}).get('ts')
\tout['str_drop_t'] = (docS['events']['drop']
\t                     or {}).get('t')
\ttry:
\t    pF = prof([2.0, 8.0, 14.0, 0, 0, 0, 20.0, 0])
\t    docF, _pf, _ppf = art.profile_to_batch(pF, 9962)
\t    out['float_ok'] = True
\t    out['float_roastStart'] = docF['roastStart']
\texcept Exception as e:
\t    out['float_ok'] = False
\t    out['float_err'] = str(e)[:120]
\tRESULT = out
"""

SNIPPET_PLAYBACK = """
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
\t    core.write_members([('PlaybackEnabled', True),
\t                        ('State', 'Roasting'),
\t                        ('PlaybackActive', False),
\t                        ('_PlaybackFiredJson', '[]'),
\t                        ('PlaybackText', '')])
\t    def try_pb(label, evs, fired_json='[]'):
\t        system.tag.writeBlocking(
\t            [core.BACKGROUND_EVENTS_TAG],
\t            [system.util.jsonEncode(evs)])
\t        core.write_members(
\t            [('PlaybackActive', False),
\t             ('_PlaybackFiredJson', fired_json),
\t             ('PlaybackText', '')])
\t        try:
\t            core.evaluate_playback(400.0, 100)
\t            out[label] = 'ok'
\t            out[label + '_text'] = core.read_members(
\t                ['PlaybackText'])['PlaybackText']
\t        except:
\t            out[label] = 'raised'
\t    try_pb('valid', [valid])
\t    try_pb('nondict', ['junk', valid])
\t    try_pb('badt', [{'t': 'abc', 'kind': 'Fan',
\t                     'level': 7}])
\t    try_pb('badt_first', [{'t': 'abc', 'kind': 'Fan',
\t                           'level': 7}, valid])
\t    try_pb('nonelevel', [{'t': 50, 'kind': 'Fan',
\t                          'level': None}])
\t    try_pb('badfired', [valid],
\t           fired_json=system.util.jsonEncode('abc'))
\tfinally:
\t    core.write_members([(m, saved[m]) for m in members])
\t    system.tag.writeBlocking(
\t        [core.BACKGROUND_EVENTS_TAG], [saved_bg])
\tout['restored_state'] = core.read_members(
\t    ['State'])['State']
\tRESULT = out
"""


def _near(vals, target, tol):
    return all(v is not None and abs(v - target) <= tol
               for v in vals)


def live_checks():
    r = run_snippet('ror', SNIPPET_ROR)
    check('HUNT-184: the median filter preserves a '
          'linear ramp at the tail',
          r['medfilt_tail'] == [320.0, 330.0, 340.0, 350.0],
          r['medfilt_tail'])
    check('HUNT-184: the median filter preserves the '
          'ramp at the head too',
          r['medfilt_head'] == [200.0, 210.0, 220.0],
          r['medfilt_head'])
    for name in ('delta', 'polyfit', 'sg'):
        check('HUNT-184: %s with spikes ON reads the '
              'true 20 F/min through Drop' % name,
              _near(r['%s_spikes_True_tail' % name], 20.0,
                    0.6),
              r['%s_spikes_True_tail' % name])
        check('HUNT-184: %s with spikes OFF is '
              'unchanged' % name,
              _near(r['%s_spikes_False_tail' % name], 20.0,
                    0.6),
              r['%s_spikes_False_tail' % name])

    r = run_snippet('import', SNIPPET_IMPORT)
    check('HUNT-185: 100%% then 0%% at one sample '
          'imports the last press (level 1)',
          r['tie_100_0_fan'] == [1], r['tie_100_0_fan'])
    check('HUNT-185: its trace label and level agree '
          '(Fan 0%, level 1)',
          len(r['tie_100_0_trace']) == 1
          and r['tie_100_0_trace'][0]['label'] == 'Fan 0%'
          and r['tie_100_0_trace'][0]['fan'] == 1.0,
          r['tie_100_0_trace'])
    check('HUNT-185: 0%% then 100%% imports level 9',
          r['tie_0_100_fan'] == [9], r['tie_0_100_fan'])
    check('HUNT-185: its trace label names the 100% '
          'press', len(r['tie_0_100_trace']) == 1
          and r['tie_0_100_trace'][0]['label']
          == 'Fan 100%'
          and r['tie_0_100_trace'][0]['fan'] == 9.0,
          r['tie_0_100_trace'])
    check('HUNT-186: numeric timeindex control reads '
          'the charge offset',
          r['num_roastStart'] == '2026-01-01T00:01:00',
          r['num_roastStart'])
    check('HUNT-186: a string timeindex lands the '
          'same absolute times as the numeric one',
          r['str_roastStart'] == r['num_roastStart']
          and r['str_charge_ts'] == '2026-01-01T00:01:00',
          r)
    check('HUNT-186: elapsed times are untouched by '
          'the coercion (drop at 540)',
          r['str_drop_t'] == 540, r['str_drop_t'])
    check('HUNT-186: a float timeindex imports '
          'instead of raising, with the same offset',
          r['float_ok'] is True
          and r['float_roastStart']
          == '2026-01-01T00:01:00', r)

    r = run_snippet('playback', SNIPPET_PLAYBACK)
    check('HUNT-187: the valid playback event fires '
          '(control)', r['valid'] == 'ok'
          and r['valid_text'] == 'Background: Fan 7', r)
    check('HUNT-187: a non-dict entry does not raise '
          'and the valid event behind it fires',
          r['nondict'] == 'ok'
          and r['nondict_text'] == 'Background: Fan 7', r)
    check('HUNT-187: a string event time does not '
          'raise', r['badt'] == 'ok', r)
    check('HUNT-187: a bad-time entry is skipped and '
          'the valid event behind it fires',
          r['badt_first'] == 'ok'
          and r['badt_first_text'] == 'Background: Fan 7',
          r)
    check('HUNT-187: a null level does not raise',
          r['nonelevel'] == 'ok', r)
    check('HUNT-187: a corrupt fired set does not '
          'raise and the event still fires',
          r['badfired'] == 'ok'
          and r['badfired_text'] == 'Background: Fan 7',
          r)
    check('HUNT-187: playback probe restored the '
          'lab state', r['restored_state'] == 'Idle', r)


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
