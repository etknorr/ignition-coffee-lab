"""Polish round 19 fresh hunt suite: HUNT-134 to HUNT-140.

HUNT-134: the editor phase recompute (_apply_events)
zeroed the Maillard split whenever Dry End or FC Start
was unstamped (cleared in the editor after a missed
stamp), so the stored phases summed to a fraction of
the total. Both branches now use the document defaults
(build_document / profile_to_batch): an unstamped Dry
End is 0 and an unstamped FC Start is the total, with
the HUNT-121 clamps.

HUNT-135: the BatchDetail phase analysis table
(_phase_analysis) used the raw event times as bounds,
so a real batch missing a Dry End lost its Maillard
row and a batch missing both bounding events got no
rows at all, while the stats line above the table
showed the splits. Real (non-seeded) batches now get
the same defaults for the bounds; seeded batches keep
the raw bounds and their stored-split fallback.

HUNT-136: roast_degree(None) and roast_degree(0) read
'Cinnamon', so a batch with no Drop (aborted roast, or
a drop-less .alog import) showed a fabricated degree.
No drop temp now means no degree ('').

HUNT-137: RE-RAISED from the round 18 dismissal and
re-dismissed on the same evidence. The .alog export
computed block writes total_yield -50.0 g,
roast_defects_loss 125% and total_loss 116.7% when the
defects weight exceeds the roasted weight. Those are
Artisan's own numbers from the same inputs (Artisan
weight_loss over res = wout - defects, main.py:16853
and 16889), and the export's contract is to be the
file Artisan would write; Roastery's own display side
keeps the HUNT-130 guard. Pinned live below so the
parity is a decision, not drift.

HUNT-138: the .alog export dropped bean metadata the
import side reads or the document holds: moisture
greens and operator (Artisan keys the export never
wrote) and the provenance fields (Origin, Region,
Farm, Altitude, Variety, Process, RoastLevel,
HarvestYear), which have no Artisan slot. The export
now writes moisture_greens and operator from the
current metadata and carries the provenance in one
roastery_meta key that profile_to_batch restores.
Pops precede the writes so a value the editor cleared
cannot resurrect from the verbatim settings copy
(the HUNT-114 trap).

HUNT-139: .alog export crashed with 'index out of
range: 0' on a batch with no curve samples (every
editor created batch): _computed_for indexed timex[0]
on an empty list. The index is now bounds checked;
every other block in the function already no-ops on
empty arrays, and the weight block still writes.

HUNT-140: a long bean name in the Log table wrapped
inside its cell: the Perspective table renders cell text
in a .content div with white-space normal, so a 90
character name in the 68px phone Bean column wrapped
onto eleven lines and the row grew from its configured
40px to a measured 209px, squeezing every other column
(DOM probe). The advanced stylesheet now keeps cell
text on one line with an ellipsis under both roast
table classes (.psc-roast-table and .psc-roast-table-sm
.ia_table__cell .content: display block, nowrap, hidden,
ellipsis); display block is what makes the ellipsis
render, since the default flex .content clips its
anonymous flex item without ellipsizing. Proven below
in the browser at 360px in both themes.

Suite-side fix (finisher, 2026-11-25): the meta snippet
measured len() of build_alog_text's (filename, text)
tuple, which is always 2; it now measures the text.
The app was never at fault on that check.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0 events,
ThemeMode System, batch 1042 staged).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r19-screenshots')
B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
FAILS = []
PASSES = [0]


def check(name, cond, detail=''):
    PASSES[0] += 1 if cond else 0
    print(('PASS' if cond else 'FAIL'), '|', name,
          ('| ' + str(detail)[:220]) if (detail and not cond)
          else '', flush=True)
    if not cond:
        FAILS.append(name)


def src(path):
    with open(path) as f:
        return f.read()


def run_snippet(name, body):
    path = '/tmp/r19_%s.jy' % name
    with open(path, 'w') as f:
        f.write(body)
    out = subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'scratch_run.py'), path],
        capture_output=True, text=True, timeout=300)
    lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError('snippet %s produced no output: %s'
                           % (name, out.stderr[-400:]))
    return json.loads(lines[-1])


def static_checks():
    b = src(BATCHES)
    a = src(ARTISAN)
    bd = src(BUILDER)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-134: editor fc default (%s)' % tag,
              'fc_v = fc if fc is not None else drop_t' in text)
        check('HUNT-135: analysis fc default (%s)' % tag,
              'fc_b = drop_t if drop_t is not None else total'
              in text)
        check('HUNT-135: analysis defaults skip seeded (%s)'
              % tag, 'if not seeded:' in text)
        check('HUNT-136: no drop temp, no degree (%s)' % tag,
              'if drop_temp_f is None:' in text
              and "        return ''" in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-139: computed t0 bounds checked (%s)'
              % tag, 'and 0 <= ti[0] < len(timex)' in text)
        check('HUNT-138: export writes moisture_greens (%s)'
              % tag, "profile['moisture_greens']" in text)
        check('HUNT-138: export writes operator (%s)' % tag,
              "profile['operator']" in text)
        check('HUNT-138: export writes roastery_meta (%s)'
              % tag, "profile['roastery_meta'] = _prov" in text)
        check('HUNT-138: cleared values popped first (%s)'
              % tag, "profile.pop('roastery_meta', None)"
              in text)
        check('HUNT-138: import restores roastery_meta (%s)'
              % tag, "_rm = p.get('roastery_meta') or {}"
              in text)
    for rel in ('ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py'):
        check('gateway byte identical: %s' % rel.split('/')[-1],
              open(os.path.join(GW, rel), 'rb').read()
              == open(os.path.join(PROJ, rel), 'rb').read())


SNIPPET_MAIN = """
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\tdef base_doc():
\t\treturn {'events': {
\t\t    'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
\t\t    'dryEnd': {'t': 240, 'ts': None, 'tempF': 300.0},
\t\t    'fcStart': {'t': 480, 'ts': None, 'tempF': 390.0},
\t\t    'fcEnd': None, 'scStart': None, 'scEnd': None,
\t\t    'drop': {'t': 600, 'ts': None, 'tempF': 415.0},
\t\t    'custom': []},
\t\t    'metadata': {}, 'roastStart': None,
\t\t    'totalSec': 600, 'roastEnd': None}
\td = base_doc()
\tout['ctl_err'] = B._apply_events(d, {})
\tout['ctl_phases'] = d['phases']
\td = base_doc()
\tout['a_err'] = B._apply_events(
\t    d, {'Ev_dryEnd_t': '', 'Ev_fcStart_t': ''})
\tout['a_phases'] = d['phases']
\tout['a_total'] = d['totalSec']
\tout['a_degree'] = d.get('roastDegree')
\td = base_doc()
\tout['b_err'] = B._apply_events(d, {'Ev_fcStart_t': ''})
\tout['b_phases'] = d['phases']
\td = base_doc()
\tout['c_err'] = B._apply_events(d, {'Ev_dryEnd_t': ''})
\tout['c_phases'] = d['phases']
\td = base_doc()
\tout['e_err'] = B._apply_events(
\t    d, {'Ev_drop_t': '', 'Ev_dryEnd_t': ''})
\tout['e_phases'] = d['phases']
\tout['e_total'] = d['totalSec']
\tpts = [(float(t), 200.0 + 0.35 * t)
\t       for t in range(0, 601, 10)]
\tdef mkdoc(events, phases, total, seeded=False):
\t\tdoc = {'events': events, 'phases': phases,
\t\t       'totalSec': total, 'metadata': {}}
\t\tif seeded:
\t\t\tdoc['seededFromRoastLog'] = True
\t\treturn doc
\tev = {'charge': {'t': 0, 'tempF': 200.0},
\t      'drop': {'t': 600, 'tempF': 410.0}}
\tdoc = mkdoc(ev, {'dryingSec': 0, 'maillardSec': 600,
\t                 'developmentSec': 0, 'dtrPct': 0.0}, 600)
\trows, _tp, extra = B._phase_analysis(doc, pts)
\tout['pa_a_rows'] = [r[0] for r in rows]
\tout['pa_a_time'] = [r[1] for r in rows]
\tout['pa_a_maillard'] = extra['phases'].get(
\t    'Maillard', {}).get('sec')
\tev2 = {'charge': {'t': 0, 'tempF': 200.0},
\t       'fcStart': {'t': 480, 'tempF': 368.0},
\t       'drop': {'t': 600, 'tempF': 410.0}}
\tdoc2 = mkdoc(ev2, {'dryingSec': 0, 'maillardSec': 480,
\t                   'developmentSec': 120,
\t                   'dtrPct': 20.0}, 600)
\trows2, _tp2, _ex2 = B._phase_analysis(doc2, pts)
\tout['pa_b_rows'] = [r[0] for r in rows2]
\tout['pa_b_shares'] = [r[2] for r in rows2]
\tev3 = {'charge': {'t': 0, 'tempF': 200.0},
\t       'dryEnd': {'t': 240, 'tempF': 284.0},
\t       'fcStart': {'t': 480, 'tempF': 368.0},
\t       'drop': {'t': 600, 'tempF': 410.0}}
\tdoc3 = mkdoc(ev3, {'dryingSec': 240, 'maillardSec': 240,
\t                   'developmentSec': 120,
\t                   'dtrPct': 20.0}, 600)
\trows3, _tp3, _ex3 = B._phase_analysis(doc3, pts)
\tout['pa_c_rows'] = [r[0] for r in rows3]
\tout['pa_c_shares'] = [r[2] for r in rows3]
\tdoc4 = mkdoc({}, {'dryingSec': 60, 'maillardSec': 120,
\t                  'developmentSec': 60, 'dtrPct': 25.0},
\t             240, seeded=True)
\trows4, _tp4, _ex4 = B._phase_analysis(doc4, [])
\tout['pa_d_rows'] = [r[0] for r in rows4]
\tout['deg_none'] = B.roast_degree(None)
\tout['deg_zero'] = B.roast_degree(0.0)
\tout['deg_415'] = B.roast_degree(415.0)
\tout['deg_380'] = B.roast_degree(380.0)
\tc137 = A._computed_for(
\t    {}, [0.0, 60.0], [-1.0, -1.0], [200.0, 210.0],
\t    [0, 0, 0, 0, 0, 0, 0, 0], 'F',
\t    {'metadata': {'ChargeWeightG': 300.0,
\t                  'WeightOutG': 200.0,
\t                  'DefectsWeightG': 250.0}})
\tout['c137_yield'] = c137.get('total_yield')
\tout['c137_dl'] = c137.get('roast_defects_loss')
\tout['c137_tl'] = c137.get('total_loss')
\tc139 = A._computed_for(
\t    {}, [], [], [], [0, 0, 0, 0, 0, 0, 0, 0], 'F',
\t    {'metadata': {'ChargeWeightG': 200.0,
\t                  'WeightOutG': 170.0}})
\tout['c139_weightin'] = c139.get('weightin')
\tout['c139_weightout'] = c139.get('weightout')
\tRESULT = out
"""

SNIPPET_META = """
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\tb42 = B.get_batch(1042)
\tdoc = system.util.jsonDecode(
\t    system.util.jsonEncode(b42['document']))
\tmeta = doc['metadata']
\tmeta['Origin'] = 'Huila, Colombia'
\tmeta['Region'] = 'Huila'
\tmeta['Farm'] = 'Finca La Esperanza'
\tmeta['Altitude'] = '1750 m'
\tmeta['Variety'] = 'Caturra'
\tmeta['Process'] = 'Washed'
\tmeta['RoastLevel'] = 'Medium'
\tmeta['HarvestYear'] = 2024
\tmeta['MoisturePct'] = 10.5
\tmeta['OperatorName'] = 'Eric K'
\tbatch = {'batchNumber': 1042, 'document': doc,
\t         'roastStart': b42['roastStart'],
\t         'roastEnd': b42['roastEnd']}
\tprof = A.batch_to_profile(batch)
\trm = prof.get('roastery_meta') or {}
\tout['exp_origin'] = rm.get('Origin')
\tout['exp_year'] = rm.get('HarvestYear')
\tout['exp_variety'] = rm.get('Variety')
\tout['exp_moisture'] = prof.get('moisture_greens')
\tout['exp_operator'] = prof.get('operator')
\tdoc2, _pts2, _pr2 = A.profile_to_batch(prof, 9941)
\tm2 = doc2['metadata']
\tout['imp_origin'] = m2.get('Origin')
\tout['imp_region'] = m2.get('Region')
\tout['imp_farm'] = m2.get('Farm')
\tout['imp_altitude'] = m2.get('Altitude')
\tout['imp_variety'] = m2.get('Variety')
\tout['imp_process'] = m2.get('Process')
\tout['imp_level'] = m2.get('RoastLevel')
\tout['imp_year'] = m2.get('HarvestYear')
\tout['imp_moisture'] = m2.get('MoisturePct')
\tout['imp_operator'] = m2.get('OperatorName')
\tdoc['artisan'] = {}
\tdoc['batchNumber'] = 9942
\tdoc['beanName'] = 'Manual Entry Probe'
\tparams = {'batch_number': 9942,
\t          'roast_start': b42['roastStart'],
\t          'roast_end': b42['roastEnd'],
\t          'bean_name': 'Manual Entry Probe',
\t          'drop_temp_f': b42['dropTempF'],
\t          'data': system.util.jsonEncode(doc)}
\tB._run(B.NQ_INSERT, params)
\tout['alog_err'] = ''
\ttry:
\t\t_txt = A.build_alog_text(9942)
\t\ttxt = _txt[1] if isinstance(_txt, (list, tuple)) else _txt
\t\tout['alog_len'] = len(txt)
\texcept Exception as e:
\t\tout['alog_err'] = str(e)
\tB.delete_batch(9942)
\tout['alog_deleted'] = B.get_batch(9942) is None
\tRESULT = out
"""

SNIPPET_FIXTURE = """
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\tb42 = B.get_batch(1042)
\tdoc = system.util.jsonDecode(
\t    system.util.jsonEncode(b42['document']))
\tdoc['batchNumber'] = 9943
\tdoc['beanName'] = 'No Dry End Probe'
\tdoc['artisan'] = {}
\tdoc['events'] = {
\t    'charge': {'t': 0, 'ts': None, 'tempF': 200.0},
\t    'dryEnd': None, 'fcStart': None, 'fcEnd': None,
\t    'scStart': None, 'scEnd': None,
\t    'drop': {'t': 600, 'ts': None, 'tempF': 410.0},
\t    'custom': []}
\tdoc['totalSec'] = 600
\tdoc['dropTempF'] = 410.0
\tdoc['roastDegree'] = B.roast_degree(410.0)
\tdoc['phases'] = {'dryingSec': 0, 'maillardSec': 600,
\t                 'developmentSec': 0, 'dtrPct': 0.0}
\tpts = [{'t': t, 'bt': 200.0 + 0.35 * t}
\t       for t in range(0, 601, 10)]
\tdoc['phaseAnalysis'] = B.phase_analysis(
\t    doc, [(p['t'], p['bt']) for p in pts])
\tparams = {'batch_number': 9943,
\t          'roast_start': b42['roastStart'],
\t          'roast_end': b42['roastEnd'],
\t          'bean_name': 'No Dry End Probe',
\t          'drop_temp_f': 410.0,
\t          'data': system.util.jsonEncode(doc)}
\tB._run(B.NQ_INSERT, params)
\tA._insert_points(9943, pts)
\tout['staged'] = B.stage_detail(9943)
\tRESULT = out
"""


def live_checks():
    r = run_snippet('main', SNIPPET_MAIN)
    check('HUNT-134 live: control phases unchanged',
          r['ctl_err'] is None
          and r['ctl_phases'] == {
              'dryingSec': 240, 'maillardSec': 240,
              'developmentSec': 120, 'dtrPct': 20.0}, r)
    check('HUNT-134 live: drop only reads all Maillard',
          r['a_err'] is None
          and r['a_phases'] == {
              'dryingSec': 0, 'maillardSec': 600,
              'developmentSec': 0, 'dtrPct': 0.0}
          and r['a_total'] == 600, r)
    check('HUNT-134 live: cleared FC keeps Maillard 360',
          r['b_err'] is None
          and r['b_phases']['maillardSec'] == 360
          and r['b_phases']['developmentSec'] == 0, r)
    check('HUNT-134 live: cleared Dry End keeps 480/120',
          r['c_err'] is None
          and r['c_phases']['maillardSec'] == 480
          and r['c_phases']['developmentSec'] == 120
          and r['c_phases']['dtrPct'] == 20.0, r)
    check('HUNT-134 live: drop cleared, FC only, 480',
          r['e_err'] is None
          and r['e_phases']['maillardSec'] == 480
          and r['e_total'] == 480, r)
    check('HUNT-136 live: degree still set from drop temp',
          r['a_degree'] == 'Full City', r)
    # HUNT-504/508: pre-Dry-End drop closes Drying at Drop;
    # missed Dry End with FC stamped shows Development only.
    check('HUNT-135 live: drop only shows the Drying row',
          r['pa_a_rows'] == ['Drying']
          and r['pa_a_time'] == ['10:00']
          and r['pa_a_maillard'] is None, r)
    check('HUNT-135 live: no Dry End shows Dev only',
          r['pa_b_rows'] == ['Development']
          and r['pa_b_shares'] == ['20%'], r)
    check('HUNT-135 live: full events unchanged, sum 100',
          r['pa_c_rows'] == ['Drying', 'Maillard',
                             'Development']
          and r['pa_c_shares'] == ['40%', '40%', '20%'], r)
    check('HUNT-135 live: seeded fallback unchanged',
          r['pa_d_rows'] == ['Drying', 'Maillard',
                             'Development'], r)
    check('HUNT-136 live: no drop temp, no degree',
          r['deg_none'] == '' and r['deg_zero'] == '', r)
    check('HUNT-136 live: real temps still graded',
          r['deg_415'] == 'Full City'
          and r['deg_380'] == 'Cinnamon', r)
    # HUNT-980 pin move: junk weights (out over in,
    # defects over out) omit yield and loss figures
    # instead of exporting negative or over-100
    # arithmetic.
    check('HUNT-137/980 pin: junk export omits yield/loss',
          r['c137_yield'] is None
          and r['c137_dl'] is None
          and r['c137_tl'] is None, r)
    check('HUNT-139 live: empty curve computed no crash',
          r['c139_weightin'] == 200.0
          and r['c139_weightout'] == 170.0, r)
    r = run_snippet('meta', SNIPPET_META)
    check('HUNT-138 live: export carries provenance',
          r['exp_origin'] == 'Huila, Colombia'
          and r['exp_year'] == 2024
          and r['exp_variety'] == 'Caturra', r)
    check('HUNT-138 live: export writes greens moisture',
          r['exp_moisture'] == 10.5, r)
    check('HUNT-138 live: export writes operator',
          r['exp_operator'] == 'Eric K', r)
    check('HUNT-138 live: round trip restores provenance',
          r['imp_origin'] == 'Huila, Colombia'
          and r['imp_region'] == 'Huila'
          and r['imp_farm'] == 'Finca La Esperanza'
          and r['imp_altitude'] == '1750 m'
          and r['imp_variety'] == 'Caturra'
          and r['imp_process'] == 'Washed'
          and r['imp_level'] == 'Medium'
          and r['imp_year'] == 2024, r)
    check('HUNT-138 live: round trip restores moisture '
          'and operator',
          r['imp_moisture'] == 10.5
          and r['imp_operator'] == 'Eric K', r)
    check('HUNT-139 live: editor batch exports an .alog',
          r['alog_err'] == '' and r['alog_len'] > 100, r)
    check('HUNT-139 live: fixture batch deleted after',
          r['alog_deleted'] is True, r)


def browser_checks():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    r = run_snippet('fixture', SNIPPET_FIXTURE)
    check('HUNT-135 fixture: batch 9943 staged',
          r['staged'] is True, r)
    P.write_tags([(TM, 'Dark')])
    try:
        with sync_playwright() as pw:
            browser = R5.launch(pw)
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 800},
                timezone_id='America/Denver')
            page = R5.open_page(ctx, '/log/detail')
            try:
                rows = page.locator('.ia_table__row')
                texts = []
                for i in range(rows.count()):
                    texts.append(
                        rows.nth(i).inner_text().replace(
                            '\n', ' ').strip())
                joined = ' | '.join(texts)
                check('HUNT-135 browser: Maillard row renders '
                      'on BatchDetail at 360',
                      any(t.startswith('Maillard')
                          and '10:00' in t for t in texts),
                      joined[:300])
                check('HUNT-135 browser: no Drying or Dev '
                      'row invented',
                      not any(t.startswith('Drying')
                              or t.startswith('Development')
                              for t in texts), joined[:300])
                shot = os.path.join(
                    SHOTS, 'r19-detail-nodry-360.png')
                page.screenshot(path=shot, timeout=60000)
                check('HUNT-135 browser: screenshot saved',
                      os.path.getsize(shot) > 10000, shot)
            finally:
                ctx.close()
                browser.close()
    finally:
        P.psql('DELETE FROM batches WHERE batch_number = 9943')
        P.psql('DELETE FROM batch_events'
               ' WHERE batch_number = 9943')
        run_snippet('restage', """
\timport roastery.batches as B
\tRESULT = {'staged': B.stage_detail(1042)}
""")
        out = subprocess.run(
            [os.path.join(LAB, 'wsvenv/bin/python'),
             os.path.join(LAB, 'cleanup_workspace.py')],
            capture_output=True, text=True, timeout=600)
        check('cleanup restores the lab',
              out.returncode == 0,
              out.stderr[-300:] if out.returncode else '')
        P.write_tags([(TM, 'System')])



LONGNAME = ('Ethiopia Yirgacheff Konga Washing Station '
            'Natural Process Lc Number Forty Two Reserve')

SNIPPET_STAGE_LONG = """
\timport roastery.batches as B
\tb = B.get_batch(1048)
\tdoc = system.util.jsonDecode(
\t    system.util.jsonEncode(b['document']))
\tdoc['batchNumber'] = 9907
\tdoc['beanName'] = '%s'
\tparams = {'batch_number': 9907,
\t          'roast_start': b['roastStart'],
\t          'roast_end': b['roastEnd'],
\t          'bean_name': '%s',
\t          'drop_temp_f': b['dropTempF'],
\t          'data': system.util.jsonEncode(doc)}
\tB._run(B.NQ_INSERT, params)
\tRESULT = {'staged': B.get_batch(9907) is not None}
""" % (LONGNAME, LONGNAME)

ROW_JS = """
() => {
  const rows = [...document.querySelectorAll('.ia_table__row')];
  for (const r of rows) {
    if (!r.textContent.includes('9,907')) continue;
    const cell = r.querySelector(
      '[data-column-id="bean_name"] .content');
    const cs = cell ? getComputedStyle(cell) : null;
    return {rowH: Math.round(r.getBoundingClientRect().height),
            ws: cs ? cs.whiteSpace : '',
            ov: cs ? cs.overflow : '',
            tov: cs ? cs.textOverflow : '',
            truncated: cell ?
              cell.scrollWidth > cell.clientWidth : false};
  }
  return null;
}
"""

DETAIL_JS = """
() => {
  const rows = [...document.querySelectorAll('.ia_table__row')];
  return {count: rows.length,
          maxH: rows.reduce((m, r) => Math.max(
              m, Math.round(r.getBoundingClientRect().height)),
              0)};
}
"""


def hunt140_checks():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    r = run_snippet('stagelong', SNIPPET_STAGE_LONG)
    check('HUNT-140 fixture: long name batch staged',
          r['staged'] is True, r)
    try:
        with sync_playwright() as pw:
            # One browser per segment: the single-process
            # Chromium on this VM can die between contexts
            # (it did on the first version of this check,
            # after the Dark pass), and a fresh launch per
            # segment keeps one crash from losing the rest.
            for mode, suffix in (('Dark', 'dark'),
                                 ('Light', 'light')):
                P.write_tags([(TM, mode)])
                browser = R5.launch(pw)
                ctx = browser.new_context(
                    viewport={'width': 360, 'height': 800},
                    timezone_id='America/Denver')
                page = R5.open_page(ctx, '/log')
                try:
                    page.wait_for_timeout(2000)
                    m = page.evaluate(ROW_JS)
                    check('HUNT-140 browser: long bean row '
                          'stays one line (%s)' % mode,
                          m is not None and m['rowH'] <= 44
                          and m['ws'] == 'nowrap'
                          and m['ov'] == 'hidden'
                          and m['tov'] == 'ellipsis'
                          and m['truncated'], m)
                    shot = os.path.join(
                        SHOTS, 'r19-log-longname-fixed-%s-360.png'
                        % suffix)
                    page.screenshot(path=shot, timeout=60000)
                    check('HUNT-140 browser: screenshot saved '
                          '(%s)' % mode,
                          os.path.getsize(shot) > 10000, shot)
                finally:
                    ctx.close()
                    browser.close()
            P.write_tags([(TM, 'Dark')])
            run_snippet('restage', """
\timport roastery.batches as B
\tRESULT = {'staged': B.stage_detail(1042)}
""")
            browser = R5.launch(pw)
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 800},
                timezone_id='America/Denver')
            page = R5.open_page(ctx, '/log/detail')
            try:
                page.wait_for_timeout(1500)
                d = page.evaluate(DETAIL_JS)
                check('HUNT-140 browser: detail tables keep '
                      'single line rows',
                      d['count'] > 0 and d['maxH'] <= 44, d)
                shot = os.path.join(
                    SHOTS, 'r19-detail-fixed-dark-360.png')
                page.screenshot(path=shot, timeout=60000)
            finally:
                ctx.close()
                browser.close()
    finally:
        P.psql('DELETE FROM batches WHERE batch_number = 9907')
        P.psql('DELETE FROM batch_events'
               ' WHERE batch_number = 9907')
        P.psql('DELETE FROM batch_series'
               ' WHERE batch_number = 9907')
        P.write_tags([(TM, 'System')])


def main():
    static_checks()
    live_checks()
    browser_checks()
    hunt140_checks()
    check('final lab state: 7 batches, 101 series, 0 events',
          (P.psql('SELECT COUNT(*) FROM batches'),
           P.psql('SELECT COUNT(*) FROM batch_series'),
           P.psql('SELECT COUNT(*) FROM batch_events'))
          == ('7', '101', '0'),
          (P.psql('SELECT COUNT(*) FROM batches'),
           P.psql('SELECT COUNT(*) FROM batch_series'),
           P.psql('SELECT COUNT(*) FROM batch_events')))
    check('final lab state: Idle, defaults, System theme',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag(B + '/FanLevel') == 5
          and P.tag(B + '/HeatLevel') == 5
          and P.tag(TM) == 'System',
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(B + '/FanLevel'), P.tag(B + '/HeatLevel'),
           P.tag(TM)))
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
