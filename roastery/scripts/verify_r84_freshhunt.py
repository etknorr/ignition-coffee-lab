#!/usr/bin/env python3
"""Round 84 verification. Features: HUNT-625 PCHIP
smooth target plan plus plan RoR series and target
corridor (plan plus or minus 5 F dotted boundaries),
HUNT-626 Roast Again starting Fan and Heat from the
source batch's earliest stored sample. Plus fixes
from stress-testing round 83 (see docs)."""
import ast
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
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

B = R81.B
CORE = R81.CORE
BATCHES = R81.BATCHES
ARTISAN = R81.ARTISAN
BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r84-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
walk_dicts = R81.walk_dicts
tag = R81.tag
probe = R81.probe
FAKE = R81.FAKE
recover_workspace = R81.recover_workspace


def insert_doc(number, bean, doc, start='now()'):
    P.psql(
        "INSERT INTO batches (batch_number, roast_start, "
        "roast_end, bean_name, drop_temp_f, data) VALUES "
        "(%d, %s, now(), '%s', 410, '%s'::jsonb) "
        "ON CONFLICT (batch_number) DO UPDATE SET "
        "bean_name=EXCLUDED.bean_name, data=EXCLUDED.data, "
        "roast_start=EXCLUDED.roast_start"
        % (number, start, bean.replace("'", "''"),
           json.dumps(doc).replace("'", "''")))


def cleanup84():
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    for tbl in ('batch_events', 'batch_series',
                'batches'):
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 8890 AND 8899' % tbl)
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 1049 AND 1065' % tbl)
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R84%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R84%'")
    P.psql("DELETE FROM blend_recipes WHERE recipe_name "
           "LIKE 'R84%'")


def recover():
    recover_workspace()
    cleanup84()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/DetailAnalyzer/Sec',
                   -1),
                  (B + 'AnalyzerSec', -1),
                  (B + 'FanLevel', 5),
                  (B + 'HeatLevel', 5)])


# ------------------------------------------------------------ static
def static_checks():
    builder = src(BUILDER)
    tree = ast.parse(builder)
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) \
                and isinstance(node.value, ast.Constant):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in (
                        'CORE_CODE', 'BATCHES_CODE',
                        'ARTISAN_CODE'):
                    vals[t.id] = node.value.value
    for var, path in (('CORE_CODE', CORE),
                      ('BATCHES_CODE', BATCHES),
                      ('ARTISAN_CODE', ARTISAN)):
        check('builder %s matches project library' % var,
              vals.get(var) == src(path))
    files = sorted(glob.glob(VIEWS + '/*/view.json'))
    bad = []
    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in walk_dicts(doc):
            if isinstance(o, dict) and 'type' in o:
                dom = (o.get('events') or {}).get('dom')
                if dom and o.get('type') != 'ia.input.button':
                    bad.append(o.get('meta', {}).get('name'))
    check('BUTTON RULE: no non-button DOM event',
          not bad, bad[:5])
    check('views 30, named queries 24',
          len(files) == 30 and len(glob.glob(
              PROJ + '/ignition/named-query/Roastery'
              '/*/*/query.sql')) == 24)
    # HUNT-625 series pin: appended after proj in both
    # roots so series index bindings never shift; plan
    # family smooth False (PCHIP samples are the curve,
    # a second spline would overshoot knots).
    doc = json.load(open(VIEWS + '/RoastPage/view.json',
                         encoding='utf-8'))
    charts = [o for o in walk_dicts(doc)
              if isinstance(o, dict)
              and o.get('meta', {}).get('name')
              == 'RoastChart']
    ok = len(charts) == 2
    detail = []
    for c in charts:
        series = c['props']['series']
        values = [s['value'] for s in series]
        detail.append(values)
        ok = ok and values == [
            'bandDry', 'bandMai', 'bandDev', 'bandCool',
            'bg', 'bgRor', 'plan', 'bean', 'ror', 'proj',
            'planRor', 'planHi', 'planLo', 'phaseRor',
            'rorProj', 'plot1', 'plot2', 'plot3',
            'plot4', 'plot5', 'plot6', 'plot7',
            'plot8', 'plot9', 'aucBase', 'aucArea']
        fam = dict((s['value'], s) for s in series)
        ok = ok and all(
            fam[v]['smooth'] is False
            for v in ('plan', 'planRor', 'planHi',
                      'planLo'))
        ok = ok and fam['planRor']['advanced']['yAxis'] == 1
        ok = ok and fam['planHi']['line']['type'] == 'dotted'
        ok = ok and len(
            c['props']['appearance']['colorPalette']) == 26
    check('HUNT-625 pin: plan family series appended, '
          'smooth False, palette 24 (r104)', ok, detail)
    check('HUNT-625/626 pin: library shapes',
          'def _plan_slopes' in src(CORE)
          and 'def _plan_ror_at' in src(CORE)
          and 'PLAN_CORRIDOR_F = 5.0' in src(CORE)
          and '_start_levels' in src(BATCHES))
    scratch_build_check()


def scratch_build_check():
    tmp = tempfile.mkdtemp(prefix='r84scratch-')
    try:
        shutil.copy(BUILDER, tmp + '/build_roastery_v4.py')
        shutil.copy(REPO + '/roastery/scripts/'
                    'form_schema_template.json',
                    tmp + '/form_schema_template.json')
        built = tmp + '/out/Roastery'
        r = subprocess.run(
            [sys.executable, tmp + '/build_roastery_v4.py',
             '--output', built],
            capture_output=True, timeout=300)
        check('scratch build exits clean',
              r.returncode == 0,
              (r.stdout or b'')[-200:]
              + (r.stderr or b'')[-200:])
        diffs = []
        built_files = set()
        for root, _dirs, names in os.walk(built):
            for name in names:
                rel = os.path.relpath(
                    os.path.join(root, name), built)
                if '__pycache__' in rel:
                    continue
                built_files.add(rel)
                deployed = os.path.join(PROJ, rel)
                if not os.path.exists(deployed):
                    diffs.append('only built: ' + rel)
                elif open(os.path.join(root, name),
                          'rb').read() != open(
                              deployed, 'rb').read():
                    diffs.append('differs: ' + rel)
        for root, _dirs, names in os.walk(PROJ):
            for name in names:
                rel = os.path.relpath(
                    os.path.join(root, name), PROJ)
                if '__pycache__' in rel:
                    continue
                if rel not in built_files:
                    diffs.append('only deployed: ' + rel)
        check('builder matches deployed byte for byte '
              'except __pycache__',
              not diffs, diffs[:10])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ probes
def plan_checks():
    out = probe(FAKE + """
pts=[(0.0,200.0),(240.0,300.0),(510.0,385.0),
     (630.0,415.0)]
knots=[rc._plan_at(pts,t) for t,v in pts]
knot_ror=[round(rc._plan_ror_at(pts,t),1)
          for t,v in pts]
mid=rc._plan_at(pts,120.0)
# derivative continuity at interior knots
cont=[]
for t in (240.0,510.0):
    cont.append(abs(rc._plan_ror_at(pts,t-0.01)
                    -rc._plan_ror_at(pts,t+0.01)))
# monotone scan: never overshoots segment bounds
over=0.0
for i in range(len(pts)-1):
    lo=min(pts[i][1],pts[i+1][1])
    hi=max(pts[i][1],pts[i+1][1])
    s=pts[i][0]
    while s<=pts[i+1][0]:
        v=rc._plan_at(pts,s)
        over=max(over,lo-v,v-hi)
        s+=3.0
# non-monotonic plan: dip then rise
dip=[(0.0,200.0),(120.0,180.0),(300.0,320.0)]
dip_over=0.0
s=0.0
while s<=300.0:
    v=rc._plan_at(dip,s)
    if s<=120.0:
        dip_over=max(dip_over,180.0-v,v-200.0)
    else:
        dip_over=max(dip_over,180.0-v,v-320.0)
    s+=2.0
dip_knot_ror=rc._plan_ror_at(dip,120.0)
# two point plan is exactly linear, constant RoR
two=[(0.0,200.0),(600.0,410.0)]
two_vals=[rc._plan_at(two,s) for s in (0,150,300,600)]
two_ror=[rc._plan_ror_at(two,s) for s in (0,300,600)]
# outside span clamps temp, RoR 0
clamp=(rc._plan_at(pts,-30.0),rc._plan_at(pts,900.0),
       rc._plan_ror_at(pts,-30.0),
       rc._plan_ror_at(pts,900.0))
# degenerate legacy spacing never raises
deg=[(0.0,200.0),(0.0,300.0),(300.0,385.0)]
deg_vals=[rc._plan_at(deg,s) for s in (0,150,300)]
deg_ror=rc._plan_ror_at(deg,150.0)
RESULT={'knots':knots,'knot_ror':knot_ror,'mid':mid,
        'cont':cont,'over':over,'dip_over':dip_over,
        'dip_knot_ror':dip_knot_ror,
        'two_vals':two_vals,'two_ror':two_ror,
        'clamp':clamp,'deg_vals':deg_vals,
        'deg_ror':deg_ror}
""")
    check('HUNT-625: PCHIP knots exact, knot RoR, '
          'mid-segment smooth read',
          out['knots'] == [200.0, 300.0, 385.0, 415.0]
          and out['knot_ror'] == [27.9, 21.6, 16.5, 13.8]
          and abs(out['mid'] - 253.2) < 0.5, out)
    check('HUNT-625: derivative continuous, monotone '
          'no overshoot, dip plan bounded, knot slope 0',
          max(out['cont']) < 0.1 and out['over'] <= 0.001
          and out['dip_over'] <= 0.001
          and abs(out['dip_knot_ror']) < 0.001, out)
    check('HUNT-625: two point linear, clamp outside, '
          'degenerate spacing safe',
          out['two_vals'] == [200.0, 252.5, 305.0, 410.0]
          and all(abs(r - 21.0) < 0.001
                  for r in out['two_ror'])
          and out['clamp'] == [200.0, 415.0, 0.0, 0.0]
          and out['deg_vals'][-1] == 385.0, out)
    recover()


def overlay_checks():
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0,200),(240,300),(510,385),
                    (630,415)])
rc.write_members([('StartTime',system.date.now())])
rc.build_overlays()
ds=system.tag.readBlocking([rc.TARGET_DS])[0].value
cols=list(ds.columnNames)
rows=[]
for i in range(ds.rowCount):
    rows.append([ds.getValueAt(i,c) for c in cols[1:]])
live=system.tag.readBlocking([rc.LIVE_DS])[0].value
RESULT={'cols':cols,'rows':rows,
        'live_cols':list(live.columnNames)}
""")
    rows = out['rows']
    corr_ok = all(
        abs(r[1] - (r[0] + 5.0)) < 0.001
        and abs(r[2] - (r[0] - 5.0)) < 0.001
        for r in rows)
    check('HUNT-625: overlay corridor plus/minus 5, '
          'plan RoR column, endpoint exact',
          out['cols'] == ['t_stamp', 'plan', 'planHi',
                          'planLo', 'planRor']
          and corr_ok
          and rows[0][0] == 200.0
          and rows[-1][0] == 415.0
          and abs(rows[0][3] - 27.9) < 0.2
          and abs(rows[-1][3] - 13.8) < 0.2, out['cols'])
    # HUNT-864 (round 104): plot cols, 30 total.
    # HUNT-1011 (round 114): auc pair, 32 total.
    check('HUNT-625: LiveCurveDS 32 columns appended',
          out['live_cols'] == [
              't_stamp', 't_label', 't_sec', 'bean', 'ror',
              'fan', 'heat', 'bg', 'bgRor', 'plan', 'proj',
              'bandDry', 'bandMai', 'bandDev', 'bandCool',
              'planHi', 'planLo', 'planRor', 'bgDelta',
              'phaseRor', 'rorProj',
              'plot1', 'plot2', 'plot3', 'plot4',
              'plot5', 'plot6', 'plot7', 'plot8',
              'plot9', 'aucBase', 'aucArea'],
          out['live_cols'])
    recover()


def roast_again_checks():
    insert_doc(8891, 'R84 Levels', {
        'batchNumber': 8891, 'beanName': 'R84 Levels',
        'metadata': {'BeanName': 'R84 Levels',
                     'ChargeWeightG': 200.0},
        'events': {}})
    # earliest sample fan 7 heat 3, later rows differ;
    # insert out of order to prove min-offset read
    P.psql("INSERT INTO batch_series (batch_number,"
           "t_offset_sec,bean_temp_f,fan_level,"
           "heat_level) VALUES (8891,60,250.0,5,5),"
           "(8891,0,200.0,7,3),(8891,300,340.0,9,9)")
    out = probe(FAKE + """
rc.reset_batch()
s=mk()
s.view.custom.selBatchNumber=8891
try:
    rb.roast_again(s)
except:
    pass
RESULT={'ws':ws()}
""")
    w = out['ws']
    check('HUNT-626: Roast Again stages starting '
          'Fan 7 Heat 3 from earliest sample',
          w['FanLevel'] == 7 and w['HeatLevel'] == 3
          and w['BeanName'] == 'R84 Levels', out)
    recover()
    # curveless / null levels leave 5 and 5 standing
    insert_doc(8892, 'R84 Nulls', {
        'batchNumber': 8892, 'beanName': 'R84 Nulls',
        'metadata': {'BeanName': 'R84 Nulls',
                     'ChargeWeightG': 200.0},
        'events': {}})
    P.psql("INSERT INTO batch_series (batch_number,"
           "t_offset_sec,bean_temp_f) VALUES "
           "(8892,0,200.0),(8892,60,250.0)")
    out = probe(FAKE + """
rc.reset_batch()
s=mk()
s.view.custom.selBatchNumber=8892
try:
    rb.roast_again(s)
except:
    pass
RESULT={'ws':ws()}
""")
    w = out['ws']
    check('HUNT-626: null starting levels keep '
          'reset defaults 5 and 5',
          w['FanLevel'] == 5 and w['HeatLevel'] == 5, out)
    recover()


def hunt_checks():
    out = probe(FAKE + """
pts=[(float(t),200.0+0.5*t) for t in range(0,631,10)]
rors=[(float(t),30.0) for t in range(0,631,10)]
s=mk()
rc.analyzer_mark_capture(s,'A',pts,rors,120,1049,
                         epoch=3)
a1=s.view.custom.analyzerMarkA
# no points clears the pair (post reset shape)
rc.analyzer_mark_capture(s,'A',[],[],120,1049,epoch=4)
cleared=(s.view.custom.analyzerMarkA,
         s.view.custom.analyzerMarkText)
# stale epoch pair clears at guard, same number
s2=mk()
rc.analyzer_mark_capture(s2,'A',pts,rors,120,1049,
                          epoch=3)
rc.analyzer_mark_capture(s2,'B',pts,rors,300,1049,
                          epoch=4)
epoch_pair=(s2.view.custom.analyzerMarkA,
            s2.view.custom.analyzerMarkB,
            s2.view.custom.analyzerMarkText)
# batch 0 pair meets a real batch
s3=mk()
rc.analyzer_mark_capture(s3,'A',pts,rors,120,0)
rc.analyzer_mark_capture(s3,'B',pts,rors,300,1050)
zero_pair=(s3.view.custom.analyzerMarkA,
           s3.view.custom.analyzerMarkB)
# gap marks fabricate nothing
gap_pts=[(float(t),200.0+0.5*t)
         for t in range(0,101,10)]+[
         (float(t),200.0+0.5*t)
         for t in range(400,601,10)]
gap_text=rc.analyzer_mark_delta(
    gap_pts,[(t,30.0) for t,v in gap_pts],200,300)
RESULT={'a1':a1,'cleared':cleared,
        'epoch_pair':epoch_pair,'zero_pair':zero_pair,
        'gap_text':gap_text}
""")
    check('HUNT-627: no-points clears marks, epoch '
          'and batch-zero staleness, gap honesty',
          out['a1'] == 120
          and out['cleared'][0] == -1
          and out['epoch_pair'][0] == -1
          and out['epoch_pair'][1] == 300
          and out['zero_pair'][0] == -1
          and out['zero_pair'][1] == 300
          and out['gap_text']
              == 'Marks outside the curve.', out)
    recover()
    out = probe(FAKE + """
doc={'events':{'dryEnd':{'t':240,'tempF':300.0}},
     'turningPoint':{'t':90,'tempF':180.0}}
null_temp=rb._apply_tp(
    {'events':{},'turningPoint':None},
    {'Ev_tp_t':'01:30','Ev_tp_tempF':''})
# bound moved earlier in same save, TP untouched
doc2={'events':{'dryEnd':{'t':60,'tempF':250.0}},
      'turningPoint':{'t':90,'tempF':180.0}}
moved=rb._apply_tp(
    doc2,{'Ev_tp_t':'01:30','Ev_tp_tempF':180.0},
    {'dryEnd':{'t':240,'tempF':300.0}})
# legacy: original bound already before stored TP
doc3={'events':{'dryEnd':{'t':60,'tempF':250.0}},
      'turningPoint':{'t':90,'tempF':180.0}}
legacy=rb._apply_tp(
    doc3,{'Ev_tp_t':'01:30','Ev_tp_tempF':180.0},
    {'dryEnd':{'t':60,'tempF':250.0}})
RESULT={'null_temp':null_temp,'moved':moved,
        'legacy':legacy,'doc3':doc3['turningPoint']}
""")
    check('HUNT-628: TP temp required, bound moved '
          'refuses, legacy bypass stands',
          'temp is required' in (out['null_temp'] or '')
          and 'before Dry End' in (out['moved'] or '')
          and out['legacy'] is None
          and out['doc3'] == {'t': 90, 'tempF': 180.0},
          out)
    recover()
    out = probe(FAKE + """
dense=[(float(t),200.0+0.5*t)
       for t in range(0,601,10)]
sparse=[(0.0,210.0),(600.0,510.0)]
slot_data=[
 {'slot':'A','number':1,'points':dense,
  'rors':dict((t,30.0) for t,v in dense)},
 {'slot':'B','number':2,'points':sparse,
  'rors':{0.0:30.0,600.0:30.0}},
 {'slot':'C','number':3,
  'points':[(float(t),210.0+0.5*t)
            for t in range(0,601,10)],
  'rors':{300.0:60.0}}]
RESULT=rb.compare_pairwise_rmse(
    slot_data,{'A':0,'B':0,'C':0})
""")
    check('HUNT-629: RMSE coverage, two sample curve '
          'omitted, RoR minimum',
          'A-B' not in out
          and out.get('A-C', {}).get('bt') == 10.0
          and out.get('A-C', {}).get('ror') is None,
          out)
    recover()


def defect_checks():
    plan_checks()
    overlay_checks()
    roast_again_checks()
    hunt_checks()


# ------------------------------------------------------------ UI
def _click(pg, btn):
    pg.mouse.click(btn['x'], btn['y'])


def ui_roast(pw, width, theme, shot):
    recover()
    probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0,200),(240,300),(510,385),
                    (630,415)])
now=system.date.now()
for t in range(0,631,30):
    rc.append_curve_sample(t,now,200.0+0.34*t,20.4,5,5)
rc.write_members([('StartTime',now),
                  ('BatchNumber',1042)])
rc.build_overlays()
RESULT=1
""")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(BASE + '/',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        btns = R81._buttons(pg)
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-625 UI %s: RoastPage plan corridor '
              'fits width, no overlap' % shot,
              overflow <= width + 1
              and not R81._overlaps(btns),
              (overflow, R81._overlaps(btns)))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_roast(pw, 360, 'Dark',
                 'r84-plan-360-dark')
        ui_roast(pw, 320, 'Light',
                 'r84-plan-320-light')


def restore_baseline():
    cleanup84()
    R81.restore_baseline()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/SelectedBatchNumber',
                   1042),
                  ('[default]Roastery/DetailAnalyzer/Sec',
                   -1),
                  (B + 'AnalyzerSec', -1),
                  (B + 'FanLevel', 5),
                  (B + 'HeatLevel', 5)])
    time.sleep(0.6)


def final_checks():
    R81.final_checks()
    check('final: ProjectionLineText idle',
          tag('[default]Roastery/ProjectionLineText')
          == 'Proj: --')


def main():
    static_checks()
    R81.probe_setup()
    try:
        try:
            defect_checks()
        except Exception:
            import traceback
            check('defect_checks completed', False,
                  traceback.format_exc()[-700:])
            recover()
        try:
            ui_checks()
        except Exception:
            import traceback
            check('ui section completed', False,
                  traceback.format_exc()[-700:])
            recover()
    finally:
        R81.probe_teardown()
    try:
        restore_baseline()
        final_checks()
    except Exception:
        import traceback
        check('restore and final completed', False,
              traceback.format_exc()[-700:])
    print('R84 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
