#!/usr/bin/env python3
"""Round 105 verification. Features HUNT-878
playback ramp with lookahead (guidance text only,
Fan/Heat never written) and HUNT-879 AUC LCD delta
mode. Fixes HUNT-880 to 889: bit() bigint cap,
plotter notes wired to the editor with no-line
slots hiding, AUCvalue/AUCbase/AUCtarget and
detail E1/E2 producer wiring, duplicate-time ghost
dedupe last-wins, Time alarm export threshold note,
fc_delta magnitude guard, editor 300 cap refusal
plus backup raw cap, chained comparisons and
function arity, hidden compare slot offset caption,
$# comment shape and backup restore detail
restage. Targeted lab restore (R95.restore_lab
hung in R83.recover during the builder phase)."""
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
import verify_r94_freshhunt as R94  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
SHOTS = LAB + '/r105-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
PLOT_TAG = R + 'PlotterEquationsJson'
LIVE_STATE = R + 'PlotterLiveStateJson'
DETAIL_STATE = R + 'PlotterDetailStateJson'
LOOK = R + 'PlaybackRampLookaheadSec'


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def targeted_recover():
    """Reset workspace and remove test rows without
    R83.recover (builder hang flag); every probe
    carries an explicit timeout."""
    try:
        probe(FAKE + "rc.reset_batch()\n"
              "rc.clear_background()\nRESULT = 1\n",
              timeout=60)
    except Exception as exc:
        print('targeted recover probe:', exc)
    R83.cleanup83()
    P.write_tags([
        (PLOT_TAG, '[]'), (LIVE_STATE, '{}'),
        (DETAIL_STATE, '{}'),
        (R + 'PlaybackRampFan', False),
        (R + 'PlaybackRampHeat', False),
        (LOOK, 0), (R + 'AucLcdDelta', False),
        (R + 'AucDeltaText', '--'),
        (R + 'PlaybackTriggerMode', 'Time'),
        (R + 'AlarmSetsJson', '[]'),
        (R + 'ShowGhostRor', True),
        (R + 'ShowPhaseBands', True),
        (R + 'ShowTimeGuide', True),
        (R + 'PlaybackAidFan', True),
        (R + 'PlaybackAidHeat', True),
        (R + 'PlaybackAidDrop', True),
        (R + 'AppSettings/ThemeMode', 'System'),
        (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5)]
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
    check('HUNT-878/879 static: ramp and AUC delta '
          'in builder, generated core and setup',
          all(n in core for n in (
              'HUNT-878', 'HUNT-879',
              'playback_ramp_target',
              'PlaybackRampLookaheadSec',
              'AucLcdDelta', 'AucDeltaText'))
          and all(n in setup for n in (
              'PlaybackRampFan', 'PlaybackRampHeat',
              'PlaybackRampLookaheadSec',
              'AucLcdDelta', 'AucDeltaText')))
    check('HUNT-880 to 889 static: fixer markers',
          all(('HUNT-%d' % n) in core
              for n in (880, 881, 882, 883, 886,
                        887, 889))
          and all(('HUNT-%d' % n) in batches
                  for n in (882, 883, 885, 886,
                            888, 889))
          and 'HUNT-884' in artisan
          and 'PlotterLiveStateJson' in setup
          and 'PlotterDetailStateJson' in setup)
    roast = json.load(open(VIEWS + '/RoastPage'
                           '/view.json'))
    detail = json.load(open(VIEWS + '/BatchDetail'
                            '/view.json'))
    rcharts = find_all(roast['root'], 'RoastChart')
    dcharts = [find_all(detail['root'], n) for n in
               ('DetailChart', 'DetailChartPhone')]
    rtext = json.dumps(rcharts)
    dtext = json.dumps([c for group in dcharts
                        for c in group])
    btns = [find_all(detail['root'], n) for n in
            ('PlotterPlotButton',
             'PlotterClearButton')]
    check('HUNT-881 static: series visibility binds '
          'per-chart state tags, editor buttons '
          'native',
          'PlotterLiveStateJson' in rtext
          and 'PlotterDetailStateJson' in dtext
          and 'plotter_series_visible' in rtext
          and all(len(b) == 1 and b[0]['type']
                  == 'ia.input.button' for b in btns)
          and 'A slot with no line names why below'
          in json.dumps(detail))
    R81.scratch_build_check()


PURE = FAKE + """
import roastery.artisan as ra
res = {}
times = [float(t) for t in range(0, 541, 60)]
bt = [200, 180, 190, 220, 260, 300, 340, 380,
      410, 430]
ror = [None, None, 10, 20, 25, 22, 18, 15, 12, 10]

def one(eq, **kw):
    drawn, notes = rc.plotter_series(
        [eq], times, bt, ror, **kw)
    return drawn[0], notes

# HUNT-878/879 pure shapes (builder checks)
res['from'] = rc.build_background_events(
    [(0, 5, 9, 200.0), (100, 5, 9, 300.0),
     (200, 7, 9, 350.0), (300, 7, 6, 380.0),
     (400, 8, 6, 400.0)], 500, 415.0)
res['tgt'] = [
    rc.playback_ramp_target(
        (100.0, 5, 300.0), 200.0, 7, 350.0,
        False, 140, None, 10),
    rc.playback_ramp_target(
        (100.0, 5, 300.0), 200.0, 7, 350.0,
        False, 195, None, 10),
    rc.playback_ramp_target(
        (100.0, 5, 300.0), 200.0, 7, 350.0,
        True, 0, 325.0, 10),
    rc.playback_ramp_target(
        (100.0, 5, 350.0), 200.0, 7, 300.0,
        True, 0, 325.0, 10)]
res['ramp_text'] = [
    rc.playback_ramp_text('Fan', 7, 6.0,
                          'In 20s: '),
    rc.playback_ramp_text('Heat', 6, 5.97,
                          'In 3F: ')]
spec = dict((r[0], r[1])
            for r in rc.SETTINGS_BACKUP_SPEC)
res['spec'] = [spec.get(k) for k in (
    'PlaybackRampFan', 'PlaybackRampHeat',
    'PlaybackRampLookaheadSec', 'AucLcdDelta')]
try:
    rc.validate_backup_settings(
        {'PlaybackRampLookaheadSec': 99})
    res['bad_look'] = 'accepted'
except ValueError:
    res['bad_look'] = 'refused'
ghost = [[0, 200.0], [100, 300.0], [200, 350.0],
         [300, 380.0]]
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON],
    [system.util.jsonEncode(ghost)])
g = rc.auc_between(rc.background_points(), 0, 212.0)
res['auc_delta'] = [
    rc.auc_delta_text(g + 25.4, 0, 212.0, 300),
    rc.auc_delta_text(g - 3.6, 0, 212.0, 300),
    rc.auc_delta_text(g, 0, 212.0, 400),
    rc.auc_delta_text(g, None, 212.0, 300)]

# HUNT-880 bit and friends
res['bit_huge'] = one('bit(999999999,1)')
res['bit_ok'] = one('bit(1,2) + bit(0,1)')
res['bit_neg'] = one('bit(-1,1)')
res['round_huge'] = one('round(Y2, 999999999)')
res['pow_huge'] = one('pow(10, 400)')

# HUNT-881 notes for every all-missing shape
res['notes'] = {}
for eq in ('Y1', 'AUCvalue', 'B2', 'P9', 'P1',
           '1/0', '2000000', '1e999', 'None',
           'bDRY', 'E1', 'sqrt(-1)'):
    res['notes'][eq] = one(eq)
res['cap_partial'] = one('t * 10000')
eqs = ['Y1', 'Y2', '$Y2', '#Y2']
state = {'eq': eqs,
         'drawn': [False, True, False, False,
                   False, False, False, False,
                   False],
         'notes': ['P1: Y1 not available on this '
                   'roaster (single probe)']}
res['status_state'] = rc.plotter_status_text(
    eqs, state)
res['visible_state'] = [
    rc.plotter_series_visible(
        system.util.jsonEncode(state), i, 'detail')
    for i in range(1, 5)]
res['visible_legacy'] = [
    rc.plotter_series_visible(
        system.util.jsonEncode(eqs), i)
    for i in range(1, 5)]

# HUNT-882 scalar wiring shape (producers live)
res['auc_scalars'] = one(
    'AUCvalue + AUCbase + AUCtarget',
    scalars={'AUCvalue': 100.0,
             'AUCbase': 200.0,
             'AUCtarget': 300.0})[0][0]
res['e_levels'] = rc.plotter_series(
    ['E1', 'E2'], times, bt, ror,
    fan=[7] * 10, heat=[3] * 10)[0]

# HUNT-883 duplicate ghost dedupe
raw = '[[300,500],[0,300],[300,100],[600,400]]'
raw2 = '[[300,100],[600,400],[0,300],[300,500]]'
res['bg_pairs'] = [rc._bg_pairs(raw),
                   rc._bg_pairs(raw2)]
res['interp_dup'] = [
    rc.interp_covered(rc._bg_pairs(raw), 300),
    rc.interp_covered(rc._bg_pairs(raw2), 300),
    rc.interp_at(rc._bg_pairs(raw), 300)]
res['b2_dup'] = rc.plotter_series(
    ['B2'], [300.0], [305.0], [10.0],
    ghost_bt=[(0, 300), (300, 100), (300, 500),
              (600, 400)])[0][0]
doc = {'events': {
    'dryEnd': {'t': 240, 'tempF': 300},
    'fcStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}}}
pts = [(float(t), 200 + 0.35 * t)
       for t in range(0, 631, 10)]
rors = [(float(t), 21.0) for t in range(0, 631, 10)]
ghost_dup = [(float(t), 200 + 0.35 * t)
             for t in range(0, 631, 10)]
ghost_dup = ghost_dup + [(300.0, 100.0),
                         (300.0, 305.0)]
r1 = rb.segment_analysis(
    doc, pts, rors, 'ghost',
    ghost_points=ghost_dup,
    ghost_rors=[(float(t), 21.0)
                for t in range(0, 631, 10)])
r2 = rb.segment_analysis(
    doc, pts, rors, 'ghost',
    ghost_points=rc.dedupe_pairs(ghost_dup),
    ghost_rors=[(float(t), 21.0)
                for t in range(0, 631, 10)])
res['seg_ghost_dup'] = [r1['summary'],
                        r2['summary'],
                        r1['rmseBt']]

# HUNT-884 time alarm export note
def alarm(name, value, guard='FC Start',
           offset=60, source='Time', cond='>='):
    return {'name': name, 'enabled': True,
            'guard': guard, 'offsetSec': offset,
            'source': source, 'cond': cond,
            'value': float(value),
            'message': name, 'action': 'Banner'}
timed = alarm('Timed', 420)
out = ra.alarms_to_profile([timed], 'F')
res['alarm_timed'] = [
    out['alarmoffset'], out['alarmtemperature'],
    ra.alarms_to_profile_note([timed]),
    ra.alarms_to_profile_note(
        [alarm('ChargeTimed', 420,
               guard='Charge')]),
    ra.alarms_to_profile_note(
        [alarm('UnderOffset', 30)])]
guard = {'name': 'Guard', 'enabled': True,
         'guard': 'Charge', 'offsetSec': 0,
         'source': 'BT', 'cond': '>=',
         'value': 300.0, 'message': 'Guard',
         'action': 'Banner'}
rel = alarm('RelTimed', 120, guard='Charge',
            offset=30)
rel['guardAlarmKey'] = rc._alarm_guard_ref(guard)
rel['guardAlarmName'] = 'Guard'
rel['guardAlarmRel'] = True
res['alarm_rel'] = ra.alarms_to_profile_note(
    [guard, rel])

# HUNT-885 fc delta magnitude
huge_rors = [(float(t), 1e308)
             for t in range(0, 631, 10)]
r = rb.segment_analysis(doc, pts, huge_rors, 'x1')
res['fc_huge'] = [r['summary'], r['fcDelta']]

# HUNT-886 backup raw cap with escaped quotes
nine = ['"' * 300] * 9
text = system.util.jsonEncode(nine)
try:
    rc._validate_plotter_text(text)
    res['validate_quotes'] = 'accepted'
except Exception:
    res['validate_quotes'] = 'refused'
res['sanitize_quotes'] = rc._sanitize_backup_value(
    'plotter', None, None, text)[0]
res['quote_len'] = len(text)

# HUNT-887 chains and arity
res['chain'] = [
    one('3 > 2 > 1')[0][0],
    one('1 < 2 < 3')[0][0],
    one('300 < Y2 < 400')[0][0],
    one('300 < Y2 < 400')[0][7],
    one('400 > Y2 > 300')[0][7]]
res['arity'] = [rc.plotter_equation_error(e)
                for e in ('sin(1,2)', 'pow(2,3,4)',
                          'log(100,10,2)',
                          'abs(Y2,2)', 'min()',
                          'sin()', 'pow(2)',
                          'exp()', 'min(Y2,300)',
                          'log(100,10)',
                          'round(Y2,1)')]

# HUNT-889 $# and index notes
res['dollar_hash'] = [
    rc.plotter_equation_error('$#Y2'),
    rc.plotter_equation_error('$ #Y2'),
    rc.plotter_status_text(['$#Y2']),
    rc.plotter_series(['$#Y2', 'Y2'], times, bt,
                      ror)[0][0][0]]
res['b_index'] = one(
    'b{0}', ghost_bt=[(10.0, 200.0),
                      (600.0, 410.0)])
res['bad_index'] = [one('E1{0}'),
                    one('k{0}'),
                    one('FAN{2}')]
RESULT = res
"""


def pure_checks():
    out = probe(PURE, timeout=120)
    evs = out['from']
    check('HUNT-878 pure: staged from levels, ramp '
          'targets, text honesty',
          [(e['kind'], e['level'], e.get('from'))
           for e in evs] == [
               ('Fan', 7, 5), ('Heat', 6, 9),
               ('Fan', 8, 7), ('Drop', None, None)]
          and abs(out['tgt'][0] - 6.0) < 1e-9
          and out['tgt'][1] == 7
          and abs(out['tgt'][2] - 6.0) < 1e-9
          and out['tgt'][3] is None
          and out['ramp_text'] == [
              'In 20s: Fan ramp 6.0 to 7',
              'In 3F: Heat ramp 5.9 to 6'], out)
    check('HUNT-878/879 pure: backup spec, '
          'lookahead range, AUC delta signed and '
          'covered rule',
          out['spec'] == ['bool', 'bool', 'int',
                          'bool']
          and out['bad_look'] == 'refused'
          and out['auc_delta'] == ['+25', '-4',
                                   '--', '--'], out)
    check('HUNT-880 pure: bit huge index gaps with '
          'note, normal bit, round digits clamp, '
          'pow overflow gaps',
          all(v is None for v in out['bit_huge'][0])
          and out['bit_huge'][1]
          and out['bit_ok'][0][0] == 2.0
          and all(v is None for v in out['bit_neg'][0])
          and out['round_huge'][0][0] == 200.0
          and all(v is None
                  for v in out['pow_huge'][0]), out)
    notes = out['notes']
    check('HUNT-881 pure: unavailable and '
          'all-missing slots name themselves',
          'Y1 not available' in notes['Y1'][1][0]
          and 'AUCvalue is not available'
          in notes['AUCvalue'][1][0]
          and 'B2 needs a staged ghost'
          in notes['B2'][1][0]
          and 'not an earlier slot'
          in notes['P9'][1][0]
          and 'not an earlier slot'
          in notes['P1'][1][0]
          and 'no value at any sample'
          in notes['1/0'][1][0]
          and '1000000 cap' in notes['2000000'][1][0]
          and '1000000 cap' in notes['1e999'][1][0]
          and 'None reads missing'
          in notes['None'][1][0]
          # Pin moved round 113: HUNT-984 wired
          # ghost event times, so an unstaged
          # bDRY draws -1 flat and names itself
          # absent, not 'not wired' and missing.
          and 'bDRY reads -1 (no staged ghost '
              'event)' in notes['bDRY'][1][0]
          and all(v == -1.0
                  for v in notes['bDRY'][0])
          and 'no fan levels' in notes['E1'][1][0]
          and 'no value at any sample'
          in notes['sqrt(-1)'][1][0], notes)
    check('HUNT-881 pure: cap partial gaps named, '
          'status no-line, visibility hides '
          'no-point slot, legacy shape stands',
          '1000000 cap' in out['cap_partial'][1][0]
          and out['cap_partial'][0][0] == 0.0
          and 'P1 no line: Y1 not available'
          in out['status_state']
          and 'P1 draws' not in out['status_state']
          and 'P2 draws' in out['status_state']
          and 'P3 hidden' in out['status_state']
          and 'P4 commented out'
          in out['status_state']
          and out['visible_state'] == [
              False, True, False, False]
          and out['visible_legacy'] == [
              True, True, False, False], out)
    check('HUNT-882 pure: AUC scalars and E levels '
          'evaluate when supplied',
          out['auc_scalars'] == 600.0
          and out['e_levels'][0][0] == 7.0
          and out['e_levels'][1][0] == 3.0, out)
    check('HUNT-883 pure: duplicate ghost times '
          'dedupe last-wins at decode, interp, '
          'plotter B2 and segment ghost',
          out['bg_pairs'][0] == [[0.0, 300.0],
                                 [300.0, 100.0],
                                 [600.0, 400.0]]
          and out['bg_pairs'][1] == [[0.0, 300.0],
                                     [300.0, 500.0],
                                     [600.0, 400.0]]
          and out['interp_dup'] == [100.0, 500.0,
                                    100.0]
          and out['b2_dup'] == [500.0]
          and out['seg_ghost_dup'][0]
          == out['seg_ghost_dup'][1]
          and out['seg_ghost_dup'][2] == 0.0, out)
    check('HUNT-884 pure: Time threshold behind '
          'event guard named in export note, '
          'charge and under-offset silent, '
          'relative shape named',
          out['alarm_timed'][0] == [60]
          and out['alarm_timed'][1] == [0.0]
          and 'Timed' in out['alarm_timed'][2]
          and 'threshold does not survive'
          in out['alarm_timed'][2]
          and out['alarm_timed'][3] == ''
          and out['alarm_timed'][4] == ''
          # Pin moved round 113: HUNT-918 made
          # a relative Time >= export lossless,
          # so RelTimed names no loss note.
          and out['alarm_rel'] == '', out)
    check('HUNT-885 pure: huge RoR FC delta dashes, '
          'no astronomical print',
          out['fc_huge'][1] is None
          and 'RoR at FC delta'
          not in out['fc_huge'][0]
          and len(out['fc_huge'][0]) < 300, out)
    check('HUNT-886 pure: nine 300-char quote '
          'equations validate and survive backup '
          'sanitize',
          out['validate_quotes'] == 'accepted'
          and out['sanitize_quotes'] is True
          and out['quote_len'] > 2772, out)
    check('HUNT-887 pure: chained comparisons '
          'Python semantics, arity refuses by name',
          out['chain'] == [1.0, 1.0, 0.0, 1.0, 1.0]
          and all(e and 'takes' in e
                  for e in out['arity'][:8])
          and out['arity'][8:] == [None, None,
                                   None], out)
    check('HUNT-889 pure: $# hidden comment, b{0} '
          'draws without false note, E1{}/k{}/'
          'FAN{} index named',
          out['dollar_hash'][0] is None
          and out['dollar_hash'][1] is None
          and 'hidden, commented out'
          in out['dollar_hash'][2]
          and out['dollar_hash'][3] is None
          and out['b_index'][0][0] == 10.0
          and out['b_index'][1] == []
          and all('indexed access is not '
                  'supported' in item[1][0]
                  for item in out['bad_index']), out)


LIVE = FAKE + """
res = {}
# Detail producer wiring: AUC + E1/E2 + state
system.tag.writeBlocking([rc.PLOTTER_TAG], [
    system.util.jsonEncode(
        ['AUCvalue', 'AUCbase', 'AUCtarget',
         'E1', 'E2', 'Y1', '', '', ''])])
rb.stage_detail(8891)
ds = system.tag.readBlocking([rb.DETAIL_DS])[0].value
res['detail_cols'] = list(ds.columnNames)
vals = {}
for col in ('plot1', 'plot2', 'plot3', 'plot4',
            'plot5', 'plot6'):
    vals[col] = [ds.getValueAt(r, col)
                 for r in range(ds.rowCount)
                 if ds.getValueAt(r, col) is not None][:1]
res['detail_vals'] = vals
res['detail_state'] = rc.plotter_read_state(
    'detail')
res['detail_status'] = rc.plotter_status_text(
    rc.plotter_equations(),
    rc.plotter_read_state('detail'))
# Live producer wiring: AUCvalue from AucLiveFMin
rc.write_members([('AucLiveFMin', 555.0),
                  ('State', 'Idle')])
now = system.date.now()
rc.clear_curve_samples()
for t, bt in ((0, 200.0), (60, 230.0),
              (120, 260.0)):
    rc.append_curve_sample(t, now, bt, 20.0, 6, 4)
system.tag.writeBlocking([rc.PLOTTER_TAG], [
    system.util.jsonEncode(
        ['AUCvalue', 'E1', 'Y1', '', '', '', '',
         '', ''])])
rc.build_live_curve()
lds = system.tag.readBlocking([rc.LIVE_DS])[0].value
res['live_cols'] = list(lds.columnNames)
res['live_vals'] = dict(
    (col, [lds.getValueAt(r, col)
           for r in range(lds.rowCount)
           if lds.getValueAt(r, col) is not None][:1])
    for col in ('plot1', 'plot2', 'plot3'))
res['live_state'] = rc.plotter_read_state('live')
rc.clear_curve_samples()
rc.write_members([('AucLiveFMin', 0.0)])
# Editor submit refusal: over cap and NUL
system.tag.writeBlocking([rc.PLOTTER_TAG], [
    system.util.jsonEncode(['Y2'] + [''] * 8)])
s = mk()
for i in range(1, 10):
    setattr(s.view.custom, 'plotEq%d' % i, '')
s.view.custom.plotEq1 = 'Y2' + '+1' * 200
rb.plotter_submit(s)
res['submit_long'] = [
    s.view.custom.plotNote,
    rc.plotter_equations()[0],
    len(s.view.custom.plotEq1)]
s.view.custom.plotEq1 = 'Y2' + unichr(0)
rb.plotter_submit(s)
res['submit_nul'] = [s.view.custom.plotNote,
                     rc.plotter_equations()[0]]
s.view.custom.plotEq1 = 'Y2 - 10'
rb.plotter_submit(s)
res['submit_ok'] = [s.view.custom.plotNote,
                    rc.plotter_equations()[0]]
# Compare hidden offset caption
rows, cap_shown, _refs, _info = rb.compare_dataset(
    [('A', 8891), ('B', 8892)],
    offsets={'A': 0, 'B': 30, 'C': 0})
rows, cap_hidden, _refs, _info = rb.compare_dataset(
    [('A', 8891), ('B', 8892)],
    offsets={'A': 0, 'B': 30, 'C': 0},
    hidden_slots=['B'])
res['compare_caps'] = [cap_shown, cap_hidden]
# Backup restore restages detail plot columns
system.tag.writeBlocking([rc.PLOTTER_TAG], [
    system.util.jsonEncode(['Y2 - 10'] + [''] * 8)])
rb.stage_detail(8891)
fn, text = rb.build_backup_text()
bundle = system.util.jsonDecode(text)
bundle['settings']['PlotterEquationsJson'] = \\
    system.util.jsonEncode(['Y2 - 20'] + [''] * 8)
counts, msg = rb.restore_backup_text(
    system.util.jsonEncode(bundle))
ds = system.tag.readBlocking([rb.DETAIL_DS])[0].value
res['restore'] = [
    counts.get('settingsApplied'),
    rc.plotter_equations()[0],
    [ds.getValueAt(r, 'plot1')
     for r in range(ds.rowCount)
     if ds.getValueAt(r, 'plot1') is not None][:1],
    rc.plotter_read_state('detail').get('eq')]
RESULT = res
"""


def live_checks():
    targeted_recover()
    doc = R83.curve_doc(8891, 'R105 Detail', 0)
    R83.curve_doc(8892, 'R105 Compare', 5)
    # Stored levels plus document AUC basis.
    P.psql('UPDATE batch_series SET fan_level = 7, '
           'heat_level = 3 WHERE batch_number = 8891')
    doc['auc'] = 1234.0
    doc['aucDetail'] = {'valueFMin': 1234.0,
                        'baseF': 212.0,
                        'targetFMin': 999.0}
    R83.insert_doc(8891, 'R105 Detail', doc)
    out = probe(LIVE, timeout=180)
    check('HUNT-882 live: detail AUCvalue/base/'
          'target and E1/E2 wired, Y1 no line in '
          'state and status, DetailDS 19 cols '
          '(HUNT-1011 auc pair)',
          len(out['detail_cols']) == 19
          and out['detail_vals']['plot1'] == [1234.0]
          and out['detail_vals']['plot2'] == [212.0]
          and out['detail_vals']['plot3'] == [999.0]
          and out['detail_vals']['plot4'] == [7.0]
          and out['detail_vals']['plot5'] == [3.0]
          and out['detail_vals']['plot6'] == []
          and out['detail_state']['drawn'][:6]
          == [True, True, True, True, True, False]
          and 'P6 no line: Y1 not available'
          in out['detail_status'], out)
    check('HUNT-881/882 live: live AUCvalue and E1 '
          'wired, Y1 hidden by state, LiveCurveDS '
          '32 cols (HUNT-1011 auc pair)',
          len(out['live_cols']) == 32
          and out['live_vals']['plot1'] == [555.0]
          and out['live_vals']['plot2'] == [6.0]
          and out['live_vals']['plot3'] == []
          and out['live_state']['drawn'][:3]
          == [True, True, False], out)
    check('HUNT-886 live: editor refuses over-cap '
          'and NUL by name, nothing saves, typed '
          'text stays, valid submit saves',
          'Not saved: P1 is 402 characters'
          in out['submit_long'][0]
          and out['submit_long'][1] == 'Y2'
          and out['submit_long'][2] == 402
          and 'NUL' in out['submit_nul'][0]
          and out['submit_nul'][1] == 'Y2'
          and out['submit_ok'][1] == 'Y2 - 10', out)
    check('HUNT-888 live: hidden compare slot '
          'claims no BT offset, shown slot does',
          'BT offset B +30F' in out['compare_caps'][0]
          and 'BT offset' not in
          out['compare_caps'][1], out)
    check('HUNT-889 live: backup restore restages '
          'detail plot columns and state',
          out['restore'][1] == 'Y2 - 20'
          and out['restore'][2]
          and 175.0 < out['restore'][2][0] < 190.0
          and out['restore'][3][0] == 'Y2 - 20', out)
    targeted_recover()


def playback_checks():
    members = ['State', 'PlaybackEnabled',
               'PlaybackText', 'PlaybackActive',
               '_PlaybackFiredJson',
               'TurningPointElapsedSec', 'FanLevel',
               'HeatLevel']
    base = dict(zip(members, R81.read_tags(
        [B + m for m in members])))
    roots = ['BackgroundEventsJson',
             'BackgroundCurveJson',
             'PlaybackTriggerMode', 'PlaybackAidFan',
             'PlaybackAidHeat', 'PlaybackAidDrop',
             'PlaybackRampFan', 'PlaybackRampHeat',
             'PlaybackRampLookaheadSec', 'AucLcdDelta',
             'AucDeltaText']
    rbase = dict(zip(roots, R81.read_tags(
        [R + r for r in roots])))
    events = [
        {'t': 200.0, 'kind': 'Fan', 'level': 7,
         'from': 5, 'bt': 350.0},
        {'t': 300.0, 'kind': 'Heat', 'level': 6,
         'from': 9, 'bt': 380.0},
        {'t': 400.0, 'kind': 'Drop', 'level': None,
         'bt': 410.0}]
    try:
        P.write_tags([
            (R + 'BackgroundEventsJson',
             json.dumps(events)),
            (R + 'PlaybackRampFan', True),
            (R + 'PlaybackRampHeat', False),
            (LOOK, 10),
            (R + 'PlaybackTriggerMode', 'Time'),
            (B + 'PlaybackEnabled', True),
            (B + 'State', 'Roasting'),
            (B + 'TurningPointElapsedSec', 60),
            (B + '_PlaybackFiredJson', ''),
            (B + 'PlaybackText', ''),
            (B + 'PlaybackActive', False)])

        def ev(elapsed, temp=320.0):
            return probe(
                "import roastery.core as rc\n"
                "rc.evaluate_playback(%r, %r)\n"
                "v = rc.read_members("
                "['PlaybackText', 'FanLevel',"
                " 'HeatLevel'])\n"
                "RESULT = [v['PlaybackText'],"
                " v['FanLevel'], v['HeatLevel']]\n"
                % (temp, elapsed), timeout=60)

        t = ev(165)
        check('HUNT-878 live: ramp line in widened '
              'window', t[0].startswith(
                  'In 35s: Fan ramp ')
              and t[0].endswith(' to 7'), t)
        t = ev(175)
        check('HUNT-878 live: glide target',
              t[0] == 'In 25s: Fan ramp 6.9 to 7', t)
        t = ev(195)
        check('HUNT-878 live: hold step warning',
              t[0] == 'In 5s: Fan 7', t)
        t = ev(200)
        check('HUNT-878 live: due prompt, levels '
              'untouched',
              t[0] == 'Background: Fan 7'
              and t[1] == base['FanLevel']
              and t[2] == base['HeatLevel'], t)
        probe("import roastery.core as rc\n"
              "rc.dismiss_prompt()\nRESULT = 1\n",
              timeout=60)
        t = ev(285)
        check('HUNT-878 live: ramp-off kind step '
              'warning', t[0] == 'In 15s: Heat 6', t)
        # BT mode ramp between events
        events2 = [
            {'t': 100.0, 'kind': 'Fan', 'level': 6,
             'from': 5, 'bt': 300.0},
            {'t': 200.0, 'kind': 'Fan', 'level': 8,
             'from': 6, 'bt': 350.0}]
        P.write_tags([
            (R + 'BackgroundEventsJson',
             json.dumps(events2)),
            (R + 'PlaybackTriggerMode', 'BT'),
            (B + '_PlaybackFiredJson', ''),
            (B + 'PlaybackText', ''),
            (B + 'PlaybackActive', False)])
        t = ev(150, temp=300.0)
        check('HUNT-878 live: BT first event due',
              t[0] == 'Background: Fan 6', t)
        probe("import roastery.core as rc\n"
              "rc.dismiss_prompt()\nRESULT = 1\n",
              timeout=60)
        t = ev(180, temp=340.0)
        check('HUNT-878 live: BT ramp line',
              t[0] == 'In 10F: Fan ramp 7.6 to 8', t)
    finally:
        P.write_tags(
            [(R + k, v) for k, v in rbase.items()
             if v is not None]
            + [(B + k, v) for k, v in base.items()
               if v is not None])
        targeted_recover()


LOCATE_JS = """() => {
  const caps = {};
  for (const e of document.querySelectorAll('*')) {
    const t = (e.innerText || '').trim();
    const want = {'FAN RAMP':'Fan ramp',
      'HEAT RAMP':'Heat ramp',
      'RAMP LOOKAHEAD':'Ramp lookahead',
      'LCD DELTA VS GHOST':'LCD delta vs ghost',
      'FAN WARNING':'Fan warning'};
    if (want[t] && e.children.length === 0) {
      const r = e.getBoundingClientRect();
      if (r.width > 0) caps[want[t]] =
        {x: r.x, y: r.y, w: r.width, h: r.height};
    }
  }
  const btns = [];
  for (const b of document.querySelectorAll('button')) {
    const r = b.getBoundingClientRect();
    if (r.width > 0 && r.height > 0)
      btns.push({t: (b.innerText || '').trim(),
                 x: r.x, y: r.y, w: r.width,
                 h: r.height});
  }
  return {caps: caps, btns: btns,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 80000)};
}"""

DETAIL_JS = """() => {
  let note = null, plot = null, card = null;
  for (const e of document.querySelectorAll('*')) {
    const t = (e.innerText || '').trim();
    const r = e.getBoundingClientRect();
    if (r.width === 0) continue;
    if (!note && t.includes('P1 no line')
        && e.children.length === 0)
      note = {x: r.x, y: r.y, w: r.width,
              h: r.height, t: t.slice(0, 200)};
    if (!card && t === 'MATH PLOTTER'
        && e.children.length === 0)
      card = {x: r.x, y: r.y, h: r.height};
  }
  for (const b of document.querySelectorAll('button')) {
    if ((b.innerText || '').trim() === 'Plot') {
      const r = b.getBoundingClientRect();
      if (r.width > 0)
        plot = {x: r.x, y: r.y, w: r.width,
                h: r.height};
    }
  }
  return {note: note, plot: plot, card: card,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 80000)};
}"""


def ui_settings(pw, width, theme):
    tag = 'settings %d %s' % (width, theme.lower())
    P.write_tags([(R + 'AppSettings/ThemeMode', theme),
                  (LOOK, 0)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    g = {'offs': [], 'sw': 9999}
    clicked = False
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
        pg.evaluate("""() => {
          for (const e of document.querySelectorAll('*')) {
            if ((e.innerText || '').trim() === 'FAN RAMP'
                && e.children.length === 0) {
              e.scrollIntoView({block: 'center'});
              break; } } }""")
        pg.wait_for_timeout(1200)
        loc = pg.evaluate(LOCATE_JS)
        cap = loc['caps'].get('Ramp lookahead')
        if cap:
            plus = [b for b in loc['btns']
                    if b['t'] == '+']
            plus.sort(key=lambda b: abs(b['y'] - cap['y'])
                      + abs(b['x'] - cap['x']))
            if plus:
                b = plus[0]
                pg.mouse.click(b['x'] + b['w'] / 2,
                               b['y'] + b['h'] / 2)
                pg.wait_for_timeout(1500)
                clicked = R81.tag(LOOK) == 5
                loc2 = pg.evaluate(LOCATE_JS)
                cap2 = loc2['caps'].get('Ramp lookahead')
                minus = [x for x in loc2['btns']
                         if x['t'] == '-']
                minus.sort(
                    key=lambda x: abs(x['y'] - cap2['y'])
                    + abs(x['x'] - cap2['x']))
                m = minus[0]
                pg.mouse.click(m['x'] + m['w'] / 2,
                               m['y'] + m['h'] / 2)
                pg.wait_for_timeout(1500)
        g = pg.evaluate(GEO_JS)
        loc = pg.evaluate(LOCATE_JS)
        pg.screenshot(
            path=SHOTS + '/r105-settings-suite-%d-%s.png'
            % (width, theme.lower()), full_page=True)
        cap = loc['caps'].get('Fan ramp')
        if cap:
            clip_y = max(0, min(cap['y'] - 260, 800))
            pg.screenshot(
                path=SHOTS + '/r105-playback-suite-%d-%s.png'
                % (width, theme.lower()),
                clip={'x': 0, 'y': clip_y,
                      'width': width,
                      'height': min(560, 1400 - clip_y)})
    finally:
        browser.close()
        P.write_tags([(R + 'AppSettings/ThemeMode',
                       'System'), (LOOK, 0)])
    caps = loc.get('caps', {})
    check('HUNT-878/879 UI %s: ramp row and delta '
          'toggle render, fits width' % tag,
          all(k in caps for k in (
              'Fan ramp', 'Heat ramp',
              'Ramp lookahead', 'LCD delta vs ghost'))
          and loc.get('sw', 9999) <= width + 1,
          (sorted(caps), loc.get('sw')))
    check('HUNT-878 UI %s: lookahead stepper drives '
          'tag 0 to 5 and back' % tag,
          clicked and R81.tag(LOOK) == 0,
          R81.tag(LOOK))
    offs = g.get('offs', [])
    check('HUNT-878 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])
    gaps = []
    if 'Fan warning' in caps and 'Fan ramp' in caps:
        gaps.append(caps['Fan ramp']['y']
                    - (caps['Fan warning']['y']
                       + caps['Fan warning']['h']))
    check('HUNT-878 UI %s: caption spacing measured '
          'live, positive, no overlap' % tag,
          bool(gaps) and gaps[0] > 4, gaps)


def ui_detail(pw, width, theme):
    tag = 'detail %d %s' % (width, theme.lower())
    targeted_recover()
    R83.curve_doc(8891, 'R105 Detail', 0)
    probe(FAKE + """
rb.stage_detail(8891)
RESULT = 1
""", timeout=60)
    P.write_tags([(R + 'AppSettings/ThemeMode', theme),
                  (PLOT_TAG, '[]')])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    seen = {}
    g = {'offs': [], 'sw': 9999, 'text': ''}
    d = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        inputs = pg.locator(
            'input[type="text"], input:not([type])')
        seen['inputs'] = inputs.count()
        filled = False
        for i in range(inputs.count()):
            ph = inputs.nth(i).get_attribute(
                'placeholder') or ''
            if ph == 'Y2 - B2':
                inputs.nth(i).scroll_into_view_if_needed()
                inputs.nth(i).fill('Y1')
                inputs.nth(i).press('Tab')
                filled = True
                break
        seen['filled'] = filled
        pg.wait_for_timeout(800)
        btns = [b for b in R81._buttons(pg)
                if b['t'] == 'Plot']
        seen['plot_btn'] = len(btns)
        if btns:
            R83._click(pg, btns[0])
            pg.wait_for_timeout(3500)
        g = pg.evaluate(GEO_JS)
        d = pg.evaluate(DETAIL_JS)
        seen['note'] = ('P1 no line' in g['text']
                        and 'Y1 not available'
                        in g['text'])
        seen['card'] = 'MATH PLOTTER' in g['text']
        pg.screenshot(
            path=SHOTS + '/r105-detail-%d-%s.png'
            % (width, theme.lower()), full_page=True)
        btns_all = R81._buttons(pg)
    finally:
        browser.close()
        P.write_tags([(R + 'AppSettings/ThemeMode',
                       'System'), (PLOT_TAG, '[]')])
        targeted_recover()
    check('HUNT-881 UI %s: typed Y1 plots to a '
          'named no-line note, fits width, no dock '
          'overlap' % tag,
          seen.get('card') and seen.get('filled')
          and seen.get('plot_btn') == 1
          and seen.get('note')
          and g['sw'] <= width + 1
          and not R81._overlaps(btns_all),
          (seen, g['sw']))
    note = d.get('note') or {}
    plot = d.get('plot') or {}
    gap = (note.get('y', 0)
           - (plot.get('y', 0) + plot.get('h', 0))) \
        if note and plot else -1
    check('HUNT-881 UI %s: note spacing below Plot '
          'button measured live (gap %s)' % (tag, gap),
          gap > 2 and note.get('h', 0) > 0, d)
    offs = g.get('offs', [])
    check('HUNT-881 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def restore_checks():
    targeted_recover()
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [
        PLOT_TAG, LIVE_STATE, DETAIL_STATE,
        R + 'AlarmSetsJson', R + 'PlaybackTriggerMode',
        R + 'PlaybackRampFan', R + 'PlaybackRampHeat',
        LOOK, R + 'AucLcdDelta', R + 'AucDeltaText',
        R + 'ShowGhostRor', R + 'ShowPhaseBands',
        R + 'ShowTimeGuide', R + 'PlaybackAidFan',
        R + 'PlaybackAidHeat', R + 'PlaybackAidDrop',
        R + 'AppSettings/ThemeMode',
        B + 'State', B + 'BatchNumber']
    vals = dict(zip(paths, R81.read_tags(paths)))
    press = R81.read_tags(
        [R + 'PressSlots/Slot%02d' % i
         for i in range(16)])
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    check('restore: 7 batches 1042-1048, 101 series, '
          '0 events, PressSlots empty, custom '
          'unnamed, defaults, Idle 1042',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
          == '1042,1043,1044,1045,1046,1047,1048'
          and all(v in ('', None) for v in press)
          and all(v in ('', None) for v in customs)
          and vals[PLOT_TAG] == '[]'
          and vals[LIVE_STATE] == '{}'
          and vals[DETAIL_STATE] == '{}'
          and vals[R + 'AlarmSetsJson'] == '[]'
          and vals[R + 'PlaybackTriggerMode'] == 'Time'
          and vals[R + 'PlaybackRampFan'] is False
          and vals[R + 'PlaybackRampHeat'] is False
          and vals[LOOK] == 0
          and vals[R + 'AucLcdDelta'] is False
          and vals[R + 'AucDeltaText'] == '--'
          and vals[R + 'ShowGhostRor'] is True
          and vals[R + 'ShowPhaseBands'] is True
          and vals[R + 'ShowTimeGuide'] is True
          and vals[R + 'PlaybackAidFan'] is True
          and vals[R + 'PlaybackAidHeat'] is True
          and vals[R + 'PlaybackAidDrop'] is True
          and vals[R + 'AppSettings/ThemeMode']
          == 'System'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042,
          (counts, nums, vals))


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        live_checks()
        playback_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark')
            ui_detail(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light')
            ui_detail(pw, 320, 'Light')
        restore_checks()
    finally:
        R81.probe_teardown()
    print('R105 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
