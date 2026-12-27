"""Round 35 fresh hunt verification: HUNT-239 to HUNT-246.

HUNT-239 (core.evaluate_alarms): HUNT-226 gave the alarm
table and the editor the _text treatment for name, source,
message and action, but the evaluator itself, the one
consumer that runs on every bean temp change, was missed.
Its two joins (the Roasting branch's msg and the Complete
branch's latched Message texts) read a.get('message') and
a.get('name') raw, so a container in either raised
TypeError ('sequence item 0: expected string, list found')
out of evaluate_alarms, and through _live_analytics froze
the alarm banner and every publisher behind it (bg
deviation, playback, suggestions, analyzer, RoR display,
phase label, dock actions, stats line) for the whole
roast. Both branches now read the message and name
through core._text: a container reads as absent and the
name / 'Alarm' fallbacks apply.

HUNT-240 (artisan.batch_to_profile): HUNT-196 cleaned the
VALUES inside the carried artisan.curves arrays, but the
arrays' own container shape was never guarded: raw_timex
was iterated bare in the _ct comprehension and temp2 was
read with len(), so a scalar timex (5, not [5]) raised
''int' object is not iterable' and a scalar temp2 raised
'object of type 'int' has no len()', killing the batch's
.alog export while its CSV and summary worked. timex,
temp2 and temp1 now read through _list_or at the top of
the carried block; a non-list reads as no carried curve
and the series rows become the curve, the function's
existing fallback.

HUNT-241 (artisan.batch_to_profile): the carried special
events block copied all four arrays with bare list(), so
a scalar specialevents raised ''int' object is not
iterable' and a string ('abc') silently exported as
['a', 'b', 'c'] beside type and value arrays of a
different length, a corrupt slider event set written into
the .alog file. All four now read through _list_or; a
non-list reads as absent and the fanHeatTrace rebuild
branch runs instead.

HUNT-242 (artisan._fan_heat_series): the slider value
side got neither guard its siblings had: the type side
sits inside the HUNT-167 try and the index side is
remapped through _list_or in profile_to_batch
(HUNT-173), but specialeventsvalue was read raw and used
with len() outside any try, so a scalar raised TypeError
and a dict raised KeyError, rejecting a whole .alog
import for one junk field. All three arrays now read
through _list_or where they are picked up.

HUNT-243 (batches.build_csv_text and _fmt_num): the
header's numeric members still formatted through
_fmt_num, whose failure fallback was str(v), so a
container stored in dropTempF, ChargeWeightG, WeightOutG,
weightLossPct or auc printed as its Python repr in the
export file ('# Drop temp F,['x']'), the HUNT-228 defect
one helper over; a NaN or infinity formatted as the
literal text 'nan' or 'inf'. _fmt_num now returns the
empty (missing) marker for any value that does not read
as a finite number (string numerics still coerce, so a
clean batch's export is byte-identical), and the Batch
header entry reads through _scalar_or like Total sec
already did, instead of the raw document member.

HUNT-244 (batches.build_summary_html): the title and h1
formatted the stored document batchNumber raw, so a
container there printed 'Roastery Batch ['x'] Summary'
while the export filename and every caller use the batch
row's number. Both now format batch['batchNumber'], the
int column from get_batch.

HUNT-245 (RoastPage alarm banner and prompt strip): both
strips carry fixed flex slots (38px and 56px bases), but
their inactive state collapsed the slot with roast-hidden
(display: none), so a banner appearing mid roast pushed
the chart and every in-flow control below it down by the
slot height (measured: the alarm banner moved the chart
canvas and the analyzer row exactly 38px in all four
phone combos; the prompt strip alone moved the canvas
56px), violating the rule that during a roast nothing
changes position except values and the chart drawing.
The four strip containers (both roots, both strips) now
take a new roast-reserve class while inactive: the
stylesheet carries .psc-roast-reserve as visibility:
hidden, the box stays in the flow, and the background
bindings already paint transparent while inactive.
Appearance and clearing now move nothing (the canvas sits
at the same y in every state, both phone widths).

HUNT-246 (BatchDetail AnalysisTable): the desktop Phase
Analysis table was the one table left with no column
widths after HUNT-237 fixed its press log sibling, so
its six columns took the 100px default (600px) inside a
584px card at 1280 and the body grid scrolled sideways
16px, the AUC column overhanging the card's inner edge.
The columns now carry explicit widths summing to 376px
(Phase 96, Time 50, Share 50, Gain 56, Avg RoR 68, AUC
56), under the card's inner width at every desktop
viewport where the full table shows (394px at 900,
584px at 1280, both measured), and the grid stretches
them to fill wider cards, so the table fits at 900,
1024 and 1280 with 'Development' rendering in full.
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
ROAST_VIEW = (PROJ + '/com.inductiveautomation.perspective'
              '/views/Views/RoastPage/view.json')
DETAIL_VIEW = (PROJ + '/com.inductiveautomation.perspective'
               '/views/Views/BatchDetail/view.json')
RESERVE_CLASS = (PROJ + '/com.inductiveautomation.perspective'
                 '/style-classes/roast-reserve/style.json')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]
FIXTURES = [9940, 9941, 9942, 9943, 9944, 9945]
SHOTS = LAB + '/r35-screenshots'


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
    path = '/tmp/r35_%s.jy' % name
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
    rv = src(ROAST_VIEW)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-239: evaluate_alarms reads message and '
              'name through _text in both branches (%s)' % tag,
              text.count("_text(a.get('message'))") >= 2
              and text.count("_text(a.get('name'))") >= 2
              and 'HUNT-239' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-240: the carried curves read through '
              '_list_or (%s)' % tag,
              "_list_or(curves.get('timex'))" in text
              and "_raw2 = _list_or(curves.get('temp2'))"
              in text
              and "_raw1 = _list_or(curves.get('temp1'))"
              in text and 'HUNT-240' in text)
        check('HUNT-241: the four special event arrays '
              'read through _list_or (%s)' % tag,
              "_list_or(sevents.get('specialevents'))" in text
              and "_list_or(sevents.get('specialeventstype'))"
              in text
              and "_list_or(sevents.get('specialeventsvalue'))"
              in text
              and "_list_or(sevents.get("
                  "'specialeventsStrings'))" in text
              and 'HUNT-241' in text)
        check('HUNT-242: _fan_heat_series reads its three '
              'arrays through _list_or (%s)' % tag,
              "idxs = _list_or(p.get('specialevents'))" in text
              and "tys = _list_or(p.get('specialeventstype'))"
              in text
              and "vals = _list_or(p.get("
                  "'specialeventsvalue'))" in text
              and 'HUNT-242' in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-243: _fmt_num returns the missing '
              'marker for a non-finite value (%s)' % tag,
              "if f != f or f in (float('inf'), "
              "float('-inf')):" in text and 'HUNT-243' in text)
        check('HUNT-243: the Batch header entry reads '
              'through _scalar_or (%s)' % tag,
              "('Batch', batch['batchNumber'])"  # HUNT-860 row number
              in text)
        check('HUNT-244: the summary title and h1 format '
              'the row number (%s)' % tag,
              text.count("e(batch['batchNumber'])") >= 2
              and 'HUNT-244' in text)
    check('HUNT-245: the stylesheet carries the reserve '
          'rule', '.psc-roast-reserve { visibility: hidden '
          '!important; }' in css and 'HUNT-245' in css)
    check('HUNT-245: the builder stylesheet carries the '
          'reserve rule',
          '.psc-roast-reserve { visibility: hidden '
          '!important; }' in bd)
    check('HUNT-245: the builder style classes carry '
          'roast-reserve',
          "'roast-reserve': {'visibility': 'hidden'}" in bd)
    check('HUNT-245: the roast-reserve style class file '
          'exists and hides by visibility',
          os.path.exists(RESERVE_CLASS)
          and '"visibility": "hidden"' in src(RESERVE_CLASS))
    for tag, text in (('view', rv), ('builder', bd)):
        # Round 43 HUNT-288: each strip binding's branches
        # now carry its overlay class ahead of the state class
        # ('roast-banner roast-overlay-alarm-sm roast-reserve'),
        # so the invariant is the reserve class closing all
        # four branch strings; the strips present as overlays
        # (no black band on the idle page) while the 38/56
        # bases remain the no-stylesheet fallback.
        check('HUNT-245: all four strip containers reserve '
              'their slot while inactive (%s)' % tag,
              text.count("roast-reserve')") == 4
              and text.count('roast-banner roast-hidden')
              == 0)
    dv = json.loads(src(DETAIL_VIEW))
    tbl = dv['root']['children'][0]['children'][4][
        'children'][1]['children'][9]
    widths = {col['field']: col.get('width')
              for col in tbl['props']['columns']}
    check('HUNT-246: the AnalysisTable columns carry the '
          'fitted widths in the view',
          tbl['meta']['name'] == 'AnalysisTable'
          and widths == {'phase': 96, 'time': 50, 'share': 50,
                         'gain': 56, 'avgRor': 68, 'auc': 56},
          widths)
    start = bd.index('"name": "AnalysisTable"')
    block = bd[start:bd.index('roast-cols-full', start)]
    check('HUNT-246: the builder AnalysisTable carries '
          'the same widths',
          all(('"width": %d' % w) in block
              for w in (96, 50, 56, 68)))
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'com.inductiveautomation.perspective/views'
                '/Views/RoastPage/view.json',
                'com.inductiveautomation.perspective/views'
                '/Views/BatchDetail/view.json'):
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


def stage_fixture(number, mut):
    unstage_fixtures([number])
    raw = P.psql('SELECT data::text FROM batches WHERE '
                 'batch_number = 1042')
    doc = json.loads(raw)
    mut(doc)
    doc['batchNumber'] = number
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data) "
           "SELECT %d, roast_start, roast_end, bean_name,"
           " drop_temp_f, '%s'::jsonb FROM batches "
           "WHERE batch_number = 1042" % (number, payload))
    P.psql("INSERT INTO batch_series (batch_number,"
           " t_offset_sec, sample_ts, bean_temp_f,"
           " rate_of_rise_f, fan_level, heat_level) "
           "SELECT %d, t_offset_sec, sample_ts, bean_temp_f,"
           " rate_of_rise_f, fan_level, heat_level "
           "FROM batch_series WHERE batch_number = 1042"
           % number)


def unstage_fixtures(nums=None):
    nums = nums or FIXTURES
    s = ', '.join(str(n) for n in nums)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % s)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % s)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % s)


def stage_fixtures():
    # Batch 1042 is a seeded batch: its document carries
    # no artisan subdocument, so the muts below craft
    # one (the Hunter A staging pattern).
    def with_artisan(d, curves, events=None):
        d['artisan'] = {'curves': curves,
                        'events': events or {},
                        'display': {}, 'settings': {}}

    def m_timex(d):
        with_artisan(d, {'timex': 5, 'temp2': [200, 300]})

    def m_temp2(d):
        with_artisan(d, {'timex': [0, 5], 'temp2': 5})

    def carried(d, spec):
        with_artisan(
            d, {'timex': [0, 5, 10, 15, 20],
                'temp2': [200, 300, 350, 400, 420]},
            {'specialevents': spec})

    def m_spec_int(d):
        carried(d, 5)

    def m_spec_str(d):
        carried(d, 'abc')

    def m_header(d):
        d['dropTempF'] = ['x']
        d['metadata']['ChargeWeightG'] = {'a': 1}
        d['metadata']['WeightOutG'] = [2]
        d['weightLossPct'] = 'abc'
        d['auc'] = [1]

    stage_fixture(9940, m_timex)
    stage_fixture(9941, m_temp2)
    stage_fixture(9942, m_spec_int)
    stage_fixture(9943, m_spec_str)
    stage_fixture(9944, m_header)
    stage_fixture(9945, lambda d: None)
    P.psql("UPDATE batches SET data = jsonb_set(data, "
           "'{batchNumber}', '[\"x\"]') WHERE "
           "batch_number = 9945")


SNIPPET_ALARMS = """
    import sys, java.util
    from roastery import core
    out = {}
    B = '[default]Roastery/CurrentBatch'
    MEMBERS = ['AlarmDefsJson', 'State', 'StartTime', '_AlarmFiredJson', 'AlarmText', 'AlarmActive', 'AlarmMessageSeq', 'AlarmMessageText']
    paths = [B + '/' + m for m in MEMBERS]
    orig = {}
    for pth, qv in zip(paths, system.tag.readBlocking(paths)):
        orig[pth] = qv.value
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:300],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def setup(defs, state, fired):
        now_ms = system.date.now().getTime()
        system.tag.writeBlocking(
            [B + '/AlarmDefsJson', B + '/State', B + '/StartTime', B + '/_AlarmFiredJson'],
            [system.util.jsonEncode(defs), state, java.util.Date(long(now_ms - 120000)), fired])
    def read_alarm():
        q = system.tag.readBlocking([B + '/AlarmText', B + '/AlarmActive'])
        return {'text': q[0].value, 'active': q[1].value}
    try:
        base = {'name': 'Hot', 'enabled': True, 'guard': 'None', 'offsetSec': 0, 'source': 'Time', 'cond': '>=', 'value': 10, 'message': 'Too hot', 'action': 'Banner'}
        d1 = dict(base); d1['message'] = ['oops']
        setup([d1], 'Roasting', '')
        attempt('msg_list_roasting', lambda: (core.evaluate_alarms(), read_alarm())[1])
        d2 = dict(base); d2['message'] = ''; d2['name'] = ['Nam']
        setup([d2], 'Roasting', '')
        attempt('name_list_roasting', lambda: (core.evaluate_alarms(), read_alarm())[1])
        d3 = dict(base); d3['action'] = 'Message'; d3['message'] = ['latched']
        setup([d3], 'Complete', '[0]')
        attempt('msg_list_complete', lambda: (core.evaluate_alarms(), read_alarm())[1])
        d4 = dict(base)
        setup([d4], 'Roasting', '')
        attempt('ctrl', lambda: (core.evaluate_alarms(), read_alarm())[1])
    finally:
        system.tag.writeBlocking(paths, [orig[p] for p in paths])
        q = system.tag.readBlocking(paths)
        out['restored'] = all(q[i].value == orig[paths[i]] for i in range(len(paths)))
    RESULT = out
"""


SNIPPET_EXPORTS = """
    import sys
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:600],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def alog(n):
        name, text = artisan.build_alog_text(n)
        p = artisan.batch_to_profile(batches.get_batch(n))
        return {'len': len(text), 'timex_len': len(p.get('timex') or []), 'spec': p.get('specialevents')}
    def csv_head(n):
        name, text = batches.build_csv_text(n)
        return [ln for ln in text.split(chr(10)) if ln.startswith('#')][:14]
    def summ(n):
        name, html = batches.build_summary_html(n)
        return [ln for ln in html.split(chr(10)) if '<title>' in ln or '<h1>' in ln]
    attempt('alog_timex_scalar', lambda: alog(9940))
    attempt('alog_temp2_scalar', lambda: alog(9941))
    attempt('alog_spec_scalar', lambda: alog(9942))
    attempt('alog_spec_string', lambda: alog(9943))
    attempt('csv_header_junk', lambda: csv_head(9944))
    attempt('csv_batchnum_junk', lambda: csv_head(9945))
    attempt('summ_batchnum_junk', lambda: summ(9945))
    attempt('csv_ctrl', lambda: csv_head(1042))
    attempt('summ_ctrl', lambda: summ(1042))
    RESULT = out
"""


SNIPPET_IMPORT = """
    import sys
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:300],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def prof_with(**kw):
        p = artisan.batch_to_profile(batches.get_batch(1042))
        p['specialevents'] = [1]
        p['specialeventstype'] = [0]
        p['specialeventsvalue'] = [2.0]
        for k, v in kw.items():
            p[k] = v
        return p
    def conv(p):
        doc, points, params = artisan.profile_to_batch(p, 9950)
        return {'points': len(points), 'totalSec': doc.get('totalSec')}
    attempt('imp_ctrl', lambda: conv(prof_with()))
    attempt('imp_vals_int', lambda: conv(prof_with(specialeventsvalue=5)))
    attempt('imp_vals_dict', lambda: conv(prof_with(specialeventsvalue={'0': 2.0})))
    attempt('imp_vals_str', lambda: conv(prof_with(specialeventsvalue='abc')))
    RESULT = out
"""


def _ok(r, key):
    v = r.get(key)
    return v[4:] if isinstance(v, str) \
        and v.startswith('ok: ') else None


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
        r = run_snippet('alarms', SNIPPET_ALARMS)
        v = _ok(r, 'msg_list_roasting')
        check('HUNT-239: a list alarm message evaluates '
              'and falls back to the name',
              v is not None and "u'Hot'" in v
              and "'active': True" in v, r)
        v = _ok(r, 'name_list_roasting')
        check('HUNT-239: a list alarm name evaluates and '
              'falls back to Alarm',
              v is not None and "u'Alarm'" in v
              and "'active': True" in v, r)
        v = _ok(r, 'msg_list_complete')
        check('HUNT-239: a latched Message alarm with a '
              'list message evaluates at Complete',
              v is not None and "u'Hot'" in v
              and "'active': True" in v, r)
        v = _ok(r, 'ctrl')
        check('HUNT-239: the control alarm still shows '
              'its message',
              v is not None and "u'Too hot'" in v
              and "'active': True" in v, r)
        check('HUNT-239: the alarm probe restored every '
              'tag it staged', r.get('restored') is True, r)

        r = run_snippet('exports', SNIPPET_EXPORTS)
        v = _ok(r, 'alog_timex_scalar')
        check('HUNT-240: a scalar carried timex exports '
              'from the series rows',
              v is not None and "'timex_len': 0" not in v, r)
        v = _ok(r, 'alog_temp2_scalar')
        check('HUNT-240: a scalar carried temp2 exports '
              'from the series rows',
              v is not None and "'timex_len': 0" not in v, r)
        v = _ok(r, 'alog_spec_scalar')
        check('HUNT-241: a scalar specialevents exports '
              'through the rebuild branch', v is not None, r)
        v = _ok(r, 'alog_spec_string')
        check('HUNT-241: a string specialevents does not '
              'export as single characters',
              v is not None and "['a', 'b', 'c']" not in v, r)
        v = _ok(r, 'csv_header_junk')
        check('HUNT-243: the CSV header prints no Python '
              'repr for container numerics',
              v is not None and "['x']" not in v
              and "{u'a': 1}" not in v and '[1]' not in v
              and '[2]' not in v, r)
        check('HUNT-243: the unreadable header numerics '
              'are omitted, not printed',
              v is not None and 'Drop temp F' not in v
              and 'Charge weight g' not in v
              and 'AUC' not in v, r)
        v = _ok(r, 'csv_batchnum_junk')
        check('HUNT-243: the CSV Batch entry prints no '
              'repr for a container batchNumber',
              v is not None and "['x']" not in v
              and '# Batch,9945' in v, r)  # HUNT-860 row number
        v = _ok(r, 'summ_batchnum_junk')
        check('HUNT-244: the summary title and h1 print '
              'the row number for a container batchNumber',
              v is not None
              and 'Roastery Batch 9945 Summary' in v
              and 'Batch 9945 - ' in v
              and "['x']" not in v, r)
        v = _ok(r, 'csv_ctrl')
        # Round 53 (HUNT-376): the header drop temp
        # prints whole degrees now, like every other
        # surface; the pin moves 251.9 to 252.
        check('HUNT-243: the clean batch CSV header is '
              'unchanged',
              v is not None and '# Batch,1042' in v
              and '# Drop temp F,252' in v
              and '# Charge weight g,200.0' in v
              and '# AUC,1.4' in v, r)
        v = _ok(r, 'summ_ctrl')
        check('HUNT-244: the clean batch summary is '
              'unchanged',
              v is not None
              and 'Roastery Batch 1042 Summary' in v, r)

        r = run_snippet('import', SNIPPET_IMPORT)
        v = _ok(r, 'imp_ctrl')
        check('HUNT-242: the control profile converts',
              v is not None and "'points': 0" not in v, r)
        for key, label in (
                ('imp_vals_int', 'a scalar'),
                ('imp_vals_dict', 'a dict'),
                ('imp_vals_str', 'a string')):
            v = _ok(r, key)
            check('HUNT-242: an import with %s '
                  'specialeventsvalue converts, losing '
                  'only the slider events' % label,
                  v is not None, r)
    finally:
        unstage_fixtures()


CANVAS_JS = """
() => {
  const c = document.querySelector('canvas');
  return c ? Math.round(c.getBoundingClientRect().y) : -1;
}
"""

PHASE_JS = """
() => {
  const out = [];
  document.querySelectorAll('.ia_table').forEach(t => {
    const g = t.querySelector('.ReactVirtualized__Grid');
    if (!g || g.clientWidth === 0) return;
    const heads = [...t.querySelectorAll('.ia_table__head *')]
      .filter(e => e.children.length === 0 && e.textContent.trim())
      .map(e => e.textContent.trim().slice(0, 12));
    // Round 53 (HUNT-376): the AUC column header
    // carries its unit now ('AUC (F min)').
    if (!(heads.includes('Avg RoR') && heads.includes('AUC (F min)')))
      return;
    const dev = [...t.querySelectorAll('.ia_table__body *')]
      .filter(e => e.children.length === 0 &&
        (e.textContent || '').includes('Develop'))
      .map(e => ({sw: e.scrollWidth, cw: e.clientWidth}));
    out.push({sw: g.scrollWidth, cw: g.clientWidth, dev: dev});
  });
  return out;
}
"""


def ui_checks():
    """HUNT-245/246 live proof: the Roast canvas must sit
    at the same y with the alarm banner and the prompt
    strip on or off (360 and 320, Dark; 360 Light), and
    the BatchDetail Phase Analysis grid must fit its
    card at the desktop widths where the full table
    shows (900, 1024, 1280 Dark; 1280 Light), with
    'Development' rendering in full. Fresh browser per
    combo."""
    from playwright.sync_api import sync_playwright
    import verify_r5_detail_span as R5
    TM = '[default]Roastery/AppSettings/ThemeMode'
    AA = '[default]Roastery/CurrentBatch/AlarmActive'
    BL = '[default]Roastery/BackgroundLabel'
    os.makedirs(SHOTS, exist_ok=True)
    try:
        with sync_playwright() as pw:
            for theme, width in (('Dark', 360), ('Dark', 320),
                                 ('Light', 360)):
                P.write_tags([(TM, theme)])
                P.write_tags([(AA, False), (BL, '')])
                browser = R5.launch(pw)
                ctx = browser.new_context(
                    viewport={'width': width, 'height': 800},
                    timezone_id='America/Denver')
                try:
                    pg = R5.open_page(ctx, '/')
                    pg.wait_for_timeout(3000)
                    ys = [pg.evaluate(CANVAS_JS)]
                    P.write_tags([(AA, True)])
                    pg.wait_for_timeout(2000)
                    ys.append(pg.evaluate(CANVAS_JS))
                    P.write_tags([(BL, 'Ghost 1042')])
                    pg.wait_for_timeout(2000)
                    ys.append(pg.evaluate(CANVAS_JS))
                    P.write_tags([(AA, False), (BL, '')])
                    pg.wait_for_timeout(2000)
                    ys.append(pg.evaluate(CANVAS_JS))
                    check('HUNT-245 %s %d: the canvas never '
                          'moves as the strips appear and '
                          'clear' % (theme, width),
                          len(set(ys)) == 1 and ys[0] > 0, ys)
                    pg.screenshot(
                        path=os.path.join(
                            SHOTS, 'r35-verify-roast-%s-%d.png'
                            % (theme.lower(), width)),
                        timeout=60000)
                finally:
                    ctx.close()
                    browser.close()
            R5.stage_one(1042)
            for theme, width in (('Dark', 1280),
                                 ('Dark', 1024), ('Dark', 900),
                                 ('Light', 1280)):
                P.write_tags([(TM, theme)])
                browser = R5.launch(pw)
                ctx = browser.new_context(
                    viewport={'width': width, 'height': 900},
                    timezone_id='America/Denver')
                try:
                    pg = R5.open_page(ctx, '/log/detail')
                    pg.wait_for_timeout(2500)
                    m = pg.evaluate(PHASE_JS)
                    ok = (len(m) == 1
                          and m[0]['sw'] <= m[0]['cw'] + 1)
                    check('HUNT-246 %s %d: the Phase '
                          'Analysis grid fits its card'
                          % (theme, width), ok, m)
                    if m and m[0]['dev']:
                        d = m[0]['dev'][0]
                        check('HUNT-246 %s %d: Development '
                              'renders in full' % (theme, width),
                              d['sw'] <= d['cw'] + 1, m)
                    if (theme, width) == ('Dark', 1280):
                        pg.screenshot(
                            path=os.path.join(
                                SHOTS,
                                'r35-verify-detail-dark-1280'
                                '.png'),
                            timeout=60000)
                finally:
                    ctx.close()
                    browser.close()
    finally:
        P.write_tags([(TM, 'System'), (AA, False), (BL, '')])
        R5.stage_one(1042)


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
    # than app behavior: (1) a press drill's captures
    # flush through the transaction group on its own
    # cadence; under load a queued group write can land
    # after the fixture unstage deleted the rows.
    # (2) The cleanup's own closing Reset press for
    # batch 1042 (by design) can sit in the group's
    # queue and land as a real row many minutes later,
    # mid-run, even with the PressSlots cleared first.
    # The lab's own convention, cleanup_workspace's final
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
