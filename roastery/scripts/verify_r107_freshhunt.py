#!/usr/bin/env python3
"""Round 107 verification. Features HUNT-905 BT
label rename plus BT axis range and HUNT-906
calculator units plus volume calculator. Fixes
HUNT-907 to 920: detail annotations draw through
one shared builder with value-changing triggers,
alog trace kind parse plus inferred second kind,
live EventsLog trigger, render_anno protected
insertions, sequential conditionals and junk
math, pre-FC preview, analyzer width clearance,
left edge label rule, anno plug honesty,
stage_detail bisect and cache, exact AUC segment
integral, compare duplicate dedupe, alarm note
false loss, plotter negative index note, phase
clamp temp dash. Targeted lab restore, r106 shape.
"""
import glob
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
SHOTS = LAB + '/r107-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE

# Own geometry helper (not aliased): button label
# vertical offsets, caption boxes, input boxes,
# scroll width, body text.
GEO_JS = """() => {
  const caps = {};
  const want = ['BT LABEL AND AXIS', 'BT LABEL',
    'AXIS MIN (F)', 'AXIS MAX (F)',
    'EVENT ANNOTATIONS', 'FAN TEMPLATE',
    'HEAT TEMPLATE', 'CUSTOM TEMPLATE'];
  for (const e of document.querySelectorAll('*')) {
    const t = (e.innerText || '').trim();
    if (want.indexOf(t) >= 0
        && e.children.length === 0) {
      const r = e.getBoundingClientRect();
      if (r.width > 0 && !(t in caps))
        caps[t] = {x: r.x, y: r.y, w: r.width,
                   h: r.height};
    }
  }
  const offs = [];
  const btns = [];
  for (const b of document.querySelectorAll('button')) {
    const r = b.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    btns.push({t: (b.innerText || '').trim(),
               x: r.x, y: r.y, w: r.width, h: r.height});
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
    if (r.width > 40 && r.height > 0)
      inputs.push({x: r.x, y: r.y, w: r.width,
                   h: r.height, v: e.value,
                   ph: e.placeholder || ''});
  }
  return {caps: caps, offs: offs, btns: btns,
          inputs: inputs,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 90000)};
}"""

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


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def targeted_recover():
    try:
        probe(FAKE + "rc.reset_batch()\n"
              "rc.clear_background()\nRESULT = 1\n",
              timeout=60)
    except Exception as exc:
        print('targeted recover probe:', exc)
    R83.cleanup83()
    P.write_tags([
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
        + [(R + n, v) for n, v in ANNO_DEFAULTS]
        + [(C + n, v) for n, v in CALC_DEFAULTS]
        + [(B + 'CustomEvent%dName' % i, '')
           for i in (1, 2, 3, 4)]
        + [(B + 'CustomEvent%dKind' % i, '')
           for i in (1, 2, 3, 4)]
        + [(B + 'CustomEvent%dEnabled' % i, True)
           for i in (1, 2, 3, 4)]
        + [(R + 'PressSlots/Slot%02d' % i, '')
           for i in range(16)])


def static_checks():
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-905/906 static: label, axis, calc '
          'in builder, core, setup',
          all(n in core for n in (
              'HUNT-905', 'bt_label_text',
              'bt_axis_pair', 'HUNT-906',
              'convert_weight', 'convert_volume',
              'volume_from_unit_weight'))
          and all(n in setup for n in (
              'BtLabel', 'BtAxisMinF', 'BtAxisMaxF',
              'WeightConvValue', 'UnitVolumeMl',
              'VolumeCalcUnit'))
          and 'BT Label and Axis' in builder)
    check('HUNT-907 to 920 static: fixer markers',
          all(('HUNT-%d' % n) in core for n in (
              907, 909, 910, 911, 912, 913, 914,
              916, 919, 920))
          and all(('HUNT-%d' % n) in batches
                  for n in (907, 908, 915, 916, 917))
          and all(('HUNT-%d' % n) in artisan
                  for n in (916, 918)))
    roast = open(VIEWS + '/RoastPage/view.json').read()
    detail = open(VIEWS + '/BatchDetail/view.json').read()
    check('HUNT-907/909 static: triggers carry '
          'template text and EventsLog, no len-only '
          'anno trigger',
          roast.count('EventsLog') >= 2
          and 'len({[default]Roastery/FanAnnoTemplate})'
          not in roast
          and 'len({[default]Roastery/FanAnnoTemplate})'
          not in detail
          and '{[default]Roastery/FanAnnoTemplate}'
          in roast and '{[default]Roastery/'
          'FanAnnoTemplate}' in detail)
    view = json.load(open(VIEWS + '/SettingsDisplay'
                          '/view.json'))
    reset = find_all(view['root'], 'BtAxisResetButton')
    fields = [find_all(view['root'], n) for n in (
        'BtLabelIn', 'BtAxisMinIn', 'BtAxisMaxIn')]
    check('HUNT-905 static: editor fields and '
          'native Reset button',
          len(reset) == 1
          and reset[0]['type'] == 'ia.input.button'
          and all(len(f) == 1 for f in fields),
          (len(reset), [len(f) for f in fields]))
    bad_btn = []
    bad_style = []
    for path in glob.glob(VIEWS + '/*/view.json'):
        doc = json.load(open(path))

        def walk(node):
            if isinstance(node, dict):
                events = node.get('events') or {}
                if 'onClick' in json.dumps(events) \
                        and node.get('type') \
                        != 'ia.input.button':
                    bad_btn.append(
                        (path, node.get('type')))
                props = node.get('props') or {}
                style = props.get('style') or {}
                if isinstance(style, dict):
                    for key in style:
                        if key != 'classes':
                            bad_style.append(
                                (path, key))
                for ch in node.get('children', []) \
                        or []:
                    walk(ch)
        walk(doc['root'])
    check('static: button rule, onClick only on '
          'ia.input.button', not bad_btn, bad_btn[:5])
    check('static: no inline spacing, style '
          'classes only', not bad_style,
          bad_style[:5])
    R81.scratch_build_check()


def feature_checks():
    out = probe(FAKE + """
res = {}
res['err_ok'] = rc.bt_label_error('Probe-1 x')
res['errs'] = [rc.bt_label_error(x) for x in
               ('', 'x' * 13, 'Bad!', ' Probe', '---')]
res['err_bool'] = rc.bt_label_error(True)
res['label_junk'] = rc.bt_label('Bad!')
res['label_strip'] = rc.bt_label('  Probe ')
res['text_bg'] = rc.bt_label_text('Probe',
                                  'Background ', '')
res['pair_ok'] = rc._bt_axis_pair(100, 600)
res['pair_bad'] = [rc._bt_axis_pair(a, b)
                   for a, b in ((500, 520),
                                (True, 520),
                                ('150', 520),
                                (-60, 520),
                                (400, 300))]
def trial(settings):
    try:
        return ['ok', rc.validate_backup_settings(
            settings)]
    except Exception as exc:
        return ['refuse', str(exc)]
res['bk_good'] = trial({'BtLabel': 'Probe',
                        'BtAxisMinF': 100.0,
                        'BtAxisMaxF': 600.0})
res['bk_bad'] = [trial({'BtLabel': 'Bad!'}),
                 trial({'BtAxisMinF': 400.0,
                        'BtAxisMaxF': 420.0}),
                 trial({'BtAxisMinF': 490.0})]
res['san_junk'] = rc._sanitize_backup_value(
    'btlabel', None, 12, 'Bad!')
res['san_strip'] = rc._sanitize_backup_value(
    'btlabel', None, 12, '  Probe ')
RESULT = res
""")
    check('HUNT-905 label and axis doors, backup '
          'carry, refuse, sanitize',
          out['err_ok'] is None
          and all(out['errs']) and out['err_bool']
          and out['label_junk'] == 'BT'
          and out['label_strip'] == 'Probe'
          and out['text_bg'] == 'Background Probe'
          and out['pair_ok'] == [100.0, 600.0]
          and all(v is None for v in out['pair_bad'])
          and out['bk_good'][0] == 'ok'
          and ['BtLabel', 'Probe'] in out['bk_good'][1]
          and all(v[0] == 'refuse'
                  for v in out['bk_bad'])
          and out['san_junk'][0] is False
          and out['san_strip'] == [True, 'Probe'],
          out)
    out = probe(FAKE + """
res = {}
res['kg'] = rc.convert_weight(1000, 'g', 'kg')
res['lb_g'] = rc.convert_weight(1, 'lb', 'g')
res['oz_g'] = rc.convert_weight(16, 'oz', 'g')
res['gal_ml'] = rc.convert_volume(1, 'gal', 'ml')
res['cup_l'] = rc.convert_volume(4, 'cup', 'l')
res['vol_green'] = rc.volume_from_unit_weight(
    200, 100, 70)
res['vol_roasted'] = rc.volume_from_unit_weight(
    170, 100, 55)
res['junk'] = [
    rc.convert_weight(-1, 'g', 'kg'),
    rc.convert_weight(True, 'g', 'kg'),
    rc.convert_weight('10', 'g', 'kg'),
    rc.convert_weight(10, 'stone', 'kg'),
    rc.convert_weight(1e12, 'kg', 'g'),
    rc.convert_volume(float('nan'), 'l', 'ml'),
    rc.convert_volume(10, 'l', 'bucket'),
    rc.volume_from_unit_weight(200, 100, 0),
    rc.volume_from_unit_weight(200, -100, 70),
    rc.volume_from_unit_weight(None, 100, 70),
    rc.volume_from_unit_weight(200, 100, True)]
RESULT = res
""")
    check('HUNT-906 conversions exact, volume '
          'math, junk doors dash',
          out['kg'] == 1.0
          and abs(out['lb_g'] - 453.59237) < 0.001
          and abs(out['oz_g'] - 453.59237) < 0.001
          and abs(out['gal_ml'] - 3785.4117884) < 1e-6
          and abs(out['cup_l'] - 0.94635292) < 1e-6
          and abs(out['vol_green'] - 285.7142857) < 1e-6
          and abs(out['vol_roasted']
                  - 309.0909091) < 1e-6
          and all(v is None for v in out['junk']),
          out)


def fixer_checks():
    out = probe(FAKE + """
import roastery.artisan as ra
res = {}
ctx = {'kind': 'Custom', 'value': 7,
       'descr': '~BT', 'bt': 340.0, 'ror': 33.4,
       't': 340, 'fc': 299}
res['descr_tilde'] = rc.render_anno('{descr}', ctx)
res['descr2'] = rc.render_anno(
    '{descr}', dict(ctx, descr='~descr {BT}'))
res['nominal_tilde'] = rc.render_anno(
    '{7~E|5Mid}', ctx)
res['nested_pre'] = rc.render_anno(
    '\\'a "b" c\\' ~E', dict(ctx, t=180))
res['nested_post'] = rc.render_anno(
    '\\'a "b" c\\' ~E', ctx)
res['nested_bt_pre'] = rc.render_anno(
    '\\'a `b` c\\'', dict(ctx, t=250))
res['empty_section'] = rc.render_anno(
    "''x ~E", ctx)
res['math_junk'] = rc.render_anno('~E*1.2.3', ctx)
res['math_ok'] = rc.render_anno('~E*1.2', ctx)
res['preview'] = rc.anno_preview_text(
    'Fan', "'pre ~preFCs_ms' \\"post\\" ~E")
res['plug_bt0'] = rc.render_anno(
    '{BT}', dict(ctx, bt=0))
res['plug_spike'] = rc.render_anno(
    '{BT}', dict(ctx, bt=5000))
res['plug_junk'] = rc.render_anno(
    '{BT}', dict(ctx, bt='hot'))
res['plug_level'] = rc.render_anno(
    '{value}', dict(ctx, value=99))
res['ror_future'] = rc._anno_ror_at(
    [(60, 20.0), (120, 25.0)], 30)
res['ror_at'] = rc._anno_ror_at(
    [(0, None), (60, 20.0)], 90)
res['ror_leading'] = rc.anno_ror_samples(
    [(0, 0.0), (30, 0.0), (60, 12.0), (90, 0.0)])
res['auc1'] = rc.auc_between(
    [(0, 180), (60, 244)], 0, 212)
res['auc2'] = rc.auc_between(
    [(0, 200), (60, 260)], 0, 212)
res['auc_range'] = rb._auc_range(
    [(0, 180), (60, 244)], 0, 60, 212)
res['auc_curve'] = rb.curve_auc(
    [{'t': 0, 'bt': 180}, {'t': 60, 'bt': 244}],
    212, None)
res['phase_clamp'] = rc.phase_avg_ror_segments(
    'Roasting', 600, 400, 70, 60, 150,
    540, 380, 510, 385, None, None)
def slot(num, pts):
    return {'slot': num, 'number': 1,
            'points': pts, 'rors': {}}
dup_a = [(t * 10, 200 + t) for t in range(30)]
dup_b = [(t * 10, 200 + t) for t in range(30)]
dup_b.append((100, 999))
dup_b.append((100, 210))
res['rmse_dup'] = rb.compare_pairwise_rmse(
    [slot('A', dup_a), slot('B', dup_b)],
    {'A': 0, 'B': 0})
seg = [(t * 10, 20.0 - t * 0.1) for t in range(10)]
seg.append((50, 99.0))
seg.append((50, 19.5))
res['ror_seg'] = rb._ror_segments(seg)
_guard = {'name': 'Guard', 'enabled': True,
          'guard': 'Charge', 'offsetSec': 0,
          'source': 'BT', 'cond': '>=',
          'value': 300.0, 'message': 'Guard',
          'action': 'Banner'}
_rel = {'name': 'RelTime', 'enabled': True,
        'guard': 'Charge', 'offsetSec': 60,
        'source': 'Time', 'cond': '>=',
        'value': 120.0, 'message': 'RelTime',
        'action': 'Banner',
        'guardAlarmKey': rc._alarm_guard_ref(_guard),
        'guardAlarmName': 'Guard',
        'guardAlarmRel': True}
res['alarm_note_rel'] = ra.alarms_to_profile_note(
    [_guard, _rel])
res['alarm_note_evt'] = ra.alarms_to_profile_note([
    {'name': 'EvtTime', 'source': 'Time',
     'cond': '>=', 'value': 420,
     'guard': 'Dry End', 'offsetSec': 60}])
drawn, notes = rc.plotter_series(
    ['Y2{-1}'] + [''] * 8, [0, 60, 120],
    [200, 250, 300], [10, 12, 14])
res['plotter_notes'] = notes
left = rc._ref_items(
    [(0, 'CHARGE'), (0, 'X' * 32), (30, 'Y' * 32),
     (300, 'DROP')], top_gap=55, span_sec=600,
    plot_px=420)
res['left_vis'] = [i['label']['visible']
                   for i in left]
res['left_text'] = [i['label']['text'][:6]
                    for i in left]
class FakeCustom(object):
    analyzerMarkA = 300
    analyzerMarkB = -1
class FakeView(object):
    custom = FakeCustom()
class FakeSelf(object):
    view = FakeView()
long_ev = [(270, 'Z' * 32,
            {'label_visible': True})]
hidden_ev = [(270, 'Z' * 32,
              {'label_visible': False})]
res['analyzer_long'] = rc.analyzer_mark_items(
    FakeSelf(), long_ev, 55)[0]['label']['visible']
res['analyzer_hidden'] = rc.analyzer_mark_items(
    FakeSelf(), hidden_ev, 55)[0]['label']['visible']
RESULT = res
""")
    check('HUNT-910 protected descr, nominal '
          'tilde, nested sequential, empty section, '
          'junk math literal',
          out['descr_tilde'] == '~BT'
          and out['descr2'] == '~descr {BT}'
          and out['nominal_tilde'] == '7'
          and out['nested_pre'] == 'a  c 7'
          and out['nested_post'] == '7'
          and out['nested_bt_pre'] == 'a b c'
          and out['empty_section'] == "''x 7"
          and out['math_junk'] == '7*1.2.3'
          and out['math_ok'] == '8.4', out)
    check('HUNT-911 preview shows post and pre-FC '
          'with preFCs visible',
          'post' in out['preview']
          and 'pre-FC:' in out['preview']
          and 'pre 0:59' in out['preview'], out)
    check('HUNT-914 plug honesty: bt sentinel, '
          'spike, junk, level 99 dash; RoR no '
          'future; leading zeros missing',
          out['plug_bt0'] == '--'
          and out['plug_spike'] == '--'
          and out['plug_junk'] == '--'
          and out['plug_level'] == '--'
          and out['ror_future'] is None
          and out['ror_at'] == 20.0
          and out['ror_leading'] == [
              [0, None], [30, None], [60, 12.0],
              [90, 0.0]], out)
    check('HUNT-916 AUC exact integral all copies '
          '8.0 and 19.2',
          abs(out['auc1'] - 8.0) < 1e-9
          and abs(out['auc2'] - 19.2) < 1e-9
          and abs(out['auc_range'] - 8.0) < 1e-9
          and abs(out['auc_curve'] - 8.0) < 1e-9,
          out)
    dry = out['phase_clamp'][0]
    check('HUNT-920 phase clamp dashes gain',
          dry[3] is None and dry[4] is None, out)
    check('HUNT-917 compare duplicate last-wins '
          'RMSE 0, ror segments no max',
          out['rmse_dup']['A-B']['bt'] == 0.0
          and all('99' not in str(r)
                  for r in out['ror_seg']), out)
    check('HUNT-918 alarm note: relative Time '
          'silent, event guard named',
          out['alarm_note_rel'] == ''
          and 'EvtTime' in out['alarm_note_evt'],
          out)
    check('HUNT-919 plotter Y2{-1} named',
          any('Y2{-1}' in n
              and 'negative indexed' in n
              for n in out['plotter_notes']), out)
    check('HUNT-913 left edge: CHARGE prints, '
          '32 char at 0 and 30 drops',
          out['left_vis'][0] is True
          and out['left_vis'][1] is False
          and out['left_vis'][2] is False, out)
    check('HUNT-912 analyzer width-aware, hidden '
          'does not repel',
          out['analyzer_long'] is False
          and out['analyzer_hidden'] is True, out)


def detail_checks():
    # Stage a real batch, then annotate: detail
    # reference lines must carry template labels,
    # styles and Fan trace lines (HUNT-907/908).
    P.write_tags([
        (R + 'FanAnnoShow', True),
        (R + 'FanAnnoTemplate', 'FANX {value}'),
        (R + 'HeatAnnoShow', True),
        (R + 'HeatAnnoTemplate', 'HEATX {value}'),
        (R + 'CustomAnnoTemplate', 'CUSTX {descr}'),
        (R + 'CustomAnnoShow', False)])
    try:
        out = probe(FAKE + """
res = {}
res['staged'] = rb.stage_detail(1042)
system.tag.writeBlocking(
    ['[default]Roastery/DetailDocJson'],
    [system.util.jsonEncode(
        {'events': {
            'charge': {'t': 0, 'tempF': 200},
            'fcStart': {'t': 510, 'tempF': 385},
            'drop': {'t': 600, 'tempF': 410},
            'custom': [{'t': 300, 'name': 'Note',
                        'tempF': 320}]},
         'fanHeatTrace': [
            {'t': 60, 'label': 'Fan 70%',
             'fan': 7, 'heat': 5},
            {'t': 180, 'label': 'Heat 60%',
             'fan': 7, 'heat': 6}],
         'totalSec': 600})])
items = rb.detail_reference_lines()
rb.stage_detail(1042)
res['labels'] = [i['label']['text'] for i in items]
res['colors'] = [i['line']['color'] for i in items]
doc = {'events': {
           'charge': {'t': 0, 'tempF': 200},
           'fcStart': {'t': 510, 'tempF': 385},
           'custom': [{'t': 300, 'name': 'Note',
                       'tempF': 9999}]},
       'fanHeatTrace': [
           {'t': 60, 'label': 'Fan 70%',
            'fan': 7, 'heat': 5},
           {'t': 120, 'label': 'Fan 80%',
            'fan': 8, 'heat': 6},
           {'t': 900, 'label': 'Heat 60%',
            'fan': 8, 'heat': 6}]}
pts = [(0, 200), (60, 220), (120, 250),
       (300, 320), (510, 385), (600, 410)]
rors = [(t, 20.0) for t, _v in pts]
evs = rb._detail_annotated_evs(doc, pts, rors)
res['evs'] = [[e[0], e[1]] for e in evs]
res['dense'] = len(rb._detail_annotated_evs(
    {'events': {'custom': [
        {'t': i, 'name': 'N', 'tempF': 300}
        for i in range(0, 600, 2)]}},
    pts, rors, line_gap=18))
RESULT = res
""")
    finally:
        P.write_tags([(R + n, v)
                      for n, v in ANNO_DEFAULTS])
    labels = out['labels']
    check('HUNT-907 detail reference lines draw '
          'annotations on staged batch',
          out['staged'] is True
          and any('FANX' in x or 'HEATX' in x
                  or 'CUSTX' in x for x in labels),
          labels)
    ev_labels = [e[1] for e in out['evs']]
    check('HUNT-908 alog Fan 70% kind parse and '
          'inferred Heat on merged entry',
          'FANX 7' in ev_labels
          and 'FANX 8' in ev_labels
          and 'HEATX 6' in ev_labels, out['evs'])
    check('HUNT-914/915 detail custom junk temp '
          'door, dense trace thins unlabeled',
          any('CUSTX Note' == x for x in ev_labels)
          and out['dense'] < 100, out)


def scroll_to(pg, text):
    pg.evaluate("""(t) => { for (const e of
      document.querySelectorAll('*')) {
      if ((e.innerText || '').trim() === t
          && e.children.length === 0) {
        e.scrollIntoView({block: 'start'});
        break; } } }""", text)
    pg.wait_for_timeout(1200)


def set_field(pg, loc, cap_name, value):
    cap = loc['caps'].get(cap_name)
    if not cap:
        return False
    cands = sorted(loc['inputs'], key=lambda i: abs(
        i['y'] - cap['y']) + abs(i['x'] - cap['x']))
    if not cands:
        return False
    i = cands[0]
    pg.mouse.click(i['x'] + i['w'] / 2,
                   i['y'] + i['h'] / 2)
    pg.keyboard.press('Control+a')
    pg.keyboard.type(value)
    pg.keyboard.press('Tab')
    pg.wait_for_timeout(1800)
    return True


def ui_settings(pw, width, theme, edit):
    tag = 'settings %d %s' % (width, theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme),
                  (R + 'FanAnnoTemplate',
                   "'pre ~preFCs_ms' ~E")])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    results = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(7000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'BT LABEL AND AXIS')
        loc = pg.evaluate(GEO_JS)
        if edit:
            set_field(pg, loc, 'BT LABEL', 'Probe')
            results['label'] = R81.tag(R + 'BtLabel')
            loc = pg.evaluate(GEO_JS)
            set_field(pg, loc, 'BT LABEL', 'Bad!Label')
            results['junk'] = R81.tag(R + 'BtLabel')
            loc = pg.evaluate(GEO_JS)
            results['note'] = 'BT label refused' in \
                loc['text']
            set_field(pg, loc, 'AXIS MIN (F)', '100')
            results['min'] = R81.tag(R + 'BtAxisMinF')
            loc = pg.evaluate(GEO_JS)
            set_field(pg, loc, 'AXIS MIN (F)', '500')
            results['refused'] = R81.tag(
                R + 'BtAxisMinF')
            scroll_to(pg, 'BT LABEL AND AXIS')
            loc = pg.evaluate(GEO_JS)
            pg.screenshot(
                path=SHOTS + '/r107-settings-%d-%s.png'
                % (width, theme.lower()),
                full_page=True)
            btns = [b for b in loc['btns']
                    if b['t'] == 'Reset label and axis']
            if btns:
                b = btns[0]
                pg.mouse.click(b['x'] + b['w'] / 2,
                               b['y'] + b['h'] / 2)
                pg.wait_for_timeout(1800)
            results['reset'] = [
                R81.tag(R + 'BtLabel'),
                R81.tag(R + 'BtAxisMinF'),
                R81.tag(R + 'BtAxisMaxF')]
        scroll_to(pg, 'EVENT ANNOTATIONS')
        loc = pg.evaluate(GEO_JS)
        if not edit:
            pg.screenshot(
                path=SHOTS + '/r107-settings-%d-%s.png'
                % (width, theme.lower()),
                full_page=True)
    finally:
        browser.close()
        targeted_recover()
    caps = loc.get('caps', {})
    check('HUNT-905/911 UI %s sections render, '
          'fits width, pre-FC preview visible' % tag,
          'EVENT ANNOTATIONS' in caps
          and loc.get('sw', 9999) <= width + 1
          and 'pre-FC:' in loc.get('text', '')
          and 'pre 0:59' in loc.get('text', ''),
          (sorted(caps), loc.get('sw')))
    if edit:
        check('HUNT-905 UI %s label edit lands, junk '
              'refuses with note, axis span refuses, '
              'reset restores' % tag,
              results.get('label') == 'Probe'
              and results.get('junk') == 'Probe'
              and results.get('note')
              and results.get('min') == 100.0
              and results.get('refused') == 100.0
              and results.get('reset')
              == ['BT', 150.0, 520.0], results)
    offs = loc.get('offs', [])
    check('UI %s button labels centered within '
          '1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])
    gaps = []
    for a_name, b_name in (
            ('FAN TEMPLATE', 'HEAT TEMPLATE'),
            ('HEAT TEMPLATE', 'CUSTOM TEMPLATE')):
        if a_name in caps and b_name in caps:
            gaps.append(caps[b_name]['y']
                        - caps[a_name]['y'])
    check('UI %s anno row spacing measured live, '
          'no overlap' % tag,
          len(gaps) == 2 and all(g > 40 for g in gaps),
          gaps)
    named_gaps = []
    for a_name, b_name in (
            ('FAN TEMPLATE', 'HEAT TEMPLATE'),
            ('HEAT TEMPLATE', 'CUSTOM TEMPLATE')):
        if a_name in caps and b_name in caps:
            cap = caps[a_name]
            cands = sorted(
                loc.get('inputs', []),
                key=lambda i: abs(i['y'] - cap['y'])
                + abs(i['x'] - cap['x']))
            if cands:
                named_gaps.append(
                    cands[0]['y']
                    - (cap['y'] + cap['h']))
    check('UI %s named gaps caption to input '
          'within spacing tokens' % tag,
          len(named_gaps) == 2
          and all(4 <= g <= 32 for g in named_gaps),
          named_gaps)
    print('GEOMETRY %s row_gaps=%s max_off=%s sw=%s'
          % (tag, [round(g, 1) for g in gaps],
             round(max([o['off'] for o in offs]
                       or [0]), 2), loc.get('sw')))


def ui_roast_detail(pw, width, theme):
    tag = 'roast/detail %d %s' % (width,
                                  theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme),
                  (R + 'BtLabel', 'Probe'),
                  (R + 'FanAnnoShow', True),
                  (C + 'ChargeG', 200.0),
                  (C + 'OutG', 170.0)])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    dloc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE, wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(2000)
        pg.screenshot(
            path=SHOTS + '/r107-roast-%d-%s.png'
            % (width, theme.lower()), full_page=True)
        P.write_tags([(R + 'BtLabel', 'BeanX')])
        pg.wait_for_timeout(3000)
        pg.screenshot(
            path=SHOTS + '/r107-roast-live-%d-%s.png'
            % (width, theme.lower()), full_page=True)
        loc = pg.evaluate(GEO_JS)
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        pg.screenshot(
            path=SHOTS + '/r107-detail-anno-%d-%s.png'
            % (width, theme.lower()), full_page=True)
        dloc = pg.evaluate(GEO_JS)
    finally:
        browser.close()
        targeted_recover()
    check('HUNT-905 UI %s roast live rename, '
          'detail renders, fits width' % tag,
          'BEANX' in loc.get('text', '').upper()
          and loc.get('sw', 9999) <= width + 1
          and dloc.get('sw', 9999) <= width + 1,
          (loc.get('sw'), dloc.get('sw')))
    check('HUNT-906 UI %s detail calculator '
          'readouts render' % tag,
          '7.0548' in dloc.get('text', '')
          or '285.71' in dloc.get('text', ''),
          dloc.get('text', '')[:400])


def restore_checks():
    targeted_recover()
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [R + 'BtLabel', R + 'BtAxisMinF',
             R + 'BtAxisMaxF', B + 'State',
             B + 'BatchNumber', B + 'SimSeeking',
             R + 'PlaybackTriggerMode']
    vals = dict(zip(paths, R81.read_tags(paths)))
    anno = dict(zip(
        [n for n, _v in ANNO_DEFAULTS],
        R81.read_tags([R + n for n, _v
                       in ANNO_DEFAULTS])))
    calc = dict(zip(
        [n for n, _v in CALC_DEFAULTS],
        R81.read_tags([C + n for n, _v
                       in CALC_DEFAULTS])))
    press = R81.read_tags(
        [R + 'PressSlots/Slot%02d' % i
         for i in range(16)])
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    check('restore: batches 1042-1048, 0 events, '
          'Idle 1042, BtLabel BT axis 150/520, '
          'anno and calc defaults, PressSlots '
          'empty, customs unnamed',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
          == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[R + 'BtLabel'] == 'BT'
          and vals[R + 'BtAxisMinF'] == 150.0
          and vals[R + 'BtAxisMaxF'] == 520.0
          and vals[B + 'SimSeeking'] is False
          and vals[R + 'PlaybackTriggerMode']
          == 'Time'
          and all(v in ('', None) for v in customs)
          and all(v in ('', None) for v in press)
          and all(anno[n] == v
                  for n, v in ANNO_DEFAULTS)
          and all(calc[n] == v
                  for n, v in CALC_DEFAULTS),
          (counts, nums, vals, anno, calc))


def main():
    static_checks()
    R81.probe_setup()
    try:
        feature_checks()
        fixer_checks()
        detail_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark', True)
            ui_roast_detail(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light', False)
            ui_roast_detail(pw, 320, 'Light')
        restore_checks()
    finally:
        R81.probe_teardown()
    print('R107 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
