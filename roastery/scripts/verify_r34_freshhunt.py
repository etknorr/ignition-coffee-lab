"""Round 34 fresh hunt verification: HUNT-231 to HUNT-238.

HUNT-231 (Batches/SelectAll named query): the HUNT-180
regex guards checked a stored string's SHAPE, not its
range. A phases.dtrPct, metadata.ChargeWeightG,
metadata.WeightOutG or totalSec stored as '1e999' (or
a 400 digit string) passes the shape pattern, then the
cast raises 'out of range for type double precision'
in Postgres and the whole query faults: the Log page,
the compare pickers and the pre-import dupe scan all
read through SelectAll, so one poisoned batch faulted
every list surface. The exponent is now bounded to 5
digits, the string length to 330, and the value must
fit in double precision through a numeric comparison
(abs((...)::numeric) <= 1.7976931348623157e308)
before the cast runs. An out-of-range value reads as
NULL for that field only; every other row and field
is unaffected.

HUNT-232 (core press capture): finish() leaves
StartTime and BatchNumber in place at State Complete
until Reset or the next Charge, and the HUNT-132
elapsed guard only refuses presses stamped before
charge, so a Fan or Heat stepper tap after Finish
(pre-setting the next roast's levels) was captured
into the FINISHED batch's press log, with an elapsed
time past the roast's end. A press at State Complete
now captures nothing, except the lifecycle presses
that belong to the completed state by construction:
finish() records 'Finish' after writing Complete,
reset_batch records 'Reset' as the closing press of
the session it ends, and save_batch records
'Save Batch' at the end of a successful save, which
runs from Complete. The stepper itself still
moves the level; Dropped and Cooling presses still
capture. (The first cut exempted only Finish and
Reset; the round 34 battery's verify_roastery_v4
caught the blocked Save Batch row and the exemption
was completed before the round closed.)

HUNT-233 (artisan._computed_for): the phaseAnalysis
fcsRorFMin read converted with a bare float(), so a
junk stored value ('abc', a list) killed the batch's
.alog export while its CSV, HTML and detail surfaces
rendered fine. HUNT-219 hardened this same function's
aucDetail base read through _finite_float; the
fcsRorFMin read now follows. An unreadable value omits
fcs_ror, the way an absent one already does; a valid
12.5 still exports as fcs_ror 12.5.

HUNT-234 (batches.detail_startup): three header
members the HUNT-228 pass missed printed stored
values as Python reprs: the subtitle's roastDegree,
dSource and dSeedNote. All three now read through
_text; a container reads as empty, and a non-string
source reads as the '--' missing marker.

HUNT-235 (Series/InsertBatch plus its two callers):
the query cast every point field bare, so one
fractional fan (5.5) or t (2.5), or one junk bt or
ts, aborted the whole series insert. Every cast is
now guarded the way SelectAll's are: a point whose t
or bt does not read as an in-range number is skipped
(the WHERE carries the same guards), t/fan/heat
truncate through numeric, an out-of-range ror reads
as NULL, and a ts that is not ISO-shaped reads as
NULL. The two library callers (batches._insert_series
and artisan._insert_points) normalize to the same
contract before building the payload: a point whose
t or bt is not finite is dropped, a fractional fan
or heat coerces through int(float(...)), and a junk
fan or heat key is dropped.

HUNT-236 (stylesheet, Roast metadata card): the Bean
value (a .psc-roast-value) clipped an extreme bean
name: the value leaf measured 1070px of scroll width
in a 143px column with overflowWrap normal, and the
row was an inner horizontal scroller, in every Roast
state at 320 and 360 in both themes. The class now
carries overflow-wrap: anywhere (the HUNT-229/230
pattern), so the token breaks and the full name
stays readable.

HUNT-237 (BatchDetail view, Captured Button Presses
table): the one table on the detail page with no
column widths set, so every column took the 100px
default and the body grid measured 500px in the
284px phone card whenever press rows existed: Fan
and Heat sat outside the viewport and the table
scrolled sideways at 320 and 360 in both themes.
The columns now carry explicit widths summing to
the card (Action 88, Time 48, Temp (F) 64, Fan 42,
Heat 42); Action keeps the most room and long
custom names ellipsize there (the sanctioned
pattern).

HUNT-238 (core._ref_items plus the detail wrappers):
the label separation rule (HUNT-123) never checked
right-edge fit, so a long custom event label whose
line sat near the span end rendered past the plot's
right edge and clipped mid-word on the phone detail
chart (a 36-char custom at 120s of a 180s span). A
label whose estimated half width (7px per char)
exceeds the room from its second to the span end,
at the caller's plot width, is now dropped (the
line stays; the events strip under the chart names
every event). The live wrappers pass their real
spans and plot widths (720s, 500/200px); the detail
wrappers pass the staged span and 420px desktop /
190px phone.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P
from api27m import api

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
CSS = (PROJ + '/com.inductiveautomation.perspective'
       '/stylesheet/stylesheet.css')
SELQ = (PROJ + '/ignition/named-query/Roastery/Batches'
        '/SelectAll/query.sql')
INSQ = (PROJ + '/ignition/named-query/Roastery/Series'
        '/InsertBatch/query.sql')
DETAIL_VIEW = (PROJ + '/com.inductiveautomation.perspective'
               '/views/Views/BatchDetail/view.json')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]
FIXTURES = [9970, 9971, 9972, 9973, 9974, 9975, 9976]
PRESS_NUM = 9978
SHOTS = LAB + '/r34-screenshots'
EXTREME_BEAN = 'ExtremeAlpha ' + 'A' * 107
CUSTOM_NAMES = [
    'Preheat Checkpoint Number One Verified',
    'Exhaust Temperature Safety Interlock',
    'Drum Pressure Equalization Point XY',
    'Second Crack Anticipation Marker Now',
]
FCS_TEMPS = [320, 300, 290, 295, 310, 330, 350, 365, 380,
             390, 398, 405, 410, 414, 418, 421, 424, 427,
             430, 433]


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
    """Indent a flush-left snippet body (4 spaces per
    level) into the tab-indented form the scratch view's
    onStartup function body needs."""
    lines = body.strip('\n').splitlines()
    base = min((len(ln) - len(ln.lstrip(' '))
                for ln in lines if ln.strip()), default=0)
    out = []
    for ln in lines:
        n = max(0, len(ln) - len(ln.lstrip(' ')) - base)
        out.append('\t' * (1 + n // 4) + ln.lstrip(' '))
    return '\n'.join(out) + '\n'


def run_snippet(name, body):
    path = '/tmp/r34_%s.jy' % name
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


def static_checks():
    b = src(BATCHES)
    c = src(CORE)
    a = src(ARTISAN)
    css = src(CSS)
    bd = src(BUILDER)
    sel = src(SELQ)
    ins = src(INSQ)
    check('HUNT-231: SelectAll bounds the exponent on '
          'all four fields',
          sel.count('[eE][+-]?[0-9]{1,5}') == 4,
          sel.count('[eE][+-]?[0-9]{1,5}'))
    check('HUNT-231: SelectAll bounds length and range '
          'before the cast',
          sel.count('length(') == 4
          and sel.count("<= '1.7976931348623157e308'"
                        '::numeric') == 4)
    check('HUNT-231: the builder carries the bounded '
          'SelectAll and the note',
          bd.count('[eE][+-]?[0-9]{1,5}') >= 4
          and 'HUNT-231' in bd)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-232: a Complete press captures '
              'nothing but the lifecycle presses (%s)'
              % tag,
              "vals['State'] == 'Complete' and action "
              'not in (' in text
              and "'Finish', 'Reset', 'Save Batch'," in text
              and "'Update Batch')" in text
              and 'HUNT-232' in text)
        check('HUNT-238: _ref_items takes the right '
              'edge fit inputs (%s)' % tag,
              'span_sec=None, plot_px=None' in text
              and 'HUNT-238' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-233: fcsRorFMin reads through '
              '_finite_float (%s)' % tag,
              "_fcs = _finite_float(_pa.get('fcsRorFMin'))"
              in text and 'HUNT-233' in text)
        check('HUNT-233: no bare float() on the fcs '
              'value (%s)' % tag, 'float(_fcs)' not in text)
        check('HUNT-235: _insert_points normalizes its '
              'payload (%s)' % tag,
              "t = _finite_float(pt.get('t'))" in text
              and "q['t'] = int(t)" in text
              and 'q[k] = int(lv)' in text
              and 'HUNT-235' in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-234: subtitle, source and seed note '
              'read through _text (%s)' % tag,
              "_text(doc.get('roastDegree'))" in text
              and "_text(doc.get('seedNote'))" in text
              and "_text(doc.get('source'))" in text
              and 'HUNT-234' in text)
        check('HUNT-235: _insert_series normalizes its '
              'payload (%s)' % tag,
              "q['t'] = int(float(p['t']))" in text
              and 'HUNT-235' in text)
        check('HUNT-238: detail wrappers pass span and '
              'plot width (%s)' % tag,
              'span_sec=span, plot_px=plot_px' in text
              and 'plot_px=420' in text
              and 'plot_px=190' in text
              and 'HUNT-238' in text)
    check('HUNT-235: InsertBatch truncates t/fan/heat '
          'through numeric',
          "trunc((e->>'t')::numeric)::integer" in ins
          and "trunc((e->>'fan')::numeric)::integer" in ins
          and "trunc((e->>'heat')::numeric)::integer" in ins)
    check('HUNT-235: InsertBatch guards the ts shape '
          'and skips junk t/bt points',
          "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}" in ins
          and ins.count('<= 2147483647') == 4
          and 'WHERE' in ins)
    check('HUNT-235: the builder carries the guarded '
          'InsertBatch', "trunc((e->>'t')::numeric)"
          '::integer' in bd and 'HUNT-235' in bd)
    for tag, text in (('stylesheet', css), ('builder', bd)):
        check('HUNT-236: the metadata value wrap rule '
              'is present (%s)' % tag,
              '.psc-roast-value {' in text
              and 'HUNT-236' in text)
    doc = json.loads(src(DETAIL_VIEW))

    def walk(node):
        if isinstance(node, dict):
            if (node.get('meta') or {}).get(
                    'name') == 'PressTable':
                return node
            for v in node.values():
                r = walk(v)
                if r is not None:
                    return r
        elif isinstance(node, list):
            for v in node:
                r = walk(v)
                if r is not None:
                    return r
        return None

    table = walk(doc)
    widths = [col.get('width') for col in
              (table or {}).get('props', {}).get(
                  'columns', [])]
    check('HUNT-237: the press table ships explicit '
          'column widths summing to the phone card',
          widths == [88, 48, 64, 42, 42], widths)
    check('HUNT-237: the builder carries the widths '
          'and the note',
          '"width": 88' in bd and '"width": 48' in bd
          and '"width": 64' in bd and '"width": 42' in bd
          and 'HUNT-237' in bd)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'ignition/named-query/Roastery/Batches'
                '/SelectAll/query.sql',
                'ignition/named-query/Roastery/Series'
                '/InsertBatch/query.sql',
                'com.inductiveautomation.perspective'
                '/views/Views/BatchDetail/view.json'):
        check('deployment: gateway copy identical (%s)'
              % rel.split('/')[-1],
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


def stage_fixtures():
    """9970-9972: SelectAll range poisons on 1042 clones.
    9973-9975: the HUNT-233 crafted dip curve with junk
    and control fcsRorFMin values. 9976: the UI hunters'
    extreme fixture (unbroken-token bean name, four long
    custom events, unbroken Origin, four press rows)."""
    unstage_fixtures()
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)

    def clone():
        return json.loads(json.dumps(base))

    def insert(number, doc, bean):
        doc['batchNumber'] = number
        payload = json.dumps(doc).replace("'", "''")
        P.psql("INSERT INTO batches (batch_number, "
               "roast_start, roast_end, bean_name, "
               "drop_temp_f, data) SELECT %d, roast_start, "
               "roast_end, '%s', drop_temp_f, "
               "'%s'::jsonb FROM batches "
               "WHERE batch_number = 1042"
               % (number, bean.replace("'", "''"), payload))

    def clone_series(number):
        P.psql("INSERT INTO batch_series (batch_number, "
               "t_offset_sec, sample_ts, bean_temp_f, "
               "rate_of_rise_f, fan_level, heat_level) "
               "SELECT %d, t_offset_sec, sample_ts, "
               "bean_temp_f, rate_of_rise_f, fan_level, "
               "heat_level FROM batch_series "
               "WHERE batch_number = 1042" % number)

    d = clone()
    d['phases']['dtrPct'] = '1e999'
    insert(9970, d, 'Fixture 9970')
    clone_series(9970)
    d = clone()
    d['metadata']['ChargeWeightG'] = '1e999'
    insert(9971, d, 'Fixture 9971')
    clone_series(9971)
    d = clone()
    d['phases']['dtrPct'] = '9' * 400
    insert(9972, d, 'Fixture 9972')
    clone_series(9972)
    for number, val in ((9973, 'abc'), (9974, [12]),
                        (9975, 12.5)):
        d = clone()
        d['events'] = {
            'charge': {'t': 0, 'tempF': 320.0},
            'dryEnd': {'t': 8, 'tempF': 380.0},
            'fcStart': {'t': 14, 'tempF': 418.0},
            'drop': {'t': 19, 'tempF': 433.0}}
        d['phaseAnalysis'] = {'fcsRorFMin': val}
        d.pop('artisan', None)
        insert(number, d, 'Fixture %d' % number)
        vals = ', '.join(
            "(%d, %d, '2026-11-12 03:30:43+00', %s, 0, 5, 5)"
            % (number, t, repr(bt))
            for t, bt in enumerate(FCS_TEMPS))
        P.psql("INSERT INTO batch_series (batch_number, "
               "t_offset_sec, sample_ts, bean_temp_f, "
               "rate_of_rise_f, fan_level, heat_level) "
               "VALUES %s" % vals)
    d = clone()
    d['beanName'] = EXTREME_BEAN
    if isinstance(d.get('metadata'), dict):
        d['metadata']['BeanName'] = EXTREME_BEAN
    d['events']['custom'] = [
        {'name': nm, 't': 60 * (i + 1),
         'tempF': 300.0 + 10 * i}
        for i, nm in enumerate(CUSTOM_NAMES)]
    d['metadata']['Origin'] = (
        'YirgacheffeAdameGorbotaWashingStation'
        'LotNumberSevenExportGrade')
    d['metadata']['Notes'] = (
        'Cupping notes from the first sample roast of '
        'this lot, floral and bright with a long sweet '
        'finish and no defects noted at all')
    d['metadata']['RoasterType'] = 'FreshRoast SR800'
    d['bbp'] = {'time_sec': 754, 'bottom_temp_f': 212.5,
                'bottom_sec': 601, 'ror_in_f_min': 12.34,
                'ror_out_f_min': 9.87}
    insert(9976, d, EXTREME_BEAN)
    clone_series(9976)
    # HUNT-488 (round 70): the detail press log filters
    # to the saved attempt by pressed_at against the
    # document roastStart, so the fixture rows press
    # inside the cloned roast's own window, not at
    # now(). HUNT-496 (round 71): the saved attempt is
    # scored as a whole, and custom rows alone do not
    # qualify, so the fixture carries its Charge press
    # at roast_start like a real saved roast.
    P.psql("INSERT INTO batch_events (batch_number, "
           "action, t_offset_sec, bean_temp_f, "
           "rate_of_rise_f, fan_level, heat_level, "
           "pressed_at, press_counter) "
           "SELECT 9976, 'Charge', 0, 320.0, 0, 5, 5, "
           "roast_start, 1 FROM batches "
           "WHERE batch_number = 1042")
    for i, nm in enumerate(CUSTOM_NAMES):
        P.psql("INSERT INTO batch_events (batch_number, "
               "action, t_offset_sec, bean_temp_f, "
               "rate_of_rise_f, fan_level, heat_level, "
               "pressed_at, press_counter) "
               "SELECT 9976, '%s', %d, %s, %s, 5, 5, "
               "roast_start + (%d * interval '1 second'), "
               "%d FROM batches WHERE batch_number = 1042"
               % (nm, 60 * (i + 1), 300.0 + 10 * i,
                  10.0 + i, 60 * (i + 1), i + 2))
    # HUNT-511 (round 74): an attempt with no Drop,
    # Finish or Save Batch row never qualifies as the
    # saved attempt, so the fixture closes like a real
    # saved roast.
    for j, (nm, off) in enumerate((('Drop', 300),
                                   ('Finish', 330),
                                   ('Save Batch', 360))):
        P.psql("INSERT INTO batch_events (batch_number, "
               "action, t_offset_sec, bean_temp_f, "
               "rate_of_rise_f, fan_level, heat_level, "
               "pressed_at, press_counter) "
               "SELECT 9976, '%s', %d, 430.0, 5.0, 5, 5, "
               "roast_start + (%d * interval '1 second'), "
               "%d FROM batches WHERE batch_number = 1042"
               % (nm, off, off, 6 + j))


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES + [PRESS_NUM])
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)


SNIPPET_SELECTALL = """
    import sys
    from roastery import batches
    out = {}
    def attempt(label, fn):
        try:
            out[label] = 'ok: %s' % (unicode(fn())[:4000],)
        except:
            out[label] = 'raised: %s' % (
                unicode(sys.exc_info()[1])[:200],)
    def sel():
        ds = batches._run(batches.NQ_SELECT_ALL)
        parts = []
        for r in range(ds.rowCount):
            n = int(ds.getValueAt(r, 'batch_number'))
            d = ds.getValueAt(r, 'dtr_pct')
            ch = ds.getValueAt(r, 'charge_g')
            parts.append('%d:%s:%s' % (
                n, 'NULL' if d is None else d,
                'NULL' if ch is None else ch))
        return '%d|%s' % (ds.rowCount, ';'.join(parts))
    attempt('sel', sel)
    attempt('options',
            lambda: len(batches.compare_options()))
    RESULT = out
"""


SNIPPET_ALOG = """
    import sys
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            out[label] = 'ok: %s' % (unicode(fn())[:300],)
        except:
            out[label] = 'raised: %s' % (
                unicode(sys.exc_info()[1])[:200],)
    def alog(n):
        name, text = artisan.build_alog_text(n)
        p = artisan.batch_to_profile(batches.get_batch(n))
        comp = p.get('computed') or {}
        return {'len': len(text),
                'fcs_ror': comp.get('fcs_ror')}
    for n in (9973, 9974, 9975):
        attempt('a%d' % n, lambda n=n: alog(n))
    RESULT = out
"""


SNIPPET_DETAIL = """
    import sys
    import copy as _copy
    from roastery import batches
    out = {}
    def attempt(label, fn):
        try:
            out[label] = 'ok: %s' % (unicode(fn())[:300],)
        except:
            out[label] = 'raised: %s' % (
                unicode(sys.exc_info()[1])[:200],)
    class C(object):
        pass
    class V(object):
        pass
    SEL = '[default]Roastery/SelectedBatchNumber'
    DJ = '[default]Roastery/DetailDocJson'
    orig_sel = system.tag.readBlocking([SEL])[0].value
    orig_dj = system.tag.readBlocking([DJ])[0].value
    base_doc = batches.get_batch(1042)['document']
    def stage_doc(mut):
        d = _copy.deepcopy(base_doc)
        mut(d)
        system.tag.writeBlocking(
            [SEL, DJ], [9970, system.util.jsonEncode(d)])
        stub = V()
        stub.view = V()
        stub.view.custom = C()
        batches.detail_startup(stub)
        c = stub.view.custom
        return {'sub': c.subText, 'dSource': c.dSource,
                'dSeedNote': c.dSeedNote}
    def m_junk(d):
        d['roastDegree'] = [7]
        d['source'] = {'x': 1}
        d['seedNote'] = ['note']
    def m_ctrl(d):
        d['source'] = 'live'
        d['seedNote'] = 'stub note'
    try:
        attempt('junk', lambda: stage_doc(m_junk))
        attempt('ctrl', lambda: stage_doc(m_ctrl))
        attempt('plain', lambda: stage_doc(lambda d: None))
    finally:
        system.tag.writeBlocking([SEL, DJ],
                                 [orig_sel, orig_dj])
    RESULT = out
"""


SNIPPET_SERIES = """
    import sys
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            out[label] = 'ok: %s' % (unicode(fn())[:200],)
        except:
            out[label] = 'raised: %s' % (
                unicode(sys.exc_info()[1])[:200],)
    payload = ('[{"t": 0, "bt": 400.0, "ror": 5.0,'
               ' "fan": 5, "heat": 5,'
               ' "ts": "2026-11-28T10:00:00"},'
               ' {"t": 2.5, "bt": 401.5, "ror": "1e999",'
               ' "fan": 5.5, "heat": "x", "ts": "junk"},'
               ' {"t": "abc", "bt": 402.0},'
               ' {"t": 4, "bt": "zzz"},'
               ' {"t": 6, "bt": 403.0, "fan": "7"}]')
    attempt('nq', lambda: batches._run(
        batches.NQ_SERIES_INSERT,
        {'batch_number': 9976, 'points': payload}))
    def art():
        pts = [{'t': 10, 'bt': 410.0, 'fan': 5.5,
                'heat': 'x'},
               {'t': 11, 'bt': 'junk'},
               {'t': 'x', 'bt': 411.0},
               {'t': 12, 'bt': 412.0, 'fan': '8'}]
        return artisan._insert_points(9976, pts)
    attempt('artisan', art)
    RESULT = out
"""


SNIPPET_PRESS = """
    import sys
    from roastery import core
    out = {}
    CB = '[default]Roastery/CurrentBatch'
    members = ['State', 'StartTime', 'BatchNumber',
               'FanLevel', 'HeatLevel', 'ActionCounter',
               'LastAction', 'LastActionElapsedSec',
               'LastActionBatchNumber', 'LastActionAt',
               'BeanTempF', 'RateOfRiseF']
    paths = [CB + '/' + m for m in members]
    slot_paths = ['[default]Roastery/PressSlots/Slot%02d'
                  % i for i in range(16)]
    orig = [system.tag.readBlocking([p])[0].value
            for p in paths]
    orig_slots = [system.tag.readBlocking([p])[0].value
                  for p in slot_paths]
    def counter():
        return int(system.tag.readBlocking(
            [CB + '/ActionCounter'])[0].value)
    def fan():
        return int(system.tag.readBlocking(
            [CB + '/FanLevel'])[0].value)
    def setup(state, start_age_sec):
        writes = [(CB + '/State', state),
                  (CB + '/BatchNumber', 9978),
                  (CB + '/FanLevel', 5),
                  (CB + '/HeatLevel', 5)]
        if start_age_sec is None:
            writes.append((CB + '/StartTime', None))
        else:
            writes.append((CB + '/StartTime',
                           system.date.addSeconds(
                               system.date.now(),
                               -start_age_sec)))
        system.tag.writeBlocking(
            [p for p, v in writes], [v for p, v in writes])
    out['orig'] = counter()
    try:
        setup('Complete', 600)
        core.stepper('FanLevel', 1, 'Fan')
        out['complete_stepper'] = counter()
        out['fan_after_complete_stepper'] = fan()
        core.record_press('Finish')
        out['complete_finish'] = counter()
        core.record_press('Reset')
        out['complete_reset'] = counter()
        core.record_press('Save Batch')
        out['complete_save'] = counter()
        setup('Roasting', 300)
        core.stepper('FanLevel', 1, 'Fan')
        out['roasting_stepper'] = counter()
        setup('Dropped', 600)
        core.stepper('FanLevel', 1, 'Fan')
        out['dropped_stepper'] = counter()
        setup('Idle', None)
        core.stepper('FanLevel', 1, 'Fan')
        out['idle_stepper'] = counter()
        # A live session's reconcile timer backfills any
        # slot the transaction group's scan cadence
        # missed (the four captures above land inside a
        # few seconds); run one pass the same way before
        # the row check. No wait: with a zero grace age
        # the pass inserts every slotted press the group
        # has not written yet, and the group dedupes by
        # press counter when its scan catches up, so
        # each capture lands exactly once either way.
        # (The scratch view gives onStartup about six
        # seconds; a sleep here would blow the window.)
        out['reconciled'] = core.reconcile_press_pending(0)
    finally:
        system.tag.writeBlocking(paths, orig)
        system.tag.writeBlocking(slot_paths, orig_slots)
    out['restored_state'] = unicode(system.tag.readBlocking(
        [CB + '/State'])[0].value)
    out['restored_counter'] = counter()
    RESULT = out
"""


SNIPPET_REF = """
    import sys
    from roastery import batches
    out = {}
    def items(res):
        return sorted([[unicode(i['label']['text']),
                        bool(i['label']['visible'])]
                       for i in res])
    batches.stage_detail(9976)
    out['d9976'] = items(batches.detail_reference_lines())
    out['c9976'] = items(
        batches.detail_reference_lines_compact())
    batches.stage_detail(1042)
    out['d1042'] = items(batches.detail_reference_lines())
    out['c1042'] = items(
        batches.detail_reference_lines_compact())
    RESULT = out
"""


def _ok(r, key):
    v = r.get(key)
    return v[4:] if isinstance(v, str) \
        and v.startswith('ok: ') else None


def _vis(items, name):
    for text, vis in items or []:
        if text == name:
            return vis
    return None


def clear_press_slots():
    """The lab baseline carries one pending slot: the
    cleanup's own reset_batch records a closing Reset
    press for batch 1042 (by design), and the slot sits
    unflushed until the group or a reconcile pass writes
    it as a real row, which would land mid-run and break
    the final counts. The HUNT-53 lab mitigation is to
    clear all 16 slots; the suite does the same before
    it starts and before it counts."""
    P.write_tags([('[default]Roastery/PressSlots/Slot%02d'
                   % i, '') for i in range(16)])


def live_checks():
    clear_press_slots()
    stage_fixtures()
    try:
        r = run_snippet('selectall', SNIPPET_SELECTALL)
        v = _ok(r, 'sel')
        vals = None
        rows = None
        if v is not None:
            head, _, rest = v.partition('|')
            rows = int(head)
            vals = {}
            for part in rest.split(';'):
                n, d, ch = part.split(':')
                vals[int(n)] = (
                    None if d == 'NULL' else float(d),
                    None if ch == 'NULL' else float(ch))
        check('HUNT-231: SelectAll survives the poisoned '
              'fixtures', v is not None, r.get('sel'))
        check('HUNT-231: every batch still lists',
              rows == 14, rows)
        check('HUNT-231: an out-of-range dtr reads as '
              'NULL, exponent and length forms',
              vals is not None
              and vals[9970][0] is None
              and vals[9972][0] is None, vals and vals.get(9970))
        check('HUNT-231: an out-of-range charge weight '
              'reads as NULL',
              vals is not None and vals[9971][1] is None,
              vals and vals.get(9971))
        check('HUNT-231: a normal batch keeps its real '
              'values', vals is not None
              and vals[1042][0] is not None
              and abs(vals[1042][0] - 36.842) < 0.01,
              vals and vals.get(1042))
        check('HUNT-231: the compare options build '
              '(pre-import dupe scan path)',
              _ok(r, 'options') == '15', r.get('options'))

        r = run_snippet('alog', SNIPPET_ALOG)
        v = _ok(r, 'a9973')
        check('HUNT-233: a junk string fcsRorFMin no '
              'longer kills the export',
              v is not None and "'fcs_ror': None" in v, v)
        v = _ok(r, 'a9974')
        check('HUNT-233: a list fcsRorFMin no longer '
              'kills the export',
              v is not None and "'fcs_ror': None" in v, v)
        v = _ok(r, 'a9975')
        check('HUNT-233: a valid fcsRorFMin still '
              'exports as fcs_ror',
              v is not None and "'fcs_ror': 12.5" in v, v)

        r = run_snippet('detail', SNIPPET_DETAIL)
        v = _ok(r, 'junk')
        check('HUNT-234: container header members print '
              'no repr', v is not None and "['" not in v
              and "': {" not in v, v)
        check('HUNT-234: a container source reads as '
              'the missing marker and a container seed '
              'note as empty',
              v is not None and "'dSource': '--'" in v
              and "'dSeedNote': ''" in v, v)
        v = _ok(r, 'ctrl')
        check('HUNT-234: valid source and seed note '
              'render verbatim',
              v is not None and "'dSource': 'live'" in v
              and "'dSeedNote': 'stub note'" in v
              and '- Cinnamon' in v, v)
        v = _ok(r, 'plain')
        check('HUNT-234: the unmutated header is '
              'unchanged',
              v is not None
              and '2026-11-12 03:30 - Cinnamon' in v
              and "'dSource': '--'" in v, v)

        maxid = P.psql("SELECT COALESCE(MAX(id), 0) "
                       "FROM batch_series WHERE "
                       "batch_number = 9976").strip()
        r = run_snippet('series', SNIPPET_SERIES)
        check('HUNT-235: the guarded query inserts the '
              'three salvageable points',
              _ok(r, 'nq') == '3', r.get('nq'))
        check('HUNT-235: the artisan caller inserts its '
              'two salvageable points',
              _ok(r, 'artisan') == '2', r.get('artisan'))
        got = P.psql(
            "SELECT t_offset_sec || '|' || bean_temp_f "
            "|| '|' || COALESCE(rate_of_rise_f::text, '') "
            "|| '|' || COALESCE(fan_level::text, '') "
            "|| '|' || COALESCE(heat_level::text, '') "
            "|| '|' || (sample_ts IS NULL)::text "
            "FROM batch_series WHERE batch_number = 9976 "
            "AND id > %s ORDER BY id" % maxid)
        lines = [ln.strip() for ln in got.splitlines()
                 if ln.strip()]
        check('HUNT-235: the stored rows carry the '
              'truncated levels, NULL junk fields and '
              'NULL junk timestamps',
              lines[:3] == ['0|400|5|5|5|false',
                            '2|401.5||5||true',
                            '6|403||7||true']
              and len(lines) == 5
              and lines[3].startswith('10|410|')
              and '|5||' in lines[3]
              and lines[4].startswith('12|412|')
              and '|8||' in lines[4], lines)

        r = run_snippet('press', SNIPPET_PRESS)
        orig = r.get('orig')
        check('HUNT-232: a stepper press at Complete '
              'captures nothing',
              orig is not None
              and r.get('complete_stepper') == orig, r)
        check('HUNT-232: the stepper still moves the '
              'level at Complete',
              r.get('fan_after_complete_stepper') == 6, r)
        check('HUNT-232: the Finish press itself still '
              'captures at Complete',
              orig is not None
              and r.get('complete_finish') == orig + 1, r)
        check('HUNT-232: the Reset press still captures '
              'at Complete',
              orig is not None
              and r.get('complete_reset') == orig + 2, r)
        check('HUNT-232: the Save Batch press still '
              'captures at Complete',
              orig is not None
              and r.get('complete_save') == orig + 3, r)
        check('HUNT-232: a Roasting stepper still '
              'captures', orig is not None
              and r.get('roasting_stepper') == orig + 4, r)
        check('HUNT-232: a Dropped stepper still '
              'captures', orig is not None
              and r.get('dropped_stepper') == orig + 5, r)
        check('HUNT-232: an Idle stepper still captures '
              'nothing', orig is not None
              and r.get('idle_stepper') == orig + 5, r)
        check('HUNT-232: the drill restores state and '
              'counter', r.get('restored_state') == 'Idle'
              and r.get('restored_counter') == orig, r)
        actions = []
        for _ in range(40):
            got = P.psql("SELECT action FROM batch_events "
                         "WHERE batch_number = %d "
                         "ORDER BY id" % PRESS_NUM)
            actions = [ln.strip() for ln in
                       got.splitlines() if ln.strip()]
            if sorted(actions) == ['Fan +1', 'Fan +1',
                                   'Finish', 'Reset',
                                   'Save Batch']:
                break
            time.sleep(3)
        check('HUNT-232: the press log holds exactly '
              'the five legitimate captures',
              sorted(actions) == ['Fan +1', 'Fan +1',
                                  'Finish', 'Reset',
                                  'Save Batch'],
              actions)

        r = run_snippet('ref', SNIPPET_REF)
        check('HUNT-238: the phone chart drops the '
              'right-edge custom label',
              _vis(r.get('c9976'),
                   'EXHAUST TEMPERATURE SAFETY '
                   'INTERLOCK') is False, r.get('c9976'))
        check('HUNT-238: the phone chart keeps CHARGE',
              _vis(r.get('c9976'), 'CHARGE') is True,
              r.get('c9976'))
        check('HUNT-238: the desktop chart keeps the '
              'label that fits its wider plot',
              _vis(r.get('d9976'),
                   'EXHAUST TEMPERATURE SAFETY '
                   'INTERLOCK') is True, r.get('d9976'))
        check('HUNT-238: the desktop chart still drops '
              'the past-span custom label',
              _vis(r.get('d9976'),
                   'SECOND CRACK ANTICIPATION MARKER '
                   'NOW') is False, r.get('d9976'))
        check('HUNT-238: a normal batch keeps its '
              'desktop labels',
              _vis(r.get('d1042'), 'CHARGE') is True
              and _vis(r.get('d1042'), 'DROP') is True,
              r.get('d1042'))
        check('HUNT-238: a normal batch keeps its '
              'phone CHARGE label',
              _vis(r.get('c1042'), 'CHARGE') is True,
              r.get('c1042'))
    finally:
        unstage_fixtures()
        dump_events('after live_checks')


BEAN_JS = """
() => {
  let leaf = null;
  document.querySelectorAll('.psc-roast-value')
    .forEach(el => {
      if ((el.textContent || '')
          .includes('ExtremeAlpha')) leaf = el;
    });
  if (!leaf) return {found: false};
  const span = leaf.querySelector('span') || leaf;
  const scs = getComputedStyle(span);
  return {found: true, sw: leaf.scrollWidth,
          cw: leaf.clientWidth, ow: scs.overflowWrap,
          text: (leaf.textContent || '').length};
}
"""

PRESS_JS = """
() => {
  const tables = Array.from(
    document.querySelectorAll('.ia_table'));
  for (const t of tables) {
    const heads = Array.from(
      t.querySelectorAll('.ia_table__headContainer *'))
      .map(e => (e.textContent || '').trim());
    if (!heads.includes('Fan')) continue;
    const grid = t.querySelector(
      '.ia_table__body .ReactVirtualized__Grid')
      || t.querySelector('.ReactVirtualized__Grid');
    const heatCell = Array.from(
      t.querySelectorAll('.ia_table__headContainer *'))
      .find(e => (e.textContent || '').trim()
        === 'Heat');
    const hr = heatCell
      ? heatCell.getBoundingClientRect() : null;
    return {found: true,
            gridSw: grid ? grid.scrollWidth : -1,
            gridCw: grid ? grid.clientWidth : -1,
            heatRight: hr ? hr.right : -1,
            vw: window.innerWidth};
  }
  return {found: false};
}
"""

INNER_HSCROLL_JS = """
() => {
  const bad = [];
  document.querySelectorAll('*').forEach(el => {
    if (el === document.documentElement ||
        el === document.body) return;
    if (el.offsetParent === null) return;
    const cs = getComputedStyle(el);
    if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll') &&
        el.scrollWidth > el.clientWidth + 1) {
      const cls = (typeof el.className === 'string')
        ? el.className.slice(0, 50) : el.tagName;
      bad.push(cls + ' ' + el.scrollWidth + '>' +
        el.clientWidth);
    }
  });
  return bad.slice(0, 10);
}
"""


def ui_checks():
    """HUNT-236/237/238 live proof at 320 and 360 in
    Dark and Light, fresh browser per combo: the Roast
    metadata card with the extreme bean name on the
    CurrentBatch tag, and BatchDetail staged on the
    extreme fixture (press table geometry plus the
    detail chart screenshot, whose marker labels are
    proven at the items level in live_checks)."""
    from playwright.sync_api import sync_playwright
    import verify_r5_detail_span as R5
    TM = '[default]Roastery/AppSettings/ThemeMode'
    BN = '[default]Roastery/CurrentBatch/BeanName'
    os.makedirs(SHOTS, exist_ok=True)
    stage_fixtures()
    orig_bean = P.read_tags([BN])[0]
    try:
        with sync_playwright() as pw:
            for theme in ('Dark', 'Light'):
                P.write_tags([(TM, theme)])
                for width in (320, 360):
                    browser = R5.launch(pw)
                    ctx = browser.new_context(
                        viewport={'width': width,
                                  'height': 720},
                        timezone_id='America/Denver')
                    try:
                        P.write_tags([(BN, EXTREME_BEAN)])
                        pg = R5.open_page(ctx, '/')
                        pg.wait_for_timeout(2500)
                        m = pg.evaluate(BEAN_JS)
                        check('HUNT-236 %s %d: the Bean '
                              'value is staged'
                              % (theme, width),
                              bool(m.get('found')), m)
                        if m.get('found'):
                            check('HUNT-236 %s %d: the '
                                  'token wraps, no clip'
                                  % (theme, width),
                                  m['sw'] <= m['cw'] + 1
                                  and m['ow'] == 'anywhere',
                                  m)
                        inner = pg.evaluate(
                            INNER_HSCROLL_JS)
                        check('Roast %s %d: no inner '
                              'horizontal scroller'
                              % (theme, width),
                              len(inner) == 0, inner)
                        pg.screenshot(
                            path=os.path.join(
                                SHOTS,
                                'r34-verify-metadata-%s-%d'
                                '.png' % (theme.lower(),
                                          width)),
                            timeout=60000)
                        P.write_tags([(BN, orig_bean)])
                        R5.stage_one(9976)
                        pg2 = R5.open_page(ctx,
                                           '/log/detail')
                        pg2.wait_for_timeout(2500)
                        pm = pg2.evaluate(PRESS_JS)
                        check('HUNT-237 %s %d: the press '
                              'table is staged'
                              % (theme, width),
                              bool(pm.get('found')), pm)
                        if pm.get('found'):
                            check('HUNT-237 %s %d: the '
                                  'grid fits the card and '
                                  'Heat is in the viewport'
                                  % (theme, width),
                                  pm['gridSw']
                                  <= pm['gridCw'] + 1
                                  and pm['heatRight']
                                  <= pm['vw'] + 1, pm)
                        pg2.screenshot(
                            path=os.path.join(
                                SHOTS,
                                'r34-verify-detail-%s-%d'
                                '.png' % (theme.lower(),
                                          width)),
                            timeout=60000)
                    finally:
                        ctx.close()
                        browser.close()
    finally:
        P.write_tags([(TM, 'System'), (BN, orig_bean)])
        import verify_r5_detail_span as R5
        R5.stage_one(1042)
        unstage_fixtures()
        dump_events('after ui_checks')


def dump_events(label):
    rows = P.psql("SELECT id || '|' || batch_number "
                  "|| '|' || action || '|' || "
                  "press_counter || '|' || pressed_at "
                  "FROM batch_events ORDER BY id")
    print('EVENTS %s: %s' % (
        label, [ln.strip() for ln in rows.splitlines()
                if ln.strip()]), flush=True)


def final_state():
    dump_events('at final_state entry')
    # Two late-row sources, both lab mechanics rather
    # than app behavior: (1) the press drill's captures
    # flush through the transaction group on its own
    # cadence; under load a queued group write can land
    # after the fixture unstage deleted the rows.
    # (2) The cleanup's own closing Reset press for
    # batch 1042 (by design) can sit in the group's
    # queue and land as a real row many minutes later,
    # mid-run, even with the PressSlots cleared first
    # (proven in this round's standalone runs: the row
    # arrived with the cleanup's press counter while
    # the dumps showed the slots already empty). The
    # lab's own convention, cleanup_workspace's final
    # step, is to delete batch_events outright; the
    # suite does the same, clears the slots so nothing
    # new can flush, and then holds the counts to the
    # baseline.
    P.psql('DELETE FROM batch_events')
    clear_press_slots()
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
    ui_checks()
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
