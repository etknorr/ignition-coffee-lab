"""Round 37 fresh hunt verification: HUNT-252 to HUNT-255.

HUNT-252 (artisan.stage_background_upload and
batches.set_background): the ghost drop time came from
the document totalSec, but for a profile or batch with
no DROP stamp totalSec is the LAST SAMPLE time, so a
drop-less ghost staged a fabricated 'Background: Drop
now' playback event at its final sample and wrote the
phantom drop to BackgroundDropSec, which detail_startup
trusts for the drop-aligned similarity score, while the
phase staging from the same document staged no drop.
The ghost drop is now the stamped drop event or
nothing (-1) on both routes.

HUNT-253 (artisan._computed_for._auc_int): the export
computed block's AUCs integrated the segment window
[timex[a], timex[b]], but Artisan's ts(start, end) sums
calcAUC(i) for i in range(start, end), the segments
ENDING at i, so its window is [timex[a-1], timex[b-1]].
Every exported AUC ran high by the end segment minus
the begin segment (506 against Artisan's 501 on the
hunter's probe curve). The helper now sums Artisan's
segments. The HUNT-62 exact integral settlement covers
the live and document AUCs, not this Artisan facing
cache, whose HUNT-91 note promises Artisan exactly.

HUNT-254 (batches._detail_reference_lines and
stage_detail): the custom event chart label built the
name with raw str(), the member HUNT-224 fixed in
detail_startup and the summary via _text; a container
name printed its Python repr on both detail charts.
The name now reads through _text with the 'CUSTOM'
fallback at both sites.

HUNT-255 (core.evaluate_alarms and evaluate_playback):
the Message latch set and the playback fired set stored
list POSITIONS. Deleting or inserting a definition
before a latched one mid-roast shifted its index: the
latched alarm latched again (a duplicate
AlarmMessageSeq toast) and the stale index could
resurrect a different alarm's message in the Complete
branch; restaging a ghost mid-roast did the same to
playback prompts. Both sets now store identity keys
(a signature of the definition's coerced fields, the
event's coerced t/kind/level triple), read through
_fired_keys, which resolves legacy numeric entries
against the current list and drops junk per entry.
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
FIXTURES = [9943, 9944]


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
    path = '/tmp/r37_%s.jy' % name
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
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-252: the upload route derives the '
              'ghost drop from the stamped drop event (%s)'
              % tag,
              '_drop_t = _finite_float(' in text
              and 'drop_sec = _drop_t if _drop_t is not '
              'None' in text
              and '0 <= _drop_t <= 7200' in text
              and 'HUNT-252' in text)
        check('HUNT-252: the totalSec drop read is gone '
              'from the upload route (%s)' % tag,
              "float(doc.get('totalSec') or -1)" not in text)
        check('HUNT-253: _auc_int sums the segments '
              'ending at each index (%s)' % tag,
              'for i in range(a, min(b, len(temp2))):'
              in text and 'j = i - 1' in text
              and 'HUNT-253' in text)
        check('HUNT-253: the shifted window is gone (%s)'
              % tag,
              'range(a, min(b, len(temp2) - 1))' not in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-252: the saved batch route has no '
              'totalSec drop fallback (%s)' % tag,
              "drop_sec = float(batch['document']"
              "['totalSec'])" not in text
              and 'HUNT-252' in text)
        # HUNT-907 pin move: one shared annotated
        # builder feeds both detail charts, so the
        # _text site count is one, covering both.
        check('HUNT-254: the custom name reads through '
              '_text at the shared label site (%s)' % tag,
              text.count("(_text(c.get('name'))") >= 1
              and 'HUNT-254' in text
              and '_detail_annotated_evs' in text)
        check('HUNT-254: the raw str() name build is '
              'gone (%s)' % tag,
              "str(c.get('name')" not in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-255: the identity key helpers exist '
              '(%s)' % tag,
              'def _alarm_key(a):' in text
              and 'def _playback_key(e):' in text
              and 'def _fired_keys(raw, items, keyfn):'
              in text and 'HUNT-255' in text)
        check('HUNT-255: the latch stores keys, not '
              'positions (%s)' % tag,
              'fired.append(keys[i])' in text
              and 'keys[i] in fired' in text
              and '_alarm_key(a) in fired' in text
              and 'fired.append(_playback_key(e))' in text)
        check('HUNT-255: the positional latch reads are '
              'gone (%s)' % tag,
              'i not in fired' not in text
              and 'fired.append(i)' not in text
              and 'and i in fired' not in text)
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
    def m_custom(d):
        d['events']['custom'] = [
            {'name': ['X'], 't': 100, 'tempF': 300.0}]

    def m_nodrop(d):
        d['events']['drop'] = None

    stage_fixture(9943, m_custom)
    stage_fixture(9944, m_nodrop)


SNIPPET_GHOST = """
    import sys, java.lang
    from roastery import artisan, batches, core
    out = {}
    BGTAGS = [core.BACKGROUND_JSON, batches.BACKGROUND_LABEL, core.BACKGROUND_DROP_TAG, core.BACKGROUND_EVENTS_TAG, '[default]Roastery/CurrentBatch/BgPhaseDrySec', '[default]Roastery/CurrentBatch/BgPhaseFcSec', '[default]Roastery/CurrentBatch/BgPhaseDropSec']
    orig = {}
    for pth, qv in zip(BGTAGS, system.tag.readBlocking(BGTAGS)):
        orig[pth] = qv.value
    class C(object):
        pass
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:400],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def read_bg():
        q = system.tag.readBlocking([core.BACKGROUND_DROP_TAG, core.BACKGROUND_EVENTS_TAG])
        evs = system.util.jsonDecode(q[1].value) if q[1].value else []
        return {'drop_tag': q[0].value, 'kinds': ','.join([e.get('kind') for e in evs]), 'drop_ts': ','.join(['%s' % e.get('t') for e in evs if e.get('kind') == 'Drop'])}
    def stage_upload(n):
        name, text = artisan.build_alog_text(n)
        f = C(); f.name = name
        f.getBytes = lambda: java.lang.String(text).getBytes('UTF-8')
        ev = C(); ev.file = f
        s = C(); s.view = C(); s.view.custom = C()
        artisan.stage_background_upload(s, ev)
        return read_bg()
    def stage_saved(n):
        s = C(); s.view = C(); s.view.custom = C()
        s.view.custom.selBatchNumber = n
        try:
            batches.set_background(s)
        except:
            pass
        return read_bg()
    try:
        attempt('up_dropless', lambda: stage_upload(9944))
        attempt('up_ctrl', lambda: stage_upload(1042))
        attempt('saved_dropless', lambda: stage_saved(9944))
        attempt('saved_ctrl', lambda: stage_saved(1042))
        doc = batches.get_batch(1042)['document']
        out['ctrl_drop_t'] = doc['events']['drop']['t']
    finally:
        system.tag.writeBlocking(BGTAGS, [orig[p] for p in BGTAGS])
        q = system.tag.readBlocking(BGTAGS)
        out['restored'] = all(q[i].value == orig[BGTAGS[i]] for i in range(len(BGTAGS)))
    RESULT = out
"""


SNIPPET_AUC = """
    import sys
    from roastery import artisan
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:500],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    n = 200
    timex = [i * 3.0 for i in range(n)]
    def bt(i):
        if i <= 30:
            return 380.0 - 210.0 * i / 30.0
        if i <= 90:
            return 170.0 + 130.0 * (i - 30) / 60.0
        if i <= 150:
            return 300.0 + 85.0 * (i - 90) / 60.0
        if i <= 195:
            return 385.0 + 25.0 * (i - 150) / 45.0
        return 410.0
    temp2 = [bt(i) for i in range(n)]
    temp1 = [t + 25.0 for t in temp2]
    ti = [0, 90, 150, 0, 0, 0, 195, 0]
    doc = {'aucDetail': {'begin': 'TP', 'baseF': 212.0, 'fromEvent': False}, 'metadata': {}}
    BASE_C = (212.0 - 32.0) * 5.0 / 9.0
    def calc_auc(i):
        if i <= 0 or i >= len(timex):
            return 0.0
        if temp2[i] == -1 or temp2[i - 1] == -1:
            return 0.0
        dt = timex[i] - timex[i - 1]
        t1 = (temp2[i] - 32.0) * 5.0 / 9.0
        t2 = (temp2[i - 1] - 32.0) * 5.0 / 9.0
        if t1 > 500:
            t1 = 0.0
        if t2 > 500:
            t2 = 0.0
        ta = (max(0.0, t1) + max(0.0, t2)) / 2.0
        return max(0.0, ta - BASE_C) * dt
    def ts(a, b):
        ed = min(len(timex), b)
        return int(round(sum(calc_auc(i) for i in range(a, ed)) / 60.0))
    def old_int(a, b):
        tot = 0.0
        for i in range(a, min(b, len(temp2) - 1)):
            avg = (temp2[i] + temp2[i + 1]) / 2.0 - 212.0
            if avg > 0:
                tot += avg * (timex[i + 1] - timex[i]) / 60.0
        return int(round(tot * 5.0 / 9.0))
    def run():
        c = artisan._computed_for({}, timex, temp1, temp2, ti, 'F', doc)
        return {'AUC': c.get('AUC'), 'dry': c.get('dry_phase_AUC'), 'mid': c.get('mid_phase_AUC'), 'fin': c.get('finish_phase_AUC'), 'tot': c.get('total_ts_BT'), 'exp_AUC': ts(30, 195), 'exp_dry': ts(0, 90), 'exp_mid': ts(90, 150), 'exp_fin': ts(150, 195), 'exp_tot': ts(0, 195), 'old_AUC': old_int(30, 195)}
    attempt('auc', run)
    RESULT = out
"""


SNIPPET_DETAIL = """
    import sys
    from roastery import batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:700],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def labels(n):
        batches.stage_detail(n)
        items = batches.detail_reference_lines()
        return [it.get('label') for it in items]
    try:
        attempt('labels_target', lambda: labels(9943))
        attempt('labels_ctrl', lambda: labels(1042))
    finally:
        batches.stage_detail(1042)
    RESULT = out
"""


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
            out[label] = 'ok: %s' % (unicode(r)[:400],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    def adef(name, value, msg):
        return {'name': name, 'enabled': True, 'guard': 'None', 'offsetSec': 0, 'source': 'Time', 'cond': '>=', 'value': value, 'message': msg, 'action': 'Message'}
    A = adef('A', 999999, 'A msg')
    Bd = adef('B', 10, 'B msg')
    def setup(defs, state, fired, seq):
        now_ms = system.date.now().getTime()
        system.tag.writeBlocking(
            [B + '/AlarmDefsJson', B + '/State', B + '/StartTime', B + '/_AlarmFiredJson', B + '/AlarmMessageSeq'],
            [system.util.jsonEncode(defs), state, java.util.Date(long(now_ms - 600000)), fired, seq])
    def read_state():
        q = system.tag.readBlocking([B + '/AlarmText', B + '/AlarmMessageSeq', B + '/_AlarmFiredJson'])
        f = q[2].value or ''
        return {'text': q[0].value, 'seq': q[1].value, 'fired': f, 'fired_is_key': f.startswith('["')}
    def phase_latch():
        setup([A, Bd], 'Roasting', '', 0)
        core.evaluate_alarms()
        return read_state()
    def phase_delete():
        system.tag.writeBlocking([B + '/AlarmDefsJson'], [system.util.jsonEncode([Bd])])
        core.evaluate_alarms()
        return read_state()
    def phase_complete():
        system.tag.writeBlocking([B + '/State'], ['Complete'])
        core.evaluate_alarms()
        return read_state()
    def phase_legacy():
        setup([A, Bd], 'Roasting', '[1]', 0)
        core.evaluate_alarms()
        return read_state()
    try:
        attempt('latch', phase_latch)
        attempt('after_delete', phase_delete)
        attempt('complete', phase_complete)
        attempt('legacy', phase_legacy)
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
    MEMBERS = ['PlaybackEnabled', 'State', 'PlaybackActive', '_PlaybackFiredJson', 'PlaybackText']
    paths = [B + '/' + m for m in MEMBERS] + [core.BACKGROUND_EVENTS_TAG]
    orig = {}
    for pth, qv in zip(paths, system.tag.readBlocking(paths)):
        orig[pth] = qv.value
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:400],)
        except:
            out[label] = 'raised: %s' % (unicode(sys.exc_info()[1])[:250],)
    E0 = {'t': 0, 'kind': 'Fan', 'level': 3}
    E1 = {'t': 0, 'kind': 'Fan', 'level': 5}
    E2 = {'t': 0, 'kind': 'Heat', 'level': 7}
    def setup(evs, fired):
        system.tag.writeBlocking(
            [B + '/PlaybackEnabled', B + '/State', B + '/PlaybackActive', B + '/_PlaybackFiredJson', B + '/PlaybackText', core.BACKGROUND_EVENTS_TAG],
            [True, 'Roasting', False, fired, '', system.util.jsonEncode(evs)])
    def read_pb():
        q = system.tag.readBlocking([B + '/PlaybackText', B + '/_PlaybackFiredJson'])
        return {'text': q[0].value, 'fired': q[1].value or ''}
    def phase_fire():
        setup([E1, E2], '')
        core.evaluate_playback(400.0, 10.0)
        return read_pb()
    def phase_restage():
        system.tag.writeBlocking([core.BACKGROUND_EVENTS_TAG, B + '/PlaybackActive'], [system.util.jsonEncode([E0, E1, E2]), False])
        core.evaluate_playback(400.0, 10.0)
        return read_pb()
    try:
        attempt('fire', phase_fire)
        attempt('restage', phase_restage)
    finally:
        system.tag.writeBlocking(paths, [orig[p] for p in paths])
        q = system.tag.readBlocking(paths)
        out['restored'] = all(q[i].value == orig[paths[i]] for i in range(len(paths)))
    RESULT = out
"""


def _ok(r, key):
    v = r.get(key)
    return v[4:] if isinstance(v, str) \
        and v.startswith('ok: ') else None


def _dict(r, key):
    import ast
    v = _ok(r, key)
    if v is None:
        return None
    try:
        d = ast.literal_eval(v)
    except Exception:
        return None
    return d if isinstance(d, dict) else None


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
        # HUNT-252: a drop-less ghost stages no Drop
        # event and no drop time, on both routes; a
        # dropped control keeps its real drop.
        r = run_snippet('ghost', SNIPPET_GHOST)
        d = _dict(r, 'up_dropless')
        check('HUNT-252: the uploaded drop-less ghost '
              'stages no Drop event', d is not None
              and 'Drop' not in (d.get('kinds') or ''), r)
        check('HUNT-252: the uploaded drop-less ghost '
              'stages drop time -1', d is not None
              and float(d.get('drop_tag')) == -1.0, r)
        d = _dict(r, 'saved_dropless')
        check('HUNT-252: the saved drop-less batch '
              'stages no Drop event', d is not None
              and 'Drop' not in (d.get('kinds') or ''), r)
        check('HUNT-252: the saved drop-less batch '
              'stages drop time -1', d is not None
              and float(d.get('drop_tag')) == -1.0, r)
        ct = float(r.get('ctrl_drop_t'))
        d = _dict(r, 'up_ctrl')
        check('HUNT-252: the uploaded control keeps '
              'its real drop', d is not None
              and float(d.get('drop_tag')) == ct
              and (d.get('drop_ts') or '') != ''
              and float(d.get('drop_ts')) == ct, r)
        d = _dict(r, 'saved_ctrl')
        check('HUNT-252: the saved control keeps its '
              'real drop', d is not None
              and float(d.get('drop_tag')) == ct
              and (d.get('drop_ts') or '') != ''
              and float(d.get('drop_ts')) == ct, r)
        check('HUNT-252: the ghost probe restored '
              'every tag it staged',
              r.get('restored') is True, r)

        # HUNT-253: the export AUCs match Artisan's
        # ts()/profileAUC segment shape exactly, and
        # the old window disagrees on this curve (the
        # check would have caught the defect).
        r = run_snippet('auc', SNIPPET_AUC)
        d = _dict(r, 'auc')
        check('HUNT-253: the computed block ran',
              d is not None, r)
        if d is not None:
            for key, exp in (('AUC', 'exp_AUC'),
                             ('dry', 'exp_dry'),
                             ('mid', 'exp_mid'),
                             ('fin', 'exp_fin'),
                             ('tot', 'exp_tot')):
                check('HUNT-253: %s matches Artisan '
                      'profileAUC' % key,
                      d.get(key) == d.get(exp), d)
            check('HUNT-253: the old window disagrees '
                  'on this curve', d.get('old_AUC')
                  != d.get('exp_AUC'), d)

        # HUNT-254: a container custom event name
        # labels as CUSTOM on the detail chart, never
        # as its Python repr.
        r = run_snippet('detail', SNIPPET_DETAIL)
        v = _ok(r, 'labels_target')
        check('HUNT-254: the container name labels '
              'CUSTOM', v is not None and 'CUSTOM' in v,
              r)
        check('HUNT-254: no Python repr on the chart',
              v is not None and "['X']" not in v, r)
        v = _ok(r, 'labels_ctrl')
        check('HUNT-254: the control labels are '
              'unchanged', v is not None
              and 'CHARGE' in v and 'DROP' in v, r)

        # HUNT-255 (alarms): a latched Message alarm
        # survives an unrelated definition deletion,
        # in Roasting and in Complete, and a legacy
        # positional fired set still reads as latched.
        r = run_snippet('alarms', SNIPPET_ALARMS)
        d = _dict(r, 'latch')
        check('HUNT-255: the alarm latches once with '
              'a key entry', d is not None
              and d.get('seq') == 1
              and d.get('text') == 'B msg'
              and d.get('fired_is_key') is True, r)
        d = _dict(r, 'after_delete')
        check('HUNT-255: deleting the earlier '
              'definition does not re-latch', d is not
              None and d.get('seq') == 1
              and d.get('text') == 'B msg', r)
        d = _dict(r, 'complete')
        check('HUNT-255: the latch survives into '
              'Complete after the edit', d is not None
              and d.get('text') == 'B msg', r)
        d = _dict(r, 'legacy')
        check('HUNT-255: a legacy positional fired '
              'set still reads as latched (no new '
              'toast)', d is not None
              and d.get('seq') == 0
              and d.get('text') == 'B msg', r)
        check('HUNT-255: the alarm probe restored '
              'every tag it staged',
              r.get('restored') is True, r)

        # HUNT-255 (playback): restaging a ghost with
        # an inserted earlier event fires the NEW
        # event, not the already fired one again.
        r = run_snippet('playback', SNIPPET_PLAYBACK)
        d = _dict(r, 'fire')
        check('HUNT-255: the first playback event '
              'fires', d is not None
              and d.get('text') == 'Background: Fan 5',
              r)
        d = _dict(r, 'restage')
        check('HUNT-255: after a shifted restage the '
              'new event fires, not a repeat', d is not
              None
              and d.get('text') == 'Background: Fan 3',
              r)
        check('HUNT-255: the playback probe restored '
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
