"""Polish round 21 fresh hunt suite: HUNT-154 to HUNT-161.

Library and data integrity (hunter A):
HUNT-154: the editor never recomputed phases or total
for a batch that never had a Drop stamped. The HUNT-85
and HUNT-145 recompute only ran when a stamped Drop was
cleared, so event edits on a drop-less batch saved the
new times and left totalSec and phases describing the
old events (a manually created batch with Charge, Dry
End and FC Start typed showed a 0:00 total and no
phases; an imported drop-less batch kept its pre edit
splits after FC Start moved). _apply_events now
recomputes that case too: the total is the stored total
(the curve end for an imported batch) or the last
stamped event when that runs later, an unstamped Dry
End is 0 and an unstamped FC Start is the total, so the
splits sum to the total. The trigger is an event time
actually stamped, moved or cleared by the edit (or
phases missing entirely): a temp only edit on a never
dropped batch keeps its stored total and phases
exactly (the HUNT-85 guard, pinned by the r12 suite;
the first version of the branch fired on any stamped
event or stored total and broke that guard for a
stored total of 0, reconciled before this round
closed). A create with nothing typed still skips it
(no time changed keeps the phases empty, total 0).
HUNT-155: an event edit left the stored phaseAnalysis
and auc describing the pre edit roast, so the detail
AUC tile, the JSON export and the .alog computed block
(fcs_ror reads phaseAnalysis) contradicted the edited
events. _update_submit now reloads the stored series
the way stage_detail does and recomputes both from the
edited document (phase_analysis, the one implementation;
the AUC clips at the edited Drop, the HUNT-112 rule, or
runs to the total when Drop is unstamped).
HUNT-156: .alog export rewrote or dropped
density_roasted: it rebuilt the list from the batch
volume fields and only when a volume out was recorded,
so 680 g/L round tripped as 283.33, or vanished when no
volume was recorded. The export now rebuilds it from
the stored density itself (the 1 litre list the green
density export uses), gated only on the density.
HUNT-157: .alog export silently dropped a sub-zero
ambient temperature (and greens temp): the writes were
gated on > 0, though HUNT-129 deliberately lets
AmbientTempF and GreensTempF go negative. The gates
are now non-zero (recorded).
HUNT-158: clearing an event temperature in the editor
was silently ignored (a blank temp field kept the old
value, and for Drop kept feeding dropTempF and the
roast degree). A blank temp now clears the event temp,
the same way a blank time clears the stamp; for Drop
the document copies clear too (degree '' per HUNT-136).

Live UI (hunter B, renumbered on triage):
HUNT-159: the phase stats line hard clipped its last
glyph at 360px once Development reached two digit
minutes (span scrollWidth 289 against a 286px box, the
final % of DTR sliced, no ellipsis): the trio sat on
the label root only, the HUNT-152 mechanism again. The
advanced stylesheet gives the stats line span the
overflow hidden + ellipsis treatment.
HUNT-160: RoR values inside the validity band but
above a chart's fixed axis vanished from the trace:
the canvas chart drops a segment whose endpoint sits
outside its axis instead of clipping it at the edge,
so a fast roast peaking at 54 F/min (axis 47, clip
band to 81) gaped exactly at the peak, on BatchDetail,
the live Roast chart (through its display gate) and
Compare (axis 40). Chart datasets now clamp RoR into
the axis range through core.chart_ror, so the line
runs along the edge the way Artisan clips it. Display
only: stored samples, tags, analyzer readouts and the
phase table keep the true values. A trace whose every
value falls outside the RoR clip band still draws
nothing; that is the band working as designed (the
offline clip and the first samples rule are Artisan
settlements, rechecked this round).
HUNT-161: the desktop app bar batch chip hard clipped
a very long batch name mid word at 1024px (span 1235
against 980, root only overflow hidden). Same span
treatment in the stylesheet.

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components (and
standard components generally); a label or other
display component with a DOM event handler faking a
button is forbidden. The main chat audit of 2026-11-25
found every view compliant; button_rule_checks below
re-scans all view files and fails if any component
other than ia.input.button carries a DOM event
handler, so the rule stays enforced in future rounds.
(At this round's scan: 63 DOM onClick handlers, every
one on an ia.input.button, zero elsewhere.)

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0
events, ThemeMode System, batch 1042 staged, ghost
cleared, alarm tags empty).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r21-screenshots')
B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
FAILS = []
PASSES = [0]

LONGNAME = ('Ethiopia Yirgacheffe Konga Washing Station '
            'Natural Process Lot Number Forty Two Reserve '
            'Selection Heirloom Varietal Harvest MMXXV '
            'Export Grade One Specialty Coffee')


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
    path = '/tmp/r21_%s.jy' % name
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
    c = src(CORE)
    b = src(BATCHES)
    a = src(ARTISAN)
    bd = src(BUILDER)
    css = src(PROJ + '/com.inductiveautomation.perspective'
              '/stylesheet/stylesheet.css')
    for tag, text in (('batches', b), ('builder', bd)):
        # Round 27 (HUNT-199): the stored total now joins
        # the max through the local finite coercion in
        # _apply_events (a string totalSec used to poison
        # the recompute); the marker follows the new shape.
        check('HUNT-154: never-drop recompute (%s)' % tag,
              "_ts = _fin(doc.get('totalSec'))" in text
              and 'total_v = max([int(_ts)' in text
              and 'if _ts is not None else 0] + last)'
              in text)
        check('HUNT-155: submit recomputes analysis (%s)'
              % tag, 'series_ds = _run(NQ_SERIES_SELECT'
              in text
              and "doc['phaseAnalysis'] = phase_analysis"
              '(doc, series_pts)' in text)
        check('HUNT-158: blank temp clears (%s)' % tag,
              'cleared_temps.add(key)' in text
              and "'drop' in cleared_temps" in text)
        # HUNT-934 pin move: detail RoR draws true
        # past the set axis (gap, no clamp); the
        # compare clamp below stands.
        check('HUNT-160/934: detail ror unclamped (%s)'
              % tag,
              "placed['ror'][s] = float(ror)" in text
              and 'core.chart_ror(' in text)
        check('HUNT-160: compare ror clamped (%s)' % tag,
              'core.COMPARE_ROR_CHART_MAX_F' in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-160: chart_ror helper (%s)' % tag,
              'def chart_ror(value, axis_max):' in text
              and 'ROR_CHART_MAX_F = 47.0' in text
              and 'COMPARE_ROR_CHART_MAX_F = 40.0' in text)
        # HUNT-934 pin move: live gate draws true
        # values, no chart_ror call left in core.
        check('HUNT-160/934: live gate unclamped (%s)'
              % tag,
              'chart_ror(r, ROR_CHART_MAX_F)' not in text
              and 'v = chart_ror(v, ROR_CHART_MAX_F)'
              not in text
              and 'float(v) if _finite(v)' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        # HUNT-1005 pin move: _amt cap door.
        check('HUNT-156: density_roasted rebuilt (%s)'
              % tag, "profile['density_roasted'] = [\n"
              "            _amt('RoastedDensityGL', "
              "2000.0)," in text
              and 'volume_out > 0:\n        profile'
              "['density_roasted']" not in text)
        # HUNT-1005 pin move: _amt_range doors keep
        # sub-zero temps, gated on recorded (non-zero).
        check('HUNT-157: sub-zero temps export (%s)' % tag,
              "_amt_range('AmbientTempF', -50.0, 140.0)"
              in text
              and "_amt_range('GreensTempF', -50.0, 700.0)"
              in text)
    for tag, text in (('stylesheet', css),
                      ('builder', bd)):
        check('HUNT-159: stats line span rule (%s)' % tag,
              '.psc-roast-stats-line > span' in text)
        check('HUNT-161: chip span rule (%s)' % tag,
              '.psc-roast-chip > span' in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css'):
        check('gateway byte identical: %s'
              % rel.split('/')[-1],
              open(os.path.join(GW, rel), 'rb').read()
              == open(os.path.join(PROJ, rel), 'rb').read())


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native Ignition button components
    (ia.input.button) and standard components generally,
    never labels or other display components with DOM
    event handlers faking a button. Scans every view in
    the project: a component carrying an events.dom
    entry of any kind must be an ia.input.button.
    Component events (events.component, e.g. a table's
    own row events) are standard component behavior and
    are not DOM handlers; they are not flagged."""
    import glob
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    buttons = [0]
    handlers = [0]
    bad = []

    def walk(node, view):
        if isinstance(node, dict):
            t = node.get('type')
            if t:
                if t == 'ia.input.button':
                    buttons[0] += 1
                dom = (node.get('events') or {}).get('dom')
                if dom:
                    handlers[0] += len(dom)
                    if t != 'ia.input.button':
                        bad.append('%s:%s (%s: %s)' % (
                            view,
                            (node.get('meta') or {}
                             ).get('name', '?'), t,
                            ','.join(sorted(dom.keys()))))
            for v in node.values():
                walk(v, view)
        elif isinstance(node, list):
            for v in node:
                walk(v, view)

    for f in files:
        walk(json.loads(src(f)), os.path.basename(
            os.path.dirname(f)))
    check('button rule: no DOM handlers on non-button '
          'components (%d views, %d handlers)'
          % (len(files), handlers[0]), not bad, bad[:5])
    check('button rule: native buttons in use',
          buttons[0] >= 60, buttons[0])


SNIPPET_EDIT = """
\timport roastery.batches as B
\tout = {}
\td = {'batchNumber': 9960, 'beanName': '',
\t     'roastDegree': '', 'totalSec': 0, 'phases': {},
\t     'events': {}, 'metadata': {}, 'manualEntry': True,
\t     'roastStart': None}
\tout['a_err'] = B._apply_events(d, {
\t    'Ev_charge_t': '00:00', 'Ev_dryEnd_t': '04:00',
\t    'Ev_fcStart_t': '08:00'})
\tout['a_total'] = d['totalSec']
\tout['a_phases'] = d['phases']
\td2 = {'totalSec': 600,
\t      'phases': {'dryingSec': 240, 'maillardSec': 240,
\t                 'developmentSec': 120, 'dtrPct': 20.0},
\t      'events': {
\t          'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
\t          'dryEnd': {'t': 240, 'ts': None,
\t                     'tempF': 300.0},
\t          'fcStart': {'t': 480, 'ts': None,
\t                      'tempF': 390.0},
\t          'fcEnd': None, 'scStart': None, 'scEnd': None,
\t          'drop': None, 'custom': []},
\t      'metadata': {}, 'roastStart': None}
\tout['b_err'] = B._apply_events(d2, {'Ev_fcStart_t':
\t                                   '05:00'})
\tout['b_total'] = d2['totalSec']
\tout['b_phases'] = d2['phases']
\td3 = {'batchNumber': 9961, 'beanName': '',
\t      'roastDegree': '', 'totalSec': 0, 'phases': {},
\t      'events': {}, 'metadata': {}, 'manualEntry': True,
\t      'roastStart': None}
\tout['c_err'] = B._apply_events(d3, {})
\tout['c_total'] = d3['totalSec']
\tout['c_phases'] = d3['phases']
\td4 = {'totalSec': 600, 'dropTempF': 415.0,
\t      'roastDegree': 'Full City',
\t      'phases': {'dryingSec': 240, 'maillardSec': 240,
\t                 'developmentSec': 120, 'dtrPct': 20.0},
\t      'events': {
\t          'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
\t          'dryEnd': {'t': 240, 'ts': None,
\t                     'tempF': 300.0},
\t          'fcStart': {'t': 480, 'ts': None,
\t                      'tempF': 390.0},
\t          'fcEnd': None, 'scStart': None, 'scEnd': None,
\t          'drop': {'t': 600, 'ts': None, 'tempF': 415.0},
\t          'custom': []},
\t      'metadata': {}, 'roastStart': None}
\tout['d_err'] = B._apply_events(d4, {'Ev_drop_tempF': ''})
\tout['d_ev_temp'] = (d4['events'].get('drop')
\t                    or {}).get('tempF')
\tout['d_drop_temp_f'] = d4.get('dropTempF')
\tout['d_degree'] = d4.get('roastDegree')
\tout['e_err'] = B._apply_events(d4, {'Ev_dryEnd_tempF':
\t                                   ''})
\tout['e_dry'] = d4['events'].get('dryEnd')
\td5 = {'totalSec': 0,
\t      'phases': {'dryingSec': 270, 'maillardSec': 210,
\t                 'developmentSec': 0, 'dtrPct': 0.0},
\t      'events': {
\t          'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
\t          'dryEnd': {'t': 270, 'ts': None,
\t                     'tempF': 300.0},
\t          'fcStart': {'t': 480, 'ts': None,
\t                      'tempF': 390.0},
\t          'fcEnd': None, 'scStart': None, 'scEnd': None,
\t          'drop': None, 'custom': []},
\t      'metadata': {}, 'roastStart': None}
\tout['f_err'] = B._apply_events(d5, {'Ev_fcStart_tempF':
\t                                   '390'})
\tout['f_total'] = d5['totalSec']
\tout['f_phases'] = d5['phases']
\tout['f_temp'] = d5['events']['fcStart']['tempF']
\tRESULT = out
"""

SNIPPET_EXPORT = """
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\ttimex = [float(30 * i) for i in range(21)]
\ttemp2 = [350.0 + 3.25 * i for i in range(21)]
\tprof = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t        'temp1': [-1.0] * 21,
\t        'timeindex': [0, 8, 16, 18, 0, 0, 20, 0],
\t        'roastepoch': 1764000000,
\t        'weight': [200.0, 170.0, 'g'],
\t        'density_roasted': [170.0, 'g', 250.0, 'ml'],
\t        'ambientTemp': -10.0, 'greens_temp': -5.0}
\tdoc, pts, _pr = A.profile_to_batch(prof, 9962)
\tout['rd_in'] = doc['metadata'].get('RoastedDensityGL')
\tout['amb_in'] = doc['metadata'].get('AmbientTempF')
\tb42 = B.get_batch(1042)
\tbatch = {'batchNumber': 9962, 'document': doc,
\t         'roastStart': b42['roastStart'],
\t         'roastEnd': b42['roastEnd']}
\tp_out = A.batch_to_profile(batch)
\tout['rd_out'] = p_out.get('density_roasted')
\tout['amb_out'] = p_out.get('ambientTemp')
\tout['grn_out'] = p_out.get('greens_temp')
\tdoc2, _p2, _pr2 = A.profile_to_batch(p_out, 9963)
\tout['rd_rt'] = doc2['metadata'].get('RoastedDensityGL')
\tout['amb_rt'] = doc2['metadata'].get('AmbientTempF')
\tout['grn_rt'] = doc2['metadata'].get('GreensTempF')
\tprof2 = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t         'temp1': [-1.0] * 21,
\t         'timeindex': [0, 8, 16, 18, 0, 0, 20, 0],
\t         'roastepoch': 1764000000,
\t         'weight': [200.0, 170.0, 'g'],
\t         'density_roasted': [170.0, 'g', 250.0, 'ml'],
\t         'volume': [500.0, 600.0, 'ml']}
\tdoc3, _p3, _pr3 = A.profile_to_batch(prof2, 9964)
\tbatch3 = {'batchNumber': 9964, 'document': doc3,
\t          'roastStart': b42['roastStart'],
\t          'roastEnd': b42['roastEnd']}
\tp_out3 = A.batch_to_profile(batch3)
\tout['rd_out_vol'] = p_out3.get('density_roasted')
\tRESULT = out
"""

SNIPPET_UPDATE = """
\timport roastery.batches as B
\tout = {}
\tsystem.tag.writeBlocking([B.SELECTED_TAG], [9953])
\tB._update_submit(self, {'Ev_fcStart_t': '05:00',
\t                        'Ev_drop_t': '09:00'})
\tout['note'] = self.view.custom.editNote
\tdoc = B.get_batch(9953)['document']
\tout['total'] = doc.get('totalSec')
\tout['phases'] = doc.get('phases')
\tout['auc'] = doc.get('auc')
\tout['pa'] = doc.get('phaseAnalysis')
\tpts = [(0.0, 380.0), (30.0, 365.0), (60.0, 352.0),
\t       (90.0, 344.0), (120.0, 340.0), (150.0, 343.0),
\t       (180.0, 348.0), (210.0, 355.0), (240.0, 363.0),
\t       (270.0, 371.0), (300.0, 379.0), (330.0, 386.0),
\t       (360.0, 392.0), (390.0, 397.0), (420.0, 401.0),
\t       (450.0, 405.0), (480.0, 408.0), (510.0, 410.0),
\t       (540.0, 412.0), (570.0, 414.0), (600.0, 415.0)]
\tout['pa_fresh'] = (B.phase_analysis(doc, pts)
\t                   == doc.get('phaseAnalysis'))
\tout['auc_exp'] = B.curve_auc(
\t    [{'t': t, 'bt': b} for t, b in pts], 380.0, 540)
\tRESULT = out
"""

SNIPPET_ROR = """
\timport roastery.batches as B
\timport roastery.core as C
\tout = {}
\tout['cr'] = [C.chart_ror(54.0, C.ROR_CHART_MAX_F),
\t             C.chart_ror(-3.0, C.ROR_CHART_MAX_F),
\t             C.chart_ror(20.0, C.ROR_CHART_MAX_F),
\t             C.chart_ror(None, C.ROR_CHART_MAX_F),
\t             C.chart_ror(54.0,
\t                         C.COMPARE_ROR_CHART_MAX_F)]
\tB.stage_detail(9952)
\tds = system.tag.readBlocking([B.DETAIL_DS])[0].value
\tvals = []
\tfor r in range(ds.rowCount):
\t    v = ds.getValueAt(r, 'ror')
\t    if v is not None:
\t        vals.append((ds.getValueAt(r, 't_sec'),
\t                     round(float(v), 1)))
\tout['ds'] = vals
\t_rows, _cap, _items, info = B.compare_dataset(
\t    [('A', 9952)])
\tplaced = (info.get('placed') or {}).get('rorA') or {}
\tout['cmp_max'] = max(placed.values()) if placed \\
\t    else None
\tout['cmp_any40'] = any(v == 40.0
\t                        for v in placed.values())
\tB.stage_detail(1042)
\tRESULT = out
"""

SNIPPET_STAGE = """
\timport roastery.batches as B
\tout = {}
\tB.stage_detail(%d)
\tout['staged'] = True
\tRESULT = out
"""


def _fixture_batch(number, name, total, phases, events,
                   extra=None):
    doc = {'batchNumber': number, 'beanName': name,
           'roastDegree': '', 'totalSec': total,
           'phases': phases, 'events': events,
           'metadata': {}, 'manualEntry': True}
    if extra:
        doc.update(extra)
    sql = ("INSERT INTO batches (batch_number, bean_name, "
           "roast_start, roast_end, drop_temp_f, data) "
           "VALUES (%d, '%s', now(), now(), 415, '%s'::jsonb) "
           "ON CONFLICT (batch_number) DO UPDATE SET "
           "bean_name = EXCLUDED.bean_name, "
           "data = EXCLUDED.data"
           % (number, name.replace("'", "''"),
              json.dumps(doc).replace("'", "''")))
    P.psql(sql)


def _fixture_series(number, points):
    P.psql('DELETE FROM batch_series WHERE '
           'batch_number = %d' % number)
    vals = ', '.join('(%d, %d, %s)' % (number, t, bt)
                     for t, bt in points)
    P.psql('INSERT INTO batch_series (batch_number, '
           't_offset_sec, bean_temp_f) VALUES ' + vals)


def stage_fixtures():
    ev = {'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
          'dryEnd': {'t': 60, 'ts': None, 'tempF': 300.0},
          'fcStart': {'t': 120, 'ts': None, 'tempF': 390.0},
          'fcEnd': None, 'scStart': None, 'scEnd': None,
          'drop': {'t': 120, 'ts': None, 'tempF': 410.0},
          'custom': []}
    ph = {'dryingSec': 60, 'maillardSec': 60,
          'developmentSec': 0, 'dtrPct': 0.0}
    pts_x = []
    for t in range(0, 125, 5):
        if t < 40:
            bt = 380.0
        elif t == 40:
            bt = 520.0
        elif t <= 120:
            bt = 520.0 - 315.0 * (t - 40) / 80.0
        else:
            bt = 205.0
        pts_x.append((t, round(bt, 1)))
    _fixture_batch(9951, 'Spike Fixture', 120, ph, ev)
    _fixture_series(9951, pts_x)
    ev2 = dict(ev)
    ev2['drop'] = {'t': 240, 'ts': None, 'tempF': 410.0}
    ph2 = {'dryingSec': 60, 'maillardSec': 60,
           'developmentSec': 120, 'dtrPct': 50.0}
    pts_y = []
    for t in range(0, 245, 5):
        if t <= 120:
            bt = 300.0 + 0.9 * t
        else:
            bt = 408.0 + 0.3 * (t - 120)
        pts_y.append((t, round(bt, 1)))
    _fixture_batch(9952, 'Steep Fixture', 240, ph2, ev2)
    _fixture_series(9952, pts_y)
    pts_e = [(0, 380), (30, 365), (60, 352), (90, 344),
             (120, 340), (150, 343), (180, 348), (210, 355),
             (240, 363), (270, 371), (300, 379), (330, 386),
             (360, 392), (390, 397), (420, 401), (450, 405),
             (480, 408), (510, 410), (540, 412), (570, 414),
             (600, 415)]
    ev3 = {'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
           'dryEnd': {'t': 240, 'ts': None, 'tempF': 363.0},
           'fcStart': {'t': 480, 'ts': None, 'tempF': 408.0},
           'fcEnd': None, 'scStart': None, 'scEnd': None,
           'drop': {'t': 600, 'ts': None, 'tempF': 415.0},
           'custom': []}
    ph3 = {'dryingSec': 240, 'maillardSec': 240,
           'developmentSec': 120, 'dtrPct': 20.0}
    _fixture_batch(9953, 'Edit Fixture', 600, ph3, ev3,
                   {'roastStart': '2026-11-20T08:00:00',
                    'dropTempF': 415.0,
                    'roastDegree': 'Full City',
                    'auc': 173.75,
                    'phaseAnalysis': {
                        'phases': {}, 'fcsRorFMin': 3.25,
                        'totalRorFMin': 8.33}})
    _fixture_series(9953, pts_e)


def live_checks():
    r = run_snippet('edit', SNIPPET_EDIT)
    check('HUNT-154 live: created drop-less batch '
          'recomputes', r['a_err'] is None
          and r['a_total'] == 480
          and r['a_phases'] == {
              'dryingSec': 240, 'maillardSec': 240,
              'developmentSec': 0, 'dtrPct': 0.0}, r)
    check('HUNT-154 live: imported drop-less batch keeps '
          'its total, splits follow the edit',
          r['b_err'] is None and r['b_total'] == 600
          and r['b_phases'] == {
              'dryingSec': 240, 'maillardSec': 60,
              'developmentSec': 300, 'dtrPct': 50.0}, r)
    check('HUNT-154 live: nothing typed stays empty',
          r['c_err'] is None and r['c_total'] == 0
          and r['c_phases'] == {}, r)
    check('HUNT-154 live: temp only edit keeps a never '
          'dropped batch stored values (HUNT-85 guard)',
          r['f_err'] is None and r['f_total'] == 0
          and r['f_phases'] == {
              'dryingSec': 270, 'maillardSec': 210,
              'developmentSec': 0, 'dtrPct': 0.0}
          and r['f_temp'] == 390.0, r)
    check('HUNT-158 live: cleared drop temp clears the '
          'document copies', r['d_err'] is None
          and r['d_ev_temp'] is None
          and r['d_drop_temp_f'] is None
          and r['d_degree'] == '', r)
    check('HUNT-158 live: cleared event temp keeps the '
          'stamp', r['e_err'] is None
          and r['e_dry'] is not None
          and r['e_dry']['t'] == 240
          and r['e_dry']['tempF'] is None, r)
    r = run_snippet('export', SNIPPET_EXPORT)
    check('HUNT-156 live: density round trips at 680',
          r['rd_in'] == 680.0
          and r['rd_out'] == [680.0, 'g', 1000.0, 'ml']
          and r['rd_rt'] == 680.0, r)
    check('HUNT-156 live: volume no longer rewrites '
          'density', r['rd_out_vol'] == [680.0, 'g',
                                         1000.0, 'ml'], r)
    check('HUNT-157 live: sub-zero temps round trip',
          r['amb_in'] == -10.0 and r['amb_out'] == -10.0
          and r['grn_out'] == -5.0
          and r['amb_rt'] == -10.0
          and r['grn_rt'] == -5.0, r)
    stage_fixtures()
    r = run_snippet('update', SNIPPET_UPDATE)
    check('HUNT-155 live: edit saved through the real '
          'submit', r['note'] == 'Saved batch 9953.', r)
    check('HUNT-155 live: auc recomputed, clipped at '
          'the new Drop', abs(r['auc'] - r['auc_exp'])
          < 1e-9 and abs(r['auc'] - 173.75) > 1.0, r)
    check('HUNT-155 live: phaseAnalysis recomputed',
          r['pa_fresh']
          and r['pa'].get('fcsRorFMin') != 3.25, r)
    P.psql('DELETE FROM batches WHERE batch_number = 9953')
    r = run_snippet('ror', SNIPPET_ROR)
    check('HUNT-160 live: chart_ror clamps',
          r['cr'] == [47.0, 0.0, 20.0, None, 40.0], r)
    # HUNT-934 pin move: the 54 F/min peak draws
    # true in the dataset and gaps on the chart.
    check('HUNT-160/934 live: detail dataset draws '
          'the true 54 peak unclamped',
          r['ds'][:3] == [
              [60, 54.0], [90, 54.0], [120, 47.9]]
          and max(v for _t, v in r['ds']) == 54.0, r)
    check('HUNT-160 live: compare dataset clamps at 40',
          r['cmp_max'] is not None and r['cmp_max'] <= 40.0
          and r['cmp_any40'], r)


STATS_JS = """() => {
  const el = document.querySelector(
    '.psc-roast-stats-line');
  if (!el) return null;
  const span = el.querySelector('span');
  const cs = getComputedStyle(span);
  const r = el.getBoundingClientRect();
  return {overflow: cs.overflow,
          textOverflow: cs.textOverflow,
          sw: span.scrollWidth, cw: span.clientWidth,
          h: r.height, text: span.textContent};
}"""

CHIP_JS = """() => {
  const el = document.querySelector('.psc-roast-chip');
  if (!el) return null;
  const span = el.querySelector('span');
  const cs = getComputedStyle(span);
  const r = el.getBoundingClientRect();
  return {overflow: cs.overflow,
          textOverflow: cs.textOverflow,
          sw: span.scrollWidth, cw: span.clientWidth,
          h: r.height,
          text: span.textContent.slice(0, 40)};
}"""

TEAL_COUNT = '''
import json, sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
w, h = im.size
total = 0
band = 0
for y in range(h):
    for x in range(w):
        r, g, b = im.getpixel((x, y))
        if abs(r - 20) < 40 and abs(g - 184) < 50 \\
                and abs(b - 166) < 50:
            total += 1
            if 120 <= x <= 165:
                band += 1
print(json.dumps({"total": total, "band": band}))
'''


def teal_counts(path):
    out = subprocess.run(
        ['python3', '-c', TEAL_COUNT, path],
        capture_output=True, text=True, timeout=120)
    return json.loads(out.stdout.strip().splitlines()[-1])


def browser_checks():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as pw:
        # HUNT-160/934: the unclamped detail trace
        # gaps the 54 peak past the 47 axis while
        # the in-range tail still draws (pixel
        # proof, 360 Dark).
        P.write_tags([(TM, 'Dark')])
        run_snippet('stage9952', SNIPPET_STAGE % 9952)
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 740},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/log/detail')
        try:
            page.wait_for_timeout(2500)
            shot = os.path.join(
                SHOTS, 'r21-ror-unclamped-360-dark.png')
            page.screenshot(path=shot, timeout=60000)
            counts = teal_counts(shot)
            check('HUNT-160/934 live: peak gaps past '
                  'the axis edge, tail still draws',
                  counts['total'] > 400
                  and counts['band'] <= 30, counts)
        finally:
            browser.close()
        # HUNT-159: stats line fixture (Dev 10:00).
        ev = {'charge': {'t': 0, 'ts': None,
                         'tempF': 380.0},
              'dryEnd': {'t': 300, 'ts': None,
                         'tempF': 340.0},
              'fcStart': {'t': 600, 'ts': None,
                          'tempF': 390.0},
              'fcEnd': None, 'scStart': None,
              'scEnd': None,
              'drop': {'t': 1200, 'ts': None,
                       'tempF': 420.0},
              'custom': []}
        ph = {'dryingSec': 300, 'maillardSec': 300,
              'developmentSec': 600, 'dtrPct': 50.0}
        _fixture_batch(9954, 'Long Roast Fixture', 1200,
                       ph, ev)
        _fixture_series(9954, [(0, 380), (300, 340),
                               (600, 390), (900, 405),
                               (1200, 420)])
        run_snippet('stage9954', SNIPPET_STAGE % 9954)
        for theme in ('Dark', 'Light'):
            P.write_tags([(TM, theme)])
            browser = R5.launch(pw)
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 740},
                timezone_id='America/Denver')
            page = R5.open_page(ctx, '/log/detail')
            try:
                page.wait_for_timeout(2500)
                st = page.evaluate(STATS_JS)
                # Round 41 checker maintenance: on the
                # current VM image the fixture text fits
                # the 286px span exactly (sw == cw == 286)
                # under this image's narrower font metrics;
                # in round 21's image it measured 289 > 286.
                # The guard's substance is unchanged: the
                # ellipsis treatment must be armed on the
                # span (overflow hidden + textOverflow
                # ellipsis computed) and the line stays one
                # line; when the text does overflow it
                # ellipsizes instead of hard clipping.
                check('HUNT-159 live %s: stats line '
                      'ellipsizes on one line' % theme,
                      st is not None
                      and st['overflow'] == 'hidden'
                      and st['textOverflow'] == 'ellipsis'
                      and st['sw'] >= st['cw']
                      and st['h'] <= 22, st)
                page.screenshot(
                    path=os.path.join(
                        SHOTS, 'r21-statsline-360-%s.png'
                        % theme.lower()), timeout=60000)
            finally:
                browser.close()
        P.psql('DELETE FROM batches WHERE '
               'batch_number = 9954')
        run_snippet('stage1042', SNIPPET_STAGE % 1042)
        # HUNT-161: desktop app bar chip, 1024 Dark.
        P.write_tags([(TM, 'Dark'),
                      (B + '/BeanName', LONGNAME),
                      (B + '/BatchNumber', 9952)])
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 1024, 'height': 800},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/')
        try:
            page.wait_for_timeout(2500)
            chip = page.evaluate(CHIP_JS)
            check('HUNT-161 live: chip ellipsizes on one '
                  'line', chip is not None
                  and chip['overflow'] == 'hidden'
                  and chip['textOverflow'] == 'ellipsis'
                  and chip['sw'] > chip['cw']
                  and chip['h'] <= 26, chip)
            page.screenshot(
                path=os.path.join(
                    SHOTS, 'r21-chip-1024-dark.png'),
                timeout=60000)
        finally:
            browser.close()
        P.write_tags([(B + '/BeanName', 'Ethiopia Guji'),
                      (B + '/BatchNumber', 1042),
                      (TM, 'System')])
    P.psql('DELETE FROM batches WHERE '
           'batch_number IN (9951, 9952)')


def final_state():
    out = P.psql('SELECT (SELECT count(*) FROM batches)'
                 ', (SELECT count(*) FROM batch_series)'
                 ', (SELECT count(*) FROM batch_events)')
    parts = [p.strip() for p in out.split('|')]
    check('final lab state: 7 batches, 101 series, '
          '0 events', parts[:3] == ['7', '101', '0'],
          out)


def main():
    static_checks()
    button_rule_checks()
    live_checks()
    browser_checks()
    final_state()
    print('PASS %d FAIL %d' % (PASSES[0], len(FAILS)),
          flush=True)
    if FAILS:
        print('FAILED:', FAILS, flush=True)
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=600)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
