"""Round 33 fresh hunt verification: HUNT-224 to HUNT-230.

HUNT-224 (batches.detail_startup): _dict_or guarded the
bbp container's shape only; the values inside were
converted bare (float() on bottom_temp_f and the RoRs,
_mmss's int() on the times), so one junk scalar in the
stored bbp ('abc', a list) raised out of the startup
and BatchDetail rendered its empty shell, the HUNT-205
failure shape one member later. Every bbp value now
reads through the finite pattern the rest of the
function uses (an unreadable temp or RoR reads as 0,
an unreadable time as '--', a numeric string still
coerces). Same startup, second site: a custom event
name stored as a container raised TypeError out of
the events toDataSet (Unable to convert row to type
String); the name now reads through _text.

HUNT-225 (artisan.batch_to_profile): the fanHeatTrace
rebuild read the entry time through _finite_float
(HUNT-215) but passed the fan/heat level to
_pct_from_level's bare float(), so a junk level
('abc', a list) killed the whole .alog export. The
level now reads through _finite_float too; an
unreadable level skips that entry's fan or heat
event, and the dedupe compares coerced levels.

HUNT-226 (core alarm definitions): a non-string
guard in AlarmDefsJson raised TypeError: unhashable
type out of _alarm_guard_elapsed's
ALARM_GUARD_MEMBERS.get, and evaluate_alarms sits in
the middle of _live_analytics, so one junk definition
froze every publisher behind it for the whole roast.
A non-string guard now reads as an unknown guard (the
None path). The two editor consumers trusted the
definitions' text members the same way: the Settings
table raised on a list guard and printed Python reprs
for list name/source/message, and alarm_editor_load
wrote the list itself into the Guard staging tag.
All text fields in both now read through core._text.

HUNT-227 (artisan.batch_to_profile): the export side
never got HUNT-217's _text rule. roastertype,
organization and operator went through bare str()
and color_system, roastingnotes and cuppingnotes
were carried verbatim, so a stored container
exported as its Python repr and a reimport read it
back as literal junk text. All six now read through
_text; a non-string member exports as absent.

HUNT-228 (batches exports and detail): the CSV
header, the HTML summary and the detail title/meta
surfaces printed stored text members as Python reprs
through unicode()/str() ('# Bean,['Evil Bean']',
'# Total sec,[600]', '<h1>Batch 9934 -
['Evil Bean']</h1>'). The header's text members and
the summary's bean name, degree and source now read
through _text, the header's Total sec and both
metadata tables through _scalar_or (a scalar passes,
a container reads as unrecorded and its row is
skipped), and the detail title through _text.

HUNT-229 (stylesheet, Compare caption): the caption
(a roast-note) wraps at spaces but a long unbroken
token in a bean name ran past the card edge and was
cut off mid-run (856px of scroll width in a 286px
card), and the Batches panel card gained an inner
horizontal scroll (864 against 302 at 320px).

HUNT-230 (stylesheet, BatchDetail title): the same
root shape on the detail header title (a
roast-title-sm): the token clipped at 1498 against
304 and its container scrolled horizontally.
Both surfaces now carry overflow-wrap: anywhere in
the advanced stylesheet, so the token breaks like
the rest of the prose, the full text stays readable
and the min-content collapse removes the inner
scroll with it. The ui_checks below prove both at
320 and 360 in Dark and Light with the hunters'
extreme fixtures, and close the round 32 gap:
extreme-name Compare selection (the option elements
carry the full label in their DOM text while only
the ellipsized head renders, so the batch number
substring is the reliable locator).
"""
import json
import os
import subprocess
import sys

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
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]
FIXTURES = [9930, 9931, 9932, 9933, 9934, 9935, 9940, 9941]
SHOTS = LAB + '/r33-screenshots'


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
    path = '/tmp/r33_%s.jy' % name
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
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-224: bbp values read through the '
              'finite pattern (%s)' % tag,
              '_mmss(_ts if core._finite(_ts) else None)'
              in text
              and 'float(_bt) if core._finite(_bt) else 0.0'
              in text
              and 'HUNT-224' in text)
        check('HUNT-224: no bare float() on bbp members '
              '(%s)' % tag,
              "float(_bbp_doc.get('bottom_temp_f') or 0)"
              not in text
              and '_mmss(_bbp_doc.get(' not in text)
        check('HUNT-224/228: custom event names read '
              'through _text (%s)' % tag,
              text.count("_text(c.get('name')) or 'Custom'")
              >= 2)
        check('HUNT-228: batches carries _text and '
              '_scalar_or (%s)' % tag,
              'def _text(v):' in text
              and 'def _scalar_or(v):' in text)
        check('HUNT-228: CSV header text reads through '
              '_text (%s)' % tag,
              "('Bean', _text(doc.get('beanName')))" in text
              and "('Origin', _text(meta.get('Origin')))"
              in text
              and "('Total sec', _fmt_num(" in text
              and "_metric_num(doc.get('totalSec'))"
              in text)  # HUNT-860
        check('HUNT-228: no repr paths left in the '
              'exports (%s)' % tag,
              "('Bean', doc.get('beanName'))" not in text
              and 'str(meta[m])' not in text
              and "e(doc.get('beanName'))" not in text)
        check('HUNT-228: detail title reads through '
              '_text (%s)' % tag,
              "_text(doc.get('beanName')))" in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-226: a non-string guard reads as an '
              'unknown guard (%s)' % tag,
              'if guard is not None and not isinstance('
              'guard, basestring):' in text
              and 'HUNT-226' in text)
        check('HUNT-226: core carries _text and both '
              'editor consumers use it (%s)' % tag,
              'def _text(v):' in text
              and text.count("_text(a.get('guard')) "
                             "or 'None'") >= 1
              and text.count('_text(a.get(') >= 10)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-225: the trace level reads through '
              '_finite_float (%s)' % tag,
              'lvl = _finite_float(entry.get(name))'
              in text and 'HUNT-225' in text)
        check('HUNT-225: no bare level read left (%s)'
              % tag, 'lvl = entry.get(name)' not in text)
        check('HUNT-227: export text members read '
              'through _text (%s)' % tag,
              "profile['roastertype'] = _text("
              "meta.get('RoasterType'))" in text
              and "_op = _text(meta.get('OperatorName'))"
              in text
              and "_cs = _text(meta.get('ColorSystem'))"
              in text
              and 'HUNT-227' in text)
        check('HUNT-227: no str() or verbatim text '
              'carries left (%s)' % tag,
              "str(meta.get('RoasterType')" not in text
              and "profile['color_system'] = "
              "meta.get('ColorSystem')" not in text
              and "profile['roastingnotes'] = "
              "meta.get('Notes')" not in text)
    for tag, text in (('stylesheet', css), ('builder', bd)):
        check('HUNT-229/230: the unbroken token block '
              'is present (%s)' % tag,
              'HUNT-229' in text and 'HUNT-230' in text
              and '.psc-roast-note, .psc-roast-title-sm'
              in text
              and 'overflow-wrap: anywhere' in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css'):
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


def stage_fixtures():
    """Copies of batch 1042's row (and series), one junk
    or edited member each, plus the UI hunter's extreme
    unbroken-token batches for the HUNT-229/230 proof."""
    unstage_fixtures()
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)

    def clone():
        return json.loads(json.dumps(base))

    def trace(d, entries):
        d['fanHeatTrace'] = entries
        ev = d.get('artisan', {}).get('events')
        if isinstance(ev, dict):
            ev['specialevents'] = []
        return d

    variants = {}
    variants[9930] = trace(clone(), [
        {'t': 60, 'fan': 'abc', 'heat': 5}])
    variants[9931] = trace(clone(), [
        {'t': 60, 'fan': [5], 'heat': 5}])
    variants[9932] = trace(clone(), [
        {'t': 60, 'fan': '5', 'heat': 5},
        {'t': 60, 'fan': '5', 'heat': 5}])
    d = clone()
    m = d.setdefault('metadata', {})
    m['RoasterType'] = ['French Press']
    m['OperatorName'] = {'name': 'Op'}
    m['Organization'] = ['Org']
    m['ColorSystem'] = ['Agate']
    m['Notes'] = ['note one']
    m['CuppingNotes'] = {'x': 1}
    variants[9933] = d
    d = clone()
    m = d.setdefault('metadata', {})
    m['RoasterType'] = 'French Press'
    m['OperatorName'] = 'Op'
    m['Organization'] = 'Org'
    m['ColorSystem'] = 'Agtron'
    m['Notes'] = 'note one'
    m['CuppingNotes'] = 'sweet'
    variants[9934] = d
    d = clone()
    d['beanName'] = ['Evil Bean']
    d['totalSec'] = [600]
    d.setdefault('metadata', {})['Origin'] = ['Brazil']
    d['events']['custom'] = [
        {'name': ['Boost'], 't': 60, 'tempF': 300.0}]
    variants[9935] = d
    d = clone()
    d['beanName'] = 'ExtremeAlpha ' + 'A' * 107
    variants[9940] = d
    d = clone()
    d['beanName'] = 'ExtremeBeta ' + 'B' * 98
    variants[9941] = d
    for number, doc in sorted(variants.items()):
        doc['batchNumber'] = number
        payload = json.dumps(doc).replace("'", "''")
        P.psql("INSERT INTO batches (batch_number, "
               "roast_start, roast_end, bean_name, "
               "drop_temp_f, data) SELECT %d, roast_start, "
               "roast_end, '%s', drop_temp_f, "
               "'%s'::jsonb FROM batches "
               "WHERE batch_number = 1042"
               % (number,
                  doc['beanName'].replace("'", "''")
                  if isinstance(doc.get('beanName'), str)
                  else 'Fixture %d' % number,
                  payload))
        P.psql("INSERT INTO batch_series (batch_number, "
               "t_offset_sec, sample_ts, bean_temp_f, "
               "rate_of_rise_f, fan_level, heat_level) "
               "SELECT %d, t_offset_sec, sample_ts, "
               "bean_temp_f, rate_of_rise_f, fan_level, "
               "heat_level FROM batch_series "
               "WHERE batch_number = 1042" % number)


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)


SNIPPET_ARTISAN = """
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:300],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:140])
    def prof(n):
        p = artisan.batch_to_profile(
            batches.get_batch(n))
        name, text = artisan.build_alog_text(n)
        return ('types=' + unicode(
            p.get('specialeventstype'))
            + ' strs=' + unicode(
                p.get('specialeventsStrings'))
            + ' len=' + unicode(len(text)))
    for n in (9930, 9931, 9932):
        attempt('t%d' % n, lambda n=n: prof(n))
    def meta(n):
        p = artisan.batch_to_profile(
            batches.get_batch(n))
        return ' '.join(
            '%s=%s' % (k, unicode(p.get(k, 'ABSENT')))
            for k in ('roastertype', 'organization',
                      'operator', 'color_system',
                      'roastingnotes', 'cuppingnotes'))
    attempt('m9933', lambda: meta(9933))
    attempt('m9934', lambda: meta(9934))
    RESULT = out
"""


SNIPPET_CORE = """
    from roastery import core
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:300],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:140])
    vals = {}
    for m in core.ALARM_GUARD_MEMBERS.values():
        vals[m] = 100
    vals['TurningPointElapsedSec'] = 100
    attempt('guard_tp',
            lambda: core._alarm_guard_elapsed('TP', vals))
    attempt('guard_list',
            lambda: core._alarm_guard_elapsed(['TP'], vals))
    attempt('guard_dict',
            lambda: core._alarm_guard_elapsed({'g': 1},
                                              vals))
    attempt('guard_int',
            lambda: core._alarm_guard_elapsed(123, vals))
    ADJ = '[default]Roastery/CurrentBatch/AlarmDefsJson'
    CB = '[default]Roastery/CurrentBatch'
    orig_adj = system.tag.readBlocking([ADJ])[0].value
    orig_state = system.tag.readBlocking(
        [CB + '/State'])[0].value
    orig_start = system.tag.readBlocking(
        [CB + '/StartTime'])[0].value
    GOOD = {'name': 'Good', 'enabled': True,
            'guard': 'Charge', 'offsetSec': 0,
            'source': 'BT', 'cond': '>=', 'value': 9999,
            'message': 'good', 'action': 'Banner'}
    BAD = {'name': ['Evil'], 'enabled': True,
           'guard': ['TP'], 'offsetSec': 0,
           'source': ['BT'], 'cond': '>=', 'value': 100,
           'message': ['bad'], 'action': 'Banner'}
    def stage(defs):
        system.tag.writeBlocking(
            [ADJ], [system.util.jsonEncode(defs)])
    def table():
        ds = core.alarms_table_dataset()
        rows = []
        for r in range(ds.rowCount):
            rows.append([unicode(ds.getValueAt(r, col))
                         for col in (1, 3, 5, 6, 8, 9)])
        return rows
    class C(object):
        pass
    class V(object):
        pass
    def editor_guard():
        stub = V()
        stub.view = V()
        stub.view.custom = C()
        core.alarm_editor_load(stub, 1)
        return system.tag.readBlocking(
            [core.ALARM_EDITOR + '/Guard'])[0].value
    ed_paths = core._ed_paths()
    ed_before = [system.tag.readBlocking([p])[0].value
                 for p in ed_paths]
    try:
        stage([GOOD, BAD])
        attempt('table_junk', table)
        attempt('editor_junk_guard', editor_guard)
        system.tag.writeBlocking(
            [CB + '/State', CB + '/StartTime'],
            ['Roasting', system.date.now()])
        attempt('evaluate_junk',
                lambda: core.evaluate_alarms()
                or 'returned')
    finally:
        system.tag.writeBlocking([ADJ], [orig_adj])
        system.tag.writeBlocking(
            [CB + '/State', CB + '/StartTime'],
            [orig_state, orig_start])
        system.tag.writeBlocking(ed_paths, ed_before)
    RESULT = out
"""


SNIPPET_BATCHES = """
    from roastery import batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:340],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:140])
    def csvhead(n):
        fn, text = batches.build_csv_text(n)
        return [ln for ln in text.split(chr(10))
                if ln.startswith('#')]
    attempt('csv9935', lambda: csvhead(9935))
    attempt('csv1042', lambda: csvhead(1042))
    def summ(n):
        fn, html = batches.build_summary_html(n)
        i = html.find('<h1>')
        return {'h1': html[i:i + 60],
                'repr': ("['" in html),
                'originrow': ('<td>Origin</td>' in html)}
    attempt('sum9935', lambda: summ(9935))
    attempt('sum1042', lambda: summ(1042))
    SEL = '[default]Roastery/SelectedBatchNumber'
    DJ = '[default]Roastery/DetailDocJson'
    orig_sel = system.tag.readBlocking([SEL])[0].value
    orig_dj = system.tag.readBlocking([DJ])[0].value
    import copy as _copy
    class C(object):
        pass
    class V(object):
        pass
    base_doc = batches.get_batch(1042)['document']
    def stage_doc(mut):
        d = _copy.deepcopy(base_doc)
        mut(d)
        system.tag.writeBlocking(
            [SEL, DJ], [9935, system.util.jsonEncode(d)])
        stub = V()
        stub.view = V()
        stub.view.custom = C()
        batches.detail_startup(stub)
        return stub.view.custom
    def bbp(mut):
        return stage_doc(mut).dBbp
    def m_ctrl(d):
        d['bbp'] = {'time_sec': 600, 'bottom_temp_f': 210.5,
                    'bottom_sec': 500, 'ror_in_f_min': 5.0,
                    'ror_out_f_min': 6.0}
    def m_junktemp(d):
        d['bbp'] = {'time_sec': 600,
                    'bottom_temp_f': 'abc',
                    'bottom_sec': 500, 'ror_in_f_min': 5.0,
                    'ror_out_f_min': 6.0}
    def m_junktime(d):
        d['bbp'] = {'time_sec': 'abc',
                    'bottom_temp_f': 210.5,
                    'bottom_sec': 500, 'ror_in_f_min': 5.0,
                    'ror_out_f_min': 6.0}
    def m_junkror(d):
        d['bbp'] = {'time_sec': 600,
                    'bottom_temp_f': 210.5,
                    'bottom_sec': 500,
                    'ror_in_f_min': [5],
                    'ror_out_f_min': 6.0}
    def m_numstr(d):
        d['bbp'] = {'time_sec': 600,
                    'bottom_temp_f': '210.5',
                    'bottom_sec': 500,
                    'ror_in_f_min': '5.0',
                    'ror_out_f_min': 6.0}
    def title_of(mut):
        return stage_doc(mut).titleText
    def meta_rows(mut):
        c = stage_doc(mut)
        ds = c.metaDs
        return [[unicode(ds.getValueAt(r, 0)),
                 unicode(ds.getValueAt(r, 1))]
                for r in range(ds.rowCount)
                if ds.getValueAt(r, 0) == 'Origin']
    def ev_names(mut):
        c = stage_doc(mut)
        ds = c.eventsDs
        return [unicode(ds.getValueAt(r, 0))
                for r in range(ds.rowCount)]
    def m_listbean(d):
        d['beanName'] = ['Evil Bean']
    def m_listorigin(d):
        d['metadata']['Origin'] = ['Brazil']
    def m_listcustom(d):
        d['events']['custom'] = [
            {'name': ['Boost'], 't': 60, 'tempF': 300.0}]
    try:
        attempt('bbp_ctrl', lambda: bbp(m_ctrl))
        attempt('bbp_junktemp', lambda: bbp(m_junktemp))
        attempt('bbp_junktime', lambda: bbp(m_junktime))
        attempt('bbp_junkror', lambda: bbp(m_junkror))
        attempt('bbp_numstr', lambda: bbp(m_numstr))
        attempt('title_listbean',
                lambda: title_of(m_listbean))
        attempt('title_ctrl', lambda: title_of(
            lambda d: None))
        attempt('meta_listorigin',
                lambda: meta_rows(m_listorigin))
        attempt('meta_ctrl', lambda: meta_rows(
            lambda d: None))
        attempt('events_listname',
                lambda: ev_names(m_listcustom))
    finally:
        system.tag.writeBlocking([SEL, DJ],
                                 [orig_sel, orig_dj])
    RESULT = out
"""


def _ok(r, key):
    v = r.get(key)
    return v[4:] if isinstance(v, str) \
        and v.startswith('ok: ') else None


def live_checks():
    stage_fixtures()
    try:
        r = run_snippet('artisan', SNIPPET_ARTISAN)
        v = _ok(r, 't9930')
        check('HUNT-225: a junk string fan level no '
              'longer kills the export', v is not None,
              r.get('t9930'))
        check('HUNT-225: the junk fan event is skipped, '
              'the valid heat event is kept',
              v is not None and 'types=[3]' in v, v)
        v = _ok(r, 't9931')
        check('HUNT-225: a list fan level no longer '
              'kills the export', v is not None,
              r.get('t9931'))
        v = _ok(r, 't9932')
        check('HUNT-225: numeric string levels coerce '
              'and dedupe still applies',
              v is not None and 'types=[0, 3]' in v
              and v.count('50%') == 2, v)
        v = _ok(r, 'm9933')
        check('HUNT-227: junk metadata exports as '
              'absent, never as a repr',
              v is not None
              and 'roastertype= organization=' in v
              and 'operator=ABSENT' in v
              and 'color_system=ABSENT' in v
              and 'roastingnotes=ABSENT' in v
              and 'cuppingnotes=ABSENT' in v
              and "['" not in v and '{' not in v, v)
        v = _ok(r, 'm9934')
        check('HUNT-227: valid metadata strings export '
              'verbatim',
              v is not None
              and 'roastertype=French Press' in v
              and 'operator=Op' in v
              and 'organization=Org' in v
              and 'color_system=Agtron' in v
              and 'roastingnotes=note one' in v, v)

        r = run_snippet('core', SNIPPET_CORE)
        check('HUNT-226: TP guard still resolves',
              _ok(r, 'guard_tp') == '100', r.get('guard_tp'))
        check('HUNT-226: a list guard reads as unknown',
              _ok(r, 'guard_list') == 'None',
              r.get('guard_list'))
        check('HUNT-226: a dict guard reads as unknown',
              _ok(r, 'guard_dict') == 'None',
              r.get('guard_dict'))
        check('HUNT-226: a numeric guard still reads '
              'as unknown', _ok(r, 'guard_int') == 'None',
              r.get('guard_int'))
        v = _ok(r, 'table_junk')
        check('HUNT-226: the Settings table renders a '
              'junk definition',
              v is not None and "'None'" in v
              and "['Evil']" not in v
              and "['TP']" not in v
              and "['BT']" not in v
              and "['bad']" not in v, v)
        check('HUNT-226: the editor load puts None in '
              'the Guard tag, not the list',
              _ok(r, 'editor_junk_guard') == 'None',
              r.get('editor_junk_guard'))
        check('HUNT-226: evaluate_alarms survives a '
              'junk guard definition',
              _ok(r, 'evaluate_junk') == 'returned',
              r.get('evaluate_junk'))

        r = run_snippet('batches', SNIPPET_BATCHES)
        ctrl = ('Between batch (BBP): 10:00, bottom '
                '210 F at 08:20, RoR in 5.0 F/min, '
                'RoR out 6.0 F/min')
        check('HUNT-224: the bbp control renders '
              'unchanged', _ok(r, 'bbp_ctrl') == ctrl,
              r.get('bbp_ctrl'))
        check('HUNT-224: a junk bbp temp reads as 0',
              (_ok(r, 'bbp_junktemp') or '')
              .startswith('Between batch (BBP): 10:00, '
                          'bottom 0 F'), r.get('bbp_junktemp'))
        check('HUNT-224: a junk bbp time reads as --',
              (_ok(r, 'bbp_junktime') or '')
              .startswith('Between batch (BBP): --,'),
              r.get('bbp_junktime'))
        check('HUNT-224: a list bbp RoR reads as 0.0',
              'RoR in 0.0 F/min'
              in (_ok(r, 'bbp_junkror') or ''),
              r.get('bbp_junkror'))
        check('HUNT-224: numeric string bbp values '
              'still coerce', _ok(r, 'bbp_numstr') == ctrl,
              r.get('bbp_numstr'))
        check('HUNT-224: a list custom event name '
              'renders as Custom',
              'Custom' in (_ok(r, 'events_listname')
                           or ''), r.get('events_listname'))
        check('HUNT-228: a list bean name reads as '
              'empty in the detail title',
              _ok(r, 'title_listbean')
              == 'Batch 1042 - ', r.get('title_listbean'))
        check('HUNT-228: the detail title control is '
              'unchanged',
              _ok(r, 'title_ctrl')
              == 'Batch 1042 - Ethiopia Guji',
              r.get('title_ctrl'))
        check('HUNT-228: a list Origin drops its '
              'detail metadata row',
              _ok(r, 'meta_listorigin') == '[]',
              r.get('meta_listorigin'))
        v = _ok(r, 'meta_ctrl')
        check('HUNT-228: the detail metadata control '
              'row is unchanged',
              v is not None and 'Guji, Ethiopia' in v, v)
        v = _ok(r, 'csv9935')
        check('HUNT-228: the CSV header carries no '
              'repr for junk members',
              v is not None and "['" not in v
              and '# Bean' not in v
              and '# Origin' not in v
              and '# Total sec' not in v, v)
        v = _ok(r, 'csv1042')
        check('HUNT-228: the CSV header control is '
              'unchanged',
              v is not None
              and '# Bean,Ethiopia Guji' in v
              and '# Total sec' in v and "['" not in v, v)
        v = _ok(r, 'sum9935')
        check('HUNT-228: the summary carries no repr '
              'and drops the junk Origin row',
              v is not None and "'repr': False" in v
              and "'originrow': False" in v, v)
        v = _ok(r, 'sum1042')
        check('HUNT-228: the summary control is '
              'unchanged',
              v is not None
              and 'Batch 1042 - Ethiopia Guji' in v
              and "'originrow': True" in v, v)
    finally:
        unstage_fixtures()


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

CAPTION_JS = """
() => {
  let leaf = null;
  document.querySelectorAll('*').forEach(el => {
    if (el.children.length === 0 &&
        (el.textContent || '').includes('Aligned on')) {
      leaf = el;
    }
  });
  if (!leaf) return {found: false};
  const cs = getComputedStyle(leaf);
  let card = leaf;
  while (card && !(typeof card.className === 'string' &&
        card.className.includes('psc-roast-card'))) {
    card = card.parentElement;
  }
  return {found: true, sw: leaf.scrollWidth,
          cw: leaf.clientWidth,
          ow: cs.overflowWrap,
          cardSw: card ? card.scrollWidth : -1,
          cardCw: card ? card.clientWidth : -1,
          docW: document.documentElement.scrollWidth,
          vw: window.innerWidth};
}
"""

TITLE_JS = """
() => {
  let leaf = null;
  document.querySelectorAll('*').forEach(el => {
    if (el.children.length === 0 &&
        (el.textContent || '').trim()
            .startsWith('Batch 9940 -')) {
      leaf = el;
    }
  });
  if (!leaf) return {found: false};
  const cs = getComputedStyle(leaf);
  return {found: true, sw: leaf.scrollWidth,
          cw: leaf.clientWidth,
          ch: leaf.clientHeight,
          to: cs.textOverflow,
          ow: cs.overflowWrap,
          text: (leaf.textContent || '').length,
          docW: document.documentElement.scrollWidth,
          vw: window.innerWidth};
}
"""


def ui_checks():
    """HUNT-229/230 live proof: the Compare caption and
    the BatchDetail title with the hunters' extreme
    unbroken-token fixtures (9940/9941), at 320 and 360
    in Dark and Light. Also closes the round 32 gap:
    the extreme Compare selection itself, taken here
    with the batch number locator."""
    from playwright.sync_api import sync_playwright
    import verify_r5_detail_span as R5
    TM = '[default]Roastery/AppSettings/ThemeMode'
    os.makedirs(SHOTS, exist_ok=True)
    stage_fixtures()
    try:
        with sync_playwright() as pw:
            for theme in ('Dark', 'Light'):
                P.write_tags([(TM, theme)])
                for width in (320, 360):
                    # A fresh browser per combo: the
                    # single-process headless shell does
                    # not survive four context cycles on
                    # this VM (TargetClosedError at the
                    # second context's first page, proven
                    # on this suite's first runs); Hunter
                    # B's matrix launched per combo and
                    # ran 92 sections clean.
                    browser = R5.launch(pw)
                    ctx = browser.new_context(
                        viewport={'width': width,
                                  'height': 720},
                        timezone_id='America/Denver')
                    try:
                        pg = R5.open_page(ctx, '/log')
                        pg.wait_for_timeout(2500)
                        dds = pg.locator(
                            '[data-component='
                            '"ia.input.dropdown"]')
                        idxs = []
                        for i in range(dds.count()):
                            t = dds.nth(i).inner_text()
                            if 'Batch' in t:
                                idxs.append(i)
                        check('Compare %s %d: two batch '
                              'dropdowns found'
                              % (theme, width),
                              len(idxs) >= 2, idxs)
                        if len(idxs) < 2:
                            continue
                        for pos, num in ((0, '9940'),
                                         (1, '9941')):
                            dds.nth(idxs[pos]).click(
                                timeout=15000)
                            pg.wait_for_timeout(800)
                            pg.locator(
                                'a.iaDropdownCommon_option',
                                has_text=num).first.click(
                                timeout=15000)
                            pg.wait_for_timeout(800)
                        pg.get_by_role(
                            'button', name='Compare',
                            exact=True).first.click(
                            timeout=15000)
                        ok = False
                        for _ in range(20):
                            pg.wait_for_timeout(1000)
                            m = pg.evaluate(CAPTION_JS)
                            if m.get('found'):
                                ok = True
                                break
                        check('Compare %s %d: caption '
                              'builds for the extreme pair'
                              % (theme, width), ok, m)
                        if not ok:
                            continue
                        check('HUNT-229 %s %d: the '
                              'caption token wraps, no '
                              'clip' % (theme, width),
                              m['sw'] <= m['cw'] + 1
                              and m['ow'] == 'anywhere', m)
                        check('HUNT-229 %s %d: the panel '
                              'card has no inner scroll'
                              % (theme, width),
                              m['cardSw'] <= m['cardCw'] + 1,
                              m)
                        check('Compare %s %d: no page '
                              'overflow' % (theme, width),
                              m['docW'] <= m['vw'], m)
                        inner = pg.evaluate(
                            INNER_HSCROLL_JS)
                        check('Compare %s %d: no inner '
                              'horizontal scroller'
                              % (theme, width),
                              len(inner) == 0, inner)
                        pg.screenshot(
                            path=os.path.join(
                                SHOTS, 'r33-compare-%s-%d.png'
                                % (theme.lower(), width)),
                            timeout=60000)
                        R5.stage_one(9940)
                        pg = R5.open_page(
                            ctx, '/log/detail')
                        pg.wait_for_timeout(2500)
                        t = pg.evaluate(TITLE_JS)
                        check('HUNT-230 %s %d: the '
                              'detail title is staged'
                              % (theme, width),
                              t.get('found'), t)
                        if t.get('found'):
                            # HUNT-312 (polish round
                            # 47) supersedes the round
                            # 33 wrap expectation for
                            # the title: an extreme
                            # name now truncates on
                            # one line with the
                            # sanctioned ellipsis
                            # instead of wrapping
                            # without bound.
                            check('HUNT-312 %s %d: the '
                                  'title truncates on '
                                  'one line, sanctioned '
                                  'ellipsis'
                                  % (theme, width),
                                  t['to'] == 'ellipsis'
                                  and t['ch'] <= 34, t)
                            check('Detail %s %d: no '
                                  'page overflow'
                                  % (theme, width),
                                  t['docW'] <= t['vw'], t)
                            inner = pg.evaluate(
                                INNER_HSCROLL_JS)
                            check('Detail %s %d: no '
                                  'inner horizontal '
                                  'scroller'
                                  % (theme, width),
                                  len(inner) == 0, inner)
                            pg.screenshot(
                                path=os.path.join(
                                    SHOTS,
                                    'r33-detail-%s-%d.png'
                                    % (theme.lower(),
                                       width)),
                                timeout=60000)
                    finally:
                        ctx.close()
                        browser.close()
    finally:
        P.write_tags([(TM, 'System')])
        import verify_r5_detail_span as R5
        R5.stage_one(1042)
        unstage_fixtures()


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
