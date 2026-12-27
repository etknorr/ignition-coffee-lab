#!/usr/bin/env python3
"""Round 83 verification. Features: HUNT-611
analyzer A/B marks on RoastPage and BatchDetail,
HUNT-612 Turning Point correction in BatchEdit
(with the _doc_auc scan fallback and the segment
interval gates), HUNT-613 compare pairwise RMSE.
Fixes: HUNT-614 closest prior only, HUNT-615
partial overlap coverage, HUNT-616 perf hoists and
interp binary search, HUNT-617 projection early
return, HUNT-618 one filtered detail point source,
HUNT-619 cooling tail truncation, HUNT-620
projection clear at Drop, HUNT-621 projection
wording, HUNT-622 deltadelta age bound, HUNT-623
gap aware RoR segmentation and event RoR,
HUNT-624 cosmetics."""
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
SHOTS = LAB + '/r83-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
walk_dicts = R81.walk_dicts
tag = R81.tag
probe = R81.probe
FAKE = R81.FAKE
_counts = R81._counts
BASE_COUNTS = R81.BASE_COUNTS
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


def meta_doc(number, bean, meta=None, events=None,
             extra=None):
    m = {'BeanName': bean, 'ChargeWeightG': 200.0,
         'WeightOutG': 170.0}
    m.update(meta or {})
    doc = {'batchNumber': number, 'beanName': bean,
           'metadata': m, 'events': events or {}}
    if extra:
        doc.update(extra)
    return doc


def curve_doc(number, bean, offset=0, start='now()',
              drop=630, tail=False):
    doc = meta_doc(number, bean, {'Origin': 'X'},
                   events={
                       'charge': {'t': 0, 'tempF': 200},
                       'dryEnd': {'t': 240,
                                  'tempF': 300},
                       'fcStart': {'t': 510,
                                   'tempF': 385},
                       'drop': {'t': drop,
                                'tempF': 415}})
    doc['totalSec'] = drop
    insert_doc(number, bean, doc, start=start)
    last = drop + 120 if tail else drop
    for t in range(0, last + 1, 10):
        if t <= drop:
            bt = 200 + 0.34 * t + offset
        else:
            bt = 200 + 0.34 * drop + offset \
                - 1.5 * (t - drop)
        P.psql("INSERT INTO batch_series "
               "(batch_number,t_offset_sec,bean_temp_f) "
               "VALUES (%d,%d,%.2f)" % (number, t, bt))
    return doc


def cleanup83():
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])
    for tbl in ('batch_events', 'batch_series',
                'batches'):
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 8890 AND 8899' % tbl)
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 1049 AND 1065' % tbl)
    P.psql("DELETE FROM roast_schedule WHERE bean_name "
           "LIKE 'R83%'")
    P.psql("DELETE FROM bean_stock WHERE bean_name "
           "LIKE 'R83%'")
    P.psql("DELETE FROM blend_recipes WHERE recipe_name "
           "LIKE 'R83%'")


def recover():
    recover_workspace()
    cleanup83()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/DetailAnalyzer/Sec',
                   -1),
                  (B + 'AnalyzerSec', -1)])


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

    def named(view, name):
        doc = json.load(open(
            VIEWS + '/' + view + '/view.json',
            encoding='utf-8'))
        return doc, [o for o in walk_dicts(doc)
                     if isinstance(o, dict)
                     and o.get('meta', {}).get('name')
                     == name]

    roast_doc, strips = named('RoastPage', 'AnalyzerStrip')
    _d, cards = named('RoastPage', 'ChartCard')
    _d, mark_a = named('RoastPage', 'AnalyzerMarkA')
    detail_doc, dstrips = named('BatchDetail',
                                'DetailAnalyzerStrip')
    _d, dcards = named('BatchDetail', 'ChartCard')
    _d, dmark = named('BatchDetail',
                      'DetailAnalyzerMarkClear')
    # HUNT-640/641 (round 86): RoastPage card bases
    # grew by the dev zoom row and ghost delta strip
    # fixed geometry, 848/618 to 1174/944.
    # HUNT-708 (round 90): bases grew again by the
    # restored card gaps and vertical padding,
    # 1174/944/610 to 1258/1012/630, chart height kept.
    check('HUNT-611 pin: strip 184 and card bases '
          '1258/1012/630, custom props both views',
          len(strips) == 2
          and all(s['position']['basis'] == '184px'
                  for s in strips + dstrips)
          and [c['position']['basis'] for c in cards]
              == ['1258px', '1012px']
          and [c['position']['basis'] for c in dcards]
              == ['630px']
          and roast_doc['custom']['analyzerMarkA'] == -1
          and roast_doc['custom']['analyzerMarkText'] == ''
          and detail_doc['custom']['analyzerMarkBatch']
              == 0,
          ([c['position'] for c in cards],
           [c['position'] for c in dcards]))
    check('HUNT-611 pin: mark buttons native, '
          'classes, grow geometry, handlers',
          len(mark_a) == 2 and len(dmark) == 1
          and all(b['type'] == 'ia.input.button'
                  and b['props']['style']['classes']
                      == 'roast-btn roast-btn-sm '
                         'roast-btn-ghost'
                  and b['position'] == {'grow': 1,
                                        'shrink': 1,
                                        'basis': '0px'}
                  for b in mark_a + dmark)
          and 'analyzer_mark(self' in src(CORE)
          and 'detail_analyzer_mark' in src(BATCHES))
    edit = src(VIEWS + '/BatchEdit/view.json')
    check('HUNT-612 pin: Ev_tp fields once, header '
          'curve minimum, not in event rows/keys',
          edit.count('"Ev_tp_t"') == 1
          and edit.count('"Ev_tp_tempF"') == 1
          and 'Clearing the Turning Point time '
              'returns to the curve minimum' in edit
          and "'tp'" not in builder.split(
              'EVENT_FORM_ROWS =')[1].split(')')[0]
          and "'tp'" not in src(BATCHES).split(
              'EVENT_FORM_KEYS =')[1].split(')')[0]
          and 'def _apply_tp' in src(BATCHES))
    check('HUNT-613/614/615/616 pin: rmse, prior, '
          'coverage, bisect',
          'def compare_pairwise_rmse' in src(BATCHES)
          and 'viewed_row' in src(BATCHES)
          and 'covering at least half' in src(BATCHES)
          and 'binary search' in src(CORE)
          and 'def analyzer_mark_delta' in src(CORE))
    scratch_build_check()


def scratch_build_check():
    tmp = tempfile.mkdtemp(prefix='r83scratch-')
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
def mark_checks():
    out = probe(FAKE + """
pts=[(float(t),200.0+0.4*t) for t in range(0,631,10)]
rors=[(float(t),24.0-0.01*t) for t in range(0,631,10)]
s=mk()
rc.analyzer_mark_capture(s,'A',pts,rors,120,8891)
a1=(s.view.custom.analyzerMarkA,
    s.view.custom.analyzerMarkText)
rc.analyzer_mark_capture(s,'B',pts,rors,330,8891)
pair=(s.view.custom.analyzerMarkA,
      s.view.custom.analyzerMarkB,
      s.view.custom.analyzerMarkText)
# batch guard: new batch mark clears the stale pair
rc.analyzer_mark_capture(s,'A',pts,rors,60,8892)
guard=(s.view.custom.analyzerMarkA,
       s.view.custom.analyzerMarkB,
       s.view.custom.analyzerMarkBatch)
rc.analyzer_mark_capture(s,'clear',pts,rors,-1,8892)
cleared=(s.view.custom.analyzerMarkA,
         s.view.custom.analyzerMarkText)
rc.analyzer_mark_capture(s,'A',[],[],-1,8892)
empty=s.view.custom.analyzerMarkText
rc.analyzer_mark_capture(s,'B',pts,rors,-1,8892)
latest=s.view.custom.analyzerMarkB
RESULT={'delta':rc.analyzer_mark_delta(pts,rors,120,330),
 'rev':rc.analyzer_mark_delta(pts,rors,330,120),
 'eq':rc.analyzer_mark_delta(pts,rors,120,120),
 'dash':rc.analyzer_mark_delta(pts,[(0,None)],120,330),
 'a1':a1,'pair':pair,'guard':guard,
 'cleared':cleared,'empty':empty,'latest':latest}
""")
    check('HUNT-611: A/B math exact, B before A '
          'signed, A==B, dash RoR',
          out['delta']
              == '3:30  +84.0F  avgRoR 24.0  dRoR -2.1'
                 '  RoRoR -0.6/m'
          and out['rev']
              == '-3:30  -84.0F  avgRoR 24.0  dRoR +2.1'
                 '  RoRoR -0.6/m'
          and out['eq'] == 'A = B at 2:00, delta 0'
          and out['dash'].endswith('RoRoR --'), out)
    check('HUNT-611: capture, batch guard, clear, '
          'no points truthful, latest cursor',
          out['a1'][0] == 120
          and out['pair'][2] == out['delta']
          and out['guard'] == [60, -1, 8892]
          and out['cleared'] == [-1, '']
          and out['empty'] == 'No curve samples to mark.'
          and out['latest'] == 630, out)
    recover()


def tp_checks():
    doc = meta_doc(8891, 'R83 TP', {}, events={
        'charge': {'t': 0, 'tempF': 200},
        'dryEnd': {'t': 240, 'tempF': 300},
        'fcStart': {'t': 510, 'tempF': 385},
        'drop': {'t': 630, 'tempF': 415}},
        extra={'turningPoint': {'t': 90,
                                'tempF': 180.04},
               'totalSec': 630,
               'phases': {'dryingSec': 240,
                          'maillardSec': 270,
                          'developmentSec': 120,
                          'dtrPct': 19.0476},
               'aucDetail': {'begin': 'TP',
                             'baseF': 212.0,
                             'fromEvent': False}})
    insert_doc(8891, 'R83 TP', doc)
    for t in range(0, 631, 10):
        bt = 220 - 0.5 * t if t <= 90 else \
            175 + 0.45 * (t - 90)
        P.psql("INSERT INTO batch_series "
               "(batch_number,t_offset_sec,bean_temp_f) "
               "VALUES (8891,%d,%.2f)" % (t, bt))
    # no stored TP doc for prefill blank + AUC scan
    doc2 = dict(doc)
    doc2 = json.loads(json.dumps(doc))
    doc2['batchNumber'] = 8892
    doc2['turningPoint'] = None
    insert_doc(8892, 'R83 TP', doc2)
    out = probe(FAKE + """
import copy
system.tag.writeBlocking(
  ['[default]Roastery/SelectedBatchNumber',
   '[default]Roastery/EditorCreateMode'],[8891,False])
s=mk()
data1=rb.edit_form_data_for(s)
system.tag.writeBlocking(
  ['[default]Roastery/SelectedBatchNumber'],[8892])
data2=rb.edit_form_data_for(s)
doc=rb.get_batch(8891)['document']
derived,notes=rb._derive_event_temps(
  doc,{'Ev_tp_t':'02:00','Ev_tp_tempF':''},8891)
explicit,_n=rb._derive_event_temps(
  doc,{'Ev_tp_t':'02:00','Ev_tp_tempF':181.0},8891)
res={}
for label,payload in [
  ('bound',{'Ev_tp_t':'04:00','Ev_tp_tempF':180}),
  ('fcbound',{'Ev_tp_t':'08:30','Ev_tp_tempF':180}),
  ('temp',{'Ev_tp_t':'01:30','Ev_tp_tempF':701}),
  ('cap',{'Ev_tp_t':'121:00','Ev_tp_tempF':180}),
  ('junk',{'Ev_tp_t':'abc','Ev_tp_tempF':180})]:
    d=copy.deepcopy(doc)
    res[label]=rb._apply_tp(d,payload)
d=copy.deepcopy(doc)
err=rb._apply_tp(d,{'Ev_tp_t':'01:45',
                    'Ev_tp_tempF':''})
stored=d.get('turningPoint')
d2=copy.deepcopy(doc)
rb._apply_tp(d2,{'Ev_tp_t':'','Ev_tp_tempF':''})
# shares unchanged through events + tp
d3=copy.deepcopy(doc)
before=copy.deepcopy(d3['phases'])
rb._apply_events(d3,{'Ev_charge_t':'00:00',
  'Ev_dryEnd_t':'04:00','Ev_fcStart_t':'08:30',
  'Ev_drop_t':'10:30'})
rb._apply_tp(d3,{'Ev_tp_t':'01:00',
                 'Ev_tp_tempF':190})
pts=[(float(t),220-0.5*t if t<=90 else
      175+0.45*(t-90)) for t in range(0,631,10)]
doc_no=copy.deepcopy(doc)
doc_no['turningPoint']=None
auc_scan=rb._doc_auc(pts,doc_no,630)
doc_tp=copy.deepcopy(doc)
doc_tp['turningPoint']={'t':90,'tempF':175}
auc_tp=rb._doc_auc(pts,doc_tp,630)
seg_bad=rb._segment_interval(
  {'events':{'drop':{'t':630},'fcStart':{'t':700}},
   'turningPoint':{'t':-5}},pts)
seg_tp=rb._segment_interval(
  {'events':{'drop':{'t':630}},
   'turningPoint':{'t':630}},pts)
RESULT={'data1':[data1.get('Ev_tp_t'),
                 data1.get('Ev_tp_tempF')],
 'data2':[data2.get('Ev_tp_t'),
          data2.get('Ev_tp_tempF')],
 'derived':derived.get('Ev_tp_tempF'),
 'notes':notes,'explicit':explicit.get('Ev_tp_tempF'),
 'res':res,'err':err,'stored':stored,
 'cleared':d2.get('turningPoint'),
 'shares':[before,d3['phases']],
 'auc':[auc_scan,auc_tp],
 'seg':[seg_bad,seg_tp]}
""")
    check('HUNT-612: prefill stored TP, blank when '
          'none stored (not scanned)',
          out['data1'] == ['01:30', 180.0]
          and out['data2'] == ['', ''], out)
    check('HUNT-612: derive moved TP temp from '
          'curve, explicit temp wins',
          abs(out['derived'] - 188.5) < 0.2
          and 'Turning Point temp set from the curve'
              in out['notes'][0]
          and out['explicit'] == 181.0, out)
    check('HUNT-612: bound/temp/cap/junk refusals '
          'named, store and clear',
          'before Dry End' in out['res']['bound']
          and 'before Dry End' in out['res']['fcbound']
          and 'between 0 and 700' in out['res']['temp']
          and 'two hour' in out['res']['cap']
          and 'mm:ss' in out['res']['junk']
          # HUNT-628 (round 84): a TP time with no
          # temp refuses instead of storing tempF None.
          and 'temp is required' in (out['err'] or '')
          and out['stored'] == {'t': 90,
                                'tempF': 180.04}
          and out['cleared'] is None, out)
    check('HUNT-612: phase shares unchanged, AUC '
          'scan fallback equals stored TP AUC, '
          'segment gates',
          out['shares'][0]['dryingSec']
              == out['shares'][1]['dryingSec']
          and abs(out['shares'][0]['dtrPct']
                  - out['shares'][1]['dtrPct']) < 0.01
          and out['auc'][0] > 0
          and abs(out['auc'][0] - out['auc'][1]) < 0.01
          # HUNT-811 (round 100): junk stored TP
          # rescans through _doc_tp, so both gates
          # anchor at the scanned TP 90, not 0.
          and out['seg'] == [[90.0, 630.0],
                             [90.0, 630.0]], out)
    recover()


def rmse_checks():
    curve_doc(8891, 'R83 Cmp', 0)
    curve_doc(8892, 'R83 Cmp', 5)
    out = probe(FAKE + """
def slot(name,number,offset,last=630):
    pts=[(float(t),200.0+0.34*t+offset)
         for t in range(0,last+1,10)]
    return {'slot':name,'number':number,'bean':'x',
            'points':pts,
            'rors':dict((t,20.4+offset) for t,_v in pts),
            'events':{'charge':0}}
same=rb.compare_pairwise_rmse(
  [slot('A',1,0),slot('B',1,0)],{'A':0,'B':0})
off=rb.compare_pairwise_rmse(
  [slot('A',1,0),slot('B',2,5),slot('C',3,5)],
  {'A':0,'B':0,'C':0})
short=rb.compare_pairwise_rmse(
  [slot('A',1,0),slot('B',2,5,last=100)],
  {'A':0,'B':0})
shifted=rb.compare_pairwise_rmse(
  [slot('A',1,0),slot('B',2,0)],{'A':0,'B':30})
rows,caption,refs,info=rb.compare_dataset(
  [('A',8891),('B',8892)])
RESULT={'same':same,'off':off,'short':short,
 'shifted':shifted,'caption':caption,
 'rmse':info.get('rmse')}
""")
    check('HUNT-613: identical 0.0, offset BT/RoR '
          'separate, overlap omit, shift applied',
          out['same']['A-B']['bt'] == 0.0
          and out['same']['A-B']['ror'] == 0.0
          and abs(out['off']['A-B']['bt'] - 5.0) < 0.01
          and abs(out['off']['A-B']['ror'] - 5.0) < 0.01
          and out['off']['B-C']['bt'] == 0.0
          and out['short'] == {}
          and out['shifted']['A-B']['bt'] > 5, out)
    check('HUNT-613: compare caption and info rmse',
          'RMSE A-B: BT 5.0 F, RoR 0.0 F/min'
              in out['caption']
          and abs(out['rmse']['A-B']['bt'] - 5.0) < 0.01,
          out)
    recover()


def hunt_checks():
    # H1/H2 closest: future identical must not win,
    # burst candidate skipped, prior near wins.
    curve_doc(8891, 'R83 Close', 2,
              start="'2026-12-01 10:00:00'")
    # burst candidate: recent prior, samples only
    # in the first minute of the interval
    bdoc = meta_doc(8893, 'R83 Close', {}, events={
        'charge': {'t': 0, 'tempF': 200},
        'dryEnd': {'t': 240, 'tempF': 300},
        'drop': {'t': 630, 'tempF': 415}})
    insert_doc(8893, 'R83 Close', bdoc,
               start="'2026-12-09 10:00:00'")
    for t in range(240, 301, 3):
        P.psql("INSERT INTO batch_series "
               "(batch_number,t_offset_sec,bean_temp_f) "
               "VALUES (8893,%d,%.2f)"
               % (t, 200 + 0.34 * t))
    curve_doc(8895, 'R83 Close', 0,
              start="'2026-12-10 10:00:00'")
    curve_doc(8896, 'R83 Close', 0,
              start="'2026-12-20 10:00:00'")
    out = probe(FAKE + """
doc=rb.get_batch(8895)['document']
pts=[(float(t),200.0+0.34*t) for t in range(0,631,10)]
rors=rc.compute_ror_series(pts,rc.ror_params(),
                           offline=True)
closest=rb.closest_prior_batch(doc,pts,rors)
# segment burst + ghost partial + flat R2
burst=[(float(t),200.0+0.34*t) for t in range(240,301,3)]
seg_burst=rb.segment_analysis(doc,burst,
  [(t,20.4) for t,_v in burst],'x2')
ghost=[(float(t),202.0+0.34*t) for t in range(240,301,3)]
seg_ghost=rb.segment_analysis(doc,pts,rors,'ghost',
  ghost,[(t,20.4) for t,_v in ghost])
flat_doc={'events':{'dryEnd':{'t':240},
                    'fcStart':{'t':510},
                    'drop':{'t':630}},
          'batchNumber':8895}
flat=[(float(t),300.0) for t in range(0,631,10)]
seg_flat=rb.segment_analysis(flat_doc,flat,
  [(t,0.0) for t,_v in flat],'x2')
seg_ok=rb.segment_analysis(doc,pts,rors,'x2')
RESULT={'closest':closest,
 'burst':seg_burst['summary'],
 'ghost':seg_ghost['summary'],
 'flat':seg_flat['summary'],
 'ok':seg_ok['summary'],
 'wm':len(rc._phase_temp_items([300,300,385,None,0])),
 'interp':[rc.interp_at([(0,1),(10,2),(10,3),(20,4)],10),
           rc.interp_at([(0,1),(10,2)],15)]}
""")
    check('HUNT-614/615: closest is prior near '
          'batch, future and burst skipped, n shown',
          out['closest'][0] == 8891
          and out['closest'][2] >= 20, out['closest'])
    check('HUNT-615/624: burst and ghost partial '
          'truthful, flat R2 1.000, FC delta label, '
          'watermark dedupe, interp duplicates',
          'covering at least half' in out['burst']
          and 'overlaps only' in out['ghost']
          and 'R2 1.000' in out['flat']
          and 'RoR at FC delta' in out['ok']
          and 'n=' in out['ok']
          and out['wm'] == 2
          and out['interp'] == [3, None], out)
    recover()
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('State','Roasting'),
  ('TurningPointElapsedSec',90),
  ('DryEndElapsedSec',0),
  ('FirstCrackStartElapsedSec',-1),
  ('TargetDryEndTempF',300.0),
  ('TargetFCTempF',385.0),
  ('TargetDropTempF',415.0),
  ('ProjectionEnabled',True),
  ('ProjectionMode','Linear')])
rc.update_projection_line(320,300,20)
stamp0=system.tag.readBlocking(
  [rc.PROJECTION_LINE_TAG])[0].value
rc.write_members([('State','Idle')])
system.tag.writeBlocking([rc.PROJECTION_LINE_TAG],
                         ['Proj: stale'])
rc.update_projection_line(320,300,20)
idle=system.tag.readBlocking(
  [rc.PROJECTION_LINE_TAG])[0].value
# drop clears
rc.reset_batch()
rc.charge()
system.tag.writeBlocking([rc.PROJECTION_LINE_TAG],
                         ['Proj: stale'])
rc.drop()
dropped=system.tag.readBlocking(
  [rc.PROJECTION_LINE_TAG])[0].value
RESULT={'stamp0':stamp0,'idle':idle,
 'dropped':dropped,
 'falling':rc.projection_line_text(
   'Roasting',90,300,320,-5,[],
   [('FC',385),('Drop',415)],'Linear',True),
 'past':rc.projection_line_text(
   'Roasting',90,700,420,5,[],
   [('FC',385),('Drop',415)],'Linear',True),
 'nonmono':rc.projection_line_text(
   'Roasting',90,300,295,20,[],
   [('Dry',300),('FC',290),('Drop',415)],
   'Linear',True),
 'dd_old':rc._projection_deltadelta(
   [(0,30.0)],400,20.0),
 'dd_fresh':rc._projection_deltadelta(
   [(340,24.0),(400,20.0)],400,20.0)}
""")
    check('HUNT-617/620/621/622: stamp 0 milestone, '
          'idle and drop clear, falling/past/'
          'non-monotonic, deltadelta age',
          out['stamp0'] == 'Proj: FC 385F in 3:15'
          and out['idle'] == 'Proj: --'
          and out['dropped'] == 'Proj: --'
          and out['falling'] == 'Proj: RoR falling'
          and out['past'] == 'Proj: past Drop target'
          and out['nonmono'].startswith('Proj: Drop')
          and out['dd_old'] == 0.0
          and out['dd_fresh'] < 0, out)
    recover()


def detail_checks():
    # cooling tail + glitch temp + gap event RoR
    curve_doc(8891, 'R83 Detail', 0, tail=True)
    P.psql("INSERT INTO batch_series "
           "(batch_number,t_offset_sec,bean_temp_f) "
           "VALUES (8891,615,9999)")
    out = probe(FAKE + """
rb.stage_detail(8891)
pts,rors=rb._detail_points()
s=mk()
s.view.custom.analyzerMarkA=120
s.view.custom.analyzerMarkB=330
s.view.custom.analyzerMarkText='stale'
s.view.custom.analyzerMarkBatch=8899
rb.detail_startup(s)
rows={}
ds=s.view.custom.eventsDs
for i in range(ds.rowCount):
    rows[ds.getValueAt(i,'event')]=ds.getValueAt(i,'ror')
RESULT={'maxbt':max(v for _t,v in pts),
 'dropRor':rows.get('Drop'),
 'closest':s.view.custom.closestText,
 'seg':s.view.custom.segSummary,
 'marks':[s.view.custom.analyzerMarkA,
          s.view.custom.analyzerMarkText]}
""")
    check('HUNT-618/619/611: glitch filtered, drop '
          'RoR from truncated tail, stale marks '
          'cleared on detail open',
          out['maxbt'] < 700
          and out['dropRor'] not in (None, '--')
          and float(out['dropRor']) > 0
          and out['marks'] == [-1, ''], out)
    recover()
    # gap event RoR: samples, 300s gap around FC
    doc = meta_doc(8891, 'R83 Gap', {}, events={
        'charge': {'t': 0, 'tempF': 200},
        'dryEnd': {'t': 240, 'tempF': 300},
        'fcStart': {'t': 510, 'tempF': 385},
        'drop': {'t': 630, 'tempF': 415}})
    doc['totalSec'] = 630
    insert_doc(8891, 'R83 Gap', doc)
    for t in list(range(0, 301, 10)) + \
            list(range(620, 631, 10)):
        P.psql("INSERT INTO batch_series "
               "(batch_number,t_offset_sec,bean_temp_f) "
               "VALUES (8891,%d,%.2f)"
               % (t, 200 + 0.34 * t))
    out = probe(FAKE + """
rb.stage_detail(8891)
s=mk()
rb.detail_startup(s)
rows={}
ds=s.view.custom.eventsDs
for i in range(ds.rowCount):
    rows[ds.getValueAt(i,'event')]=ds.getValueAt(i,'ror')
# ror segments split at gap
rors=[(float(t),10.0+0.01*t)
      for t in range(0,301,10)]
rors+=[(float(t),20.0-0.01*(t-620))
       for t in range(620,631,10)]
segs=rb._ror_segments(rors)
RESULT={'rows':rows,'segs':segs}
""")
    check('HUNT-623: event RoR dash across gap, '
          'segments split at gap',
          out['rows'].get('FC Start') == '--'
          and len(out['segs']) >= 2, out)
    recover()


def defect_checks():
    check('baseline counts', _counts() == BASE_COUNTS,
          _counts())
    recover()
    mark_checks()
    tp_checks()
    rmse_checks()
    hunt_checks()
    detail_checks()


# ------------------------------------------------------------ UI
def _click(pg, btn):
    loc = pg.locator(
        '[data-component-path="%s"]' % btn['path']).first
    loc.scroll_into_view_if_needed()
    loc.click(timeout=20000)


def ui_detail(pw, width, theme, shot, with_edit=False):
    recover()
    curve_doc(8891, 'R83 Seg', 0)
    probe(FAKE + "rb.stage_detail(8891)\nRESULT=1\n")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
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
        P.write_tags([('[default]Roastery/'
                       'DetailAnalyzer/Sec', 120)])
        btns = R81._buttons(pg)
        set_a = [b for b in btns if b['t'] == 'Set A']
        check('HUNT-611 UI %s: mark buttons render'
              % shot, len(set_a) == 1,
              [b['t'] for b in btns][:30])
        if set_a:
            _click(pg, set_a[0])
            pg.wait_for_timeout(1200)
        P.write_tags([('[default]Roastery/'
                       'DetailAnalyzer/Sec', 330)])
        btns = R81._buttons(pg)
        set_b = [b for b in btns if b['t'] == 'Set B']
        if set_b:
            _click(pg, set_b[0])
            pg.wait_for_timeout(1500)
        body = pg.evaluate(
            "() => document.body.innerText")
        btns = R81._buttons(pg)
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-611 UI %s: A/B marks set, delta '
              'text, fits width, no dock overlap'
              % shot,
              'A 02:00' in [b['t'] for b in btns]
              and 'B 05:30' in [b['t'] for b in btns]
              and 'avgRoR' in body
              and overflow <= width + 1
              and not R81._overlaps(btns),
              (overflow, R81._overlaps(btns),
               body[:400]))
        clear = [b for b in btns if b['t'] == 'Clear']
        if clear:
            _click(pg, clear[0])
            pg.wait_for_timeout(1200)
        body = pg.evaluate(
            "() => document.body.innerText")
        btns = R81._buttons(pg)
        check('HUNT-611 UI %s: clear resets marks'
              % shot,
              'Set A' in [b['t'] for b in btns]
              and 'avgRoR' not in body, body[:300])
        if with_edit:
            edit = [b for b in btns if b['t'] == 'Edit']
            if edit:
                _click(pg, edit[0])
                pg.wait_for_timeout(3500)
            body = pg.evaluate(
                "() => document.body.innerText")
            pg.screenshot(
                path=SHOTS + '/' + shot + '-edit.png',
                full_page=True)
            check('HUNT-612 UI %s: TP row and header '
                  'render in editor' % shot,
                  'Turning Point time (mm:ss)' in body
                  and 'curve minimum' in body,
                  body[:500])
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover()


def ui_compare(pw, width, theme, shot):
    recover()
    curve_doc(8891, 'R83 Cmp', 0)
    curve_doc(8892, 'R83 Cmp', 5)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(BASE + '/log',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        btns = R81._buttons(pg)
        cmp_btn = [b for b in btns if b['t'] == 'Compare']
        if cmp_btn:
            _click(pg, cmp_btn[0])
            pg.wait_for_timeout(3000)
        body = pg.evaluate(
            "() => document.body.innerText")
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-613 UI %s: RMSE caption renders, '
              'fits width' % shot,
              'RMSE A-B: BT' in body
              and overflow <= width + 1,
              (overflow, body[:500]))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover()


def ui_roast(pw, width, theme, shot):
    recover()
    probe(FAKE + """
rc.reset_batch()
now=system.date.now()
for t in range(0,631,30):
    rc.append_curve_sample(t,now,200.0+0.34*t,20.4,5,5)
rc.write_members([('AnalyzerSec',120),
                  ('BatchNumber',1042)])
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
        set_a = [b for b in btns if b['t'] == 'Set A']
        if set_a:
            _click(pg, set_a[0])
            pg.wait_for_timeout(1200)
        P.write_tags([(B + 'AnalyzerSec', 330)])
        btns = R81._buttons(pg)
        set_b = [b for b in btns if b['t'] == 'Set B']
        if set_b:
            _click(pg, set_b[0])
            pg.wait_for_timeout(1500)
        body = pg.evaluate(
            "() => document.body.innerText")
        btns = R81._buttons(pg)
        overflow = pg.evaluate(
            '() => document.documentElement.scrollWidth')
        pg.screenshot(path=SHOTS + '/' + shot + '.png',
                      full_page=True)
        check('HUNT-611 UI %s: RoastPage small root '
              'marks, delta, fits width, no overlap'
              % shot,
              'A 02:00' in [b['t'] for b in btns]
              and 'avgRoR' in body
              and overflow <= width + 1
              and not R81._overlaps(btns),
              (overflow, R81._overlaps(btns),
               [b['t'] for b in btns][:30],
               body[:300]))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        recover()


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_detail(pw, 360, 'Dark',
                  'r83-marks-360-dark', with_edit=True)
        ui_compare(pw, 360, 'Dark',
                   'r83-compare-360-dark')
        ui_detail(pw, 320, 'Light',
                  'r83-marks-320-light')
        ui_roast(pw, 320, 'Light',
                 'r83-roast-marks-320-light')


def restore_baseline():
    cleanup83()
    R81.restore_baseline()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/SelectedBatchNumber',
                   1042),
                  ('[default]Roastery/DetailAnalyzer/Sec',
                   -1),
                  (B + 'AnalyzerSec', -1)])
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
    print('R83 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
