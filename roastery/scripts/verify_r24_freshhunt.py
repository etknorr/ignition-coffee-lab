"""Round 24 fresh hunt verification: HUNT-179 to HUNT-183.

HUNT-179 (core.compute_ror_series, _sg_series): the
polyfit branch fit only the samples inside the time
window [t - span, t]; at 30 s sampling with the default
20 s span the window holds one sample, the slope came
back None everywhere, and the delta None fill converted
that to a fabricated flat 0.0 F/min that was stored as
the batch's RoR. The SG branch had the same shape when
the span exceeded the series length. Polyfit now extends
the window back to the previous sample (Artisan's
polyfit fits by sample count, canvas.py compute_ror),
SG shrinks its window to the largest odd window the
grid can hold, and the fill returns all None when no
slope was computable anywhere instead of inventing 0.0.

HUNT-180 (Batches/SelectAll): the query cast free-form
JSONB text (dtrPct, ChargeWeightG, WeightOutG, totalSec)
straight to double precision, so one malformed batch
document made the whole query throw, blanking the log,
the compare pickers and every later .alog import (its
dupe check runs SelectAll). Each cast is now guarded by
a numeric-shape test; junk reads as NULL for that row
only, and 'NaN'/'Infinity' strings are kept out too.

HUNT-181 (core alarm paths): evaluate_alarms guarded
the value conversion but not int(offsetSec), and a
non-dict entry in AlarmDefsJson raised AttributeError
out of every consumer. Because evaluate_alarms sits in
the middle of _live_analytics inside a swallowed try,
one malformed definition silently stopped the stats
line, dock actions, analyzer, deviation, playback,
suggestions and all alarms on every temp change for the
whole roast; alarms_table_dataset broke the same way.
alarm_definitions now filters to dict entries, and the
offset/value conversions in evaluate_alarms,
alarms_table_dataset and alarm_editor_load are guarded
(a bad offset skips the one alarm; the table and editor
show 0 so the entry can be fixed).

HUNT-182 (artisan._to_f): the .alog import applied no
physical band to temperatures, so a glitch sample was
stored as truth (a 10000 F drop read as 'Italian', a
-500 F curve point, both feeding AUC and re-export).
The editor has enforced 0 to 700 F since HUNT-129; the
import now applies the same band after conversion to
the curve and event temps, and an out-of-band reading
is a missing sample. The ambient and greens metadata
fields pass band=False: HUNT-129 deliberately allows
both negative and HUNT-157 round trips a stored -10 F
ambient, a settlement the first version of this fix
broke (the r21 and r22 suites caught it in the closing
battery) and the band parameter now preserves.

HUNT-183 (batches.get_batch, delete_batch): an out of
INTEGER range batch number reached the Int4 query
parameter and escaped as a bare Java throwable (the
HUNT-36 shape). Both CRUD entry points now confine the
junk: get_batch returns None, delete_batch is a no-op.

Dismissed this round (recorded in the closing docs):
Hunter B found no new visual defects (82 formal DOM
measures at 360px in both themes, a full live roast to
Save Batch in both themes, the HUNT-178 press card
recheck clean); the three box-level overlap flags were
scroll occlusion behind the fixed opaque HUD dock,
proven by hit testing and screenshots. The editor's
sparse-metadata fallback to standing tag values is the
documented round 1 design (a hard 0 left the form
permanently invalid on legacy documents), not a defect.

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components; the
button_rule_checks below re-scan every view and fail
if any other component carries a DOM event handler.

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
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
NQ_ALL = (PROJ + '/ignition/named-query/Roastery/Batches'
          '/SelectAll/query.sql')
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]

NUMPAT = "([0-9]+([.][0-9]*)?|[.][0-9]+)"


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


def run_snippet(name, body):
    path = '/tmp/r24_%s.jy' % name
    with open(path, 'w', encoding='utf-8') as f:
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
    nq = src(NQ_ALL)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-179: polyfit window extends to the '
              'previous sample (%s)' % tag,
              'if len(idx) < 2 and i >= 1:' in text
              and 'idx = [i - 1, i]' in text)
        check('HUNT-179: SG window clamps to the grid '
              '(%s)' % tag, 'half = (m - 1) // 2' in text)
        check('HUNT-179: no computable slope stays None '
              '(%s)' % tag,
              # Polish round 48: the return names the
              # input points (points, not the gap filled
              # working series ts) since HUNT-321's fill
              # can lengthen ts past the input.
              'return [(t, None) for t, _v in points]' in text)
        check('HUNT-181: definitions filter to dicts '
              '(%s)' % tag,
              'return [a for a in defs if isinstance(a, dict)]'
              in text)
        check('HUNT-181: guarded offset conversions '
              '(%s)' % tag,
              # Polish round 56 (HUNT-403): the three
              # inline conversions moved into the shared
              # _alarm_offset helper, which coerces
              # through float; every consumer calls it,
              # so the guard lives in one place.
              'def _alarm_offset(a):' in text
              and text.count('_alarm_offset(a)') >= 3,
              text.count('_alarm_offset(a)'))
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-182: import temp band 0 to 700 F '
              '(%s)' % tag,
              'if band and (f < 0.0 or f > 700.0):' in text
              and 'def _to_f(v, mode, band=True):' in text)
        check('HUNT-182: ambient and greens pass '
              'band=False (HUNT-157) (%s)' % tag,
              text.count('band=False') >= 2,
              text.count('band=False'))
    for tag, text in (('batches', b), ('builder', bd)):
        # Round 49 (HUNT-328): the guard moved into the
        # shared _batch_number_or_none helper (one Int4
        # literal, on the local n), which both CRUD
        # entries call; the coverage HUNT-183 requires
        # is unchanged, and the live checks below prove
        # it. The pattern follows the helper's shape.
        check('HUNT-183: Int4 range guard on both CRUD '
              'entries (%s)' % tag,
              'n < -2147483648' in text
              and text.count(
                  '_batch_number_or_none(batch_number)') >= 2,
              text.count(
                  '_batch_number_or_none(batch_number)'))
    check('HUNT-180: SelectAll casts guarded in the repo '
          'query', nq.count(NUMPAT) == 5, nq.count(NUMPAT))
    check('HUNT-180: SelectAll casts guarded in the '
          'builder', bd.count(NUMPAT) >= 5, bd.count(NUMPAT))
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'ignition/named-query/Roastery/Batches'
                '/SelectAll/query.sql'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-2],
              src(os.path.join(PROJ, rel))
              == src(os.path.join(GW, rel)))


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


SNIPPET_ROR = """
\timport roastery.core as core
\tout = {}
\tbase = core.ror_params()
\tpts = [(float(30 * i), 200.0 + 10.0 * i) for i in range(21)]
\tp = dict(base)
\tp['polyfit'] = True
\tp['optimal'] = False
\tp['span'] = 20
\ts = core.compute_ror_series(pts, p, offline=True)
\tout['polyfit20_tail'] = [r for _t, r in s[10:]]
\tpd = dict(base)
\tpd['polyfit'] = False
\tpd['span'] = 20
\tsd = core.compute_ror_series(pts, pd, offline=True)
\tout['delta20_tail'] = [r for _t, r in sd[10:]]
\tpts3 = [(float(5 * i), 200.0 + (20.0 / 60.0) * (5 * i))
\t        for i in range(13)]
\tp3 = dict(base)
\tp3['polyfit'] = True
\tp3['optimal'] = True
\tp3['span'] = 120
\ts3 = core.compute_ror_series(pts3, p3, offline=True)
\tout['sg120_tail'] = [r for _t, r in s3[10:]]
\tpts4 = [(100.0, 300.0)] * 5
\ts4 = core.compute_ror_series(pts4, dict(base), offline=True)
\tout['same_ts'] = [r for _t, r in s4]
\tpo = dict(base)
\tpo['polyfit'] = True
\tpo['optimal'] = False
\tpo['span'] = 20
\tso = core.compute_ror_series(pts, po, offline=False)
\tout['polyfit_online_head'] = [r for _t, r in so[1:4]]
\tRESULT = out
"""

SNIPPET_ALARM = """
\timport roastery.core as core
\tout = {}
\tCB = '[default]Roastery/CurrentBatch/'
\ttags = [CB + m for m in ('AlarmDefsJson', 'State',
\t        'StartTime', 'BeanTempF', 'RateOfRiseF',
\t        '_AlarmFiredJson', 'TurningPointElapsedSec',
\t        'AlarmMessageSeq', 'AlarmText', 'AlarmActive')]
\tsaved = [qv.value for qv in system.tag.readBlocking(tags)]
\tED = '[default]Roastery/AlarmEditor/'
\tedtags = [ED + f for f in core.ALARM_EDITOR_FIELDS]
\tedsaved = [qv.value for qv in system.tag.readBlocking(edtags)]
\tvalid = {'name': 'ok', 'enabled': True, 'guard': 'None',
\t         'offsetSec': 0, 'source': 'BT', 'cond': '<=',
\t         'value': 9999, 'message': 'hitmsg',
\t         'action': 'Banner'}
\tbad = dict(valid)
\tbad['name'] = 'bad'
\tbad['offsetSec'] = 'abc'
\tbad['message'] = 'badmsg'
\ttry:
\t    system.tag.writeBlocking(
\t        [CB + 'State', CB + 'StartTime', CB + 'BeanTempF'],
\t        ['Roasting',
\t         system.date.addSeconds(system.date.now(), -60),
\t         400.0])
\t    def set_defs(defs):
\t        system.tag.writeBlocking(
\t            [CB + 'AlarmDefsJson'],
\t            [system.util.jsonEncode(defs)])
\t    def alarm_text():
\t        return system.tag.readBlocking(
\t            [CB + 'AlarmText'])[0].value
\t    set_defs([valid])
\t    core.evaluate_alarms()
\t    out['control_text'] = alarm_text()
\t    set_defs([bad, valid])
\t    try:
\t        core.evaluate_alarms()
\t        out['bad_offset_raised'] = False
\t    except:
\t        out['bad_offset_raised'] = True
\t    out['bad_offset_text'] = alarm_text()
\t    set_defs(['hello', valid])
\t    out['defs_len'] = len(core.alarm_definitions())
\t    try:
\t        core.evaluate_alarms()
\t        out['nondict_raised'] = False
\t    except:
\t        out['nondict_raised'] = True
\t    out['nondict_text'] = alarm_text()
\t    set_defs([bad, valid])
\t    try:
\t        ds = core.alarms_table_dataset()
\t        out['table_raised'] = False
\t        out['table_rows'] = ds.rowCount
\t        out['table_offset0'] = ds.getValueAt(0, 'offsetSec')
\t    except:
\t        out['table_raised'] = True
\t    class _C(object):
\t        pass
\t    class _V(object):
\t        pass
\t    class _S(object):
\t        pass
\t    s = _S()
\t    v = _V()
\t    c = _C()
\t    v.custom = c
\t    s.view = v
\t    try:
\t        core.alarm_editor_load(s, 0)
\t        out['editor_raised'] = False
\t        out['editor_offset'] = system.tag.readBlocking(
\t            [ED + 'OffsetSec'])[0].value
\t    except:
\t        out['editor_raised'] = True
\tfinally:
\t    system.tag.writeBlocking(tags, saved)
\t    system.tag.writeBlocking(edtags, edsaved)
\tRESULT = out
"""

SNIPPET_IMPORT = """
\timport roastery.artisan as A
\timport roastery.batches as B
\tout = {}
\ttimex = [float(30 * i) for i in range(21)]
\ttemp2 = [350.0 + 3.25 * i for i in range(21)]
\ttemp2[20] = 10000.0
\ttemp2[5] = -500.0
\tprof = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t        'temp1': [-1.0] * 21,
\t        'timeindex': [0, 8, 16, 18, 0, 0, 20, 0],
\t        'roastepoch': 1764000000,
\t        'ambientTemp': -10.0, 'greens_temp': -5.0}
\tdoc, points, _pr = A.profile_to_batch(prof, 9941)
\tout['amb_meta'] = doc['metadata'].get('AmbientTempF')
\tout['grn_meta'] = doc['metadata'].get('GreensTempF')
\tout['drop_temp'] = doc.get('dropTempF')
\tout['degree'] = doc.get('roastDegree')
\tout['n_points'] = len(points)
\tout['min_bt'] = min([p['bt'] for p in points])
\tout['bt_150'] = [p['bt'] for p in points if p['t'] == 150]
\tout['bt_600'] = [p['bt'] for p in points if p['t'] == 600]
\tout['ambient'] = A._to_f(72.0, 'F')
\tout['band_hi'] = A._to_f(700.0, 'F')
\tout['band_over'] = A._to_f(700.1, 'F')
\tout['band_c'] = A._to_f(200.0, 'C')
\ttry:
\t    out['gb'] = B.get_batch(99999999999)
\t    out['gb_raised'] = False
\texcept:
\t    out['gb_raised'] = True
\ttry:
\t    out['del'] = B.delete_batch(99999999999)
\t    out['del_raised'] = False
\texcept:
\t    out['del_raised'] = True
\tout['gb_str'] = B.get_batch('abc')
\tRESULT = out
"""

SNIPPET_SELECTALL = """
\timport roastery.batches as B
\tout = {}
\ttry:
\t    ds = system.db.runNamedQuery(
\t        'Roastery/Batches/SelectAll', {})
\t    out['raised'] = False
\t    out['rows'] = ds.rowCount
\t    for r in range(ds.rowCount):
\t        if ds.getValueAt(r, 'batch_number') == 9941:
\t            out['charge_g'] = ds.getValueAt(r, 'charge_g')
\t            out['weight_out'] = ds.getValueAt(r, 'weight_out_g')
\t            out['dtr'] = ds.getValueAt(r, 'dtr_pct')
\t            out['total'] = ds.getValueAt(r, 'total_sec')
\texcept:
\t    out['raised'] = True
\ttry:
\t    opts = B.compare_options()
\t    out['compare_raised'] = False
\t    out['compare_n'] = len(opts)
\texcept:
\t    out['compare_raised'] = True
\tRESULT = out
"""


def _near(vals, target, tol):
    return all(v is not None and abs(v - target) <= tol
               for v in vals)


def live_checks():
    r = run_snippet('ror', SNIPPET_ROR)
    check('HUNT-179: polyfit at 30 s sampling reads the '
          'true 20 F/min, not a fabricated 0.0',
          _near(r['polyfit20_tail'][:9], 20.0, 1.5),
          r['polyfit20_tail'])
    check('HUNT-179: delta path unchanged on the same '
          'curve', _near(r['delta20_tail'][:9], 20.0, 1.5),
          r['delta20_tail'])
    check('HUNT-179: SG with span past the series end '
          'fits what exists (no fabricated 0.0)',
          all(v is not None and 14.0 <= v <= 22.0
              for v in r['sg120_tail']), r['sg120_tail'])
    check('HUNT-179: identical timestamps give no RoR '
          'anywhere', all(v is None for v in r['same_ts']),
          r['same_ts'])
    check('HUNT-179: online polyfit head values are real',
          all(v is not None and v > 0.0
              for v in r['polyfit_online_head']),
          r['polyfit_online_head'])

    r = run_snippet('alarm', SNIPPET_ALARM)
    check('HUNT-181: control alarm fires', r['control_text']
          == 'hitmsg', r)
    check('HUNT-181: bad offsetSec does not raise out of '
          'evaluate_alarms', r['bad_offset_raised'] is False)
    check('HUNT-181: the valid alarm still fires behind '
          'the bad one', r['bad_offset_text'] == 'hitmsg')
    check('HUNT-181: non-dict entries are filtered from '
          'the definitions', r['defs_len'] == 1, r['defs_len'])
    check('HUNT-181: non-dict entry does not raise',
          r['nondict_raised'] is False)
    check('HUNT-181: alarms table renders the malformed '
          'definition', r['table_raised'] is False
          and r['table_rows'] == 2
          and r['table_offset0'] == 0, r)
    check('HUNT-181: editor loads the malformed '
          'definition with offset 0',
          r['editor_raised'] is False
          and r['editor_offset'] == 0, r)

    r = run_snippet('import', SNIPPET_IMPORT)
    check('HUNT-182: a 10000 F drop sample is missing, '
          'not a stored drop temp', r['drop_temp'] is None,
          r['drop_temp'])
    check('HUNT-182: no Italian degree from a glitch '
          'sample', r['degree'] == '', r['degree'])
    check('HUNT-182: glitch samples leave the curve '
          '(19 of 21 points)', r['n_points'] == 19
          and r['bt_150'] == [] and r['bt_600'] == [],
          r['n_points'])
    check('HUNT-182: curve minimum is the real minimum',
          r['min_bt'] == 350.0, r['min_bt'])
    check('HUNT-182: band edges (700 F passes, 700.1 '
          'missing, 200 C converts)',
          r['band_hi'] == 700.0 and r['band_over'] is None
          and r['band_c'] == 392.0
          and r['ambient'] == 72.0, r)
    check('HUNT-182: sub-zero ambient and greens temps '
          'still import (HUNT-157 stays settled)',
          r['amb_meta'] == -10.0 and r['grn_meta'] == -5.0,
          r)
    check('HUNT-183: get_batch out of range is a plain '
          'miss', r['gb'] is None
          and r['gb_raised'] is False, r)
    check('HUNT-183: delete_batch out of range is a '
          'no-op', r['del'] == 0
          and r['del_raised'] is False, r)
    check('HUNT-183: get_batch non-numeric is a plain '
          'miss', r['gb_str'] is None, r)

    P.psql("INSERT INTO batches (batch_number, "
           "roast_start, roast_end, bean_name, drop_temp_f, "
           "data) SELECT 9941, roast_start, roast_end, "
           "'Junk Fixture', drop_temp_f, data FROM batches "
           "WHERE batch_number = 1042")
    try:
        r = run_snippet('sel_base', SNIPPET_SELECTALL)
        check('HUNT-180: baseline SelectAll returns every '
              'row', r['raised'] is False and r['rows'] == 8
              and r['charge_g'] == 200.0, r)
        cases = [
            ('ChargeWeightG abc', 'metadata,ChargeWeightG',
             'abc', 'charge_g'),
            ('ChargeWeightG empty', 'metadata,ChargeWeightG',
             '', 'charge_g'),
            ('ChargeWeightG NaN', 'metadata,ChargeWeightG',
             'NaN', 'charge_g'),
            ('totalSec abc', 'totalSec', 'abc', 'total'),
            ('dtrPct xyz', 'phases,dtrPct', 'xyz', 'dtr'),
            ('WeightOutG junk', 'metadata,WeightOutG',
             'junk', 'weight_out'),
        ]
        for name, pathkey, val, col in cases:
            path = ','.join("'%s'" % p
                            for p in pathkey.split(','))
            P.psql("UPDATE batches SET data = jsonb_set("
                   "data, ARRAY[%s], '\"%s\"') WHERE "
                   "batch_number = 9941" % (path, val))
            r = run_snippet('sel_junk', SNIPPET_SELECTALL)
            check('HUNT-180: %s reads NULL for that row '
                  'only, log and compare survive' % name,
                  r['raised'] is False and r['rows'] == 8
                  and r[col] is None
                  and r['compare_raised'] is False, r)
        P.psql("UPDATE batches SET data = jsonb_set(data, "
               "ARRAY['metadata','ChargeWeightG'], "
               "'\"200.5\"') WHERE batch_number = 9941")
        r = run_snippet('sel_num', SNIPPET_SELECTALL)
        check('HUNT-180: a numeric string still reads as '
              'its number', r['charge_g'] == 200.5, r)
    finally:
        P.psql('DELETE FROM batches WHERE '
               'batch_number = 9941')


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
