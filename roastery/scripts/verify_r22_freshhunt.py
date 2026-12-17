"""Polish round 22 fresh hunt suite: HUNT-162 to HUNT-168.

Library and data integrity (hunter A):
HUNT-162: a backslash in any text field broke the .alog
export three ways. _json_escape and _literal_str both
appended ONE backslash for a source backslash, where
JSON text and Python literals both need two: the stored
hash failed Artisan's own recomputation (which runs over
CPython json.dumps), the hash canon was invalid JSON, a
bean name ending in a backslash escaped the closing
quote and made the whole file unparseable, and backslash
sequences in a note (\\t, \\uXXXX) silently rewrote
themselves on reimport. Both branches now append two.
HUNT-163: NaN passed every numeric guard. float('nan')
coerces fine and every comparison clamp is NaN blind, so
a 'nan' event temp saved through the editor (jsonEncode
then nulled the event, or the whole document, on the way
to the Update query: one save silently deleted a stamped
Dry End, another crashed on the NOT NULL constraint with
no note), roast_degree read NaN as 'Italian', a NaN
moisture fabricated a 98 percent moisture loss, the
Config clamp returned 100.0 for a NaN moisture and 0.0
for a NaN weight, and the import _num stored 'nan'/'inf'
metadata verbatim. Non-finite is now refused or read as
absent at every entry: _apply_events (visible band
error), _apply_form (keeps the stored value),
roast_degree (''), loss_yield_density._f (0.0),
core.clamp_form_value (0), artisan._num (the default).
HUNT-164: system.date.parse throws a Java
ParseException, which except Exception does not catch in
Jython, so the date guards in _profile_epoch_ms,
_apply_events, _update_submit and _create_submit crashed
imports and editor saves on a malformed stored or file
date instead of taking their intended fallbacks. All
four are bare excepts now, the HUNT-36 pattern.
HUNT-165: the CSV and printable HTML exports garbled
every non-ASCII character: _csv_cell and _html_escape
called str() on unicode values, producing Jython byte
strings that double encoded on download (an e acute
arrived as two character mojibake), while the JSON and
.alog exports of the same batch were byte correct. Both
builders now keep the text unicode end to end.
HUNT-166: the .alog import stored negative metadata the
form paths clamp (weight [-200, -170, 'g'] imported a
-200 g charge weight). profile_to_batch now applies the
NONNEG_FORM_FIELDS clamp set after assembly; the two
honestly negative temps stay negative (HUNT-157).
HUNT-167: one bad special event entry rejected a whole
import: _fan_heat_series converted the event type with
unguarded int(), so a type given as a name string
('Fan') raised ValueError. An unconvertible type now
skips that one event.
HUNT-169 (found during this round's verification, in
the HUNT-162 area): the gateway's Jython literal_eval
interprets the standard escapes but leaves backslash-u
and backslash-x escapes raw, so parse_alog returned
text fields with the literal escape sequence standing
in for any non-ASCII character (an imported bean name
read 'Caf' + backslash + 'u00e9' instead of the name).
parse_alog now rewrites those escapes in the raw file
text first (_decode_u_escapes): inside string literals
only, consuming escapes left to right so an escaped
backslash still shields data text, combining surrogate
pairs back into their one character, and leaving a
lone surrogate escape as written.

Live UI (hunter B):
HUNT-168: the Settings Playback SOUND NOTE row never
reserved its height. The note label carried a flex basis
of 0px inside its column field, so the layout reserved
nothing while the text painted at natural height: at
360px (both themes) the 212 character note overlapped
the BEEP WITH PROMPTS caption, completely covered the
SOUND NOTE caption and spilled into the EVENT
SUGGESTIONS title; at 1280px the card edge hard clipped
it to a sliver with no ellipsis. The label now sizes to
its content (the SourceNote pattern: no position) and
the field carries a real 300px basis like every other
field.

Standing rule guard (Eric, 2026-11-25): clickable
controls are native ia.input.button components; the
button_rule_checks below re-scan every view and fail if
any other component carries a DOM event handler.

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
SHOTS = os.path.join(LAB, 'r22-screenshots')
B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
FAILS = []
PASSES = [0]
BS = chr(92)

BEAN_BS = 'Café "El Nino" ' + BS + ' backslash'
NOTES_BS = 'C:' + BS + 'temp ' + BS + 'u0041 end'
BEAN_TRAIL = 'Trail' + BS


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
    path = '/tmp/r22_%s.jy' % name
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
    one_bs = "out.append('" + BS * 2 + "')"
    two_bs = "out.append('" + BS * 4 + "')"
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-162: backslash escapes doubled (%s)'
              % tag, text.count(two_bs) == 3
              and text.count(one_bs) == 0,
              (text.count(two_bs), text.count(one_bs)))
        check('HUNT-163: _num non-finite (%s)' % tag,
              "if f != f or f in (float('inf'), "
              "float('-inf')):" in text)
        check('HUNT-166: import nonneg clamp (%s)' % tag,
              'for _nf in batches.NONNEG_FORM_FIELDS:'
              in text)
        check('HUNT-167: slider type guarded (%s)' % tag,
              'try:\n            typ = int(tys[j])' in text)
        check('HUNT-169: parse decodes unicode escapes '
              '(%s)' % tag,
              'def _decode_u_escapes(text):' in text
              and 'stripped = _decode_u_escapes(stripped)'
              in text)
    check('HUNT-164: bare except counts (artisan 1, '
          'batches 3, builder 4)',
          a.count('# HUNT-164') == 1
          and b.count('# HUNT-164') == 3
          and bd.count('# HUNT-164') == 4,
          (a.count('# HUNT-164'), b.count('# HUNT-164'),
           bd.count('# HUNT-164')))
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-163: event band rejects non-finite '
              '(%s)' % tag, 'or temp in (float(\'inf\'),'
              in text)
        check('HUNT-163: form keeps stored on non-finite '
              '(%s)' % tag, 'cv != cv or cv in '
              "(float('inf')," in text)
        check('HUNT-163: degree blank on non-finite (%s)'
              % tag, "if t != t or t in (float('inf'), "
              "float('-inf')):" in text)
        check('HUNT-165: export cells stay unicode (%s)'
              % tag, text.count(
                  "s = '' if v is None else unicode(v)")
              == 2, text.count(
                  "s = '' if v is None else unicode(v)"))
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-163: config clamp zeroes non-finite '
              '(%s)' % tag, "if v != v or v in "
              "(float('inf'), float('-inf')):" in text)
    # Round 53 (HUNT-375): the playback sound note was
    # rewritten in plain words; the pinned tail is the
    # new note's ending.
    check('HUNT-168: builder note has no 0px position',
          "when sound works.', 'roast-note')" in bd
          and 'PbNoteField' in bd
          and "basis='300px')" in bd)
    view = json.loads(src(
        PROJ + '/com.inductiveautomation.perspective/views'
        '/Views/SettingsPlayback/view.json'))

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

    note = find(view['root'], 'PbSoundNote')
    field = find(view['root'], 'PbNoteField')
    check('HUNT-168: view note label carries no position',
          note is not None and 'position' not in note)
    check('HUNT-168: view note field basis is 300px',
          field is not None
          and (field.get('position') or {}).get('basis')
          == '300px', field and field.get('position'))
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'com.inductiveautomation.perspective/views'
                '/Views/SettingsPlayback/view.json'):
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


def _ev(drop_t=600, drop_temp=415.0):
    return {'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
            'dryEnd': {'t': 240, 'ts': None, 'tempF': 363.0},
            'fcStart': {'t': 480, 'ts': None, 'tempF': 408.0},
            'fcEnd': None, 'scStart': None, 'scEnd': None,
            'drop': {'t': drop_t, 'ts': None,
                     'tempF': drop_temp},
            'custom': []}


_PH = {'dryingSec': 240, 'maillardSec': 240,
       'developmentSec': 120, 'dtrPct': 20.0}
_PTS = [(0, 380), (30, 365), (60, 352), (90, 344),
        (120, 340), (150, 343), (180, 348), (210, 355),
        (240, 363), (270, 371), (300, 379), (330, 386),
        (360, 392), (390, 397), (420, 401), (450, 405),
        (480, 408), (510, 410), (540, 412), (570, 414),
        (600, 415)]


def stage_fixtures():
    _fixture_batch(9960, BEAN_BS, 600, _PH, _ev(),
                   {'metadata': {'Notes': NOTES_BS,
                                 'OperatorName': 'Eric Tester',
                                 'BeanName': BEAN_BS}})
    _fixture_series(9960, _PTS)
    _fixture_batch(9961, BEAN_TRAIL, 600, _PH, _ev(),
                   {'metadata': {'BeanName': BEAN_TRAIL}})
    _fixture_series(9961, _PTS)
    _fixture_batch(9962, 'Café Niño', 600, _PH, _ev(),
                   {'metadata': {'BeanName': 'Café Niño',
                                 'Origin': 'Café Region'}})
    _fixture_series(9962, _PTS[:3])
    _fixture_batch(9963, 'Edit Fixture', 600, _PH, _ev(),
                   {'roastStart': '2026-11-20T08:00:00',
                    'dropTempF': 415.0,
                    'roastDegree': 'Full City'})
    _fixture_series(9963, _PTS)


SNIPPET_ALOG = """
\timport roastery.artisan as A
\tout = {}
\tfor n in (9960, 9961):
\t    fn, text = A.build_alog_text(n)
\t    out['text%d' % n] = text
\t    try:
\t        p = A.parse_alog(text)
\t        out['parse%d' % n] = True
\t        out['beans%d' % n] = p.get('beans')
\t        if n == 9960:
\t            exp = ('Caf' + unichr(0xe9) + ' "El Nino" '
\t                   + chr(92) + ' backslash')
\t        else:
\t            exp = 'Trail' + chr(92)
\t        out['beans%d_ok' % n] = (p.get('beans') == exp)
\t        out['notes%d' % n] = p.get('roastingnotes')
\t        q = dict(p)
\t        q.pop('hash', None)
\t        out['hash%d' % n] = (
\t            A._profile_hash(q) == p.get('hash'))
\t    except Exception as e:
\t        out['parse%d' % n] = 'raised: %s' % e
\tRESULT = out
"""

SNIPPET_NAN = """
\timport roastery.batches as B
\timport roastery.core as C
\timport roastery.artisan as A
\tout = {}
\tnan = float('nan')
\tinf = float('inf')
\td = {'totalSec': 600, 'dropTempF': 415.0,
\t     'roastDegree': 'Full City',
\t     'phases': {'dryingSec': 240, 'maillardSec': 240,
\t                'developmentSec': 120, 'dtrPct': 20.0},
\t     'events': {
\t         'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
\t         'dryEnd': {'t': 240, 'ts': None, 'tempF': 300.0},
\t         'fcStart': {'t': 480, 'ts': None, 'tempF': 390.0},
\t         'fcEnd': None, 'scStart': None, 'scEnd': None,
\t         'drop': {'t': 600, 'ts': None, 'tempF': 415.0},
\t         'custom': []},
\t     'metadata': {}, 'roastStart': None}
\tout['err_drop'] = B._apply_events(d, {'Ev_drop_tempF':
\t                                     'nan'})
\tout['err_dry'] = B._apply_events(d, {'Ev_dryEnd_tempF':
\t                                    'nan'})
\tout['dry_kept'] = d['events']['dryEnd']
\tout['err_inf'] = B._apply_events(d, {'Ev_drop_tempF':
\t                                    'inf'})
\tout['deg_nan'] = B.roast_degree(nan)
\tout['deg_inf'] = B.roast_degree(inf)
\tout['deg_ok'] = B.roast_degree(415.0)
\td2 = {'metadata': {'MoisturePct': 12.0,
\t                   'ChargeWeightG': 200.0}}
\tB._apply_form(d2, {'MoisturePct': 'nan',
\t                   'ChargeWeightG': 'inf'})
\tout['form_moist'] = d2['metadata']['MoisturePct']
\tout['form_weight'] = d2['metadata']['ChargeWeightG']
\tloss = B.loss_yield_density({'MoisturePct': nan,
\t    'RoastedMoisturePct': 2.0, 'ChargeWeightG': 200.0,
\t    'WeightOutG': 170.0})
\tout['loss_keys'] = sorted(loss.keys())
\tout['clamp_moist'] = C.clamp_form_value('MoisturePct',
\t                                        nan)
\tout['clamp_weight'] = C.clamp_form_value(
\t    'ChargeWeightG', nan)
\tout['clamp_temp'] = C.clamp_form_value('AmbientTempF',
\t                                       -10.0)
\tout['num_nan'] = A._num('nan')
\tout['num_inf'] = A._num('inf')
\tout['num_ok'] = A._num('2.5')
\tRESULT = out
"""

SNIPPET_SUBMIT_NAN = """
\timport roastery.batches as B
\tout = {}
\tsystem.tag.writeBlocking([B.SELECTED_TAG], [9963])
\tB._update_submit(self, {'Ev_drop_tempF': 'nan'})
\tout['note'] = self.view.custom.editNote
\tdoc = B.get_batch(9963)['document']
\tout['drop_temp'] = (doc['events'].get('drop')
\t                   or {}).get('tempF')
\tout['doc_drop_f'] = doc.get('dropTempF')
\tout['degree'] = doc.get('roastDegree')
\tRESULT = out
"""

SNIPPET_DATES = """
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\ttimex = [float(30 * i) for i in range(21)]
\ttemp2 = [350.0 + 3.25 * i for i in range(21)]
\tprof = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t        'temp1': [-1.0] * 21,
\t        'timeindex': [0, 8, 16, 18, 0, 0, 20, 0],
\t        'roastisodate': 'not-a-date',
\t        'roasttime': '08:00:00'}
\ttry:
\t    doc, _pts, _pr = A.profile_to_batch(prof, 9964)
\t    out['import_raised'] = False
\t    out['import_start'] = doc.get('roastStart')
\texcept:
\t    out['import_raised'] = True
\td = {'totalSec': 600, 'dropTempF': 415.0,
\t     'roastDegree': 'Full City',
\t     'phases': {'dryingSec': 240, 'maillardSec': 240,
\t                'developmentSec': 120, 'dtrPct': 20.0},
\t     'events': {
\t         'charge': {'t': 0, 'ts': None, 'tempF': 380.0},
\t         'dryEnd': {'t': 240, 'ts': None, 'tempF': 300.0},
\t         'fcStart': {'t': 480, 'ts': None, 'tempF': 390.0},
\t         'fcEnd': None, 'scStart': None, 'scEnd': None,
\t         'drop': {'t': 600, 'ts': None, 'tempF': 415.0},
\t         'custom': []},
\t     'metadata': {}, 'roastStart': 'not-a-date'}
\ttry:
\t    out['edit_err'] = B._apply_events(
\t        d, {'Ev_fcStart_t': '07:00'})
\t    out['edit_raised'] = False
\texcept:
\t    out['edit_raised'] = True
\tRESULT = out
"""

SNIPPET_IMPORT = """
\timport roastery.artisan as A
\tout = {}
\ttimex = [float(30 * i) for i in range(21)]
\ttemp2 = [350.0 + 3.25 * i for i in range(21)]
\tbase = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t        'temp1': [-1.0] * 21,
\t        'timeindex': [0, 8, 16, 18, 0, 0, 20, 0],
\t        'roastepoch': 1764000000}
\tp1 = dict(base)
\tp1.update({'weight': [-200.0, -170.0, 'g'],
\t           'volume': [-500.0, -600.0, 'ml'],
\t           'moisture_greens': 'nan',
\t           'roastersize': 'inf',
\t           'ambientTemp': -10.0})
\tdoc, _p, _pr = A.profile_to_batch(p1, 9965)
\tm = doc['metadata']
\tout['charge_w'] = m.get('ChargeWeightG')
\tout['out_w'] = m.get('WeightOutG')
\tout['vol_in'] = m.get('VolumeInMl')
\tout['vol_out'] = m.get('VolumeOutMl')
\tout['moist'] = m.get('MoisturePct')
\tout['size'] = m.get('RoasterSizeKg')
\tout['amb'] = m.get('AmbientTempF')
\tp2 = dict(base)
\tp2.update({'specialevents': [1],
\t           'specialeventstype': ['Fan'],
\t           'specialeventsvalue': [11.0]})
\ttry:
\t    doc2, pts2, _pr2 = A.profile_to_batch(p2, 9966)
\t    out['fan_raised'] = False
\t    out['fan_points'] = len(pts2)
\texcept Exception as e:
\t    out['fan_raised'] = 'raised: %s' % e
\tp3 = dict(base)
\tp3.update({'specialevents': [1],
\t           'specialeventstype': ['3'],
\t           'specialeventsvalue': [11.0]})
\ttry:
\t    doc3, pts3, _pr3 = A.profile_to_batch(p3, 9967)
\t    out['str_raised'] = False
\t    out['str_points'] = len(pts3)
\texcept Exception as e:
\t    out['str_raised'] = 'raised: %s' % e
\tRESULT = out
"""

SNIPPET_PARSE = """
\timport roastery.artisan as A
\tout = {}
\tBS = chr(92)
\tdef trial(name, text):
\t    try:
\t        p = A.parse_alog(text)
\t        out[name] = [ord(ch) for ch in p.get('beans')]
\t    except:
\t        import sys
\t        out[name] = 'raised: %s' % (sys.exc_info()[1],)
\ttrial('u', "{'beans': 'Caf" + BS + "u00e9 X" + BS + BS +
\t      "Y', 'timex': [0.0], 'temp2': [350.0]}")
\ttrial('x', "{'beans': '" + BS + "x41" + BS + "x42', "
\t      "'timex': [0.0], 'temp2': [350.0]}")
\ttrial('shield', "{'beans': 'C:" + BS + BS + "temp " +
\t      BS + BS + "u0041 end', 'timex': [0.0], "
\t      "'temp2': [350.0]}")
\ttrial('emoji', "{'beans': '" + BS + "ud83d" + BS +
\t      "ude00', 'timex': [0.0], 'temp2': [350.0]}")
\tRESULT = out
"""

SNIPPET_CSV = """
\timport roastery.batches as B
\tout = {}
\texp = 'Caf' + unichr(0xe9) + ' Ni' + unichr(0xf1) + 'o'
\tmoj = unichr(0xc3)
\tfn, text = B.build_csv_text(9962)
\tout['csv_unicode'] = isinstance(text, unicode)
\tout['csv_name'] = exp in text
\tout['csv_mojibake'] = moj in text
\tfn2, html = B.build_summary_html(9962)
\tout['html_unicode'] = isinstance(html, unicode)
\tout['html_name'] = exp in html
\tout['html_mojibake'] = moj in html
\tRESULT = out
"""


def _rec_int_to_float(d):
    if isinstance(d, bool):
        return 1.0 if d else 0.0
    if isinstance(d, int):
        return float(d)
    if isinstance(d, dict):
        return dict((k, _rec_int_to_float(v))
                    for k, v in d.items())
    if isinstance(d, list):
        return [_rec_int_to_float(v) for v in d]
    return d


def _artisan_hash(profile):
    p = dict(profile)
    p.pop('hash', None)
    canon = json.dumps(_rec_int_to_float(p), sort_keys=True,
                       separators=(',', ':'),
                       ensure_ascii=True)
    return hashlib.sha256(canon.encode('utf-8')).hexdigest()


def live_checks():
    stage_fixtures()
    r = run_snippet('alog', SNIPPET_ALOG)
    check('HUNT-162 live: backslash batch export parses',
          r['parse9960'] is True, r['parse9960'])
    check('HUNT-162 live: bean name round trips exactly',
          r['beans9960_ok'] is True, r['beans9960'])
    check('HUNT-162 live: notes backslash sequences round '
          'trip exactly', r['notes9960'] == NOTES_BS,
          r['notes9960'])
    check('HUNT-162 live: stored hash verifies in Jython',
          r['hash9960'] is True, r['hash9960'])
    p = ast.literal_eval(r['text9960'])
    check('HUNT-162 live: stored hash verifies under '
          'Artisan CPython recomputation',
          _artisan_hash(p) == p.get('hash'),
          (_artisan_hash(p), p.get('hash')))
    check('HUNT-162 live: trailing backslash name parses '
          'and round trips', r['parse9961'] is True
          and r['beans9961_ok'] is True,
          (r['parse9961'], r['beans9961']))
    r = run_snippet('nan', SNIPPET_NAN)
    check('HUNT-163 live: nan drop temp rejected with '
          'the band error', r['err_drop'] is not None
          and 'between 0 and 700' in r['err_drop'],
          r['err_drop'])
    check('HUNT-163 live: nan dry end temp rejected, '
          'event kept', r['err_dry'] is not None
          and r['dry_kept'] == {'t': 240, 'ts': None,
                                'tempF': 300.0}, r)
    check('HUNT-163 live: inf drop temp rejected',
          r['err_inf'] is not None, r['err_inf'])
    check('HUNT-163 live: degree blank for non-finite, '
          'normal for 415', r['deg_nan'] == ''
          and r['deg_inf'] == ''
          and r['deg_ok'] == 'Full City', r)
    check('HUNT-163 live: form keeps stored values on '
          'non-finite', r['form_moist'] == 12.0
          and r['form_weight'] == 200.0, r)
    check('HUNT-163 live: loss math fabricates nothing '
          'from NaN moisture', 'moistureLossPct'
          not in r['loss_keys']
          and 'organicLossPct' not in r['loss_keys'],
          r['loss_keys'])
    check('HUNT-163 live: config clamp zeroes non-finite, '
          'keeps honest negatives', r['clamp_moist'] == 0.0
          and r['clamp_weight'] == 0.0
          and r['clamp_temp'] == -10.0, r)
    check('HUNT-163 live: import _num reads non-finite '
          'as the default', r['num_nan'] == 0.0
          and r['num_inf'] == 0.0
          and r['num_ok'] == 2.5, r)
    r = run_snippet('submitnan', SNIPPET_SUBMIT_NAN)
    check('HUNT-163 live: real submit rejects nan with a '
          'visible note, batch unchanged',
          r['note'] is not None
          and 'between 0 and 700' in r['note']
          and r['drop_temp'] == 415.0
          and r['doc_drop_f'] == 415.0
          and r['degree'] == 'Full City', r)
    r = run_snippet('dates', SNIPPET_DATES)
    check('HUNT-164 live: malformed roastisodate imports '
          'with no roast date', r['import_raised'] is False
          and r['import_start'] is None, r)
    check('HUNT-164 live: malformed stored roastStart '
          'does not crash the editor recompute',
          r['edit_raised'] is False
          and r['edit_err'] is None, r)
    r = run_snippet('import', SNIPPET_IMPORT)
    check('HUNT-166 live: negative weight and volume '
          'import clamped to 0', r['charge_w'] == 0.0
          and r['out_w'] == 0.0 and r['vol_in'] == 0.0
          and r['vol_out'] == 0.0, r)
    check('HUNT-163/166 live: non-finite import metadata '
          'reads 0, honest negative temp kept',
          r['moist'] == 0.0 and r['size'] == 0.0
          and r['amb'] == -10.0, r)
    check('HUNT-167 live: name typed slider event no '
          'longer rejects the import',
          r['fan_raised'] is False
          and r['fan_points'] > 0, r['fan_raised'])
    check('HUNT-167 live: numeric string type still '
          'imports', r['str_raised'] is False
          and r['str_points'] > 0, r['str_raised'])
    r = run_snippet('parse', SNIPPET_PARSE)
    check('HUNT-169 live: unicode escape parses to the '
          'character', r['u'] == [67, 97, 102, 233,
                                  32, 88, 92, 89], r)
    check('HUNT-169 live: hex escape parses', r['x']
          == [65, 66], r)
    check('HUNT-169 live: escaped backslash still shields '
          'data text', r['shield'] == [
              67, 58, 92, 116, 101, 109, 112, 32, 92, 117,
              48, 48, 52, 49, 32, 101, 110, 100], r)
    check('HUNT-169 live: surrogate pair parses to the '
          'astral character', r['emoji']
          == [128512], r)
    r = run_snippet('csv', SNIPPET_CSV)
    check('HUNT-165 live: CSV text is unicode, name '
          'intact, no mojibake', r['csv_unicode']
          and r['csv_name'] and not r['csv_mojibake'], r)
    check('HUNT-165 live: summary HTML is unicode, name '
          'intact, no mojibake', r['html_unicode']
          and r['html_name'] and not r['html_mojibake'], r)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (9960, 9961, 9962, 9963)')


NOTE_JS = """() => {
  const grab = t => [...document.querySelectorAll('body *')]
    .filter(e => e.children.length === 0
      && (e.innerText || '').includes(t))
    .map(e => { const r = e.getBoundingClientRect();
      return {text: (e.innerText || '').trim().slice(0, 60),
        x: Math.round(r.left), y: Math.round(r.top),
        w: Math.round(r.width), h: Math.round(r.height),
        sh: e.scrollHeight, ch: e.clientHeight}; });
  const notes = grab('Sound is visual only');
  let card = null;
  if (notes.length) {
    const title = grab('BACKGROUND PLAYBACK')[0];
    let el = document.querySelectorAll('body *');
    el = [...el].filter(e => e.children.length === 0
      && (e.innerText || '').includes(
        'Sound is visual only'))[0];
    let p = el;
    while (p && title) {
      const r = p.getBoundingClientRect();
      if (r.left <= title.x && r.top <= title.y
          && r.right >= title.x + title.w
          && r.bottom >= title.y + title.h) {
        card = {x: Math.round(r.left),
                y: Math.round(r.top),
                w: Math.round(r.width),
                h: Math.round(r.height)};
        break;
      }
      p = p.parentElement;
    }
  }
  return {note: notes, beep: grab('BEEP WITH PROMPTS'),
          cap: grab('SOUND NOTE'),
          next: grab('EVENT SUGGESTIONS'), card};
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
    with sync_playwright() as pw:
        for width, theme in ((360, 'Dark'), (360, 'Light'),
                             (1280, 'Dark')):
            P.write_tags([(TM, theme)])
            browser = R5.launch(pw)
            ctx = browser.new_context(
                viewport={'width': width, 'height': 800},
                timezone_id='America/Denver')
            page = R5.open_page(ctx, '/settings')
            try:
                page.evaluate("""() => {
                  const e = [...document
                    .querySelectorAll('*')]
                    .find(x => x.children.length === 0
                      && (x.innerText || '').includes(
                        'SOUND NOTE'));
                  if (e) e.scrollIntoView(
                    {block: 'center'}); }""")
                page.wait_for_timeout(1500)
                info = page.evaluate(NOTE_JS)
                tag = '%d %s' % (width, theme)
                note = info['note'][0] if info['note'] \
                    else None
                check('HUNT-168 live %s: note present, '
                      'height reserved' % tag,
                      note is not None
                      and note['h'] >= (30 if width == 360
                                        else 12), info)
                check('HUNT-168 live %s: no overlap with '
                      'the captions or the next section'
                      % tag,
                      _overlap(info['note'], info['beep'])
                      == 0
                      and _overlap(info['note'],
                                   info['cap']) == 0
                      and _overlap(info['note'],
                                   info['next']) == 0, info)
                check('HUNT-168 live %s: note not clipped '
                      'by its card' % tag,
                      note is not None
                      and info['card'] is not None
                      and note['y'] + note['h']
                      <= info['card']['y']
                      + info['card']['h'] + 2
                      and note['sh'] <= note['ch'] + 1,
                      info)
                page.screenshot(
                    path=os.path.join(
                        SHOTS,
                        'r22-soundnote-%d-%s.png'
                        % (width, theme.lower())),
                    timeout=60000)
            finally:
                browser.close()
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
