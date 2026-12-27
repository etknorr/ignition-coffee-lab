"""Round 29 fresh hunt verification: HUNT-204 to HUNT-209.

HUNT-204 (batches.build_csv_text, build_summary_html):
HUNT-197 taught the summary builder to read the stored
members through _dict_or, but the CSV builder still read
meta = doc.get('metadata') or {} and called .get on it,
so a string or list metadata member raised AttributeError
and killed the CSV export. The summary builder got the
member fix but not the value fix: its Drop temp, Weight
loss, DTR and AUC cells and its loss table rows formatted
stored values guarded only by is not None, so a string
numeric raised TypeError, and a numeric roastStart raised
on the [:16] slice. The CSV metadata reads through
_dict_or now, a non-string roastStart reads as no date,
and every formatted cell follows the finite pattern of
the total time cell: it formats when the stored value
reads as a finite number and reads as unrecorded
otherwise.

HUNT-205 (batches.detail_startup): the same value-type
hole one page earlier. The dtrPct, dropTempF,
weightLossPct and auc tiles, the phase shares (through
shares_100), the _ms phase times, the stats line DTR and
the loss tile helpers all trusted the stored types, and
the subText sliced roastStart unguarded, so one junk
field in the staged document killed the BatchDetail
onStartup and the page rendered its empty shell. Every
formatted value now follows the finite pattern the
total already used in this same function.

HUNT-206 (artisan.batch_to_profile, _computed_for): the
.artisan export read the stored document's members with
the pre-HUNT-197 idiom (doc.get('x') or {} then .get),
at the artisan subdocument and its curves/events/
display/settings/identity members, the events member
and its dryEnd/fcStart entries, the metadata member,
the fanHeatTrace entries, and in _computed_for the
aucDetail, phaseAnalysis and metadata members. One
junk member raised AttributeError and made the batch
unexportable. The artisan module now has _dict_or and
every one of those reads goes through it; the trace
loop also reads through _list_or and skips non-dict
entries.

HUNT-207 (batches.edit_form_data_for, _apply_form,
_recompute_loss, loss_yield_density): the slide over
editor is the surface that repairs a damaged batch, and
its prefill did dict(doc.get('metadata') or {}) (raising
on a string or list member) and events.get on an
unguarded events member with .get on its entries, so
the editor could not open on the batch that needed it.
_apply_form shared the dict() flaw, and _recompute_loss
passed a raw member into loss_yield_density, which
raised on its .get reads. All four now read through
_dict_or, and loss_yield_density guards its own input.

HUNT-208 (core.reconcile_press_pending): the age read
(now_ms - long(e.get('at') or 0)) sat outside the two
per-entry guards, so a PressSlots entry whose 'at' is
a string raised out of the loop into the outer bare
except; every later pass died on the same entry and
valid aged entries behind it never reconciled. An 'at'
that does not read as a finite number now skips the
entry, the way _press_slot_contexts skips non-dict
entries.

HUNT-209 (artisan import): scalar shapes for the list
fields (volume, weight, density, etypes, timeindex,
timex, specialevents) raised a raw TypeError in
profile_to_batch (the curve conversion, the timeindex
remap and the slider event remap), _weight_g,
_density_from_list, _etypes_of, _classify and
_profile_epoch_ms, rejecting the whole import. The
artisan module now has _list_or and those reads go
through it: a non-list value reads as an absent field,
the HUNT-173/186/191/192 rule that a junk field costs
the field, not the roast. A scalar timex is the one
case with nothing left to import: it reads as an
absent time axis, so the import takes the designed
no-temperature-samples rejection, the same as a file
whose timex is an empty list.

Hunter B found no UI defect this round (50+ measured
passes at 360/1024/1280 in both themes, full simulated
roasts with a 55-character bean name and a 35-character
custom event name, alarm active, ghost playback prompt,
periscope off, source switch, Compare and Config; zero
non-sanctioned clipping, overflow or overlap, and the
native-button audit clean). The ui_checks below prove
the HUNT-205 BatchDetail page renders end to end in a
real session at 360px in both themes with the string
numerics fixture staged.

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
SHOTS = os.path.join(LAB, 'r29-screenshots')
FAILS = []
PASSES = [0]
FIXTURES = list(range(9912, 9922))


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
    path = '/tmp/r29_%s.jy' % name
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
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-204: CSV metadata reads through '
              '_dict_or (%s)' % tag,
              "meta = _dict_or(doc.get('metadata'))" in text)
        check('HUNT-204: summary cells follow the finite '
              'pattern (%s)' % tag,
              "core._live_bt(doc.get('dropTempF'))" in text
              # HUNT-899 (round 106): the DTR cell
              # takes the strict metric door, string
              # rejection included, not _finite.
              and "_metric_num(phases.get('dtrPct'))"
              in text
              and text.count('_metric_num(lossd.get(k))') >= 2)  # HUNT-860
        check('HUNT-205: detail tiles follow the finite '
              'pattern (%s)' % tag,
              # HUNT-899 (round 106): detail and
              # compare DTR read through _strict_num.
              text.count("_strict_num(phases.get('dtrPct')")
              >= 2
              and "_metric_num(phases.get('dtrPct'))"
              in text  # HUNT-860 summary site
              # HUNT-899: phase times take the
              # strict door too.
              and '_strict_num(sec, 0.0, 7200.0) is None'
              in text
              and text.count('core._finite(v)') >= 2)
        check('HUNT-207: editor and loss paths read '
              'through _dict_or (%s)' % tag,
              text.count("dict(_dict_or(doc.get('metadata')))")
              >= 2
              and 'e = _dict_or(events.get(key))' in text
              and 'meta = _dict_or(meta)' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-206: artisan members read through '
              '_dict_or (%s)' % tag,
              'def _dict_or(v):' in text
              and "sub = _dict_or(doc.get('artisan'))" in text
              and "detail = _dict_or(doc.get('aucDetail'))"
              in text
              and "identity = _dict_or(sub.get('identity'))"
              in text
              and "_customs = _list_or(events.get('custom'))"
              in text)
        check('HUNT-209: import list fields read through '
              '_list_or (%s)' % tag,
              'def _list_or(v):' in text
              and "raw_timex = _list_or(p.get('timex'))"
              in text
              and "vol = _list_or(p.get('volume'))" in text
              and 'ti = list(_list_or(p.get(' in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-208: reconcile skips an unreadable '
              "'at' (%s)" % tag,
              "if not _finite(e.get('at')):" in text)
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
    from roastery import batches, artisan
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:120],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    attempt('lyd_string_meta',
            lambda: batches.loss_yield_density('abc'))
    attempt('lyd_list_meta',
            lambda: batches.loss_yield_density([1, 2]))
    attempt('lyd_ctrl', lambda: batches.loss_yield_density(
        {'ChargeWeightG': 200, 'WeightOutG': 170}
        ).get('weightLossPct'))
    def _rc(doc):
        batches._recompute_loss(doc)
        return doc.get('weightLossPct')
    attempt('recompute_string_meta',
            lambda: _rc({'metadata': 'abc'}))
    attempt('recompute_list_meta',
            lambda: _rc({'metadata': [1, 2]}))
    attempt('recompute_ctrl', lambda: _rc(
        {'metadata': {'ChargeWeightG': 200,
                      'WeightOutG': 170}}))
    attempt('apply_form_string_meta', lambda:
            batches._apply_form({'metadata': 'abc'},
                                {'BeanName': 'X'}))
    attempt('apply_form_list_meta', lambda:
            batches._apply_form({'metadata': [1, 2]},
                                {'BeanName': 'X'}))
    attempt('apply_form_ctrl', lambda: batches._apply_form(
        {'metadata': {'BeanName': 'A'}}, {'BeanName': 'X'}
        ).get('beanName'))
    base = {'timex': [0, 30, 60, 90],
            'temp2': [400.0, 300.0, 350.0, 400.0],
            'temp1': [-1, -1, -1, -1],
            'timeindex': [0, 0, 0, 0, 0, 0, 3, 0],
            'mode': 'F'}
    def with_extra(extra):
        p = dict(base)
        p.update(extra)
        return artisan.profile_to_batch(
            p, 9901)[0]['batchNumber']
    attempt('import_ctrl', lambda: with_extra({}))
    attempt('import_volume_number',
            lambda: with_extra({'volume': 5}))
    attempt('import_weight_number',
            lambda: with_extra({'weight': 5}))
    attempt('import_etypes_number', lambda: with_extra(
        {'etypes': 5, 'specialevents': [1],
         'specialeventstype': [0],
         'specialeventsvalue': [1.5]}))
    attempt('import_timeindex_number',
            lambda: with_extra({'timeindex': 5}))
    attempt('import_timex_number', lambda:
            artisan.profile_to_batch(
                {'timex': 5, 'temp2': [400.0]},
                9901)[0]['batchNumber'])
    attempt('import_density_number',
            lambda: with_extra({'density': 5}))
    RESULT = out
"""

SNIPPET_FIXTURES = """
    from roastery import batches, artisan
    out = {}
    def attempt(label, fn):
        try:
            r = fn()
            out[label] = 'ok: %s' % (unicode(r)[:160],)
        except BaseException as e:
            out[label] = 'raised %s: %s' % (
                type(e).__name__, unicode(e)[:120])
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    def alog(n):
        name, text = artisan.build_alog_text(n)
        return name + ' len=%d' % len(text)
    def csv(n):
        name, text = batches.build_csv_text(n)
        return name + ' len=%d' % len(text)
    def summ(n):
        name, text = batches.build_summary_html(n)
        return name + ' len=%d has415=%s has18=%s' % (
            len(text), '415' in text, '18.5' in text)
    def startup(n):
        system.tag.writeBlocking([batches.SELECTED_TAG], [n])
        batches.stage_detail(n)
        s = fake_self()
        batches.detail_startup(s)
        cu = s.view.custom
        return 'title=%s|dtr=%s|drop=%s|auc=%s' % (
            getattr(cu, 'titleText', None),
            getattr(cu, 'dDtr', None),
            getattr(cu, 'dDropTemp', None),
            getattr(cu, 'dAuc', None))
    def editor(n):
        system.tag.writeBlocking([batches.SELECTED_TAG], [n])
        d = batches.edit_form_data_for(fake_self())
        return 'keys=%d' % len(d)
    attempt('ctrl_alog_1042', lambda: alog(1042))
    attempt('ctrl_csv_1042', lambda: csv(1042))
    attempt('ctrl_summary_1042', lambda: summ(1042))
    attempt('ctrl_startup_1042', lambda: startup(1042))
    attempt('ctrl_editor_1042', lambda: editor(1042))
    attempt('csv_meta_string', lambda: csv(9912))
    attempt('alog_meta_string', lambda: alog(9912))
    attempt('editor_meta_string', lambda: editor(9912))
    attempt('summary_meta_string', lambda: summ(9912))
    attempt('csv_meta_list', lambda: csv(9913))
    attempt('alog_meta_list', lambda: alog(9913))
    attempt('alog_artisan_string', lambda: alog(9914))
    attempt('alog_events_string', lambda: alog(9915))
    attempt('editor_events_string', lambda: editor(9915))
    attempt('alog_charge_number', lambda: alog(9916))
    attempt('editor_charge_number', lambda: editor(9916))
    attempt('alog_trace_number', lambda: alog(9917))
    attempt('alog_aucdetail_string', lambda: alog(9918))
    attempt('startup_string_numerics', lambda: startup(9919))
    attempt('summary_string_numerics', lambda: summ(9919))
    attempt('csv_string_numerics', lambda: csv(9919))
    attempt('startup_string_loss', lambda: startup(9920))
    attempt('summary_string_loss', lambda: summ(9920))
    attempt('summary_roaststart_number', lambda: summ(9921))
    attempt('startup_roaststart_number', lambda: startup(9921))
    system.tag.writeBlocking([batches.SELECTED_TAG], [1042])
    batches.stage_detail(1042)
    RESULT = out
"""

SNIPPET_RECONCILE = """
    from roastery import core, batches
    out = {}
    def count_events():
        ds = batches._run(batches.NQ_EVENTS_SELECT,
                          {'batch_number': 1042})
        return ds.rowCount
    paths = ['%s/Slot%02d' % (core.PRESS_SLOTS, i)
             for i in range(16)]
    saved = [qv.value for qv in system.tag.readBlocking(paths)]
    now_ms = long(system.date.now().getTime())
    old_ms = now_ms - 60000
    def enc(**kw):
        return system.util.jsonEncode(kw)
    try:
        out['count_start'] = count_events()
        vals = [''] * 16
        vals[0] = enc(c=777002, b=1042, a='Charge', t=5,
                      bt=200.0, ror=0.0, f=5, h=5, at='abc')
        vals[2] = enc(c=777003, b=1042, a='Drop', t=500,
                      bt=400.0, ror=5.0, f=5, h=5, at=old_ms)
        system.tag.writeBlocking(paths, vals)
        out['junk_at_pass1'] = (
            core.reconcile_press_pending(), count_events())
        out['junk_at_pass2'] = (
            core.reconcile_press_pending(), count_events())
    finally:
        system.tag.writeBlocking(paths, saved)
        try:
            system.db.runNamedQuery(
                'Roastery/Events/DeleteByBatch',
                {'batch_number': 1042})
        except:
            pass
        out['count_end'] = count_events()
    RESULT = out
"""


def stage_fixtures():
    """Copies of batch 1042's row with one junk-shaped
    document member each (the Hunter A fixtures)."""
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    base = json.loads(raw)
    if isinstance(base.get('metadata'), dict):
        base['metadata']['ChargeWeightG'] = 0
        base['metadata']['WeightOutG'] = 0

    def clone():
        return json.loads(json.dumps(base))

    variants = {}
    d = clone(); d['metadata'] = 'abc'; variants[9912] = d
    d = clone(); d['metadata'] = [1, 2]; variants[9913] = d
    d = clone(); d['artisan'] = 'abc'; variants[9914] = d
    d = clone(); d['events'] = 'abc'; variants[9915] = d
    d = clone()
    if isinstance(d.get('events'), dict):
        d['events']['charge'] = 5
    variants[9916] = d
    d = clone(); d.pop('artisan', None)
    d['fanHeatTrace'] = [5]; variants[9917] = d
    d = clone(); d['aucDetail'] = 'abc'; variants[9918] = d
    d = clone()
    d['phases'] = {'dryingSec': '300', 'maillardSec': 100,
                   'developmentSec': 100, 'dtrPct': '18.5'}
    d['dropTempF'] = '415'
    d['weightLossPct'] = '15.0'
    d['auc'] = '300'
    variants[9919] = d
    d = clone()
    d['loss'] = {'weightLossPct': 'abc', 'totalYieldPct': '85'}
    variants[9920] = d
    d = clone(); d['roastStart'] = 12345; variants[9921] = d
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
    check('HUNT-207: loss_yield_density reads a string '
          'meta as empty', str(r.get('lyd_string_meta', ''))
          .startswith('ok'), r.get('lyd_string_meta'))
    check('HUNT-207: loss_yield_density reads a list '
          'meta as empty', str(r.get('lyd_list_meta', ''))
          .startswith('ok'), r.get('lyd_list_meta'))
    check('HUNT-207: loss math control unchanged '
          '(15.0 pct)', r.get('lyd_ctrl') == 'ok: 15.0',
          r.get('lyd_ctrl'))
    check('HUNT-207: _recompute_loss survives junk '
          'metadata', str(r.get('recompute_string_meta', ''))
          .startswith('ok')
          and str(r.get('recompute_list_meta', ''))
          .startswith('ok'),
          (r.get('recompute_string_meta'),
           r.get('recompute_list_meta')))
    check('HUNT-207: _recompute_loss control unchanged',
          r.get('recompute_ctrl') == 'ok: 15.0',
          r.get('recompute_ctrl'))
    check('HUNT-207: _apply_form survives junk metadata',
          str(r.get('apply_form_string_meta', ''))
          .startswith('ok')
          and str(r.get('apply_form_list_meta', ''))
          .startswith('ok'),
          (r.get('apply_form_string_meta'),
           r.get('apply_form_list_meta')))
    check('HUNT-207: _apply_form control unchanged',
          r.get('apply_form_ctrl') == 'ok: X',
          r.get('apply_form_ctrl'))
    check('HUNT-209: import control unchanged',
          r.get('import_ctrl') == 'ok: 9901',
          r.get('import_ctrl'))
    for label in ('import_volume_number',
                  'import_weight_number',
                  'import_etypes_number',
                  'import_timeindex_number',
                  'import_density_number'):
        check('HUNT-209: scalar list field costs the '
              'field, not the roast (%s)' % label,
              r.get(label) == 'ok: 9901', r.get(label))
    check('HUNT-209: a scalar timex leaves no curve, '
          'so the import takes the designed no-samples '
          'rejection (not a raw TypeError)',
          str(r.get('import_timex_number', '')).startswith(
              'raised ValueError: Not an Artisan roast '
              'profile'), r.get('import_timex_number'))

    r = run_snippet('reconcile', SNIPPET_RECONCILE)
    p1 = r.get('junk_at_pass1') or []
    check('HUNT-208: junk at entry no longer starves '
          'the valid entry behind it',
          len(p1) == 2 and p1[0] == 1 and p1[1] == 1,
          r.get('junk_at_pass1'))
    check('HUNT-208: reconcile leaves no rows behind',
          r.get('count_end') == 0, r.get('count_end'))

    stage_fixtures()
    try:
        r = run_snippet('fixtures', SNIPPET_FIXTURES)
        for label in ('ctrl_alog_1042', 'ctrl_csv_1042',
                      'ctrl_summary_1042',
                      'ctrl_startup_1042',
                      'ctrl_editor_1042'):
            check('control on healthy batch (%s)' % label,
                  str(r.get(label, '')).startswith('ok'),
                  r.get(label))
        for label in ('csv_meta_string', 'csv_meta_list'):
            check('HUNT-204: CSV export survives (%s)'
                  % label, str(r.get(label, ''))
                  .startswith('ok'), r.get(label))
        for label in ('summary_string_numerics',
                      'summary_string_loss',
                      'summary_roaststart_number'):
            check('HUNT-204: summary export survives '
                  '(%s)' % label, str(r.get(label, ''))
                  .startswith('ok'), r.get(label))
        sn = str(r.get('summary_string_numerics', ''))
        check('HUNT-204: summary coerces the string '
              'numerics it can read', 'has415=True' in sn
              and 'has18=True' in sn, sn)
        for label in ('alog_meta_string', 'alog_meta_list',
                      'alog_artisan_string',
                      'alog_events_string',
                      'alog_charge_number',
                      'alog_trace_number',
                      'alog_aucdetail_string'):
            check('HUNT-206: .alog export survives (%s)'
                  % label, str(r.get(label, ''))
                  .startswith('ok'), r.get(label))
        for label in ('editor_meta_string',
                      'editor_events_string',
                      'editor_charge_number'):
            check('HUNT-207: editor opens on the damaged '
                  'batch (%s)' % label,
                  str(r.get(label, '')).startswith('ok'),
                  r.get(label))
        for label in ('startup_string_numerics',
                      'startup_string_loss',
                      'startup_roaststart_number'):
            check('HUNT-205: detail startup survives '
                  '(%s)' % label, str(r.get(label, ''))
                  .startswith('ok'), r.get(label))
        st = str(r.get('startup_string_numerics', ''))
        # HUNT-899 (round 106): string DTR and AUC
        # are junk, not measurements, and dash; the
        # drop temp still reads through _live_bt.
        check('HUNT-205: startup dashes string DTR '
              'and AUC, drop temp still reads',
              'dtr=--' in st
              and 'drop=415 F' in st and 'auc=--' in st,
              st)
        ui_checks()
    finally:
        unstage_fixtures()


def ui_checks():
    """HUNT-205 end to end: BatchDetail renders in a
    real session at 360px in both themes with the
    string numerics fixture (9919) staged, the case
    that used to kill the view's onStartup."""
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    TM = '[default]Roastery/AppSettings/ThemeMode'
    run_snippet('stage9919ui', """
        from roastery import batches
        system.tag.writeBlocking(
            [batches.SELECTED_TAG], [9919])
        batches.stage_detail(9919)
        RESULT = {'staged': True}
    """)
    try:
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
                    check('HUNT-205: BatchDetail renders '
                          'with string numerics staged at '
                          '360 %s' % theme,
                          'Batch 9919' in text,
                          (text or '')[:160])
                    page.screenshot(
                        path=os.path.join(
                            SHOTS,
                            'r29-detail-stringnumerics-360'
                            '-%s.png' % theme.lower()),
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
        P.write_tags([(TM, 'System')])
        run_snippet('restage1042ui', """
            from roastery import batches
            system.tag.writeBlocking(
                [batches.SELECTED_TAG], [1042])
            batches.stage_detail(1042)
            RESULT = {'staged': True}
        """)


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
