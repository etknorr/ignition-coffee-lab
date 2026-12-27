#!/usr/bin/env python3
"""Polish round 52 fresh hunt verification: HUNT-361 to
HUNT-368, the NUMBERS END TO END round.

HUNT-361: the saved headline AUC was batches.curve_auc
(the area above the CHARGE temp from t=0) while the
live readout integrated from the AucBegin event above
AucBaseTempF (or the event temp): one roast read about
905 F-min live and 3 F-min on its own BatchDetail, and
the .alog computed block (the live definition in
C-min) disagreed with both. batches._doc_auc now
recomputes the live definition from the document's own
aucDetail, events and turning point at save, editor
recompute and .alog import; documents with no
aucDetail keep the legacy curve_auc. core.
update_live_auc clips AT Drop with an interpolated
endpoint so the live readout at Drop equals the saved
recompute.

HUNT-362: batches._insert_series stored the live
captured p['ror'] wherever the offline implementation
computed none, fabricating warm up zeros and storing
unclipped spikes (a seeded -1530 F/min the CSV export
printed as data). The stored column is now exactly
the offline value, NULL where it computes none.

HUNT-363: stock settlement ran on batches that never
deducted. save_current_batch records stockDeducted on
the document only when its deduction landed;
delete_batch refunds and _stock_settle_edit settles
only for flagged documents, and stock_deduct reports
the actual grams it deducted (HUNT-543, polish round
77: 0.0 when nothing came off, the floored amount
when the row held less than the charge).

HUNT-364: the .alog export's series fallback rebased
every event to the first and last stored samples (a
23 s roast exported CHARGE at 2.0 and DROP at 20.0).
The fallback curve now carries the stamped Charge and
Drop as endpoints when the rows do not reach them.

HUNT-365: the PhasesBar segment text showed the
TARGET shares mid roast while the stats line and the
share tags read the actual shares. The text now reads
the published PhaseDrySharePct / PhaseMaiSharePct
whenever they carry a value; widths stay the target
proportions.

HUNT-366: a curve that never rose 5 F above its
minimum ended with no turning point live or saved,
while BatchDetail and the .alog computed one. core.
drop() now publishes the tracked minimum (tracked
only before FC Start, the Artisan findTPint window)
as the turning point when no confirmation fired.

HUNT-367: DTR printed 0% (the live stats line, beside
a '--:-- --' development segment) and 100.2% (the
PhasesBar label, dividing by an unstamped -1 FC) for
roasts with no FC Start stamp. Both live surfaces now
read '--'. The stored document keeps its settled
split-defaulting value (HUNT-134/135: FC defaults to
the drop or total, development is a real zero length
phase, dtrPct 0.0); the '--' rule is display side
only, which the round's first cut got wrong and the
r12/r19 contracts caught.

HUNT-368: batches._g_label printed 123456789.123 as
123456789.1229999959 (the %.10f fallback); magnitudes
at 1e6 and beyond now format through %.4f.

Exits nonzero on any failure.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery'
           '/artisan/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
PHASES_VIEW = (PROJ + '/com.inductiveautomation.perspective'
               '/views/Views/PhasesBar/view.json')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
FIXTURES = [9961, 9962, 9963, 9964]


def check(name, cond, detail=''):
    PASSES[0] += 1 if cond else 0
    print(('PASS' if cond else 'FAIL'), '|', name,
          ('| ' + str(detail)[:220]) if (detail and not cond)
          else '', flush=True)
    if not cond:
        FAILS.append(name)


def src(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def _jy(body):
    lines = body.strip('\n').splitlines()
    base = min((len(ln) - len(ln.lstrip(' '))
                for ln in lines if ln.strip()), default=0)
    out = []
    for ln in lines:
        n = max(0, len(ln) - len(ln.lstrip(' ')) - base)
        out.append('\t' * (1 + n // 4) + ln.lstrip(' '))
    return '\n'.join(out) + '\n'


def run_snippet(name, body):
    path = '/tmp/r52_%s.jy' % name
    with open(path, 'w', encoding='utf-8') as f:
        f.write(_jy(body))
    out = subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'scratch_run.py'), path],
        capture_output=True, text=True, timeout=300)
    lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError('snippet %s produced no output: %s'
                           % (name, out.stderr[-400:]))
    return json.loads(lines[-1])


def _clone_doc(number, bean_name, weight, flagged=False):
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    doc = json.loads(raw)
    doc['batchNumber'] = number
    doc['artisan'] = {}
    doc.pop('stockDeducted', None)
    if flagged:
        doc['stockDeducted'] = True
    doc['beanName'] = bean_name
    doc.setdefault('metadata', {})['BeanName'] = bean_name
    doc.setdefault('metadata', {})['ChargeWeightG'] = weight
    return doc


def _insert_doc(number, doc, bean_name):
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data)"
           " SELECT %d, roast_start, roast_end, '%s',"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042"
           % (number, bean_name.replace("'", "''"), payload))


def _stock(bean):
    v = P.psql("SELECT stock_g FROM bean_stock "
               "WHERE bean_name = '%s'"
               % bean.replace("'", "''"))
    return v.strip() if v else None


def _cleanup_fixtures():
    for n in FIXTURES:
        P.psql("DELETE FROM batch_series WHERE batch_number"
               " = %d" % n)
        P.psql("DELETE FROM batches WHERE batch_number"
               " = %d" % n)
    P.psql("DELETE FROM bean_stock WHERE bean_name"
           " = 'R52 Bean'")


def static_checks():
    b = src(BATCHES)
    c = src(CORE)
    a = src(ARTISAN)
    bd = src(BUILDER)
    check('HUNT-361: _doc_auc defined in batches',
          'def _doc_auc(points, doc, end_sec):' in b)
    check('HUNT-361: build_document saves _doc_auc',
          "doc['auc'] = _doc_auc(pts, doc, "
          "vals['DropElapsedSec'])" in b)
    check('HUNT-361: editor recompute uses _doc_auc',
          "doc['auc'] = _doc_auc(series_pts, doc, end_v)"
          in b)
    check('HUNT-361: import assigns _doc_auc and builds '
          'aucDetail from the file',
          'doc[\'auc\'] = batches._doc_auc(' in a
          and "doc['aucDetail'] = {" in a
          and "'CHARGE': 'Charge'" in a)
    check('HUNT-361: live AUC clips at Drop with an '
          'interpolated endpoint',
          'clipped.append((float(drop_sec),' in c
          and 'HUNT-361' in c)
    check('HUNT-362: stored RoR is the offline value '
          'only, no live fallback',
          # HUNT-526 (polish round 76): RoR comes from
          # the merged curve map, same offline rule.
          "'ror': ror}" in b
          and 'ror_by_t.get' in b
          and "r if r is not None else p['ror']" not in b)
    check('HUNT-363: save records stockDeducted only '
          'when the deduction landed',
          "doc['stockDeducted'] = True" in b
          and '_deducted = stock_deduct(' in b)
    check('HUNT-363: delete refunds and edit settlement '
          'gate on the flag',
          "if not doc.get('stockDeducted'):" in b
          and '_stock_position(doc)' in b
          and "if not new_doc.get('stockDeducted') \\" in b
          # HUNT-550: the legacy unset-position path
          # invents a position only for flagged docs.
          and "if new_doc.get('stockDeducted'):" in b)
    check('HUNT-364: export fallback carries the '
          'stamped Charge and Drop endpoints',
          'timex.insert(0, 0.0)' in a
          and 'timex.append(_dt)' in a)
    check('HUNT-366: drop() publishes the tracked '
          'minimum as the turning point',
          'HUNT-366' in c
          and "int(_tpv['_TpMinElapsedSec'])" in c)
    check('HUNT-367: the document write paths keep '
          'the settled split-default dtrPct (no None '
          'gating)', 'if fc is not None else None' not in b
          and 'if fc_ev is not None else None' not in a
          and 'if fc_stamped else None' not in b)
    check('HUNT-367: live stats line reads DTR -- '
          'without FC Start',
          "if fc_c < 0:" in c and "dtr = '--'" in c)
    check('HUNT-368: _g_label formats large magnitudes '
          'through %.4f',
          'abs(f) >= 1e6' in b and "'%.4f' % f" in b)
    check('HUNT-365/367: builder carries the phase '
          'share text and DTR -- branches',
          'HUNT-365' in bd and 'HUNT-367' in bd)


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            for n in _walk(v):
                yield n
    elif isinstance(node, list):
        for v in node:
            for n in _walk(v):
                yield n


def view_checks():
    view = json.loads(src(PHASES_VIEW))
    subs = {}
    for node in _walk(view):
        meta = node.get('meta')
        if isinstance(meta, dict) and meta.get('name'):
            subs[meta['name']] = json.dumps(node)
    dry = subs.get('DrySegDetail', '')
    mai = subs.get('MaiSegDetail', '')
    dtr = subs.get('DtrLabel', '')
    check('HUNT-365: DrySegDetail text reads the '
          'published share before any target fallback',
          'PhaseDrySharePct} >= 0' in dry
          and dry.find('PhaseDrySharePct} >= 0')
          < dry.find('DropElapsedSec} > 0'), dry[:200])
    check('HUNT-365: MaiSegDetail text reads the '
          'published share before any target fallback',
          'PhaseMaiSharePct} >= 0' in mai
          and mai.find('PhaseMaiSharePct} >= 0')
          < mai.find('DropElapsedSec} > 0'), mai[:200])
    check('HUNT-367: DtrLabel requires a stamped FC '
          'Start for the numeric branch and has the '
          'DTR -- branch',
          'FirstCrackStartElapsedSec} >= 0' in dtr
          and "'DTR --'" in dtr, dtr[:200])


SNIPPET_AUC = """
    import roastery.batches as B
    import roastery.artisan as A
    out = {}
    pts = [(0, 400.0), (60, 200.0), (300, 300.0),
           (480, 380.0), (600, 410.0)]
    ev = {'charge': {'t': 0, 'tempF': 400.0},
          'dryEnd': {'t': 300, 'tempF': 300.0},
          'fcStart': {'t': 480, 'tempF': 380.0},
          'drop': {'t': 600, 'tempF': 410.0}}
    tp = {'t': 60, 'tempF': 200.0}

    def mk(begin, base, fe):
        return {'aucDetail': {'begin': begin,
                              'baseF': base,
                              'fromEvent': fe},
                'events': ev, 'turningPoint': tp}

    def _dense():
        # The same anchor curve sampled every 10 s, the
        # density a real roast records at; the legacy
        # curve_auc expectation (3.33) is the exact
        # integral of its above-charge tail.
        out_pts = []
        for i in range(len(pts) - 1):
            t0, v0 = pts[i]
            t1, v1 = pts[i + 1]
            t = t0
            while t < t1:
                out_pts.append(
                    (t, v0 + (v1 - v0) * (t - t0)
                     / (t1 - t0)))
                t += 10
        out_pts.append(pts[-1])
        return out_pts

    out['tp212'] = B._doc_auc(pts, mk('TP', 212.0, False), 600)
    out['charge212'] = B._doc_auc(
        pts, mk('Charge', 212.0, False), 600)
    out['tp_event'] = B._doc_auc(pts, mk('TP', 212.0, True), 600)
    out['dry212'] = B._doc_auc(
        pts, mk('Dry End', 212.0, False), 600)
    out['dry_event'] = B._doc_auc(
        pts, mk('Dry End', 212.0, True), 600)
    out['fc212'] = B._doc_auc(
        pts, mk('FC Start', 212.0, False), 600)
    out['fc_event'] = B._doc_auc(
        pts, mk('FC Start', 212.0, True), 600)
    out['legacy'] = B._doc_auc(
        _dense(), {'events': ev, 'turningPoint': tp}, 600)
    out['no_tp'] = B._doc_auc(
        pts, {'aucDetail': {'begin': 'TP', 'baseF': 212.0,
                            'fromEvent': False},
              'events': ev, 'turningPoint': None}, 600)
    out['g_big'] = B._g_label(123456789.123)
    out['g_plain'] = B._g_label(200.0)
    out['g_half'] = B._g_label(2.5)
    timex = [float(30 * i) for i in range(10)]
    temp2 = [350.0 + 60.0 * i / 9.0 for i in range(10)]
    base_prof = {'mode': 'F', 'timex': timex,
                 'temp2': temp2, 'temp1': [-1.0] * 10,
                 'roastepoch': 1764000000,
                 'weight': [200.0, 170.0, 'g']}
    prof = dict(base_prof)
    prof['timeindex'] = [0, 4, 0, 0, 0, 0, 9, 0]
    doc, ipts, _pr = A.profile_to_batch(prof, 9965)
    out['imp_dtr_zero'] = doc['phases']['dtrPct'] == 0.0
    out['imp_tp'] = doc['turningPoint']
    out['imp_auc'] = doc['auc']
    out['imp_auc_re'] = B._doc_auc(
        [(pt['t'], pt['bt']) for pt in ipts], doc,
        doc['totalSec'])
    prof2 = dict(base_prof)
    prof2['timeindex'] = [0, 4, 6, 0, 0, 0, 9, 0]
    doc2, _p2, _pr2 = A.profile_to_batch(prof2, 9966)
    out['imp_dtr'] = doc2['phases']['dtrPct']
    prof3 = dict(base_prof)
    prof3['timeindex'] = [0, 4, 6, 0, 0, 0, 9, 0]
    prof3['computed'] = {'AUCbegin': 'DE',
                         'AUCbase': 310.0,
                         'AUCfromeventflag': 0}
    doc3, _p3, _pr3 = A.profile_to_batch(prof3, 9967)
    out['imp_begin'] = doc3['aucDetail']['begin']
    out['imp_base'] = doc3['aucDetail']['baseF']
    out['imp_auc3'] = doc3['auc']
    out['imp_auc3_re'] = B._doc_auc(
        [(pt['t'], pt['bt']) for pt in _p3],
        {'aucDetail': {'begin': 'Dry End', 'baseF': 310.0,
                       'fromEvent': False},
         'events': doc3['events'],
         'turningPoint': doc3['turningPoint']},
        doc3['totalSec'])
    RESULT = out
"""

SNIPPET_STAGE = """
    import system
    import roastery.core as C
    import roastery.batches as B
    cols = ['t_offset_sec', 't_stamp', 'bean_temp_f',
            'rate_of_rise_f', 'fan_level', 'heat_level']
    now = system.date.now()
    rows = [[0, now, 400.0, 0.0, 5, 5],
            [60, now, 200.0, 0.0, 5, 5],
            [300, now, 300.0, 0.0, 5, 5],
            [480, now, 380.0, 0.0, 5, 5],
            [600, now, 410.0, 0.0, 5, 5]]
    ds = system.dataset.toDataSet(cols, rows)
    system.tag.writeBlocking([C.CURVE_SAMPLES], [ds])
    C.write_members([
        ('State', 'Roasting'), ('StartTime', now),
        ('BatchNumber', 9960), ('BeanName', 'R52 AUC Bean'),
        ('ChargeTime', now), ('ChargeTempF', 400.0),
        ('DropTime', now), ('DropTempF', 410.0),
        ('DropElapsedSec', 600), ('DryEndElapsedSec', 300),
        ('DryEndTempF', 300.0),
        ('FirstCrackStartElapsedSec', 480),
        ('FirstCrackStartTempF', 380.0),
        ('TurningPointElapsedSec', 60),
        ('TurningPointTempF', 200.0),
        ('AucBegin', 'TP'), ('AucBaseTempF', 212.0),
        ('AucBaseFromEvent', False)])
    C.update_live_auc(0.0)
    live = C.read_members(['AucLiveFMin'])['AucLiveFMin']
    doc = B.build_document()
    out = {'live': live, 'saved': doc['auc']}
    empty = system.dataset.toDataSet(cols, [])
    system.tag.writeBlocking([C.CURVE_SAMPLES], [empty])
    C.write_members([
        ('State', 'Idle'), ('StartTime', None),
        ('BatchNumber', 1042), ('BeanName', ''),
        ('ChargeTempF', 0.0), ('DropTempF', 0.0),
        ('DropElapsedSec', -1), ('DryEndElapsedSec', -1),
        ('DryEndTempF', 0.0),
        ('FirstCrackStartElapsedSec', -1),
        ('FirstCrackStartTempF', 0.0),
        ('TurningPointElapsedSec', -1),
        ('TurningPointTempF', 0.0),
        ('AucLiveFMin', 0.0), ('AucSinceFcFMin', 0.0)])
    RESULT = out
"""

SNIPPET_SERIES = """
    import roastery.batches as B
    temps = [390.0, 388.0, 386.0, 384.0, 383.0, 383.5,
             384.5, 386.0, 388.0, 390.0, 392.0, 394.0]
    pts = []
    for i, bt in enumerate(temps):
        pts.append({'t': i * 10, 'bt': bt,
                    'ror': -1530.0 if i == 1 else 0.0,
                    'fan': 5, 'heat': 5})
    n = B._insert_series(9961, pts)
    RESULT = {'n': n}
"""

SNIPPET_TP = """
    import system
    import roastery.core as C
    C.write_members([
        ('State', 'Roasting'),
        ('StartTime', system.date.addSeconds(
            system.date.now(), -600)),
        ('BeanTempF', 390.0),
        ('TurningPointElapsedSec', -1),
        ('TurningPointTempF', 0.0),
        ('_TpMinElapsedSec', 42), ('_TpMinTempF', 187.5),
        ('DropElapsedSec', -1),
        ('FirstCrackStartElapsedSec', -1)])
    C.drop()
    vals = C.read_members(['TurningPointElapsedSec',
                           'TurningPointTempF', 'State'])
    RESULT = {'tp_t': vals['TurningPointElapsedSec'],
              'tp_v': vals['TurningPointTempF'],
              'state': vals['State']}
"""

SNIPPET_ALOG = """
    import roastery.batches as B
    import roastery.artisan as A
    batch = B.get_batch(9964)
    prof = A.batch_to_profile(batch)
    comp = prof.get('computed') or {}
    RESULT = {'t_first': prof['timex'][0],
              't_last': prof['timex'][-1],
              'bt_first': prof['temp2'][0],
              'bt_last': prof['temp2'][-1],
              'charge_time': comp.get('CHARGE_time'),
              'dry_time': comp.get('DRY_time'),
              'fcs_time': comp.get('FCs_time'),
              'drop_time': comp.get('DROP_time'),
              'total': comp.get('totaltime'),
              'charge_bt': comp.get('CHARGE_BT')}
"""


def _approx(name, got, want, tol=1.5):
    check(name, got is not None and abs(got - want) <= tol,
          {'got': got, 'want': want})


def live_checks():
    r = run_snippet('auc', SNIPPET_AUC)
    # The 5 anchor fixture integrates by the trapezoid
    # shape both implementations share (902.0 / 990.0);
    # on a dense 1 s curve the same definitions read
    # 904.88 / 993.18 (the hunters' synthetic proof).
    _approx('HUNT-361: _doc_auc TP begin, fixed 212 base '
            'matches the live definition', r['tp212'], 902.0)
    _approx('HUNT-361: _doc_auc Charge begin', r['charge212'],
            990.0)
    _approx('HUNT-361: _doc_auc TP begin, from event base',
            r['tp_event'], 1010.00)
    _approx('HUNT-361: _doc_auc Dry End begin, fixed base',
            r['dry212'], 750.00)
    _approx('HUNT-361: _doc_auc Dry End begin, from event',
            r['dry_event'], 310.00)
    _approx('HUNT-361: _doc_auc FC Start begin, fixed base',
            r['fc212'], 366.00)
    _approx('HUNT-361: _doc_auc FC Start begin, from event',
            r['fc_event'], 30.00)
    _approx('HUNT-361: a document with no aucDetail keeps '
            'the legacy curve_auc', r['legacy'], 3.33, 0.1)
    # HUNT-612: TP begin with no stored TP scans the
    # curve minimum like phase analysis, not 0.0.
    _approx('HUNT-612: an unresolved TP begin scans '
            'the curve', r['no_tp'], 902.0, 0.1)
    check('HUNT-368: _g_label prints a large magnitude '
          'exactly', r['g_big'] == '123456789.123', r['g_big'])
    check('HUNT-368: _g_label plain values unchanged',
          r['g_plain'] == '200' and r['g_half'] == '2.5',
          (r['g_plain'], r['g_half']))
    check('HUNT-367: an import with no FC Start keeps '
          'the settled split-default dtrPct 0.0',
          r['imp_dtr_zero'], r['imp_dtr_zero'])
    _approx('HUNT-367: an import with FC Start stores '
            'the DTR ratio', r['imp_dtr'], 33.333, 0.6)
    check('HUNT-361: the import turning point is read '
          'off the curve', r['imp_tp'] is not None
          and r['imp_tp'].get('t') == 0, r['imp_tp'])
    _approx('HUNT-361: the import AUC equals the '
            '_doc_auc recompute', r['imp_auc'],
            r['imp_auc_re'], 0.01)
    check('HUNT-361: the import carries the file AUC '
          'settings', r['imp_begin'] == 'Dry End'
          and r['imp_base'] == 310.0,
          (r['imp_begin'], r['imp_base']))
    _approx('HUNT-361: the imported AUC uses those '
            'settings', r['imp_auc3'], r['imp_auc3_re'], 0.01)

    r = run_snippet('stage', SNIPPET_STAGE)
    _approx('HUNT-361: the live AUC readout at Drop '
            'matches the shipped definition', r['live'],
            902.0, 3.0)
    _approx('HUNT-361: build_document saves the live '
            'AUC for the same roast', r['saved'], 902.0, 3.0)
    _approx('HUNT-361: live and saved AUC agree',
            r['saved'], r['live'], 3.0)

    _insert_doc(9961, _clone_doc(9961, 'R52 Bean', 200.0),
                'R52 Bean')
    mode = P.tag(B + '/SeriesCaptureMode')
    if mode != 'Library':
        P.write_tags([(B + '/SeriesCaptureMode', 'Library')])
    run_snippet('series', SNIPPET_SERIES)
    if mode != 'Library':
        P.write_tags([(B + '/SeriesCaptureMode', mode)])
    n_rows = P.psql("SELECT count(*) FROM batch_series "
                    "WHERE batch_number = 9961").strip()
    n_spike = P.psql("SELECT count(*) FROM batch_series "
                     "WHERE batch_number = 9961 "
                     "AND rate_of_rise_f = -1530").strip()
    n_null10 = P.psql("SELECT count(*) FROM batch_series "
                      "WHERE batch_number = 9961 "
                      "AND t_offset_sec = 10 "
                      "AND rate_of_rise_f IS NULL").strip()
    n_ror = P.psql("SELECT count(*) FROM batch_series "
                   "WHERE batch_number = 9961 "
                   "AND rate_of_rise_f IS NOT NULL").strip()
    check('HUNT-362: all 12 points stored', n_rows == '12',
          n_rows)
    check('HUNT-362: the live captured spike is not '
          'stored', n_spike == '0', n_spike)
    check('HUNT-362: a sample the offline path blanks '
          'stores NULL RoR', n_null10 == '1', n_null10)
    check('HUNT-362: later samples carry the offline '
          'RoR', n_ror.isdigit() and int(n_ror) >= 1, n_ror)

    P.psql("INSERT INTO bean_stock VALUES ('R52 Bean', 1000)")
    _insert_doc(9962, _clone_doc(9962, 'R52 Bean', 200.0),
                'R52 Bean')
    _insert_doc(9963, _clone_doc(9963, 'R52 Bean', 200.0,
                                 flagged=True), 'R52 Bean')
    r = run_snippet('deduct', """
        import roastery.batches as B
        RESULT = {'ok': B.stock_deduct('R52 Bean', 100.0),
                  'missing': B.stock_deduct(
                      'R52 Missing Bean', 100.0)}
    """)
    # HUNT-543 (round 77): the return is actual grams,
    # not a boolean; a missing row took 0.0.
    check('HUNT-363: stock_deduct reports the actual '
          'grams deducted', r['ok'] == 100.0
          and r['missing'] == 0.0, r)
    check('HUNT-363: the deduction landed exactly once',
          _stock('R52 Bean') == '900', _stock('R52 Bean'))
    r = run_snippet('del_unflagged', """
        import roastery.batches as B
        RESULT = {'del': B.delete_batch(9962)}
    """)
    check('HUNT-363: deleting a batch that never '
          'deducted refunds nothing', r['del'] == 1
          and _stock('R52 Bean') == '900',
          (r, _stock('R52 Bean')))
    r = run_snippet('del_flagged', """
        import roastery.batches as B
        RESULT = {'del': B.delete_batch(9963)}
    """)
    check('HUNT-363: deleting a flagged batch refunds '
          'its deduction', r['del'] == 1
          and _stock('R52 Bean') == '1100',
          (r, _stock('R52 Bean')))
    run_snippet('settle_unflagged', """
        import roastery.batches as B
        B._stock_settle_edit('R52 Bean', 200.0,
            {'beanName': 'R52 Bean',
             'metadata': {'ChargeWeightG': 400.0}})
        RESULT = {'done': True}
    """)
    check('HUNT-363: an edit to an unflagged batch '
          'settles nothing', _stock('R52 Bean') == '1100',
          _stock('R52 Bean'))
    run_snippet('settle_flagged', """
        import roastery.batches as B
        B._stock_settle_edit('R52 Bean', 200.0,
            {'beanName': 'R52 Bean', 'stockDeducted': True,
             'metadata': {'ChargeWeightG': 400.0}})
        RESULT = {'done': True}
    """)
    check('HUNT-363: an edit to a flagged batch settles '
          'the delta', _stock('R52 Bean') == '900',
          _stock('R52 Bean'))

    r = run_snippet('tp', SNIPPET_TP)
    check('HUNT-366: drop() publishes the tracked '
          'minimum as the turning point', r['tp_t'] == 42
          and r['tp_v'] == 187.5 and r['state'] == 'Dropped',
          r)
    P.write_tags([(B + '/State', 'Idle'),
                  (B + '/TurningPointElapsedSec', -1),
                  (B + '/TurningPointTempF', 0.0),
                  (B + '/_TpMinElapsedSec', -1),
                  (B + '/_TpMinTempF', 0.0),
                  (B + '/DropElapsedSec', -1)])

    r = run_snippet('stats', """
        import system
        import roastery.core as C
        C.write_members([
            ('State', 'Dropped'),
            ('StartTime', system.date.addSeconds(
                system.date.now(), -500)),
            ('DryEndElapsedSec', 200),
            ('FirstCrackStartElapsedSec', -1),
            ('DropElapsedSec', 500)])
        RESULT = {'line': C.stats_line_text()}
    """)
    check('HUNT-367: the live stats line reads DTR -- '
          'with no FC Start stamp', 'DTR --' in r['line']
          and 'DTR 0%' not in r['line'], r['line'])
    r = run_snippet('stats2', """
        import roastery.core as C
        C.write_members([('FirstCrackStartElapsedSec', 300)])
        RESULT = {'line': C.stats_line_text()}
    """)
    check('HUNT-367: the live stats line reads the DTR '
          'ratio with FC Start stamped',
          'DTR 40%' in r['line'], r['line'])
    run_snippet('stats_restore', """
        import roastery.core as C
        C.write_members([
            ('State', 'Idle'), ('StartTime', None),
            ('DryEndElapsedSec', -1),
            ('FirstCrackStartElapsedSec', -1),
            ('DropElapsedSec', -1)])
        RESULT = {'done': True}
    """)

    doc = _clone_doc(9964, 'R52 Bean', 200.0)
    doc['totalSec'] = 23
    doc['events'] = {
        'charge': {'t': 0, 'ts': None, 'tempF': 392.0},
        'dryEnd': {'t': 12, 'ts': None, 'tempF': 375.0},
        'fcStart': {'t': 15, 'ts': None, 'tempF': 373.0},
        'fcEnd': None, 'scStart': None, 'scEnd': None,
        'drop': {'t': 23, 'ts': None, 'tempF': 390.0},
        'custom': []}
    _insert_doc(9964, doc, 'R52 Bean')
    for t, bt in ((2, 391.0), (5, 385.0), (10, 378.0),
                  (12, 375.0), (15, 373.0), (20, 380.0),
                  (22, 388.0)):
        P.psql("INSERT INTO batch_series (batch_number,"
               " t_offset_sec, bean_temp_f) VALUES"
               " (9964, %d, %s)" % (t, bt))
    r = run_snippet('alog', SNIPPET_ALOG)
    check('HUNT-364: the exported curve starts at the '
          'stamped Charge', r['t_first'] == 0.0
          and r['bt_first'] == 392.0, r)
    check('HUNT-364: the exported curve ends at the '
          'stamped Drop', r['t_last'] == 23.0
          and r['bt_last'] == 390.0, r)
    check('HUNT-364: the computed block event times '
          'match the document', r['charge_time'] == 0.0
          and r['dry_time'] == 12.0
          and r['fcs_time'] == 15.0
          and r['drop_time'] == 23.0
          and r['total'] == 23.0, r)
    check('HUNT-364: the computed charge temp is the '
          'stamped temp', r['charge_bt'] == 392.0, r)


def main():
    _cleanup_fixtures()
    try:
        static_checks()
        view_checks()
        live_checks()
    finally:
        _cleanup_fixtures()
    print('r52 freshhunt: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
