#!/usr/bin/env python3
"""Round 110 verification. HUNT-952 BT and RoR
symbolic functions (BtFunction and
DeltaBtFunction tags, empty identity, drawn
roast and detail curves only, raw surfaces
named, backup strict, junk refuses whole,
auto RoR axis fits the transformed RoR).
HUNT-953 alarm clear all with confirm shape.
Fixer HUNT-954 to 968: axis refresh and
backup restage, auto trigger identity,
fitted plotter k/o, similarity duplicate
collapse, fit copy, deep .alog refusal,
ghost alarm staging follow, AUC delta
through Dropped/Cooling, target scalar
staging, annotation trigger text, partial
ghost readout, Custom show parallel, plan
deviation past plan end, segment offset
bounds, banker's plotter round.
Deploy (tags + project sync + scan), static
guards and scratch build byte-identical zero
exclusions, pure doors, live and detail
dataset application, backup round trip, UI
360 dark and 320 light with spacing measured
live, lab restore. Not the full battery.
"""
import glob
import hashlib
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
from api27m import api  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
SHOTS = LAB + '/r110-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R109.FAKE
NEW_TAGS = [('BtFunction', 'String', ''),
            ('DeltaBtFunction', 'String', '')]

GEO_JS = """() => {
  const btns = []; const offs = [];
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
                   h: r.height, v: e.value,
                   ph: e.placeholder || ''});
  }
  const heads = [];
  const want = ['BT AND ROR SYMBOLIC FUNCTIONS',
                'Clear functions', 'All On',
                'Clear All', 'Confirm Clear'];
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


def fn_tags():
    return R81.read_tags([R + 'BtFunction',
                          R + 'DeltaBtFunction'])


def set_fn(bt, delta):
    for _try in range(20):
        P.write_tags([(R + 'BtFunction', bt),
                      (R + 'DeltaBtFunction', delta)])
        time.sleep(0.4)
        if fn_tags() == [bt, delta]:
            return
    raise RuntimeError('fn tags did not land: %r'
                       % (fn_tags(),))


def targeted_recover():
    R109.targeted_recover()
    P.write_tags([(R + 'BtFunction', ''),
                  (R + 'DeltaBtFunction', '')])
    time.sleep(0.4)


def deploy():
    missing = []
    for name, dtype, val in NEW_TAGS:
        st, out = api('GET', '/tags/read',
                      body=json.dumps(
                          {'tags': [R + name]}))
        res = (out.get('results') or [{}])[0] \
            if st == 200 else {}
        q = (res.get('quality') or {}).get('code', 0)
        if st != 200 or q < 0:
            missing.append((name, dtype, val))
    print('missing tags:', [m[0] for m in missing])
    R81.probe_setup()
    if missing:
        defs = [{'name': n, 'tagType': 'AtomicTag',
                 'valueSource': 'memory',
                 'dataType': d, 'value': v}
                for n, d, v in missing]
        out = probe(
            "import system\n"
            "r = system.tag.configure("
            "'[default]Roastery', %r, 'm')\n"
            "RESULT = [str(x) for x in r]\n" % (defs,))
        print('configure:', out)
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
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    roast = open(VIEWS + '/RoastPage/view.json').read()
    detail = open(
        VIEWS + '/BatchDetail/view.json').read()
    display = open(
        VIEWS + '/SettingsDisplay/view.json').read()
    alarms = open(
        VIEWS + '/SettingsAlarms/view.json').read()
    check('HUNT-952 static: section, fields, '
          'readout, reset, note in SettingsDisplay; '
          'copy names raw surfaces and one probe',
          all(n in display for n in (
              'SymbolicSection', 'BtFunctionIn',
              'DeltaBtFunctionIn', 'SymbolicReadout',
              'SymbolicResetButton', 'SymbolicNote',
              'chanfnNote'))
          and 'keep the raw probe values' in display
          and 'no ET function' in display
          and 'Empty is identity' in display
          and 'nothing moves' in display)
    check('HUNT-952 static: tags in setup script, '
          'backup spec and root routing, producers '
          'apply, plotter x door',
          "mem('BtFunction', 'String', ''" in setup
          and "mem('DeltaBtFunction', 'String', ''"
          in setup
          and "('BtFunction', 'chanfn'" in core
          and "('DeltaBtFunction', 'chanfn'" in core
          and "'BtFunction': BT_FUNCTION_TAG" in core
          and 'def chanfn_bt' in core
          and 'def chanfn_ror' in core
          and 'draw_bt = chanfn_bt(' in core
          and 'core.chanfn_bt(' in batches
          and 'core.chanfn_ror(' in batches
          and 'x_values=None' in core)
    check('HUNT-952 static: RoR axis triggers '
          'carry both function texts x4 each chart',
          roast.count('Roastery/BtFunction}') == 4
          and roast.count(
              'Roastery/DeltaBtFunction}') == 4
          and detail.count('Roastery/BtFunction}') == 4
          and detail.count(
              'Roastery/DeltaBtFunction}') == 4,
          (roast.count('Roastery/BtFunction}'),
           detail.count('Roastery/BtFunction}')))
    check('HUNT-953 static: Clear All and '
          'Confirm Clear buttons, arm custom, '
          'handler in core and builder mirror',
          all(n in alarms for n in (
              'AlClearAllButton', 'AlConfirmClearButton',
              'alarmClearArmed'))
          and 'def alarm_clear_all' in core
          and 'HUNT-952' in builder
          and 'HUNT-953' in builder
          and 'HUNT-952' in batches)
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
    changed = [
        BUILDER,
        REPO + '/roastery/scripts/'
               'setup_roastery_v4_tags.py',
        R81.CORE, R81.BATCHES, R81.ARTISAN,
        VIEWS + '/RoastPage/view.json',
        VIEWS + '/BatchDetail/view.json',
        VIEWS + '/SettingsDisplay/view.json',
        VIEWS + '/SettingsAlarms/view.json',
        os.path.abspath(__file__)]
    dashed = [p for p in changed
              if b'\xe2\x80\x94' in open(p, 'rb').read()]
    check('no em dashes in changed files',
          not dashed, dashed)

    # Fixer static guards.
    check('HUNT-955/963/967/958/964 static: '
          'value carrying axis triggers, anno '
          'numerics as text, segment bounds and '
          'caption, fit copy, readout library',
          'BackgroundCurveJson}' in roast
          and 'ShowGhostRor})' in roast
          and 'DetailDocJson}' in detail
          and 'len({[default]Roastery/'
              'DetailDocJson})' not in detail
          and roast.count(
              'toString({[default]Roastery/'
              'FanAnnoShow})') == 2
          and detail.count(
              'toString({[default]Roastery/'
              'FanAnnoShow})') == 2
          and 'FanAnnoShow}, 1, 0)' not in roast
          and 'FanAnnoShow}, 1, 0)' not in detail
          and '"minimum": 0' in detail
          and '"maximum": 3600' in detail
          and 's (0-3600)' in detail
          and 'Offsets outside 0 to 3600 s '
              'reset to 180.' in detail
          and 'plan, phase, fit and projection '
              'RoR' in display
          and 'bg_phase_readout(value)' in display
          and 'def bg_phase_readout' in core
          and 'def ror_axis_pair_for' in core
          and 'ror_axis_pair_for(' in batches
          and 'ROUND_HALF_EVEN' in core)
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
times = [0.0, 60.0, 120.0]
bt = [300.0, 330.0, 360.0]
ror = [30.0, 30.0, 30.0]
RESULT = {
 'err_empty': rc.chanfn_error(''),
 'err_ok': rc.chanfn_error('x + 10'),
 'err_y1': rc.chanfn_error('Y1 + 1'),
 'err_ghost': rc.chanfn_error('B2'),
 'err_slot': rc.chanfn_error('P1'),
 'err_dollar': rc.chanfn_error('$x'),
 'err_hash': rc.chanfn_error('#x'),
 'err_long': rc.chanfn_error('x' * 301),
 'err_edge': rc.chanfn_error(' x'),
 'err_nontext': rc.chanfn_error(5),
 'err_shift_ok': rc.chanfn_error('Y2[-1]'),
 'err_shift_bad': rc.chanfn_error('k[-1]'),
 'err_parse': rc.chanfn_error('x +'),
 'bt_identity': rc.chanfn_bt('', times, bt, ror),
 'bt_plus': rc.chanfn_bt('x + 10', times, bt, ror),
 'bt_y2': rc.chanfn_bt('Y2 * 2', times, bt, ror),
 'bt_r2': rc.chanfn_bt('x + R2', times, bt, ror),
 'bt_t': rc.chanfn_bt('x + t / 60', times, bt, ror),
 'bt_gap': rc.chanfn_bt('x / (t - 60)', times, bt, ror),
 'bt_cap': rc.chanfn_bt('x * 100000', times, bt, ror),
 'ror_half': rc.chanfn_ror('x / 2', times, bt, ror),
 'ror_y2': rc.chanfn_ror('x + Y2 / 100', times, bt, ror),
 'plotter_x': rc.plotter_series(
     ['x + 1'] + [''] * 8, times, bt, ror)[0][0],
 'readout': rc.chanfn_readout(),
}
""")
    check('HUNT-952 pure: error door matrix',
          out['err_empty'] is None
          and out['err_ok'] is None
          and 'Y1 is not available' in out['err_y1']
          and 'B2 is not available' in out['err_ghost']
          and 'P1 is not available' in out['err_slot']
          and 'plotter slot' in out['err_dollar']
          and 'plotter slot' in out['err_hash']
          and '300' in out['err_long']
          and 'edge spaces' in out['err_edge']
          and 'not text' in out['err_nontext']
          and out['err_shift_ok'] is None
          and 'not supported' in out['err_shift_bad']
          and out['err_parse'] is not None, out)
    check('HUNT-952 pure: identity exact, x/Y2/R2/t '
          'semantics, gap and cap, plotter x missing',
          out['bt_identity'] == [300.0, 330.0, 360.0]
          and out['bt_plus'] == [310.0, 340.0, 370.0]
          and out['bt_y2'] == [600.0, 660.0, 720.0]
          and out['bt_r2'] == [330.0, 360.0, 390.0]
          and out['bt_t'] == [300.0, 331.0, 362.0]
          and out['bt_gap'][1] is None
          and out['bt_cap'] == [None, None, None]
          and out['ror_half'] == [15.0, 15.0, 15.0]
          and out['ror_y2'] == [33.0, 33.3, 33.6]
          and out['plotter_x'] == [None, None, None]
          and 'empty (identity)' in out['readout'],
          out)


def detail_cols():
    return probe(FAKE + """
ds = system.tag.readBlocking(
    ['[default]Roastery/DetailDS'])[0].value
bt = [ds.getValueAt(i, 'bt') for i in range(ds.rowCount)]
ror = [ds.getValueAt(i, 'ror') for i in range(ds.rowCount)]
RESULT = {'bt': [v for v in bt if v is not None],
          'ror': [v for v in ror if v is not None],
          'rows': ds.rowCount,
          'cols': list(ds.columnNames)}
""")


def live_cols():
    return probe(FAKE + """
ds = system.tag.readBlocking(
    ['[default]Roastery/LiveCurveDS'])[0].value
bean = [ds.getValueAt(i, 'bean')
        for i in range(ds.rowCount)]
ror = [ds.getValueAt(i, 'ror')
       for i in range(ds.rowCount)]
RESULT = {'bean': [v for v in bean if v is not None],
          'ror': [v for v in ror if v is not None],
          'rows': ds.rowCount,
          'cols': list(ds.columnNames)}
""")


def dataset_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    base = detail_cols()
    # BT function through the submit door: detail
    # restages +10, RoR derives from transformed
    # (offset cancels, same RoR within rounding).
    out = probe(FAKE + """
s = mk(); s.view.custom.chanfnNote = ''
ok = rc.chanfn_submit(s, 'bt', ' x + 10 ')
junk = rc.chanfn_submit(s, 'delta', 'Y1 + 1')
nontext = rc.chanfn_submit(s, 'bt', 5)
RESULT = {'ok': ok, 'junk': junk,
          'nontext': nontext,
          'note': s.view.custom.chanfnNote}
""")
    plus = detail_cols()
    check('HUNT-952 detail: submit x+10 restages '
          'BT +10, RoR unchanged, junk and non-text '
          'refuse with note and no write',
          out['ok'] is True and out['junk'] is False
          and out['nontext'] is False
          and 'refused' in out['note']
          and fn_tags() == ['x + 10', '']
          and len(plus['bt']) == len(base['bt'])
          and all(abs((p - b) - 10.0) < 0.001
                  for p, b in zip(plus['bt'],
                                  base['bt']))
          and len(plus['ror']) == len(base['ror'])
          and all(abs(p - b) < 0.01
                  for p, b in zip(plus['ror'],
                                  base['ror'])),
          (out, fn_tags(), base['bt'][:3],
           plus['bt'][:3]))
    # Delta function x/2 halves drawn RoR; auto
    # axis fits the transformed max.
    probe(FAKE + """
s = mk(); s.view.custom.chanfnNote = ''
rc.chanfn_submit(s, 'delta', 'x / 2')
system.tag.writeBlocking(
    ['[default]Roastery/RorAxisAuto'], [True])
RESULT = 1
""")
    half = detail_cols()
    auto_half = probe(FAKE +
                      "RESULT = rc.ror_axis_pair('detail')\n")
    probe(FAKE + """
s = mk(); s.view.custom.chanfnNote = ''
rc.chanfn_submit(s, 'delta', '')
RESULT = 1
""")
    auto_full = probe(FAKE +
                      "RESULT = rc.ror_axis_pair('detail')\n")
    check('HUNT-952/934 detail: delta x/2 halves '
          'drawn RoR and the auto max fits the '
          'transformed curve, clearing restores '
          'the fuller fit',
          len(half['ror']) == len(plus['ror'])
          and all(abs(h - p / 2.0) < 0.01
                  for h, p in zip(half['ror'],
                                  plus['ror']))
          and auto_half[1] < auto_full[1]
          and auto_half[1] == float(
              int(max(half['ror'])) + 1),
          (auto_half, auto_full,
           max(half['ror']), max(plus['ror'])))
    # Clear both: baseline exact again.
    probe(FAKE + """
s = mk(); s.view.custom.chanfnNote = ''
rc.chanfn_reset(s)
system.tag.writeBlocking(
    ['[default]Roastery/RorAxisAuto'], [False])
RESULT = 1
""")
    back = detail_cols()
    check('HUNT-952 detail: clear restores the '
          'shipped dataset exactly, cols 19 '
          '(r114 pin move)',
          fn_tags() == ['', '']
          and back['bt'] == base['bt']
          and back['ror'] == base['ror']
          and len(back['cols']) == 19,
          (fn_tags(), len(back['cols'])))
    # Live producer over injected samples.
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
    live_base = live_cols()
    set_fn('x + 10', 'x / 2')
    probe(FAKE + "rc.build_live_curve()\nRESULT = 1\n")
    live_fn = live_cols()
    set_fn('', '')
    probe(FAKE + "rc.build_live_curve()\nRESULT = 1\n")
    live_back = live_cols()
    check('HUNT-952 live: bean +10 and RoR halved '
          'on LiveCurveDS, clear restores exactly, '
          'cols 30',
          live_base['bean']
          and abs(max(live_fn['bean'])
                  - max(live_base['bean']) - 10.0) < 0.01
          and live_fn['ror'] and live_base['ror']
          and abs(max(live_fn['ror'])
                  - max(live_base['ror']) / 2.0) < 0.6
          and live_back['bean'] == live_base['bean']
          and live_back['ror'] == live_base['ror']
          and len(live_base['cols']) == 32,
          (max(live_base['bean']), max(live_fn['bean']),
           max(live_base['ror']), max(live_fn['ror'])))
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")


def backup_checks():
    targeted_recover()
    set_fn('x + 10', 'x / 2')
    out = probe(FAKE + """
settings = rc.backup_settings()
pairs = rc.validate_backup_settings(
    {'BtFunction': 'x + 5',
     'DeltaBtFunction': ''})
RESULT = {'bt': settings.get('BtFunction'),
          'delta': settings.get('DeltaBtFunction'),
          'pairs': pairs}
""")
    junk = probe(FAKE + """
try:
    rc.validate_backup_settings(
        {'BtFunction': 'Y1 + 1'})
    RESULT = 'accepted'
except ValueError:
    import sys as _s
    RESULT = str(_s.exc_info()[1])
""")
    # Stored junk: sanitizer omits, reader identity,
    # readout names it.
    set_fn('Y1 + 1', '')
    stored = probe(FAKE + """
settings = rc.backup_settings()
RESULT = {'carried': 'BtFunction' in settings,
          'settings': rc.chanfn_settings(),
          'readout': rc.chanfn_readout()}
""")
    # Apply round trip lands and redraws detail.
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    before = detail_cols()
    probe(FAKE + """
rc.apply_backup_settings(
    [('BtFunction', 'x + 10'),
     ('DeltaBtFunction', '')])
RESULT = 1
""")
    after = detail_cols()
    check('HUNT-952 backup: carry, strict '
          'validate, junk refuses whole, stored '
          'junk omitted and reads identity named, '
          'apply lands and restages detail +10',
          out['bt'] == 'x + 10'
          and out['delta'] == 'x / 2'
          and out['pairs'] == [['BtFunction', 'x + 5'],
                               ['DeltaBtFunction', '']]
          and 'BtFunction' in junk
          and stored['carried'] is False
          and stored['settings'] == ['', '']
          and 'refused' in stored['readout']
          and fn_tags() == ['x + 10', '']
          and abs(max(after['bt'])
                  - max(before['bt']) - 10.0) < 0.001,
          (out, junk, stored, fn_tags()))
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")


def alarm_checks():
    targeted_recover()
    orig = R81.tag(B + 'AlarmDefsJson')
    orig_sets = R81.tag(R + 'AlarmSetsJson')
    defs = json.dumps([
        {'name': 'A', 'enabled': True},
        {'name': 'B', 'enabled': False}])
    P.write_tags([(B + 'AlarmDefsJson', defs),
                  (R + 'AlarmSetsJson',
                   json.dumps([{'name': 'Keep',
                                'defs': []}]))])
    out = probe(FAKE + """
s = mk()
s.view.custom.alarmNote = ''
s.view.custom.alarmClearArmed = 0
s.view.custom.alarmsDs = None
s.view.custom.alarmCount = 2
s.view.custom.alarmGuardLabel = ''
arm = rc.alarm_clear_all(s)
armed = s.view.custom.alarmClearArmed
note1 = s.view.custom.alarmNote
# table changes under the arm: confirm refuses
# and re-arms at the new count
system.tag.writeBlocking(
    [rc.B + '/AlarmDefsJson'],
    ['[{"name": "A", "enabled": true}]'])
stale = rc.alarm_clear_all(s, True)
armed2 = s.view.custom.alarmClearArmed
still = rc.alarm_definitions()
done = rc.alarm_clear_all(s, True)
after = rc.alarm_definitions()
empty = rc.alarm_clear_all(s)
RESULT = {'arm': arm, 'armed': armed,
          'note1': note1, 'stale': stale,
          'armed2': armed2, 'still': len(still),
          'done': done, 'after': after,
          'empty': empty,
          'note': s.view.custom.alarmNote,
          'sets': rc.alarm_sets()}
""")
    check('HUNT-953 alarm clear: arm names count, '
          'stale confirm re-arms, confirm clears, '
          'empty refuses, sets kept',
          out['arm'] is False and out['armed'] == 2
          and 'Confirm Clear' in out['note1']
          and out['stale'] is False
          and out['armed2'] == 1
          and out['still'] == 1
          and out['done'] is True
          and out['after'] == []
          and out['empty'] is False
          and 'Nothing to clear' in out['note']
          and out['sets']
          and out['sets'][0]['name'] == 'Keep',
          out)
    P.write_tags([(B + 'AlarmDefsJson', orig),
                  (R + 'AlarmSetsJson', orig_sets)])
    targeted_recover()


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
          % (tag, round(max([o['off'] for o in offs]
                            or [0]), 2),
             loc.get('sw'), len(offs)))


def ui_settings(pw, width, theme, edit, shot):
    tag = 'settings %d %s' % (width, theme.lower())
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme)])
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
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
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'BT AND ROR SYMBOLIC FUNCTIONS')
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
        if edit:
            inp = pg.locator(
                "input[placeholder='Empty: identity']"
            ).first
            inp.scroll_into_view_if_needed()
            inp.click()
            pg.keyboard.type('x + 10')
            pg.keyboard.press('Tab')
            pg.wait_for_timeout(3000)
            results['landed'] = fn_tags()
            loc2 = pg.evaluate(GEO_JS)
            results['readout'] = [
                ln for ln in loc2['text'].splitlines()
                if 'BT function:' in ln]
            pg.screenshot(
                path=SHOTS + '/r110-settings-fn-360-dark.png')
            # junk refuses and the field reverts
            inp = pg.locator(
                "input[placeholder='Empty: identity']"
            ).first
            inp.scroll_into_view_if_needed()
            inp.click()
            pg.keyboard.press('Control+a')
            pg.keyboard.type('Y1 + 1')
            pg.keyboard.press('Tab')
            pg.wait_for_timeout(3000)
            results['after_junk'] = fn_tags()
            loc3 = pg.evaluate(GEO_JS)
            results['junk_note'] = [
                ln for ln in loc3['text'].splitlines()
                if 'refused' in ln]
            btn = pg.get_by_role(
                'button', name='Clear functions',
                exact=True)
            btn.first.scroll_into_view_if_needed()
            btn.first.click()
            pg.wait_for_timeout(3000)
            results['cleared'] = fn_tags()
            loc = pg.evaluate(GEO_JS)
    finally:
        browser.close()
        targeted_recover()
    text = loc.get('text', '')
    check('HUNT-952 UI %s symbolic copy, readout '
          'identity, raw surfaces named' % tag,
          'BT AND ROR SYMBOLIC FUNCTIONS' in text
          and 'keep the raw probe values' in text
          and 'BT function: empty (identity)' in text
          and 'no ET function' in text,
          [ln for ln in text.splitlines()
           if 'BT function' in ln])
    # spacing: the two function inputs and the
    # Clear button, no overlap, measured gaps.
    fns = [i for i in loc.get('inputs', [])
           if i['ph'] == 'Empty: identity']
    clear = [b for b in loc.get('btns', [])
             if b['t'] == 'Clear functions']
    overlaps = []
    boxes = fns[:2] + clear[:1]
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a['x'] < b['x'] + b['w'] - 1 \
                    and b['x'] < a['x'] + a['w'] - 1 \
                    and a['y'] < b['y'] + b['h'] - 1 \
                    and b['y'] < a['y'] + a['h'] - 1:
                overlaps.append((a, b))
    gaps = {}
    if len(fns) >= 2 and clear:
        top = min(fns[:2], key=lambda i: i['y'])
        bot = max(fns[:2], key=lambda i: i['y'])
        gaps['fn_rows'] = bot['y'] - (top['y'] + top['h']) \
            if bot['y'] > top['y'] + 4 else \
            bot['x'] - (top['x'] + top['w'])
        gaps['to_clear'] = clear[0]['y'] \
            - (bot['y'] + bot['h'])
    check('UI %s symbolic section spacing measured '
          'live, no overlap' % tag,
          len(fns) >= 2 and clear and not overlaps
          and gaps.get('fn_rows', 0) >= 8
          and gaps.get('to_clear', 0) >= 8,
          (fns[:2], clear, gaps, overlaps))
    print('GEOMETRY %s symbolic gaps=%s'
          % (tag, dict((k, round(v, 1))
                       for k, v in gaps.items())))
    geo_checks(tag, loc, width)
    if edit:
        check('HUNT-952 UI %s field edit lands, '
              'junk refuses and reverts, Clear '
              'functions restores identity' % tag,
              results.get('landed') == ['x + 10', '']
              and results.get('readout')
              and results.get('after_junk')
              == ['x + 10', '']
              and results.get('junk_note')
              and results.get('cleared') == ['', ''],
              results)


def ui_charts(pw):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', 'Dark')])
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    shots = {}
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
        shots['detail_base'] = hashlib.md5(
            pg.screenshot(
                path=SHOTS
                + '/r110-detail-360-dark.png')
        ).hexdigest()
        set_fn('x + 40', 'x / 2')
        probe(FAKE + "rb.stage_detail(1042)\n"
              "RESULT = 1\n")
        pg.wait_for_timeout(3000)
        shots['detail_fn'] = hashlib.md5(
            pg.screenshot(
                path=SHOTS
                + '/r110-detail-fn-360-dark.png')
        ).hexdigest()
        set_fn('', '')
        probe(FAKE + "rb.stage_detail(1042)\n"
              "RESULT = 1\n")
        pg.wait_for_timeout(3000)
        shots['detail_back'] = hashlib.md5(
            pg.screenshot()).hexdigest()
        loc = pg.evaluate(GEO_JS)
        pg.goto(BASE + '/',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        pg.screenshot(
            path=SHOTS + '/r110-roast-360-dark.png')
    finally:
        browser.close()
        targeted_recover()
    check('HUNT-952 UI detail 360 dark function '
          'redraws the chart, clear restores it '
          'pixel identical',
          shots.get('detail_fn') != shots.get('detail_base')
          and shots.get('detail_back')
          == shots.get('detail_base'), shots)
    geo_checks('detail 360 dark', loc, 360)


def ui_320(pw):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', 'Light')])
    probe(FAKE + "rb.stage_detail(1042)\nRESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    loc2 = {}
    try:
        ctx = browser.new_context(
            viewport={'width': 320, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'BT AND ROR SYMBOLIC FUNCTIONS')
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r110-settings-320-light.png')
        scroll_to(pg, 'ALARMS')
        loc2 = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r110-alarms-320-light.png')
    finally:
        browser.close()
        targeted_recover()
    fns = [i for i in loc.get('inputs', [])
           if i['ph'] == 'Empty: identity']
    check('UI settings 320 light symbolic fields '
          'stack inside the viewport',
          len(fns) >= 2
          and all(i['x'] + i['w'] <= 321 for i in fns),
          fns[:2])
    geo_checks('settings 320 light', loc, 320)
    btns = [b['t'] for b in loc2.get('btns', [])]
    check('HUNT-953 UI settings 320 light Clear '
          'All and Confirm Clear present',
          'Clear All' in btns
          and 'Confirm Clear' in btns, btns[:20])
    geo_checks('alarms 320 light', loc2, 320)



def _ds_col(ds_tag, col):
    return probe(FAKE + """
ds = system.tag.readBlocking(
    ['[default]Roastery/%s'])[0].value
vals = [ds.getValueAt(i, '%s')
        for i in range(ds.rowCount)]
RESULT = [v for v in vals if v is not None]
""" % (ds_tag, col))


def fixer_checks():
    # HUNT-968 + 957 + 959 pure doors.
    out = probe(FAKE + """
eqs = ['round(2.5)', 'round(3.5)',
       'round(-2.5)', 'round(0.125, 2)',
       'round(2.675, 2)', 'round(1234.5, -1)']
drawn, _n = rc.plotter_series(
    eqs + [''] * 3, [0.0], [300.0], [30.0])
fg = [(float(t), 300.0 + t / 10.0)
      for t in range(0, 601, 25)]
bg = list(fg)
dup_fg = []
for t, bt in fg:
    dup_fg.append((t, bt))
    dup_fg.append((t, bt + 10.0))
few = []
for t in range(0, 601, 60):
    for _i in range(3):
        few.append((float(t), 300.0 + t / 10.0))
deep = cur = []
for _i in range(150):
    nxt = [cur]
    cur = nxt
msgs = {}
for name, fn in (('literal', ra._literal),
                 ('native', ra._native),
                 ('hash', ra._json_for_hash),
                 ('rec', ra._rec_int_to_float)):
    try:
        fn(cur)
        msgs[name] = 'accepted'
    except ValueError:
        import sys as _s
        msgs[name] = str(_s.exc_info()[1])
    except Exception:
        import sys as _s
        msgs[name] = 'wrong: %r' % (
            _s.exc_info()[0],)
RESULT = {
 'round': [drawn[i][0] for i in range(6)],
 'sim_base': rb.bt_similarity(fg, 600, bg, 600),
 'sim_dup': rb.bt_similarity(
     dup_fg, 600, bg, 600),
 'sim_few': rb.bt_similarity(few, 600, bg, 600),
 'deep': msgs}
""")
    check('HUNT-968 pure: plotter round is '
          'banker, 2.5 to 2, -2.5 to -2, '
          '0.125 to 0.12, 2.675 to 2.67',
          out['round'] == [2.0, 4.0, -2.0, 0.12,
                           2.67, 1230.0], out)
    check('HUNT-957 pure: duplicate seconds '
          'collapse last-wins, n gate counts '
          'collapsed pairs',
          out['sim_base'] == 0.0
          and abs(out['sim_dup'] - 10.0) < 0.001
          and out['sim_few'] is None, out)
    check('HUNT-959 pure: deep legacy nesting '
          'refuses by name in literal, native, '
          'hash and rec writers, no recursion '
          'error',
          all('nested deeper than 100' in m
              for m in out['deep'].values()),
          out['deep'])

    # HUNT-954/956: axis edits restage detail
    # plotter k; auto fits the staged curve.
    targeted_recover()
    P.write_tags([(R + 'PlotterEquationsJson',
                   '["k"]')])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    k0 = _ds_col('DetailDS', 'plot1')
    probe(FAKE + """
s = mk(); s.view.custom.btAxisNote = ''
s.view.custom.rorAxisNote = ''
rc.bt_axis_submit(s, 'max', 600.0)
RESULT = 1
""")
    k1 = _ds_col('DetailDS', 'plot1')
    probe(FAKE + """
s = mk(); s.view.custom.rorAxisNote = ''
rc.ror_axis_submit(s, 'max', 30.0)
RESULT = 1
""")
    k2 = _ds_col('DetailDS', 'plot1')
    probe(FAKE + """
rc.apply_backup_settings(
    [('BtAxisMaxF', 520.0),
     ('RorAxisMax', 47.0)])
RESULT = 1
""")
    k3 = _ds_col('DetailDS', 'plot1')
    check('HUNT-954 detail: BT axis, RoR axis '
          'and backup axis restore each restage '
          'plotter k at once',
          k0 and abs(k0[0] - 370.0 / 47) < 0.001
          and k1 and abs(k1[0] - 450.0 / 47) < 0.001
          and k2 and abs(k2[0] - 450.0 / 30) < 0.001
          and k3 and abs(k3[0] - 370.0 / 47) < 0.001,
          (k0[:1], k1[:1], k2[:1], k3[:1]))
    # Auto: k fitted from the curve being
    # staged, function change included.
    P.write_tags([(R + 'RorAxisAuto', True)])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    ror_max = max(_ds_col('DetailDS', 'ror'))
    k_auto = _ds_col('DetailDS', 'plot1')
    set_fn('', 'x / 2')
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    ror_half = max(_ds_col('DetailDS', 'ror'))
    k_half = _ds_col('DetailDS', 'plot1')
    check('HUNT-956 detail: auto plotter k '
          'fits the staged curve, not the '
          'previous DetailDS, across a delta '
          'function change',
          k_auto and abs(
              k_auto[0] - 370.0
              / (int(ror_max) + 1)) < 0.001
          and k_half and abs(
              k_half[0] - 370.0
              / (int(ror_half) + 1)) < 0.001
          and k_half[0] > k_auto[0],
          (ror_max, k_auto[:1], ror_half,
           k_half[:1]))
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")

    # HUNT-960: ghost regeneration staging.
    orig = R81.tag(B + 'AlarmDefsJson')
    defs = json.dumps([
        {'name': 'User A', 'enabled': True,
         'guard': 'Charge', 'offsetSec': 0,
         'source': 'Time', 'cond': '>=',
         'value': 100.0, 'message': 'a',
         'action': 'Message'},
        {'name': 'Ghost Dry End', 'enabled': True,
         'guard': 'Charge', 'offsetSec': 0,
         'source': 'Time', 'cond': '>=',
         'value': 200.0, 'message': 'g',
         'action': 'Message'},
        {'name': 'User B', 'enabled': True,
         'guard': 'Charge', 'offsetSec': 0,
         'source': 'Time', 'cond': '>=',
         'value': 300.0, 'message': 'b',
         'action': 'Message'}])
    P.write_tags([(B + 'AlarmDefsJson', defs),
                  (B + 'BgPhaseDrySec', 240),
                  (B + 'BgPhaseFcSec', 480),
                  (B + 'BgPhaseDropSec', 600),
                  (B + 'State', 'Idle')])
    out = probe(FAKE + """
s = mk(); s.view.custom.alarmNote = ''
s.view.custom.alarmsDs = None
s.view.custom.alarmCount = 3
s.view.custom.alarmGuardLabel = ''
rc.alarm_editor_load(s, 2)
system.tag.writeBlocking(
    [rc.ALARM_EDITOR + '/Name',
     rc.ALARM_EDITOR + '/GuardAlarmIdx'],
    ['User B edited', 0])
rc.alarms_from_ghost(s)
idx = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/Idx'])[0].value
name = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/Name'])[0].value
gidx = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/GuardAlarmIdx']
)[0].value
names = [d['name'] for d in rc.alarm_definitions()]
# staged ghost alarm does not survive a
# regeneration at new seconds: reload 0
rc.alarm_editor_load(s, names.index(
    'Ghost Dry End'))
system.tag.writeBlocking(
    [rc.B + '/BgPhaseDrySec'], [250])
rc.alarms_from_ghost(s)
idx2 = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/Idx'])[0].value
name2 = system.tag.readBlocking(
    [rc.ALARM_EDITOR + '/Name'])[0].value
RESULT = {'idx': idx, 'name': name,
          'gidx': gidx, 'names': names,
          'idx2': idx2, 'name2': name2}
""")
    check('HUNT-960 alarms: ghost regen '
          'staging follows surviving identity '
          'with unsaved edit and guard pick, '
          'gone identity reloads index 0',
          out['names'][:2] == ['User A', 'User B']
          and out['idx'] == 1
          and out['name'] == 'User B edited'
          and out['gidx'] == 0
          and out['idx2'] == 0
          and out['name2'] == 'User A', out)
    P.write_tags([(B + 'AlarmDefsJson', orig),
                  (B + 'BgPhaseDrySec', -1),
                  (B + 'BgPhaseFcSec', -1),
                  (B + 'BgPhaseDropSec', -1)])
    targeted_recover()

    # HUNT-961: AUC delta through Dropped and
    # Cooling, dashed Idle and Complete.
    out = probe(FAKE + """
states = {}
for state in ('Dropped', 'Cooling',
              'Complete', 'Idle'):
    rc.write_members([('State', state),
                      ('BgDeviationText', '+1.0 F')])
    system.tag.writeBlocking(
        [rc.AUC_DELTA_TEXT_TAG], ['+12'])
    rc.update_bg_deviation(400.0, 600, 10.0)
    states[state] = [
        rc.read_members(
            ['BgDeviationText'])['BgDeviationText'],
        system.tag.readBlocking(
            [rc.AUC_DELTA_TEXT_TAG])[0].value]
RESULT = states
""")
    check('HUNT-961 AUC delta stands through '
          'Dropped and Cooling while deviation '
          'dashes, delta dashes Complete and '
          'Idle',
          out['Dropped'] == ['--', '+12']
          and out['Cooling'] == ['--', '+12']
          and out['Complete'] == ['--', '--']
          and out['Idle'] == ['--', '--'], out)
    targeted_recover()

    # HUNT-962: target scalar staging refresh.
    plan_orig = R81.tag(B + 'TargetPlanJson')
    scalars = ['TargetChargeTempF',
               'TargetDropSec', 'TargetDropTempF',
               'TargetDryEndSec',
               'TargetDryEndTempF', 'TargetFCSec',
               'TargetFCTempF']
    scalar_orig = dict(zip(
        scalars,
        R81.read_tags([B + m for m in scalars])))
    out = probe(FAKE + """
s = mk()
pts = rc.target_plan_points()
cur = rc.read_members(
    ['TargetChargeTempF'])['TargetChargeTempF']
rc.target_editor_load(s, 0)
system.tag.writeBlocking(
    [rc.TARGET_EDITOR + '/TempF'], [111.0])
rc.target_scalar_submit(
    s, 'TargetChargeTempF', float(cur) + 5.0,
    previous=float(cur))
staged0 = rc._target_editor_values()
rc.target_editor_load(s, 1)
system.tag.writeBlocking(
    [rc.TARGET_EDITOR + '/TempF'], [222.0])
cur2 = rc.read_members(
    ['TargetChargeTempF'])['TargetChargeTempF']
rc.target_scalar_submit(
    s, 'TargetChargeTempF', float(cur2) + 5.0,
    previous=float(cur2))
staged1 = rc._target_editor_values()
RESULT = {'pts0': pts[0], 'cur': cur,
          'staged0': staged0,
          'staged1': staged1}
""")
    check('HUNT-962 target scalar refreshes '
          'staging of the moved point, unsaved '
          'edit on another point preserved',
          abs(out['staged0'][2]
              - (out['cur'] + 5.0)) < 0.001
          and out['staged1'][0] == 1
          and out['staged1'][2] == 222.0, out)
    P.write_tags([(B + 'TargetPlanJson',
                   plan_orig)]
                 + [(B + m, scalar_orig[m])
                    for m in scalars])
    probe(FAKE + "rc.build_overlays()\n"
          "RESULT = 1\n")
    targeted_recover()

    # HUNT-964 partial ghost readout.
    P.write_tags([(B + 'BgPhaseDrySec', 240),
                  (B + 'BgPhaseFcSec', -1),
                  (B + 'BgPhaseDropSec', 600)])
    partial = probe(FAKE +
                    "RESULT = rc.bg_phase_readout()\n")
    P.write_tags([(B + 'BgPhaseDrySec', -1),
                  (B + 'BgPhaseFcSec', -1),
                  (B + 'BgPhaseDropSec', -1)])
    none_text = probe(
        FAKE + "RESULT = rc.bg_phase_readout()\n")
    check('HUNT-964 BgPhaseReadout partial '
          'ghost names staged and missing '
          'boundaries, no negative times',
          'Dry End 4:00' in partial
          and 'Drop 10:00' in partial
          and 'No FC Start in the ghost.'
              in partial
          and '-' not in partial
          and 'No ghost phase boundaries'
              in none_text,
          (partial, none_text))

    # HUNT-965 Custom show parallel (detail
    # chart door; live door static above).
    P.write_tags([(R + 'CustomAnnoShow', False)])
    out = probe(FAKE + """
doc = {'events': {'charge': {'t': 0},
                  'custom': [{'t': 300,
                              'name': 'Note',
                              'tempF': 380.0}]}}
chart = rb._detail_annotated_evs(
    doc, [], [], for_chart=True)
record = rb._detail_annotated_evs(doc, [], [])
RESULT = {'chart': [e[1] for e in chart],
          'record': [e[1] for e in record]}
""")
    check('HUNT-965 Custom show off drops '
          'the chart line and label like Fan '
          'and Heat, marks record keeps it',
          'NOTE' not in out['chart']
          and 'NOTE' in out['record'], out)
    targeted_recover()

    # HUNT-966 plan deviation past plan end.
    out = probe(FAKE + """
pts = rc.target_plan_points()
end = pts[-1][0]
now = system.date.now()
import java.util.Date as _Date
def at(sec):
    rc.write_members([
        ('State', 'Roasting'),
        ('StartTime', _Date(
            long(now.getTime() - sec * 1000))),
        ('BeanTempF', 400.0)])
    rc.update_plan_deviation(400.0)
    return rc.read_members(
        ['PlanDeviationText'])['PlanDeviationText']
RESULT = {'end': end,
          'inside': at(60),
          'past': at(int(end) + 600)}
""")
    check('HUNT-966 plan deviation tile '
          'reads inside the plan and dashes '
          'past the last drawn grid row',
          out['inside'] != '--'
          and out['past'] == '--', out)
    # Idle with no start time before recover
    # so reset_batch records no Reset row.
    probe(FAKE + "rc.write_members("
          "[('State', 'Idle'), "
          "('StartTime', None)])\nRESULT = 1\n")
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")


def ui_detail_320(pw):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   'Light')])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': 320, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'Offsets')
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS
            + '/r110-fixer-detail-320-light.png')
    finally:
        browser.close()
        targeted_recover()
    text = loc.get('text', '')
    check('HUNT-967 UI detail 320 light '
          'segment offset range caption and '
          'heal note present',
          's (0-3600)' in text
          and 'Offsets outside 0 to 3600 s '
              'reset to 180.' in text,
          [ln for ln in text.splitlines()
           if 'ffset' in ln][:6])
    geo_checks('detail 320 light', loc, 320)



def ui_fixer_dark(pw):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   'Dark')])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "RESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'RATE OF RISE AXIS')
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS
            + '/r110-fixer-settings-360-dark.png')
        scroll_to(pg, 'EVENT ANNOTATIONS')
        pg.screenshot(
            path=SHOTS
            + '/r110-fixer-anno-360-dark.png')
    finally:
        browser.close()
        targeted_recover()
    text = loc.get('text', '')
    check('HUNT-958/955 UI settings 360 dark '
          'fit excluded from auto fit named, '
          'axis readout live',
          'plan, phase, fit and projection RoR'
              in text
          and 'Axis now:' in text,
          [ln for ln in text.splitlines()
           if 'Axis now' in ln])
    geo_checks('fixer settings 360 dark', loc, 360)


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
             R + 'SelectedBatchNumber',
             R + 'AppSettings/ThemeMode',
             B + 'AlarmDefsJson']
    vals = dict(zip(paths, R81.read_tags(paths)))
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    check('restore: batches 1042-1048, Idle 1042, '
          'SimSeeking False, BtLabel BT, axis '
          '150/520, RoR manual 0/47, functions '
          'empty, ThemeMode System, alarm table '
          'verbatim, custom slots unnamed',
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
          and vals[R + 'SelectedBatchNumber'] == 1042
          and vals[R + 'AppSettings/ThemeMode']
          == 'System'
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
        pure_checks()
        dataset_checks()
        backup_checks()
        alarm_checks()
        fixer_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark', True,
                        'r110-settings-360-dark.png')
            ui_charts(pw)
            ui_320(pw)
            ui_fixer_dark(pw)
            ui_detail_320(pw)
        restore_checks()
    finally:
        R81.probe_teardown()
    print('R110 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
