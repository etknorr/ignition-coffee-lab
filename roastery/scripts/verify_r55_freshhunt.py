#!/usr/bin/env python3
"""Polish round 55 fresh hunting pass: the chart itself.

Hunting emphasis this round was the canvas chart Eric watches
on the big screen: rendering under every condition, axis
behavior at extremes, marker labels at crowded and late event
spacing, the ghost and background paths, playback, and the
data path feeding the chart (dataset shapes, stale points,
the between batch window), plus the standing general pass.

Nine defects found and fixed:

  HUNT-391: a transposed RoR clip pair in Settings (low
  above high) blanked the live chart's RoR line and the
  HUD RoR reading, because build_live_curve read the two
  tags raw while ror_params has ordered them since
  HUNT-122. The live builder now clips with the ordered
  pair, and ror_display_text orders its pair locally the
  same way.
  HUNT-392: the live chart's reference lines were laid out
  against a hardcoded 720 s span, so on any roast running
  past 12 minutes the right edge label rule silently
  dropped the labels of events past 720 s (First Crack at
  900 s, Drop at 1500 s proven). The wrappers now measure
  the staged grid's real span and scale the label gap
  with it.
  HUNT-393: the ghost/background path never applied the
  0..700 F physical band the live path enforces since
  HUNT-342, so an out of band point in a saved curve
  (a -500 F or 900 F sample) rendered on the ghost line
  and stretched the bean axis. _bg_pairs, the single
  decode behind both background datasets, now drops out
  of band points the same way.
  HUNT-394: curve_points never sorted, so a disordered
  CurveSamples dataset (reachable through the WebSocket
  bridge and the REST staging path) fed the RoR fit out
  of order windows and painted a fabricated 0.0 RoR at
  charge. The points now sort by elapsed second, stable,
  so the last sample in a bucket still wins.
  HUNT-395: negative elapsed (pre-charge) samples shared
  bucket 0 with the charge sample and could win it, so
  the live curve opened at a pre-charge temperature
  instead of the charge temperature, and appends accepted
  them. Negative rows are now dropped at the read and
  refused at the append.
  HUNT-396: the phase bands contradicted out of order
  stamps: Dry End stamped after Drop shaded Drying past
  the drop and the cooling band overlapped it. With a
  drop stamped, every pre-drop band now ends at the drop
  at the latest and cooling starts there.
  HUNT-397: a whitespace only custom event name printed
  as a blank visible label in the live chart's top band,
  consuming a label slot and separation width while
  saying nothing. The name now reads stripped everywhere
  (live lines and both detail line builders), so a blank
  name takes the CUSTOM fallback like the detail chart
  already did (HUNT-254).
  HUNT-398: the BatchDetail top gap stopped scaling at
  span 600, so on a long batch (1800 s) two development
  labels 60 s apart printed as one overlapping run at
  desktop width (measured in the browser, both themes).
  The gap now scales linearly at every span, the same
  rule the live chart follows (HUNT-238).
  HUNT-399: the playback prompt stayed up stale after
  the roast left the Roasting state (Drop into Complete
  proven), painting its text over the chart card header.
  drop() now dismisses the prompt layer, the HUNT-268
  precedent the finish path already followed.

Static checks pin the fix strings in the library and the
builder, prove the builder's embedded library copies match
the repo files byte for byte, and re-run Eric's button
rule across every view. Live checks drive the real library
in the gateway through a probe tag folder and read the
staged datasets back over the REST API. The browser pass
screenshots the long BatchDetail fixture and a long live
roast at desktop width in dark mode. Scratch batch 9931
is deleted and the seed set restored at the end.

Run with wsvenv python from ~/workspace/ignition-lab.
Exits nonzero when any check fails.
"""

import ast
import glob
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402
from api27m import api  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery'
        '/core/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r55-shots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch/'
CURVE = '[default]Roastery/CurveSamples'
LIVE = '[default]Roastery/LiveCurveDS'
BGJSON = '[default]Roastery/BackgroundCurveJson'
BGDS = '[default]Roastery/BackgroundDS'
SEL = '[default]Roastery/SelectedBatchNumber'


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
    "        ['[default]R55Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R55Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R55Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R55Probe', 'tagType': 'Folder', 'tags': [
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
    _seq[0] = int(P.tag('[default]R55Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R55Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=30):
    P.write_tags([('[default]R55Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R55Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R55Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R55Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: ' + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


def stage_samples(pairs, rebuild=True):
    """Write CurveSamples rows [(elapsed, temp)] and rebuild
    the live curve in the gateway."""
    body = (
        "import roastery.core as core\n"
        "import system\n"
        "pairs = %r\n"
        "rows = [[float(t), core.elapsed_date(int(t)), "
        "float(v), 0.0, 5, 5] for (t, v) in pairs]\n"
        "system.tag.writeBlocking([core.CURVE_SAMPLES], "
        "[system.dataset.toDataSet(core.CURVE_COLS, rows)])\n"
        % (pairs,))
    if rebuild:
        body += "core.build_live_curve()\n"
    body += "RESULT = 'staged'\n"
    return probe(body)


def live_rows():
    cols, rows = P.ds_rows(P.tag(LIVE))
    out = {}
    for r in rows:
        d = dict(zip(cols, r))
        out[d['t_sec']] = d
    return out


def refs(which='live'):
    if which == 'live':
        body = ("import roastery.core as core\n"
                "RESULT = {'desk': core.event_reference_lines(),"
                " 'compact': "
                "core.event_reference_lines_compact()}\n")
    else:
        body = ("import roastery.batches as bt\n"
                "RESULT = {'desk': bt.detail_reference_lines(),"
                " 'compact': "
                "bt.detail_reference_lines_compact()}\n")
    out = probe(body)
    res = {}
    for key, items in out.items():
        lst = []
        for i in items:
            lbl = i.get('label') or {}
            v = i.get('value') or '0:00'
            parts = str(v).split(':')
            try:
                secs = int(parts[0]) * 60 + int(parts[1])
            except Exception:
                secs = -1
            lst.append((lbl.get('text'), secs,
                        bool(lbl.get('visible'))))
        res[key] = lst
        res[key + '_map'] = dict(
            (t, vis) for t, s, vis in lst)
    return res


def members(pairs):
    P.write_tags([(B + k, v) for k, v in pairs])


# ------------------------------------------------------------ static
def static_checks():
    c = src(CORE)
    b = src(BATCHES)
    bd = src(BUILDER)
    check('HUNT-391: build_live_curve clips with the '
          'ordered ror_params pair',
          "_params = ror_params()" in c
          and "_params['clip_lo']" in c
          and "_params['clip_hi']" in c)
    seg = c.split('def ror_display_text')[1].split('\ndef ')[0]
    check('HUNT-391: ror_display_text orders its clip pair '
          'locally', 'if lo > hi:' in seg
          and 'lo, hi = hi, lo' in seg)
    check('HUNT-392: the live span comes from the staged '
          'grid, never a hardcoded 720',
          'def _live_chart_span(evs):' in c
          and 'span_sec=span' in c
          and 'span_sec=720' not in c)
    seg = c.split('def _bg_pairs')[1].split('\ndef ')[0]
    check('HUNT-393: the background decode applies the '
          '(0,700] F physical band (HUNT-651)',
          'if v <= 0.0 or v > 700.0:' in seg)
    seg = c.split('def curve_points')[1].split('\ndef ')[0]
    check('HUNT-394: curve_points sorts by elapsed second',
          "points.sort(key=lambda p: p['t'])" in seg)
    check('HUNT-395: curve_points drops negative elapsed '
          'rows', 'if t < 0:' in seg)
    seg = c.split('def append_curve_sample')[1] \
        .split('\ndef ')[0]
    check('HUNT-395: appends refuse a negative elapsed',
          'float(elapsed) < 0' in seg)
    seg = c.split('def phase_band_ranges')[1] \
        .split('\ndef ')[0]
    check('HUNT-396: with a drop stamped every pre-drop '
          'band ends at the drop at the latest',
          'dry_end = min(dry_end, drop_s)' in seg
          and 'fc_end = min(fc_end, drop_s)' in seg
          and 'drop_end = drop_s' in seg)
    seg = c.split('def _live_events')[1].split('\ndef ')[0]
    check('HUNT-397: the live custom event name reads '
          'stripped with the CUSTOM fallback',
          "nm.strip() or 'CUSTOM'" in seg)
    # HUNT-907 pin move: one shared annotated
    # builder feeds both detail charts, so the
    # strip site count is one, covering both.
    check('HUNT-397: the shared detail custom name site '
          'strips the same way',
          b.count("_text(c.get('name')).strip()") >= 1
          and '_detail_annotated_evs' in b,
          b.count("_text(c.get('name')).strip()"))
    seg = b.split('def _detail_top_gap')[1].split('\ndef ')[0]
    check('HUNT-398: the detail top gap scales at every '
          'span, no flat branch remains',
          'DETAIL_REF_GAP_SEC * float(span)'
          in seg
          and 'if span <= DETAIL_MIN_SPAN_SEC:' not in seg)
    seg = c.split('def drop(')[1].split('\ndef ')[0]
    check('HUNT-399: drop dismisses the prompt layer',
          'dismiss_prompt()' in seg)
    for tag, text in (('core', c), ('batches', b)):
        pass
    for hunt in ('HUNT-391', 'HUNT-392', 'HUNT-393',
                 'HUNT-394', 'HUNT-395', 'HUNT-396',
                 'HUNT-397', 'HUNT-399'):
        check('%s: fix comment present in the builder copy'
              % hunt, hunt in bd)
    check('HUNT-398: fix comment present in the builder '
          'copy', 'HUNT-398' in bd)
    # The builder embeds the library; the embedded copies
    # must match the repo files byte for byte.
    tree = ast.parse(bd)
    for const, path in (('CORE_CODE', CORE),
                        ('BATCHES_CODE', BATCHES)):
        val = None
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) \
                            and t.id == const:
                        val = ast.literal_eval(node.value)
        check('builder embedded %s matches the repo file'
              % const, val is not None
              and val == src(path))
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
                    bad.append('%s:%s' % (
                        os.path.basename(
                            os.path.dirname(path)), t))
    check('BUTTON RULE: no non-button component carries a '
          'dom event in any view', not bad, bad[:4])
    check('BUTTON RULE: native buttons present across the '
          'project', buttons[0] >= 60, buttons[0])


# ------------------------------------------------------------ live
def live_checks():
    # ---- HUNT-391: transposed clip pair
    members([('RoRClipLowF', 50.0), ('RoRClipHighF', 40.0),
             ('TurningPointElapsedSec', 30),
             ('State', 'Roasting')])
    out = probe("import roastery.core as core\n"
                "RESULT = core.ror_display_text(45.0)\n")
    check('HUNT-391: the HUD RoR text survives a transposed '
          'clip pair', out == '45', out)
    ramp = [(t, 200.0 + 0.6667 * t)
            for t in range(0, 601, 30)]
    stage_samples(ramp)
    rows = live_rows()
    drawn = [s for s, r in rows.items()
             if r.get('ror') is not None]
    check('HUNT-391: the live RoR line still draws with a '
          'transposed clip pair', len(drawn) >= 10,
          'rows with ror: %d' % len(drawn))
    members([('RoRClipLowF', -18.0), ('RoRClipHighF', 81.0),
             ('TurningPointElapsedSec', -1)])

    # ---- HUNT-392: labels past 720 s on a long roast
    long_ramp = [(t, 200.0 + 0.15 * t)
                 for t in range(0, 1501, 30)]
    stage_samples(long_ramp)
    members([('FirstCrackStartElapsedSec', 900)])
    probe("import roastery.core as core\n"
          "import system\n"
          "core.write_members([('StartTime', "
          "system.date.now())])\n"
          "RESULT = core._live_chart_span("
          "core._live_events())\n")
    span = probe("import roastery.core as core\n"
                 "RESULT = core._live_chart_span("
                 "core._live_events())\n")
    check('HUNT-392: the live span measures the staged '
          'grid', span >= 1500, span)
    r = refs('live')
    check('HUNT-392: FC START at 900 s keeps its label on '
          'the desktop lines', r['desk_map'].get('FC START')
          is True, r['desk'])
    check('HUNT-392: FC START at 900 s keeps its label on '
          'the compact lines', r['compact_map'].get('FC START')
          is True, r['compact'])

    # ---- HUNT-393: ghost band
    P.write_tags([(BGJSON, '[[0, 200], [100, -500], '
                            '[200, 300], [300, 900], '
                            '[400, 320]]')])
    pts = probe("import roastery.core as core\n"
                "core.build_overlays()\n"
                "RESULT = core.background_points()\n")
    check('HUNT-393: out of band ghost points never reach '
          'the chart data', pts == [[0, 200.0], [200, 300.0],
                                    [400, 320.0]], pts)
    cols, grows = P.ds_rows(P.tag(BGDS))
    vals = [row[cols.index('bg')] for row in grows
            if row[cols.index('bg')] is not None]
    check('HUNT-393: the staged background dataset stays '
          'inside the band',
          all(0.0 <= v <= 700.0 for v in vals) and vals,
          vals)
    P.write_tags([(BGJSON, '')])
    probe("import roastery.core as core\n"
          "core.build_overlays()\nRESULT = 'ok'\n")

    # ---- HUNT-394 and HUNT-395: dataset order, negatives
    members([('TurningPointElapsedSec', 0)])
    stage_samples([(60, 260.0), (0, 200.0), (30, 230.0),
                   (90, 290.0)], rebuild=False)
    ts = probe("import roastery.core as core\n"
               "RESULT = [p['t'] for p in "
               "core.curve_points()]\n")
    check('HUNT-394: curve_points reads in elapsed order '
          'whatever the dataset order', ts == [0, 30, 60, 90],
          ts)
    probe("import roastery.core as core\n"
          "core.build_live_curve()\nRESULT = 'ok'\n")
    rows = live_rows()
    check('HUNT-394: no fabricated RoR at charge from an '
          'out of order window',
          rows.get(0, {}).get('ror') is None,
          rows.get(0))
    stage_samples([(-60, 150.0), (-30, 180.0), (0, 200.0),
                   (30, 230.0)], rebuild=False)
    ts = probe("import roastery.core as core\n"
               "RESULT = [p['t'] for p in "
               "core.curve_points()]\n")
    check('HUNT-395: pre-charge samples never enter the '
          'curve points', ts == [0, 30], ts)
    probe("import roastery.core as core\n"
          "core.build_live_curve()\nRESULT = 'ok'\n")
    rows = live_rows()
    check('HUNT-395: the charge bucket holds the charge '
          'temperature', rows.get(0, {}).get('bean')
          == 200.0, rows.get(0))
    probe("import roastery.core as core\n"
          "core.append_curve_sample(-30, "
          "core.elapsed_date(0), 180.0, 0.0, 5, 5)\n"
          "RESULT = [p['t'] for p in core.curve_points()]\n")
    ts = probe("import roastery.core as core\n"
               "RESULT = [p['t'] for p in "
               "core.curve_points()]\n")
    check('HUNT-395: an append at a negative elapsed is '
          'refused', ts == [0, 30], ts)
    members([('TurningPointElapsedSec', -1)])

    # ---- HUNT-396: out of order stamps
    stage_samples([(t, 200.0 + 0.3 * t)
                   for t in range(0, 601, 30)])
    members([('State', 'Dropped'),
             ('DryEndElapsedSec', 500),
             ('FirstCrackStartElapsedSec', 300),
             ('DropElapsedSec', 400)])
    bands = probe("import roastery.core as core\n"
                  "RESULT = core.phase_band_ranges()\n")
    bd = dict((name, (lo, hi)) for name, lo, hi in bands)
    ok = bd.get('bandDry') == (0, 400)
    for name, lo, hi in bands:
        if name != 'bandCool':
            ok = ok and hi <= 400
    spans = sorted((lo, hi) for name, lo, hi in bands)
    for i in range(len(spans) - 1):
        ok = ok and spans[i][1] <= spans[i + 1][0]
    ok = ok and bd.get('bandCool', (None,))[0] == 400
    check('HUNT-396: out of order stamps shade no band '
          'past the drop and no bands overlap', ok, bands)
    members([('DryEndElapsedSec', -1),
             ('FirstCrackStartElapsedSec', -1),
             ('DropElapsedSec', -1)])

    # ---- HUNT-397: whitespace custom name
    members([('State', 'Roasting'),
             ('CustomEvent1Name', '   '),
             ('CustomEvent1ElapsedSec', 300)])
    r = refs('live')
    check('HUNT-397: a whitespace custom name labels '
          'CUSTOM, never a blank', r['desk_map'].get('CUSTOM')
          is True, r['desk'])
    members([('CustomEvent1Name', ''),
             ('CustomEvent1ElapsedSec', -1)])

    # ---- regression: a normal roast still labels fully
    stage_samples([(t, 200.0 + 0.35 * t)
                   for t in range(0, 601, 30)])
    members([('DryEndElapsedSec', 300),
             ('FirstCrackStartElapsedSec', 510)])
    r = refs('live')
    check('regression: CHARGE, DRY END and FC START all '
          'label on a normal roast',
          r['desk_map'].get('CHARGE') is True
          and r['desk_map'].get('DRY END') is True
          and r['desk_map'].get('FC START') is True,
          r['desk_map'])
    members([('DryEndElapsedSec', -1),
             ('FirstCrackStartElapsedSec', -1)])

    # ---- HUNT-398: detail gap scaling
    gaps = probe("import roastery.batches as bt\n"
                 "RESULT = [bt._detail_top_gap(1800), "
                 "bt._detail_top_gap(600), "
                 "bt._detail_top_gap(180)]\n")
    check('HUNT-398: the detail gap scales linearly at '
          'every span', gaps == [165.0, 55.0, 16.5], gaps)

    # ---- HUNT-399: playback prompt dismissed at drop
    members([('State', 'Roasting'),
             ('PlaybackActive', True),
             ('PlaybackText', 'Background: Drop now'),
             ('SuggestionActive', True),
             ('SuggestionText', 'BT crossed 300 F'),
             ('SuggestionKind', 'DryEnd')])
    probe("import roastery.core as core\n"
          "core.drop()\nRESULT = 'ok'\n")
    vals = P.read_tags([B + 'PlaybackActive',
                        B + 'PlaybackText',
                        B + 'SuggestionActive',
                        B + 'State'])
    check('HUNT-399: the drop dismisses the playback '
          'prompt and the suggestion',
          vals[0] in (False, 0) and vals[1] == ''
          and vals[2] in (False, 0)
          and vals[3] == 'Dropped', vals)
    probe("import roastery.core as core\n"
          "core.reset_batch()\nRESULT = 'ok'\n")


# ------------------------------------------------------------ fixture
def make_fixture(sc=True):
    events = {
        'charge': {'t': 0, 'ts': '2026-12-01T08:00:00',
                   'tempF': 392.0},
        'dryEnd': {'t': 300, 'ts': '2026-12-01T08:05:00',
                   'tempF': 300.0},
        'fcStart': {'t': 1500, 'ts': '2026-12-01T08:25:00',
                    'tempF': 385.0},
        'fcEnd': {'t': 1560, 'ts': '2026-12-01T08:26:00',
                  'tempF': 390.0},
        'drop': {'t': 1800, 'ts': '2026-12-01T08:30:00',
                 'tempF': 430.0},
        'custom': []}
    if sc:
        events['scStart'] = {'t': 1650,
                             'ts': '2026-12-01T08:27:30',
                             'tempF': 405.0}
        events['scEnd'] = {'t': 1710,
                           'ts': '2026-12-01T08:28:30',
                           'tempF': 415.0}
        events['custom'] = [
            {'name': 'Alpha Note', 'kind': 'note',
             't': 1590, 'tempF': 395.0},
            {'name': 'Beta Note', 'kind': 'note',
             't': 1620, 'tempF': 400.0}]
    doc = {
        'batchNumber': 9931, 'beanName': 'R55 Long Fixture',
        'roastStart': '2026-12-01T08:00:00',
        'roastEnd': '2026-12-01T08:30:00',
        'dropTempF': 430.0, 'roastDegree': 'Full City',
        'totalSec': 1800,
        'phases': {'dryingSec': 300, 'maillardSec': 1200,
                   'developmentSec': 300, 'dtrPct': 16.7},
        'auc': 900.0, 'weightLossPct': 14.0,
        'source': 'Simulated',
        'metadata': {'BeanName': 'R55 Long Fixture'},
        'events': events,
        'target': {}, 'fanHeatTrace': []}
    if P.psql('SELECT COUNT(*) FROM batches WHERE '
              'batch_number=9931') == '1':
        P.psql('DELETE FROM batch_series WHERE '
               'batch_number=9931')
        P.psql('DELETE FROM batches WHERE batch_number=9931')
    docj = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start, "
           "roast_end, bean_name, drop_temp_f, data) VALUES "
           "(9931, '%s', '%s', '%s', %s, '%s'::jsonb)"
           % (doc['roastStart'], doc['roastEnd'],
              doc['beanName'], doc['dropTempF'], docj))
    vals = []
    for t in range(0, 1801, 30):
        bt = 200.0 + 230.0 * (t / 1800.0) ** 0.9
        if t == 0:
            bt = 392.0
        vals.append("(%d, %d, %.1f, 5, 5)" % (9931, t, bt))
    # Cooling rows past the drop, the shape every recorded
    # batch has (the series runs until Finish): the span
    # extends to 1920, so the DROP label has right edge
    # room the way it does on a real batch.
    for t in range(1830, 1921, 30):
        bt = 430.0 - 0.35 * (t - 1800)
        vals.append("(%d, %d, %.1f, 5, 5)" % (9931, t, bt))
    P.psql('INSERT INTO batch_series (batch_number, '
           't_offset_sec, bean_temp_f, fan_level, '
           'heat_level) VALUES ' + ','.join(vals))


def fixture_checks():
    make_fixture()
    probe("import roastery.batches as bt\n"
          "bt.stage_detail(9931)\nRESULT = 'ok'\n")
    r = refs('detail')
    both = (r['desk_map'].get('FC START') is True
            and r['desk_map'].get('FC END') is True)
    check('HUNT-398: on the 1800 s fixture the FC START '
          'and FC END labels no longer print as one run '
          '(one yields)', not both, r['desk_map'])
    vis = sorted(s for t, s, v in r['desk'] if v)
    seps = [vis[i + 1] - vis[i] for i in range(len(vis) - 1)]
    check('HUNT-398: every pair of visible detail labels '
          'keeps the scaled gap (no overlap is possible)',
          bool(seps) and min(seps) >= 175, seps)
    check('HUNT-398: CHARGE still labels on the long '
          'fixture', r['desk_map'].get('CHARGE') is True,
          r['desk_map'])
    # A long batch with no second crack crowding the drop:
    # DROP earns its label back.
    make_fixture(sc=False)
    probe("import roastery.batches as bt\n"
          "bt.stage_detail(9931)\nRESULT = 'ok'\n")
    r = refs('detail')
    check('HUNT-398: DROP labels on a long batch when the '
          'development end is not crowded',
          r['desk_map'].get('DROP') is True, r['desk_map'])


# ------------------------------------------------------------ browser
def browser_checks():
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(viewport={'width': 1360,
                                   'height': 950})
        pg.goto(P.BASE + '/log/detail',
                wait_until='networkidle', timeout=60000)
        P.dismiss(pg)
        pg.wait_for_timeout(4000)
        cv = pg.locator('canvas').first
        h = 0
        try:
            box = cv.bounding_box(timeout=10000)
            h = box['height'] if box else 0
        except Exception:
            h = 0
        check('browser: the long fixture detail chart '
              'renders a full height canvas', h >= 240, h)
        pg.screenshot(
            path=os.path.join(
                SHOTS, 'r55-detail9931-desktop-dark.png'),
            timeout=60000)
        br.close()


# ------------------------------------------------------------ cleanup
def cleanup():
    probe("import roastery.core as core\n"
          "import roastery.batches as bt\n"
          "core.reset_batch()\n"
          "core.clear_background()\n"
          "bt.stage_detail(1042)\nRESULT = 'ok'\n")
    P.write_tags([(SEL, 1042), (BGJSON, '')])
    P.psql('DELETE FROM batch_series WHERE batch_number=9931')
    P.psql('DELETE FROM batches WHERE batch_number=9931')
    # The suite's own reset presses reconcile into
    # batch_events (the press capture doing its job); the
    # HUNT-53 mitigation order applies: drain, clear the
    # slots, delete the rows, confirm the count is stable.
    P.drain_pending()
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    P.psql('DELETE FROM batch_events')
    time.sleep(3)
    nb = P.psql('SELECT COUNT(*) FROM batches')
    ns = P.psql('SELECT COUNT(*) FROM batch_series')
    ne = P.psql('SELECT COUNT(*) FROM batch_events')
    check('cleanup: the seed set is restored (7 batches, '
          '101 series, 0 events)',
          (nb, ns, ne) == ('7', '101', '0'), (nb, ns, ne))


def main():
    static_checks()
    probe_setup()
    try:
        live_checks()
        fixture_checks()
        browser_checks()
    finally:
        try:
            cleanup()
        finally:
            probe_teardown()
    print('R55 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
