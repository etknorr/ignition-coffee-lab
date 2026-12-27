#!/usr/bin/env python3
"""Round 85 verification. Features: HUNT-630 live
phase gain and average RoR line, HUNT-631 charge
guidance from the most recent prior roast of the
staged bean. Fixes HUNT-632 to HUNT-639 from
stress-testing round 84 (analyzer guard startup,
drawn deviation agreement, Roast Again legacy joint
validation, legacy TP trap, start level bounds and
partial levels, stale Idle overlays, legacy junk
plan sanitize, Roast Again levels on bean change).
"""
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
SHOTS = LAB + '/r85-shots'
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


def cleanup85():
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    for tbl in ('batch_events', 'batch_series',
                'batches'):
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 8890 AND 8899' % tbl)
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 1049 AND 1065' % tbl)
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R85%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R85%'")
    P.psql("DELETE FROM blend_recipes WHERE recipe_name "
           "LIKE 'R85%'")


def recover():
    recover_workspace()
    cleanup85()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/PhaseGainLineText',
                   u'Dry -- \u00b7 Mai -- \u00b7 Dev --'),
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
    roast = json.load(open(VIEWS + '/RoastPage/view.json',
                           encoding='utf-8'))
    gain_labels = [o for o in walk_dicts(roast)
                   if isinstance(o, dict)
                   and o.get('meta', {}).get('name')
                   == 'PhaseGainLine']
    check('HUNT-630 pin: PhaseGainLine in both roots, '
          'fixed 20px, stats class',
          len(gain_labels) == 2
          and all(o['position']['basis'] == '20px'
                  and o['props']['style']['classes']
                  == 'roast-stats-line'
                  for o in gain_labels),
          len(gain_labels))
    meta = src(VIEWS + '/MetaCard/view.json')
    check('HUNT-631 pin: MetaCard Guide row',
          'Guide' in meta
          and 'charge_guide_text' in meta)
    check('HUNT-630/631/632/633 pins: library shapes',
          'def phase_gain_line_text' in src(CORE)
          and 'def _plan_drawn_at' in src(CORE)
          and 'def charge_guide_text' in src(BATCHES)
          and 'analyzer_mark_batch_guard' in src(CORE)
          .split('def main_startup')[1][:1400])
    scratch_build_check()


def scratch_build_check():
    tmp = tempfile.mkdtemp(prefix='r85scratch-')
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
def feature_checks():
    out = probe(FAKE + """
f=rc.phase_gain_line_text
idle=f('Idle',0,70,0,-1,0,-1,0,-1,0,-1,0)
# complete roast, greens recorded
full=f('Complete',630,415,70,90,176,240,300,510,385,
       630,415)
# live in Maillard, TP based drying
live=f('Roasting',400,340,0,90,176,240,300,-1,0,-1,0)
# no dry end, FC stamped: Dry and Mai absent
nodry=f('Roasting',600,400,0,90,176,-1,0,510,385,-1,0)
# early drop pre FC
early=f('Dropped',300,320,0,90,176,240,300,-1,0,300,320)
RESULT={'idle':idle,'full':full,'live':live,
        'nodry':nodry,'early':early}
""")
    check('HUNT-630: phase gain complete, greens '
          'drying, avg RoR per phase',
          out['full'] == u'Dry +230F 58/m \u00b7 '
          u'Mai +85F 19/m \u00b7 Dev +30F 15/m', out)
    check('HUNT-630: live Maillard, TP drying, '
          'absent phases, early drop',
          out['live'].startswith(u'Dry +124F 50/m')
          and u'Mai +40F 15/m' in out['live']
          and out['live'].endswith('Dev --')
          and out['nodry'].startswith(u'Dry -- \u00b7 '
                                      u'Mai --')
          and out['early'].endswith('Dev --')
          and out['idle'].startswith('Dry --'), out)
    recover()
    # charge guidance from most recent same bean
    insert_doc(8891, 'R85 Guide', {
        'batchNumber': 8891, 'beanName': 'R85 Guide',
        'metadata': {'BeanName': 'R85 Guide'},
        'turningPoint': {'t': 92, 'tempF': 176.0},
        'events': {
            'charge': {'t': 0, 'tempF': 402.0},
            'fcStart': {'t': 510, 'tempF': 385.0},
            'drop': {'t': 630, 'tempF': 415.0}}},
        start="now() - interval '2 days'")
    insert_doc(8892, 'r85 guide ', {
        'batchNumber': 8892, 'beanName': 'r85 guide ',
        'metadata': {'BeanName': 'r85 guide '},
        'events': {
            'charge': {'t': 0, 'tempF': 390.0},
            'drop': {'t': 600, 'tempF': 410.0}}},
        start="now() - interval '1 day'")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName','R85 Guide')])
guide=rb.charge_guide_text()
rc.write_members([('BeanName','R85 Never Roasted')])
none=rb.charge_guide_text()
RESULT={'guide':guide,'none':none}
""")
    # HUNT-681 (round 88): the pick is closest to
    # plan, so the fuller older roast wins over
    # the most recent folded bean batch.
    check('HUNT-631: charge guide closest to plan '
          'folded bean, marks named, no prior honest',
          out['guide'] == 'Batch 8891, closest to '
          'plan: charge 402F, TP 01:32 176F, '
          'FC 08:30 385F, drop 10:30 415F.'
          and out['none']
          == 'No prior roast of this bean.', out)
    recover()


def hunt_checks():
    out = probe(FAKE + """
# HUNT-632 main_startup runs the mark guard
rc.reset_batch()
s=mk()
s.view.custom.analyzerMarkA=120
s.view.custom.analyzerMarkB=300
s.view.custom.analyzerMarkText='stale'
s.view.custom.analyzerMarkBatch=1042
s.view.custom.analyzerMarkEpoch=-999
rc.main_startup(s)
guard=(s.view.custom.analyzerMarkA,
       s.view.custom.analyzerMarkText)
# HUNT-633 drawn chord agreement on a dip plan
dip=[(0.0,400.0),(90.0,180.0),(240.0,300.0),
     (510.0,385.0),(630.0,415.0)]
grid_exact=[abs(rc._plan_drawn_at(dip,t)
                -rc._plan_at(dip,t))
            for t in range(0,631,30)]
chord_mid=rc._plan_drawn_at(dip,75.0)
chord_expect=(rc._plan_at(dip,60.0)
              +rc._plan_at(dip,90.0))/2.0
exact75=rc._plan_at(dip,75.0)
RESULT={'guard':guard,'grid_max':max(grid_exact),
        'chord_mid':chord_mid,
        'chord_expect':chord_expect,
        'exact75':exact75}
""")
    check('HUNT-632: main_startup clears stale marks',
          out['guard'][0] == -1 and out['guard'][1] == '',
          out)
    check('HUNT-633: drawn plan exact on grid, chord '
          'between, differs from exact on dip',
          out['grid_max'] < 0.001
          and abs(out['chord_mid']
                  - out['chord_expect']) < 0.001
          and abs(out['chord_mid']
                  - out['exact75']) > 1.0, out)
    recover()
    out = probe(FAKE + """
# HUNT-633/637 overlay grid rows at Idle, plan edit
# lands without StartTime
rc.reset_batch()
rc.set_target_plan([(0,200),(240,300),(510,385),
                    (615,415)])
rc.build_overlays()
ds=system.tag.readBlocking([rc.TARGET_DS])[0].value
rows=ds.rowCount
last_plan=ds.getValueAt(rows-1,'plan')
# HUNT-638 junk legacy scalars read as default plan
rc.write_members([('TargetPlanJson',''),
                  ('TargetDropSec',2000000000),
                  ('TargetChargeTempF',float('nan'))])
junk=rc.target_plan_points()
rc.build_overlays()
ds2=system.tag.readBlocking([rc.TARGET_DS])[0].value
RESULT={'rows':rows,'last_plan':last_plan,
        'junk':junk,'junk_rows':ds2.rowCount}
""")
    check('HUNT-633/637: overlay grid rows at Idle, '
          'off-grid end held to grid row',
          out['rows'] == 22
          and out['last_plan'] == 415.0, out)
    check('HUNT-638: junk legacy plan defaults, '
          'overlay bounded',
          out['junk'] == [[0.0, 200.0], [240.0, 300.0],
                          [510.0, 385.0], [630.0, 415.0]]
          and out['junk_rows'] == 22, out)
    recover()
    out = probe(FAKE + """
# HUNT-635 legacy TP time no temp, untouched stands;
# moved time still refuses
doc={'events':{'dryEnd':{'t':240,'tempF':300.0}},
     'turningPoint':{'t':90,'tempF':None}}
untouched=rb._apply_tp(
    doc,{'Ev_tp_t':'01:30','Ev_tp_tempF':''})
doc2={'events':{'dryEnd':{'t':240,'tempF':300.0}},
      'turningPoint':{'t':90,'tempF':None}}
moved=rb._apply_tp(
    doc2,{'Ev_tp_t':'01:40','Ev_tp_tempF':''})
RESULT={'untouched':untouched,'moved':moved,
        'doc_tp':doc['turningPoint']}
""")
    check('HUNT-635: legacy TP untouched stands, '
          'moved refuses',
          out['untouched'] is None
          and 'temp is required' in (out['moved'] or '')
          and out['doc_tp'] == {'t': 90, 'tempF': None},
          out)
    recover()


def roast_again_checks():
    # HUNT-634 partial legacy target jointly invalid
    insert_doc(8893, 'R85 Partial', {
        'batchNumber': 8893, 'beanName': 'R85 Partial',
        'metadata': {'BeanName': 'R85 Partial',
                     'ChargeWeightG': 200.0},
        'target': {'dryEndSec': 600},
        'events': {}})
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0,200),(240,300),(510,385),
                    (630,415)])
s=mk()
s.view.custom.selBatchNumber=8893
try:
    rb.roast_again(s)
except:
    pass
pts=rc.target_plan_points()
RESULT={'pts':pts,'ws':ws()}
""")
    check('HUNT-634: partial legacy target writes '
          'nothing, workspace plan stands',
          out['pts'] == [[0.0, 200.0], [240.0, 300.0],
                         [510.0, 385.0], [630.0, 415.0]],
          out)
    recover()
    # HUNT-636 partial levels, earliest valid per level
    insert_doc(8894, 'R85 Levels', {
        'batchNumber': 8894, 'beanName': 'R85 Levels',
        'metadata': {'BeanName': 'R85 Levels',
                     'ChargeWeightG': 200.0},
        'events': {}})
    P.psql("INSERT INTO batch_series (batch_number,"
           "t_offset_sec,bean_temp_f,fan_level,"
           "heat_level) VALUES (8894,0,200.0,NULL,3),"
           "(8894,1,201.0,7,9),(8894,300,340.0,9,9)")
    out = probe(FAKE + """
rc.reset_batch()
s=mk()
s.view.custom.selBatchNumber=8894
try:
    rb.roast_again(s)
except:
    pass
RESULT={'ws':ws()}
""")
    w = out['ws']
    check('HUNT-636: partial start levels land per '
          'level from first minute',
          w['FanLevel'] == 7 and w['HeatLevel'] == 3, out)
    recover()
    # sparse curve first sample past a minute: no levels
    insert_doc(8895, 'R85 Sparse', {
        'batchNumber': 8895, 'beanName': 'R85 Sparse',
        'metadata': {'BeanName': 'R85 Sparse',
                     'ChargeWeightG': 200.0},
        'events': {}})
    P.psql("INSERT INTO batch_series (batch_number,"
           "t_offset_sec,bean_temp_f,fan_level,"
           "heat_level) VALUES (8895,300,340.0,9,2)")
    out = probe(FAKE + """
rc.reset_batch()
s=mk()
s.view.custom.selBatchNumber=8895
try:
    rb.roast_again(s)
except:
    pass
RESULT={'ws':ws()}
""")
    w = out['ws']
    check('HUNT-636: sparse curve stages no mid '
          'roast levels',
          w['FanLevel'] == 5 and w['HeatLevel'] == 5, out)
    recover()
    # HUNT-639 bean change supersedes staged levels
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName','R85 Levels'),
                  ('FanLevel',7),('HeatLevel',3)])
system.tag.writeBlocking(
    [rc.ROAST_AGAIN_SOURCE_TAG,
     rc.ROAST_AGAIN_OUTCOME_TAG],[8894,'outcome'])
rc.clear_roast_again_outcome(reset_levels=True)
RESULT={'ws':ws()}
""")
    w = out['ws']
    check('HUNT-639: superseded Roast Again levels '
          'reset to 5 and 5',
          w['FanLevel'] == 5 and w['HeatLevel'] == 5, out)
    recover()


def defect_checks():
    feature_checks()
    hunt_checks()
    roast_again_checks()


# ------------------------------------------------------------ UI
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
                  ('BatchNumber',1042),
                  ('State','Roasting'),
                  ('BeanName','R85 Guide'),
                  ('TurningPointElapsedSec',90),
                  ('TurningPointTempF',176.0),
                  ('DryEndElapsedSec',240),
                  ('DryEndTempF',300.0),
                  ('FirstCrackStartElapsedSec',510),
                  ('FirstCrackStartTempF',385.0),
                  ('BeanTempF',400.0)])
rc.build_overlays()
rc.update_stats_line()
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
        body = pg.evaluate('() => document.body.innerText')
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-630 UI %s: gain line fits width, '
              'no overlap' % shot,
              overflow <= width + 1
              and not R81._overlaps(btns)
              and 'Dry +124F' in body,
              (overflow, R81._overlaps(btns),
               body[:400]))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_roast(pw, 360, 'Dark',
                 'r85-gain-360-dark')
        ui_roast(pw, 320, 'Light',
                 'r85-gain-320-light')


def restore_baseline():
    cleanup85()
    R81.restore_baseline()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/PhaseGainLineText',
                   u'Dry -- \u00b7 Mai -- \u00b7 Dev --'),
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
    check('final: PhaseGainLineText idle',
          tag('[default]Roastery/PhaseGainLineText')
          == u'Dry -- \u00b7 Mai -- \u00b7 Dev --')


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
    print('R85 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
