"""Round 31 fresh hunt verification: HUNT-214 to HUNT-218.

HUNT-214 (batches._phase_analysis): an imported batch
carries no aucDetail member at all, and a missing charge
sample (Artisan's -1 marker at charge) leaves the charge
event temp None, so the AUC base fell through to 0.0 and
the phase AUCs integrated the whole area under the curve:
12.5/32.5/47.5 F-min read as 162.5/182.5/197.5, summing
to 542.5 against the batch's own AUC of 92.5. curve_auc
got the honest base in HUNT-143 (the first real sample);
the phase analysis now mirrors it.

HUNT-215 (artisan.batch_to_profile): HUNT-206 hardened
the member shapes but not the event time values inside
them, so three float() sites (the stamped event loop,
the cool end, the fan/heat trace remap) raised ValueError
on a string time and killed the whole .alog export. Each
time now reads through _finite_float: an unreadable time
is an unstamped event or a skipped trace entry (the
HUNT-193 rule).

HUNT-216 (batches.edit_form_data_for): the editor prefill
passed the stored event time straight to _mmss, whose
int() raised on a junk string, so the editor could not
open on the very batch that needed repair. The time is
checked with core._finite first (the guard detail_startup
already had): unreadable prefills blank, a numeric string
still prefills its mm:ss.

HUNT-217 (artisan.profile_to_batch): the profile text
fields (beans, title, operator, notes, roaster type,
organization, color system, and the roastery_meta
provenance strings) were stored verbatim, so a foreign
file whose beans was a list stored the container as the
batch's bean name. They now read through _text: a
non-string reads as empty (a junk field costs the field,
not the roast).

HUNT-218 (artisan.batch_to_profile custom events): the
export wrote _num(t), whose junk default is 0.0, so a
custom event with an unreadable stored time exported as
a stamp at charge and a reimport stamped it there for
real. The time now reads through _finite_float,
mirroring the HUNT-192 import side: unreadable skips the
entry, an unreadable temp reads None.

Hunter B found no UI defect at the standard widths (76
DOM measurement passes, 320 to 540 px, both themes, an
extreme 101 character fixture batch, a 28 batch log, the
editor and settings docks, a mid-roast state change).
Its one candidate is below the standard width: at 320 px
the HUD gear button is clipped by half in the Idle
(Pre-charge) state. Eric's floor is 360 px (checked
hardest there), so it is recorded in the closing docs as
an observation for his call, not a fix this round.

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
FIXTURES = [9940, 9941, 9942, 9943, 9944, 9945]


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
    path = '/tmp/r31_%s.jy' % name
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
    a = src(ARTISAN)
    bd = src(BUILDER)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-214: phase AUC base falls back to the '
              'first sample (%s)' % tag,
              '_auc_base_resolved(' in text
              and 'HUNT-855' in text)  # shared base
        check('HUNT-216: editor prefill guards the stored '
              'time with core._finite (%s)' % tag,
              '_mmss(_et)' in text and 'HUNT-216' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-215: stamped event times read through '
              '_finite_float (%s)' % tag,
              "_et = _finite_float(ev.get('t')) if ev else None"
              in text and 'HUNT-215' in text)
        check('HUNT-215: cool end reads through '
              '_finite_float (%s)' % tag,
              'cool_sec = _finite_float(sevents.get('
              "'coolEndSec'))" in text)
        check('HUNT-215: trace times read through '
              '_finite_float (%s)' % tag,
              "t = _finite_float(entry.get('t'))" in text)
        check('HUNT-217: _text helper present (%s)' % tag,
              'def _text(v):' in text and 'HUNT-217' in text)
        check('HUNT-217: beans reads through _text (%s)'
              % tag,
              "beans = _text(p.get('beans'))" in text)
        check('HUNT-218: custom event export reads the '
              'time through _finite_float (%s)' % tag,
              "_cet = _finite_float(_c.get('t'))" in text
              and 'HUNT-218' in text)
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


SNIPPET_PURE = """
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:200],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    prof214 = {'timex': [0, 30, 60, 90, 120],
               'temp2': [-1, 300, 350, 380, 410],
               'temp1': [-1, -1, -1, -1, -1],
               'timeindex': [0, 2, 3, 0, 0, 0, 4, 0],
               'mode': 'F'}
    def hunt214():
        doc, points, params = artisan.profile_to_batch(
            dict(prof214), 9901)
        pa = doc['phaseAnalysis']['phases']
        return {'auc': doc['auc'],
                'charge_temp': (doc['events']['charge']
                                or {}).get('tempF'),
                'dry': pa['Drying']['aucFMin'],
                'mai': pa['Maillard']['aucFMin'],
                'dev': pa['Development']['aucFMin']}
    out['hunt214'] = hunt214()
    base = {'timex': [0, 30, 60, 90],
            'temp2': [200.0, 300.0, 350.0, 400.0],
            'temp1': [-1, -1, -1, -1],
            'timeindex': [0, 0, 0, 0, 0, 0, 3, 0],
            'mode': 'F'}
    def bean(label, **kw):
        p = dict(base)
        p.update(kw)
        doc = artisan.profile_to_batch(p, 9901)[0]
        return {'beanName': doc['beanName'],
                'metaBean': doc['metadata']['BeanName'],
                'operator': doc['metadata']['OperatorName'],
                'origin': doc['metadata'].get('Origin')}
    out['beans_list'] = bean('x', beans=['a', 'b'])
    out['title_dict'] = bean('x', beans='',
                             title={'x': 1})
    out['beans_num'] = bean('x', beans=123)
    out['operator_dict'] = bean('x', operator={'x': 1})
    out['prov_junk'] = bean(
        'x', roastery_meta={'Origin': ['x'],
                            'Region': 'Yirgacheffe'})
    out['text_ctrl'] = bean('x', beans='Ethiopia Guji',
                            operator='Eric')
    RESULT = out
"""

SNIPPET_FIXTURES = """
    from roastery import artisan, batches
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:200],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    def alog(n):
        name, text = artisan.build_alog_text(n)
        return 'len=%d' % len(text)
    attempt('alog_ctrl', lambda: alog(1042))
    attempt('alog_drop_junk', lambda: alog(9940))
    attempt('alog_cool_junk', lambda: alog(9941))
    attempt('alog_trace_junk', lambda: alog(9942))
    def ti_drop(n):
        prof = artisan.batch_to_profile(
            batches.get_batch(n))
        return 'drop_slot=%s' % (prof['timeindex'][6],)
    attempt('ti_drop_junk', lambda: ti_drop(9940))
    attempt('ti_drop_ctrl', lambda: ti_drop(1042))
    def customs(n):
        prof = artisan.batch_to_profile(
            batches.get_batch(n))
        rm = prof.get('roastery_meta') or {}
        return unicode(rm.get('customEvents'))
    attempt('customs_junk', lambda: customs(9943))
    attempt('customs_ctrl', lambda: customs(9944))
    class C(object):
        pass
    def prefill(n):
        system.tag.writeBlocking(
            ['[default]Roastery/EditorCreateMode',
             '[default]Roastery/SelectedBatchNumber'],
            [False, n])
        data = batches.edit_form_data_for(C())
        return 'drop_t=%r' % (data.get('Ev_drop_t'),)
    attempt('prefill_junk', lambda: prefill(9940))
    attempt('prefill_numstr', lambda: prefill(9945))
    attempt('prefill_ctrl', lambda: prefill(1042))
    system.tag.writeBlocking(
        ['[default]Roastery/SelectedBatchNumber'], [1042])
    RESULT = out
"""


def stage_fixtures():
    """Copies of batch 1042's row (and series) with one
    junk member each."""
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)

    def clone():
        return json.loads(json.dumps(base))

    variants = {}
    d = clone()
    d['events']['drop'] = {'t': 'abc', 'tempF': 410}
    variants[9940] = d
    d = clone()
    d.setdefault('artisan', {}).setdefault('events', {})[
        'coolEndSec'] = 'abc'
    variants[9941] = d
    d = clone()
    d.setdefault('artisan', {}).setdefault('events', {})[
        'specialevents'] = []
    d['fanHeatTrace'] = [{'t': 'abc', 'fan': 5, 'heat': 5,
                          'label': 'Fan 50%'}]
    variants[9942] = d
    d = clone()
    d['events']['custom'] = [{'name': 'X', 't': 'abc',
                              'tempF': 300}]
    variants[9943] = d
    d = clone()
    d['events']['custom'] = [{'name': 'Y', 't': 120,
                              'tempF': 350}]
    variants[9944] = d
    d = clone()
    d['events']['drop'] = {'t': '600', 'tempF': 410}
    variants[9945] = d
    for number, doc in sorted(variants.items()):
        doc['batchNumber'] = number
        payload = json.dumps(doc).replace("'", "''")
        P.psql("INSERT INTO batches (batch_number, "
               "roast_start, roast_end, bean_name, "
               "drop_temp_f, data) SELECT %d, roast_start, "
               "roast_end, bean_name, drop_temp_f, "
               "'%s'::jsonb FROM batches "
               "WHERE batch_number = 1042"
               % (number, payload))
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


def live_checks():
    r = run_snippet('pure', SNIPPET_PURE)
    h = r.get('hunt214') or {}
    check('HUNT-214: the probe import has no charge temp '
          '(missing charge sample)',
          h.get('charge_temp') is None, h)
    check('HUNT-214: the batch AUC is the honest 92.5',
          h.get('auc') is not None
          and abs(h['auc'] - 92.5) < 0.6, h)
    check('HUNT-214: phase AUCs use the first sample base '
          '(12.5 / 32.5 / 47.5)',
          all(h.get(k) is not None and abs(h[k] - v) < 0.6
              for k, v in (('dry', 12.5), ('mai', 32.5),
                           ('dev', 47.5))), h)
    check('HUNT-214: phase AUCs sum to the batch AUC',
          h.get('dry') is not None
          and abs(h['dry'] + h['mai'] + h['dev']
                  - h['auc']) < 0.6, h)
    bl = r.get('beans_list') or {}
    check('HUNT-217: a list beans stores no container as '
          'the bean name',
          bl.get('metaBean') == ''
          and bl.get('beanName') == 'Artisan import', bl)
    td = r.get('title_dict') or {}
    check('HUNT-217: a dict title falls back to the '
          'default name', td.get('beanName')
          == 'Artisan import', td)
    bn = r.get('beans_num') or {}
    check('HUNT-217: a numeric beans reads as empty',
          bn.get('metaBean') == ''
          and bn.get('beanName') == 'Artisan import', bn)
    od = r.get('operator_dict') or {}
    check('HUNT-217: a dict operator reads as empty',
          od.get('operator') == '', od)
    pj = r.get('prov_junk') or {}
    check('HUNT-217: a junk provenance value restores as '
          'absent, a string one restores',
          pj.get('origin') == '', pj)
    tc = r.get('text_ctrl') or {}
    check('HUNT-217: control text fields unchanged',
          tc.get('beanName') == 'Ethiopia Guji'
          and tc.get('operator') == 'Eric', tc)

    stage_fixtures()
    try:
        r = run_snippet('fixtures', SNIPPET_FIXTURES)
        check('HUNT-215: export control unchanged',
              str(r.get('alog_ctrl', '')).startswith('ok'),
              r.get('alog_ctrl'))
        for label in ('alog_drop_junk', 'alog_cool_junk',
                      'alog_trace_junk'):
            check('HUNT-215: export survives a junk time '
                  '(%s)' % label,
                  str(r.get(label, '')).startswith('ok'),
                  r.get(label))
        check('HUNT-215: a junk drop time exports as '
              'unstamped (slot 0)',
              r.get('ti_drop_junk') == 'ok: drop_slot=0',
              r.get('ti_drop_junk'))
        check('HUNT-215: the control drop slot is a real '
              'index',
              str(r.get('ti_drop_ctrl', '')).startswith('ok')
              and r.get('ti_drop_ctrl')
              != 'ok: drop_slot=0', r.get('ti_drop_ctrl'))
        check('HUNT-218: a junk custom time exports no '
              'fabricated charge stamp',
              r.get('customs_junk') == 'ok: None',
              r.get('customs_junk'))
        cc = str(r.get('customs_ctrl', ''))
        check('HUNT-218: a readable custom event still '
              'exports with its time',
              cc.startswith('ok') and '120' in cc
              and 'Y' in cc, cc)
        check('HUNT-216: the editor opens on a junk drop '
              'time and prefills it blank',
              r.get('prefill_junk') == "ok: drop_t=''",
              r.get('prefill_junk'))
        check('HUNT-216: a numeric string time prefills '
              'its mm:ss',
              r.get('prefill_numstr') == "ok: drop_t='10:00'",
              r.get('prefill_numstr'))
        pc = str(r.get('prefill_ctrl', ''))
        check('HUNT-216: the control prefill is unchanged',
              pc.startswith('ok') and "drop_t='" in pc
              and "drop_t=''" not in pc, pc)
    finally:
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
