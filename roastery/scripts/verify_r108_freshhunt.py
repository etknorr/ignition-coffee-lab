#!/usr/bin/env python3
"""Round 108 verification. HUNT-921 editable custom
analysis and fit offset seconds on BatchDetail
SegmentCard (session props, 180 default, strict
door, summary names actual offsets). HUNT-922:
summary statistics selection does not map cleanly
(Artisan types 1 to 36 are a metadata summary box,
Roastery dStatsLine is phase shares and the detail
tiles already carry the computable items), so the
small clean queue item built instead is Artisan
alarm All On and All Off on SettingsAlarms.
Fixer HUNT-923 to 933: calculator unit text
triggers, axis bound pair triggers, honest axis
gap copy with phase bands following the axis max,
BtLabel reach, non-text label refusal, saved phase
orphan temps, Artisan carry sanitize and caps,
backup finite and carry refusal, quadratic math
bisect and tail slice, playback first known level.
Targeted lab restore, r107 shape.
"""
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
SHOTS = LAB + '/r108-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE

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
  return {btns: btns, offs: offs, inputs: inputs,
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


def static_checks():
    batches = src(R81.BATCHES)
    core = src(R81.CORE)
    builder = src(BUILDER)
    detail = json.load(open(
        VIEWS + '/BatchDetail/view.json'))
    alarms = open(
        VIEWS + '/SettingsAlarms/view.json').read()
    check('HUNT-921 static: door, props, fields, '
          'builder mirror',
          all(n in batches for n in (
              'HUNT-921', '_segment_offset',
              'segAnalysisOffset', 'segFitOffset',
              'custom+%ds'))
          and all(n in builder for n in (
              'HUNT-921', 'SegFitOffsetIn',
              'SegStartOffsetIn'))
          and detail['custom'].get(
              'segAnalysisOffset') == 180
          and detail['custom'].get(
              'segFitOffset') == 180)
    check('HUNT-922 static: alarm all on/off fn, '
          'buttons, builder mirror',
          'def alarm_all_enabled' in core
          and 'HUNT-922' in core
          and 'AlAllOnButton' in alarms
          and 'AlAllOffButton' in alarms
          and 'alarm_all_enabled' in builder)
    artisan = src(R81.ARTISAN)
    roast = open(VIEWS + '/RoastPage/view.json').read()
    detail_txt = open(
        VIEWS + '/BatchDetail/view.json').read()
    panel = open(
        VIEWS + '/BatchesPanel/view.json').read()
    display = open(
        VIEWS + '/SettingsDisplay/view.json').read()
    trig = ("toString({[default]Roastery/BtAxisMinF})"
            " + '|' + toString({[default]Roastery/"
            "BtAxisMaxF})")
    check('HUNT-923 static: calculator triggers '
          'carry unit text, no length triggers',
          "WeightConvValue}) + '|' + {[default]"
          in detail_txt
          and "VolumeConvValue}) + '|' + {[default]"
          in detail_txt
          and "RoastedUnitWeightG}) + '|' + {[default]"
          in detail_txt
          and 'len({[default]Roastery/Calculator'
          not in detail_txt
          and 'HUNT-923' in builder)
    check('HUNT-924 static: both bound triggers on '
          'roast and detail, both instances',
          roast.count(trig) == 4
          and detail_txt.count(trig) == 4
          and 'HUNT-924' in builder)
    check('HUNT-925 static: gap named, compare '
          'fixed 120 to 490, no wider claim, bands '
          'follow axis max',
          'gaps where it leaves the axis' in display
          and 'stays at 120 to 490 whatever range'
          in display
          and 'phase bands fill to the axis max'
          in display
          and 'wider 120 to 490' not in builder
          and 'BAND_TOP_F' not in core
          and 'bt_axis_pair()[1]' in core)
    check('HUNT-926 static: SimCap and '
          'CompareOffsetCap bound from BtLabel, '
          'generated surfaces read bt_label',
          'similarity vs ghost' in detail_txt
          and detail_txt.count('BtLabel') >= 6
          and "' offset'" in panel
          and 'RMSE ' in batches
          and "core.bt_label()" in batches
          and 'crossed %g F' in core)
    check('HUNT-927 to 933 static: fixer markers '
          'in libraries and builder mirror',
          all(('HUNT-%d' % n) in core
              for n in (925, 926, 927, 930, 932,
                        933))
          and all(('HUNT-%d' % n) in batches
                  for n in (926, 928, 931, 932))
          and all(('HUNT-%d' % n) in artisan
                  for n in (929, 930))
          and all(('HUNT-%d' % n) in builder
                  for n in range(923, 934)))
    R81.scratch_build_check()


def feature_checks():
    out = probe(FAKE + """
res = {}
res['off'] = [rb._segment_offset(x) for x in (
    240, '300', True, [], {}, float('nan'),
    float('inf'), -1, 3601, 3600, 0, 180.5,
    'junk', None)]
doc = {'events': {'dryEnd': {'t': 300},
                  'fcStart': {'t': 510},
                  'drop': {'t': 600}}}
pts = [(t, 200 + t * 0.35)
       for t in range(0, 601, 10)]
rors = [(t, 20.0) for t in range(0, 601, 10)]
res['iv_custom'] = rb._segment_interval(
    doc, pts, 'custom', 240)
res['iv_past'] = rb._segment_interval(
    doc, pts, 'custom', 600)
res['iv_junk'] = rb._segment_interval(
    doc, pts, 'custom', 'junk')
res['iv_default'] = rb._segment_interval(
    doc, pts, 'custom')
a = rb.segment_analysis(
    doc, pts, rors, 'x2', None, None, None,
    'custom', 'std', 'custom', None, None, 2, 0,
    240, 120)
res['sum'] = a['summary']
res['offs'] = [a['analysisOffset'], a['fitOffset']]
res['iv'] = a['interval']
b = rb.segment_analysis(
    doc, pts, rors, 'x2', None, None, None,
    'custom', 'std', 'dry', None, None, 2, 0,
    900, True)
res['sum2'] = b['summary']
res['offs2'] = [b['analysisOffset'],
                b['fitOffset']]
c = rb.segment_analysis(
    doc, pts, rors, 'x2', None, None, None,
    'custom', 'std', 'custom', None, None, 2, 0,
    [], 'x')
res['offs3'] = [c['analysisOffset'],
                c['fitOffset']]
RESULT = res
""")
    check('HUNT-921 offset door: whole 0..3600 '
          'reads, junk/bool/container/non-finite/'
          'fraction/out-of-range reads 180',
          out['off'] == [240, 300, 180, 180, 180,
                         180, 180, 180, 180, 3600,
                         0, 180, 180, 180], out)
    check('HUNT-921 interval: custom 240 anchors, '
          'offset at Drop falls through to dry, '
          'junk and default read 180',
          out['iv_custom'] == [240.0, 600.0]
          and out['iv_past'] == [300.0, 600.0]
          and out['iv_junk'] == [180.0, 600.0]
          and out['iv_default'] == [180.0, 600.0],
          out)
    check('HUNT-921 summary names actual offsets, '
          'healed values ride result',
          'fit start custom+120s, start '
          'custom+240s' in out['sum']
          and out['offs'] == [240, 120]
          and out['iv'] == [240.0, 600.0]
          and 'custom unavailable' in out['sum2']
          and out['offs2'] == [900, 180]
          and out['offs3'] == [180, 180], out)


def alarm_checks():
    ALARM_ORIG[0] = R81.tag(B + 'AlarmDefsJson')
    ED_ORIG[0] = list(zip(
        ED_FIELDS,
        R81.read_tags([R + 'AlarmEditor/' + f
                       for f in ED_FIELDS])))
    try:
        out = probe(FAKE + """
import system as _s
res = {}
defs = [
    {'name': 'A', 'enabled': True, 'guard': 'None',
     'offsetSec': 0, 'source': 'BT', 'cond': '>=',
     'value': 430, 'message': 'a',
     'action': 'Banner'},
    {'name': 'B', 'enabled': False,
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
rc.alarm_all_enabled(s, False)
res['note_off'] = s.view.custom.alarmNote
res['after_off'] = [d.get('enabled')
                    for d in rc.alarm_definitions()]
rc.alarm_all_enabled(s, False)
res['note_off2'] = s.view.custom.alarmNote
rc.alarm_all_enabled(s, True)
res['note_on'] = s.view.custom.alarmNote
res['after_on'] = rc.alarm_definitions()
rc.alarm_all_enabled(s, 'yes')
res['note_junk'] = s.view.custom.alarmNote
res['after_junk'] = [d.get('enabled')
                     for d in rc.alarm_definitions()]
_s.tag.writeBlocking(
    ['[default]Roastery/CurrentBatch/AlarmDefsJson'], ['[]'])
rc.alarm_all_enabled(s, True)
res['note_empty'] = s.view.custom.alarmNote
RESULT = res
""")
    finally:
        targeted_recover()
    check('HUNT-922 all off/on flips every flag, '
          'fields verbatim, already-state and empty '
          'refuse, junk reads off',
          out['after_off'] == [False, False]
          and 'All alarms off: 1 of 2 changed'
          in out['note_off']
          and 'already off' in out['note_off2']
          and out['after_on'][0]['enabled'] is True
          and out['after_on'][1]['enabled'] is True
          and out['after_on'][1]['offsetSec'] == 60
          and out['after_on'][1]['guard'] == 'Charge'
          and out['after_junk'] == [False, False]
          and 'No alarms defined'
          in out['note_empty'], out)


def scroll_to(pg, text):
    pg.evaluate("""(t) => { for (const e of
      document.querySelectorAll('*')) {
      if ((e.innerText || '').trim() === t
          && e.children.length === 0) {
        e.scrollIntoView({block: 'start'});
        break; } } }""", text)
    pg.wait_for_timeout(1200)


def click_btn(pg, loc, text, nth=0):
    btns = [b for b in loc['btns'] if b['t'] == text]
    if len(btns) <= nth:
        return False
    b = btns[nth]
    pg.mouse.click(b['x'] + b['w'] / 2,
                   b['y'] + b['h'] / 2)
    pg.wait_for_timeout(2000)
    return True


def fixer_checks():
    # HUNT-924 pair validation, 925 bands, 926
    # label reach, 927 junk, 928 orphan temps,
    # 933 first known. Tags restored after.
    try:
        out = probe(FAKE + """
import system as _s
import time as _time
res = {}
def w(pairs):
    _s.tag.writeBlocking(
        [p for p, v in pairs], [v for p, v in pairs])
# 924: junk pair reads defaults, repair reads pair
w([('[default]Roastery/BtAxisMinF', 400.0),
   ('[default]Roastery/BtAxisMaxF', 400.0)])
res['junk_pair'] = [rc.bt_axis_bound('min', None),
                    rc.bt_axis_bound('max', None)]
w([('[default]Roastery/BtAxisMaxF', 600.0)])
res['repaired'] = [rc.bt_axis_bound('min', None),
                   rc.bt_axis_bound('max', None)]
# 925: bands fill to axis max and rebuild on edit
rows = [[t, _s.date.now(), 200.0 + t * 0.3, 20.0,
         5, 5] for t in range(0, 601, 30)]
w([('[default]Roastery/BtAxisMinF', 200.0),
   ('[default]Roastery/BtAxisMaxF', 400.0),
   ('[default]Roastery/CurrentBatch/State',
    'Roasting'),
   ('[default]Roastery/CurveSamples',
    _s.dataset.toDataSet(rc.CURVE_COLS, rows))])
rc.build_live_curve()
def band_top():
    ds = _s.tag.readBlocking(
        ['[default]Roastery/LiveCurveDS'])[0].value
    vals = []
    for r in range(ds.rowCount):
        for col in ('bandDry', 'bandMai', 'bandDev'):
            v = ds.getValueAt(r, col)
            if v is not None:
                vals.append(float(v))
    return max(vals) if vals else None
res['band_400'] = band_top()
s = mk()
s.view.custom.btAxisNote = ''
res['axis_submit'] = rc.bt_axis_submit(s, 'max', 450)
# Tag writes can lag a generation under load;
# poll the rebuild until the band reads the new
# max, bounded, so a stale read cannot pass or
# fail the check by timing alone.
res['band_450'] = band_top()
for _try in range(20):
    if res['band_450'] == 450.0:
        break
    _time.sleep(0.5)
    rc.build_live_curve()
    res['band_450'] = band_top()
# 927: non-text junk refuses, empty text resets
w([('[default]Roastery/BtLabel', 'Probe')])
res['junk'] = []
for junk in (True, 123, None, [], {}):
    ok = rc.bt_label_submit(s, junk)
    res['junk'].append(
        [ok, rc.bt_label(),
         s.view.custom.btAxisNote])
res['reset_empty'] = [rc.bt_label_submit(s, ''),
                      rc.bt_label()]
w([('[default]Roastery/BtLabel', 'Probe')])
res['reset_space'] = [rc.bt_label_submit(s, '  '),
                      rc.bt_label()]
# 926: generated surfaces read the standing label
w([('[default]Roastery/BtLabel', 'BeanX')])
for _try in range(20):
    if rc.bt_label() == 'BeanX':
        break
    _time.sleep(0.5)
rows2, caption, _ref, info = rb.compare_dataset(
    [('A', 1042), ('B', 1043)], offsets={'A': 5})
res['caption'] = caption
slot_data = info.get('slotData') or []
mrows = rb.compare_metrics_rows(
    slot_data, {'A-B': {'bt': 3.25, 'ror': 1.5,
                        'n': 40}}, {}, {}, None,
    {'A': 5})
res['metric_labels'] = [r[0] for r in mrows]
doc = {'events': {'dryEnd': {'t': 300},
                  'fcStart': {'t': 510},
                  'drop': {'t': 600}}}
pts = [(t, 200 + t * 0.35)
       for t in range(0, 601, 10)]
rors = [(t, 20.0) for t in range(0, 601, 10)]
seg = rb.segment_analysis(
    doc, pts, rors, 'x2', None, None, None,
    'custom', 'std', 'custom', None, None, 2, 0,
    240, 120)
res['seg_summary'] = seg['summary']
res['suggest_parse'] = [
    rc._suggestion_threshold(
        'Bean Temp crossed 295 F, stamp Dry End?'),
    rc._suggestion_threshold(
        'BT crossed 385 F, stamp FC Start?')]
# 928: clamped bounds null orphaned event temps
def phase(events):
    d = {'events': events,
         'metadata': {'GreensTempF': 70}}
    p = [(0, 200.0), (300, 300.0), (510, 370.0),
         (540, 380.0), (600, 410.0)]
    rows3, _tp, extra = rb._phase_analysis(d, p)
    stored = rb.phase_analysis(d, p)
    return {
        'rows': dict((r[0], r) for r in rows3),
        'phases': extra['phases'],
        'segments': extra['phaseRorSegments'],
        'stored': stored['phases']}
res['ph_dry_after_fc'] = phase({
    'dryEnd': {'t': 540, 'tempF': 380},
    'fcStart': {'t': 510, 'tempF': 370},
    'drop': {'t': 600, 'tempF': 410}})
res['ph_fc_after_drop'] = phase({
    'dryEnd': {'t': 300, 'tempF': 300},
    'fcStart': {'t': 650, 'tempF': 430},
    'drop': {'t': 600, 'tempF': 410}})
res['ph_dry_after_drop'] = phase({
    'dryEnd': {'t': 650, 'tempF': 430},
    'drop': {'t': 600, 'tempF': 410}})
res['ph_normal'] = phase({
    'dryEnd': {'t': 300, 'tempF': 300},
    'fcStart': {'t': 510, 'tempF': 370},
    'drop': {'t': 600, 'tempF': 410}})
# 933: first known level after charge window
def bg(rows4, drop_t=600):
    return rc.build_background_events(rows4, drop_t)
res['bg_mid'] = bg([
    (0, None, 8, 200.0), (300, 7, 8, 320.0),
    (400, 9, 6, 360.0)])
res['bg_charge'] = bg([
    (0, 7, 8, 200.0), (60, 7, 8, 210.0)])
res['bg_61'] = bg([
    (0, None, 8, 200.0), (61, 7, 8, 210.0)])
res['bg_after_drop'] = bg([
    (0, None, 8, 200.0), (700, 7, 8, 300.0)])
res['bg_collapse'] = bg([
    (0, None, 8, 200.0), (300, 7, 8, 320.0),
    (300, 5, 8, 320.0)])
ev = res['bg_mid'][0]
res['bg_read'] = list(rc._playback_event_read(ev))
res['bg_aid'] = rc.playback_aid_text(
    'Fan', 7, 12, True)
RESULT = res
""", timeout=120)
    finally:
        targeted_recover()
    check('HUNT-924 junk pair reads defaults both '
          'bounds, repair max reads 400/600 pair',
          out['junk_pair'] == [150.0, 520.0]
          and out['repaired'] == [400.0, 600.0], out)
    check('HUNT-925 phase bands fill to axis max '
          '400, axis edit rebuilds to 450',
          out['band_400'] == 400.0
          and out['axis_submit'] is True
          and out['band_450'] == 450.0,
          (out['band_400'], out['axis_submit'],
           out['band_450']))
    check('HUNT-927 non-text junk refuses by name '
          'and writes nothing, empty and space '
          'text reset to BT',
          all(j[0] is False and j[1] == 'Probe'
              and 'not text' in j[2]
              for j in out['junk'])
          and out['reset_empty'] == [True, 'BT']
          and out['reset_space'] == [True, 'BT'],
          out)
    check('HUNT-926 compare caption and metrics, '
          'segment summary and suggestion parse '
          'read BeanX label',
          'BeanX axis 120-490F' in out['caption']
          and 'BeanX offset' in out['caption']
          and 'RMSE BeanX' in out['metric_labels']
          and 'RMSE BeanX' in out['seg_summary']
          and out['suggest_parse'] == [295.0, 385.0],
          (out['caption'], out['metric_labels'],
           out['seg_summary']))
    a = out['ph_dry_after_fc']
    b = out['ph_fc_after_drop']
    c = out['ph_dry_after_drop']
    n = out['ph_normal']
    check('HUNT-928 dry after FC: Drying and '
          'Maillard gain/RoR dash in rows, phases, '
          'segments and stored, Development true',
          a['phases']['Drying']['deltaF'] is None
          and a['phases'].get('Maillard', {})
          .get('deltaF') is None
          and a['phases']['Development']['deltaF']
          == 40.0
          and a['stored']['Drying']['deltaF'] is None
          and len(a['segments']) == 1
          and a['segments'][0][0] == 510.0
          and a['segments'][0][1] == 600.0
          and '--' in a['rows']['Drying'][4], a)
    check('HUNT-928 FC after drop and dry after '
          'drop dash, normal order unchanged',
          b['phases']['Drying']['deltaF'] == 230.0
          and b['phases'].get('Maillard', {})
          .get('deltaF') is None
          and c['phases']['Drying']['deltaF'] is None
          and n['phases']['Drying']['deltaF'] == 230.0
          and n['phases']['Maillard']['deltaF']
          == 70.0
          and n['phases']['Development']['deltaF']
          == 40.0, (b, c, n))
    check('HUNT-933 first known Fan at 300 stages '
          'first recorded prompt, charge and 60s '
          'silent, 61s stages, after drop silent',
          out['bg_mid'][0]['kind'] == 'Fan'
          and out['bg_mid'][0]['t'] == 300
          and out['bg_mid'][0].get('firstKnown')
          is True
          and 'from' not in out['bg_mid'][0]
          and [e['kind'] for e in out['bg_charge']]
          == ['Drop']
          and out['bg_61'][0]['kind'] == 'Fan'
          and out['bg_61'][0].get('firstKnown')
          is True
          and [e['kind']
               for e in out['bg_after_drop']]
          == ['Drop']
          and out['bg_collapse'][0]['level'] == 5
          and out['bg_collapse'][0].get('firstKnown')
          is True
          and out['bg_read'][3]
          == 'Background: Fan 7, first recorded'
          and out['bg_read'][6] is True
          and 'Fan 7, first recorded'
          in out['bg_aid'], out)


def carry_checks():
    fixture = open(
        LAB + '/artisan-fixtures/sample-roast.alog'
    ).read()
    out = probe(FAKE + """
import roastery.artisan as ra
import system as _s
res = {}
def trial(fn):
    try:
        return ['ok', fn()]
    except Exception as exc:
        return ['err', str(exc)]
# 929: inf/nan/tuple/set carry sanitizes with note
text = ("{'timex': [0, 60, 120], "
        "'temp1': [70.0, 80.0, 90.0], "
        "'temp2': [200.0, 250.0, 300.0], "
        "'beans': 'Bean', "
        "'settings': {'bad': inf, 'worse': nan, "
        "'pair': (1, 2), 'bag': {3, 1, 2}, "
        "'neg': -inf}}")
p = ra.parse_alog(text)
doc, _points, _params = ra.profile_to_batch(p, 0)
res['settings'] = doc['artisan']['settings']['settings']
res['note'] = doc.get('importCarryNote')
encoded = _s.util.jsonEncode(doc)
res['strict'] = ('Infinity' not in encoded
                 and 'NaN' not in encoded)
res['literal'] = ra._literal(
    {'a': float('inf'), 'b': set([2, 1]),
     'c': float('nan'), 'd': (1, 2)})
res['py_float'] = ra._py_float(float('inf'))
# 930: caps refuse by name at profile_to_batch
res['cap_array'] = trial(lambda: ra.profile_to_batch(
    {'timex': [0] * 200000,
     'temp2': [200.0] * 200000}, 0))
res['cap_text'] = trial(lambda: ra.profile_to_batch(
    {'timex': [0, 60], 'temp2': [200.0, 300.0],
     'beans': 'x' * 1000000}, 0))
big = {'timex': [0, 60], 'temp2': [200.0, 300.0]}
for i in range(13):
    big['carry%d' % i] = [0] * 20000
res['cap_nodes'] = trial(
    lambda: ra.profile_to_batch(big, 0))
# 931: backup finite scan and carry cap
base = {'roasteryBackup': 2, 'batches': [],
        'beanStock': [], 'blendRecipes': [],
        'roastSchedule': []}
import copy
b1 = copy.deepcopy(base)
b1['batches'] = [{'batchNumber': 7,
                  'beanName': 'Bean',
                  'document': {'beanName': 'Bean',
                               'artisan': {'x':
                                           float('inf')}},
                  'series': []}]
res['bk_inf_doc'] = trial(
    lambda: rb._plan_backup(b1))
b2 = copy.deepcopy(base)
b2['settings'] = {'TargetPlanJson': float('nan')}
res['bk_nan_settings'] = trial(
    lambda: rb._plan_backup(b2))
b3 = copy.deepcopy(base)
b3['batches'] = [{'batchNumber': 8,
                  'beanName': 'Bean',
                  'document': {'beanName': 'Bean',
                               'artisan': {'x':
                                           [0] * 200000}},
                  'series': []}]
res['bk_huge'] = trial(lambda: rb._plan_backup(b3))
b4 = copy.deepcopy(base)
b4['batches'] = [{'batchNumber': 9,
                  'beanName': 'Bean',
                  'document': {'beanName': 'Bean'},
                  'series': []}]
res['bk_ok'] = trial(
    lambda: len(rb._plan_backup(b4)['batches']))
clean = rb._sanitize_backup_bundle(b1)
res['bk_clean_notes'] = clean.get(
    'sanitizedNotes') or []
res['bk_clean_plan'] = trial(
    lambda: len(rb._plan_backup(clean)['batches']))
RESULT = res
""", timeout=120)
    check('HUNT-929 inf/nan null, tuple/set list, '
          'named note, strict JSON, literal '
          'reparseable shape, no inf.0',
          out['settings'] == {'bad': None,
                              'worse': None,
                              'neg': None,
                              'pair': [1, 2],
                              'bag': [1, 2, 3]}
          and 'non-finite' in out['note']
          and out['strict'] is True
          and out['literal'] == ("{'a': None, "
                                 "'b': [1, 2], "
                                 "'c': None, "
                                 "'d': [1, 2]}")
          and out['py_float'] == '0.0', out)
    check('HUNT-930 array, text and carry caps '
          'refuse by name, nothing imported',
          out['cap_array'][0] == 'err'
          and 'array over' in out['cap_array'][1]
          and out['cap_text'][0] == 'err'
          and 'text field over' in out['cap_text'][1]
          and out['cap_nodes'][0] == 'err'
          and 'value limit' in out['cap_nodes'][1], out)
    check('HUNT-931 backup non-finite doc and '
          'settings refuse, huge carry refuses per '
          'batch, normal plans, sanitizer nulls '
          'legacy non-finite with note',
          out['bk_inf_doc'][0] == 'err'
          and 'non-finite' in out['bk_inf_doc'][1]
          and out['bk_nan_settings'][0] == 'err'
          and 'non-finite'
          in out['bk_nan_settings'][1]
          and out['bk_huge'][0] == 'err'
          and 'batch 8' in out['bk_huge'][1]
          and out['bk_ok'] == ['ok', 1]
          and any('non-finite' in n
                  for n in out['bk_clean_notes'])
          and out['bk_clean_plan'] == ['ok', 1], out)
    # Real fixture still parses and converts clean.
    out2 = probe(FAKE + """
import roastery.artisan as ra
text = %r
p = ra.parse_alog(text)
doc, series, params = ra.profile_to_batch(p, 0)
RESULT = {'bean': doc.get('beanName'),
          'series': len(series),
          'note': doc.get('importCarryNote')}
""" % fixture, timeout=120)
    check('HUNT-929/930 real Artisan fixture '
          'parses and converts, no carry note',
          bool(out2['bean']) and out2['series'] > 100
          and out2['note'] is None, out2)


def perf_checks():
    out = probe(FAKE + """
import time
res = {}
pts = [(float(t), 200.0 + t * 0.03
        + (t % 37) * 0.01) for t in range(7200)]
params = {'span': 20, 'curve_ui': 0,
          'delta_ui': 0, 'spikes': False,
          'polyfit': True, 'optimal': False,
          'clip_lo': -1000.0, 'clip_hi': 1000.0}
t0 = time.time()
rors = rc.compute_ror_series(pts, params,
                             offline=True)
res['polyfit_sec'] = time.time() - t0
res['polyfit_n'] = len(rors)
# Brute window slope at sample indices, old rule
ts = [p[0] for p in pts]
bs = [p[1] for p in pts]
span = float(params.get('span') or 20)
def brute(i):
    lo_t = ts[i] - span
    idx = [j for j in range(len(ts))
           if lo_t - 1e-9 <= ts[j] <= ts[i]]
    if len(idx) < 2 and i >= 1:
        idx = [i - 1, i]
    n = len(idx)
    sx = sum(ts[j] for j in idx)
    sy = sum(bs[j] for j in idx)
    sxx = sum(ts[j] * ts[j] for j in idx)
    sxy = sum(ts[j] * bs[j] for j in idx)
    den = n * sxx - sx * sx
    return (n * sxy - sx * sy) / den * 60.0
res['polyfit_eq'] = [
    abs(rors[i][1] - brute(i)) < 1e-9
    for i in (100, 1000, 3600, 7199)
    if rors[i][1] is not None]
# Decay tail slice equals prefix rule
vals = [200.0 + (i % 53) * 0.7 for i in range(7200)]
weights = [0.5 ** k for k in range(11)]
t0 = time.time()
smooth = rc._decay_smooth_series(vals, weights)
res['decay_sec'] = time.time() - t0
def brute_decay(i):
    return rc._decay_avg_tail(vals[:i + 1], weights)
res['decay_eq'] = [
    smooth[i] == brute_decay(i)
    for i in (0, 3, 10, 100, 7199)]
# Compare covered bisect equals linear rule
times = [float(t) for t in range(0, 7200, 7)]
def covered_old(t):
    nxt = None
    prev = None
    for x in times:
        if x >= t:
            nxt = x
            break
        prev = x
    if nxt is None:
        return False
    if nxt == t:
        return True
    return prev is not None and nxt - prev <= 120
from bisect import bisect_left
def covered_new(t):
    i = bisect_left(times, t)
    if i >= len(times):
        return False
    if times[i] == t:
        return True
    return i > 0 and times[i] - times[i - 1] <= 120
res['covered_eq'] = all(
    covered_old(float(t)) == covered_new(float(t))
    for t in range(0, 7200, 13))
slot = lambda name, off: {
    'slot': name,
    'number': 1 if name == 'A' else 2,
    'bean': 'Bean',
    'points': [(float(t), 200.0 + t * 0.03 + off)
               for t in range(0, 7200, 10)],
    'rors': {}, 'events': {'CHARGE': 0},
    'doc': {}}
t0 = time.time()
rmse = rb.compare_pairwise_rmse(
    [slot('A', 0.0), slot('B', 5.0)],
    {'A': 0, 'B': 0})
res['compare_sec'] = time.time() - t0
res['compare_bt'] = rmse['A-B']['bt']
RESULT = res
""", timeout=180)
    print('PERF polyfit7200=%.3fs decay7200=%.3fs '
          'compare7200=%.3fs'
          % (out['polyfit_sec'], out['decay_sec'],
             out['compare_sec']))
    check('HUNT-932 polyfit bisect equals brute '
          'window slope, 7200 points fast',
          out['polyfit_n'] == 7200
          and len(out['polyfit_eq']) >= 4
          and all(out['polyfit_eq'])
          and out['polyfit_sec'] < 5.0, out)
    check('HUNT-932 decay tail slice and compare '
          'covered bisect equal old rules, compare '
          'RMSE exact on offset curves',
          all(out['decay_eq'])
          and out['covered_eq'] is True
          and abs(out['compare_bt'] - 5.0) < 0.01
          and out['decay_sec'] < 5.0
          and out['compare_sec'] < 5.0, out)


def ui_axis_calc(pw):
    # 360 dark: calculator equal length swaps,
    # SimCap and CompareOffsetCap rename, axis
    # junk pair then repair redraw in open session.
    import hashlib
    targeted_recover()
    P.write_tags([
        (R + 'AppSettings/ThemeMode', 'Dark'),
        (R + 'BtLabel', 'BeanX'),
        (R + 'BtAxisMinF', 200.0),
        (R + 'BtAxisMaxF', 400.0),
        (C + 'WeightConvValue', 1.0),
        (C + 'WeightConvFrom', 'kg'),
        (C + 'WeightConvTo', 'g'),
        (C + 'VolumeConvValue', 1.0),
        (C + 'VolumeConvFrom', 'gal'),
        (C + 'VolumeConvTo', 'ml')])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    res = {}
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        loc = pg.evaluate(GEO_JS)
        res['before'] = loc['text']
        P.write_tags([(C + 'WeightConvFrom', 'lb'),
                      (C + 'VolumeConvFrom', 'cup')])
        pg.wait_for_timeout(2500)
        loc = pg.evaluate(GEO_JS)
        res['after'] = loc['text']
        pg.screenshot(
            path=SHOTS + '/r108-detail-calc-360-dark.png')
        pg.goto(BASE + '/', wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        shots = {}
        shots['mount'] = hashlib.md5(
            pg.screenshot()).hexdigest()
        P.write_tags([(R + 'BtAxisMinF', 400.0)])
        pg.wait_for_timeout(3000)
        shots['junk'] = hashlib.md5(
            pg.screenshot(
                path=SHOTS
                + '/r108-roast-axis-junk-360-dark.png')
            ).hexdigest()
        P.write_tags([(R + 'BtAxisMaxF', 600.0)])
        pg.wait_for_timeout(3000)
        shots['repair'] = hashlib.md5(
            pg.screenshot(
                path=SHOTS
                + '/r108-roast-360-dark.png')
            ).hexdigest()
        res['shots'] = shots
        loc = pg.evaluate(GEO_JS)
        pg.goto(BASE + '/log',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'BEANX OFFSET')
        loc = pg.evaluate(GEO_JS)
        res['log'] = loc['text']
        pg.screenshot(
            path=SHOTS + '/r108-log-360-dark.png',
            full_page=True)
    finally:
        browser.close()
        targeted_recover()
    check('HUNT-923 UI 360 dark equal length swaps '
          'kg to lb and gal to cup redraw readouts',
          '1000 g' in res.get('before', '')
          and '3785.4 ml' in res.get('before', '')
          and '453.59 g' in res.get('after', '')
          and '236.59 ml' in res.get('after', ''),
          [ln for ln in res.get('after', '')
           .splitlines() if 'g' in ln][:6])
    check('HUNT-926 UI 360 dark SimCap and '
          'CompareOffsetCap read BeanX',
          'BEANX SIMILARITY VS GHOST'
          in res.get('before', '').upper()
          and 'BEANX OFFSET'
          in res.get('log', '').upper(),
          [ln for ln in res.get('log', '')
           .splitlines() if 'OFFSET' in ln.upper()])
    shots = res.get('shots', {})
    check('HUNT-924 UI 360 dark open session axis '
          'redraws on junk pair and on repair edit '
          'of the other bound',
          len(set(shots.values())) == 3, shots)
    offs = loc.get('offs', [])
    check('UI log 360 dark button labels centered '
          'within 1px, fits width',
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs)
          and loc.get('sw', 9999) <= 361,
          sorted(offs, key=lambda o: -o['off'])[:3])


def ui_settings_axis(pw, width, theme):
    tag = 'settings axis %d %s' % (width,
                                   theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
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
        scroll_to(pg, 'BT LABEL AND AXIS')
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r108-settings-axis-%d-%s.png'
            % (width, theme.lower()), full_page=True)
    finally:
        browser.close()
        targeted_recover()
    text = loc.get('text', '')
    check('HUNT-925/926 UI %s settings copy names '
          'gap, fixed compare axis, label scope, '
          'fits width' % tag,
          'gaps where it leaves the axis' in text
          and 'stays at 120 to 490' in text
          and 'similarity and' in text
          and loc.get('sw', 9999) <= width + 1,
          (loc.get('sw'),
           [ln for ln in text.splitlines()
            if 'axis' in ln.lower()][:4]))
    offs = loc.get('offs', [])
    check('UI %s button labels centered within '
          '1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def ui_detail(pw, width, theme, edit):
    tag = 'detail %d %s' % (width, theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme)])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    doc = json.loads(
        R81.tag(R + 'DetailDocJson') or '{}')
    drop = ((doc.get('events') or {})
            .get('drop') or {}).get('t')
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
        seg_loc = pg.locator("input[value='180']")
        results['n180'] = seg_loc.count()
        if results['n180']:
            seg_loc.first.scroll_into_view_if_needed()
            pg.wait_for_timeout(1000)
        loc = pg.evaluate(GEO_JS)
        if edit and results['n180'] >= 2:
            # Fit offset input sits above Start.
            for nth, val in ((0, '5'), (1, '10')):
                inp = pg.locator(
                    "input[value='180']").first
                inp.scroll_into_view_if_needed()
                inp.click()
                pg.keyboard.press('Control+a')
                pg.keyboard.type(val)
                pg.keyboard.press('Tab')
                pg.wait_for_timeout(1500)
            for nth in (0, 1):
                btn = pg.get_by_role(
                    'button', name='Custom',
                    exact=True).nth(nth)
                btn.scroll_into_view_if_needed()
                btn.click()
                pg.wait_for_timeout(2000)
            loc = pg.evaluate(GEO_JS)
            results['text'] = loc['text']
            results['vals'] = sorted(
                i['v'] for i in loc['inputs']
                if i['v'] in ('5', '10', '180'))
            # Junk offset heals to 180 on the
            # next segment press, written back
            # into the field.
            inp = pg.locator("input[value='10']").first
            inp.scroll_into_view_if_needed()
            inp.click()
            pg.keyboard.press('Control+a')
            pg.keyboard.type('9999')
            pg.keyboard.press('Tab')
            pg.wait_for_timeout(1500)
            btn = pg.get_by_role(
                'button', name='Custom',
                exact=True).nth(1)
            btn.scroll_into_view_if_needed()
            btn.click()
            pg.wait_for_timeout(2000)
            loc = pg.evaluate(GEO_JS)
            results['healed'] = sorted(
                i['v'] for i in loc['inputs']
                if i['v'] in ('5', '10', '180',
                              '9999'))
            results['healed_all'] = sorted(
                i['v'] for i in loc['inputs'])
        seg_loc = pg.locator(
            "input[value='180'], input[value='5']")
        if seg_loc.count():
            seg_loc.first.scroll_into_view_if_needed()
            pg.wait_for_timeout(1000)
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r108-detail-%d-%s.png'
            % (width, theme.lower()))
    finally:
        browser.close()
        targeted_recover()
    customs = [b for b in loc.get('btns', [])
               if b['t'] == 'Custom']
    check('HUNT-921 UI %s two Custom buttons, two '
          '180 inputs, fits width, drop=%s'
          % (tag, drop),
          len(customs) == 2
          and results.get('n180', 0) >= 2
          and loc.get('sw', 9999) <= width + 1,
          (len(customs), results.get('n180'),
           loc.get('sw')))
    if edit:
        text = results.get('text', '')
        check('HUNT-921/967 UI %s edited offsets '
              'write back, survive Custom presses, '
              'junk 9999 refused in field' % tag,
              results.get('vals') == ['10', '5']
              and results.get('healed')
              == ['10', '5'],
              (results.get('vals'),
               results.get('healed'),
               results.get('healed_all')))
    offs = loc.get('offs', [])
    check('UI %s button labels centered within '
          '1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])
    # Segment rows: Custom button and its input
    # share a row band without x overlap.
    seg_in = sorted(
        [i for i in loc.get('inputs', [])
         if i['v'] in ('180', '120', '240')],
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
    print('GEOMETRY %s row_gap=%s max_off=%s sw=%s'
          % (tag, [round(g, 1) for g in gaps],
             round(max([o['off'] for o in offs]
                       or [0]), 2), loc.get('sw')))


def ui_alarms(pw, width, theme):
    tag = 'alarms %d %s' % (width, theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    states = {}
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
        scroll_to(pg, 'All Off')
        loc = pg.evaluate(GEO_JS)
        if click_btn(pg, loc, 'All Off'):
            states['off'] = [
                d.get('enabled') for d in json.loads(
                    R81.tag(B + 'AlarmDefsJson')
                    or '[]')]
        loc = pg.evaluate(GEO_JS)
        scroll_to(pg, 'All On')
        loc = pg.evaluate(GEO_JS)
        if click_btn(pg, loc, 'All On'):
            states['on'] = [
                d.get('enabled') for d in json.loads(
                    R81.tag(B + 'AlarmDefsJson')
                    or '[]')]
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r108-alarms-%d-%s.png'
            % (width, theme.lower()), full_page=True)
    finally:
        browser.close()
        targeted_recover()
    check('HUNT-922 UI %s All Off then All On '
          'flip the stored table, fits width' % tag,
          states.get('off')
          and all(v is False for v in states['off'])
          and states.get('on')
          and all(v is True for v in states['on'])
          and loc.get('sw', 9999) <= width + 1,
          (states, loc.get('sw')))
    offs = loc.get('offs', [])
    check('UI %s button labels centered within '
          '1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def restore_checks():
    targeted_recover()
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [B + 'AlarmDefsJson', B + 'State',
             B + 'BatchNumber', B + 'SimSeeking',
             R + 'BtLabel', R + 'BtAxisMinF',
             R + 'BtAxisMaxF',
             R + 'PlaybackTriggerMode',
             R + 'PlaybackRampFan',
             R + 'PlaybackRampHeat',
             R + 'AucLcdDelta']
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
    check('restore: batches 1042-1048, 101 series, '
          '0 events, Idle 1042, BtLabel BT axis '
          '150/520, calc and anno defaults, ramp '
          'off, AucLcdDelta off, mode Time, '
          'SimSeeking False, alarm table and '
          'editor verbatim',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
          == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[B + 'SimSeeking'] is False
          and vals[R + 'BtLabel'] == 'BT'
          and vals[R + 'BtAxisMinF'] == 150.0
          and vals[R + 'BtAxisMaxF'] == 520.0
          and vals[R + 'PlaybackTriggerMode']
          == 'Time'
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
                  if v is not None),
          (counts, nums, vals, anno, calc, ed))


def main():
    static_checks()
    R81.probe_setup()
    try:
        feature_checks()
        alarm_checks()
        fixer_checks()
        carry_checks()
        perf_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_detail(pw, 360, 'Dark', True)
            ui_alarms(pw, 360, 'Dark')
            ui_axis_calc(pw)
            ui_settings_axis(pw, 360, 'Dark')
            ui_detail(pw, 320, 'Light', False)
            ui_alarms(pw, 320, 'Light')
            ui_settings_axis(pw, 320, 'Light')
        restore_checks()
    finally:
        R81.probe_teardown()
    print('R108 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
