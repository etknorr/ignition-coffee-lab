#!/usr/bin/env python3
"""Round 109 verification. HUNT-934 RoR axis range
auto and manual (RorAxisAuto/Min/Max tags, manual
0 to 47 shipped axis, auto max fits int(dmax)+1,
pins 47 while roasting, max edit turns auto off,
min edit keeps it, measured RoR unclamped on roast
and detail, compare keeps fixed 0 to 40 clamp).
Fixer HUNT-935 to 951: plotter k/o axis mapping,
F stack per slot, duplicate second collapse,
similarity and segment timing, unavailable anchor
naming, huge int carry refusal, orphaned FC fcsRor,
offset edit live recompute, alarm All On/Off editor
preservation, gap note label, crossed label parse,
Settings copy honesty, ghost/plan fit note, deep
nesting refusal, set repair, first known at Drop.
Targeted lab restore, r108 shape.
"""
import glob
import hashlib
import json
import os
import sys
import time

LAB = '/home/hatch/workspace/ignition-lab'
REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
sys.path.insert(0, LAB)
sys.path.insert(0, REPO + '/roastery/scripts')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r81_freshhunt as R81  # noqa: E402
import verify_r83_freshhunt as R83  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
C = R + 'Calculator/'
SHOTS = LAB + '/r109-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE + "import roastery.artisan as ra\n"

GEO_JS = """() => {
  const btns = [];
  const offs = [];
  for (const b of document.querySelectorAll('button')) {
    const r = b.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    btns.push({t: (b.innerText || '').trim(),
               x: r.x, y: r.y, w: r.width,
               h: r.height});
    const t = b.querySelector('.text');
    if (!t || !(b.innerText || '').trim()
        || r.height < 28) continue;
    const tr = t.getBoundingClientRect();
    offs.push({label: (b.innerText || '').trim()
                    .slice(0, 28),
               off: Math.abs((tr.y + tr.height / 2)
                             - (r.y + r.height / 2))});
  }
  const inputs = [];
  for (const e of document.querySelectorAll('input')) {
    const r = e.getBoundingClientRect();
    if (r.width > 30 && r.height > 0)
      inputs.push({x: r.x, y: r.y, w: r.width,
                   h: r.height, v: e.value});
  }
  const heads = [];
  const want = ['RATE OF RISE AXIS', 'Auto max',
                'Reset RoR axis', 'Math Plotter'];
  for (const e of document.querySelectorAll('*')) {
    const t = (e.innerText || '').trim();
    if (want.includes(t) && e.children.length === 0) {
      const r = e.getBoundingClientRect();
      if (r.width > 0)
        heads.push({t: t, x: r.x, y: r.y,
                    w: r.width, h: r.height});
    }
  }
  return {btns: btns, offs: offs, inputs: inputs,
          heads: heads,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 90000)};
}"""

ALARM_ORIG = [None]
ED_FIELDS = ('Idx', 'Name', 'Message', 'Enabled',
             'Guard', 'OffsetSec', 'Source', 'Cond',
             'Value', 'Action', 'GuardAlarmIdx',
             'GuardAlarmKey', 'GuardAlarmName',
             'GuardAlarmNeg', 'GuardAlarmRel',
             'SetName')
ED_ORIG = [None]

ANNO_DEFAULTS = []
for _kind, _show in (('Fan', False), ('Heat', False),
                     ('Custom', True)):
    ANNO_DEFAULTS += [
        (_kind + 'AnnoTemplate', ''),
        (_kind + 'AnnoShow', _show),
        (_kind + 'AnnoColor', 'default'),
        (_kind + 'AnnoWidth', 1.5),
        (_kind + 'AnnoOpacity', 0.9)]

CALC_DEFAULTS = [
    ('WeightConvValue', 200.0),
    ('WeightConvFrom', 'g'), ('WeightConvTo', 'oz'),
    ('VolumeConvValue', 1000.0),
    ('VolumeConvFrom', 'ml'), ('VolumeConvTo', 'l'),
    ('UnitVolumeMl', 100.0),
    ('GreenUnitWeightG', 70.0),
    ('RoastedUnitWeightG', 55.0),
    ('VolumeCalcUnit', 'ml')]


def axis_tags():
    return R81.read_tags([R + 'RorAxisAuto',
                          R + 'RorAxisMin',
                          R + 'RorAxisMax'])


def set_axis(auto, lo, hi):
    # Tag writes can lag a generation under load
    # (r108 note); poll the readback, bounded, so
    # a stale read cannot pass or fail a check by
    # timing alone.
    want = [auto, float(lo), float(hi)]
    for _try in range(20):
        P.write_tags([(R + 'RorAxisAuto', auto),
                      (R + 'RorAxisMin', lo),
                      (R + 'RorAxisMax', hi)])
        time.sleep(0.4)
        if axis_tags() == want:
            return
    raise RuntimeError('axis tags did not land: %r'
                       % (axis_tags(),))


def wait_axis(want):
    # Bounded readback poll for the same lag.
    got = axis_tags()
    for _try in range(20):
        if got == want:
            break
        time.sleep(0.4)
        got = axis_tags()
    return got


def capture_originals():
    ALARM_ORIG[0] = R81.tag(B + 'AlarmDefsJson')
    ED_ORIG[0] = list(zip(
        ED_FIELDS,
        R81.read_tags([R + 'AlarmEditor/' + f
                       for f in ED_FIELDS])))


def targeted_recover():
    try:
        probe(FAKE + "rc.reset_batch()\n"
              "rc.clear_background()\nRESULT = 1\n",
              timeout=60)
    except Exception as exc:
        print('targeted recover probe:', exc)
    R83.cleanup83()
    writes = [
        (R + 'PlotterEquationsJson', '[]'),
        (R + 'PlotterLiveStateJson', '{}'),
        (R + 'PlotterDetailStateJson', '{}'),
        (R + 'PlaybackRampFan', False),
        (R + 'PlaybackRampHeat', False),
        (R + 'PlaybackRampLookaheadSec', 0),
        (R + 'AucLcdDelta', False),
        (R + 'AucDeltaText', '--'),
        (R + 'PlaybackTriggerMode', 'Time'),
        (R + 'AlarmSetsJson', '[]'),
        (R + 'PlaybackAidFan', True),
        (R + 'PlaybackAidHeat', True),
        (R + 'PlaybackAidDrop', True),
        (R + 'BackgroundCurveJson', ''),
        (R + 'BackgroundEventsJson', ''),
        (R + 'BtLabel', 'BT'),
        (R + 'BtAxisMinF', 150.0),
        (R + 'BtAxisMaxF', 520.0),
        (R + 'RorAxisAuto', False),
        (R + 'RorAxisMin', 0.0),
        (R + 'RorAxisMax', 47.0),
        (R + 'AppSettings/ThemeMode', 'System'),
        (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5),
        (B + 'SimSeeking', False),
        (B + 'AucBegin', 'TP'),
        (B + 'AucBaseTempF', 212.0),
        (B + 'AucBaseFromEvent', False)]
    writes += [(R + n, v) for n, v in ANNO_DEFAULTS]
    writes += [(C + n, v) for n, v in CALC_DEFAULTS]
    writes += [(B + 'CustomEvent%dName' % i, '')
               for i in (1, 2, 3, 4)]
    writes += [(B + 'CustomEvent%dKind' % i, '')
               for i in (1, 2, 3, 4)]
    writes += [(B + 'CustomEvent%dEnabled' % i, True)
               for i in (1, 2, 3, 4)]
    writes += [(R + 'PressSlots/Slot%02d' % i, '')
               for i in range(16)]
    if ALARM_ORIG[0] is not None:
        writes.append(
            (B + 'AlarmDefsJson', ALARM_ORIG[0]))
    if ED_ORIG[0]:
        writes += [(R + 'AlarmEditor/' + f, v)
                   for f, v in ED_ORIG[0]
                   if v is not None]
    P.write_tags(writes)
    time.sleep(0.4)


def static_checks():
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    roast = open(VIEWS + '/RoastPage/view.json').read()
    detail = open(
        VIEWS + '/BatchDetail/view.json').read()
    panel = open(
        VIEWS + '/BatchesPanel/view.json').read()
    display = open(
        VIEWS + '/SettingsDisplay/view.json').read()
    trig = ("toString({[default]Roastery/RorAxisAuto})"
            " + '|' + toString({[default]Roastery/"
            "RorAxisMin}) + '|' + toString("
            "{[default]Roastery/RorAxisMax})")
    check('HUNT-934 static: roast bindings x4, '
          'detail x4, compare panel none, triggers '
          'carry all three axis tags x4 each',
          roast.count("ror_axis_bound('min', 'roast'") == 2
          and roast.count(
              "ror_axis_bound('max', 'roast'") == 2
          and detail.count(
              "ror_axis_bound('min', 'detail'") == 2
          and detail.count(
              "ror_axis_bound('max', 'detail'") == 2
          and 'ror_axis_bound' not in panel
          and roast.count(trig) == 4
          and detail.count(trig) == 4,
          (roast.count(trig), detail.count(trig)))
    check('HUNT-934 static: new tags in setup '
          'script with shipped defaults',
          "mem('RorAxisAuto', 'Boolean', False" in setup
          and "mem('RorAxisMin', 'Float8', 0.0" in setup
          and "mem('RorAxisMax', 'Float8', 47.0" in setup)
    check('HUNT-934 static: settings editor names, '
          'backup spec and root routing, chart_ror '
          'compare only',
          all(n in display for n in (
              'RorAxisSection', 'RorAxisAutoCheck',
              'RorAxisMinIn', 'RorAxisMaxIn',
              'RorAxisResetButton', 'RorAxisReadout'))
          and all(n in core for n in (
              "'RorAxisAuto': ROR_AXIS_AUTO_TAG",
              "('RorAxisAuto', 'bool'",
              'def ror_axis_pair',
              'def _ror_axis_dmax'))
          and core.count('chart_ror(') == 1
          and batches.count('chart_ror(') == 1
          and 'COMPARE_ROR_CHART_MAX_F' in batches,
          (core.count('chart_ror('),
           batches.count('chart_ror(')))
    check('HUNT-935/947 static: editor note names '
          'k/o mapping, both producers pass axes, '
          'Settings copy scopes the live claim',
          'maps the RoR axis onto the BT axis' in detail
          and 'bt_axis=bt_axis_pair()' in core
          and "ror_axis=ror_axis_pair_for(\n"
          "                    'roast'," in core
          and 'bt_axis=core.bt_axis_pair()' in batches
          and "ror_axis=core.ror_axis_pair_for(\n"
          "                    'detail',"
          in batches
          and 'next recompute' in display
          and 'edits redraw live' not in display
          and 'summaries and the event' not in display
          and 'gaps where it leaves the axis' in display
          and 'stays at 0 to 40' in display
          and 'never moves mid-roast' in display)
    check('HUNT-935 to 951 static: fixer markers '
          'in libraries and builder mirror (947 is '
          'copy only, checked above)',
          all(('HUNT-%d' % n) in builder
              for n in range(934, 952) if n != 947)
          and all(('HUNT-%d' % n) in core
                  for n in (934, 935, 936, 941, 944,
                            946, 949, 951))
          and all(('HUNT-%d' % n) in batches
                  for n in (934, 935, 937, 938, 939,
                            940, 942, 943, 945, 948,
                            949))
          and all(('HUNT-%d' % n) in artisan
                  for n in (941, 949, 950)))
    check('HUNT-943 static: both offset onChange '
          'handlers recompute the summary',
          detail.count('segment_fit_select(self)') >= 2
          and 'segFitOffset = currentValue.value'
          in detail
          and 'segAnalysisOffset = '
              'currentValue.value' in detail,
          detail.count('segment_fit_select(self)'))
    # Button guard, r81 shape.
    files = sorted(glob.glob(VIEWS + '/*/view.json'))
    bad = []
    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in R81.walk_dicts(doc):
            if isinstance(o, dict) and 'type' in o:
                dom = (o.get('events') or {}).get('dom')
                if dom and o.get('type') \
                        != 'ia.input.button':
                    bad.append(
                        o.get('meta', {}).get('name'))
    check('BUTTON RULE: no non-button component '
          'carries a DOM event, views stay 30',
          not bad and len(files) == 30,
          (bad[:5], len(files)))
    # No em dashes in the changed files.
    changed = [
        BUILDER,
        REPO + '/roastery/scripts/'
               'setup_roastery_v4_tags.py',
        R81.CORE, R81.BATCHES, R81.ARTISAN,
        VIEWS + '/RoastPage/view.json',
        VIEWS + '/BatchDetail/view.json',
        VIEWS + '/SettingsDisplay/view.json',
        os.path.abspath(__file__)]
    dashed = [p for p in changed
              if b'\xe2\x80\x94' in open(p, 'rb').read()]
    check('no em dashes in changed files',
          not dashed, dashed)
    R81.scratch_build_check()


def axis_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    try:
        out = probe(FAKE + """
res = {}
res['settings'] = rc.ror_axis_settings()
res['roast'] = rc.ror_axis_pair('roast')
res['detail'] = rc.ror_axis_pair('detail')
res['readout'] = rc.ror_axis_readout()
# Pair validation matrix: span, text, bool,
# range both ends, non-finite, containers.
res['pair_ok'] = rc._ror_axis_pair(-10, 30)
res['pair_edge'] = [rc._ror_axis_pair(-100, -95),
                    rc._ror_axis_pair(95, 200),
                    rc._ror_axis_pair(0, 5)]
res['pair_junk'] = [
    rc._ror_axis_pair(40, 44),
    rc._ror_axis_pair('0', 47),
    rc._ror_axis_pair(0, '47'),
    rc._ror_axis_pair(True, 47),
    rc._ror_axis_pair(0, False),
    rc._ror_axis_pair(-101, 47),
    rc._ror_axis_pair(0, 201),
    rc._ror_axis_pair(96, 200),
    rc._ror_axis_pair(0, -96),
    rc._ror_axis_pair(float('nan'), 47),
    rc._ror_axis_pair(0, float('inf')),
    rc._ror_axis_pair(None, 47),
    rc._ror_axis_pair([], {}),
    rc._ror_axis_pair(47, 0)]
s = mk(); s.view.custom.rorAxisNote = ''
res['submit_max'] = rc.ror_axis_submit(s, 'max', 30)
res['submit_min'] = rc.ror_axis_submit(s, 'min', -10)
res['after_submit'] = rc.ror_axis_settings()
res['junk'] = []
for which, val in (('max', -20), ('min', 'x'),
                   ('min', True), ('max', None),
                   ('mid', 10), ('max', float('nan')),
                   ('min', []), ('max', 201)):
    ok = rc.ror_axis_submit(s, which, val)
    res['junk'].append(
        [ok, rc.ror_axis_settings(),
         s.view.custom.rorAxisNote])
res['auto_junk'] = [rc.ror_axis_auto_submit(s, 'yes'),
                    rc.ror_axis_auto_submit(s, 1),
                    rc.ror_axis_auto_submit(s, None),
                    rc.ror_axis_settings()]
RESULT = res
""")
        check('HUNT-934 defaults manual 0 to 47 on '
              'both charts, readout names manual',
              out['settings'] == [False, 0, 47]
              and out['roast'] == [0, 47]
              and out['detail'] == [0, 47]
              and 'Axis now: roast 0 to 47, detail '
                  '0 to 47' in out['readout']
              and 'manual' in out['readout'], out)
        check('HUNT-934 pair matrix: edges stand, '
              'span/text/bool/range/non-finite/'
              'container/reversed refuse whole',
              out['pair_ok'] == [-10, 30]
              and out['pair_edge'] == [[-100, -95],
                                       [95, 200],
                                       [0, 5]]
              and all(v is None
                      for v in out['pair_junk']), out)
        check('HUNT-934 submits land -10 to 30, '
              'every junk submit refuses whole with '
              'note and tags unchanged, junk auto '
              'refuses',
              out['submit_max'] is True
              and out['submit_min'] is True
              and out['after_submit'] == [False, -10, 30]
              and all(j[0] is False
                      and j[1] == [False, -10, 30]
                      and 'refused' in j[2]
                      for j in out['junk'])
              and out['auto_junk'][:3]
              == [False, False, False]
              and out['auto_junk'][3]
              == [False, -10, 30]
              and wait_axis([False, -10.0, 30.0])
              == [False, -10.0, 30.0],
              (out, axis_tags()))
        # Auto fit: detail 1042 dmax, roast no curve.
        set_axis(True, 0.0, 47.0)
        out = probe(FAKE + """
res = {}
for chart, path, cols in (
        ('roast', rc.LIVE_DS, ('ror', 'bgRor')),
        ('detail', rc.ROR_DETAIL_DS, ('ror',))):
    ds = system.tag.readBlocking([path])[0].value
    best = None
    if ds is not None:
        for col in cols:
            if col not in list(ds.columnNames):
                continue
            for i in range(ds.rowCount):
                t = ds.getValueAt(i, 't_sec')
                v = ds.getValueAt(i, col)
                if t is not None and v is not None \\
                        and float(t) >= 0:
                    if best is None or float(v) > best:
                        best = float(v)
    res[chart + '_dmax'] = best
    res[chart] = rc.ror_axis_pair(chart)
res['readout'] = rc.ror_axis_readout()
RESULT = res
""")
        print('auto fit:', out)
        check('HUNT-934 auto detail 1042 max fits '
              'int(dmax)+1 (dmax %s, max 24)'
              % out['detail_dmax'],
              out['detail_dmax'] is not None
              and 23.0 < out['detail_dmax'] < 24.0
              and out['detail'] == [0, 24]
              and 'detail 0 to 24' in out['readout']
              and 'auto max' in out['readout'], out)
        check('HUNT-934 auto roast with no live '
              'curve reads 47',
              out['roast'] == [0, 47], out)
        # Roasting pins the auto max at 47.
        P.write_tags([(B + 'State', 'Roasting')])
        time.sleep(0.4)
        try:
            pinned = probe(
                FAKE + "RESULT = "
                "rc.ror_axis_pair('roast')\n")
        finally:
            P.write_tags([(B + 'State', 'Idle')])
            time.sleep(0.4)
        check('HUNT-934 auto roast max pins 47 '
              'while Roasting, nothing moves '
              'mid-roast', pinned == [0, 47], pinned)
        # Min edit keeps auto, max edit turns it
        # off, reset restores.
        out = probe(FAKE + """
import time as _time
s = mk(); s.view.custom.rorAxisNote = ''
res = {}
def wait_settings(want):
    # Bounded poll: tag writes can lag a
    # generation under load (r108 note).
    got = rc.ror_axis_settings()
    for _try in range(20):
        if got == want:
            break
        _time.sleep(0.4)
        got = rc.ror_axis_settings()
    return got
res['min'] = rc.ror_axis_submit(s, 'min', 5)
res['after_min'] = wait_settings([True, 5.0, 47.0])
res['max'] = rc.ror_axis_submit(s, 'max', 60)
res['after_max'] = wait_settings([False, 5.0, 60.0])
res['reset'] = rc.ror_axis_reset(s)
res['after_reset'] = wait_settings([False, 0.0, 47.0])
RESULT = res
""")
        check('HUNT-934 min edit keeps auto, max '
              'edit turns auto off in the same '
              'write, reset restores manual 0 to 47',
              out['after_min'] == [True, 5, 47]
              and out['after_max'] == [False, 5, 60]
              and out['after_reset'] == [False, 0, 47]
              and wait_axis([False, 0.0, 47.0])
              == [False, 0.0, 47.0],
              (out, axis_tags()))
        # Junk stored pair reads manual defaults;
        # the own backup sanitizer omits the pair
        # whole and keeps the flag.
        set_axis(True, 90.0, 92.0)
        out = probe(FAKE + """
b = rc.backup_settings()
RESULT = {'settings': rc.ror_axis_settings(),
          'roast': rc.ror_axis_pair('roast'),
          'detail': rc.ror_axis_pair('detail'),
          'backup_auto': b.get('RorAxisAuto'),
          'backup_min': b.get('RorAxisMin'),
          'backup_max': b.get('RorAxisMax')}
""")
        check('HUNT-934 junk pair 90/92 with auto '
              'reads manual defaults both charts, '
              'sanitizer omits junk pair, keeps flag',
              out['settings'] == [False, 0, 47]
              and out['roast'] == [0, 47]
              and out['detail'] == [0, 47]
              and out['backup_auto'] is True
              and out['backup_min'] is None
              and out['backup_max'] is None, out)
        # Unclamped measured RoR draws true past 47.
        set_axis(False, 0.0, 47.0)
        out = probe(FAKE + """
rb.stage_detail(1042)
rb._write_detail_fit([], [(0, 54.0), (30, -2.0),
                          (60, 47.0)])
ds = system.tag.readBlocking(
    [rc.ROR_DETAIL_DS])[0].value
vals = {}
for i in range(ds.rowCount):
    t = ds.getValueAt(i, 't_sec')
    if t in (0, 30, 60):
        vals[str(int(t))] = ds.getValueAt(i, 'fitRor')
RESULT = vals
""")
        check('HUNT-934 unclamped fit RoR draws '
              'true 54 past the 47 axis, negative '
              'null, 47 exact',
              out.get('0') == 54
              and out.get('30') is None
              and out.get('60') == 47, out)
    finally:
        targeted_recover()
        probe(FAKE + "rb.stage_detail(1042)\n"
              "RESULT = 1\n")


def backup_checks():
    targeted_recover()
    try:
        set_axis(True, -5.0, 60.0)
        out = probe(FAKE + """
res = {}
b = rc.backup_settings()
res['carry'] = [b.get('RorAxisAuto'),
                b.get('RorAxisMin'),
                b.get('RorAxisMax')]
def trial(settings):
    try:
        return ['ok',
                dict(rc.validate_backup_settings(
                    settings))]
    except Exception as e:
        return ['err', str(e)]
res['good'] = trial({'RorAxisAuto': False,
                     'RorAxisMin': 0,
                     'RorAxisMax': 47})
res['junk_auto'] = trial({'RorAxisAuto': 'yes'})
res['junk_auto_int'] = trial({'RorAxisAuto': 1})
res['junk_min'] = trial({'RorAxisMin': 'x'})
res['junk_bool'] = trial({'RorAxisMin': True})
res['junk_span'] = trial({'RorAxisMin': 40,
                          'RorAxisMax': 42})
res['junk_range'] = trial({'RorAxisMax': 201})
res['junk_nan'] = trial(
    {'RorAxisMax': float('nan')})
# Partial pair merged against standing -5/60.
res['partial_ok'] = trial({'RorAxisMin': 50})
res['partial_span'] = trial({'RorAxisMin': 58})
res['partial_max_ok'] = trial({'RorAxisMax': 0})
res['partial_max_span'] = trial({'RorAxisMax': -4})
pairs = rc.validate_backup_settings(
    {'RorAxisAuto': False, 'RorAxisMin': 0,
     'RorAxisMax': 47})
rc.apply_backup_settings(pairs)
res['applied'] = rc.ror_axis_settings()
RESULT = res
""")
        check('HUNT-934 backup carries '
              '(True, -5, 60) whole',
              out['carry'] == [True, -5, 60]
              and out['good'][0] == 'ok', out)
        check('HUNT-934 backup junk auto/min/bool/'
              'span/range/non-finite refuse whole '
              'by name',
              all(out[k][0] == 'err'
                  and 'RorAxis' in out[k][1]
                  for k in ('junk_auto',
                            'junk_auto_int', 'junk_min',
                            'junk_bool', 'junk_span',
                            'junk_range', 'junk_nan')),
              out)
        check('HUNT-934 partial pair merged '
              'validation against standing tags: '
              'min 50 and max 0 stand, min 58 and '
              'max -4 refuse on span',
              out['partial_ok'][0] == 'ok'
              and out['partial_ok'][1].get(
                  'RorAxisMin') == 50
              and out['partial_span'][0] == 'err'
              and out['partial_max_ok'][0] == 'ok'
              and out['partial_max_span'][0] == 'err',
              out)
        check('HUNT-934 backup apply restores '
              'manual 0 to 47 on the tags',
              out['applied'] == [False, 0, 47]
              and wait_axis([False, 0.0, 47.0])
              == [False, 0.0, 47.0],
              (out, axis_tags()))
    finally:
        targeted_recover()


def fixer_pure_checks():
    out = probe(FAKE + r"""
import time as _time
res = {}
# 935 plotter k/o, default and custom axes
d, n = rc.plotter_series(
    ['R2*k+o', 'k', 'o'], [0, 60, 120],
    [200.0, 300.0, 400.0], [0.0, 23.5, 47.0])
res['ko_default'] = [d[0], d[1], d[2]]
d, n = rc.plotter_series(
    ['R2*k+o'], [0, 60, 120],
    [200.0, 300.0, 400.0], [10.0, 20.0, 30.0],
    bt_axis=(100.0, 500.0), ror_axis=(10.0, 30.0))
res['ko_custom'] = d[0]
# 936 F stack per slot, feedback within slot
d, n = rc.plotter_series(
    ['100+t', 'F1'], [0, 60, 120],
    [200.0, 300.0, 400.0], [10.0, 10.0, 10.0])
res['f_leak'] = [d[0], d[1]]
d, n = rc.plotter_series(
    ['F1+1'], [0, 60, 120],
    [200.0, 300.0, 400.0], [10.0, 10.0, 10.0])
res['f_self'] = d[0]
# 937 duplicate seconds, interp last-wins, gap
# rule, bisect equivalence against the linear rule
res['interp_dup'] = rb._interp_pairs(
    [(0, 100.0), (60, 200.0), (60, 300.0),
     (120, 400.0)], 60)
res['interp_mid'] = rb._interp_pairs(
    [(0, 100.0), (60, 200.0), (60, 300.0),
     (120, 400.0)], 90)
res['interp_gap'] = rb._interp_pairs(
    [(0, 100.0), (300, 400.0)], 150)
res['interp_exact_gap_end'] = rb._interp_pairs(
    [(0, 100.0), (300, 400.0)], 300)
pairs = [(float(t), 200.0 + t * 0.03 + (t % 11))
         for t in range(0, 7200, 7)]
def interp_old(pairs, t):
    if not pairs or t < pairs[0][0] \
            or t > pairs[-1][0]:
        return None
    for i in range(len(pairs) - 1):
        t0, v0 = pairs[i]
        t1, v1 = pairs[i + 1]
        if t0 <= t <= t1:
            if t == t0:
                return v0
            if t == t1:
                return v1
            if t1 <= t0 or t1 - t0 > 120.0:
                return None
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return pairs[-1][1]
res['interp_eq'] = all(
    rb._interp_pairs(pairs, float(t))
    == interp_old(pairs, float(t))
    for t in range(-5, 7205, 13))
bundle = {'roasteryBackup': 2,
  'batches': [{'batchNumber': 9991,
    'beanName': 'X', 'document': {'beanName': 'X'},
    'series': [{'t': 0, 'bt': 200},
               {'t': 60, 'bt': 300},
               {'t': 60, 'bt': 310, 'fan': 5},
               {'t': 120, 'bt': 400}]}],
  'beanStock': [], 'blendRecipes': [],
  'roastSchedule': []}
plan = rb._plan_backup(bundle)
res['plan_series'] = plan['batches'][0]['series']
res['plan_notes'] = plan.get('collapsedNotes')
# 938 similarity exact values and timing, 7200
fg = [(float(t), 200.0 + t * 0.03)
      for t in range(7200)]
bg = [(float(t), 200.0 + t * 0.03)
      for t in range(7200)]
t0 = _time.time()
res['sim'] = rb.bt_similarity(fg, 7199, bg, 7199, 240)
res['sim_sec'] = _time.time() - t0
bg5 = [(float(t), 205.0 + t * 0.03)
       for t in range(7200)]
res['sim_offset'] = rb.bt_similarity(
    fg, 7199, bg5, 7199, 240)
# 939 alternating segments, equivalence of row
# shape and timing, plain and gapped
alt = [(float(t), 19.9 if t % 2 else 20.1)
       for t in range(7200)]
t0 = _time.time()
res['alt_rows'] = rb._ror_segments(alt)
res['alt_sec'] = _time.time() - t0
gap = [(float(t), 19.9 if t % 2 else 20.1)
       for t in range(3600)] + \
      [(float(t + 4600), 30.0 if t % 2 else 30.2)
       for t in range(3600)]
t0 = _time.time()
res['gap_rows'] = rb._ror_segments(gap)
res['gap_sec'] = _time.time() - t0
# A hand-checkable segment shape: one steady run
# and one rising run split by a long gap.
res['seg_hand'] = rb._ror_segments(
    [(float(t), 20.0) for t in range(0, 301, 10)]
    + [(float(t), 30.0)
       for t in range(1000, 1301, 10)])
# 940/948 unavailable anchors, ghost/plan fit
doc = {'events': {'dryEnd': {'t': 300},
                  'fcStart': {'t': 510},
                  'drop': {'t': 600}}}
pts = [(t, 200 + t * 0.35) for t in range(0, 601, 10)]
rors = [(t, 20.0) for t in range(0, 601, 10)]
a = rb.segment_analysis(
    doc, pts, rors, 'x2', None, None, None,
    'custom', 'std', 'custom', None, None, 2, 0,
    900, 900)
res['sum_both_custom'] = a['summary']
ghost = [(t, 200 + t * 0.35)
         for t in range(0, 601, 10)]
g = rb.segment_analysis(
    doc, pts, rors, 'ghost', ghost, rors, 'G',
    'dry', 'std', 'custom', None, None, 2, 0,
    180, 900)
res['sum_ghost_fit_custom'] = g['summary']
g2 = rb.segment_analysis(
    doc, pts, rors, 'ghost', ghost, rors, 'G',
    'custom', 'std', 'custom', None, None, 2, 0,
    900, 900)
res['sum_ghost_both'] = g2['summary']
pl = rb.segment_analysis(
    doc, pts, rors, 'plan', None, None, None,
    'dry', 'std', 'custom',
    [(0, 200.0), (300, 305.0), (600, 410.0)],
    'standing', 2, 0, 180, 900)
res['sum_plan_fit_custom'] = pl['summary']
doc_nofc = {'events': {'dryEnd': {'t': 300},
                       'drop': {'t': 600}}}
f = rb.segment_analysis(
    doc_nofc, pts, rors, 'x2', None, None, None,
    'custom', 'std', 'fc120', None, None, 2, 0,
    900, 180)
res['sum_fc120_custom'] = f['summary']
# 945 gap note at the default label
pts5 = [(t, 200 + t * 0.35)
        for t in range(0, 601, 5)]
rors5 = [(t, 20.0) for t in range(0, 601, 5)]
hole_pts = [(t, 200 + t * 0.35)
            for t in range(0, 601, 5)
            if not 360 < t < 510]
h = rb.segment_analysis(
    doc, pts5, rors5, 'ghost', hole_pts, rors5,
    'G', 'dry', 'std', 'dry')
res['sum_gap'] = h['summary']
# 942 fcsRor orphaned FC
doc8 = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                   'fcStart': {'t': 660, 'tempF': 400},
                   'drop': {'t': 630, 'tempF': 415}}}
pts8 = [(float(t), 200.0 + t * 0.34 if t <= 630
         else 415.0 - (t - 630) * 0.5)
        for t in range(0, 721, 10)]
res['fcs_orphan'] = rb._phase_analysis(
    doc8, pts8)[2].get('fcsRor')
doc8b = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                    'fcStart': {'t': 510, 'tempF': 385},
                    'drop': {'t': 630, 'tempF': 415}}}
res['fcs_normal'] = rb._phase_analysis(
    doc8b, pts8)[2].get('fcsRor')
# 946 crossed label threshold parse
res['sugg'] = [
    rc._suggestion_threshold(
        'A crossed B crossed 295 F, stamp Dry End?'),
    rc._suggestion_threshold(
        'BT crossed 295 F, stamp Dry End?'),
    rc._suggestion_threshold(
        'Bean Temp crossed 385 F, stamp FC?'),
    rc._suggestion_threshold('nothing here'),
    rc._suggestion_threshold(
        'A crossed 5 crossed 295 F, stamp Dry End?')]
# 951 first known at Drop
res['bg_drop'] = rc.build_background_events(
    [(630, 5, 7, 415.0)], 630.0)
res['bg_change_at_drop'] = \
    rc.build_background_events(
        [(0, 5, 7, 200.0), (630, 6, 8, 415.0)],
        630.0)
res['bg_first_before_drop'] = \
    rc.build_background_events(
        [(600, 5, 7, 410.0)], 630.0)
RESULT = res
""", timeout=180)
    print('PERF sim7200=%.3fs alt7200=%.3fs '
          'gap7200=%.3fs'
          % (out['sim_sec'], out['alt_sec'],
             out['gap_sec']))
    ko = out['ko_default']
    check('HUNT-935 default axes k/o map 0..47 '
          'onto 150..520 (150/335/520), k and o '
          'exact',
          ko[0] == [150.0, 335.0, 520.0]
          and abs(ko[1][0] - 370.0 / 47.0) < 1e-9
          and ko[2] == [150.0, 150.0, 150.0], ko)
    check('HUNT-935 custom axes 100/300/500: '
          'R2*k+o at RoR max equals BT max',
          out['ko_custom'] == [100.0, 300.0, 500.0],
          out['ko_custom'])
    check('HUNT-936 F stack resets per slot '
          '(0,0,0), feedback within a slot '
          'stands (1,2,3)',
          out['f_leak'] == [[100.0, 160.0, 220.0],
                            [0.0, 0.0, 0.0]]
          and out['f_self'] == [1.0, 2.0, 3.0], out)
    check('HUNT-937 duplicate seconds collapse '
          'last-wins with note, _interp_pairs '
          'last-wins, gap rule intact, bisect '
          'equals the linear rule',
          out['interp_dup'] == 300.0
          and out['interp_mid'] == 350.0
          and out['interp_gap'] is None
          and out['interp_exact_gap_end'] == 400.0
          and out['interp_eq'] is True
          and out['plan_series'] == [
              {'t': 0, 'bt': 200.0},
              {'t': 60, 'bt': 310.0, 'fan': 5},
              {'t': 120, 'bt': 400.0}]
          and out['plan_notes']
          and 'duplicate' in out['plan_notes'][0],
          out)
    check('HUNT-938 similarity exact 0.0 identical '
          'and 5.0 offset, 7200 samples under '
          'the generous 2s bound (%.3fs)'
          % out['sim_sec'],
          out['sim'] == 0.0
          and abs(out['sim_offset'] - 5.0) < 1e-9
          and out['sim_sec'] < 2.0, out)
    check('HUNT-939 alternating segments merge to '
          'one row, gapped to two, hand shape '
          'two runs, both under 2s (%.3fs/%.3fs)'
          % (out['alt_sec'], out['gap_sec']),
          len(out['alt_rows']) == 1
          and len(out['gap_rows']) == 2
          and len(out['seg_hand']) == 2
          and out['alt_sec'] < 2.0
          and out['gap_sec'] < 2.0, out)
    s = out['sum_both_custom']
    check('HUNT-940 both unavailable anchors '
          'named distinctly, fc120 and custom '
          'both named',
          '(fit custom unavailable)' in s
          and '(start custom unavailable)' in s
          and '(fc120 unavailable)'
          in out['sum_fc120_custom']
          and '(start custom unavailable)'
          in out['sum_fc120_custom'],
          (s, out['sum_fc120_custom']))
    check('HUNT-948 ghost and plan skip the fit '
          'note, start custom still named',
          'custom unavailable'
          not in out['sum_ghost_fit_custom']
          and '(start custom unavailable)'
          in out['sum_ghost_both']
          and 'fit custom unavailable'
          not in out['sum_ghost_both']
          and 'custom unavailable'
          not in out['sum_plan_fit_custom'],
          (out['sum_ghost_fit_custom'],
           out['sum_ghost_both'],
           out['sum_plan_fit_custom']))
    check('HUNT-945 gap note reads BT paired gap '
          'at the default label',
          'BT paired gap' in out['sum_gap'],
          out['sum_gap'])
    check('HUNT-942 fcsRor dashes for orphaned FC '
          'past Drop, normal FC stands',
          out['fcs_orphan'] is None
          and out['fcs_normal'] is not None, out)
    check('HUNT-946 crossed label threshold '
          'parses the last crossed value',
          out['sugg'] == [295.0, 295.0, 385.0,
                          None, 295.0], out['sugg'])
    kinds = [e['kind'] for e in out['bg_drop']]
    kinds2 = [(e['kind'], e['t'])
              for e in out['bg_change_at_drop']]
    kinds3 = [e['kind']
              for e in out['bg_first_before_drop']]
    check('HUNT-951 first known at Drop gives '
          'only Drop, ordinary change at Drop and '
          'first known before Drop stand',
          kinds == ['Drop']
          and ('Fan', 630.0) in kinds2
          and ('Heat', 630.0) in kinds2
          and ('Drop', 630.0) in kinds2
          and kinds3 == ['Fan', 'Heat', 'Drop'],
          (out['bg_drop'], kinds2,
           out['bg_first_before_drop']))


def carry_checks():
    fixture = open(
        LAB + '/artisan-fixtures/sample-roast.alog'
    ).read()
    out = probe(FAKE + r"""
res = {}
def trial(fn):
    try:
        return ['ok', fn()]
    except Exception as e:
        return ['err', type(e).__name__ + ': ' + str(e)]
# 941 huge int carry, boundary, import, backup
res['carry_huge'] = rc.carry_refusal(
    {'junk': 10 ** 400})
res['carry_big_ok'] = rc.carry_refusal(
    {'junk': 10 ** 15})
res['carry_over'] = rc.carry_refusal(
    {'junk': 10 ** 15 + 1})
res['carry_neg'] = rc.carry_refusal(
    {'junk': -(10 ** 400)})
res['carry_bool'] = rc.carry_refusal({'junk': True})
res['rec_huge'] = trial(
    lambda: str(ra._rec_int_to_float(
        {'x': 10 ** 400})['x'])[:30])
res['rec_normal'] = ra._rec_int_to_float(
    {'x': 5, 'y': [True, 2.5, 'a']})
res['profile_huge'] = trial(
    lambda: ra.profile_to_batch(
        {'timex': [0, 60], 'temp2': [200, 300],
         'junk': 10 ** 400}, 9991))
bundle = {'roasteryBackup': 2,
  'batches': [{'batchNumber': 9991,
    'beanName': 'X',
    'document': {'beanName': 'X',
                 'junk': 10 ** 400},
    'series': []}],
  'beanStock': [], 'blendRecipes': [],
  'roastSchedule': []}
res['backup_huge'] = trial(
    lambda: rb._plan_backup(bundle))
bundle_ok = {'roasteryBackup': 2,
  'batches': [{'batchNumber': 9991,
    'beanName': 'X',
    'document': {'beanName': 'X',
                 'junk': 10 ** 15},
    'series': []}],
  'beanStock': [], 'blendRecipes': [],
  'roastSchedule': []}
res['backup_big_ok'] = trial(
    lambda: len(rb._plan_backup(
        bundle_ok)['batches']))
# 949 deep nesting, backup and .alog
deep = cur = {}
for i in range(2000):
    cur['a'] = {}
    cur = cur['a']
bundle2 = {'roasteryBackup': 2,
  'batches': [{'batchNumber': 9991,
    'beanName': 'X',
    'document': {'beanName': 'X', 'deep': deep},
    'series': []}],
  'beanStock': [], 'blendRecipes': [],
  'roastSchedule': []}
res['plan_deep'] = trial(
    lambda: rb._plan_backup(bundle2))
deep_text = "{'timex': [0], 'temp2': [200], 'x': " + \
    '[' * 2000 + ']' * 2000 + '}'
res['alog_deep'] = trial(
    lambda: ra.parse_alog(deep_text))
# 950 set non-ASCII repair
res['set_repair'] = trial(
    lambda: sorted([repr(v) for v in ra._utf8_repair(
        {'s': set(['Caf\xc3\xa9'])})['s']]))
RESULT = res
""", timeout=180)
    check('HUNT-941 10**400 refuses by name, '
          '1e15 stands, 1e15+1 and negative huge '
          'refuse, bool stands',
          out['carry_huge'] is not None
          and 'integer' in out['carry_huge']
          and out['carry_big_ok'] is None
          and out['carry_over'] is not None
          and out['carry_neg'] is not None
          and out['carry_bool'] is None, out)
    check('HUNT-941 huge int refuses by name at '
          'import and at backup, 1e15 backup '
          'plans, rec canon unchanged',
          out['profile_huge'][0] == 'err'
          and ('integer' in out['profile_huge'][1]
               or 'limit' in out['profile_huge'][1])
          and out['backup_huge'][0] == 'err'
          and ('integer' in out['backup_huge'][1]
               or 'limit' in out['backup_huge'][1])
          and out['backup_big_ok'] == ['ok', 1]
          and out['rec_huge'][0] == 'ok'
          and out['rec_normal'] == {
              'x': 5.0, 'y': [1.0, 2.5, 'a']}, out)
    check('HUNT-949 2000-deep backup and .alog '
          'refuse by name, no raw RuntimeError',
          out['plan_deep'][0] == 'err'
          and out['plan_deep'][1].startswith(
              'ValueError')
          and 'deep' in out['plan_deep'][1]
          and out['alog_deep'][0] == 'err'
          and out['alog_deep'][1].startswith(
              'ValueError')
          and 'deep' in out['alog_deep'][1], out)
    check('HUNT-950 set non-ASCII member repairs '
          'to the decoded text',
          out['set_repair'][0] == 'ok'
          and out['set_repair'][1] in (
              ["u'Caf\\xe9'"], ["'Caf\\xe9'"]),
          out['set_repair'])
    out2 = probe(FAKE + 'text=' + repr(fixture)
                 + '\nRESULT = ra._profile_hash('
                   'ra.parse_alog(text))\n',
                 timeout=120)
    check('HUNT-941 real fixture hash unchanged',
          out2 == 'be815ef2006a0e8a411195e692fc11'
                  'ec0e57da50b1fa0ed90d89a77c21539a4f',
          out2)


def fixer_stateful_checks():
    targeted_recover()
    try:
        # 945 renamed label gap note.
        P.write_tags([(R + 'BtLabel', 'Bean Temp')])
        time.sleep(0.4)
        out = probe(FAKE + r"""
doc = {'events': {'dryEnd': {'t': 300},
                  'fcStart': {'t': 510},
                  'drop': {'t': 600}}}
pts5 = [(t, 200 + t * 0.35)
        for t in range(0, 601, 5)]
rors5 = [(t, 20.0) for t in range(0, 601, 5)]
hole = [(t, 200 + t * 0.35)
        for t in range(0, 601, 5)
        if not 360 < t < 510]
h = rb.segment_analysis(
    doc, pts5, rors5, 'ghost', hole, rors5,
    'G', 'dry', 'std', 'dry')
RESULT = h['summary']
""")
        check('HUNT-945 gap note names the renamed '
              'label (Bean Temp paired gap)',
              'Bean Temp paired gap' in out, out)
        targeted_recover()
        # 944 All Off/On preserve unsaved editor
        # fields, only Enabled refreshes.
        out = probe(FAKE + r"""
import system as _s
res = {}
defs = [
    {'name': 'A', 'enabled': True, 'guard': 'None',
     'offsetSec': 0, 'source': 'BT', 'cond': '>=',
     'value': 430, 'message': 'a',
     'action': 'Banner'},
    {'name': 'B', 'enabled': True,
     'guard': 'Charge', 'offsetSec': 60,
     'source': 'Time', 'cond': '>=', 'value': 420,
     'message': 'b', 'action': 'Message'}]
_s.tag.writeBlocking(
    ['[default]Roastery/CurrentBatch/AlarmDefsJson'],
    [_s.util.jsonEncode(defs)])
s = mk()
s.view.custom.alarmsDs = None
s.view.custom.alarmCount = 0
s.view.custom.alarmNote = ''
s.view.custom.alarmGuardLabel = ''
rc.alarm_editor_load(s, 0)
_s.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/Name',
     '[default]Roastery/AlarmEditor/Message',
     '[default]Roastery/AlarmEditor/Value',
     '[default]Roastery/AlarmEditor/OffsetSec'],
    ['Unsaved edit', 'unsaved msg', 499.0, 77])
rc.alarm_all_enabled(s, False)
vals = _s.tag.readBlocking(
    ['[default]Roastery/AlarmEditor/' + f
     for f in ('Idx', 'Name', 'Message', 'Enabled',
               'Guard', 'OffsetSec', 'Source',
               'Cond', 'Value', 'Action')])
res['editor'] = [v.value for v in vals]
res['defs_enabled'] = [
    d.get('enabled') for d in rc.alarm_definitions()]
res['note'] = s.view.custom.alarmNote
rc.alarm_all_enabled(s, True)
vals = _s.tag.readBlocking(
    ['[default]Roastery/AlarmEditor/Name',
     '[default]Roastery/AlarmEditor/Message',
     '[default]Roastery/AlarmEditor/Enabled',
     '[default]Roastery/AlarmEditor/Value'])
res['editor_on'] = [v.value for v in vals]
res['defs_on'] = [
    d.get('enabled') for d in rc.alarm_definitions()]
RESULT = res
""")
        check('HUNT-944 All Off and All On preserve '
              'unsaved editor fields, only Enabled '
              'refreshes',
              out['editor'][1] == 'Unsaved edit'
              and out['editor'][2] == 'unsaved msg'
              and out['editor'][3] is False
              and out['editor'][5] == 77
              and out['editor'][8] == 499.0
              and out['defs_enabled'] == [False, False]
              and out['editor_on'] == [
                  'Unsaved edit', 'unsaved msg',
                  True, 499.0]
              and out['defs_on'] == [True, True], out)
        targeted_recover()
        # 935 detail producer with set axes.
        P.write_tags([
            (R + 'PlotterEquationsJson',
             json.dumps(['R2*k+o'] + [''] * 8)),
            (R + 'BtAxisMinF', 100.0),
            (R + 'BtAxisMaxF', 500.0),
            (R + 'RorAxisAuto', False),
            (R + 'RorAxisMin', 10.0),
            (R + 'RorAxisMax', 30.0)])
        time.sleep(0.4)
        out = probe(FAKE + r"""
rb.stage_detail(1042)
ds = system.tag.readBlocking(
    [rc.ROR_DETAIL_DS])[0].value
rows = []
for i in range(ds.rowCount):
    ror = ds.getValueAt(i, 'ror')
    plot = ds.getValueAt(i, 'plot1')
    if ror is not None and plot is not None:
        rows.append([ds.getValueAt(i, 't_sec'),
                     ror, plot])
RESULT = rows[:5]
""")
        check('HUNT-935 detail producer k/o from '
              'the set axes (plot = 20*ror-100)',
              bool(out) and all(
                  abs(p - (20.0 * r - 100.0)) < 1e-6
                  for _t, r, p in out), out)
        targeted_recover()
        # 943 handler path (UI path below too).
        out = probe(FAKE + r"""
rb.stage_detail(1042)
s = mk()
c = s.view.custom
c.segMode = 'x2'; c.segStart = 'custom'
c.segFitStart = 'custom'; c.segMerge = 'std'
c.segRorDeg = 2; c.segSplinePts = 0
c.segAnalysisOffset = 240
c.segFitOffset = 900
rb.segment_fit_select(s)
res = {'summary': c.segSummary,
       'fit_off': c.segFitOffset,
       'ana_off': c.segAnalysisOffset}
c.segFitOffset = 99999
rb.segment_fit_select(s)
res['healed'] = c.segFitOffset
res['summary2'] = c.segSummary
RESULT = res
""")
        check('HUNT-943 handler offset edit '
              'recomputes summary, junk heals with '
              'write-back',
              'custom+900s' in out['summary']
              and out['healed'] == 180
              and 'custom+180s' in out['summary2'],
              out)
    finally:
        targeted_recover()
        probe(FAKE + "rb.stage_detail(1042)\n"
              "rc.build_live_curve()\nRESULT = 1\n")


def scroll_to(pg, text):
    pg.evaluate("""(t) => { for (const e of
      document.querySelectorAll('*')) {
      if ((e.innerText || '').trim() === t
          && e.children.length === 0) {
        e.scrollIntoView({block: 'start'});
        break; } } }""", text)
    pg.wait_for_timeout(1200)


def geo_checks(tag, loc, width):
    offs = loc.get('offs', [])
    check('UI %s button labels centered within '
          '1px (%d buttons), scroll width equals '
          'viewport %d' % (tag, len(offs), width),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs)
          and loc.get('sw') == width,
          (sorted(offs, key=lambda o: -o['off'])[:3],
           loc.get('sw')))
    print('GEOMETRY %s max_off=%s sw=%s buttons=%d'
          % (tag,
             round(max([o['off'] for o in offs]
                       or [0]), 2),
             loc.get('sw'), len(offs)))
    return offs


def section_inputs(loc):
    # RoR axis min/max inputs: the 0 and 47 pair in
    # the same row band nearest the Reset button.
    resets = [b for b in loc.get('btns', [])
               if b['t'] == 'Reset RoR axis']
    if not resets:
        return [], None
    reset = resets[0]
    cands = [i for i in loc.get('inputs', [])
             if i['v'] in ('0', '47')
             and 0 <= reset['y'] - i['y'] < 500]
    pair = []
    for v in ('0', '47'):
        near = [i for i in cands if i['v'] == v]
        if near:
            pair.append(min(
                near, key=lambda i: reset['y'] - i['y']))
    return pair, reset


def ui_settings(pw, width, theme, edit, shot):
    tag = 'settings %d %s' % (width, theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme)])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    edited = None
    reset = None
    edited_text = ''
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'RATE OF RISE AXIS')
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
        if edit:
            heads = [h for h in loc.get('heads', [])
                     if h['t'] == 'RATE OF RISE AXIS']
            head_y = heads[0]['y'] if heads else 0
            rects = pg.evaluate(
                """() => Array.from(
                  document.querySelectorAll(
                    "input[value='47']")).map(e => {
                    const r = e.getBoundingClientRect();
                    return {y: r.y, h: r.height}; })""")
            below = [(i, r['y']) for i, r
                     in enumerate(rects)
                     if r['y'] > head_y]
            if below:
                nth = min(below,
                          key=lambda p: p[1])[0]
                inp = pg.locator(
                    "input[value='47']").nth(nth)
                inp.scroll_into_view_if_needed()
                inp.click()
                pg.keyboard.press('Control+a')
                pg.keyboard.type('30')
                pg.keyboard.press('Tab')
                pg.wait_for_timeout(2500)
                edited = axis_tags()
                edited_text = pg.evaluate(
                    GEO_JS)['text']
            btn = pg.get_by_role(
                'button', name='Reset RoR axis',
                exact=True)
            if btn.count():
                btn.first.scroll_into_view_if_needed()
                btn.first.click()
                pg.wait_for_timeout(2500)
                reset = axis_tags()
                loc = pg.evaluate(GEO_JS)
    finally:
        browser.close()
        targeted_recover()
    text = loc.get('text', '')
    check('HUNT-934/947 UI %s RoR axis copy, '
          'readout manual 0 to 47, honest live '
          'claim' % tag,
          'RATE OF RISE AXIS' in text
          and 'gaps where it leaves the axis' in text
          and 'stays at 0 to 40' in text
          and 'never moves mid-roast' in text
          and 'Axis now: roast 0 to 47, detail '
              '0 to 47' in text
          and 'next recompute' in text
          and 'edits redraw live' not in text,
          [ln for ln in text.splitlines()
           if 'Axis now' in ln])
    pair, reset_btn = section_inputs(loc)
    heads = [h for h in loc.get('heads', [])
             if h['t'] == 'RATE OF RISE AXIS']
    gaps = {}
    overlaps = []
    aligned = False
    if len(pair) == 2 and reset_btn:
        # Stacked layout: Auto max and Axis min
        # share a row, Axis max is the full width
        # row below, readout, then Reset.
        lo = [i for i in pair if i['v'] == '0'][0]
        hi = [i for i in pair if i['v'] == '47'][0]
        gaps['min_to_max_row'] = hi['y'] \
            - (lo['y'] + lo['h'])
        gaps['max_to_reset'] = reset_btn['y'] \
            - (hi['y'] + hi['h'])
        gaps['min_col_offset'] = lo['x'] - hi['x']
        aligned = (
            abs((lo['x'] + lo['w'])
                - (hi['x'] + hi['w'])) <= 1
            and (not heads
                 or abs(hi['x'] - heads[0]['x']) <= 1)
            and hi['y'] > lo['y'])
        boxes = pair + [reset_btn]
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a['x'] < b['x'] + b['w'] - 1 \
                        and b['x'] < a['x'] + a['w'] - 1 \
                        and a['y'] < b['y'] + b['h'] - 1 \
                        and b['y'] < a['y'] + a['h'] - 1:
                    overlaps.append((a, b))
    check('UI %s RoR axis section spacing '
          'measured live, edges aligned, no '
          'overlap' % tag,
          len(pair) == 2 and not overlaps and aligned
          and 24 <= gaps.get('min_to_max_row', 0) <= 48
          and gaps.get('max_to_reset', 0) >= 24
          and gaps.get('min_col_offset', 0) >= 100,
          (pair, gaps, overlaps, aligned))
    print('GEOMETRY %s section gaps=%s input_w=%s'
          % (tag,
             dict((k, round(v, 1))
                  for k, v in gaps.items()),
             [round(i['w'], 1) for i in pair]))
    geo_checks(tag, loc, width)
    if edit:
        check('HUNT-934 UI %s max field edit lands '
              '30 manual with readout, Reset '
              'restores 0 to 47' % tag,
              edited == [False, 0.0, 30.0]
              and 'Axis now: roast 0 to 30'
              in edited_text
              and reset == [False, 0.0, 47.0],
              (edited, reset,
               [ln for ln in edited_text.splitlines()
                if 'Axis now' in ln]))


def ui_roast(pw):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', 'Dark')])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    shots = {}
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        shots['mount'] = hashlib.md5(
            pg.screenshot(
                path=SHOTS + '/r109-roast-360-dark.png')
        ).hexdigest()
        set_axis(False, 0.0, 20.0)
        pg.wait_for_timeout(3000)
        shots['manual20'] = hashlib.md5(
            pg.screenshot()).hexdigest()
        set_axis(True, 0.0, 47.0)
        pg.wait_for_timeout(3000)
        shots['auto'] = hashlib.md5(
            pg.screenshot()).hexdigest()
        loc = pg.evaluate(GEO_JS)
    finally:
        browser.close()
        targeted_recover()
    print('roast shots', shots)
    # Auto at Idle with no live curve restores
    # the shipped 0 to 47 axis, pixel identical
    # to mount; manual 20 must differ.
    check('HUNT-934 UI roast 360 dark open '
          'session manual 20 redraws, auto '
          'restores the shipped axis exactly',
          shots.get('manual20') != shots.get('mount')
          and shots.get('auto') == shots.get('mount'),
          shots)
    geo_checks('roast 360 dark', loc, 360)


def ui_detail(pw, width, theme, edit, shot):
    tag = 'detail %d %s' % (width, theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme)])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    results = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        results['n180'] = pg.locator(
            "input[value='180']").count()
        if edit:
            # 943: both Custom on, fit offset edit
            # recomputes live, junk start heals.
            for nth in (0, 1):
                btn = pg.get_by_role(
                    'button', name='Custom',
                    exact=True).nth(nth)
                btn.scroll_into_view_if_needed()
                btn.click()
                pg.wait_for_timeout(3000)
            loc = pg.evaluate(GEO_JS)
            results['sum_before'] = [
                ln for ln in loc['text'].splitlines()
                if 'custom+' in ln]
            inp = pg.locator(
                "input[value='180']").first
            inp.scroll_into_view_if_needed()
            inp.click()
            pg.keyboard.press('Control+a')
            pg.keyboard.type('240')
            pg.keyboard.press('Tab')
            pg.wait_for_timeout(4000)
            loc = pg.evaluate(GEO_JS)
            results['fit240'] = 'custom+240s' \
                in loc['text']
            inp = pg.locator(
                "input[value='180']").first
            inp.scroll_into_view_if_needed()
            inp.click()
            pg.keyboard.press('Control+a')
            pg.keyboard.type('9999')
            pg.keyboard.press('Tab')
            pg.wait_for_timeout(4000)
            loc = pg.evaluate(GEO_JS)
            results['vals1'] = sorted(
                i['v'] for i in loc['inputs']
                if i['v'] in ('180', '240', '9999'))
            results['healed_text'] = 'custom+180s' \
                in loc['text']
            pg.wait_for_timeout(4000)
            loc = pg.evaluate(GEO_JS)
            results['vals2'] = sorted(
                i['v'] for i in loc['inputs']
                if i['v'] in ('180', '240', '9999'))
        seg = pg.locator(
            "input[value='180'], input[value='240']")
        if seg.count():
            seg.first.scroll_into_view_if_needed()
            pg.wait_for_timeout(1000)
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
        if edit:
            scroll_to(pg, 'Math Plotter')
            loc2 = pg.evaluate(GEO_JS)
            results['ko_note'] = \
                'maps the RoR axis onto the BT axis' \
                in loc2['text']
    finally:
        browser.close()
        targeted_recover()
    customs = [b for b in loc.get('btns', [])
               if b['t'] == 'Custom']
    check('UI %s segment summary: two Custom '
          'buttons, two 180 offset inputs' % tag,
          len(customs) == 2
          and results.get('n180', 0) >= 2,
          (len(customs), results.get('n180')))
    if edit:
        check('HUNT-943 UI %s fit offset edit '
              'recomputes summary live '
              '(custom+240s), junk 9999 heals to '
              '180 on edit alone and stays stable'
              % tag,
              results.get('fit240') is True
              and results.get('vals1')
              == ['180', '240']
              and results.get('vals2')
              == results.get('vals1')
              and results.get('healed_text') is True,
              results)
        check('HUNT-935 UI %s plotter note names '
              'the k/o mapping' % tag,
              results.get('ko_note') is True, results)
    seg_in = sorted(
        [i for i in loc.get('inputs', [])
         if i['v'] in ('180', '240')],
        key=lambda i: i['y'])
    overlaps = []
    for b in customs:
        for i in seg_in:
            if abs(i['y'] - b['y']) < 20 and \
                    i['x'] < b['x'] + b['w'] - 1:
                overlaps.append((b, i))
    gaps = []
    if len(customs) == 2:
        gaps.append(customs[1]['y'] - customs[0]['y'])
    check('UI %s segment row spacing measured '
          'live, no input overlap' % tag,
          not overlaps and len(gaps) == 1
          and 36 <= gaps[0] <= 64,
          (overlaps, gaps))
    print('GEOMETRY %s segment row_gap=%s'
          % (tag, [round(g, 1) for g in gaps]))
    geo_checks(tag, loc, width)


def restore_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")
    time.sleep(0.5)
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [B + 'State', B + 'BatchNumber',
             B + 'SimSeeking', R + 'BtLabel',
             R + 'BtAxisMinF', R + 'BtAxisMaxF',
             R + 'RorAxisAuto', R + 'RorAxisMin',
             R + 'RorAxisMax',
             R + 'SelectedBatchNumber',
             R + 'PlaybackTriggerMode',
             R + 'PlaybackRampFan',
             R + 'PlaybackRampHeat',
             R + 'AucLcdDelta',
             B + 'AlarmDefsJson']
    vals = dict(zip(paths, R81.read_tags(paths)))
    anno = dict(zip(
        [n for n, _v in ANNO_DEFAULTS],
        R81.read_tags([R + n for n, _v
                       in ANNO_DEFAULTS])))
    calc = dict(zip(
        [n for n, _v in CALC_DEFAULTS],
        R81.read_tags([C + n for n, _v
                       in CALC_DEFAULTS])))
    ed = dict(zip(
        ED_FIELDS,
        R81.read_tags([R + 'AlarmEditor/' + f
                       for f in ED_FIELDS])))
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)]
        + [B + 'CustomEvent%dKind' % i
           for i in (1, 2, 3, 4)]
        + [B + 'CustomEvent%dEnabled' % i
           for i in (1, 2, 3, 4)])
    check('restore: batches 1042-1048, 101 series, '
          '0 events, Idle 1042, SimSeeking False, '
          'BtLabel BT, BT axis 150/520, RorAxis '
          'manual 0/47, anno and calc defaults, '
          'ramp off, AucLcdDelta off, mode Time, '
          'alarm table and editor verbatim, '
          'custom slots unnamed',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
          == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[B + 'SimSeeking'] is False
          and vals[R + 'BtLabel'] == 'BT'
          and vals[R + 'BtAxisMinF'] == 150.0
          and vals[R + 'BtAxisMaxF'] == 520.0
          and vals[R + 'RorAxisAuto'] is False
          and vals[R + 'RorAxisMin'] == 0.0
          and vals[R + 'RorAxisMax'] == 47.0
          and vals[R + 'SelectedBatchNumber'] == 1042
          and vals[R + 'PlaybackTriggerMode'] == 'Time'
          and vals[R + 'PlaybackRampFan'] is False
          and vals[R + 'PlaybackRampHeat'] is False
          and vals[R + 'AucLcdDelta'] is False
          and vals[B + 'AlarmDefsJson']
          == ALARM_ORIG[0]
          and all(anno[n] == v
                  for n, v in ANNO_DEFAULTS)
          and all(calc[n] == v
                  for n, v in CALC_DEFAULTS)
          and all(ed[f] == v for f, v in ED_ORIG[0]
                  if v is not None)
          and customs == [''] * 8 + [True] * 4,
          (counts, nums, vals, anno, calc, ed,
           customs))


def main():
    static_checks()
    R81.probe_setup()
    try:
        capture_originals()
        axis_checks()
        backup_checks()
        fixer_pure_checks()
        carry_checks()
        fixer_stateful_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark', True,
                        'r109-settings-360-dark.png')
            ui_roast(pw)
            ui_detail(pw, 360, 'Dark', True,
                      'r109-detail-360-dark.png')
            ui_settings(pw, 320, 'Light', False,
                        'r109-settings-320-light.png')
            ui_detail(pw, 320, 'Light', False,
                      'r109-detail-320-light.png')
        restore_checks()
    finally:
        R81.probe_teardown()
    print('R109 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
