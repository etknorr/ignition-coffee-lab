#!/usr/bin/env python3
"""Round 111 verification. HUNT-969 .alrm alarm
file import/export plus load from .alog (the
builder targeted suite checks ride along).
Fixer HUNT-970 to 983: projection anchor on a
function-gapped latest sample and tick guard,
Clear All table identity and junk naming,
function-gapped RoR, detail raw R2 doors and
pre-gate plotter R2, parenthesized channel
functions gap on missing inputs, compiled-tree
cache plus incremental local evaluation, Clear
All latch pruning, edge-space function backup
carry, live COOL/dCOOL wiring, .alog epoch
bound, computed export guards and metadata
restore caps, detail events strict door, HTML
summary strict percents, calculator expression
magnitude doors and seed caps.
Deploy (tags, calculator expressions, project
sync, scan), static guards and scratch build
byte-identical zero exclusions, pure doors,
live and detail dataset application (1042 under
x+R2, delta (x/2), plotter R2*10), UI 360 dark
and 320 light with spacing measured live, lab
restore. Not the full battery.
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
import verify_r111_alrm as R111A  # noqa: E402
from api27m import api  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
CALC = R + 'Calculator/'
SHOTS = LAB + '/r111-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R109.FAKE
GEO_JS = R110.GEO_JS

CALC_EXPRS = {
    'ExpectedOutG':
        'if({[.]ChargeG} > 0 && {[.]ChargeG} '
        '<= 1000000000, {[.]ChargeG} * (1 - '
        'max(0, min(100, {[.]LossPct})) / 100.0), 0)',
    'ActualLossPct':
        'if({[.]ChargeG} > 0 && {[.]ChargeG} '
        '<= 1000000000 && {[.]OutG} >= -1000000000 '
        '&& {[.]OutG} <= 1000000000, min(100, '
        'max(0, ({[.]ChargeG} - {[.]OutG}) '
        '/ {[.]ChargeG} * 100.0)), 0)',
    'TempC':
        'if({[.]TempF} >= -1000000000 && {[.]TempF} '
        '<= 1000000000, ({[.]TempF} - 32) * 5.0 '
        '/ 9.0, 0)',
    'TempFOut':
        'if({[.]TempCIn} >= -1000000000 && '
        '{[.]TempCIn} <= 1000000000, {[.]TempCIn} '
        '* 9.0 / 5.0 + 32, 0)',
    'ConvOz':
        'if({[.]ConvG} >= -1000000000 && {[.]ConvG} '
        '<= 1000000000, {[.]ConvG} / 28.349523125, 0)',
    'ConvGOut':
        'if({[.]ConvOzIn} >= -1000000000 && '
        '{[.]ConvOzIn} <= 1000000000, {[.]ConvOzIn} '
        '* 28.349523125, 0)',
    'BlendG1':
        'if({[.]BlendTotalG} > 0 && '
        '{[.]BlendTotalG} <= 1000000000, '
        '{[.]BlendTotalG} / 100.0 * max(0, '
        'min(100, {[.]BlendPct1})), 0)',
    'BlendG2':
        'if({[.]BlendTotalG} > 0 && '
        '{[.]BlendTotalG} <= 1000000000, '
        '{[.]BlendTotalG} / 100.0 * max(0, '
        'min(100, {[.]BlendPct2})), 0)',
    'BlendG3':
        'if({[.]BlendTotalG} > 0 && '
        '{[.]BlendTotalG} <= 1000000000, '
        '{[.]BlendTotalG} / 100.0 * max(0, '
        'min(100, {[.]BlendPct3})), 0)',
}
CALC_OLD_DEFAULTS = [
    ('ChargeG', 200.0), ('LossPct', 15.0),
    ('OutG', 170.0), ('TempF', 415.0),
    ('TempCIn', 200.0), ('ConvG', 200.0),
    ('ConvOzIn', 7.0), ('BlendTotalG', 200.0),
    ('BlendPct1', 50.0), ('BlendPct2', 50.0),
    ('BlendPct3', 0.0)]


def targeted_recover():
    R110.targeted_recover()
    writes = [(R + 'CoolElapsedSec', -1.0)]
    writes += [(CALC + n, v)
               for n, v in CALC_OLD_DEFAULTS]
    try:
        P.write_tags(writes)
    except Exception as exc:
        print('r111 recover writes:', exc)
    time.sleep(0.4)


def deploy():
    R81.probe_setup()
    st, out = api('GET', '/tags/read',
                  body=json.dumps(
                      {'tags': [R + 'CoolElapsedSec']}))
    res = (out.get('results') or [{}])[0] \
        if st == 200 else {}
    q = (res.get('quality') or {}).get('code', 0)
    if st != 200 or q < 0:
        out2 = probe(
            "import system\n"
            "r = system.tag.configure("
            "'[default]Roastery', [{'name': "
            "'CoolElapsedSec', 'tagType': "
            "'AtomicTag', 'valueSource': 'memory', "
            "'dataType': 'Float8', 'value': -1.0}], "
            "'m')\n"
            "RESULT = [str(x) for x in r]\n")
        print('cool tag configure:', out2)
    defs = [{'name': k, 'tagType': 'AtomicTag',
             'valueSource': 'expr',
             'dataType': 'Float8', 'expression': v}
            for k, v in CALC_EXPRS.items()]
    out3 = probe(
        "import system\n"
        "r = system.tag.configure("
        "'[default]Roastery/Calculator', %r, 'm')\n"
        "RESULT = [str(x) for x in r]\n" % (defs,))
    print('calculator configure:', out3)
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
    alarms = open(
        VIEWS + '/SettingsAlarms/view.json').read()
    hunts = ['HUNT-%d' % n for n in range(969, 984)]
    check('HUNT-969 to 983 static: every number '
          'in library and builder mirror',
          all(h in (core + batches + artisan)
              for h in hunts)
          and all(h in builder for h in hunts),
          [h for h in hunts
           if h not in (core + batches + artisan)
           or h not in builder])
    check('HUNT-971/978/983 static: arm key '
          'custom, Cool tag in setup, calculator '
          'doors in setup, BlendPctSum raw',
          'alarmClearKey' in alarms
          and "mem('CoolElapsedSec', 'Float8', -1.0"
              in setup
          and setup.count('1000000000') >= 12
          and "'{[.]BlendPct1} + {[.]BlendPct2} "
              "+ {[.]BlendPct3}'" in setup)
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
               VIEWS + '/SettingsAlarms/view.json',
               os.path.abspath(__file__)]
    dashed = [p for p in changed
              if b'\xe2\x80\x94' in open(p, 'rb').read()]
    check('no em dashes in changed files',
          not dashed, dashed)
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
import time as _t
res = {}
res['paren_bt'] = rc.chanfn_bt(
    '(x + R2)', [0.0, 60.0], [200.0, 210.0],
    [None, None])
res['paren_shift'] = rc.chanfn_bt(
    '(Y2[-1])', [0.0, 60.0], [200.0, 210.0],
    [10.0, 10.0])
res['paren_delta'] = rc.chanfn_ror(
    '(x / 2)', [0.0, 60.0], [200.0, 210.0],
    [None, None])
res['plotter_paren'] = rc.plotter_series(
    ['(Y2 + R2)'] + [''] * 8, [0.0], [200.0],
    [None])[0][0]
vals = rc.read_members(['State',
                        'ProjectionEnabled'])
rc.write_members([('State', 'Roasting'),
                  ('ProjectionEnabled', True)])
res['proj'] = rc.projection_points(
    [(0.0, 300.0), (60.0, 320.0), (120.0, None)],
    [(0.0, 20.0), (60.0, 20.0), (120.0, 20.0)])
res['proj_all_gap'] = rc.projection_points(
    [(0.0, None), (60.0, None)],
    [(0.0, 20.0), (60.0, 20.0)])
rc.write_members([('State', vals['State']),
                  ('ProjectionEnabled',
                   vals['ProjectionEnabled'])])
pts = [(float(i * 10), 200.0 + i * 5)
       for i in range(10)]
pts[5] = (50.0, None)
res['ror_gap'] = [r for _t2, r in
    rc.compute_ror_series(
        pts, rc.ror_params(), offline=False,
        gap_none=True)]
res['ror_carry'] = [r for _t2, r in
    rc.compute_ror_series(
        pts, rc.ror_params(), offline=False)]
times = [float(i) for i in range(601)]
bt = [200.0 + i * 0.3 for i in range(601)]
ror = [18.0] * 601
fn = ('min(x, x+1, x+2, x+3, x+4, x+5, x+6, '
      'x+7, x+8, x+9, x+10, x+11, x+12, x+13, '
      'x+14, x+15, x+16, x+17, x+18, x+19)')
rc._CHANFN_CACHE.clear()
rc._PLOTTER_PARSE_CACHE.clear()
t0 = _t.time()
a = rc.chanfn_bt(fn, times, bt, ror)
res['t_first'] = round(_t.time() - t0, 3)
t0 = _t.time()
b = rc.chanfn_bt(fn, times + [601.0],
                 bt + [380.3], ror + [18.0])
res['t_tick'] = round(_t.time() - t0, 3)
res['tick_ok'] = (b[:601] == a and b[601] == 380.3)
t0 = _t.time()
rc.chanfn_bt(fn, times, bt, ror)
res['t_exact'] = round(_t.time() - t0, 3)
res['epoch'] = ra._profile_epoch_ms(
    {'roastepoch': 1e306,
     'roastisodate': '2026-01-02',
     'roasttime': '03:04:05',
     'timeindex': [0], 'timex': [0.0]})
res['epoch15'] = ra._profile_epoch_ms(
    {'roastepoch': 1e15, 'timeindex': [0],
     'timex': [0.0]})
res['epoch_ok'] = ra._profile_epoch_ms(
    {'roastepoch': 1767323045, 'timeindex': [0],
     'timex': [30.0]})
doc = {'metadata': {
    'ChargeWeightG': 1e308, 'WeightOutG': 1e308,
    'DefectsWeightG': 1e307, 'VolumeInMl': 1.0,
    'VolumeOutMl': 1e308, 'MoisturePct': 1e308,
    'RoastedMoisturePct': 1.0,
    'DensityGL': 1e308}}
c = ra._computed_for(
    {}, [0.0, 60.0], [-1.0, -1.0],
    [200.0, 210.0],
    [0, None, None, None, None, None, 1, None],
    'F', doc)
res['computed_junk'] = dict(
    (k, str(c[k])) for k in c
    if k in ('weightin', 'weightout',
             'total_yield', 'total_loss',
             'green_density', 'roasted_density',
             'volume_gain', 'moisture_loss',
             'organic_loss', 'set_density',
             'volumein', 'volumeout',
             'roast_defects_weight'))
doc2 = {'metadata': {
    'ChargeWeightG': 200.0, 'WeightOutG': 170.0,
    'DefectsWeightG': 5.0, 'VolumeInMl': 300.0,
    'VolumeOutMl': 450.0, 'MoisturePct': 11.0,
    'RoastedMoisturePct': 2.0,
    'DensityGL': 667.0}}
c2 = ra._computed_for(
    {}, [0.0, 60.0], [-1.0, -1.0],
    [200.0, 210.0],
    [0, None, None, None, None, None, 1, None],
    'F', doc2)
res['computed_ok'] = dict(
    (k, c2.get(k)) for k in (
        'weight_loss', 'total_yield',
        'total_loss', 'green_density',
        'volume_gain', 'moisture_loss',
        'set_density'))
bundle = {'batches': [{'batchNumber': 9999,
    'beanName': 'Junk',
    'document': {'metadata': {
        'ChargeWeightG': 1e308,
        'WeightOutG': 170.0,
        'MoisturePct': 250.0}}}],
    'beanStock': [], 'blendRecipes': [],
    'roastSchedule': []}
notes = rb._sanitize_backup_bundle(bundle)
res['restore_meta'] = notes['batches'][0][
    'document']['metadata']
res['restore_notes'] = notes.get(
    'sanitizedNotes') or []
RESULT = res
""")
    check('HUNT-974 pure: parenthesized channel '
          'functions gap on missing inputs, '
          'plotter bracket sentinel stays',
          out['paren_bt'] == [None, None]
          and out['paren_shift'] == [None, 200.0]
          and out['paren_delta'] == [None, None]
          and out['plotter_paren'] == [199.0], out)
    check('HUNT-970 pure: projection anchors on '
          'last finite drawn point, all-gap '
          'projects nothing, no crash',
          out['proj'] and out['proj'][0] == [60.0, 320.0]
          and out['proj'][-1][0] == 180.0
          and out['proj_all_gap'] == [], out['proj'])
    check('HUNT-972 pure: function-gapped sample '
          'gaps RoR, stored probe carry preserved',
          out['ror_gap'][5] is None
          and out['ror_carry'][5] is not None
          and out['ror_gap'][:5] == out['ror_carry'][:5]
          and out['ror_gap'][6:] == out['ror_carry'][6:],
          out['ror_gap'])
    print('GEOMETRY timing chanfn first=%ss '
          'tick=%ss exact=%ss'
          % (out['t_first'], out['t_tick'],
             out['t_exact']))
    check('HUNT-975 pure: incremental tick and '
          'exact repeat are fast, values exact',
          out['tick_ok']
          and out['t_tick'] < 0.1
          and out['t_exact'] < 0.1
          and out['t_tick'] < out['t_first'], out)
    check('HUNT-979 pure: huge epoch falls '
          'through to isodate, 1e15 reads no '
          'date, sane epoch plus offset stands',
          out['epoch'][0] == 1767323045000
          and out['epoch15'][0] is None
          and out['epoch_ok'][0] == 1767323075000,
          out)
    check('HUNT-980 pure: computed junk omits '
          'dishonest figures, sane metadata '
          'figures unchanged, restore caps '
          'metadata with notes',
          out['computed_junk'] == {
              'volumein': '0.001',
              'volumeout': '0.0',
              'roast_defects_weight': '0.0'}
          and out['computed_ok']['weight_loss'] == 15.0
          and out['computed_ok']['total_yield'] == 165.0
          and out['computed_ok']['total_loss'] == 17.5
          and out['restore_meta']['ChargeWeightG'] == 0.0
          and out['restore_meta']['WeightOutG'] == 170.0
          and out['restore_meta']['MoisturePct'] == 0.0
          and len(out['restore_notes']) >= 2, out)


def alarm_checks():
    targeted_recover()
    out = probe(FAKE + """
def mkdef(name, value=430.0, action='Banner'):
    return {'name': name, 'enabled': True,
            'guard': 'None', 'offsetSec': 0,
            'source': 'BT', 'cond': '>=',
            'value': value, 'message': name,
            'action': action}
def fake():
    s = mk()
    s.view.custom.alarmNote = ''
    s.view.custom.alarmClearArmed = 0
    s.view.custom.alarmClearKey = ''
    s.view.custom.alarmsDs = None
    s.view.custom.alarmCount = 0
    s.view.custom.alarmGuardLabel = ''
    return s
res = {}
s = fake()
system.tag.writeBlocking(
    [rc.B + '/AlarmDefsJson'],
    [system.util.jsonEncode(
        [mkdef('A'), mkdef('B')])])
res['arm'] = rc.alarm_clear_all(s)
res['armed'] = s.view.custom.alarmClearArmed
# same count, different table: confirm refuses
system.tag.writeBlocking(
    [rc.B + '/AlarmDefsJson'],
    [system.util.jsonEncode(
        [mkdef('C'), mkdef('D')])])
res['stale'] = rc.alarm_clear_all(s, True)
res['still'] = [d['name']
                for d in rc.alarm_definitions()]
res['stale_note'] = s.view.custom.alarmNote
res['done'] = rc.alarm_clear_all(s, True)
res['after'] = rc.alarm_definitions()
# mixed junk table arms naming the junk
s = fake()
system.tag.writeBlocking(
    [rc.B + '/AlarmDefsJson'],
    ['[{"name": "A", "enabled": true}, '
     '"junk", 5]'])
res['junk_arm'] = rc.alarm_clear_all(s)
res['junk_armed'] = s.view.custom.alarmClearArmed
res['junk_note'] = s.view.custom.alarmNote
res['junk_done'] = rc.alarm_clear_all(s, True)
res['junk_after'] = rc.alarm_definitions()
# All Off disarms through the Settings write
s = fake()
system.tag.writeBlocking(
    [rc.B + '/AlarmDefsJson'],
    [system.util.jsonEncode(
        [mkdef('A'), mkdef('B')])])
rc.alarm_clear_all(s)
rc.alarm_all_enabled(s, False)
res['disarmed'] = s.view.custom.alarmClearArmed
res['off_confirm'] = rc.alarm_clear_all(s, True)
res['off_still'] = len(rc.alarm_definitions())
# latch pruning
s = fake()
msg = mkdef('Msg', 400.0, 'Message')
system.tag.writeBlocking(
    [rc.B + '/AlarmDefsJson'],
    [system.util.jsonEncode([msg])])
key = rc._alarm_key(msg)
ref = rc._alarm_key_ref(key)
rc.write_members([('_AlarmFiredJson',
                   system.util.jsonEncode([key]))])
system.tag.writeBlocking(
    [rc.ALARM_TRIGGERED_TAG],
    [system.util.jsonEncode([key])])
system.tag.writeBlocking(
    [rc.ALARM_TRIGGER_BASE_TAG],
    [system.util.jsonEncode(
        {ref: [10.0, 300.0, 20.0]})])
rc.alarm_clear_all(s)
res['latch_done'] = rc.alarm_clear_all(s, True)
res['fired_after'] = rc.read_members(
    ['_AlarmFiredJson'])['_AlarmFiredJson']
res['trig_after'] = system.tag.readBlocking(
    [rc.ALARM_TRIGGERED_TAG])[0].value
res['base_after'] = system.tag.readBlocking(
    [rc.ALARM_TRIGGER_BASE_TAG])[0].value
RESULT = res
""")
    check('HUNT-971 alarms: same-count changed '
          'table refuses and re-arms, confirm '
          'then clears the seen table',
          out['arm'] is False and out['armed'] == 2
          and out['stale'] is False
          and out['still'] == ['C', 'D']
          and 'changed since' in out['stale_note']
          and out['done'] is True
          and out['after'] == [], out)
    check('HUNT-971 alarms: mixed junk arms at '
          'the full count naming unreadable '
          'entries, All Off disarms',
          out['junk_arm'] is False
          and out['junk_armed'] == 3
          and '2 unreadable table entries'
              in out['junk_note']
          and out['junk_done'] is True
          and out['junk_after'] == []
          and out['disarmed'] == 0
          and out['off_confirm'] is False
          and out['off_still'] == 2, out)
    check('HUNT-976 alarms: Clear All prunes '
          'fired, trigger and baseline latches',
          out['latch_done'] is True
          and out['fired_after'] in ('', None)
          and out['trig_after'] in ('', None)
          and out['base_after'] in ('', None), out)
    targeted_recover()


def backup_cool_checks():
    targeted_recover()
    # HUNT-977 edge-space stored function.
    P.write_tags([(R + 'BtFunction', ' x + 10 '),
                  (R + 'DeltaBtFunction', '')])
    time.sleep(0.4)
    out = probe(FAKE + """
settings = rc.backup_settings()
RESULT = {'bt': settings.get('BtFunction'),
          'settings': rc.chanfn_settings(),
          'readout': rc.chanfn_readout()}
""")
    check('HUNT-977 backup: stored edge-space '
          'function carries stripped, applies '
          'and reads out',
          out['bt'] == 'x + 10'
          and out['settings'] == ['x + 10', '']
          and 'x + 10' in out['readout'], out)
    targeted_recover()
    # HUNT-978 live COOL wiring.
    out = probe(FAKE + """
res = {}
rc._set_cool_elapsed(660)
res['cool'] = rc.cool_elapsed_sec()
times = [0.0, 600.0, 660.0, 720.0]
bt = [200.0, 410.0, 400.0, 300.0]
ror = [20.0, 10.0, 0.0, -20.0]
ev = {'CHARGE': 0.0, 'COOL': rc.cool_elapsed_sec()}
res['fn_cool'] = rc.chanfn_bt(
    'COOL', times, bt, ror, events=ev)
res['fn_dcool'] = rc.chanfn_bt(
    'dCOOL', times, bt, ror, events=ev)
res['plot_cool'] = rc.plotter_series(
    ['COOL', 'dCOOL'] + [''] * 7, times, bt,
    ror, events=ev)[0][:2]
rc._set_cool_elapsed(-1)
res['unstamped'] = rc.cool_elapsed_sec()
RESULT = res
""")
    check('HUNT-978 pure: COOL and dCOOL read '
          'the live stamp in channel function '
          'and plotter, unstamped reads None',
          out['cool'] == 660.0
          and out['fn_cool'] == [2.0, 2.0, 2.0, 2.0]
          and out['fn_dcool'] == [0.0, 0.0, 0.0, 60.0]
          and out['plot_cool'][0] == [2.0] * 4
          and out['plot_cool'][1]
              == [0.0, 0.0, 0.0, 60.0]
          and out['unstamped'] is None, out)
    targeted_recover()


def _ds_vals(col):
    return probe(FAKE + """
ds = system.tag.readBlocking(
    ['[default]Roastery/DetailDS'])[0].value
vals = [ds.getValueAt(i, '%s')
        for i in range(ds.rowCount)]
RESULT = [v for v in vals if v is not None]
""" % col)


def detail_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    base_bt = _ds_vals('bt')
    base_ror = _ds_vals('ror')
    # Owed live verification: 1042 under x+R2.
    R110.set_fn('x + R2', '')
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    fn_bt = _ds_vals('bt')
    raw = probe(FAKE + """
rows = rb._series_rows(1042)
pts = [(float(r['t']), float(r['bt']))
       for r in rows if rb._bt_reading(r['bt'])]
raw_ror = [r for _t, r in
    rc.compute_ror_series(
        pts, rc.ror_params(), offline=True,
        keep_all=True)]
clipped = [r for _t, r in
    rc.compute_ror_series(
        pts, rc.ror_params(), offline=True)]
RESULT = {'bt1': pts[1][1],
          'raw1': raw_ror[1],
          'clipped1': clipped[1],
          'max_ror': max([r for r in raw_ror
                          if r is not None])}
""")
    check('HUNT-973 detail 1042 x+R2: BT door '
          'reads raw RoR (second sample present '
          'raw, blanked clipped), drawn BT '
          'lifts by the RoR',
          fn_bt and base_bt
          and raw['raw1'] is not None
          and raw['clipped1'] is None
          and max(fn_bt) > max(base_bt) + 10.0,
          (fn_bt[:2], base_bt[:2], raw))
    # Delta (x/2) parenthesized.
    R110.set_fn('', '(x / 2)')
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    half_ror = _ds_vals('ror')
    check('HUNT-973/974 detail 1042 delta (x/2): '
          'drawn RoR halves, parentheses do not '
          'fabricate missing samples',
          half_ror and base_ror
          and len(half_ror) == len(base_ror)
          and all(abs(h - b / 2.0) < 0.01
                  for h, b in zip(half_ror,
                                  base_ror)),
          (half_ror[:3], base_ror[:3]))
    # Plotter R2*10 reads pre-gate raw RoR.
    R110.set_fn('', '')
    P.write_tags([(R + 'PlotterEquationsJson',
                   '["R2 * 10"]')])
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    plot = _ds_vals('plot1')
    check('HUNT-973 detail plotter R2*10: R2 is '
          'the raw pre-gate RoR, matching live',
          plot and raw['max_ror']
          and abs(max(plot)
                  - 10.0 * raw['max_ror']) < 2.0,
          (max(plot) if plot else None, raw))
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    back_bt = _ds_vals('bt')
    back_ror = _ds_vals('ror')
    check('detail restore: 1042 dataset exact '
          'after functions and plotter clear',
          back_bt == base_bt and back_ror == base_ror,
          (back_bt[:2], base_bt[:2]))


def detail_junk_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    out = probe(FAKE + """
doc = {
 'beanName': 'Junk', 'totalSec': 600,
 'events': {
   'charge': {'t': 0, 'tempF': 200.0},
   'dryEnd': {'t': 240, 'tempF': True},
   'fcStart': {'t': 480, 'tempF': 5000.0},
   'drop': {'t': 99999, 'tempF': -50.0},
   'custom': [
     {'name': 'Good', 't': 300, 'tempF': 350.0},
     {'name': 'BoolT', 't': True, 'tempF': 350.0},
     {'name': 'PastCap', 't': 8000,
      'tempF': 350.0}]},
 'metadata': {'ChargeWeightG': 1e308,
              'WeightOutG': 170.0},
 'loss': {'weightLossPct': -5.0,
          'totalYieldPct': 250.0,
          'volumeGainPct': 300.0,
          'totalLossPct': 15.0},
 'phases': {}}
system.tag.writeBlocking(
    [rb.DETAIL_JSON],
    [system.util.jsonEncode(doc)])
s = mk()
rb.detail_startup(s)
ev = s.view.custom.eventsDs
rows = [[ev.getValueAt(i, c)
         for c in ('event', 'time', 'temp')]
        for i in range(ev.rowCount)]
orig = rb.get_batch
rb.get_batch = lambda n: {
    'batchNumber': 1042, 'document': doc}
try:
    _fn, html = rb.build_summary_html(1042)
finally:
    rb.get_batch = orig
calc = system.tag.readBlocking(
    ['[default]Roastery/Calculator/ChargeG',
     '[default]Roastery/Calculator/OutG'])
RESULT = {'rows': rows, 'html': html,
          'yield': s.view.custom.dYield,
          'calc': [c.value for c in calc]}
""")
    rows = out['rows']
    check('HUNT-981 detail events: strict door, '
          'bool and 5000 F temps dash, past-cap '
          'and bool stamps drop, good rows stand',
          ['Charge', '00:00', '200 F'] in rows
          and ['Dry End', '04:00', '--'] in rows
          and ['FC Start', '08:00', '--'] in rows
          and not any(r[0] == 'Drop' for r in rows)
          and ['Good', '05:00', '350 F'] in rows
          and not any(r[0] in ('BoolT', 'PastCap')
                      for r in rows), rows)
    check('HUNT-982 HTML summary: strict '
          'percents, -5 and 250 dash out, volume '
          'gain 300 and loss 15 print',
          '-5.0%' not in out['html']
          and '250.0%' not in out['html']
          and '300.0%' in out['html']
          and '15.0%' in out['html']
          and out['yield'] == '--', out['yield'])
    check('HUNT-983 seed: 1e308 charge does not '
          'seed the calculator, sane out seeds',
          out['calc'][0] == 200.0
          and out['calc'][1] == 170.0, out['calc'])
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")


def calculator_checks():
    targeted_recover()
    P.write_tags([
        (CALC + 'TempCIn', 1e308),
        (CALC + 'TempF', 1e308),
        (CALC + 'ConvOzIn', 1e308),
        (CALC + 'ConvG', 1e308),
        (CALC + 'BlendTotalG', 1e308),
        (CALC + 'ChargeG', 1e308),
        (CALC + 'OutG', 1e308)])
    time.sleep(1.5)
    names = ['TempFOut', 'TempC', 'ConvGOut',
             'ConvOz', 'BlendG1', 'BlendG2',
             'ExpectedOutG', 'ActualLossPct',
             'BlendPctSum']
    vals = R81.read_tags([CALC + n for n in names])
    got = dict(zip(names, vals))
    check('HUNT-983 calculator: huge inputs '
          'read 0 through every older expression, '
          'raw BlendPctSum untouched',
          all(got[n] == 0.0 for n in names[:-1])
          and got['BlendPctSum'] == 100.0, got)
    targeted_recover()
    time.sleep(1.0)
    vals = R81.read_tags(
        [CALC + 'ExpectedOutG',
         CALC + 'ActualLossPct',
         CALC + 'TempFOut', CALC + 'BlendG1'])
    check('HUNT-983 calculator: defaults '
          'compute as shipped after restore',
          abs(vals[0] - 170.0) < 0.01
          and abs(vals[1] - 15.0) < 0.01
          and abs(vals[2] - 392.0) < 0.01
          and abs(vals[3] - 100.0) < 0.01, vals)


def ui_detail_dark(pw):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   'Dark')])
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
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
        pg.screenshot(
            path=SHOTS + '/r111-detail-360-dark.png')
        loc = pg.evaluate(GEO_JS)
        pg.goto(BASE + '/',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        pg.screenshot(
            path=SHOTS + '/r111-roast-360-dark.png')
    finally:
        browser.close()
        targeted_recover()
    R110.geo_checks('detail 360 dark', loc, 360)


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
             B + 'AlarmDefsJson']
    vals = dict(zip(paths, R81.read_tags(paths)))
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    check('restore: batches 1042-1048, Idle 1042, '
          'SimSeeking False, BtLabel BT, axis '
          '150/520, RoR manual 0/47, functions '
          'empty, Cool unstamped, sets and '
          'plotter empty, alarm table verbatim, '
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
          and vals[R + 'BtFunction'] == ''
          and vals[R + 'DeltaBtFunction'] == ''
          and vals[R + 'CoolElapsedSec'] == -1.0
          and vals[R + 'SelectedBatchNumber'] == 1042
          and vals[R + 'AppSettings/ThemeMode']
          == 'System'
          and vals[R + 'AlarmSetsJson'] == '[]'
          and vals[R + 'PlotterEquationsJson'] == '[]'
          and vals[B + 'AlarmDefsJson']
          == R109.ALARM_ORIG[0]
          and customs == [''] * 4,
          (counts, nums, vals, customs))


def main():
    static_checks()
    deploy()
    try:
        R109.capture_originals()
        targeted_recover()
        R111A.pure_checks()
        R111A.handler_checks()
        targeted_recover()
        pure_checks()
        alarm_checks()
        backup_cool_checks()
        detail_checks()
        detail_junk_checks()
        calculator_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            R111A.ui(
                pw, 360, 'Dark',
                'r111-settings-alarms-360-dark.png',
                click_export=True)
            ui_detail_dark(pw)
            R111A.ui(
                pw, 320, 'Light',
                'r111-settings-alarms-320-light.png')
        restore_checks()
    finally:
        targeted_recover()
        R81.probe_teardown()
    print('R111 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
