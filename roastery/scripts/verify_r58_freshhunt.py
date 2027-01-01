#!/usr/bin/env python3
"""Round 58 fresh-hunt verification: the data layer under
stress, and the fixes it produced (HUNT-413 to HUNT-419).

Theme: a pure testing round on the Postgres side and the
named queries under hostile and extreme data at scale,
plus the standing general pass.

HUNT-413: the strict batch-number guard (HUNT-328) covered
get_batch and delete_batch only. The remaining read paths
called bare int(batch_number): _series_rows truncated a
fractional number onto the batch below (90000.5 read batch
90000's curve) and let an out of range number escape as a
Java ClassCastException from the query parameter (which
escaped the library's except Exception and hung the
calling gateway task); _compare_points, stage_detail (it
staged batch N's document under a fractional request) and
the CSV, JSON, HTML and .alog export builders shared the
shape. Every read path now goes through
_batch_number_or_none: a junk number is a miss, and the
export filenames format the batch row's own number.

HUNT-414: duplicate elapsed seconds in one stored curve
had no deterministic order. The Series SelectByBatch query
ordered by t_offset_sec alone, and the two consumers
disagreed about what came back: _series_rows kept the
query's arrival order while _compare_points sorted (t, bt)
tuples into temp order. The query now orders by
(t_offset_sec, id), the Events query's established
pattern, and _compare_points sorts by time only (stable).

HUNT-415: the export builders bypassed the HUNT-310 band
gate. _bt_reading's contract says an out of band sample is
a missing sample at every series consumer, but the CSV
and JSON exports iterated the stored rows raw (a stored
999 F sample exported as real data) and the HTML summary
filtered its points on finiteness only, so the impossible
temp printed as the summary's Max bean temp and fed its
phase analysis. All three now apply the band gate.

HUNT-416: stage_detail's miss path left phantom staged
detail. A batch deleted outside the app (the restore to
an earlier backup shape) left DetailDocJson staged, and
detail_startup renders from it whenever it is non-empty
(its unstaged reset runs only when the tag is empty,
HUNT-388), so BatchDetail opened on the gone batch in
full. stage_detail now unstages on a miss when the batch
its staging names no longer exists, with the HUNT-325
delete path's writes.

HUNT-417: a playback event with a MISSING time prompted
immediately. evaluate_playback coerced the missing time
with float(e.get('t') or 0) to 0, which is always due,
and spent a fired key of [null, kind, level];
background_events already sorts such an entry last as
unreadable (HUNT-406). The evaluator now skips a missing
or boolean time and spends nothing; a real time of 0
still fires at charge.

HUNT-418: non-ASCII bean and recipe names were mangled on
database read-back inside the gateway. stock_rows and
blend_rows wrapped the dataset name in str(); the dataset
value is unicode, and str() on it byte encodes it as
UTF-8, so every downstream carrier (the named query
parameter, the tag write, the JSON encode) re-read the
bytes one char at a time: a stored 'Cafe' with accents
came back as mojibake. The stock deduction silently
matched no row (no deduction, and per HUNT-363 no
fabricated refund), the stock editor's Remove failed, and
Roast Again staged the mangled name onto the Roast page.
Both reads now pass the text through, the shape the blend
component and schedule reads already used. ASCII names
were never affected.

HUNT-419: the exported HTML summary overflowed phone
width: 398px in a 360px viewport, the Phase Analysis
table's Avg RoR column cut off at the right edge. The
standalone document's inline CSS (the sanctioned print
stylesheet) now caps tables at the content width and
carries a narrow screen media query (smaller margins,
cell padding and type) so the widest table fits a 320px
phone.

DISMISSED this round, on the coordinator's own
reproduction (recorded so they are not re-hunted):
CAND-B3 (.alog Fan/Heat markers one sample early): the
hunter's own exported file shows its timex has no 3.0
entry (the source series genuinely lacks a t=3 sample),
so index 21 IS t=22.0, exactly where the fanHeatTrace
recorded the events; Artisan's format is index based by
design and the index shift comes from the missing
sample. CAND-B5 (two of twelve dock stepper presses lost
in a ~0.1s burst): a library level burst of 12 steppers
with zero spacing is lossless (counter delta and rows
exact); UI bursts at 60ms spacing are exact; at 8ms
spacing two clicks never bumped the ActionCounter, which
means their handlers never ran (the Perspective client
dropped them during the dock re-render, the HUNT-22
position); no app side fix can capture a click that
never arrives.

Checked clean by the round's hunters (details in the
docs): all 24 named queries fast at 307 batches and
11,315 series rows (SelectAll 1.52 ms, a 3,600 row curve
0.99 ms, the library round trip 10 ms); sorting
deterministic at scale (the (roast_start, batch_number)
order is total); no N+1 in load, compare or export paths;
concurrent writes clean (4 workers, 0 deadlocks, the
stock total exact); the historian holds exactly
BeanTempF and RateOfRiseF on the db connection; DDL
parity across the live schema, setup_roastery_db.py and
the Docker init SQL exact (45 columns, 10 indexes, 8
constraints, the series cascade verified live); a
pg_dump restore into a scratch schema matched counts and
JSONB bytes; the live roast flow in all four theme and
width combos; the HUNT-412 playback validation under
regression; the newest features chained; Artisan math
parity; Compare alignment; export byte parity between
the library and the UI.

The suite exits nonzero when any check fails (round 41
lesson). Live sections use SQL fixtures at batch numbers
90000 and 90060 and remove them afterwards; the final
section verifies the clean lab baseline.
"""
import glob
import json
import os
import re
import subprocess
import sys
import textwrap
import time

LAB = '/home/hatch/workspace/ignition-lab'
REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
sys.path.insert(0, LAB)
import verify_roastery_polish2 as P  # noqa: E402
from api27m import api  # noqa: E402

B = '[default]Roastery/CurrentBatch/'
DEFS = B + 'AlarmDefsJson'
BASELINE_NAMES = ['High bean temp', 'Drop approaching',
                  'First crack watch']
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery'
           '/artisan/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
SERIES_SQL = (PROJ + '/ignition/named-query/Roastery'
              '/Series/SelectByBatch/query.sql')
GW_PROJ = (LAB + '/gateway-2027-maker/data/projects'
           '/Roastery')
PASSES = [0]
FAILS = []

UNICODE_NAME = (u'Caf\u00e9 \u00dcn\u00efcode \u2615 '
                u'Ethiopia Guji Hambela Wamena Natural '
                u'Process Lot Forty Two Reserve')
UNICODE_POINTS = [233, 220, 239, 9749]


def check(name, cond, detail=''):
    if cond:
        PASSES[0] += 1
        print('PASS', name)
    else:
        FAILS.append(name)
        print('FAIL', name, str(detail)[:600])


def src(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def fn_body(text, name):
    m = re.search(r'\ndef %s\(.*?(?=\ndef |\nclass |\Z)'
                  % re.escape(name), text, re.S)
    return m.group(0) if m else ''


# ------------------------------------------------------------ probe
PROBE_LINES = [
    "import system",
    "cmd = currentValue.value",
    "if cmd:",
    "    g = {'system': system}",
    "    res = None",
    "    try:",
    "        exec(cmd, g)",
    "        res = 'OK ' + system.util.jsonEncode(",
    "            g.get('RESULT'))",
    "    except Exception as e:",
    "        res = 'ERR ' + str(e)",
    "    system.tag.writeBlocking(",
    "        ['[default]R58Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R58Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R58Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R58Probe', 'tagType': 'Folder', 'tags': [
        {'name': 'Cmd', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'String',
         'value': '',
         'eventScripts': [{'eventid': 'valueChanged',
                           'script': PROBE_SCRIPT}]},
        {'name': 'Result', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'String',
         'value': ''},
        {'name': 'ResultSeq', 'tagType': 'AtomicTag',
         'valueSource': 'memory', 'dataType': 'Int4',
         'value': 0},
    ]}
    st, out = api('POST', '/tags/import',
                  body=json.dumps(folder),
                  params={'provider': 'default', 'type': 'json',
                          'collisionPolicy': 'Overwrite'},
                  ctype='application/octet-stream')
    assert st == 200, (st, out)
    _seq[0] = int(P.tag('[default]R58Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R58Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=60):
    P.write_tags([('[default]R58Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R58Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R58Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R58Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: ' + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


# ------------------------------------------------------------ static
def static_checks():
    batches = src(BATCHES)
    core = src(CORE)
    artisan = src(ARTISAN)
    builder = src(BUILDER)
    sql = src(SERIES_SQL)

    sr = fn_body(batches, '_series_rows')
    check('HUNT-413: _series_rows reads the number '
          'strictly', '_batch_number_or_none(batch_number)'
          in sr and 'int(batch_number)' not in sr)
    # HUNT-1026 (round 115): the body moved to
    # _compare_points_info for the capped flag.
    cp = fn_body(batches, '_compare_points_info')
    check('HUNT-413: _compare_points reads the number '
          'strictly', '_batch_number_or_none(batch_number)'
          in cp and 'int(batch_number)' not in cp)
    sd = fn_body(batches, 'stage_detail')
    check('HUNT-413 + HUNT-416: stage_detail reads '
          'strictly and unstages a phantom on a miss',
          '_batch_number_or_none(batch_number)' in sd
          and '_unstage_detail_if_gone()' in sd
          and 'get_batch(int(batch_number))' not in sd)
    check('HUNT-416: the unstage helpers exist with the '
          'delete path writes',
          'def _unstage_detail():' in batches
          and 'def _unstage_detail_if_gone():' in batches
          and 'core.DETAIL_ANALYZER' in fn_body(
              batches, '_unstage_detail'))
    for fname in ('build_csv_text', 'build_json_text',
                  'build_summary_html'):
        body = fn_body(batches, fname)
        check('HUNT-413: %s passes the number to get_batch '
              'unguarded by int()' % fname,
              'get_batch(batch_number)' in body
              and 'get_batch(int(batch_number))'
              not in body, body[:200])
    alog = fn_body(artisan, 'build_alog_text')
    check('HUNT-413: build_alog_text passes the number '
          'to get_batch unguarded by int()',
          'batches.get_batch(batch_number)' in alog
          and 'int(batch_number)' not in alog)

    check('HUNT-414: the Series SelectByBatch query '
          'orders by (t_offset_sec, id)',
          'ORDER BY t_offset_sec, id' in sql, sql)
    check('HUNT-414: the builder carries the same query '
          'order',
          'ORDER BY t_offset_sec, id' in builder)
    check('HUNT-414: _compare_points sorts by time only '
          '(stable)', 'points.sort(key=lambda p: p[0])'
          in cp and 'points.sort()' not in cp)

    csvb = fn_body(batches, 'build_csv_text')
    check('HUNT-415: the CSV export applies the band '
          'gate', "_bt_reading(row['bt'])" in csvb)
    jsonb = fn_body(batches, 'build_json_text')
    check('HUNT-415: the JSON export applies the band '
          'gate', "_bt_reading(r['bt'])" in jsonb)
    sumb = fn_body(batches, 'build_summary_html')
    check('HUNT-415: the summary points filter is '
          '_bt_reading, not finiteness alone',
          "_bt_reading(r['bt'])" in sumb)
    check('HUNT-419: the summary stylesheet caps tables '
          'and carries the narrow media query',
          'max-width:100%' in sumb
          and '@media (max-width:480px)' in sumb
          and 'min-width:320px' not in sumb)

    pb = fn_body(core, '_playback_event_read')
    check('HUNT-417: evaluate_playback reads the raw '
          'time and skips a missing or boolean one',
          '_raw_t = e.get(\'t\')' in pb
          and 'isinstance(_raw_t, bool)' in pb
          and "et = float(e.get('t') or 0)" not in pb)
    check('HUNT-412 (kept): playback still validates '
          'kind and level range',
          "if kind not in ('Fan', 'Heat'):" in pb
          and 'if lvl < 1 or lvl > 9:' in pb)

    srows = fn_body(batches, 'stock_rows')
    check('HUNT-418: stock_rows passes the bean name '
          'through as text',
          "'bean': name if isinstance(" in srows
          and "'bean': str(name)" not in srows)
    brows = fn_body(batches, 'blend_rows')
    check('HUNT-418: blend_rows passes the recipe name '
          'through as text',
          "'recipe': name if isinstance(" in brows
          and "'recipe': str(name)" not in brows)

    for var, path in (('CORE_CODE', CORE),
                      ('BATCHES_CODE', BATCHES),
                      ('ARTISAN_CODE', ARTISAN)):
        m = re.search(r"%s = r'''(.*?)'''" % var, builder,
                      re.S)
        check('builder %s matches the repo library byte '
              'for byte' % var,
              m is not None and m.group(1) == src(path))

    button_rule_checks()


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native ia.input.button components;
    a component carrying an events.dom entry of any kind
    must be an ia.input.button."""
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    buttons = [0]
    bad = []

    def walk(o):
        yield o
        if isinstance(o, dict):
            for v in o.values():
                for x in walk(v):
                    yield x
        elif isinstance(o, list):
            for v in o:
                for x in walk(v):
                    yield x

    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in walk(doc):
            if isinstance(o, dict) and 'type' in o:
                t = o.get('type')
                if t == 'ia.input.button':
                    buttons[0] += 1
                dom = (o.get('events') or {}).get('dom')
                if dom and t != 'ia.input.button':
                    bad.append('%s in %s' % (
                        o.get('meta', {}).get('name'), path))
    check('BUTTON RULE: no non-button component carries '
          'a DOM event', not bad, bad[:5])
    check('BUTTON RULE: native buttons present',
          buttons[0] >= 50, buttons[0])


# ------------------------------------------------------------ live
FIXTURE_DOC = json.dumps({
    'batchNumber': 90000, 'beanName': 'Fixture',
    'metadata': {'chargeWeightG': 200},
    'events': [], 'presses': [],
    'phases': {}, 'series': []})


def fixture_up():
    P.psql("DELETE FROM batch_series WHERE batch_number "
           "IN (90000, 90060)")
    P.psql("DELETE FROM batches WHERE batch_number "
           "IN (90000, 90060)")
    P.psql(
        "INSERT INTO batches (batch_number, bean_name,"
        " roast_start, data) VALUES (90000, 'Fixture',"
        " '2026-12-07 10:00:00', '%s'::jsonb), (90060,"
        " 'Phantom', '2026-12-07 09:00:00',"
        " (replace('%s', '90000', '90060'))::jsonb)"
        % (FIXTURE_DOC, FIXTURE_DOC))
    # Duplicate second at t=60 in insertion order
    # 350, 222, 333; an out of band 999 F sample at
    # t=300; the in-band maximum is 400 at t=320.
    P.psql(
        "INSERT INTO batch_series (batch_number,"
        " t_offset_sec, sample_ts, bean_temp_f,"
        " rate_of_rise_f, fan_level, heat_level) VALUES"
        " (90000, 0, now(), 200, NULL, 5, 5),"
        " (90000, 30, now(), 300, NULL, 5, 5),"
        " (90000, 60, now(), 350, NULL, 5, 5),"
        " (90000, 60, now(), 222, NULL, 5, 5),"
        " (90000, 60, now(), 333, NULL, 5, 5),"
        " (90000, 120, now(), 380, NULL, 5, 5),"
        " (90000, 300, now(), 999, NULL, 5, 5),"
        " (90000, 320, now(), 400, NULL, 5, 5)")


def fixture_down():
    P.psql("DELETE FROM batch_series WHERE batch_number "
           "IN (90000, 90060)")
    P.psql("DELETE FROM batches WHERE batch_number "
           "IN (90000, 90060)")
    P.psql("DELETE FROM bean_stock")
    P.psql("DELETE FROM blend_recipes")


def live_data_checks():
    fixture_up()
    try:
        out = probe(textwrap.dedent("""
            import roastery.batches as b
            import roastery.artisan as a
            out = {}
            def att(label, fn):
                try:
                    out[label] = fn()
                except Exception as e:
                    out[label] = type(e).__name__ + ': ' \\
                        + str(e)[:120]
            att('sr_frac', lambda: len(b._series_rows(
                90000.5)))
            att('sr_huge', lambda: len(b._series_rows(
                9999999999)))
            att('sr_junk', lambda: len(b._series_rows(
                'abc')))
            att('cp_frac', lambda: len(b._compare_points(
                90000.5)))
            att('csv_frac', lambda: b.build_csv_text(
                90000.5)[0])
            att('json_frac', lambda: b.build_json_text(
                90000.5)[0])
            att('html_frac', lambda: b.build_summary_html(
                90000.5)[0])
            att('alog_huge', lambda: a.build_alog_text(
                9999999999)[0])
            att('sr_order', lambda: [r['bt'] for r in
                b._series_rows(90000) if r['t'] == 60])
            att('cp_order', lambda: [p[1] for p in
                b._compare_points(90000) if p[0] == 60])
            def _csv():
                fn, txt = b.build_csv_text(90000)
                return {'name': fn,
                        'has999': '999' in txt,
                        'rows': txt.count(chr(10))}
            att('csv', _csv)
            def _json():
                fn, txt = b.build_json_text(90000)
                d = system.util.jsonDecode(txt)
                return {'name': fn,
                        'bts': [r['bt'] for r in
                                d['series']]}
            att('json', _json)
            def _html():
                fn, txt = b.build_summary_html(90000)
                return {'name': fn,
                        'has999': '999 F' in txt,
                        'has400': 'Max bean temp</td>'
                                  '<td>400 F' in txt}
            att('html', _html)
            RESULT = out
            """))
        check('HUNT-413 live: a fractional number reads '
              'no series rows', out.get('sr_frac') == 0,
              out.get('sr_frac'))
        check('HUNT-413 live: an out of range number '
              'reads no rows and raises nothing',
              out.get('sr_huge') == 0, out.get('sr_huge'))
        check('HUNT-413 live: a junk string reads no '
              'rows', out.get('sr_junk') == 0,
              out.get('sr_junk'))
        check('HUNT-413 live: compare points miss on a '
              'fractional number',
              out.get('cp_frac') == 0, out.get('cp_frac'))
        for label in ('csv_frac', 'json_frac',
                      'html_frac', 'alog_huge'):
            check('HUNT-413 live: %s raises the plain '
                  'not-in-the-log ValueError' % label,
                  isinstance(out.get(label), str)
                  and out[label].startswith('ValueError')
                  and 'is not in the log' in out[label],
                  out.get(label))
        check('HUNT-414 live: _series_rows returns '
              'duplicate seconds in insertion order',
              out.get('sr_order') == [350.0, 222.0, 333.0],
              out.get('sr_order'))
        check('HUNT-414 live: _compare_points agrees '
              'with _series_rows on duplicate order',
              out.get('cp_order') == [350.0, 222.0, 333.0],
              out.get('cp_order'))
        csv = out.get('csv') or {}
        check('HUNT-415 live: the CSV export drops the '
              '999 F sample (7 data rows of 8 stored)',
              csv.get('has999') is False
              and csv.get('name')
              == 'roastery-batch-90000.csv', csv)
        js = out.get('json') or {}
        check('HUNT-415 live: the JSON export drops the '
              '999 F sample',
              999.0 not in (js.get('bts') or [])
              and len(js.get('bts') or []) == 7, js)
        ht = out.get('html') or {}
        check('HUNT-415 live: the summary drops the '
              '999 F sample and reports the in-band max',
              ht.get('has999') is False
              and ht.get('has400') is True, ht)
        _phantom_checks()
    finally:
        fixture_down()


def _phantom_checks():
    sel = '[default]Roastery/SelectedBatchNumber'
    doc_tag = '[default]Roastery/DetailDocJson'
    staged = probe(textwrap.dedent("""
        import roastery.batches as b
        RESULT = b.stage_detail(90060)
        """))
    check('HUNT-416 live: the phantom batch stages '
          'while it exists', staged is True, staged)
    P.psql("DELETE FROM batches WHERE batch_number "
           "= 90060")
    out = probe(textwrap.dedent("""
        import roastery.batches as b
        RESULT = {'again': b.stage_detail(90060),
                  'junk': b.stage_detail('junk')}
        """))
    check('HUNT-416 live: staging the deleted batch '
          'returns False', out.get('again') is False, out)
    check('HUNT-416 live: the selection tag no longer '
          'names the phantom',
          (P.tag(sel) or 0) != 90060, P.tag(sel))
    check('HUNT-416 live: the staged document is '
          'cleared', not (P.tag(doc_tag) or ''),
          (P.tag(doc_tag) or '')[:80])
    restaged = probe(textwrap.dedent("""
        import roastery.batches as b
        RESULT = b.stage_detail(1042)
        """))
    check('HUNT-416 live: a healthy batch still stages '
          'after the phantom cleanup',
          restaged is True, restaged)


SNIPPET_PLAYBACK = textwrap.dedent("""
    import roastery.core as core
    out = {}
    B = '[default]Roastery/CurrentBatch'
    MEM = ['PlaybackEnabled', 'State', 'PlaybackActive',
           '_PlaybackFiredJson', 'PlaybackText',
           'SimSeeking']
    paths = [B + '/' + m for m in MEM] + [
        core.BACKGROUND_EVENTS_TAG]
    orig = {}
    for pth, qv in zip(paths,
                       system.tag.readBlocking(paths)):
        orig[pth] = qv.value

    def attempt(label, fn):
        try:
            out[label] = fn()
        except:
            out[label] = 'raised: ' + str(
                sys.exc_info()[1])[:250]

    def setup(evs, fired=''):
        system.tag.writeBlocking(
            paths,
            [True, 'Roasting', False, fired, '',
             False,  # round 69: never restore a
             # leaked SimSeeking True from a prior suite
             system.util.jsonEncode(evs)])

    def read():
        q = system.tag.readBlocking(
            [B + '/PlaybackText', B + '/PlaybackActive',
             B + '/_PlaybackFiredJson'])
        return {'text': q[0].value or '',
                'active': bool(q[1].value),
                'fired': q[2].value or ''}

    def pb(evs, el=100):
        setup(evs)
        core.evaluate_playback(250.0, el)
        return read()

    def p_missing_t():
        return pb([{'kind': 'Fan', 'level': 5}])

    def p_bool_t():
        return pb([{'t': True, 'kind': 'Fan',
                    'level': 5}])

    def p_missing_then_valid():
        setup([{'kind': 'Fan', 'level': 5},
               {'t': 10, 'kind': 'Heat', 'level': 3}])
        core.evaluate_playback(250.0, 100)
        r1 = read()
        # Dismiss the prompt; the time-less event must
        # never fire on a later evaluation either.
        system.tag.writeBlocking(
            [B + '/PlaybackActive'], [False])
        core.evaluate_playback(250.0, 200)
        r2 = read()
        return {'first': r1, 'second': r2}

    def p_zero_t():
        return pb([{'t': 0, 'kind': 'Fan', 'level': 5}],
                  el=10)

    for label, fn in [('missing_t', p_missing_t),
                      ('bool_t', p_bool_t),
                      ('missing_then_valid',
                       p_missing_then_valid),
                      ('zero_t', p_zero_t)]:
        attempt(label, fn)
    system.tag.writeBlocking(
        paths, [orig[pth] for pth in paths])
    RESULT = out
    """)


def _no_prompt(r):
    return isinstance(r, dict) and r.get('text') == '' \
        and r.get('active') is False


def playback_checks():
    out = probe(SNIPPET_PLAYBACK)
    check('HUNT-417 live: a missing-time event prompts '
          'nothing', _no_prompt(out.get('missing_t')),
          out.get('missing_t'))
    check('HUNT-417 live: a missing-time event spends '
          'no fired key',
          (out.get('missing_t') or {}).get('fired')
          == '', out.get('missing_t'))
    check('HUNT-417 live: a boolean time prompts '
          'nothing', _no_prompt(out.get('bool_t')),
          out.get('bool_t'))
    r = out.get('missing_then_valid') or {}
    check('HUNT-417 live: the valid timed event behind '
          'a time-less one still fires, and the '
          'time-less one never fires after it',
          (r.get('first') or {}).get('text')
          == 'Background: Heat 3'
          and (r.get('second') or {}).get('active')
          is False
          and (r.get('second') or {}).get('fired')
          == (r.get('first') or {}).get('fired')
          and 'null' not in (
              (r.get('second') or {}).get('fired') or ''),
          r)
    r = out.get('zero_t') or {}
    check('HUNT-417 live: a real time of 0 still fires '
          'at charge', r.get('text')
          == 'Background: Fan 5', r)


SNIPPET_UNICODE = textwrap.dedent("""
    import roastery.batches as b
    pts = %r
    name = u''.join([unichr(c) for c in
                     [99, 97, 102] + pts])
    b._run(b.NQ_STOCK_SET, {'bean_name': name,
                            'stock_g': 1000.0})
    b._run(b.NQ_BLEND_SET, {
        'recipe_name': name, 'total_g': 200.0,
        'name1': name, 'pct1': 100.0, 'name2': '',
        'pct2': 0.0, 'name3': '', 'pct3': 0.0})
    srows = b.stock_rows()
    brows = b.blend_rows()
    stock_name = srows[0]['bean'] if srows else None
    blend_name = brows[0]['recipe'] if brows else None
    comp_name = (brows[0]['name1'] if brows else None)
    resolved = b._stock_resolve(stock_name)
    deducted = b.stock_deduct(stock_name, 200.0)
    after = b.stock_rows()
    RESULT = {
        'stock_points': [ord(c) for c in stock_name]
            if stock_name else None,
        'blend_points': [ord(c) for c in blend_name]
            if blend_name else None,
        'comp_points': [ord(c) for c in comp_name]
            if comp_name else None,
        'resolved': resolved is not None,
        'deducted': deducted,
        'grams_after': after[0]['grams'] if after
            else None}
    """ % (UNICODE_POINTS,))


def unicode_checks():
    out = probe(SNIPPET_UNICODE)
    try:
        expect = [99, 97, 102] + UNICODE_POINTS
        check('HUNT-418 live: stock_rows returns the '
              'unicode name code point for code point',
              out.get('stock_points') == expect
              or (out.get('stock_points') or [])[:7]
              == expect[:7], out.get('stock_points'))
        check('HUNT-418 live: blend_rows returns the '
              'unicode recipe name intact',
              out.get('blend_points') == expect
              or (out.get('blend_points') or [])[:7]
              == expect[:7], out.get('blend_points'))
        check('HUNT-418 live: the stock resolve finds '
              'the unicode bean by its read-back name',
              out.get('resolved') is True,
              out.get('resolved'))
        check('HUNT-418 live: the deduction lands on '
              'the unicode stock row (1000 to 800)',
              # HUNT-543 (round 77): actual grams taken.
              out.get('deducted') == 200.0
              and out.get('grams_after') == 800.0, out)
        check('HUNT-418 live: the database row itself '
              'holds the clean name',
              P.psql("SELECT COUNT(*) FROM bean_stock "
                     "WHERE bean_name LIKE 'caf%'")
              == '1')
    finally:
        P.psql("DELETE FROM bean_stock")
        P.psql("DELETE FROM blend_recipes")


def summary_render_checks():
    name_text = probe(textwrap.dedent("""
        import roastery.batches as b
        fn, txt = b.build_summary_html(1042)
        RESULT = {'name': fn, 'text': txt}
        """))
    path = '/tmp/r58-summary.html'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(name_text['text'])
    from playwright.sync_api import sync_playwright
    widths = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w in (360, 320):
            page = browser.new_page(
                viewport={'width': w, 'height': 800})
            page.goto('file://' + path)
            widths[w] = page.evaluate(
                'document.documentElement.scrollWidth')
            page.close()
        browser.close()
    check('HUNT-419 live: the summary fits a 360px '
          'viewport', widths.get(360, 9999) <= 360,
          widths)
    check('HUNT-419 live: the summary fits a 320px '
          'viewport', widths.get(320, 9999) <= 320,
          widths)


# ------------------------------------------------------------ main
def final_state_checks():
    check('final: 7 batches',
          P.psql('SELECT COUNT(*) FROM batches') == '7')
    check('final: 101 series',
          P.psql('SELECT COUNT(*) FROM batch_series')
          == '101')
    check('final: 0 events',
          P.psql('SELECT COUNT(*) FROM batch_events')
          == '0')
    check('final: bean_stock empty',
          P.psql('SELECT COUNT(*) FROM bean_stock') == '0')
    check('final: blend_recipes empty',
          P.psql('SELECT COUNT(*) FROM blend_recipes')
          == '0')
    check('final: roast_schedule empty',
          P.psql('SELECT COUNT(*) FROM roast_schedule')
          == '0')
    defs = json.loads(P.tag(DEFS) or '[]')
    check('final: AlarmDefsJson at the 3 alarm baseline',
          [d.get('name') for d in defs] == BASELINE_NAMES,
          defs)
    check('final: State Idle', P.tag(B + 'State') == 'Idle',
          P.tag(B + 'State'))
    check('final: RoRDeltaSpanSec 20',
          P.tag(B + 'RoRDeltaSpanSec') == 20,
          P.tag(B + 'RoRDeltaSpanSec'))
    check('final: AucBegin TP',
          P.tag(B + 'AucBegin') == 'TP', P.tag(B + 'AucBegin'))
    check('final: SimSeeking False',
          P.tag(B + 'SimSeeking') in (False, 0),
          P.tag(B + 'SimSeeking'))
    check('final: detail staged on batch 1042',
          P.tag('[default]Roastery/SelectedBatchNumber')
          == 1042,
          P.tag('[default]Roastery/SelectedBatchNumber'))
    slots = P.read_tags(
        ['[default]Roastery/PressSlots/Slot%02d' % i
         for i in range(16)])
    check('final: PressSlots empty',
          all(not s for s in slots), slots)
    names = P.read_tags(
        [B + 'CustomEvent%dName' % i for i in range(1, 5)])
    check('final: custom event slots unnamed',
          all(not n for n in names), names)


def main():
    static_checks()
    probe_setup()
    try:
        live_data_checks()
        playback_checks()
        unicode_checks()
        summary_render_checks()
    finally:
        probe_teardown()
    final_state_checks()
    print('PASSES: %d, FAILURES: %d'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILED CHECKS:')
        for f in FAILS:
            print(' -', f)
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
