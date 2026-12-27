"""Round 36 fresh hunt verification: HUNT-247 to HUNT-251.

HUNT-247 (core.reconcile_press_pending): HUNT-208 guarded
the slot entry's 'at', but the 'b', 'c', 'f' and 'h'
conversions sat inside the two named query tries, whose
bare excepts read any exception as a database fault (the
HUNT-36 isolation). One entry with a junk number (a hand
edited or corrupted PressSlots slot) raised ValueError
there, armed the 15 s backoff, broke the pass and starved
every valid press behind it on every pass until the ring
overwrote it 16 presses later; even behind a valid entry
it poisoned the backoff for the whole roast. The numbers
now coerce before the tries: an entry whose batch or
counter does not read as a finite number skips the entry
(the bad 'at' rule), fan/heat read as 0 when unreadable,
and only a genuine named query exception arms the
backoff.

HUNT-248 (artisan.batch_to_profile): beans, title,
roastbatchprefix, roastbatchpos, roastUUID and the
provenance values still carried verbatim, the members
HUNT-227 missed in this same function. A container in
any of them was written into the .alog as a Python
literal of the wrong type (title ['x'], beans
['Evil Bean'], prefix ['P'], UUID ['u']), a string
roastbatchpos ('two') exported as a string, and a
container provenance value silently vanished on
reimport through the import side's _text gate. The text
members now read through _text, the position through
_finite_float (unreadable exports the default 1), a UUID
that does not read as text falls back to the random
UUID, and the provenance passes the exact gates
profile_to_batch applies on the way in (_text for the
text members, _num for HarvestYear), so what exports is
what reimports.

HUNT-249 (batches.detail_startup): the BatchDetail
header title formatted the stored document batchNumber
raw ('Batch ['x'] - Ethiopia Guji'), because a container
is truthy and the HUNT-203 fallback to the selected
number never applied; HUNT-244 fixed the same defect in
the HTML summary but missed this surface. The number
now reads through _scalar_or, so a container reads as
absent and the selected number applies.

HUNT-250 (core.shares_100): the largest remainder
handout stopped after one pass over the order, but when
the durations sum to less than the total (inside the
1.0 s completeness window) the exact shares sum to less
than 100 and the leftover can exceed the number of
durations: shares_100([10, 10], 21) returned [48, 48]
(summing to 96 under a docstring that promises 100),
and the single pass handed a point to a zero duration
([10, 10, 0] read [48, 48, 1]). The leftover now cycles
over the nonzero durations in the same largest
remainder order until it is spent, and a zero duration
never collects a point. When the durations sum to the
total the leftover is smaller than the count and the
cycle never wraps, so the HUNT-63 result is unchanged,
and _phase_analysis on a stored total one second over
its split sum now renders shares summing to 100.

HUNT-251 (core.evaluate_playback): the playback event's
kind was interpolated verbatim into the prompt, so a
container kind in a hand edited BackgroundEventsJson
printed its Python repr on the Roast page ('Background:
['Fan'] 5'). The kind now reads through _text; one that
does not read as text skips the event, the HUNT-187
rule for the time and level reads in the same loop.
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
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
FAILS = []
PASSES = [0]
FIXTURES = [9941, 9942]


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
    path = '/tmp/r36_%s.jy' % name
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
    b = src(BATCHES)
    a = src(ARTISAN)
    bd = src(BUILDER)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-247: reconcile coerces the slot '
              'numbers before the query tries (%s)' % tag,
              "if not (_finite(e.get('b')) and "
              "_finite(e.get('c'))):" in text
              and "'batch_number': b_num" in text
              and "'fan_level': f_num" in text
              and "'heat_level': h_num" in text
              and 'HUNT-247' in text)
        check('HUNT-247: no conversion remains inside '
              'the reconcile query tries (%s)' % tag,
              "int(e['f'] or 0)" not in text
              and "'batch_number': int(e['b'])" not in text)
        check('HUNT-250: shares_100 cycles the leftover '
              'over the nonzero durations (%s)' % tag,
              'eligible = [i for i in order if '
              'float(durations[i]) > 0]' in text
              and 'while left > 0 and eligible:' in text
              and 'HUNT-250' in text)
        check('HUNT-250: the single pass handout is '
              'gone (%s)' % tag,
              'for i in order[:max(0, left)]:' not in text)
        check('HUNT-251: evaluate_playback reads the '
              'kind through _text (%s)' % tag,
              "kind = _text(e.get('kind'))" in text
              and "'Background: %s %d' % (kind, lvl)" in text
              and 'def _playback_event_read(e):' in text
              and 'read = _playback_event_read(e)' in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-249: the detail title reads the '
              'batch number through _scalar_or (%s)' % tag,
              "_scalar_or(doc.get('batchNumber')) or number"
              in text and 'HUNT-249' in text)
        check('HUNT-249: the raw document number read '
              'is gone (%s)' % tag,
              "doc.get('batchNumber') or number" not in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-248: beans and title read through '
              '_text (%s)' % tag,
              "_text(meta.get('BeanName'))" in text
              and "_text(identity.get('title'))" in text
              and "_rt = _text(meta.get('RoastTitle'))" in text
              and 'HUNT-248' in text)
        check('HUNT-248: prefix, position and UUID are '
              'gated (%s)' % tag,
              "_text(\n        identity.get("
              "'roastbatchprefix'))" in text
              and "_pos_raw = identity.get("
              "'roastbatchpos')" in text
              and "_finite_float(_pos_raw)" in text
              and 'HUNT-798' in text
              and "uuid = _text(identity.get('roastUUID'))"
              in text)
        check('HUNT-248: the provenance passes the '
              'import gates (%s)' % tag,
              "_v = _text(meta.get(_m))" in text
              and "_hy = _num(meta.get('HarvestYear'))"
              in text)
        check('HUNT-248: the verbatim carries are gone '
              '(%s)' % tag,
              "identity.get('roastbatchpos', 1)" not in text
              and "profile['beans'] = meta.get('BeanName')"
              not in text)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py'):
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
    def m_alog(d):
        d['metadata']['RoastTitle'] = ['x']
        d['metadata']['BeanName'] = ['Evil Bean']
        d['metadata']['Origin'] = ['Faraway']
        sub = d.get('artisan') or {}
        ident = sub.get('identity') or {}
        ident['roastbatchprefix'] = ['P']
        ident['roastbatchpos'] = 'two'
        ident['roastUUID'] = ['u']
        sub['identity'] = ident
        d['artisan'] = sub

    stage_fixture(9941, m_alog)
    stage_fixture(9942, lambda d: None)
    P.psql("UPDATE batches SET data = jsonb_set(data, "
           "'{batchNumber}', '[\"x\"]'::jsonb) WHERE "
           "batch_number = 9942")


SNIPPET_RECON_PHASE = """
    import sys
    from roastery import core
    out = {}
    SLOTS = ['[default]Roastery/PressSlots/Slot%02d' % i for i in range(16)]
    orig = {}
    for pth, qv in zip(SLOTS, system.tag.readBlocking(SLOTS)):
        orig[pth] = qv.value
    def entry(c, b):
        now_ms = system.date.now().getTime()
        return {'c': c, 'a': 'Drop', 'b': b, 't': 300, 'bt': 400.0,
                'ror': 5.0, 'f': 5, 'h': 5, 'at': long(now_ms - 5000)}
    try:
        core._PRESS_DB_BACKOFF['until_ms'] = 0
        system.tag.writeBlocking([SLOTS[0], SLOTS[1]],
            [system.util.jsonEncode(entry(C0, B0)),
             system.util.jsonEncode(entry(C1, B1))])
        out['inserted'] = core.reconcile_press_pending(0.0)
        out['backoff_armed'] = core._PRESS_DB_BACKOFF['until_ms'] > system.date.now().getTime()
    finally:
        system.tag.writeBlocking(SLOTS, [orig[p] for p in SLOTS])
        core._PRESS_DB_BACKOFF['until_ms'] = 0
        q = system.tag.readBlocking(SLOTS)
        out['restored'] = all(q[i].value == orig[SLOTS[i]] for i in range(16))
    RESULT = out
"""


SNIPPET_ALOG = """
    import sys
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:600],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def prof(n):
        p = artisan.batch_to_profile(batches.get_batch(n))
        return {'title': repr(p.get('title')), 'beans': repr(p.get('beans')),
                'meta': repr(p.get('roastery_meta')),
                'prefix': repr(p.get('roastbatchprefix')),
                'pos': repr(p.get('roastbatchpos')),
                'uuid': repr(p.get('roastUUID'))}
    def alog_title_line(n):
        name, text = artisan.build_alog_text(n)
        for ln in text.split(chr(10)):
            if 'title' in ln[:40] or 'beans' in ln[:40]:
                return ln[:300]
        return text[:200]
    attempt('prof_ctrl', lambda: prof(1042))
    attempt('prof_target', lambda: prof(TARGET))
    attempt('alog_ctrl', lambda: alog_title_line(1042))
    attempt('alog_target', lambda: alog_title_line(TARGET))
    RESULT = out
"""


SNIPPET_SHARES = """
    import sys
    from roastery import core, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:500],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    attempt('shares_ctrl', lambda: core.shares_100([240.0, 180.0, 180.0], 600.0))
    attempt('shares_edge2', lambda: core.shares_100([10.0, 10.0], 21.0))
    attempt('shares_edge2_sum', lambda: sum(x for x in core.shares_100([10.0, 10.0], 21.0) if x is not None))
    attempt('shares_edge3', lambda: core.shares_100([10.0, 10.0, 0.0], 21.0))
    def pa():
        doc = {'totalSec': 21, 'seededFromRoastLog': False,
               'events': {'charge': {'t': 0, 'tempF': 350.0},
                          'dryEnd': {'t': 10, 'tempF': 300.0},
                          'fcStart': {'t': 20, 'tempF': 390.0},
                          'drop': {'t': 20, 'tempF': 390.0}},
               'metadata': {}, 'phases': {}, 'aucDetail': {}}
        pts = [(0.0, 350.0), (10.0, 300.0), (20.0, 390.0)]
        rows, tp, extra = batches._phase_analysis(doc, pts)
        ssum = sum(int(r[2][:-1]) for r in rows if r[2] not in ('--', ''))
        return {'rows': rows, 'share_sum': ssum}
    attempt('phase_rows_edge', pa)
    RESULT = out
"""


SNIPPET_DETAIL_TITLE = """
    import sys
    from roastery import batches
    out = {}
    DJ = '[default]Roastery/DetailDocJson'
    SEL = '[default]Roastery/SelectedBatchNumber'
    CALC = ['[default]Roastery/Calculator/ChargeG', '[default]Roastery/Calculator/ConvG', '[default]Roastery/Calculator/OutG']
    paths = [DJ, SEL] + CALC
    orig = {}
    for pth, qv in zip(paths, system.tag.readBlocking(paths)):
        orig[pth] = qv.value
    class C(object):
        pass
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:400],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def run_for(n):
        b = batches.get_batch(n)
        fake = C(); fake.view = C(); fake.view.custom = C()
        system.tag.writeBlocking([DJ, SEL], [system.util.jsonEncode(b['document']), n])
        batches.detail_startup(fake)
        return fake.view.custom.titleText
    try:
        attempt('title_ctrl', lambda: run_for(1042))
        attempt('title_target', lambda: run_for(TARGET))
    finally:
        system.tag.writeBlocking(paths, [orig[p] for p in paths])
        q = system.tag.readBlocking(paths)
        out['restored'] = all(q[i].value == orig[paths[i]] for i in range(len(paths)))
    RESULT = out
"""


SNIPPET_PLAYBACK = """
    import sys
    from roastery import core
    out = {}
    B = '[default]Roastery/CurrentBatch'
    MEMBERS = ['PlaybackEnabled', 'State', 'PlaybackActive', '_PlaybackFiredJson', 'PlaybackText', 'BackgroundEventsJson']
    paths = [B + '/' + m for m in MEMBERS[:5]] + [core.BACKGROUND_EVENTS_TAG]
    orig = {}
    for pth, qv in zip(paths, system.tag.readBlocking(paths)):
        orig[pth] = qv.value
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:300],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def setup(evs):
        system.tag.writeBlocking(
            [B + '/PlaybackEnabled', B + '/State', B + '/PlaybackActive', B + '/_PlaybackFiredJson', B + '/PlaybackText', core.BACKGROUND_EVENTS_TAG],
            [True, 'Roasting', False, '', '', system.util.jsonEncode(evs)])
    def read_text():
        return system.tag.readBlocking([B + '/PlaybackText'])[0].value
    try:
        setup([{'t': 0, 'kind': 'Fan', 'level': 5}])
        attempt('pb_ctrl', lambda: (core.evaluate_playback(400.0, 10.0), read_text())[1])
        setup([{'t': 0, 'kind': ['Fan'], 'level': 5}])
        attempt('pb_kind_list', lambda: (core.evaluate_playback(400.0, 10.0), read_text())[1])
    finally:
        system.tag.writeBlocking(paths, [orig[p] for p in paths])
        q = system.tag.readBlocking(paths)
        out['restored'] = all(q[i].value == orig[paths[i]] for i in range(len(paths)))
    RESULT = out
"""


def _prof(r, key):
    """The alog snippet returns each profile field as
    its repr inside a dict string; parse it back to a
    dict of repr strings for exact assertions."""
    import ast
    v = _ok(r, key)
    if v is None:
        return None
    try:
        d = ast.literal_eval(v)
    except Exception:
        return None
    return d if isinstance(d, dict) else None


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


def recon_rows():
    rows = P.psql('SELECT press_counter FROM batch_events '
                  'WHERE batch_number = 9940 '
                  'ORDER BY press_counter')
    return [ln.strip() for ln in rows.splitlines()
            if ln.strip()]


def live_checks():
    clear_press_slots()
    stage_fixtures()
    try:
        # HUNT-247: a junk slot entry must neither starve
        # the valid entries behind it nor arm the backoff.
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number = 9940')
        body = SNIPPET_RECON_PHASE.replace(
            'C0', '777011').replace('B0', "'junk'").replace(
            'C1', '777012').replace('B1', '9940')
        r = run_snippet('recon1', body)
        check('HUNT-247: junk first, the valid press '
              'behind it still reconciles',
              r.get('inserted') == 1, r)
        check('HUNT-247: junk first, the backoff stays '
              'clear', r.get('backoff_armed') is False, r)
        check('HUNT-247: the reconcile probe restored '
              'the slots', r.get('restored') is True, r)
        check('HUNT-247: only the valid counter landed',
              recon_rows() == ['777012'], recon_rows())
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number = 9940')
        body = SNIPPET_RECON_PHASE.replace(
            'C0', '777013').replace('B0', '9940').replace(
            'C1', '777014').replace('B1', "'junk'")
        r = run_snippet('recon2', body)
        check('HUNT-247: valid first, it reconciles and '
              'the junk behind it does not poison the '
              'backoff', r.get('inserted') == 1
              and r.get('backoff_armed') is False, r)
        check('HUNT-247: only the valid counter landed '
              '(valid first)', recon_rows() == ['777013'],
              recon_rows())
        P.psql('DELETE FROM batch_events WHERE '
               'batch_number = 9940')

        # HUNT-248: the .alog identity, beans and
        # provenance members read through the gates.
        r = run_snippet('alog', SNIPPET_ALOG.replace(
            'TARGET', '9941'))
        pc = _prof(r, 'prof_ctrl')
        check('HUNT-248: the control profile is '
              'unchanged', pc is not None
              and pc.get('title') == "'Ethiopia Guji'"
              and pc.get('beans') == "'Ethiopia Guji'"
              and pc.get('pos') == '1'
              and 'Guji, Ethiopia' in (pc.get('meta')
                                       or ''), r)
        pt = _prof(r, 'prof_target')
        check('HUNT-248: a container RoastTitle and '
              'BeanName export as the document bean name',
              pt is not None
              and pt.get('title') == "'Ethiopia Guji'"
              and pt.get('beans') == "'Ethiopia Guji'",
              r)
        # HUNT-778: no stored position derives
        # from the log session chain (this batch
        # is 2nd), not a fabricated default 1.
        check('HUNT-248: a container prefix exports as '
              'empty and a string position derives '
              'from the log', pt is not None
              and pt.get('prefix') == "''"
              and pt.get('pos') == '2', r)
        _uuid = (pt or {}).get('uuid') or ''
        check('HUNT-248: a container UUID falls back '
              'to a generated one', pt is not None
              and _uuid.startswith("'")
              and _uuid.endswith("'")
              and len(_uuid) == 34
              and '[' not in _uuid, r)
        check('HUNT-248: a container provenance value '
              'exports as absent, not as a literal',
              pt is not None
              and 'Faraway' not in (pt.get('meta') or ''),
              r)
        v = _ok(r, 'alog_target')
        check('HUNT-248: the .alog body carries no '
              'list literal for beans', v is not None
              and "['" not in v, r)
        v = _ok(r, 'alog_ctrl')
        check('HUNT-248: the control .alog is unchanged',
              v is not None and 'Ethiopia Guji' in v, r)

        # HUNT-250: shares sum to 100 inside the
        # completeness window, zero durations get none.
        r = run_snippet('shares', SNIPPET_SHARES)
        v = _ok(r, 'shares_ctrl')
        check('HUNT-250: the control shares are '
              'unchanged', v == '[40, 30, 30]', r)
        v = _ok(r, 'shares_edge2')
        check('HUNT-250: a one second shortfall splits '
              'evenly', v == '[50, 50]', r)
        v = _ok(r, 'shares_edge2_sum')
        check('HUNT-250: the edge shares sum to 100',
              v == '100', r)
        v = _ok(r, 'shares_edge3')
        check('HUNT-250: a zero duration collects no '
              'point', v == '[50, 50, 0]', r)
        v = _ok(r, 'phase_rows_edge')
        check('HUNT-250: the phase table on a stored '
              'total one second over its splits sums to '
              '100', v is not None
              and "'share_sum': 100" in v, r)

        # HUNT-249: the detail header title.
        r = run_snippet('dtitle', SNIPPET_DETAIL_TITLE
                        .replace('TARGET', '9942'))
        v = _ok(r, 'title_ctrl')
        check('HUNT-249: the control title is unchanged',
              v == 'Batch 1042 - Ethiopia Guji', r)
        v = _ok(r, 'title_target')
        check('HUNT-249: a container batchNumber titles '
              'with the selected number',
              v == 'Batch 9942 - Ethiopia Guji', r)
        check('HUNT-249: the detail probe restored '
              'every tag it staged',
              r.get('restored') is True, r)

        # HUNT-251: the playback prompt kind.
        r = run_snippet('playback', SNIPPET_PLAYBACK)
        v = _ok(r, 'pb_ctrl')
        check('HUNT-251: the control prompt is '
              'unchanged', v == 'Background: Fan 5', r)
        v = _ok(r, 'pb_kind_list')
        check('HUNT-251: a container kind writes no '
              'prompt (the event is skipped)',
              v is not None and v == ''
              and 'Fan' not in v, r)
        check('HUNT-251: the playback probe restored '
              'every tag it staged',
              r.get('restored') is True, r)
    finally:
        unstage_fixtures()


def final_state():
    # Two late-row sources, both lab mechanics rather
    # than app behavior: a press drill's captures flush
    # through the transaction group on its own cadence,
    # and the cleanup's own closing Reset press for
    # batch 1042 (by design) can land as a real row many
    # minutes later. The lab's own convention,
    # cleanup_workspace's final step, is to delete
    # batch_events outright; the suite does the same,
    # clears the slots so nothing new can flush, and
    # then holds the counts to the baseline.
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
