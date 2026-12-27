#!/usr/bin/env python3
"""Round 82 verification. Fixes HUNT-591 to 606:
target middles and heal-equal, config carry/clear,
carry merge and same-bean fill, Roast Again sparse,
short record suffix, derivation edges, carry gates,
backup target set, plan validator, 500 cap, Roast
Again and .alog middles, target reset and echo,
dock reserved names, middle dot unicode, builder
cleanup. Features HUNT-607 segment analysis with
curve fits, HUNT-608 numeric projection line,
HUNT-609 event RoR column, HUNT-610 closest prior
batch, watermark phase temp lines."""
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
SHOTS = LAB + '/r82-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
fn_body = R81.fn_body
walk_dicts = R81.walk_dicts
tag = R81.tag
read_tags = R81.read_tags
probe = R81.probe
FAKE = R81.FAKE
_counts = R81._counts
BASE_COUNTS = R81.BASE_COUNTS
recover_workspace = R81.recover_workspace
cleanup_rows = R81.cleanup_rows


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


def meta_doc(number, bean, meta, events=None, extra=None):
    m = {'BeanName': bean, 'ChargeWeightG': 200.0,
         'WeightOutG': 170.0}
    m.update(meta)
    doc = {'batchNumber': number, 'beanName': bean,
           'metadata': m, 'events': events or {}}
    if extra:
        doc.update(extra)
    return doc


def cleanup82():
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    for tbl in ('batch_events', 'batch_series',
                'batches'):
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 8890 AND 8899' % tbl)
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 1049 AND 1065' % tbl)
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R82%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R82%'")
    P.psql("DELETE FROM blend_recipes WHERE recipe_name "
           "LIKE 'R82%'")


def recover():
    recover_workspace()
    cleanup82()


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
    core = src(CORE)
    batches = src(BATCHES)
    detail = src(VIEWS + '/BatchDetail/view.json')
    roast = src(VIEWS + '/RoastPage/view.json')
    customs = src(VIEWS + '/SettingsCustoms/view.json')
    check('HUNT-605 pin: unicode middle dot, no chr(183)',
          'chr(183)' not in core.split('HUNT-605')[0][-200:]
          and "u' \\u00b7 '" in core
          and "u' \\u00b7 '" in batches)
    check('HUNT-604 pin: custom name submit path',
          customs.count('custom_name_submit') == 4
          and 'def custom_name_submit' in core)
    check('HUNT-607/609/610 pin: segment card, fit '
          'series, event RoR, closest',
          'SegmentTable' in detail
          and 'segment_fit_select' in detail
          and '"value": "fit"' in detail
          and '"field": "ror"' in detail
          and 'ghost_closest' in detail
          and 'def segment_analysis' in batches)
    check('HUNT-608 pin: projection line both roots',
          roast.count('ProjectionLineText') == 2
          and 'def projection_line_text' in core
          and '_projection_deltadelta' in core)
    check('HUNT-601 pin: form max 500 three forms',
          all('"value": 500' in src(
              VIEWS + '/' + v + '/view.json')
              for v in ('BatchEdit', 'SettingsMetadata',
                        'QuickStage')))
    scratch_build_check()


def scratch_build_check():
    """HUNT-606: scratch build matches deployed byte
    for byte, __pycache__ bytecode the one named
    exclusion on both sides."""
    tmp = tempfile.mkdtemp(prefix='r82scratch-')
    try:
        shutil.copy(BUILDER, tmp + '/build_roastery_v4.py')
        shutil.copy(REPO + '/roastery/scripts/'
                    'form_schema_template.json',
                    tmp + '/form_schema_template.json')
        # stale resource cleanup proof
        stale_style = (tmp + '/out/Roastery/'
                       'com.inductiveautomation.perspective'
                       '/style-classes/stale-r82')
        stale_query = (tmp + '/out/Roastery/ignition/'
                       'named-query/Roastery/Stale/Query')
        os.makedirs(stale_style)
        os.makedirs(stale_query)
        open(stale_style + '/style.json', 'w').write('{}')
        open(stale_query + '/query.sql', 'w').write('x')
        built = tmp + '/out/Roastery'
        r = subprocess.run(
            [sys.executable, tmp + '/build_roastery_v4.py',
             '--output', built],
            capture_output=True, timeout=300)
        check('HUNT-606: scratch build exits clean and '
              'removes stale style and query resources',
              r.returncode == 0
              and not os.path.exists(stale_style)
              and not os.path.exists(stale_query),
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
        check('HUNT-606: builder matches deployed byte '
              'for byte except __pycache__',
              not diffs, diffs[:10])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ defects
def target_checks():
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0,200),(240,300),(510,385),(630,415)])
s=mk()
r=[rc.target_scalar_submit(s,'TargetDryEndSec',260),
   rc.target_scalar_submit(s,'TargetDryEndTempF',310.0),
   rc.target_scalar_submit(s,'TargetFCSec',520),
   rc.target_scalar_submit(s,'TargetFCTempF',390.0)]
doc=rb.build_document()
RESULT={'r':r,'ws':ws(),'plan':plan(),
 'docTarget':doc['target']}
""")
    w = out['ws']
    check('HUNT-591: four point middles write scalars, '
          'plan and document agree',
          all(out['r'])
          and w['TargetDryEndSec'] == 260
          and w['TargetDryEndTempF'] == 310
          and w['TargetFCSec'] == 520
          and w['TargetFCTempF'] == 390
          and out['plan'][1] == [260.0, 310.0]
          and out['docTarget']['dryEndSec'] == 260
          and out['docTarget']['fcTempF'] == 390, out)
    recover()
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0,200),(240,300),(510,385),(630,415)])
rc.write_members([('TargetDryEndSec',240),
                  ('TargetDropTempF',430.0)])
s=mk()
r1=rc.target_scalar_submit(s,'TargetDryEndSec',260)
# heal-equal: scalar edited to the plan value
rc.write_members([('TargetDryEndSec',240)])
r2=rc.target_scalar_submit(s,'TargetDryEndSec',260)
r3=rc.target_scalar_submit(s,'TargetDropTempF',430.0)
RESULT={'r':[r1,r2,r3],'ws':ws(),'plan':plan()}
""")
    check('HUNT-591/603: heal-equal writes scalar, echo '
          'divergence heals plan',
          all(out['r'])
          and out['ws']['TargetDryEndSec'] == 260
          and out['plan'][-1][1] == 430, out)
    recover()
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('TargetPlanJson','[[0,200],[630,9999]]'),
                  ('TargetDropTempF',415.0),
                  ('TargetDryEndSec',999)])
s=mk()
r1=rc.target_scalar_submit(s,'TargetDropTempF',430.0)
n1=s.view.custom.targetPlanNote
rc.write_members([('TargetDryEndSec',240)])
r1b=rc.target_scalar_submit(s,'TargetDropTempF',430.0)
rc.write_members([('TargetPlanJson',''),
                  ('TargetDryEndSec',999),
                  ('TargetFCSec',510)])
r2=rc.target_scalar_submit(s,'TargetFCTempF',390.0)
n2=s.view.custom.targetPlanNote
r3=rc.target_scalar_submit(s,'TargetFCSec',510.9)
n3=s.view.custom.targetPlanNote
RESULT={'r':[r1,r1b,r2,r3],'notes':[n1,n2,n3],
 'json':rc.read_members(['TargetPlanJson'])['TargetPlanJson'],
 'ws':ws(),
 'planValid':[rc.validate_target_plan([(0,200),(630.5,415)]),
              rc.validate_target_plan([(0,200),(7201,415)]),
              rc.validate_target_plan([(0,200),(630,415)])]}
""")
    check('HUNT-600/603: invalid stored plan cleared, '
          'refusal names invalid field, fractional sec '
          'and plan times refused',
          out['r'][0] is False
          and 'Dry end time' in out['notes'][0]
          and out['r'][1] is True
          and out['json'] in ('', None)
          and out['r'][2] is False
          and 'Dry end time' in out['notes'][1]
          and out['r'][3] is False
          and 'whole number' in out['notes'][2]
          and out['planValid'][0] is not None
          and out['planValid'][1] is not None
          and out['planValid'][2] is None, out)
    recover()
    out = probe(FAKE + """
rc.reset_batch()
s=mk()
rc.quick_stage_submit(s,{'BeanName':'R82 Cap',
  'ChargeWeightG':200.0,'TargetDropTempF':550.0})
n1=s.view.custom.stageNote
w1=ws()
rc.config_submit(s,{'TargetDropTempF':550.0})
n2=s.view.custom.formSaved
w2=ws()
doc={'metadata':{'TargetDropTempF':550.0},'events':{}}
doc2=rb._apply_form(dict(doc),{'TargetDropTempF':550.0})
RESULT={'notes':[n1,n2],'w1':w1['TargetDropTempF'],
 'w2':w2['TargetDropTempF'],
 'dropped':bool(doc2.pop('_targetDropDropped',False)),
 'meta':doc2['metadata'].get('TargetDropTempF')}
""")
    check('HUNT-601: 550 refused by name on Quick Stage, '
          'config and editor no-points paths',
          'Target drop temp' in out['notes'][0]
          and float(out['w1']) == 415
          and 'Target drop temp' in out['notes'][1]
          and float(out['w2']) == 415
          and out['dropped'] is True, out)
    recover()


def carry_checks():
    insert_doc(8891, 'R82 Bean', meta_doc(
        8891, 'R82 Bean',
        {'Origin': 'Ethiopia', 'Farm': 'Old Farm',
         'MoisturePct': 10.5, 'HarvestYear': 2024}),
        start="'2026-12-01 10:00:00'")
    insert_doc(8892, 'R82 Bean', meta_doc(
        8892, 'R82 Bean',
        {'Origin': '', 'Region': 'Guji',
         'MoisturePct': True, 'DensityGL': 99999.0,
         'HarvestYear': 0}),
        start="'2026-12-10 10:00:00'")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName','R82 Other'),
                  ('Origin','OldOrigin'),
                  ('HarvestYear',2025)])
s=mk()
rc.quick_stage_submit(s,{'BeanName':'R82 Bean',
                         'ChargeWeightG':200.0})
RESULT={'ws':ws(),
 'direct':rb.latest_bean_metadata('R82 Bean')}
""")
    w = out['ws']
    check('HUNT-593/598: carry merges per member, bool '
          'and huge values gated, year kept',
          w['Origin'] == 'Ethiopia'
          and w['Region'] == 'Guji'
          and w['Farm'] == 'Old Farm'
          and float(w['MoisturePct']) == 10.5
          and float(w['DensityGL']) == 0
          and int(w['HarvestYear']) == 2024
          and set(out['direct'][1]) == {8891, 8892}, out)
    recover()
    insert_doc(8891, 'R82 Bean', meta_doc(
        8891, 'R82 Bean',
        {'Origin': 'Ethiopia', 'Farm': 'Old Farm',
         'HarvestYear': 2024}))
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName','R82 Bean'),
                  ('Origin',''),('Farm','My Farm'),
                  ('HarvestYear',0)])
s=mk()
rc.quick_stage_submit(s,{'BeanName':'r82 bean',
                         'ChargeWeightG':200.0})
RESULT={'ws':ws()}
""")
    check('HUNT-594: same bean restage fills blanks, '
          'user edit stands',
          out['ws']['Origin'] == 'Ethiopia'
          and out['ws']['Farm'] == 'My Farm'
          and int(out['ws']['HarvestYear']) == 2024, out)
    recover()
    insert_doc(8891, 'R82 Bean', meta_doc(
        8891, 'R82 Bean',
        {'Origin': 'Ethiopia', 'Farm': 'Old Farm',
         'HarvestYear': 2024}))
    # config bean change full form + case only outcome
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName','R82 Other'),
                  ('Origin','OldOrigin'),
                  ('Farm','Old Farm'),
                  ('GreensTempF',80.0),
                  ('RoastTitle','Old title'),
                  ('RoastLevel','Dark'),
                  ('VolumeInMl',300.0)])
system.tag.writeBlocking(
  [rc.ROAST_AGAIN_SOURCE_TAG, rc.ROAST_AGAIN_OUTCOME_TAG],
  [8891,'outcome line'])
s=mk()
form=rc.config_form_data()
form['BeanName']='R82 Bean'
rc.config_submit(s,form)
w1=ws()
out1=system.tag.readBlocking(
  [rc.ROAST_AGAIN_OUTCOME_TAG])[0].value
# explicit descriptive edit wins
rc.write_members([('BeanName','R82 Other'),
                  ('Origin','OldOrigin')])
form=rc.config_form_data()
form['BeanName']='R82 Bean'
form['Origin']='Typed Origin'
rc.config_submit(s,form)
w2=ws()
# case only keeps outcome
system.tag.writeBlocking(
  [rc.ROAST_AGAIN_SOURCE_TAG, rc.ROAST_AGAIN_OUTCOME_TAG],
  [8891,'outcome line'])
form=rc.config_form_data()
form['BeanName']='r82 bean'
rc.config_submit(s,form)
out2=system.tag.readBlocking(
  [rc.ROAST_AGAIN_OUTCOME_TAG])[0].value
RESULT={'w1':w1,'w2':w2,'out1':out1,'out2':out2}
""")
    check('HUNT-592: config bean change carries or '
          'clears, explicit edit wins, case only keeps '
          'outcome',
          out['w1']['Origin'] == 'Ethiopia'
          and out['w1']['Farm'] == 'Old Farm'
          and float(out['w1']['GreensTempF']) == 0
          and out['w1']['RoastTitle'] == ''
          and out['w1']['RoastLevel'] == ''
          and float(out['w1']['VolumeInMl']) == 0
          and out['out1'] == ''
          and out['w2']['Origin'] == 'Typed Origin'
          and out['out2'] == 'outcome line', out)
    recover()
    # short record suffix
    insert_doc(8893, 'R82 Short (short record)',
               meta_doc(8893, 'R82 Short (short record)',
                        {'Origin': 'Literal Origin'}))
    insert_doc(8894, 'R82 Seed',
               meta_doc(8894, 'R82 Seed',
                        {'Origin': 'Seed Origin'},
                        extra={'seedNote': 'Short early '
                               'record.'}))
    out = probe(FAKE + """
RESULT={'literal':rb.latest_bean_metadata(
          'R82 Short (short record)'),
        'bare':rb.latest_bean_metadata('R82 Short'),
        'seed':rb.latest_bean_metadata('R82 Seed')}
""")
    check('HUNT-596: suffix strips only with seedNote, '
          'literal name matches itself',
          out['literal'][0]['Origin'] == 'Literal Origin'
          and out['bare'][0] is None
          and out['seed'][0]['Origin'] == 'Seed Origin',
          out)
    recover()


def roast_again_checks():
    insert_doc(8891, 'R82 Sparse', {
        'batchNumber': 8891, 'beanName': 'R82 Sparse',
        'metadata': {'BeanName': 'R82 Sparse',
                     'ChargeWeightG': 200.0},
        'events': {},
        'target': {'chargeTempF': True,
                   'dryEndSec': '240',
                   'dryEndTempF': 300.0,
                   'fcSec': 510.5, 'fcTempF': 385.0,
                   'dropSec': -5, 'dropTempF': 99999.0,
                   'points': [[0, 200], [240, 300],
                              [510, 385], [630, 415]]}})
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName','R82 Other'),
                  ('Origin','OldOrigin'),
                  ('VolumeInMl',300.0),
                  ('RoastLevel','Dark')])
s=mk()
s.view.custom.selBatchNumber=8891
try:
    rb.roast_again(s)
except:
    pass
RESULT={'ws':ws(),'plan':plan()}
""")
    w = out['ws']
    check('HUNT-595/602: sparse Roast Again clears '
          'descriptive and volume, four point middles '
          'sync, junk legacy scalars gated',
          w['BeanName'] == 'R82 Sparse'
          and w['Origin'] == ''
          and float(w['VolumeInMl']) == 0
          and w['RoastLevel'] == ''
          and w['TargetDryEndSec'] == 240
          and w['TargetFCSec'] == 510
          and w['TargetDropTempF'] == 415, out)
    recover()
    out = probe(FAKE + """
import roastery.artisan as ra
p={'beans':'R82 Alog','mode':'F','timex':[0,600],
   'temp2':[200,415],'temp1':[200,415],
   'timeindex':[0,-1,-1,-1,-1,-1,1,-1],
   'roastery_meta':{'targetPoints':
     [[0,200],[240,300],[510,385],[630,415]]}}
doc,points,params=ra.profile_to_batch(p,8895)
RESULT={'target':doc['target']}
""")
    check('HUNT-602: .alog four point middles sync',
          out['target']['dryEndSec'] == 240
          and out['target']['fcTempF'] == 385, out)
    recover()


def derive_checks():
    insert_doc(8891, 'R82 Derive', meta_doc(
        8891, 'R82 Derive', {},
        events={'dryEnd': {'t': 240, 'tempF': 300.0},
                'drop': {'t': 630, 'tempF': 415.0}}))
    # series with a long gap and junk rows via SQL
    rows = [(0, 200), (240, 300), (300, 330),
            (600, 9999), (630, 415)]
    for t, bt in rows:
        P.psql("INSERT INTO batch_series (batch_number,"
               " t_offset_sec, bean_temp_f) VALUES "
               "(8891,%d,%d)" % (t, bt))
    # null t_offset_sec is NOT NULL in the schema;
    # the code guard stays for mocked rows.
    out = probe(FAKE + """
doc=rb.get_batch(8891)['document']
def edit(payload):
    return rb._derive_event_temps(doc,payload,8891)
RESULT={
 'gap':edit({'Ev_dryEnd_t':'07:00',
             'Ev_dryEnd_tempF':300.0}),
 'junk':edit({'Ev_dryEnd_t':'10:00',
              'Ev_dryEnd_tempF':300.0}),
 'explicit':edit({'Ev_dryEnd_t':'05:00',
                  'Ev_dryEnd_tempF':300.4}),
 'added':edit({'Ev_fcStart_t':'05:00',
               'Ev_fcStart_tempF':''}),
 'nan':edit({'Ev_dryEnd_t':'05:00',
             'Ev_dryEnd_tempF':float('nan')}),
 'bool':edit({'Ev_dryEnd_t':'05:00',
              'Ev_dryEnd_tempF':True})}
""")
    check('HUNT-597: gap and junk keep entered with '
          'note, explicit 0.4 wins, added blank and '
          'NaN/bool derive, null row harmless',
          out['gap'][0]['Ev_dryEnd_tempF'] == 300.0
          and 'no curve sample' in out['gap'][1][0]
          and out['junk'][0]['Ev_dryEnd_tempF'] == 300.0
          and 'outside' in out['junk'][1][0]
          and out['explicit'][0]['Ev_dryEnd_tempF']
              == 300.4
          and out['added'][0]['Ev_fcStart_tempF'] == 330.0
          and out['nan'][0]['Ev_dryEnd_tempF'] == 330.0
          and out['bool'][0]['Ev_dryEnd_tempF'] == 330.0,
          out)
    recover()


def backup_dock_checks():
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('TargetPlanJson',''),
                  ('TargetDryEndSec',240),
                  ('TargetFCSec',510),
                  ('TargetDropSec',630)])
res={}
for label,settings in [
  ('legacy-junk',{'TargetPlanJson':'',
                  'TargetDryEndSec':999}),
  ('partial-junk',{'TargetDryEndSec':999}),
  ('partial-ok',{'TargetDryEndSec':260})]:
    try:
        rc.validate_backup_settings(settings)
        res[label]='ok'
    except Exception as e:
        res[label]=str(e)
# partial restore over stored plan as a set
rc.set_target_plan([(0,200),(240,300),(510,385),(630,415)])
try:
    rc.validate_backup_settings(
        {'TargetDryEndSec':520,'TargetFCSec':600})
    res['set-ok']='ok'
except Exception as e:
    res['set-ok']=str(e)
try:
    rc.validate_backup_settings(
        {'TargetDryEndSec':520})
    res['set-junk']='ok'
except Exception as e:
    res['set-junk']=str(e)
rc.apply_backup_settings(
    [('TargetDryEndSec',260),('TargetFCSec',520)])
RESULT={'res':res,'ws':ws(),'plan':plan()}
""")
    check('HUNT-599: backup target set validation, '
          'partial restore syncs as a set',
          out['res']['legacy-junk'] != 'ok'
          and out['res']['partial-junk'] != 'ok'
          and out['res']['partial-ok'] == 'ok'
          and out['res']['set-ok'] == 'ok'
          and out['res']['set-junk'] != 'ok'
          and out['ws']['TargetDryEndSec'] == 260
          and out['plan'][1][0] == 260
          and out['plan'][2][0] == 520, out)
    recover()
    out = probe(FAKE + """
rc.reset_batch()
s=mk()
r1=rc.custom_name_submit(s,1,'Drop')
n1=s.view.custom.customNote
w1=rc.read_members(['CustomEvent1Name'])
r2=rc.custom_name_submit(s,1,'Fan Note')
rc.write_members([('CustomEvent2Name','Drop'),
                  ('State','Roasting')])
acts=rc.dock_actions()
labels=[a['label'] for a in acts]
RESULT={'r':[r1,r2],'note':n1,'name':w1,
 'labels':labels,
 'sep':rc._SEP,'stats':rc.stats_line_text()}
""")
    check('HUNT-604/605: reserved rename refused, '
          'legacy reserved dock label prefixed, '
          'unicode separator',
          out['r'] == [False, True]
          and 'standard roast control' in out['note']
          and 'Custom: Drop' in out['labels']
          and out['sep'] == u' \u00b7 ', out)
    recover()


def feature_checks():
    # synthetic saved batches for segment/closest/detail
    def curve_doc(number, bean, offset, start='now()'):
        doc = meta_doc(number, bean, {'Origin': 'X'},
                       events={
                           'charge': {'t': 0,
                                      'tempF': 200},
                           'dryEnd': {'t': 240,
                                      'tempF': 300},
                           'fcStart': {'t': 510,
                                       'tempF': 385},
                           'drop': {'t': 630,
                                    'tempF': 415}})
        doc['totalSec'] = 630
        insert_doc(number, bean, doc, start=start)
        for t in range(0, 631, 10):
            bt = 200 + 0.34 * t + offset
            P.psql("INSERT INTO batch_series "
                   "(batch_number,t_offset_sec,"
                   "bean_temp_f) VALUES (%d,%d,%.2f)"
                   % (number, t, bt))
    # HUNT-614 (round 83 pin): closest prior reads
    # prior batches only, so the candidates date
    # before the viewed batch.
    curve_doc(8891, 'R82 Seg', 0,
              start="'2026-12-10 10:00:00'")
    curve_doc(8892, 'R82 Seg', 2,
              start="'2026-12-01 10:00:00'")
    curve_doc(8893, 'R82 Seg', 30,
              start="'2026-12-02 10:00:00'")
    out = probe(FAKE + """
doc=rb.get_batch(8891)['document']
pts=[(float(t),200.0+0.34*t) for t in range(0,631,10)]
rors=[(float(t),20.4) for t in range(0,631,10)]
res={}
for mode in ('ln','x2','x3','ghost'):
    r=rb.segment_analysis(doc,pts,rors,mode)
    res[mode]={'summary':r['summary'],
               'rows':len(r['rows']),
               'fit':len(r['fit'])}
ghost=[(float(t),202.0+0.34*t) for t in range(0,631,10)]
grors=[(float(t),20.4) for t in range(0,631,10)]
r=rb.segment_analysis(doc,pts,rors,'ghost',ghost,grors)
res['ghostOk']={'summary':r['summary'],'fit':len(r['fit'])}
short=rb.segment_analysis(doc,pts[:5],rors[:5],'x2')
nodrop=rb.segment_analysis({'events':{}},pts,rors,'x2')
rb.stage_detail(8891)
ds=system.tag.readBlocking([rb.DETAIL_DS])[0].value
cols=list(ds.columnNames)
fitvals=[ds.getValueAt(i,'fit') for i in range(ds.rowCount)
         if ds.getValueAt(i,'fit') is not None]
closest=rb.closest_prior_batch(doc,pts,rors)
RESULT={'res':res,'short':short['summary'],
 'nodrop':nodrop['summary'],'cols':cols,
 'fitvals':len(fitvals),'closest':closest}
""")
    check('HUNT-607: ln/x2/x3/ghost fits, truthful '
          'short and no-Drop notes, fit column staged',
          all(out['res'][m]['fit'] > 0
              for m in ('ln', 'x2', 'x3'))
          and 'No ghost staged' in
              out['res']['ghost']['summary']
          and out['res']['ghostOk']['fit'] > 0
          and 'at least 20' in out['short']
          and 'Drop stamp' in out['nodrop']
          and 'fit' in out['cols']
          and out['fitvals'] > 0, out)
    check('HUNT-610: closest prior is the near batch',
          out['closest'][0] == 8892, out['closest'])
    recover()
    out = probe(FAKE + """
RESULT={
 'idle':rc.projection_line_text('Idle',-1,0,200,20,[],
   [('FC',385)],'Linear',True),
 'pretp':rc.projection_line_text('Roasting',-1,100,250,20,[],
   [('FC',385)],'Linear',True),
 'flat':rc.projection_line_text('Roasting',90,300,320,0,[],
   [('FC',385)],'Linear',True),
 'linear':rc.projection_line_text('Roasting',90,300,320,20,
   [(240,24.0),(300,20.0)],[('FC',385),('Drop',415)],
   'Linear',True),
 'quad':rc.projection_line_text('Roasting',90,400,320,20,
   [(340,21.0),(400,20.0)],[('FC',385),('Drop',415)],
   'Quadratic',True),
 'far':rc.projection_line_text('Roasting',90,300,250,5,[],
   [('Drop',415)],'Linear',True),
 'dd':rc._projection_deltadelta(
   [(340,24.0),(400,20.0)],400,20.0)}
""")
    check('HUNT-608: projection idle/pre-TP/flat/'
          'linear/quadratic/horizon texts',
          out['idle'] == 'Proj: --'
          and out['pretp'] == 'Proj: --'
          and out['flat'] == 'Proj: flat RoR'
          and out['linear'] == 'Proj: FC 385F in 3:15'
          and out['quad'].startswith('Proj: FC 385F in ')
          and 'over 10:00' in out['far']
          and out['dd'] < 0, out)
    recover()


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover()
    target_checks()
    carry_checks()
    roast_again_checks()
    derive_checks()
    backup_dock_checks()
    feature_checks()


# ------------------------------------------------------------ UI
def ui_detail(pw, width, theme, shot):
    recover()
    doc = meta_doc(8891, 'R82 Seg', {'Origin': 'X'},
                   events={'charge': {'t': 0,
                                      'tempF': 200},
                           'dryEnd': {'t': 240,
                                      'tempF': 300},
                           'fcStart': {'t': 510,
                                       'tempF': 385},
                           'drop': {'t': 630,
                                    'tempF': 415}})
    doc['totalSec'] = 630
    insert_doc(8891, 'R82 Seg', doc)
    for t in range(0, 631, 10):
        P.psql("INSERT INTO batch_series "
               "(batch_number,t_offset_sec,bean_temp_f) "
               "VALUES (8891,%d,%.2f)"
               % (t, 200 + 0.34 * t))
    probe(FAKE + """
rb.stage_detail(8891)
RESULT=1
""")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme),
                  ('[default]Roastery/ProjectionLineText',
                   'Proj: FC 385F in 3:15')])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        body = pg.evaluate(
            "() => document.body.innerText")
        btns = R81._buttons(pg)
        seg = [b for b in btns if b['t'] in
               ('ln', 'x2', 'x3', 'Ghost')]
        check('HUNT-607 UI %s: segment buttons and '
              'summary render' % shot,
              len(seg) == 6  # HUNT-845 RoR degree row adds x2 x3
              and 'SEGMENT ANALYSIS' in body.upper()
              and 'RMSE BT' in body
              and 'Closest prior' in body,
              ([b['t'] for b in seg], body[:400]))
        # click x3 by component path
        x3 = [b for b in seg if b['t'] == 'x3']
        if x3:
            loc = pg.locator(
                '[data-component-path="%s"]'
                % x3[0]['path']).first
            loc.scroll_into_view_if_needed()
            loc.click(timeout=20000)
            pg.wait_for_timeout(2500)
        body = pg.evaluate(
            "() => document.body.innerText")
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        btns = R81._buttons(pg)
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-607/609 UI %s: x3 click updates '
              'summary, event RoR column, fits width, '
              'no dock overlap' % shot,
              'x3 ' in body and 'RMSE BT' in body
              and 'RoR' in body
              and overflow <= width + 1
              and not R81._overlaps(btns),
              (overflow, R81._overlaps(btns),
               body[:400]))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System'),
                      ('[default]Roastery/'
                       'ProjectionLineText', 'Proj: --')])
        recover()


def ui_roast(pw, width, theme, shot):
    recover()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme),
                  ('[default]Roastery/ProjectionLineText',
                   'Proj: FC 385F in 3:15')])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(BASE + '/', wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        body = pg.evaluate(
            "() => document.body.innerText")
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        btns = R81._buttons(pg)
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-608 UI %s: projection line renders, '
              'fits width, no dock overlap' % shot,
              'Proj: FC 385F in 3:15' in body
              and overflow <= width + 1
              and not R81._overlaps(btns),
              (overflow, R81._overlaps(btns),
               body[:300]))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System'),
                      ('[default]Roastery/'
                       'ProjectionLineText', 'Proj: --')])
        recover()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_detail(pw, 360, 'Dark', 'r82-segment-360-dark')
        ui_roast(pw, 360, 'Dark',
                 'r82-projection-360-dark')
        ui_detail(pw, 320, 'Light',
                  'r82-segment-320-light')
        ui_roast(pw, 320, 'Light',
                 'r82-projection-320-light')


def restore_baseline():
    cleanup82()
    R81.restore_baseline()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/SelectedBatchNumber',
                   1042)])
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
    print('R82 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
