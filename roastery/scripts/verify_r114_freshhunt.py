#!/usr/bin/env python3
"""Round 114 verification. HUNT-1011 AUC Show
Area shading (Artisan AUCshowFlag, statistics.py
Show Area checkbox, canvas.py drawAUC: polygon
over the BT curve, alpha 0.3, palette aucarea
#767676, only when not recording and DROP
exists). Roastery shades the exact AUC integral
region, begin event to Drop above the resolved
base, as a stacked aucBase plus aucArea pair
because the canvas area fill runs to the axis
floor with no baseline prop. LiveCurveDS 30 to
32 columns, DetailDS 17 to 19, root tag
AucShowArea default off riding the settings
backup, Settings AUC toggle plus strict submit
doors for begin, base and base-from-event.
Fixer HUNT-1012 to 1020: Mixed Drop exemption
past due-blocked Fan and Heat and past a
showing BT countdown, standing due prompt
clear on due-off outside Roasting, lead
stepper 5 s grid, Settings lead copy naming
the ramp lookahead exception, compare RMSE
bounded over a restored huge span, AUC target
ghost coverage, container AUCbegin fallback,
collapsed restore notes cap, calc tiny
nonzero less-than form. Deploy, static guards
and scratch build byte identical zero
exclusions, pure stack points
and detail definition, live and detail
producers, backup strict carry and junk
refusal, round 113 per-kind due prompt and lead
stress in combination, UI 360 dark and 320
light with spacing and centering measured live,
lab restore. Comparator curve-kind and BBP rows
were not built this round. Not the full battery.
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
import verify_r113_freshhunt as R113  # noqa: E402
from api27m import api  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
SHOTS = LAB + '/r114-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R109.FAKE
NEW_TAGS = [('AucShowArea', 'Boolean', False)]

# Own geometry helper (visual QA skill: do not
# alias an earlier round helper unchanged). Keeps
# the btns, offs, sw and text fields the shared
# geo_checks reads, and adds the Show area field
# gaps measured edge to edge from bounding boxes:
# caption bottom to checkbox top (roast-gap-8,
# token --roast-space-2 is 8px) and checkbox left
# minus caption left (column field, flush).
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
  let cap = null;
  for (const e of document.querySelectorAll('*')) {
    if ((e.innerText || '').trim().toUpperCase()
        === 'SHOW AREA ON CHARTS'
        && e.children.length === 0) {
      const r = e.getBoundingClientRect();
      if (r.width > 0) cap = r;
    }
  }
  let gaps = null;
  if (cap) {
    let box = null;
    for (const e of document.querySelectorAll(
        'input[type=checkbox], .ia_checkbox, '
        + '[class*=checkbox]')) {
      const r = e.getBoundingClientRect();
      if (r.width > 0 && r.y >= cap.y
          && r.y < cap.y + 120
          && Math.abs(r.x - cap.x) < 80) {
        if (!box || r.y < box.y) box = r;
      }
    }
    if (box) {
      gaps = {
        cap_to_box: box.y - (cap.y + cap.height),
        box_left_minus_cap: box.x - cap.x,
        box_w: box.width, box_h: box.height};
    }
  }
  const ovs = [...document.querySelectorAll(
    '.ia_qualityOverlay')].filter(e => {
      const r = e.getBoundingClientRect();
      return r.width > 0 && r.height > 0; }).length;
  return {btns: btns, offs: offs, gaps: gaps,
          ovs: ovs,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 90000)};
}"""


def targeted_recover():
    R113.targeted_recover()
    try:
        P.write_tags([(R + 'AucShowArea', False)])
    except Exception as exc:
        print('r114 recover writes:', exc)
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


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def charts(view):
    out = []
    for o in R81.walk_dicts(view):
        if isinstance(o, dict) \
                and o.get('type') \
                == 'ia.canvas-charts.line' \
                and any(s.get('value') == 'aucArea'
                        for s in o['props']
                        .get('series', [])):
            out.append(o)
    return out


def static_checks():
    core = src(R81.CORE)
    batches = src(REPO + '/roastery/project/Roastery'
                  '/ignition/script-python/roastery'
                  '/batches/code.py')
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-1011 static: number, readers and '
          'tag in library, builder mirror and setup, '
          'backup row strict, dataset shapes 32/19',
          'HUNT-1011' in core and 'HUNT-1011' in batches
          and 'HUNT-1011' in builder
          and "mem('AucShowArea'" in setup
          and "('AucShowArea', 'bool', None, None)"
              in core
          and "'aucBase', 'aucArea'" in core
          and "'aucBase', 'aucArea'" in batches
          and 'auc_area_points' in core
          and '_auc_area_definition' in batches)
    roast = json.load(open(VIEWS + '/RoastPage/view.json'))
    detail = json.load(open(
        VIEWS + '/BatchDetail/view.json'))
    rc = charts(roast)
    dc = charts(detail)
    def pair_ok(node, live):
        series = node['props']['series']
        pair = series[-2:]
        pc = node.get('propConfig', {})
        idx = len(series) - 2
        exprs = [pc.get('props.series[%d].visible' % i, {})
                 .get('binding', {}).get('config', {})
                 .get('expression', '')
                 for i in (idx, idx + 1)]
        return ([s['value'] for s in pair]
                == ['aucBase', 'aucArea']
                and [s['label'] for s in pair]
                == ['Base', 'AUC']
                and [s['area']['opacity'] for s in pair]
                == [0.0, 0.3]
                and all(s['line']['width'] == 0
                        and s['visible'] is True
                        for s in pair)
                and node['props'].get('stackGroups')
                == [{'series': [idx, idx + 1]}]
                and all('AucShowArea' in e
                        for e in exprs)
                and (all("!= 'Roasting'" in e
                         for e in exprs)
                     if live else True)
                and all(' and {' not in e
                        for e in exprs))
    check('HUNT-1011 static charts: stack pair on '
          'both roast and both detail charts, hidden '
          'at default, roast gated while Roasting',
          len(rc) == 2 and len(dc) == 2
          and all(pair_ok(n, True) for n in rc)
          and all(pair_ok(n, False) for n in dc),
          (len(rc), len(dc)))
    view = json.load(open(VIEWS + '/SettingsAuc/view.json'))
    names = ('AucShowAreaCheck', 'AucBeginDropdown',
             'AucBaseNum', 'AucBaseEvCheck')
    found = dict((n, find_all(view['root'], n))
                 for n in names)
    text = json.dumps(view)
    check('HUNT-1011 static view: Show area '
          'checkbox, strict submit doors, copy names '
          'Artisan semantics and deviations',
          all(len(found[n]) == 1 for n in names)
          and 'Show area on charts' in text
          and 'AUCshowFlag' in text
          and 'drawAUC' in text
          and 'never while roasting' in text
          and 'saved with the' in text
          and 'auc_setting_submit' in text
          and "rebuild" not in text
          and 'display_toggle_submit' in text)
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
    changed = [BUILDER, R81.CORE,
               REPO + '/roastery/project/Roastery'
               '/ignition/script-python/roastery'
               '/batches/code.py',
               REPO + '/roastery/scripts/'
                      'setup_roastery_v4_tags.py',
               VIEWS + '/SettingsAuc/view.json',
               VIEWS + '/RoastPage/view.json',
               VIEWS + '/BatchDetail/view.json',
               os.path.abspath(__file__)]
    dashed = [p for p in changed
              if b'\xe2\x80\x94' in open(p, 'rb').read()]
    check('no em dashes in changed files',
          not dashed, dashed)
    R81.scratch_build_check()


PURE = """
res = {}
pts = [(0.0, 400.0), (60.0, 200.0), (120.0, 300.0),
       (180.0, 420.0), (240.0, 430.0)]
# Begin 90 interpolates 250, drop 210
# interpolates 425; delta clips below base.
res['stack'] = rc.auc_area_points(
    pts, 90, 212.0, 210)
res['cols'] = rc.auc_area_columns(
    pts, 90, 212.0, 210)
# Junk doors read no shading.
res['junk'] = [
    rc.auc_area_points(pts, True, 212.0, 210),
    rc.auc_area_points(pts, '90', 212.0, 210),
    rc.auc_area_points(pts, 90, None, 210),
    rc.auc_area_points(pts, 90, 212.0, 90),
    rc.auc_area_points(pts, 90, 212.0, 60),
    rc.auc_area_points([], 0, 212.0, 210),
    rc.auc_area_points(
        [(0.0, 'x'), (60.0, True)], 0, 212.0, 210)]
# Duplicate second last wins, measured delta
# unclamped past the axis top.
res['dup'] = rc.auc_area_points(
    [(0.0, 300.0), (60.0, 300.0), (60.0, 700.0),
     (120.0, 700.0)], 0, 212.0, 120)
# Begin before first sample, drop past last:
# no fabricated endpoints.
res['edges'] = rc.auc_area_points(
    [(60.0, 300.0), (120.0, 400.0)], 0, 212.0, 600)
# Detail definition doors.
doc = {'events': {
           'charge': {'t': 0, 'tempF': 400.0},
           'dryEnd': {'t': 300, 'tempF': 320.0},
           'fcStart': {'t': 480, 'tempF': 390.0},
           'drop': {'t': 600, 'tempF': 420.0}},
       'turningPoint': {'t': 60, 'tempF': 180.0},
       'aucDetail': {'begin': 'TP', 'baseF': 212.0,
                     'fromEvent': False}}
dpts = [(0.0, 400.0), (60.0, 180.0), (600.0, 420.0)]
res['def_tp'] = rb._auc_area_definition(doc, dpts)
doc2 = dict(doc)
doc2['aucDetail'] = {'begin': 'Dry End',
                     'baseF': 212.0,
                     'fromEvent': True}
res['def_from_event'] = rb._auc_area_definition(
    doc2, dpts)
doc3 = dict(doc)
doc3.pop('aucDetail')
res['def_legacy'] = rb._auc_area_definition(
    doc3, dpts)
doc4 = {'events': {'charge': {'t': 0,
                              'tempF': 400.0}},
        'aucDetail': {'begin': 'TP',
                      'baseF': 212.0}}
res['def_no_drop'] = rb._auc_area_definition(
    doc4, dpts)
doc5 = {'events': {
            'charge': {'t': 0, 'tempF': 400.0},
            'drop': {'t': '600', 'tempF': 420.0}},
        'aucDetail': {'begin': 'Charge',
                      'baseF': 212.0}}
res['def_junk_drop'] = rb._auc_area_definition(
    doc5, dpts)
doc6 = {'events': {
            'charge': {'t': 0, 'tempF': 400.0},
            'dryEnd': {'t': True, 'tempF': 320.0},
            'drop': {'t': 600, 'tempF': 420.0}},
        'aucDetail': {'begin': 'Dry End',
                      'baseF': 212.0}}
res['def_junk_begin'] = rb._auc_area_definition(
    doc6, dpts)
RESULT = res
"""


def pure_checks():
    targeted_recover()
    out = probe(FAKE + PURE)
    check('HUNT-1011 stack points: begin and drop '
          'interpolate, delta clips below base, '
          'base carries through',
          out['stack'] == [[90.0, 212.0, 38.0],
                           [120.0, 212.0, 88.0],
                           [180.0, 212.0, 208.0],
                           [210.0, 212.0, 213.0]],
          out['stack'])
    check('HUNT-1011 columns bucket onto the grid',
          out['cols'][0].get('90') == 212.0
          or out['cols'][0].get(90) == 212.0,
          out['cols'])
    check('HUNT-1011 junk doors: bool, string, '
          'missing base, drop at or before begin, '
          'empty and junk points shade nothing',
          out['junk'] == [[], [], [], [], [], [],
                          []],
          out['junk'])
    check('HUNT-1011 duplicate second last wins, '
          'delta unclamped at 488 over base',
          out['dup'] == [[0.0, 212.0, 88.0],
                         [60.0, 212.0, 488.0],
                         [120.0, 212.0, 488.0]],
          out['dup'])
    check('HUNT-1011 edges: no fabricated '
          'endpoints outside the samples',
          out['edges'] == [[60.0, 212.0, 88.0],
                           [120.0, 212.0, 188.0]],
          out['edges'])
    check('HUNT-1011 detail definition: saved TP '
          'and fixed base, from-event base, legacy '
          'charge base from zero',
          out['def_tp'] == [60.0, 212.0, 600.0]
          and out['def_from_event']
              == [300.0, 320.0, 600.0]
          and out['def_legacy'] == [0.0, 400.0, 600.0],
          out)
    check('HUNT-1011 detail definition junk: no '
          'drop, string drop and bool begin read '
          'no shading',
          out['def_no_drop'] is None
          and out['def_junk_drop'] is None
          and out['def_junk_begin'] is None,
          out)
    targeted_recover()


PRODUCER = """
res = {}
def seed_curve(state, drop):
    rows = []
    for t, bt in [(0, 400.0), (60, 180.0),
                  (120, 260.0), (180, 320.0),
                  (240, 380.0), (300, 410.0),
                  (360, 350.0)]:
        rows.append([float(t), None, bt, 0.0, 5, 5])
    ds = system.dataset.toDataSet(
        rc.CURVE_COLS, rows)
    system.tag.writeBlocking([rc.CURVE_SAMPLES], [ds])
    rc.write_members([
        ('State', state),
        ('AucBegin', 'TP'),
        ('AucBaseTempF', 212.0),
        ('AucBaseFromEvent', False),
        ('TurningPointElapsedSec', 60),
        ('TurningPointTempF', 180.0),
        ('DropElapsedSec', drop),
        ('DropTempF', 410.0)])
def live_cols():
    ds = system.tag.readBlocking([rc.LIVE_DS])[0].value
    out = {}
    for i in range(ds.rowCount):
        b = ds.getValueAt(i, 'aucBase')
        a = ds.getValueAt(i, 'aucArea')
        if b is not None or a is not None:
            out[int(ds.getValueAt(i, 't_sec'))] = [b, a]
    return [list(ds.columnNames), out]
def detail_cols():
    ds = system.tag.readBlocking(
        [rb.DETAIL_DS])[0].value
    out = {}
    for i in range(ds.rowCount):
        b = ds.getValueAt(i, 'aucBase')
        a = ds.getValueAt(i, 'aucArea')
        if b is not None or a is not None:
            out[int(ds.getValueAt(i, 't_sec'))] = [b, a]
    return [list(ds.columnNames), out]
# Off at Complete: shipped chart, columns empty.
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [False])
seed_curve('Complete', 300)
rc.build_live_curve()
res['off'] = live_cols()
# On at Complete: shade TP 60 to Drop 300, the
# cooling sample at 360 excluded.
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [True])
rc.build_live_curve()
res['on'] = live_cols()
# On while Roasting: Artisan not-recording gate.
seed_curve('Roasting', 300)
rc.build_live_curve()
res['roasting'] = live_cols()
# On, no Drop stamp: no shading.
seed_curve('Complete', -1)
rc.build_live_curve()
res['no_drop'] = live_cols()
# Detail producer off and on over batch 1042.
seed_curve('Complete', 300)
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [False])
rb.stage_detail(1042)
res['detail_off'] = detail_cols()
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [True])
rb.stage_detail(1042)
res['detail_on'] = detail_cols()
doc = rb.get_batch(1042)['document']
res['detail_def'] = rb._auc_area_definition(
    doc, [(0.0, 300.0), (600.0, 400.0)])
# Toggle submit rebuilds both datasets at once.
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [False])
rc.build_live_curve()
rb.stage_detail(1042)
res['toggle'] = rc.display_toggle_submit(
    None, rc.AUC_SHOW_AREA_TAG, True, False,
    'auc')
res['toggle_live'] = live_cols()[1]
res['toggle_detail'] = detail_cols()[1]
res['toggle_off'] = rc.display_toggle_submit(
    None, rc.AUC_SHOW_AREA_TAG, False, True,
    'auc')
res['toggle_live_off'] = live_cols()[1]
res['toggle_detail_off'] = detail_cols()[1]
# Strict AUC setting submit: junk refuses, the
# tag keeps its value; a real edit redraws.
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [True])
rc.build_live_curve()
res['submit_junk'] = [
    rc.auc_setting_submit(None, 'AucBegin',
                          'Nope', 'TP'),
    rc.auc_setting_submit(None, 'AucBaseTempF',
                          'hot', 212.0),
    rc.auc_setting_submit(None, 'AucBaseFromEvent',
                          'yes', False),
    rc.auc_setting_submit(None, 'AucBegin',
                          'Charge', None)]
res['submit_kept'] = [
    rc.read_members(['AucBegin'])['AucBegin'],
    rc.read_members(['AucBaseTempF'])['AucBaseTempF']]
res['submit_base'] = rc.auc_setting_submit(
    None, 'AucBaseTempF', 300.0, 212.0)
res['submit_live'] = live_cols()[1]
rc.write_members([('State', 'Idle'),
                  ('DropElapsedSec', -1)])
RESULT = res
"""


def producer_checks():
    targeted_recover()
    out = probe(FAKE + PRODUCER, timeout=90)
    check('HUNT-1011 live off: 32 columns, auc '
          'pair empty, shipped chart exact',
          len(out['off'][0]) == 32
          and out['off'][0][-2:]
              == ['aucBase', 'aucArea']
          and out['off'][1] == {},
          out['off'])
    on = dict((int(k), v)
              for k, v in out['on'][1].items())
    check('HUNT-1011 live on at Complete: shade '
          'TP to Drop above 212, cooling excluded',
          on.get(60) == [212.0, 0.0]
          and on.get(300) == [212.0, 198.0]
          and 360 not in on
          and all(v[0] == 212.0
                  for v in on.values()),
          on)
    check('HUNT-1011 live gates: Roasting and no '
          'Drop shade nothing',
          out['roasting'][1] == {}
          and out['no_drop'][1] == {},
          (out['roasting'][1], out['no_drop'][1]))
    check('HUNT-1011 detail producer: 19 columns, '
          'off empty, on follows the saved '
          'definition',
          len(out['detail_off'][0]) == 19
          and out['detail_off'][0][-2:]
              == ['aucBase', 'aucArea']
          and out['detail_off'][1] == {}
          and (out['detail_on'][1] != {}
               or out['detail_def'] is None),
          (out['detail_off'], out['detail_on'],
           out['detail_def']))
    check('HUNT-1011 toggle submit rebuilds live '
          'and detail at once, off clears both',
          out['toggle'] is True
          and out['toggle_live'] != {}
          and out['toggle_off'] is True
          and out['toggle_live_off'] == {}
          and out['toggle_detail_off'] == {},
          out)
    sub = dict((int(k), v) for k, v
               in out['submit_live'].items())
    check('HUNT-1011 setting submit: junk and '
          'load echo refuse, base edit redraws the '
          'shading under the new base',
          out['submit_junk'] == [False] * 4
          and out['submit_kept'] == ['TP', 212.0]
          and out['submit_base'] is True
          and sub.get(300) == [300.0, 110.0],
          out)
    targeted_recover()


BACKUP = """
res = {}
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [True])
settings = rc.backup_settings()
res['carried'] = settings.get('AucShowArea')
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [False])
pairs = rc.validate_backup_settings(
    {'AucShowArea': True})
res['pairs'] = pairs
rc.apply_backup_settings(pairs)
res['restored'] = system.tag.readBlocking(
    [rc.AUC_SHOW_AREA_TAG])[0].value
res['junk'] = []
for bad in ({'AucShowArea': 'yes'},
            {'AucShowArea': 1},
            {'AucShowArea': True,
             'PlaybackAidLeadSec': 999}):
    try:
        rc.validate_backup_settings(bad)
        res['junk'].append('accepted')
    except ValueError:
        res['junk'].append('refused')
# Round 113 combination: due toggles and lead
# ride the same backup, strict as before.
res['combo'] = rc.validate_backup_settings(
    {'AucShowArea': True,
     'PlaybackDueFan': False,
     'PlaybackAidLeadSec': 10})
RESULT = res
"""


def backup_checks():
    targeted_recover()
    out = probe(FAKE + BACKUP)
    check('HUNT-1011 backup: toggle carried, '
          'restores on, junk string and int refuse '
          'whole',
          out['carried'] is True
          and out['pairs'] == [['AucShowArea', True]]
          and out['restored'] is True
          and out['junk'] == ['refused'] * 3,
          out)
    check('HUNT-1011 with round 113 backup: due '
          'toggle and lead validate beside Show '
          'Area, out of range lead still refuses',
          sorted(out['combo'])
              == [['AucShowArea', True],
                  ['PlaybackAidLeadSec', 10],
                  ['PlaybackDueFan', False]],
          out)
    targeted_recover()


STRESS = """
res = {}
def setup(events, due=(True, True, True),
          aid=(True, True, True), lead=30):
    system.tag.writeBlocking(
        [rc.BACKGROUND_EVENTS_TAG,
         rc.PLAYBACK_TRIGGER_TAG,
         rc.PLAYBACK_AID_LEAD_TAG,
         rc.PLAYBACK_DUE_TAGS['Fan'],
         rc.PLAYBACK_DUE_TAGS['Heat'],
         rc.PLAYBACK_DUE_TAGS['Drop'],
         rc.PLAYBACK_AID_TAGS['Fan'],
         rc.PLAYBACK_AID_TAGS['Heat'],
         rc.PLAYBACK_AID_TAGS['Drop']],
        [system.util.jsonEncode(events), 'Time',
         lead, due[0], due[1], due[2],
         aid[0], aid[1], aid[2]])
    rc.write_members([
        ('PlaybackEnabled', True),
        ('State', 'Roasting'),
        ('_PlaybackFiredJson', ''),
        ('PlaybackActive', False),
        ('PlaybackText', ''),
        ('FanLevel', 5), ('HeatLevel', 5),
        ('TurningPointElapsedSec', 60)])
def text():
    return rc.read_members(
        ['PlaybackText'])['PlaybackText']
FAN300 = {'t': 300.0, 'kind': 'Fan', 'level': 6,
          'from': 5, 'bt': 350.0}
HEAT310 = {'t': 310.0, 'kind': 'Heat', 'level': 7,
           'from': 5, 'bt': 355.0}
# Standing due prompt survives Show Area toggle
# rebuilds both ways (no playback evaluation in
# either producer).
setup([FAN300, HEAT310])
rc.evaluate_playback(320.0, 300)
res['due'] = text()
rc.display_toggle_submit(
    None, rc.AUC_SHOW_AREA_TAG, True, False,
    'auc')
res['due_after_on'] = text()
rc.display_toggle_submit(
    None, rc.AUC_SHOW_AREA_TAG, False, True,
    'auc')
res['due_after_off'] = text()
# Aid countdown with editable lead survives the
# toggle, and a due-off kind still consumes
# silently while Show Area is on.
setup([FAN300], lead=10)
rc.evaluate_playback(320.0, 295)
res['countdown'] = text()
rc.display_toggle_submit(
    None, rc.AUC_SHOW_AREA_TAG, True, False,
    'auc')
res['countdown_after'] = text()
setup([FAN300, HEAT310], due=(False, True, True))
rc.evaluate_playback(320.0, 300)
res['due_off_silent'] = text()
rc.evaluate_playback(330.0, 310)
res['next_due'] = text()
rc.write_members([('State', 'Idle'),
                  ('PlaybackActive', False),
                  ('PlaybackText', '')])
RESULT = res
"""


def stress_checks():
    targeted_recover()
    out = probe(FAKE + STRESS, timeout=90)
    check('round 113 stress: standing due prompt '
          'survives Show Area toggle rebuilds',
          out['due'] == 'Background: Fan 6'
          and out['due_after_on'] == out['due']
          and out['due_after_off'] == out['due'],
          out)
    check('round 113 stress: lead 10 countdown '
          'survives the toggle, due-off Fan still '
          'consumes silently with Show Area on, Heat countdown shows',
          out['countdown'] == 'In 5s: Fan 6'
          and out['countdown_after']
              == out['countdown']
          and out['due_off_silent'] == 'In 10s: Heat 7'
          and out['next_due'] == 'Background: Heat 7',
          out)
    targeted_recover()



FIXER_PLAYBACK = """
FAN_DEC = {'t': 300.0, 'kind': 'Fan', 'level': 4,
           'from': 6, 'bt': 380.0}
HEAT_INC = {'t': 350.0, 'kind': 'Heat',
            'level': 7, 'from': 5, 'bt': 390.0}
DROP400 = {'t': 400.0, 'kind': 'Drop',
           'level': None, 'bt': 410.0}
# Shape A: Fan BT triggered beyond its degree
# lead, Heat time due blocked behind it, Drop
# due by time behind both.
setup([FAN_DEC, HEAT_INC, DROP400], mode='Mixed')
rc.evaluate_playback(360.0, 400)
res['a_drop'] = text()
res['a_fired'] = fired()
# Heat due off: consumed silently in Mixed
# even behind the blocker, Drop still prompts.
setup([FAN_DEC, HEAT_INC, DROP400], mode='Mixed',
      due=(True, False, True))
rc.evaluate_playback(360.0, 400)
res['a_heat_off'] = text()
res['a_heat_off_fired'] = fired()
# Drop due off: consumed behind the blocked
# Heat, nothing prompts, and Fan still prompts
# first when its temp crosses (ghost order).
setup([FAN_DEC, HEAT_INC, DROP400], mode='Mixed',
      due=(True, True, False))
rc.evaluate_playback(360.0, 400)
res['a_drop_off'] = text()
res['a_drop_off_fired'] = fired()
rc.evaluate_playback(385.0, 410)
res['a_drop_off_fan'] = text()
# Junk NaN live temp: Drop by time still fires.
setup([FAN_DEC, HEAT_INC, DROP400], mode='Mixed')
rc.evaluate_playback(float('nan'), 400)
res['a_nan'] = text()
# Ghost order otherwise: no Drop, the due Heat
# waits behind the Fan, then Fan prompts first.
setup([FAN_DEC, HEAT_INC], mode='Mixed')
rc.evaluate_playback(360.0, 400)
res['a_heat_waits'] = text()
rc.evaluate_playback(385.0, 410)
res['a_fan_first'] = text()
# Shape B: Fan inside its degree lead showing
# a countdown, Drop due by time behind it.
setup([FAN_DEC, DROP400], mode='Mixed')
rc.evaluate_playback(370.0, 400)
res['b_drop'] = text()
res['b_fired'] = fired()
# Aid off and aid dismissed variants.
setup([FAN_DEC, DROP400], mode='Mixed',
      aid=(False, True, True))
rc.evaluate_playback(370.0, 400)
res['b_aid_off'] = text()
setup([FAN_DEC, DROP400], mode='Mixed')
rc.write_members([('_PlaybackFiredJson',
    system.util.jsonEncode(
        ['aid:' + rc._playback_key(FAN_DEC)]))])
rc.evaluate_playback(370.0, 400)
res['b_dismissed'] = text()
# Drop due off behind the showing Fan
# countdown: consumed, countdown stands.
setup([FAN_DEC, DROP400], mode='Mixed',
      due=(True, True, False))
rc.evaluate_playback(370.0, 400)
res['b_drop_off'] = text()
res['b_drop_off_fired'] = fired()
# Drop countdown behind a beyond lead blocker
# at elapsed 380, lead 30: the HUNT-891 rule
# stands for countdowns, only the due Drop
# jumps the blocker. Fan countdown inside its
# lead still shows while Drop is not due.
setup([FAN_DEC, DROP400], mode='Mixed', lead=30)
rc.evaluate_playback(360.0, 380)
res['b_drop_countdown_waits'] = text()
rc.evaluate_playback(360.0, 400)
res['b_drop_due_jumps'] = text()
setup([FAN_DEC, DROP400], mode='Mixed', lead=30)
rc.evaluate_playback(370.0, 380)
res['b_fan_countdown'] = text()
RESULT = res
"""


def fixer_playback_checks():
    targeted_recover()
    out = probe(FAKE + R113.SETUP + FIXER_PLAYBACK,
                timeout=90)
    check('HUNT-1012 shape A: Drop due by time '
          'in Mixed prompts past a beyond lead Fan '
          'and a due blocked Heat, neither consumed',
          out['a_drop'] == 'Background: Drop now'
          and len(out['a_fired']) == 1,
          out)
    check('HUNT-1012 variants: Heat due off '
          'consumed behind the blocker with Drop '
          'prompting, Drop due off consumed behind '
          'the blocked Heat and Fan prompts first '
          'on crossing, NaN temp still drops',
          out['a_heat_off']
              == 'Background: Drop now'
          and len(out['a_heat_off_fired']) == 2
          and out['a_drop_off'] == ''
          and len(out['a_drop_off_fired']) == 1
          and out['a_drop_off_fan']
              == 'Background: Fan 4'
          and out['a_nan'] == 'Background: Drop now',
          out)
    check('HUNT-1012 ghost order kept: due Heat '
          'waits behind the Fan with no Drop '
          'behind it, Fan prompts first',
          out['a_heat_waits'] == ''
          and out['a_fan_first']
              == 'Background: Fan 4',
          out)
    check('HUNT-1012 shape B: Drop due prompts '
          'past a showing Fan BT countdown, aid '
          'off and aid dismissed alike, Drop due '
          'off consumed behind the countdown',
          out['b_drop'] == 'Background: Drop now'
          and len(out['b_fired']) == 1
          and out['b_aid_off']
              == 'Background: Drop now'
          and out['b_dismissed']
              == 'Background: Drop now'
          and out['b_drop_off'] == 'In 10F: Fan 4'
          and len(out['b_drop_off_fired']) == 1,
          out)
    check('HUNT-1012 countdown decision: Drop '
          'countdown behind a beyond lead blocker '
          'waits under HUNT-891 at elapsed 380 '
          'lead 30, the due Drop jumps at 400, '
          'Fan countdown shows while Drop not due',
          out['b_drop_countdown_waits'] == ''
          and out['b_drop_due_jumps']
              == 'Background: Drop now'
          and out['b_fan_countdown']
              == 'In 10F: Fan 4',
          out)
    targeted_recover()


FIXER_REST = """
# HUNT-1013 standing due prompt, due off
# outside Roasting, every state.
res['states'] = []
for state in ('Dropped', 'Cooling', 'Complete',
              'Idle'):
    setup([FAN300])
    rc.evaluate_playback(320.0, 300)
    standing = text()
    rc.write_members([('State', state),
                      ('StartTime', None)])
    rc.display_toggle_submit(
        None, rc.PLAYBACK_DUE_TAGS['Fan'],
        False, True, 'aid')
    res['states'].append([state, standing, text()])
# Other kind off and aid off leave it standing
# outside Roasting; a direct evaluation with
# its own due off clears it too.
setup([FAN300])
rc.evaluate_playback(320.0, 300)
rc.write_members([('State', 'Complete'),
                  ('StartTime', None)])
rc.display_toggle_submit(
    None, rc.PLAYBACK_DUE_TAGS['Heat'],
    False, True, 'aid')
res['other_off'] = text()
rc.display_toggle_submit(
    None, rc.PLAYBACK_AID_TAGS['Fan'],
    False, True, 'aid')
res['aid_off'] = text()
system.tag.writeBlocking(
    [rc.PLAYBACK_DUE_TAGS['Fan']], [False])
rc.evaluate_playback(320.0, 310)
res['direct_eval'] = text()
# HUNT-1014 lead stepper grid.
rc.write_members([('State', 'Idle'),
                  ('StartTime', None),
                  ('PlaybackActive', False),
                  ('PlaybackText', '')])
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [5])
res['grid'] = [rc.playback_aid_lead_step(-5),
               rc.playback_aid_lead_step(5),
               rc.playback_aid_lead_step(5),
               rc.playback_aid_lead_step(-5)]
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [6])
res['off_grid_up'] = rc.playback_aid_lead_step(5)
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [6])
res['off_grid_down'] = rc.playback_aid_lead_step(-5)
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [58])
res['near_ceil'] = [rc.playback_aid_lead_step(5),
                    rc.playback_aid_lead_step(-5)]
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [10])
res['big_steps'] = [rc.playback_aid_lead_step(25),
                    rc.playback_aid_lead_step(-30),
                    rc.playback_aid_lead_step(-100),
                    rc.playback_aid_lead_step(100)]
RESULT = res
"""


FIXER_MATH = """
import time as _time
res = {}
# HUNT-1016 compare RMSE exact on normal data
# and bounded over a restored huge span.
def slot(name, number, off, extra=None):
    pts = [(float(t), 200.0 + 0.3 * t + off)
           for t in range(0, 601, 10)]
    if extra is not None:
        pts.append(extra)
    return {'slot': name, 'number': number,
            'points': pts,
            'rors': dict((float(t), 20.0 + off / 2.5)
                         for t in range(0, 601, 10))}
normal = rb.compare_pairwise_rmse(
    [slot('A', 1, 0.0), slot('B', 2, 5.0)],
    {'A': 0, 'B': 0})
res['rmse_normal'] = normal.get('A-B')
t0 = _time.time()
huge = rb.compare_pairwise_rmse(
    [slot('A', 1, 0.0, (2147483647.0, 400.0)),
     slot('B', 2, 5.0, (2147483647.0, 405.0))],
    {'A': 0, 'B': 0})
res['rmse_huge'] = huge.get('A-B')
res['rmse_huge_sec'] = _time.time() - t0
# Sparse huge span alone: no fabricated pair,
# and fast.
t0 = _time.time()
res['rmse_sparse'] = rb.compare_pairwise_rmse(
    [{'slot': 'A', 'number': 1,
      'points': [(0.0, 200.0),
                 (2147483647.0, 400.0)],
      'rors': {}},
     {'slot': 'B', 'number': 2,
      'points': [(0.0, 205.0),
                 (2147483647.0, 405.0)],
      'rors': {}}],
    {'A': 0, 'B': 0})
res['rmse_sparse_sec'] = _time.time() - t0
# HUNT-1017 AUC target ghost coverage.
system.tag.writeBlocking(
    [rc.AUC_TARGET_FROM_BG_TAG,
     rc.BACKGROUND_DROP_TAG], [True, 600])
def ghost_target(pairs):
    system.tag.writeBlocking(
        [rc.BACKGROUND_JSON],
        [system.util.jsonEncode(pairs)])
    return rc.auc_target_fmin(
        {'AucTargetFMin': 1152.0}, 60, 212.0)
res['target_partial'] = ghost_target(
    [[300, 300.0], [600, 400.0]])
res['target_hole'] = ghost_target(
    [[60, 300.0], [180, 300.0], [480, 400.0],
     [600, 400.0]])
res['target_gap120'] = ghost_target(
    [[60, 300.0], [180, 300.0], [300, 300.0],
     [420, 300.0], [540, 300.0], [600, 300.0]])
res['target_gap121'] = ghost_target(
    [[60, 300.0], [181, 300.0], [300, 300.0],
     [420, 300.0], [540, 300.0], [600, 300.0]])
res['target_short'] = ghost_target(
    [[60, 300.0], [120, 300.0], [180, 300.0],
     [240, 300.0], [300, 300.0]])
# HUNT-1018 container AUCbegin fallback.
def trial(fn):
    try:
        return ['ok', fn()]
    except Exception as exc:
        return ['err', type(exc).__name__ + ': '
                + str(exc)]
def begin_of(comp, top=None):
    p = {'timex': [0, 60, 120, 180],
         'temp1': [70.0, 80.0, 90.0, 100.0],
         'temp2': [200.0, 250.0, 300.0, 350.0],
         'beans': 'Bean', 'computed': comp}
    if top is not None:
        p['AUCbegin'] = top
    doc, _pts, _params = ra.profile_to_batch(p, 0)
    return doc['aucDetail']['begin']
res['begin_list'] = trial(
    lambda: begin_of({'AUCbegin': ['TP']}))
res['begin_dict'] = trial(
    lambda: begin_of({'AUCbegin': {'x': 1}}))
res['begin_top_list'] = trial(
    lambda: begin_of({}, ['TP']))
res['begin_real'] = trial(
    lambda: begin_of({'AUCbegin': 'DE'}))
# HUNT-1019 collapsed notes cap, hunter shape
# scaled to the cap proof plus the full count
# arithmetic in the summary.
def bundle(n):
    return {'roasteryBackup': 2,
            'batches': [
                {'batchNumber': 9000 + i,
                 'beanName': 'X',
                 'document': {'beanName': 'X'},
                 'series': [
                     {'t': 0, 'bt': 200},
                     {'t': 60, 'bt': 300},
                     {'t': 60, 'bt': 310},
                     {'t': 120, 'bt': 400}]}
                for i in range(n)],
            'beanStock': [], 'blendRecipes': [],
            'roastSchedule': []}
plan = rb._plan_backup(bundle(5000))
res['collapsed_len'] = len(plan['collapsedNotes'])
res['collapsed_first'] = plan['collapsedNotes'][0]
res['collapsed_last'] = plan['collapsedNotes'][-1]
res['collapsed_chars'] = len(
    '; '.join(plan['collapsedNotes']))
plan3 = rb._plan_backup(bundle(3))
res['collapsed3'] = plan3['collapsedNotes']
# HUNT-1020 calc tiny nonzero.
res['calc'] = [
    rc._calc_format(0.0),
    rc._calc_format(rc.convert_weight(
        0.01, 'g', 'kg')),
    rc._calc_format(0.00004),
    rc._calc_format(-0.00001),
    rc._calc_format(0.00006),
    rc._calc_format(1.5),
    rc._calc_format(1234.56)]
RESULT = res
"""


def fixer_checks():
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    view = src(VIEWS + '/SettingsPlayback/view.json')
    check('HUNT-1012 to 1020 static: markers in '
          'builder and owning libraries, Settings '
          'lead copy names the ramp exception',
          all(('HUNT-%d' % n) in builder
              for n in range(1012, 1021))
          and all(('HUNT-%d' % n) in core
                  for n in (1012, 1013, 1014,
                            1015, 1017, 1020))
          and all(('HUNT-%d' % n) in batches
                  for n in (1016, 1019))
          and 'HUNT-1018' in artisan
          and 'lead plus the ramp lookahead'
              in view)
    fixer_playback_checks()
    targeted_recover()
    out = probe(FAKE + R113.SETUP + FIXER_REST,
                timeout=90)
    check('HUNT-1013 standing due prompt clears '
          'on due off in Dropped, Cooling, '
          'Complete and Idle through the toggle '
          'submit',
          all(row[1] == 'Background: Fan 6'
              and row[2] == ''
              for row in out['states']),
          out)
    check('HUNT-1013 other kind off and aid off '
          'leave the standing prompt outside '
          'Roasting, direct evaluation with its '
          'own due off clears it',
          out['other_off'] == 'Background: Fan 6'
          and out['aid_off'] == 'Background: Fan 6'
          and out['direct_eval'] == '',
          out)
    check('HUNT-1014 lead stepper keeps the 5 s '
          'grid through the floor, off grid values '
          'land on the grid, big steps and clamps '
          'unchanged',
          out['grid'] == [1, 5, 10, 5]
          and out['off_grid_up'] == 10
          and out['off_grid_down'] == 5
          and out['near_ceil'] == [60, 55]
          and out['big_steps'] == [35, 5, 1, 60],
          out)
    targeted_recover()
    out = probe(FAKE + FIXER_MATH, timeout=180)
    check('HUNT-1016 compare RMSE exact on '
          'normal data, BT 5.0 and RoR 2.0 over '
          '61 paired samples',
          out['rmse_normal'] is not None
          and abs(out['rmse_normal']['bt'] - 5.0)
              < 1e-9
          and abs(out['rmse_normal']['ror'] - 2.0)
              < 1e-9
          and out['rmse_normal']['n'] == 61,
          out)
    check('HUNT-1016 restored huge span bounded: '
          'point at 2147483647 reads outside the '
          'house span, RMSE exact and fast, '
          'sparse huge span reports no pair',
          out['rmse_huge'] == out['rmse_normal']
          and out['rmse_huge_sec'] < 5.0
          and out['rmse_sparse'] == {}
          and out['rmse_sparse_sec'] < 5.0,
          out)
    check('HUNT-1017 AUC target coverage: '
          'partial ghost and hole ghost fall back '
          'to typed 1152, gap 120 reads the ghost '
          '792, gap 121 and short ghost fall back',
          out['target_partial'] == 1152.0
          and out['target_hole'] == 1152.0
          and abs(out['target_gap120'] - 792.0)
              < 1e-9
          and out['target_gap121'] == 1152.0
          and out['target_short'] == 1152.0,
          out)
    check('HUNT-1018 container AUCbegin reads '
          'the fallback begin, list, dict and top '
          'level alike, a real DE still reads '
          'Dry End',
          out['begin_list'] == ['ok', 'TP']
          and out['begin_dict'] == ['ok', 'TP']
          and out['begin_top_list'] == ['ok', 'TP']
          and out['begin_real'] == ['ok', 'Dry End'],
          out)
    check('HUNT-1019 collapsed restore notes '
          'cap at 20 with a count summary over '
          '5000 duplicate batches, three notes '
          'stay verbatim',
          out['collapsed_len'] == 20
          and 'batch 9000' in out['collapsed_first']
          and '4981 more' in out['collapsed_last']
          and out['collapsed_chars'] < 2000
          and len(out['collapsed3']) == 3
          and 'batch 9002' in out['collapsed3'][-1],
          out)
    check('HUNT-1020 calc tiny nonzero reads '
          'the less than form at displayed '
          'precision, genuine zero and normal '
          'values unchanged',
          out['calc'] == ['0', '<0.0001', '<0.0001',
                          '>-0.0001', '0.0001',
                          '1.5', '1234.6'],
          out)
    targeted_recover()


SEED_LIVE = """
rows = []
for t, bt in [(0, 400.0), (60, 180.0),
              (120, 260.0), (180, 320.0),
              (240, 380.0), (300, 410.0),
              (360, 350.0)]:
    rows.append([float(t), None, bt, 0.0, 5, 5])
ds = system.dataset.toDataSet(rc.CURVE_COLS, rows)
system.tag.writeBlocking([rc.CURVE_SAMPLES], [ds])
rc.write_members([
    ('State', 'Complete'), ('AucBegin', 'TP'),
    ('AucBaseTempF', 212.0),
    ('AucBaseFromEvent', False),
    ('TurningPointElapsedSec', 60),
    ('TurningPointTempF', 180.0),
    ('DropElapsedSec', 300),
    ('DropTempF', 410.0)])
system.tag.writeBlocking([rc.AUC_SHOW_AREA_TAG],
                         [True])
rc.build_live_curve()
rb.stage_detail(1042)
RESULT = 1
"""


def ui(pw, width, theme, page, shot, scroll=None,
       seed=False):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   theme)])
    if seed:
        probe(FAKE + SEED_LIVE)
    else:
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
        if scroll:
            R110.scroll_to(pg, scroll)
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
    finally:
        browser.close()
        targeted_recover()
    R110.geo_checks('%s %d %s' % (page, width,
                                  theme.lower()),
                    loc, width)
    check('UI %s %d %s no quality overlays'
          % (page, width, theme.lower()),
          loc.get('ovs') == 0, loc.get('ovs'))
    return loc


def gap_checks(tag, loc):
    gaps = loc.get('gaps') or {}
    check('UI %s Show area spacing measured '
          'live: caption to checkbox %s px, left '
          'offset %s px' % (
              tag, gaps.get('cap_to_box'),
              gaps.get('box_left_minus_cap')),
          gaps.get('cap_to_box') is not None
          and 4 <= gaps['cap_to_box'] <= 14
          and abs(gaps.get(
              'box_left_minus_cap', 99)) <= 4,
          gaps)
    print('GAPS %s %s' % (tag, gaps))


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
             B + 'SimSeeking',
             R + 'AucShowArea',
             R + 'PlaybackDueFan',
             R + 'PlaybackDueHeat',
             R + 'PlaybackDueDrop',
             R + 'PlaybackAidLeadSec',
             R + 'AucLcdDelta',
             R + 'BtLabel',
             R + 'BtAxisMinF', R + 'BtAxisMaxF',
             R + 'RorAxisAuto',
             R + 'RorAxisMin', R + 'RorAxisMax',
             R + 'BackgroundCurveJson',
             R + 'BackgroundMainEventsJson',
             R + 'SelectedBatchNumber',
             R + 'CoolElapsedSec']
    vals = dict(zip(paths, R81.read_tags(paths)))
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    press = P.psql(
        "SELECT COUNT(*) FROM batch_events")
    check('restore: batches 1042-1048, 101 series, '
          '0 events, Idle 1042, Show Area off, due '
          'on, lead 30, axis and label defaults, '
          'ghost cleared, custom slots unnamed',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
              == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[B + 'SimSeeking'] is False
          and vals[R + 'AucShowArea'] is False
          and vals[R + 'PlaybackDueFan'] is True
          and vals[R + 'PlaybackDueHeat'] is True
          and vals[R + 'PlaybackDueDrop'] is True
          and vals[R + 'PlaybackAidLeadSec'] == 30
          and vals[R + 'AucLcdDelta'] is False
          and vals[R + 'BtLabel'] == 'BT'
          and vals[R + 'BtAxisMinF'] == 150.0
          and vals[R + 'BtAxisMaxF'] == 520.0
          and vals[R + 'RorAxisAuto'] is False
          and vals[R + 'RorAxisMin'] == 0.0
          and vals[R + 'RorAxisMax'] == 47.0
          and vals[R + 'BackgroundCurveJson']
              in ('', None)
          and vals[R + 'BackgroundMainEventsJson']
              in ('', None)
          and vals[R + 'SelectedBatchNumber'] == 1042
          and vals[R + 'CoolElapsedSec'] == -1
          and customs == [''] * 4
          and int(press) == 0,
          (counts, nums, vals, customs, press))


def main():
    static_checks()
    deploy()
    try:
        R109.capture_originals()
        targeted_recover()
        for _try in range(10):
            warm = probe(FAKE + "RESULT = {'warm': 1}\n")
            if warm == {'warm': 1}:
                break
            time.sleep(1.0)
        pure_checks()
        producer_checks()
        backup_checks()
        stress_checks()
        fixer_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            loc = ui(pw, 360, 'Dark', '/settings',
                     'r114-settings-360-dark.png',
                     scroll='SHOW AREA ON CHARTS')
            text = (loc.get('text') or '').lower()
            check('UI settings copy names Show area '
                  'and Artisan semantics',
                  'show area on charts' in text
                  and 'aucshowflag' in text
                  and 'lead plus the ramp lookahead'
                      in text,
                  [ln for ln in text.splitlines()
                   if 'show area' in ln][:4])
            gap_checks('settings 360 dark', loc)
            ui(pw, 360, 'Dark', '/',
               'r114-roast-360-dark.png', seed=True)
            ui(pw, 360, 'Dark', '/log/detail',
               'r114-detail-360-dark.png', seed=True)
            loc = ui(pw, 320, 'Light', '/settings',
                     'r114-settings-320-light.png',
                     scroll='SHOW AREA ON CHARTS')
            gap_checks('settings 320 light', loc)
            ui(pw, 320, 'Light', '/',
               'r114-roast-320-light.png', seed=True)
            ui(pw, 320, 'Light', '/log/detail',
               'r114-detail-320-light.png', seed=True)
        restore_checks()
    finally:
        targeted_recover()
        R81.probe_teardown()
    print('R114 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
