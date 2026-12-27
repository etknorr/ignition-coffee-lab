"""Polish round 23 fresh hunt suite: HUNT-170 to HUNT-178.

Library and data integrity (hunter A):
HUNT-170: parse_alog garbled every non-ASCII character
on import. Jython's parser reads every string literal
in the file as a byte string, encoding any non-ASCII
character in it (the real characters
_decode_u_escapes restores, or raw UTF-8 from a
foreign file) as UTF-8 bytes standing in the value as
separate characters, so accented names landed as
mojibake and Roastery's own export did not survive
its own importer. parse_alog now repairs the parsed
profile (_utf8_repair decodes every byte string value
back to the unicode text it encodes), and the decoder
also rewrites backslash-U escapes, which Jython
leaves raw.
HUNT-171: an astral character (any emoji) in a text
field broke the .alog export: _json_escape and
_literal_str formatted codepoints above U+FFFF with
'\\u%04x', producing five hex digits, which readers
take as a different BMP character plus a literal '0',
and Artisan's hash recomputation failed. The JSON
canon now emits the UTF-16 surrogate pair (the
CPython json.dumps form) through _u_escape, and the
file body emits the eight digit escape, the Python
literal form CPython reads as the character.
HUNT-172: the editor create path accepted negative
batch numbers, silently truncated fractional ones
(9934.9 created 9934), and let an out of INTEGER range
number escape as a bare Java exception with no
editNote. _create_submit now validates the typed value
(whole, positive, in range, each refusal a visible
note) and guards the insert.
HUNT-173: one junk temp or timex sample, one NaN
specialevents index, or a string timeindex defeated an
otherwise valid import (the string form silently
dropping every stamped event while reporting success).
_to_f reads an unreadable sample as missing, junk time
samples drop with every event index remapped through
the drop, indices are coerced through _finite_float,
and _fan_heat_series skips non-finite indices.
HUNT-174: the CSV export wrote spreadsheet formula
cells verbatim ('=HYPERLINK(...)' as a bean name
exported as a live formula). _csv_cell prefixes text
cells that start with =, +, -, @ or a tab with an
apostrophe.
HUNT-175: the printable HTML summary printed '--' for
a real 0.0 weight loss (and 0 AUC, 0 drop temp) through
truthiness tests; the three cells now test for None.
HUNT-176: custom events were silently dropped by the
.alog round trip. They now ride in roastery_meta
(customEvents) on export and restore on import.
HUNT-177: a bare carriage return in a text field was
not quoted by _csv_cell and split the CSV header line;
chr(13) is a quote trigger now.

Live UI (hunter B):
HUNT-178: the BatchDetail Captured Button Presses card
carried a fixed 316px flex basis sized for a two line
caption; at 360px the caption wraps to three lines, the
content overflows the fixed height and the shrinkable
title and caption boxes compressed while their text
painted at natural height, printing the title over the
caption and the caption under the table header (the
HUNT-168/HUNT-120 mechanism). The card now sizes to
its content (basis auto, the CalcCard pattern).

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components; the
button_rule_checks below re-scan every view and fail
if any other component carries a DOM event handler.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0 events,
ThemeMode System, batch 1042 staged).
"""
import ast
import hashlib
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
SHOTS = os.path.join(LAB, 'r23-screenshots')
B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
FAILS = []
PASSES = [0]
BS = chr(92)

BEAN_UNI = 'Café \U0001F600 Beans'
FORMULA = '=HYPERLINK("http://evil","x")'
BEAN_CR = 'Bean' + chr(13) + 'WithCR'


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
    path = '/tmp/r23_%s.jy' % name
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
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-170: parse repairs byte strings '
              '(%s)' % tag, 'def _utf8_repair(data):'
              in text and 'data = _utf8_repair(data)'
              in text
              and "nxt in ('u', 'x', 'U')" in text)
        check('HUNT-171: canon pair, body U escape '
              '(%s)' % tag, 'def _u_escape(o):' in text
              and text.count('out.append(_u_escape(o))')
              == 1
              and (BS * 2 + 'U%08x') in text,
              text.count('out.append(_u_escape(o))'))
        check('HUNT-173: finite float helper (%s)' % tag,
              'def _finite_float(v):' in text)
        check('HUNT-173: sample drop and remap (%s)'
              % tag, '_conv = [_finite_float(v) for v in '
              'raw_timex]' in text
              and 'def _remap_index(v):' in text)
        check('HUNT-173: slider NaN index guard (%s)'
              % tag, 'or idx != idx \\' in text)
        check('HUNT-173: unreadable temp is missing '
              '(%s)' % tag, 'except Exception:\n        '
              'return None\n    # HUNT-125' in text)
        check('HUNT-176: custom events round trip (%s)'
              % tag, text.count('customEvents') >= 2,
              text.count('customEvents'))
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-172: create validates the number '
              '(%s)' % tag,
              'Batch number must be a whole number.'
              in text
              and 'Batch number must be positive.'
              in text
              and 'Batch number is too large.' in text
              and 'could not be created.' in text)
        check('HUNT-174: CSV formula prefix (%s)' % tag,
              "s[:1] in ('=', '+', '-', '@', '\\t')"
              in text)
        check('HUNT-177: CSV quotes bare CR (%s)' % tag,
              'or chr(13) in s' in text)
        # Round 29 (HUNT-204) moved the three cells to
        # core._finite reads: a stored 0 still prints as
        # a value (the HUNT-175 rule) and a junk-shaped
        # string now prints the missing marker instead
        # of raising out of the export.
        check('HUNT-175: summary zero is a value (%s)'
              % tag,
              "_metric_num(doc.get('weightLossPct'))"  # HUNT-860
              in text
              and "core._live_bt(doc.get('dropTempF'))"
              in text
              and "_metric_num(doc.get('auc'))" in text)  # HUNT-860
    check('HUNT-178: builder PressCard sizes to content',
          "'316px'" not in bd and '"316px"' not in bd)
    view = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective/views'
        '/Views/BatchDetail/view.json'))

    def find(node, name):
        if isinstance(node, dict):
            if (node.get('meta') or {}).get('name') == name:
                return node
            for v in node.values():
                r = find(v, name)
                if r is not None:
                    return r
        elif isinstance(node, list):
            for v in node:
                r = find(v, name)
                if r is not None:
                    return r
        return None

    card = find(view, 'PressCard')
    check('HUNT-178: PressCard basis is auto in the '
          'built view', card is not None
          and (card.get('position') or {}).get('basis')
          == 'auto', (card or {}).get('position'))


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


def _ev(drop_t=600, drop_temp=415.0, custom=None):
    return {'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
            'dryEnd': {'t': 240, 'ts': None, 'tempF': 363.0},
            'fcStart': {'t': 480, 'ts': None, 'tempF': 408.0},
            'fcEnd': None, 'scStart': None, 'scEnd': None,
            'drop': {'t': drop_t, 'ts': None,
                     'tempF': drop_temp},
            'custom': custom or []}


_PH = {'dryingSec': 240, 'maillardSec': 240,
       'developmentSec': 120, 'dtrPct': 20.0}
_PTS = [(0, 380), (30, 365), (60, 352), (90, 344),
        (120, 340), (150, 343), (180, 348), (210, 355),
        (240, 363), (270, 371), (300, 379), (330, 386),
        (360, 392), (390, 397), (420, 401), (450, 405),
        (480, 408), (510, 410), (540, 412), (570, 414),
        (600, 415)]


def stage_fixtures():
    _fixture_batch(9960, BEAN_UNI, 600, _PH, _ev(),
                   {'metadata': {'BeanName': BEAN_UNI,
                                 'Notes': 'Note ' + BEAN_UNI,
                                 'OperatorName': 'Eric Tester'}})
    _fixture_series(9960, _PTS)
    _fixture_batch(9961, FORMULA, 600, _PH, _ev(),
                   {'metadata': {'BeanName': FORMULA}})
    _fixture_series(9961, _PTS)
    _fixture_batch(9962, BEAN_CR, 600, _PH, _ev(),
                   {'metadata': {'BeanName': BEAN_CR}})
    _fixture_series(9962, _PTS[:3])
    _fixture_batch(9963, 'Zero Loss Fixture', 600, _PH,
                   _ev(), {'weightLossPct': 0.0,
                           'dropTempF': 0.0, 'auc': 0.0})
    _fixture_series(9963, _PTS)
    _fixture_batch(9964, 'Custom Events Fixture', 600,
                   _PH, _ev(custom=[{'name': 'CustomProbe',
                                     't': 300,
                                     'tempF': 365.0}]),
                   {'metadata': {'BeanName':
                                 'Custom Events Fixture'}})
    _fixture_series(9964, _PTS)


def _rec_int_to_float(d):
    if isinstance(d, bool):
        return 1.0 if d else 0.0
    if isinstance(d, int):
        return float(d)
    if isinstance(d, dict):
        return dict((k, _rec_int_to_float(v))
                    for k, v in d.items())
    if isinstance(d, (list, tuple)):
        return [_rec_int_to_float(v) for v in d]
    return d


def _artisan_hash(p):
    q = dict(p)
    q.pop('hash', None)
    canon = json.dumps(_rec_int_to_float(q), sort_keys=True,
                       ensure_ascii=True,
                       separators=(',', ':'))
    return hashlib.sha256(canon.encode('utf-8')).hexdigest()


SNIPPET_UNI = """
\timport roastery.artisan as A
\tout = {}
\tfn, text = A.build_alog_text(9960)
\tout['text'] = text
\tp = A.parse_alog(text)
\tb = p.get('beans') or ''
\tout['beans_cps'] = [ord(ch) for ch in b]
\tdoc, points, params = A.profile_to_batch(p, 9960)
\tdb = doc.get('beanName') or ''
\tout['doc_cps'] = [ord(ch) for ch in db]
\tout['uform'] = (chr(92) + 'U0001f600') in text
\tout['five'] = (chr(92) + 'u1f600') in text
\tRESULT = out
"""

SNIPPET_RAW = """
\timport roastery.artisan as A
\tout = {}
\te = unichr(0xe9)
\tbody = ("{'timex': [0, 30, 60], 'temp2': [300.0, 350.0,"
\t        " 400.0], 'beans': 'Caf" + e + "'}")
\traw = body.encode('utf-8')
\tout['raw_type'] = type(raw).__name__
\tp = A.parse_alog(raw)
\tout['raw_cps'] = [ord(ch) for ch in (p.get('beans') or '')]
\tesc = ("{'timex': [0, 30, 60], 'temp2': [300.0, 350.0,"
\t       " 400.0], 'beans': 'Caf" + chr(92) + "u00e9'}")
\tp2 = A.parse_alog(esc.encode('utf-8'))
\tout['esc_cps'] = [ord(ch) for ch in (p2.get('beans') or '')]
\tRESULT = out
"""

SNIPPET_CREATE = """
\timport roastery.batches as B
\tout = {}
\tclass _C(object):
\t    pass
\tclass _V(object):
\t    pass
\tclass _S(object):
\t    pass
\tdef drive(val):
\t    s = _S()
\t    v = _V()
\t    c = _C()
\t    c.editNote = ''
\t    v.custom = c
\t    s.view = v
\t    err = None
\t    try:
\t        B._create_submit(s, {'BatchNumber': val})
\t    except:
\t        # bare on purpose: the success path ends
\t        # in system.perspective.sendMessage, which
\t        # throws a Java exception in this harness
\t        # after the note is set (HUNT-36 shape)
\t        err = 'escaped'
\t    return c.editNote, err
\tout['neg'] = drive('-9965')
\tout['neg_row'] = B.get_batch(-9965) is not None
\tout['frac'] = drive('9966.9')
\tout['frac_row'] = B.get_batch(9966) is not None
\tout['huge'] = drive('99999999999')
\tout['nan'] = drive('nan')
\tout['good'] = drive('9967')
\tout['good_row'] = B.get_batch(9967) is not None
\tRESULT = out
"""

SNIPPET_IMPORT = """
\timport roastery.artisan as A
\tout = {}
\tdef prof(**kw):
\t    p = {'mode': 'F',
\t         'timex': [30 * i for i in range(21)],
\t         'temp2': [300.0 + 5.0 * i for i in range(21)],
\t         'temp1': [],
\t         'timeindex': [0, 8, 16, 0, 0, 0, 20, 0],
\t         'roastepoch': 1763596800}
\t    p.update(kw)
\t    return p
\tdef trial(key, p):
\t    try:
\t        doc, points, params = A.profile_to_batch(p, 9990)
\t        ev = doc['events']
\t        out[key] = {
\t            'n': len(points),
\t            'dry': (ev['dryEnd'] or {}).get('t'),
\t            'drop': (ev['drop'] or {}).get('t'),
\t            'total': doc['totalSec'],
\t            'bt90': [pt['bt'] for pt in points
\t                     if pt['t'] == 90]}
\t    except Exception as e:
\t        out[key] = 'raised: %s' % e
\tt2 = [300.0 + 5.0 * i for i in range(21)]
\tt2[5] = 'abc'
\ttrial('junk_temp', prof(temp2=t2))
\tt2b = [300.0 + 5.0 * i for i in range(21)]
\tt2b[5] = ''
\ttrial('empty_temp', prof(temp2=t2b))
\ttx = [30 * i for i in range(21)]
\ttx[5] = 'abc'
\ttrial('junk_timex', prof(timex=tx))
\ttrial('nan_slider', prof(
\t    etypes=['Fan', 'Heater'],
\t    specialevents=[float('nan')],
\t    specialeventstype=[0], specialeventsvalue=[2.0]))
\ttrial('string_ti', prof(
\t    timeindex=['0', '8', '16', '0', '0', '0', '20', '0']))
\tt2c = [300.0 + 5.0 * i for i in range(21)]
\tt2c[3] = '365'
\ttrial('numeric_str', prof(temp2=t2c))
\tRESULT = out
"""

SNIPPET_EXPORTS = """
\timport roastery.batches as B
\tout = {}
\tfn, csv1 = B.build_csv_text(9961)
\tout['csv_formula'] = csv1
\tfn, csv2 = B.build_csv_text(9962)
\tout['csv_cr'] = csv2
\tfn, html = B.build_summary_html(9963)
\tout['html'] = html
\tRESULT = out
"""

SNIPPET_CUSTOM = """
\timport roastery.artisan as A
\tout = {}
\tfn, text = A.build_alog_text(9964)
\tp = A.parse_alog(text)
\tdoc, points, params = A.profile_to_batch(p, 9964)
\tout['custom'] = doc['events']['custom']
\tout['meta'] = p.get('roastery_meta')
\tRESULT = out
"""


def live_checks():
    stage_fixtures()
    r = run_snippet('uni', SNIPPET_UNI)
    exp = [ord(ch) for ch in BEAN_UNI]
    check('HUNT-170 live: exported file parses back with '
          'the real characters', r['beans_cps'] == exp,
          r['beans_cps'])
    check('HUNT-170 live: round trip document keeps the '
          'real bean name', r['doc_cps'] == exp, r['doc_cps'])
    check('HUNT-171 live: export writes the eight '
          'digit escape, never five digits', r['uform']
          and not r['five'], (r['uform'], r['five']))
    p = ast.literal_eval(r['text'])
    check('HUNT-171 live: CPython reads the emoji back',
          p.get('beans') == BEAN_UNI, p.get('beans'))
    check('HUNT-171 live: Artisan hash recomputation '
          'matches (CPython)', _artisan_hash(p)
          == p.get('hash'), p.get('hash'))
    r = run_snippet('raw', SNIPPET_RAW)
    check('HUNT-170 live: raw UTF-8 file form imports '
          'clean', r['raw_cps'] == [67, 97, 102, 233],
          r)
    check('HUNT-170 live: escaped file form imports '
          'clean', r['esc_cps'] == [67, 97, 102, 233],
          r)
    r = run_snippet('create', SNIPPET_CREATE)
    check('HUNT-172 live: negative number refused with '
          'a note, no row', r['neg'][0]
          == 'Batch number must be positive.'
          and not r['neg_row'], r['neg'])
    check('HUNT-172 live: fractional number refused, '
          'not truncated', r['frac'][0]
          == 'Batch number must be a whole number.'
          and not r['frac_row'], r['frac'])
    check('HUNT-172 live: out of range number refused '
          'with a note, nothing escapes', r['huge'][0]
          == 'Batch number is too large.'
          and r['huge'][1] is None, r['huge'])
    check('HUNT-172 live: NaN reads as no number',
          r['nan'][0] == 'Enter a batch number to create.',
          r['nan'])
    check('HUNT-172 live: a valid number still creates',
          r['good'][0] == 'Created batch 9967.'
          and r['good_row'], r['good'])
    P.psql('DELETE FROM batches WHERE batch_number = 9967')
    r = run_snippet('import', SNIPPET_IMPORT)
    check('HUNT-173 live: junk temp sample is a gap, '
          'import survives', isinstance(r['junk_temp'], dict)
          and r['junk_temp']['n'] == 20, r['junk_temp'])
    check('HUNT-173 live: empty temp sample is a gap',
          isinstance(r['empty_temp'], dict)
          and r['empty_temp']['n'] == 20, r['empty_temp'])
    check('HUNT-173 live: junk time sample drops, its '
          'events keep their stamps',
          isinstance(r['junk_timex'], dict)
          and r['junk_timex']['n'] == 20
          and r['junk_timex']['dry'] == 240
          and r['junk_timex']['drop'] == 600,
          r['junk_timex'])
    check('HUNT-173 live: NaN slider index skips, '
          'import survives', isinstance(r['nan_slider'], dict)
          and r['nan_slider']['n'] == 21, r['nan_slider'])
    check('HUNT-173 live: string timeindex keeps every '
          'stamped event', isinstance(r['string_ti'], dict)
          and r['string_ti']['dry'] == 240
          and r['string_ti']['drop'] == 600
          and r['string_ti']['total'] == 600,
          r['string_ti'])
    check('HUNT-173 live: numeric string samples still '
          'convert', isinstance(r['numeric_str'], dict)
          and r['numeric_str']['bt90'] == [365.0],
          r['numeric_str'])
    r = run_snippet('exports', SNIPPET_EXPORTS)
    check('HUNT-174 live: formula bean name is '
          'neutralized in the CSV', "'=HYPERLINK"
          in r['csv_formula'], r['csv_formula'][:200])
    # Round 30 (HUNT-212) superseded the HUNT-177 quoting
    # for header comment values: quoting cannot contain a
    # physical line break inside a '#' comment line, so
    # header values now have CR and LF flattened to spaces
    # before _csv_cell runs. The HUNT-177 rule (a bare CR
    # must never split the header line) holds more
    # strongly: no CR survives anywhere in the export.
    check('HUNT-177 live: bare CR name is flattened in '
          'the CSV header (HUNT-212)', 'Bean WithCR'
          in r['csv_cr'] and chr(13) not in r['csv_cr'],
          r['csv_cr'][:200])
    check('HUNT-175 live: summary prints the real 0.0 '
          'weight loss', '<td>Weight loss</td>'
          '<td>0.0%</td>' in r['html'])
    # Round 53 (HUNT-376): the summary AUC row carries
    # its unit at one decimal now, so a real zero AUC
    # prints '0.0' under 'AUC (F min)'.
    # Round 102 (HUNT-837): a 0 drop temp is the
    # dead probe sentinel and dashes in the summary.
    check('HUNT-175 live: summary dashes sentinel '
          'drop temp and prints 0 AUC',
          '<td>Drop temp</td><td>--</td>'
          in r['html'] and '<td>AUC (F min)</td>'
          '<td>0.0</td>' in r['html'])
    r = run_snippet('custom', SNIPPET_CUSTOM)
    cu = r['custom']
    check('HUNT-176 live: custom events survive the '
          '.alog round trip', len(cu) == 1
          and cu[0]['name'] == 'CustomProbe'
          and cu[0]['t'] == 300
          and cu[0]['tempF'] == 365.0, cu)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (9960, 9961, 9962, 9963, 9964)')


PRESS_JS = """() => {
  const grab = t => [...document.querySelectorAll('body *')]
    .filter(e => e.children.length === 0
      && (e.innerText || '').includes(t))
    .map(e => { const r = e.getBoundingClientRect();
      return {text: (e.innerText || '').trim().slice(0, 60),
        x: Math.round(r.left), y: Math.round(r.top),
        w: Math.round(r.width), h: Math.round(r.height)}; });
  return {title: grab('CAPTURED BUTTON PRESSES'),
          note: grab('One row per control press'),
          head: grab('Temp (F)')};
}"""


def _overlap(a, b):
    if not a or not b:
        return 0
    a = a[0]
    b = b[0]
    w = min(a['x'] + a['w'], b['x'] + b['w']) \
        - max(a['x'], b['x'])
    h = min(a['y'] + a['h'], b['y'] + b['h']) \
        - max(a['y'], b['y'])
    return w * h if w > 0 and h > 0 else 0


def browser_checks():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    _fixture_batch(9965, 'Press Log Fixture', 600, _PH,
                   _ev(), {'metadata': {'BeanName':
                                        'Press Log Fixture'}})
    _fixture_series(9965, _PTS)
    P.psql("INSERT INTO batch_events (batch_number, "
           "action, t_offset_sec, bean_temp_f, "
           "rate_of_rise_f, fan_level, heat_level, "
           "pressed_at) VALUES "
           "(9965, 'CHARGE', 0, 392, 0, 5, 5, now()), "
           "(9965, 'FAN 5 -> 9', 300, 310, 12.5, 9, 5, "
           "now()), "
           "(9965, 'DROP', 600, 415, 4.0, 9, 5, now())")
    run_snippet('stage9965', """
\timport roastery.batches as B
\tB.stage_detail(9965)
\tRESULT = {'staged': True}
""")
    with sync_playwright() as pw:
        for theme in ('Dark', 'Light'):
            P.write_tags([(TM, theme)])
            browser = R5.launch(pw)
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 800},
                timezone_id='America/Denver')
            page = R5.open_page(ctx, '/log/detail')
            try:
                page.evaluate("""() => {
                  const e = [...document
                    .querySelectorAll('*')]
                    .find(x => x.children.length === 0
                      && (x.innerText || '').includes(
                        'CAPTURED BUTTON PRESSES'));
                  if (e) e.scrollIntoView(
                    {block: 'center'}); }""")
                page.wait_for_timeout(1500)
                info = page.evaluate(PRESS_JS)
                check('HUNT-178 live 360 %s: press section '
                      'renders with rows' % theme,
                      bool(info['title']) and bool(info['note'])
                      and bool(info['head']), info)
                check('HUNT-178 live 360 %s: title, caption '
                      'and table header do not overlap'
                      % theme,
                      _overlap(info['title'], info['note'])
                      == 0
                      and _overlap(info['note'], info['head'])
                      == 0
                      and _overlap(info['title'], info['head'])
                      == 0, info)
                page.screenshot(
                    path=os.path.join(
                        SHOTS,
                        'r23-presslog-360-%s.png'
                        % theme.lower()),
                    timeout=60000)
            finally:
                browser.close()
    P.write_tags([(TM, 'System')])
    run_snippet('stage1042', """
\timport roastery.batches as B
\tB.stage_detail(1042)
\tRESULT = {'staged': True}
""")
    P.psql('DELETE FROM batch_events WHERE '
           'batch_number = 9965')
    P.psql('DELETE FROM batches WHERE batch_number = 9965')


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
