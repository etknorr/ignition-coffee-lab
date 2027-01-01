"""Round 27 fresh hunt verification: HUNT-196 to HUNT-200.

HUNT-196 (artisan import/export): _classify carried the
file's curve arrays verbatim into the stored document,
so a sample the HUNT-173 tolerance dropped for the
imported curve (a junk timex entry) or read as missing
(a junk temp) stayed in the document, and
batch_to_profile's float() conversions raised on it:
the batch imported fine and could never be exported
back to .alog. The import now stores the cleaned arrays
it computed (surviving times, temps through _clean_temp
with -1.0 for an unreadable temp, the remapped charge
index), and the export cleans the carried arrays on
read the same way, so a document stored before the fix
exports too.

HUNT-197 (batches, stored event entries): one malformed
stored document (events.charge the number 123,
events.custom a list holding a junk string) broke that
batch everywhere: stage_detail, build_summary_html,
_phase_analysis and detail_startup raised on .get, and
_apply_events carried the junk entry into its ordering
scan and died with a raw 'unsubscriptable' error where
every other validation failure returns the Nothing was
saved note. Stored members now read through _dict_or,
event fields through finite coercion, and an unreadable
entry reads as unstamped in every consumer (the
HUNT-193 rule applied to the containers themselves).

HUNT-198 (batches._doc_of, artisan._already_imported):
a batch row whose JSONB document is not an object at
all ('[1, 2]' from a hand restore or foreign writer)
decoded to a list and raised in every consumer,
including the duplicate scan that runs before every
.alog import, so one corrupt row took down imports for
the whole log. _doc_of now reads a non-object document
as an empty document, and _already_imported reads the
artisan and identity members through _dict_or.

HUNT-199 (batches, stored totalSec): a string totalSec
('abc') raised in stage_detail's unguarded conversion
and in _phase_analysis's share division, and poisoned
_apply_events' HUNT-154 recompute. The total now
coerces through core._finite everywhere it is read,
falling back to the curve extent the way stage_detail
already did.

HUNT-200 (batches.set_background, core.stage_bg_phases):
ghost staging converted stored event times with
unguarded float() in both modules, so a document
carrying a string event time raised and the Use as
Ghost button died. Unreadable times now read as
unstamped (-1, the staging contract for missing
events), and the ghost still stages from the batch's
numeric curve. HUNT-252 (polish round 37) then removed
the totalSec drop fallback this item originally
asserted: a batch with no stamped Drop now stages NO
ghost drop (-1) instead of fabricating one at the last
sample, and the live check below reads -1.

Extraction contract (found by the battery, r10 to r13):
_phase_analysis and _apply_events are extracted by name
into bare namespaces by the older freshhunt suites, so
they cannot lean on module helpers or core._finite.
The first cut of the fixes above did, and those suites
failed with NameError while the live gateway (which
loads the whole module) was fine. Both functions now
carry local _fin/_d coercions, and extract_checks below
holds the contract.

Hunter B found no UI candidate this round (43 measured
screenshots, both themes, 360 to 1280, full roasts in
both themes; every clip the sanctioned ellipsis, every
overlap the settled dock occlusion class). The one
borderline item, the Settings Alarms default names
ellipsizing at 360 (123 vs 107px cells), is the
sanctioned pattern and is recorded as a dismissal in
the closing docs. The ui_checks below prove the
HUNT-197 batch's BatchDetail page renders end to end
in a real session at 360px in both themes.

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components; the
button_rule_checks below re-scan every view and fail
if any other component carries a DOM event handler.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0 events,
PressSlots empty, defaults restored).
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
CSS = (PROJ + '/com.inductiveautomation.perspective'
       '/stylesheet/stylesheet.css')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r27-screenshots')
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
    path = '/tmp/r27_%s.jy' % name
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
    c = src(CORE)
    a = src(ARTISAN)
    b = src(BATCHES)
    bd = src(BUILDER)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-200: stage_bg_phases reads times '
              'through _finite (%s)' % tag,
              'if not _finite(v):' in text
              and "return int(float(v)) if v is not None"
              not in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-196: _clean_temp exists (%s)' % tag,
              'def _clean_temp(v):' in text)
        check('HUNT-196: the import stores the cleaned '
              'curves (%s)' % tag,
              "sub['curves']['timex'] = list(timex)" in text
              and "sub['curves']['chargeIndex'] = ci" in text)
        check('HUNT-196: the export cleans the carried '
              'curves on read (%s)' % tag,
              '_ct = [_finite_float(v)' in text)
        check('HUNT-198: _already_imported reads through '
              '_dict_or (%s)' % tag,
              'batches._dict_or(' in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-198: _doc_of reads a non-object '
              'document as empty (%s)' % tag,
              'isinstance(decoded, dict) else {}' in text)
        check('HUNT-197: _dict_or and _event_t exist '
              '(%s)' % tag,
              'def _dict_or(v):' in text
              and 'def _event_t(events, key):' in text)
        check('HUNT-197: stage_detail guards its event '
              'reads (%s)' % tag,
              'events = _dict_or(doc.get(\'events\'))' in text)
        check('HUNT-197: _apply_events normalizes the '
              'stored events (%s)' % tag,
              'events = dict(_ev_in) '
              'if isinstance(_ev_in, dict) else {}' in text)
        check('HUNT-199/991: stage_detail strict total '
              '(%s)' % tag,
              "_tv = _strict_num(doc.get('totalSec'),"
              in text
              and 'end_sec = int(_tv) '
                  'if _tv is not None else 0' in text)
        check('HUNT-200: set_background guards the drop '
              'time (%s)' % tag,
              "core._finite(ev.get('t'))" in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css'):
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


FIXTURE_SQL = [
    # 9903: batch 1042's document with a non-dict Charge
    # entry, a junk string in the custom list, and a Drop
    # entry whose time is a string (HUNT-197 / HUNT-200).
    "INSERT INTO batches (batch_number, roast_start, "
    "roast_end, bean_name, drop_temp_f, data) "
    "SELECT 9903, roast_start, roast_end, bean_name, "
    "drop_temp_f, jsonb_set(jsonb_set(jsonb_set("
    "jsonb_set(data, '{batchNumber}', '9903'::jsonb), "
    "'{events,charge}', '123'::jsonb), "
    "'{events,custom}', '[\"junk\"]'::jsonb), "
    "'{events,drop}', "
    "'{\"t\": \"abc\", \"tempF\": 400}'::jsonb) "
    "FROM batches WHERE batch_number = 1042",
    "INSERT INTO batch_series (batch_number, "
    "t_offset_sec, sample_ts, bean_temp_f, "
    "rate_of_rise_f, fan_level, heat_level) "
    "SELECT 9903, t_offset_sec, sample_ts, bean_temp_f, "
    "rate_of_rise_f, fan_level, heat_level "
    "FROM batch_series WHERE batch_number = 1042",
    # 9904: the document is a JSON array, not an object
    # (HUNT-198).
    "INSERT INTO batches (batch_number, roast_start, "
    "roast_end, bean_name, drop_temp_f, data) "
    "SELECT 9904, roast_start, roast_end, bean_name, "
    "drop_temp_f, '[1,2]'::jsonb "
    "FROM batches WHERE batch_number = 1042",
    # 9905: the total is a string (HUNT-199).
    "INSERT INTO batches (batch_number, roast_start, "
    "roast_end, bean_name, drop_temp_f, data) "
    "SELECT 9905, roast_start, roast_end, bean_name, "
    "drop_temp_f, jsonb_set(data, '{totalSec}', "
    "'\"abc\"'::jsonb) "
    "FROM batches WHERE batch_number = 1042",
]

SNIPPET_MAIN = """
    from roastery import core, batches, artisan
    out = {}
    def attempt(label, fn):
        try:
            out[label] = fn()
        except Exception as e:
            out[label] = 'raised: %s' % e
    def prof():
        timex = [float(30 * i) for i in range(21)]
        temp2 = [200.0 + 10.0 * i for i in range(21)]
        return {'mode': 'F', 'timex': timex,
            'temp2': temp2, 'temp1': [-1.0] * 21,
            'timeindex': [2, 8, 14, 0, 0, 0, 20, 0],
            'roastisodate': '2026-01-01',
            'roasttime': '00:00:00', 'beans': 'HuntTest',
            'etypes': ['Fan', 'Drum', 'Damper',
                       'Heater', '--']}
    p = prof(); p['timex'][5] = 'abc'
    doc, points, params = artisan.profile_to_batch(
        p, 9901)
    out['imp_time_points'] = len(points)
    cur = doc['artisan']['curves']
    out['imp_time_stored_len'] = len(cur['timex'])
    out['imp_time_stored_5'] = cur['timex'][5]
    out['imp_time_ci'] = cur['chargeIndex']
    b = {'document': doc, 'batchNumber': 9901,
         'roastStart': None}
    attempt('exp_time',
            lambda: len(artisan.batch_to_profile(
                b)['timex']))
    p = prof(); p['temp2'][5] = 'xyz'
    doc2, points2, params2 = artisan.profile_to_batch(
        p, 9901)
    out['imp_temp_points'] = len(points2)
    out['imp_temp_stored_5'] = \
        doc2['artisan']['curves']['temp2'][5]
    b2 = {'document': doc2, 'batchNumber': 9901,
          'roastStart': None}
    attempt('exp_temp',
            lambda: len(artisan.batch_to_profile(
                b2)['timex']))
    doc3, points3, params3 = artisan.profile_to_batch(
        prof(), 9901)
    out['clean_stored_timex_eq'] = (
        doc3['artisan']['curves']['timex']
        == prof()['timex'])
    doc3['artisan']['curves']['timex'][5] = 'abc'
    doc3['artisan']['curves']['temp2'][7] = 'xyz'
    b3 = {'document': doc3, 'batchNumber': 9901,
          'roastStart': None}
    def _exp3():
        pr = artisan.batch_to_profile(b3)
        return [len(pr['timex']), 'xyz' in pr['temp2']]
    attempt('exp_prefix_doc', _exp3)
    out['doc_9904'] = batches.get_batch(
        9904)['document']
    attempt('already_imported',
            lambda: artisan._already_imported(
                'no-such-uuid'))
    attempt('stage_9903',
            lambda: batches.stage_detail(9903))
    attempt('stage_9904',
            lambda: batches.stage_detail(9904))
    attempt('stage_9905',
            lambda: batches.stage_detail(9905))
    attempt('summary_9903',
            lambda: batches.build_summary_html(9903)[0])
    attempt('summary_9904',
            lambda: batches.build_summary_html(9904)[0])
    attempt('summary_9905',
            lambda: batches.build_summary_html(9905)[0])
    docA = batches.get_batch(9903)['document']
    pts = [(0, 200.0), (300, 350.0), (540, 420.0)]
    attempt('phase_9903',
            lambda: sorted(batches.phase_analysis(
                docA, pts).keys()))
    def _edit():
        d = batches.get_batch(9903)['document']
        r = batches._apply_events(
            d, {'Ev_dryEnd_t': '05:00'})
        return [r, d['events'].get('charge'),
                (d['events'].get('dryEnd')
                 or {}).get('t')]
    attempt('apply_events_9903', _edit)
    class _C(object):
        pass
    class _V(object):
        pass
    c = _C(); c.selBatchNumber = 9903
    v = _V(); v.custom = c
    s = _V(); s.view = v
    def _ghost():
        try:
            batches.set_background(s)
            nav = 'ok'
        except Exception as e:
            nav = 'raised: %s' % e
        drop = system.tag.readBlocking(
            [core.BACKGROUND_DROP_TAG])[0].value
        ph = core.read_members(
            ['BgPhaseDrySec', 'BgPhaseFcSec',
             'BgPhaseDropSec'])
        return [nav, drop, ph['BgPhaseDrySec'],
                ph['BgPhaseFcSec'], ph['BgPhaseDropSec']]
    attempt('ghost_9903', _ghost)
    attempt('bg_phases_junk',
            lambda: core.stage_bg_phases(
                'abc', 420, 600) or 'staged')
    core.clear_background()
    batches.stage_detail(1042)
    RESULT = out
"""


def extract_checks():
    """The older freshhunt suites extract _phase_analysis
    and _apply_events from batches/code.py by name into a
    bare namespace (only the listed siblings, math, and
    for _phase_analysis a core stub carrying shares_100,
    compute_ror_series and ror_params). Round 27's first
    cut of HUNT-197/199 called the module helpers
    (_dict_or, _event_t) and core._finite inside those
    two functions and broke that contract with NameError
    (caught by the r10 to r13 suites in the battery, not
    by the live gateway, which loads the whole module).
    The two functions now carry local _fin/_d coercions;
    these checks hold the contract. Round 99 HUNT-789
    adds the shared _doc_tp read (with _stored_tp,
    _scan_tp, _dict_or, _metric_num and core._finite)
    to the sibling list."""
    import ast
    import math as _math

    def extract(path, names, extra=None):
        tree = ast.parse(src(path))
        ns = {'math': _math}
        ns.update(extra or {})
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) \
                    and n.name in names:
                exec(compile(ast.Module(body=[n],
                                        type_ignores=[]),
                             path, 'exec'), ns)
        return ns

    core_ns = extract(CORE, ['shares_100', '_finite'])

    class CoreStub(object):
        shares_100 = staticmethod(core_ns['shares_100'])
        _finite = staticmethod(core_ns['_finite'])

        @staticmethod
        def compute_ror_series(points, params,
                               offline=False):
            return [(t, None) for t, _v in points]

        @staticmethod
        def ror_params():
            return {}

    ns = extract(BATCHES, ['_phase_analysis', '_auc_range',
                           '_interp_pairs', '_mmss',
                           '_doc_tp', '_stored_tp',
                           '_scan_tp', '_dict_or',
                           '_metric_num', '_bt_reading', '_auc_base_resolved'],  # HUNT-863
                 extra={'core': CoreStub})
    doc = {'batchNumber': 9903, 'totalSec': 'abc',
           'events': {'charge': 123, 'custom': ['junk'],
                      'drop': {'t': 'abc', 'tempF': 400},
                      'dryEnd': {'t': 300, 'tempF': 350.0}},
           'metadata': {}, 'phases': {'dryingSec': 'x'}}
    pts = [(0, 200.0), (300, 350.0), (540, 420.0)]
    try:
        rows, _tp, _extra = ns['_phase_analysis'](doc, pts)
        ok = isinstance(rows, list)
    except Exception as e:
        ok = False
        rows = '%s: %s' % (type(e).__name__, e)
    check('extraction: _phase_analysis runs standalone '
          'on the corrupt document', ok, rows)
    ns2 = extract(BATCHES, ['_apply_events', 'parse_mmss',
                            'roast_degree'])
    doc2 = {'batchNumber': 9903, 'totalSec': 'abc',
            'roastDegree': '', 'phases': {},
            'metadata': {}, 'manualEntry': True,
            'events': {'charge': 123, 'custom': ['junk'],
                       'drop': {'t': 'abc', 'tempF': 400}}}
    try:
        err = ns2['_apply_events'](doc2,
                                   {'Ev_dryEnd_t': '05:00'})
        got = [err, doc2['events'].get('charge'),
               (doc2['events'].get('dryEnd') or {}).get('t')]
    except Exception as e:
        got = '%s: %s' % (type(e).__name__, e)
    check('extraction: _apply_events runs standalone '
          'on the corrupt document',
          got == [None, None, 300], got)


def fixtures_up():
    for sql in FIXTURE_SQL:
        P.psql(sql)


def fixtures_down():
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (9903, 9904, 9905)')


def live_checks():
    fixtures_up()
    try:
        out = run_snippet('main', SNIPPET_MAIN)
    finally:
        fixtures_down()
    check('HUNT-196: junk time import keeps the '
          'surviving points (2 pre-charge + 1 junk '
          'dropped of 21)', out['imp_time_points'] == 18,
          out.get('imp_time_points'))
    check('HUNT-196: stored timex is the cleaned array',
          out['imp_time_stored_len'] == 20
          and out['imp_time_stored_5'] == 180.0,
          [out.get('imp_time_stored_len'),
           out.get('imp_time_stored_5')])
    check('HUNT-196: stored charge index remapped',
          out['imp_time_ci'] == 2, out.get('imp_time_ci'))
    check('HUNT-196: the tolerated import exports',
          out['exp_time'] == 20, out.get('exp_time'))
    check('HUNT-196: junk temp import drops the sample',
          out['imp_temp_points'] == 18,
          out.get('imp_temp_points'))
    check('HUNT-196: junk temp stored as the missing '
          'marker', out['imp_temp_stored_5'] == -1.0,
          out.get('imp_temp_stored_5'))
    check('HUNT-196: the junk temp batch exports',
          out['exp_temp'] == 21, out.get('exp_temp'))
    check('HUNT-196: a clean import stores its curves '
          'unchanged',
          out['clean_stored_timex_eq'] is True,
          out.get('clean_stored_timex_eq'))
    check('HUNT-196: a pre-fix stored document exports '
          '(junk time dropped, junk temp cleaned)',
          out['exp_prefix_doc'] == [20, False],
          out.get('exp_prefix_doc'))
    check('HUNT-198: a non-object document reads as '
          'empty', out['doc_9904'] == {},
          out.get('doc_9904'))
    check('HUNT-198: the import duplicate scan survives '
          'the corrupt row',
          out['already_imported'] is None,
          out.get('already_imported'))
    check('HUNT-197: stage_detail stages the corrupt '
          'events batch', out['stage_9903'] is True,
          out.get('stage_9903'))
    check('HUNT-198: stage_detail stages the non-object '
          'document batch', out['stage_9904'] is True,
          out.get('stage_9904'))
    check('HUNT-199: stage_detail stages the string '
          'total batch', out['stage_9905'] is True,
          out.get('stage_9905'))
    check('HUNT-197: summary export survives the '
          'corrupt events batch',
          out['summary_9903']
          == 'roastery-batch-9903-summary.html',
          out.get('summary_9903'))
    check('HUNT-198: summary export survives the '
          'non-object document',
          out['summary_9904']
          == 'roastery-batch-9904-summary.html',
          out.get('summary_9904'))
    check('HUNT-199: summary export survives the string '
          'total',
          out['summary_9905']
          == 'roastery-batch-9905-summary.html',
          out.get('summary_9905'))
    check('HUNT-197: phase analysis survives the '
          'corrupt events',
          out['phase_9903'] == ['phases'],
          out.get('phase_9903'))
    check('HUNT-197: the editor save refuses nothing '
          'and reads the junk entry as unstamped',
          out['apply_events_9903'] == [None, None, 300],
          out.get('apply_events_9903'))
    check('HUNT-200: ghost staging survives string '
          'event times (no drop fabricated, HUNT-252)',
          out['ghost_9903'] == ['ok', -1.0, -1, -1, -1],
          out.get('ghost_9903'))
    check('HUNT-200: stage_bg_phases reads junk as no '
          'such event', out['bg_phases_junk'] == 'staged',
          out.get('bg_phases_junk'))


def ui_checks():
    """HUNT-197 end to end: the corrupt-events batch's
    BatchDetail page renders in a real session at 360px
    in both themes (detail_startup runs on the staged
    document), with no clipped leaf beyond the
    sanctioned ellipsis pattern."""
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    TM = '[default]Roastery/AppSettings/ThemeMode'
    fixtures_up()
    try:
        run_snippet('stage9903', """
            from roastery import batches
            batches.stage_detail(9903)
            RESULT = {'staged': True}
        """)
        with sync_playwright() as pw:
            for theme in ('Dark', 'Light'):
                P.write_tags([(TM, theme)])
                browser = R5.launch(pw)
                ctx = browser.new_context(
                    viewport={'width': 360, 'height': 740},
                    timezone_id='America/Denver')
                try:
                    page = R5.open_page(
                        ctx, '/log/detail')
                    page.wait_for_timeout(1800)
                    text = page.evaluate(
                        "document.body.innerText")
                    check('HUNT-197: BatchDetail renders '
                          'the corrupt batch at 360 %s'
                          % theme,
                          'Batch 9903' in text
                          and 'Ethiopia Guji' in text,
                          (text or '')[:160])
                    page.screenshot(
                        path=os.path.join(
                            SHOTS,
                            'r27-detail-corrupt-360-%s.png'
                            % theme.lower()),
                        timeout=60000)
                finally:
                    try:
                        ctx.close()
                    except Exception:
                        pass
                    try:
                        browser.close()
                    except Exception:
                        pass
    finally:
        fixtures_down()
        run_snippet('restage', """
            from roastery import batches
            batches.stage_detail(1042)
            RESULT = {'staged': True}
        """)
        P.write_tags([(TM, 'System')])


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
    extract_checks()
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
