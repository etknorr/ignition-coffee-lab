#!/usr/bin/env python3
"""Round 112 verification. HUNT-984 ghost event
variables bCHARGE to bCOOL wiring (plotter and
channel functions, staged ghost main events,
-1 absent) and HUNT-985 mixed playback trigger
(Artisan replayType 3: decreasing Fan/Heat by
BT, increasing or equal and Drop by time).
Deploy (new tag, project sync, scan), static
guards and scratch build byte identical zero
exclusions, pure doors, live and detail dataset
application with and without a staged ghost,
mixed playback aid/due/ramp, backup strict,
fixer hunts HUNT-986 to 992 (alarm file unicode,
alog loss notes, trailing garbage, backup editor
staging, BOM and surrogate wording, detail junk
times, unreadable alarm entries named),
UI 360 dark and 320 light with spacing measured
live, lab restore. Not the full battery.
"""
import glob
import json
import os
import shutil
import subprocess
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
import verify_r109_freshhunt as R109  # noqa: E402
import verify_r110_freshhunt as R110  # noqa: E402
import verify_r111_freshhunt as R111  # noqa: E402
from api27m import api  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
SHOTS = LAB + '/r112-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R109.FAKE
GEO_JS = R110.GEO_JS


def targeted_recover():
    # Playback checks leave State Roasting; park
    # it Idle first so the recover reset records
    # no Reset press row on batch 1042.
    try:
        P.write_tags([(B + 'State', 'Idle'),
                      (B + 'PlaybackActive', False),
                      (B + 'PlaybackText', '')])
    except Exception:
        pass
    R111.targeted_recover()
    try:
        P.write_tags([(R + 'BackgroundMainEventsJson',
                       '')])
    except Exception as exc:
        print('r112 recover writes:', exc)
    time.sleep(0.4)


def deploy():
    R81.probe_setup()
    st, out = api('GET', '/tags/read',
                  body=json.dumps(
                      {'tags': [R + 'Background'
                                'MainEventsJson']}))
    res = (out.get('results') or [{}])[0] \
        if st == 200 else {}
    q = (res.get('quality') or {}).get('code', 0)
    if st != 200 or q < 0:
        out2 = probe(
            "import system\n"
            "r = system.tag.configure("
            "'[default]Roastery', [{'name': "
            "'BackgroundMainEventsJson', 'tagType': "
            "'AtomicTag', 'valueSource': 'memory', "
            "'dataType': 'String', 'value': ''}], "
            "'m')\n"
            "RESULT = [str(x) for x in r]\n")
        print('bg main events tag configure:', out2)
    dst = LAB + '/gateway-2027-maker/data/projects/Roastery/'
    r = subprocess.run(['rsync', '-a', '--delete',
                        '--exclude', '__pycache__',
                        PROJ + '/', dst],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    st, out = api('POST', '/scan/projects')
    print('scan:', st)
    shutil.copy(BUILDER, LAB + '/build_roastery_v4.py')
    time.sleep(3)


def static_checks():
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    lib = core + batches + artisan
    check('HUNT-984/985 static: both numbers in '
          'library and builder mirror, tag in '
          'setup, Mixed in backup choice',
          all(h in lib and h in builder
              for h in ('HUNT-984', 'HUNT-985'))
          and "mem('BackgroundMainEventsJson'"
              in setup
          and "('Time', 'BT', 'Mixed')" in core)
    check('HUNT-986 to 992 static: every fixer '
          'number in library and builder mirror',
          all(('HUNT-%d' % n) in lib
              and ('HUNT-%d' % n) in builder
              for n in range(986, 993)),
          [n for n in range(986, 993)
           if ('HUNT-%d' % n) not in lib
           or ('HUNT-%d' % n) not in builder])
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
    changed = [BUILDER, R81.CORE, R81.BATCHES,
               R81.ARTISAN,
               REPO + '/roastery/scripts/'
                      'setup_roastery_v4_tags.py',
               VIEWS + '/SettingsPlayback/view.json',
               VIEWS + '/SettingsDisplay/view.json',
               VIEWS + '/BatchDetail/view.json',
               os.path.abspath(__file__)]
    dashed = [p for p in changed
              if b'\xe2\x80\x94' in open(p, 'rb').read()]
    check('no em dashes in changed files',
          not dashed, dashed)
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
ghost = [(float(i * 60), 200.0 + i * 20.0)
         for i in range(12)]
gev = {'CHARGE': 0.0, 'DRY': 240.0, 'FCs': 480.0,
       'DROP': 600.0, 'COOL': 660.0}
times = [0.0, 300.0, 600.0]
bt = [200.0, 350.0, 410.0]
ror = [20.0, 15.0, 8.0]
drawn, notes = rc.plotter_series(
    ['bFCs', 'B2{bFCs}', 'b{bFCs}', 'bSCs',
     'bCHARGE', 'bCOOL'] + [''] * 3,
    times, bt, ror, ghost_bt=ghost,
    ghost_events=gev)
res['plot'] = drawn[:6]
res['notes'] = notes
drawn2, notes2 = rc.plotter_series(
    ['bFCs', 'B2{bFCs}'] + [''] * 7,
    times, bt, ror)
res['noghost'] = drawn2[:2]
res['noghost_notes'] = notes2
# COOL far past the ghost span reads -1.
drawn3, _n3 = rc.plotter_series(
    ['bCOOL'] + [''] * 8, times, bt, ror,
    ghost_bt=ghost,
    ghost_events={'COOL': 1500.0})
res['cool_far'] = drawn3[0]
res['err_ok'] = rc.chanfn_error('x + bFCs')
res['err_b2'] = rc.chanfn_error('x + B2')
res['err_shift'] = rc.chanfn_error('bFCs[-1]')
res['fn_ghost'] = rc.chanfn_bt(
    'x + bFCs', times, bt, ror,
    ghost_bt=ghost, ghost_events=gev)
res['fn_noghost'] = rc.chanfn_bt(
    'x + bFCs', times, bt, ror)
res['fn_delta'] = rc.chanfn_ror(
    'x + bDROP', times, bt, ror,
    ghost_bt=ghost, ghost_events=gev)
RESULT = res
""")
    check('HUNT-984 pure plotter: bFCs indexes '
          'ghost sample 8, B2{bFCs} ghost temp, '
          'b{bFCs} ghost second, bSCs -1 named, '
          'bCHARGE 0, bCOOL 11',
          out['plot'][0] == [8.0] * 3
          and out['plot'][1] == [360.0] * 3
          and out['plot'][2] == [480.0] * 3
          and out['plot'][3] == [-1.0] * 3
          and out['plot'][4] == [0.0] * 3
          and out['plot'][5] == [11.0] * 3
          and any('bSCs reads -1' in n
                  for n in out['notes']), out)
    check('HUNT-984 pure absent: no ghost reads '
          '-1 flat with note, B2{bFCs} gaps, '
          'COOL past span reads -1',
          out['noghost'][0] == [-1.0] * 3
          and out['noghost'][1] == [None] * 3
          and any('bFCs reads -1' in n
                  for n in out['noghost_notes'])
          and out['cool_far'] == [-1.0] * 3, out)
    check('HUNT-984 pure channel: bFCs stands, '
          'B2 and shifted bFCs refuse, function '
          'reads ghost index and -1 absent',
          out['err_ok'] is None
          and out['err_b2'] is not None
          and out['err_shift'] is not None
          and out['fn_ghost']
              == [208.0, 358.0, 418.0]
          and out['fn_noghost']
              == [199.0, 349.0, 409.0]
          and out['fn_delta'] == [30.0, 25.0, 18.0],
          out)


def staging_checks():
    targeted_recover()
    out = probe(FAKE + """
res = {}
res['staged'] = rc.stage_bg_main_events({
    'charge': {'t': 0}, 'dryEnd': {'t': 240},
    'fcStart': {'t': '480'}, 'fcEnd': {'t': True},
    'scStart': {'t': 99999}, 'drop': {'t': 600.5},
    'cool': {'t': -5}, 'junk': {'t': 10}})
res['read'] = rc.background_main_events()
system.tag.writeBlocking(
    [rc.BACKGROUND_MAIN_EVENTS_TAG], ['not json'])
rc.write_members([('BgPhaseDrySec', 240),
                  ('BgPhaseFcSec', 480),
                  ('BgPhaseDropSec', 600)])
res['fallback'] = rc.background_main_events()
rc.clear_background()
res['cleared'] = rc.background_main_events()
res['tag'] = system.tag.readBlocking(
    [rc.BACKGROUND_MAIN_EVENTS_TAG])[0].value
RESULT = res
""")
    check('HUNT-984 staging: strict door stages '
          'only readable stamps, junk tag falls '
          'back to BgPhase seconds, clear empties',
          out['staged'] == {'CHARGE': 0.0,
                            'DRY': 240.0,
                            'DROP': 600.5}
          and out['read'] == out['staged']
          and out['fallback'] == {'DRY': 240.0,
                                  'FCs': 480.0,
                                  'DROP': 600.0}
          and out['cleared'] == {}
          and out['tag'] in ('', None), out)
    targeted_recover()


def _ds(tag, col):
    return probe(FAKE + """
ds = system.tag.readBlocking(
    ['[default]Roastery/%s'])[0].value
vals = [ds.getValueAt(i, '%s')
        for i in range(ds.rowCount)]
RESULT = {'vals': [v for v in vals
                   if v is not None],
          'cols': list(ds.columnNames)}
""" % (tag, col))


def stage_ghost():
    pairs = [[float(i * 60), 200.0 + i * 20.0]
             for i in range(12)]
    P.write_tags([
        (R + 'BackgroundCurveJson', json.dumps(pairs)),
        (R + 'BackgroundLabel', 'Batch ghost test'),
        (R + 'BackgroundMainEventsJson', json.dumps(
            {'CHARGE': 0.0, 'DRY': 240.0,
             'FCs': 480.0, 'DROP': 600.0,
             'COOL': 660.0}))])
    time.sleep(0.4)
    probe(FAKE + "rc.build_overlays()\nRESULT = 1\n")


def dataset_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    base_bt = _ds('DetailDS', 'bt')['vals']
    # Detail plotter + chanfn with staged ghost.
    stage_ghost()
    P.write_tags([(R + 'PlotterEquationsJson',
                   '["B2{bFCs}", "bSCs"]')])
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    plot1 = _ds('DetailDS', 'plot1')['vals']
    plot2 = _ds('DetailDS', 'plot2')['vals']
    check('HUNT-984 detail: plotter B2{bFCs} '
          'draws ghost FC temp 360 flat, bSCs '
          'draws -1 flat',
          plot1 and all(v == 360.0 for v in plot1)
          and plot2
          and all(v == -1.0 for v in plot2),
          (plot1[:3], plot2[:3]))
    P.write_tags([(R + 'PlotterEquationsJson', '[]')])
    R110.set_fn('x + bFCs', '')
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    fn_bt = _ds('DetailDS', 'bt')['vals']
    check('HUNT-984 detail chanfn: x + bFCs '
          'lifts drawn BT by ghost index 8',
          fn_bt and base_bt
          and len(fn_bt) == len(base_bt)
          and all(abs(f - b - 8.0) < 0.01
                  for f, b in zip(fn_bt, base_bt)),
          (fn_bt[:3], base_bt[:3]))
    # Ghost cleared: bFCs reads -1 in chanfn.
    targeted_recover()
    R110.set_fn('x + bFCs', '')
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    ng_bt = _ds('DetailDS', 'bt')['vals']
    check('HUNT-984 detail no ghost: x + bFCs '
          'reads x - 1, never fabricated',
          ng_bt and base_bt
          and all(abs(f - b + 1.0) < 0.01
                  for f, b in zip(ng_bt, base_bt)),
          (ng_bt[:3], base_bt[:3]))
    targeted_recover()
    # Live producer over injected samples.
    stage_ghost()
    P.write_tags([(R + 'PlotterEquationsJson',
                   '["B2{bDRY}"]')])
    probe(FAKE + """
ds = rc.empty_curve_dataset()
now = system.date.now()
for i in range(21):
    ds = system.dataset.addRow(
        ds, [float(i * 30), now,
             200.0 + i * 10.0, 20.0, 5, 5])
system.tag.writeBlocking([rc.CURVE_SAMPLES], [ds])
rc.write_members([('TurningPointElapsedSec', 0)])
rc.build_live_curve()
RESULT = 1
""")
    live_plot = _ds('LiveCurveDS', 'plot1')
    live_bean = _ds('LiveCurveDS', 'bean')['vals']
    R110.set_fn('x + bDROP', '')
    probe(FAKE + "rc.build_live_curve()\nRESULT = 1\n")
    live_fn = _ds('LiveCurveDS', 'bean')['vals']
    check('HUNT-984 live: plotter B2{bDRY} draws '
          'ghost Dry temp 280, chanfn x + bDROP '
          'lifts bean by 10, cols 32 '
          '(r114 pin move)',
          live_plot['vals']
          and all(v == 280.0
                  for v in live_plot['vals'])
          and len(live_plot['cols']) == 32
          and live_fn and live_bean
          and abs(max(live_fn)
                  - max(live_bean) - 10.0) < 0.01,
          (live_plot['vals'][:3],
           len(live_plot['cols']),
           max(live_fn or [0]),
           max(live_bean or [0])))
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")
    back_bt = _ds('DetailDS', 'bt')['vals']
    check('detail restore: 1042 dataset exact '
          'after ghost and functions clear',
          back_bt == base_bt,
          (back_bt[:2], base_bt[:2]))


def playback_checks():
    targeted_recover()
    out = probe(FAKE + """
res = {}
def setup(events, fan=5, heat=5, ramp=False):
    system.tag.writeBlocking(
        [rc.BACKGROUND_EVENTS_TAG,
         rc.PLAYBACK_TRIGGER_TAG,
         rc.PLAYBACK_RAMP_TAGS['Fan']],
        [system.util.jsonEncode(events),
         'Mixed', ramp])
    rc.write_members([
        ('PlaybackEnabled', True),
        ('State', 'Roasting'),
        ('_PlaybackFiredJson', ''),
        ('PlaybackActive', False),
        ('PlaybackText', ''),
        ('FanLevel', fan), ('HeatLevel', heat),
        ('TurningPointElapsedSec', 60)])
def text():
    v = rc.read_members(['PlaybackText',
                         'PlaybackActive'])
    return v['PlaybackText']
# Decreasing Fan (7 to 5): by BT. Past its
# ghost second but BT short: degrees countdown,
# not due.
setup([{'t': 300.0, 'kind': 'Fan', 'level': 5,
        'from': 7, 'bt': 350.0}], fan=7)
rc.evaluate_playback(340.0, 400)
res['dec_aid'] = text()
setup([{'t': 300.0, 'kind': 'Fan', 'level': 5,
        'from': 7, 'bt': 350.0}], fan=7)
rc.evaluate_playback(355.0, 200)
res['dec_due'] = text()
# Increasing Heat (5 to 7): by time. BT past
# ghost temp early does not fire; time does.
setup([{'t': 310.0, 'kind': 'Heat', 'level': 7,
        'from': 5, 'bt': 355.0}], heat=5)
rc.evaluate_playback(400.0, 290)
res['inc_aid'] = text()
setup([{'t': 310.0, 'kind': 'Heat', 'level': 7,
        'from': 5, 'bt': 355.0}], heat=5)
rc.evaluate_playback(300.0, 310)
res['inc_due'] = text()
# Equal Fan: by time.
setup([{'t': 300.0, 'kind': 'Fan', 'level': 5,
        'from': 5, 'bt': 350.0}], fan=5)
rc.evaluate_playback(300.0, 290)
res['eq_aid'] = text()
# Drop in Mixed: by time.
setup([{'t': 600.0, 'kind': 'Drop',
        'level': None, 'bt': 410.0}])
rc.evaluate_playback(300.0, 590)
res['drop_aid'] = text()
setup([{'t': 600.0, 'kind': 'Drop',
        'level': None, 'bt': 410.0}])
rc.evaluate_playback(420.0, 500)
res['drop_early'] = text()
# Before TP a decreasing event falls back to
# time, the HUNT-745 rule.
setup([{'t': 300.0, 'kind': 'Fan', 'level': 5,
        'from': 7, 'bt': 350.0}], fan=7)
rc.write_members([('TurningPointElapsedSec', -1)])
rc.evaluate_playback(340.0, 290)
res['pretp_aid'] = text()
# Ramp follows the per event trigger: a
# decreasing Fan ramps over ghost temp.
evs = [{'t': 200.0, 'kind': 'Fan', 'level': 6,
        'from': 7, 'bt': 300.0},
       {'t': 400.0, 'kind': 'Fan', 'level': 5,
        'from': 6, 'bt': 380.0}]
setup(evs, fan=6, ramp=True)
rc.write_members([('_PlaybackFiredJson',
    system.util.jsonEncode(
        [rc._playback_key(evs[0])]))])
rc.evaluate_playback(370.0, 300)
res['ramp'] = text()
res['mode'] = rc.playback_trigger_mode()
RESULT = res
""")
    check('HUNT-985 mixed decreasing: Fan 7 to 5 '
          'prompts by BT (degrees aid past its '
          'second, due on BT before its second)',
          out['dec_aid'] == 'In 10F: Fan 5'
          and out['dec_due']
              == 'Background: Fan 5', out)
    check('HUNT-985 mixed increasing/equal/Drop: '
          'by time (seconds aid, due on time, '
          'Drop never fires early on BT)',
          out['inc_aid'] == 'In 20s: Heat 7'
          and out['inc_due']
              == 'Background: Heat 7'
          and out['eq_aid'] == 'In 10s: Fan 5'
          and out['drop_aid'] == 'In 10s: Drop'
          and out['drop_early'] == '', out)
    check('HUNT-985 mixed pre-TP fallback and '
          'ramp over ghost temp, mode reads Mixed',
          out['pretp_aid'] == 'In 10s: Fan 5'
          and out['ramp']
              == 'In 10F: Fan ramp 5.1 to 5'
          and out['mode'] == 'Mixed', out)
    # Backup strict: Mixed carries, junk refuses.
    out2 = probe(FAKE + """
res = {}
system.tag.writeBlocking(
    [rc.PLAYBACK_TRIGGER_TAG], ['Mixed'])
res['carried'] = rc.backup_settings().get(
    'PlaybackTriggerMode')
res['pairs'] = rc.validate_backup_settings(
    {'PlaybackTriggerMode': 'Mixed'})
try:
    rc.validate_backup_settings(
        {'PlaybackTriggerMode': 'mixed'})
    res['junk'] = 'accepted'
except ValueError:
    import sys as _s
    res['junk'] = str(_s.exc_info()[1])
RESULT = res
""")
    check('HUNT-985 backup: Mixed carries and '
          'validates, lowercase junk refuses whole',
          out2['carried'] == 'Mixed'
          and out2['pairs']
              == [['PlaybackTriggerMode', 'Mixed']]
          and out2['junk'] != 'accepted', out2)
    targeted_recover()


def ui(pw, width, theme, page, shot, stage=False):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   theme)])
    if stage:
        stage_ghost()
        P.write_tags([(R + 'PlotterEquationsJson',
                       '["B2{bFCs}"]')])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + page,
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
    finally:
        browser.close()
        targeted_recover()
    R110.geo_checks('%s %d %s' % (page, width,
                                  theme.lower()),
                    loc, width)
    return loc


def fixer_checks():
    targeted_recover()
    out = probe(FAKE + r"""
import java.lang
res = {}
class F(object):
    pass
class E(object):
    pass
def upload(name, text):
    f = F()
    f.name = name
    raw = java.lang.String(text).getBytes('UTF-8')
    f.getBytes = lambda: raw
    ev = E()
    ev.file = f
    s = mk()
    return ra.alarm_file_upload(s, ev)
def alrm(strings, sources=None, beeps=None):
    n = len(strings)
    return system.util.jsonEncode({
        'alarmflags': [1] * n,
        'alarmguards': [-1] * n,
        'alarmnegguards': [-1] * n,
        'alarmtimes': [-1] * n,
        'alarmoffsets': [0] * n,
        'alarmconds': [1] * n,
        'alarmsources': sources or [1] * n,
        'alarmtemperatures': [400.0] * n,
        'alarmactions': [0] * n,
        'alarmbeep': beeps or [0] * n,
        'alarmstrings': strings})
# HUNT-986: non-ASCII through the real handler.
name986 = u'Caf\u00e9 \u2615 high'
res['note986'] = upload('cafe.alrm',
                        alrm([name986]))
res['defs986'] = rc.alarm_definitions()
# HUNT-988: trailing garbage refuses, trailing
# whitespace loads.
for key, tail in (('garbage', ' xyz'),
                  ('second', ' {}'),
                  ('space', ' \n\t ')):
    try:
        d, note = ra.alarms_from_alrm_text(
            alrm(['Tail']) + tail)
        res['tail_' + key] = ['loaded', note]
    except ValueError:
        import sys as _s
        res['tail_' + key] = ['refused',
                              str(_s.exc_info()[1])]
# HUNT-990: BOM loads named, surrogate refuses
# named, no-curve .alog note has one period.
d, note = ra.alarms_from_alrm_text(
    u'\ufeff' + alrm(['Bom alarm']))
res['bom'] = [len(d), note]
sur = alrm(['x']).replace('"x"', '"\\ud800bad"')
try:
    ra.alarms_from_alrm_text(sur)
    res['surrogate'] = 'ACCEPTED'
except ValueError:
    import sys as _s
    res['surrogate'] = str(_s.exc_info()[1])
res['nocurve'] = upload('x.alog',
                        "{'alarmflag': []}")
# HUNT-987: .alog losses named, loaded rows
# only; the skipped ET row carries a long
# hashed string and a beep that must not count.
alog = repr({
    'timex': [0, 60], 'temp2': [200.0, 300.0],
    'mode': 'F', 'alarmflag': [1, 1],
    'alarmguard': [-1, -1],
    'alarmnegguard': [-1, -1],
    'alarmtime': [-1, -1],
    'alarmoffset': [0, 0], 'alarmcond': [1, 1],
    'alarmsource': [1, 0],
    'alarmtemperature': [400.0, 400.0],
    'alarmaction': [0, 0], 'alarmbeep': [1, 1],
    'alarmstrings': ['Loaded # comment',
                     'y' * 600 + ' # skip']})
d, note = ra.alarms_from_alog_text(alog)
res['alog987'] = [len(d), note]
alog_long = repr({
    'timex': [0, 60], 'temp2': [200.0, 300.0],
    'mode': 'F', 'alarmflag': [1],
    'alarmguard': [-1], 'alarmnegguard': [-1],
    'alarmtime': [-1], 'alarmoffset': [0],
    'alarmcond': [1], 'alarmsource': [1],
    'alarmtemperature': [400.0],
    'alarmaction': [0], 'alarmbeep': [0],
    'alarmstrings': ['z' * 600]})
d, note = ra.alarms_from_alog_text(alog_long)
res['alog_long'] = [len(d), len(d[0]['message']),
                    note]
# HUNT-987: .alrm skipped row losses uncounted.
d, note = ra.alarms_from_alrm_text(alrm(
    ['Kept # note', 'y' * 600 + ' # skip'],
    sources=[1, 0], beeps=[1, 1]))
res['alrm987'] = [len(d), note]
RESULT = res
""")
    check('HUNT-986 handler: non-ASCII alarm '
          'string survives the real upload '
          'byte exact, no mojibake',
          len(out['defs986']) == 1
          and out['defs986'][0]['name']
              == 'Caf\u00e9 \u2615 high'
          and out['defs986'][0]['message']
              == 'Caf\u00e9 \u2615 high',
          (out['note986'], out['defs986']))
    check('HUNT-988 trailing garbage and a '
          'second object refuse by name, '
          'trailing whitespace loads',
          out['tail_garbage'][0] == 'refused'
          and 'content follows the closing '
              'brace' in out['tail_garbage'][1]
          and out['tail_second'][0] == 'refused'
          and out['tail_space'][0] == 'loaded',
          out)
    check('HUNT-990 BOM loads and is named, '
          'unpaired surrogate refuses by name, '
          'no-curve .alog note single period',
          out['bom'][0] == 1
          and 'byte order mark' in out['bom'][1]
          and 'unpaired surrogate'
              in out['surrogate']
          and '..' not in out['nocurve']
          and 'curve arrays' in out['nocurve'],
          out)
    check('HUNT-987 .alog door names beep and '
          '# losses over loaded rows only, '
          'long loaded string named shortened',
          out['alog987'][0] == 1
          and '1 alarm carried an Artisan beep'
              in out['alog987'][1]
          and '1 alarm string carried a # '
              'comment' in out['alog987'][1]
          and 'longer than 500'
              not in out['alog987'][1]
          and out['alog_long'][1] == 500
          and 'longer than 500'
              in out['alog_long'][2],
          out)
    check('HUNT-987 .alrm loss notes count '
          'loaded rows only, skipped ET row '
          'beep, hash and length uncounted',
          out['alrm987'][0] == 1
          and '1 alarm carried an Artisan beep'
              in out['alrm987'][1]
          and '1 alarm string carried a # '
              'comment' in out['alrm987'][1]
          and 'longer than 500'
              not in out['alrm987'][1],
          out)
    targeted_recover()
    out = probe(FAKE + r"""
res = {}
def table(defs):
    rc.write_members([('AlarmDefsJson',
        system.util.jsonEncode(defs))])
def one(name, enabled=True):
    return {'name': name, 'enabled': enabled,
            'guard': 'None', 'offsetSec': 0,
            'source': 'BT', 'cond': '>=',
            'value': 400.0, 'message': name,
            'action': 'Banner'}
# HUNT-989: backup restore refreshes staging,
# then an empty restored table clears it.
table([one('Old alarm')])
rc.alarm_editor_load(None, 0)
res['staged_old'] = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/Name'])[0].value
rc.apply_backup_settings([('AlarmDefsJson',
    system.util.jsonEncode([one('Restored')]))])
res['staged_new'] = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/Name'])[0].value
rc.apply_backup_settings(
    [('AlarmDefsJson', '[]')])
res['staged_clear'] = [
    system.tag.readBlocking(
        [rc.ALARM_EDITOR + '/Name'])[0].value,
    system.tag.readBlocking(
        [rc.ALARM_EDITOR + '/Idx'])[0].value]
# HUNT-992: All On names dropped junk.
s = mk()
s.view.custom.alarmNote = ''
s.view.custom.alarmClearArmed = 0
s.view.custom.alarmClearKey = ''
table([one('Flip me', False), 'junk', 42])
rc.alarm_all_enabled(s, True)
res['all_note'] = s.view.custom.alarmNote
res['all_defs'] = rc.alarm_definitions()
# Junk-only All Off refuses, tag untouched.
rc.write_members([('AlarmDefsJson', '["junk"]')])
rc.alarm_all_enabled(s, False)
res['junkonly_note'] = s.view.custom.alarmNote
res['junkonly_tag'] = rc.read_members(
    ['AlarmDefsJson'])['AlarmDefsJson']
# Already-state names junk left unchanged.
table([one('Already on', True), 'junk'])
rc.alarm_all_enabled(s, True)
res['already_note'] = s.view.custom.alarmNote
res['already_tag'] = rc.read_members(
    ['AlarmDefsJson'])['AlarmDefsJson']
# Editor Save names dropped junk generally.
rc.alarm_editor_load(s, 0)
rc.alarm_editor_save(s)
res['save_note'] = s.view.custom.alarmNote
res['save_defs'] = rc.alarm_definitions()
# Clear All junk-only arm and completion.
rc.write_members(
    [('AlarmDefsJson', '["junk", 7]')])
s.view.custom.alarmClearArmed = 0
s.view.custom.alarmClearKey = ''
res['clear_arm'] = rc.alarm_clear_all(s)
res['clear_arm_note'] = s.view.custom.alarmNote
res['clear_done'] = rc.alarm_clear_all(
    s, confirm=True)
res['clear_note'] = s.view.custom.alarmNote
res['clear_tag'] = rc.read_members(
    ['AlarmDefsJson'])['AlarmDefsJson']
# HUNT-991: annotated events strict door.
doc = {'events': {
           'charge': {'t': True},
           'dryEnd': {'t': '240'},
           'fcStart': {'t': 99999},
           'drop': {'t': 600},
           'custom': [{'t': '10', 'name': 'X'},
                      {'t': 300, 'name': 'Y'},
                      {'t': -5, 'name': 'Z'}]},
       'fanHeatTrace': [
           {'t': 99999, 'label': 'Fan',
            'fan': 7, 'heat': 5},
           {'t': True, 'label': 'Heat',
            'fan': 7, 'heat': 6}]}
evs = rb._detail_annotated_evs(doc, [], [])
res['evs'] = sorted([e[0] for e in evs])
res['ev_labels'] = sorted([e[1] for e in evs])
RESULT = res
""")
    check('HUNT-989 backup restore refreshes '
          'editor staging to the restored '
          'alarm, empty restore clears it',
          out['staged_old'] == 'Old alarm'
          and out['staged_new'] == 'Restored'
          and out['staged_clear'] == ['', 0],
          out)
    check('HUNT-992 All On names 2 unreadable '
          'entries dropped, junk-only All Off '
          'refuses untouched, already-state '
          'names junk left unchanged',
          '2 unreadable table entries were '
              'dropped' in out['all_note']
          and len(out['all_defs']) == 1
          and out['all_defs'][0]['enabled']
              is True
          and 'No readable alarms'
              in out['junkonly_note']
          and 'left unchanged'
              in out['junkonly_note']
          and out['junkonly_tag'] == '["junk"]'
          and 'already on' in out['already_note']
          and 'left unchanged'
              in out['already_note']
          and 'junk' in out['already_tag'],
          out)
    check('HUNT-992 editor Save names the '
          'dropped unreadable entry, Clear All '
          'junk-only arm and completion count '
          'the entries, never 0 alarms',
          '1 unreadable table entry was dropped'
              in out['save_note']
          and len(out['save_defs']) == 1
          and out['clear_arm'] is False
          and 'Clear 2 unreadable table entries'
              in out['clear_arm_note']
          and '0 alarms' not in out['clear_arm_note']
          and out['clear_done'] is True
          and '2 unreadable table entries were '
              'cleared' in out['clear_note']
          and out['clear_tag'] == '[]',
          out)
    check('HUNT-991 detail annotated events: '
          'bool, string, negative and '
          'astronomical times drop, readable '
          'custom and Drop marks stand',
          out['evs'] == [300.0, 600.0]
          and 'DROP' in out['ev_labels'],
          out)
    # HUNT-991 span: junk totalSec on a staged
    # batch must not stretch the detail grid.
    doc = json.dumps({
        'batchNumber': 9912, 'totalSec': 999999,
        'events': {'drop': {'t': 600}},
        'phases': {}, 'metadata': {}})
    P.psql("DELETE FROM batches WHERE "
           "batch_number = 9912")
    P.psql("INSERT INTO batches (batch_number, "
           "data) VALUES (9912, '%s'::jsonb)"
           % doc.replace("'", "''"))
    try:
        probe(FAKE + "rb.stage_detail(9912)\n"
              "RESULT = 1\n")
        rows = _ds('DetailDS', 't_sec')['vals']
        check('HUNT-991 detail span: junk '
              'totalSec 999999 reads absent, '
              'grid floors at 180 s',
              rows and max(rows) <= 180,
              rows[:3] + rows[-3:])
    finally:
        P.psql("DELETE FROM batches WHERE "
               "batch_number = 9912")
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")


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
             R + 'RorAxisMax', R + 'BtFunction',
             R + 'DeltaBtFunction',
             R + 'CoolElapsedSec',
             R + 'SelectedBatchNumber',
             R + 'AppSettings/ThemeMode',
             R + 'AlarmSetsJson',
             R + 'PlotterEquationsJson',
             R + 'PlaybackTriggerMode',
             R + 'BackgroundCurveJson',
             R + 'BackgroundMainEventsJson',
             B + 'AlarmDefsJson']
    vals = dict(zip(paths, R81.read_tags(paths)))
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    check('restore: batches 1042-1048, Idle 1042, '
          'functions empty, plotter empty, '
          'PlaybackTriggerMode Time, ghost cleared, '
          'custom slots unnamed',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
          == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[B + 'SimSeeking'] is False
          and vals[R + 'BtFunction'] == ''
          and vals[R + 'DeltaBtFunction'] == ''
          and vals[R + 'PlotterEquationsJson'] == '[]'
          and vals[R + 'PlaybackTriggerMode'] == 'Time'
          and vals[R + 'BackgroundCurveJson'] in ('', None)
          and vals[R + 'BackgroundMainEventsJson']
              in ('', None)
          and vals[R + 'SelectedBatchNumber'] == 1042
          and customs == [''] * 4,
          (counts, nums, vals, customs))


def main():
    static_checks()
    deploy()
    try:
        R109.capture_originals()
        targeted_recover()
        # Warmup: after the project scan the first
        # probe results can lag one command behind
        # while the library recompiles.
        for _try in range(10):
            warm = probe(FAKE + "RESULT = {'warm': 1}\n")
            if warm == {'warm': 1}:
                break
            time.sleep(1.0)
        pure_checks()
        staging_checks()
        dataset_checks()
        playback_checks()
        fixer_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            loc = ui(pw, 360, 'Dark', '/settings',
                     'r112-settings-360-dark.png')
            text = loc.get('text') or ''
            check('UI settings copy names Mixed '
                  'replayType 3 and bCHARGE to '
                  'bCOOL availability',
                  'Mixed is Artisan replayType 3'
                      in text
                  and 'bCHARGE to bCOOL' in text,
                  [ln for ln in text.splitlines()
                   if 'Mixed' in ln
                   or 'bCHARGE' in ln][:4])
            ui(pw, 360, 'Dark', '/',
               'r112-roast-360-dark.png', stage=True)
            ui(pw, 360, 'Dark', '/log/detail',
               'r112-detail-360-dark.png', stage=True)
            ui(pw, 320, 'Light', '/settings',
               'r112-settings-320-light.png')
            ui(pw, 320, 'Light', '/',
               'r112-roast-320-light.png', stage=True)
            ui(pw, 320, 'Light', '/log/detail',
               'r112-detail-320-light.png', stage=True)
        restore_checks()
    finally:
        targeted_recover()
        R81.probe_teardown()
    print('R112 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
