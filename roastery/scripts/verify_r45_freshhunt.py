#!/usr/bin/env python3
"""Round 45 fresh hunt verification.

THE FEATURE (roast schedule lite, the last deferred
Artisan parity candidate): a manual to-roast list on
the Log page, built on the bean stock pattern. A
roast_schedule table (bean, target grams, note, done),
four named queries (Roastery/Schedule/SelectAll,
Insert, SetDone, Delete), library functions in
roastery.batches (schedule_rows, schedule_dataset,
refresh_schedule, schedule_editor_add,
schedule_select_row, schedule_toggle_done,
schedule_delete, schedule_roast), ScheduleEditor
staging tags, and a card at the foot of BatchesPanel:
editor row (bean, target, note, Add), the table, and
Roast / Done / Remove actions on the selected row.
Roast is the one-tap path: it refuses while a roast
is live, resets the workspace at the next untaken
number, seeds the row's bean and target as the charge
weight, checks the row off, and navigates to the
Roast page. No calendar, no reminders, no automation.

HUNT-296 (round 44 hunter suspicion, proven): Roast
Again staged a stored HarvestYear of 1e30 into the
Int4 workspace tag through clamp_form_value, whose
int members had no ceiling; the huge Python int
passed every clamp, the tag write failed silently,
and the standing 2025 stayed behind a success toast.
FORM_INTS now cap at the Int4 range inside
clamp_form_value, so every path that routes through
it (Roast Again, config_submit) writes the cap.

HUNT-297 (round 44 hunter suspicion, proven): a
fractional staged batch number (9901.9) truncated
through a raw int() in the selection read and
selected batch 9901. batches._staged_int now reads
staged numbers strictly (integral and finite or a
miss), used by the selection reads, select_row, and
the schedule selection.

HUNT-298 to HUNT-301 (hunter A): schedule_roast
validated nothing about the resolved row. A
non-finite stored target reads as 0.0 and silently
started a 200 g default roast that checked itself
off (298); an empty bean overwrote the workspace
bean (299); a Done row re-roasted with no protection
(300); a 1e308 target flowed uncapped into
ChargeWeightG, and the editor add accepted it too
(301, SCHEDULE_TARGET_MAX_G ceiling on both paths).
schedule_roast now validates the row (not done,
bean present, target usable and under the ceiling)
before anything is reset.

HUNT-302 (hunter A): the slide-over editor save path
(_apply_form) never called clamp_form_value, so the
Int4 form members stored a 1e30 harvest year
verbatim, the exact oversized stored value HUNT-296
defends the tag writes against; edit_form_data_for
prefilled it verbatim too. _apply_form now runs the
int members through clamp_form_value, and the
prefill caps them the same way.

HUNT-303 (hunter A): build_compare still read the
compare slots with raw int(): cmpA 1042.9 truncated
onto batch 1042 and 'junk' raised uncaught. The
slots now read through _staged_int.

HUNT-304 (hunter A): select_row and
schedule_select_row raised out of the handler on a
row click carrying no value (the fallback read the
row again), and a fractional or junk id staged a
safe 0 behind a label that still claimed a
selection. Both read defensively and only label a
selection that actually staged.

HUNT-305 (hunter B, HIGH): the schedule card's Roast
/ Done / Remove buttons were dead in the real UI. A
Perspective table row click event value carries only
the fields that are configured columns; the SchedTable
dataset's id was not one, so the click staged 0 while
its note claimed a selection, and every action
refused. The table now carries the id as a hidden
column, the BatchTable pattern in the same view.

HUNT-306 (hunter B): the schedule table's columns
summed to 292 against a 284 px grid, so the State
column clipped mid-letter ('To roas', no ellipsis)
and the 'Target g' header leaf overflowed its
column. The widths now sum to 280 (the stock table's
proven sum) and the header reads 'Target'.

Checks: the schedule feature end to end at the
library level and through real UI clicks (the B1
flow), the HUNT-296 to HUNT-304 fix proofs, static
guards for the view shape (hidden id column, column
sum), builder sync, the button rule guard, and the
clean final state including the empty schedule
table and ScheduleEditor defaults.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r5_detail_span as R5  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r45-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
BLENDED = '[default]Roastery/BlendEditor'
SCHEDED = '[default]Roastery/ScheduleEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
FIXTURES = [9961]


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
    lines = body.strip('\n').splitlines()
    base = min((len(ln) - len(ln.lstrip(' '))
                for ln in lines if ln.strip()), default=0)
    out = []
    for ln in lines:
        n = max(0, len(ln) - len(ln.lstrip(' ')) - base)
        out.append('\t' * (1 + n // 4) + ln.lstrip(' '))
    return '\n'.join(out) + '\n'


def run_snippet(name, body):
    path = '/tmp/r45_%s.jy' % name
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


def _clone_doc(number, bean_name=None):
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    doc = json.loads(raw)
    doc['batchNumber'] = number
    doc['artisan'] = {}
    if bean_name is not None:
        doc['beanName'] = bean_name
    return doc


def _insert_doc(number, doc, bean_name):
    payload = json.dumps(doc).replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data)"
           " SELECT %d, roast_start, roast_end, '%s',"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042"
           % (number, bean_name.replace("'", "''"), payload))


def unstage_fixtures():
    nums = ', '.join(str(n) for n in FIXTURES)
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (%s)' % nums)
    P.psql('TRUNCATE bean_stock')
    P.psql('TRUNCATE blend_recipes')
    P.psql('TRUNCATE roast_schedule')


def run_cleanup():
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=300)
    # cleanup_workspace restores the batch number and
    # the state but not everything a staging left
    # behind; restore the rest by hand.
    P.write_tags([(B + '/BeanName', 'Ethiopia Guji'),
                  (B + '/ChargeWeightG', 200.0),
                  (CALC + '/BlendTotalG', 200.0),
                  (CALC + '/BlendPct1', 50.0),
                  (CALC + '/BlendPct2', 50.0),
                  (CALC + '/BlendPct3', 0.0),
                  (CALC + '/BlendName1', ''),
                  (CALC + '/BlendName2', ''),
                  (CALC + '/BlendName3', ''),
                  (BLENDED + '/Name', ''),
                  (STOCKED + '/Name', ''),
                  (STOCKED + '/Grams', 0.0),
                  (SCHEDED + '/Bean', ''),
                  (SCHEDED + '/TargetG', 0.0),
                  (SCHEDED + '/Note', ''),
                  # The HUNT-296 snippet's Roast Again
                  # writes the Int4 cap into these tags;
                  # left standing, the cap poisons every
                  # later batch save and editor prefill
                  # (the v4 / polish1 battery failures).
                  (B + '/HarvestYear', 2025),
                  (B + '/RoasterHeating', 0),
                  (SEL, 1042),
                  (B + '/TargetPlanJson', ''),
                  (B + '/TargetChargeTempF', 200),
                  (B + '/TargetDryEndSec', 240),
                  (B + '/TargetDryEndTempF', 300),
                  (B + '/TargetFcSec', 510),
                  (B + '/TargetFcTempF', 385),
                  (B + '/TargetDropSec', 630),
                  (B + '/TargetDropTempF', 415)])
    run_snippet('ghostclear',
                "    from roastery import core\n"
                "    core.clear_background()\n"
                "    RESULT = 'cleared'\n")
    time.sleep(2)


def _builder_literal(name):
    """Extract a triple-quoted literal from the repo
    builder the way verify_r16_sync does."""
    import ast
    tree = ast.parse(src(BUILDER))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return ast.literal_eval(node.value)
    return None


def static_checks():
    b = src(BATCHES)
    c = src(CORE)
    # Feature shape: named queries on disk, DDL in both
    # setup paths, editor tags in the tag setup.
    nq = PROJ + '/ignition/named-query/Roastery/Schedule'
    expect = {
        'SelectAll': 'SELECT id, bean_name, target_g, '
                     'note, done FROM roast_schedule '
                     'ORDER BY done, id',
        'Insert': 'INSERT INTO roast_schedule '
                  '(bean_name, target_g, note) VALUES '
                  '(:bean_name, :target_g, :note)',
        'SetDone': 'UPDATE roast_schedule SET done = '
                   '(:done <> 0) WHERE id = :id',
        'Delete': 'DELETE FROM roast_schedule '
                  'WHERE id = :id'}
    ok = True
    for name, sql in sorted(expect.items()):
        d = os.path.join(nq, name)
        if not os.path.isdir(d):
            ok = False
            continue
        got = ' '.join(src(os.path.join(d, 'query.sql')).split())
        res = json.loads(src(os.path.join(d, 'resource.json')))
        if got != ' '.join(sql.split()) \
                or res.get('scope') != 'G':
            ok = False
    check('schedule: four named queries on disk with '
          'the expected SQL', ok)
    check('schedule: DDL in the setup script and the '
          'Docker init SQL',
          'CREATE TABLE IF NOT EXISTS roast_schedule'
          in src(REPO + '/roastery/scripts/'
                 'setup_roastery_db.py')
          and 'CREATE TABLE IF NOT EXISTS roast_schedule'
          in src(REPO + '/roastery/services/db/init/'
                 '02-roastery-app-tables.sql'))
    check('schedule: ScheduleEditor staging tags in '
          'the tag setup script',
          'ScheduleEditor' in src(
              REPO + '/roastery/scripts/'
              'setup_roastery_v4_tags.py'))
    # Gateway copies of the changed files match the repo.
    same = True
    for rel in ('ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/core'
                '/code.py',
                'com.inductiveautomation.perspective/views'
                '/Views/BatchesPanel/view.json'):
        if src(os.path.join(PROJ, rel)) != src(
                os.path.join(GW, rel)):
            same = False
    for name in expect:
        for fn in ('query.sql', 'resource.json'):
            if src(os.path.join(nq, name, fn)) != src(
                    os.path.join(
                        GW, 'ignition/named-query/Roastery/'
                        'Schedule', name, fn)):
                same = False
    check('gateway copies identical to the repo for '
          'the round 45 files', same)
    # Builder literals in sync.
    check('builder sync: BATCHES_CODE and CORE_CODE',
          _builder_literal('BATCHES_CODE') == b
          and _builder_literal('CORE_CODE') == c)
    import ast
    tree = ast.parse(src(BUILDER))
    view_ok = False
    view_file = src(PROJ + '/com.inductiveautomation.'
                      'perspective/views/Views/BatchesPanel'
                      '/view.json')
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) \
                and isinstance(node.func, ast.Attribute) \
                and node.func.attr == 'loads' \
                and node.args \
                and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str) \
                and 'schedDs' in node.args[0].value:
            import copy as _copy
            _doc = _copy.deepcopy(json.loads(view_file))
            _lit_text = node.args[0].value

    def _strip905(node):
        # HUNT-905 pin move: BtLabel bindings and
        # the BT axis title are builder applied.
        if isinstance(node, dict):
            _pc = node.get('propConfig') or {}
            _had_pc = bool(_pc)
            for _k in list(_pc):
                if 'BtLabel' in str(_pc[_k]) \
                        or 'BtAxis' in str(_pc[_k]) \
                        or 'RorAxis' in str(_pc[_k]):
                    del _pc[_k]
            if node.get('propConfig') == {} \
                    and _had_pc \
                    and node.get('meta', {}).get('name'):
                del node['propConfig']
            for _ax in (node.get('props') or {}
                        ).get('yAxis') or []:
                _t = _ax.get('title') or {}
                if str(_t.get('text', '')).startswith(
                        'BT ('):
                    _t['text'] = _t['text'].replace(
                        'BT (', 'Bean Temp (', 1)
            for _v in node.values():
                _strip905(_v)
        elif isinstance(node, list):
            for _v in node:
                _strip905(_v)
    _strip905(_doc)
    view_ok = (json.loads(_lit_text) == _doc)
    check('builder sync: BatchesPanel literal matches '
          'the view file', view_ok)
    # HUNT-305 / HUNT-306 view guards.
    view = json.loads(view_file)

    def find(node, name):
        if isinstance(node, dict):
            if node.get('meta', {}).get('name') == name:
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

    table = find(view, 'SchedTable')
    cols = table['props']['columns']
    hidden_id = [x for x in cols if x.get('field') == 'id'
                 and x.get('visible') is False]
    check('HUNT-305 guard: SchedTable carries the id '
          'as a hidden column', len(hidden_id) == 1, cols)
    total = sum(x['width'] for x in cols
                if x.get('visible') is not False)
    check('HUNT-306 guard: SchedTable visible widths '
          'sum to at most 284', total <= 284, total)
    # Library fix shapes (the HUNT comment markers are
    # the unambiguous guards).
    check('HUNT-296 shape: FORM_INTS cap inside '
          'clamp_form_value',
          'min(2147483647.0, v)' in c and 'HUNT-296' in c)
    check('HUNT-297 shape: staged reads go through '
          '_staged_int',
          'def _staged_int' in b
          and "int(c.cmpA" not in b)
    check('HUNT-298 to 301 shape: schedule_roast '
          'validates the row, target ceiling present',
          'HUNT-298' in b
          and 'SCHEDULE_TARGET_MAX_G' in b)
    check('HUNT-302 shape: editor save and prefill '
          'clamp the int members', 'HUNT-302' in b)
    check('HUNT-303 shape: compare slots read '
          'strictly', 'HUNT-303' in b)
    check('HUNT-304 shape: defensive row reads',
          'HUNT-304' in b)


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native Ignition button components
    (ia.input.button), never labels or other display
    components with DOM event handlers faking a button.
    Scans every view in the project."""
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


SNIPPET_SCHED = """
    from roastery import batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    w = system.tag.writeBlocking
    ED = '[default]Roastery/ScheduleEditor'
    CB = '[default]Roastery/CurrentBatch'
    out = {}
    s = fake_self()
    w([ED + '/Bean', ED + '/TargetG', ED + '/Note'],
      ['Suite Bean', 250.0, 'suite note'])
    batches.schedule_editor_add(s)
    out['add_note'] = unicode(s.view.custom.schedNote)
    out['rows1'] = len(batches.schedule_rows())
    batches.schedule_editor_add(s)
    out['rows2'] = len(batches.schedule_rows())
    w([ED + '/TargetG'], [200000.0])
    batches.schedule_editor_add(s)
    out['ceiling_note'] = unicode(s.view.custom.schedNote)
    out['rows_after_ceiling'] = len(batches.schedule_rows())
    w([ED + '/TargetG'], [0.0])
    batches.schedule_editor_add(s)
    out['rows_after_zero'] = len(batches.schedule_rows())
    rows = batches.schedule_rows()
    s.view.custom.schedSelId = rows[0]['id']
    batches.schedule_toggle_done(s)
    out['after_done'] = unicode(
        sorted([r['done'] for r in batches.schedule_rows()]))
    batches.schedule_toggle_done(s)
    out['after_reopen'] = unicode(
        sorted([r['done'] for r in batches.schedule_rows()]))
    batches.schedule_delete(s)
    out['rows_after_delete'] = len(batches.schedule_rows())
    stale = rows[0]['id']
    s.view.custom.schedSelId = stale
    batches.schedule_toggle_done(s)
    out['stale_note'] = unicode(s.view.custom.schedNote)
    out['rows_after_stale'] = len(batches.schedule_rows())
    s.view.custom.schedSelId = batches.schedule_rows()[0]['id']
    batches.schedule_roast(s)
    vals = system.tag.readBlocking(
        [CB + '/BatchNumber', CB + '/BeanName',
         CB + '/ChargeWeightG'])
    out['ws'] = unicode([q.value for q in vals])
    out['after_roast'] = unicode(
        [(r['bean'], r['done'])
         for r in batches.schedule_rows()])
    for r in batches.schedule_rows():
        s.view.custom.schedSelId = r['id']
        batches.schedule_delete(s)
    out['rows_final'] = len(batches.schedule_rows())
    w([ED + '/Bean', ED + '/TargetG', ED + '/Note'],
      ['', 0.0, ''])
    RESULT = out
"""

SNIPPET_CORRUPT = """
    from roastery import batches
    class C(object):
        pass
    def fake_self():
        s = C()
        s.view = C()
        s.view.custom = C()
        return s
    CB = '[default]Roastery/CurrentBatch'
    out = {}
    s = fake_self()
    def ws():
        vals = system.tag.readBlocking(
            [CB + '/BatchNumber', CB + '/BeanName',
             CB + '/ChargeWeightG'])
        return unicode([q.value for q in vals])
    out['ws_before'] = ws()
    by_bean = dict((r['bean'], r)
                   for r in batches.schedule_rows())
    for key, bean in (('nan', 'Nan Bean'),
                      ('blank', ''),
                      ('huge', 'Huge Bean'),
                      ('done', 'Done Bean')):
        row = by_bean.get(bean)
        if row is None:
            out[key + '_note'] = 'ROW MISSING'
            continue
        s.view.custom.schedSelId = row['id']
        batches.schedule_roast(s)
        out[key + '_note'] = unicode(
            getattr(s.view.custom, 'schedNote', ''))
        out[key + '_done'] = unicode(
            [r['done'] for r in batches.schedule_rows()
             if r['id'] == row['id']])
    out['ws_after'] = ws()
    RESULT = out
"""

SNIPPET_H296 = """
    from roastery import core, batches
    class C(object):
        pass
    def fake_self(v):
        s = C()
        s.view = C()
        s.view.custom = C()
        s.view.custom.selBatchNumber = v
        return s
    CB = '[default]Roastery/CurrentBatch'
    out = {}
    out['clamp_year'] = core.clamp_form_value(
        'HarvestYear', 1e30)
    out['clamp_heat'] = core.clamp_form_value(
        'RoasterHeating', 1e30)
    out['clamp_year_neg'] = core.clamp_form_value(
        'HarvestYear', -1e30)
    doc = {'metadata': {}}
    batches._apply_form(doc, {'HarvestYear': 1e30,
                              'RoasterHeating': 1e30})
    out['apply_year'] = doc['metadata'].get('HarvestYear')
    out['apply_heat'] = doc['metadata'].get(
        'RoasterHeating')
    s = fake_self(9961)
    batches.roast_again(s)
    vals = system.tag.readBlocking(
        [CB + '/HarvestYear', CB + '/RoasterHeating',
         CB + '/BeanName'])
    out['again'] = unicode([q.value for q in vals])
    system.tag.writeBlocking(
        ['[default]Roastery/SelectedBatchNumber',
         batches.EDITOR_CREATE_TAG], [9961, False])
    data = batches.edit_form_data_for(fake_self(0))
    out['prefill_year'] = data.get('HarvestYear')
    out['prefill_heat'] = data.get('RoasterHeating')
    RESULT = out
"""

SNIPPET_H297 = """
    from roastery import batches
    class C(object):
        pass
    class E(object):
        pass
    def fake_self(v):
        s = C()
        s.view = C()
        s.view.custom = C()
        s.view.custom.selBatchNumber = v
        return s
    out = {}
    out['frac_selected'] = batches._selected_batch_number(
        fake_self(9901.9))
    out['frac_staged'] = batches._staged_number(
        fake_self(9901.9))
    out['int_float'] = batches._staged_number(
        fake_self(1042.0))
    out['frac_str'] = batches._staged_number(
        fake_self('1042.5'))
    s = fake_self(0)
    ev = E()
    ev.value = {'batch_number': 1042.9,
                'bean_name': 'Frac Bean'}
    batches.select_row(s, ev)
    out['selrow_frac'] = s.view.custom.selBatchNumber
    out['selrow_frac_label'] = unicode(
        s.view.custom.selLabel)
    ev2 = E()
    ev2.value = None
    try:
        batches.select_row(s, ev2)
        out['selrow_none'] = 'no raise, staged %r' % (
            s.view.custom.selBatchNumber,)
    except Exception as e:
        out['selrow_none'] = 'RAISED %r' % (e,)
    s2 = fake_self(0)
    try:
        batches.schedule_select_row(s2, ev2)
        out['schedsel_none'] = 'no raise, staged %r' % (
            s2.view.custom.schedSelId,)
    except Exception as e:
        out['schedsel_none'] = 'RAISED %r' % (e,)
    s3 = fake_self(0)
    s3.view.custom.cmpA = 1042.9
    s3.view.custom.cmpB = 0
    s3.view.custom.cmpC = 0
    batches.build_compare(s3)
    out['cmp_frac_caption'] = unicode(
        s3.view.custom.compareCaption)
    s3.view.custom.cmpA = 'junk'
    try:
        batches.build_compare(s3)
        out['cmp_junk'] = 'no raise: ' + unicode(
            s3.view.custom.compareCaption)
    except Exception as e:
        out['cmp_junk'] = 'RAISED %r' % (e,)
    RESULT = out
"""


def live_checks():
    unstage_fixtures()
    P.psql('TRUNCATE roast_schedule')
    r = run_snippet('sched', SNIPPET_SCHED)
    check('schedule: add note and first row',
          r['add_note'] == 'Scheduled: Suite Bean at 250 g.'
          and r['rows1'] == 1, r)
    check('schedule: duplicate bean allowed',
          r['rows2'] == 2, r['rows2'])
    check('HUNT-301: editor add refuses a target over '
          'the ceiling',
          r['ceiling_note'].startswith(
              'Target weight is too large')
          and r['rows_after_ceiling'] == 2, r)
    check('schedule: zero target refused',
          r['rows_after_zero'] == 2, r['rows_after_zero'])
    check('schedule: toggle done and reopen',
          r['after_done'] == '[False, True]'
          and r['after_reopen'] == '[False, False]', r)
    check('schedule: delete and stale id refusal',
          r['rows_after_delete'] == 1
          and r['stale_note'] == 'Select a schedule row '
          'first.' and r['rows_after_stale'] == 1, r)
    check('schedule: roast seeds the workspace at the '
          'next number',
          r['ws'] == "[1049, u'Suite Bean', 250.0]", r['ws'])
    check('schedule: roast checks the row off',
          r['after_roast'] == "[(u'Suite Bean', True)]",
          r['after_roast'])
    check('schedule: snippet cleanup empties the table',
          r['rows_final'] == 0, r['rows_final'])
    run_cleanup()

    # Corrupt rows straight into the table (hunter A's
    # fixtures): each must refuse at schedule_roast
    # without touching the workspace or its own state.
    P.psql("INSERT INTO roast_schedule (id, bean_name,"
           " target_g, note, done) VALUES "
           "(601, 'Nan Bean', 'NaN', '', false), "
           "(602, '', 250, '', false), "
           "(603, 'Huge Bean', 1e308, '', false), "
           "(604, 'Done Bean', 200, '', true)")
    r = run_snippet('corrupt', SNIPPET_CORRUPT)
    check('HUNT-298: a NaN target row refuses and '
          'stays open',
          'no usable target weight' in r['nan_note']
          and r['nan_done'] == '[False]', r)
    check('HUNT-299: an empty bean row refuses',
          'no bean name' in r['blank_note'], r)
    check('HUNT-301: a 1e308 target row refuses',
          'too large to be grams' in r['huge_note'], r)
    check('HUNT-300: a done row refuses to re-roast',
          'already done' in r['done_note']
          and r['done_done'] == '[True]', r)
    check('HUNT-298 to 301: the workspace is untouched '
          'by every refusal',
          r['ws_before'] == r['ws_after']
          and 'Ethiopia Guji' in r['ws_after'], r)
    P.psql('TRUNCATE roast_schedule')

    # HUNT-296 / HUNT-302: fixture batch whose stored
    # document carries 1e30 int members.
    doc = _clone_doc(9961, 'R45 Big Int Bean')
    meta = doc.setdefault('metadata', {})
    meta['BeanName'] = 'R45 Big Int Bean'
    meta['HarvestYear'] = 1e30
    meta['RoasterHeating'] = 1e30
    _insert_doc(9961, doc, 'R45 Big Int Bean')
    r = run_snippet('h296', SNIPPET_H296)
    check('HUNT-296: clamp caps the int members at '
          'the Int4 range',
          r['clamp_year'] == 2100
          and r['clamp_heat'] == 99
          and r['clamp_year_neg'] == 1900, r)
    check('HUNT-302: _apply_form stores the cap, not '
          'the oversized int',
          r['apply_year'] == 2100
          and r['apply_heat'] == 99, r)
    check('HUNT-296: Roast Again writes the cap to '
          'the Int4 tags',
          r['again'] == "[2100, 99, "
          "u'R45 Big Int Bean']", r['again'])
    check('HUNT-302: the editor prefill caps the '
          'stored oversized ints',
          r['prefill_year'] == 2100
          and r['prefill_heat'] == 99, r)
    unstage_fixtures()
    run_cleanup()

    r = run_snippet('h297', SNIPPET_H297)
    check('HUNT-297: a fractional staged number falls '
          'back, never truncates',
          r['frac_selected'] == 1042
          and r['frac_staged'] == 0, r)
    check('HUNT-297: integral float and string still '
          'read, fractional string misses',
          r['int_float'] == 1042 and r['frac_str'] == 0,
          r)
    check('HUNT-304: select_row on a fractional row '
          'stages no selection and no label',
          r['selrow_frac'] == 0
          and r['selrow_frac_label'] == '', r)
    check('HUNT-304: a value-less row click raises '
          'nothing in either handler',
          r['selrow_none'].startswith('no raise')
          and r['schedsel_none'].startswith('no raise'),
          r)
    check('HUNT-303: a fractional compare slot '
          'compares nothing instead of truncating',
          r['cmp_frac_caption'].startswith(
              'Pick at least one batch'), r)
    check('HUNT-303: a junk compare slot raises '
          'nothing', r['cmp_junk'].startswith('no raise'),
          r)
    run_cleanup()


def _sched_click(pg, text, kind):
    return pg.evaluate("""
    ([text, kind]) => {
      const leaves=[...document.querySelectorAll('*')]
        .filter(e=>e.children.length===0);
      const head=leaves.find(
        e=>(e.textContent||'').trim()==='Roast Schedule');
      const docY=el=>{let y=0,n=el;while(n){y+=n.offsetTop;
        n=n.offsetParent;}return y;};
      const hy=docY(head);
      let el;
      if (kind==='cell') {
        el=leaves.find(e=>(e.textContent||'')
          .includes(text)&&docY(e)>=hy-4);
      } else {
        el=[...document.querySelectorAll('button')].find(
          b=>(b.innerText||'').trim()===text
          &&docY(b)>=hy-4);
      }
      if(!el) return null;
      el.scrollIntoView({block:'center'});
      const r=el.getBoundingClientRect();
      return [r.x+r.width/2, r.y+r.height/2];
    }""", [text, kind])


_GRID_JS = """
() => {
  const heads=[...document.querySelectorAll('*')]
    .filter(e=>e.children.length===0
      &&(e.textContent||'').trim()==='Roast Schedule');
  const docY=el=>{let y=0,n=el;while(n){y+=n.offsetTop;
    n=n.offsetParent;}return y;};
  const hy=docY(heads[0]);
  const tbl=[...document.querySelectorAll(
    '[data-component="ia.display.table"]')].find(
    t=>t.getBoundingClientRect().width>10&&docY(t)>=hy-4);
  const grid=tbl.querySelector('.tablerss-grid')||tbl;
  const states=[...tbl.querySelectorAll('*')].filter(
    e=>e.children.length===0
    &&['To roast','Done'].includes(
      (e.textContent||'').trim()));
  return {sw: grid.scrollWidth, cw: grid.clientWidth,
          states: states.map(e=>e.textContent.trim())};
}"""


def ui_checks():
    """The HUNT-305 flow through real clicks (the one
    the library proofs cannot see: the row click event
    value only carries configured columns), plus the
    HUNT-306 grid fit at both check widths."""
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    P.psql('TRUNCATE roast_schedule')
    P.psql("INSERT INTO roast_schedule (id, bean_name,"
           " target_g, note, done) VALUES "
           "(501, 'Probe A', 200, 'a note', false), "
           "(502, 'Probe B', 220, 'b note', false)")
    P.write_tags([(TM, 'Dark')])
    try:
        with sync_playwright() as pw:
            b = R5.launch(pw)
            ctx = b.new_context(
                viewport={'width': 360, 'height': 900})
            pg = R5.open_page(ctx, '/log')
            pg.wait_for_timeout(3000)
            g = pg.evaluate(_GRID_JS)
            check('HUNT-306: schedule grid fits its '
                  'viewport at 360 (no mid-letter clip)',
                  g['sw'] <= g['cw']
                  and 'To roast' in g['states'], g)
            xy = _sched_click(pg, 'Probe A', 'cell')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(1200)
            xy = _sched_click(pg, 'Roast', 'btn')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(3000)
            vals = P.read_tags(
                [B + '/BeanName', B + '/ChargeWeightG',
                 B + '/BatchNumber'])
            check('HUNT-305: Roast through real clicks '
                  'seeds the workspace',
                  vals[0] == 'Probe A' and vals[1] == 200.0
                  and vals[2] == 1049, vals)
            check('HUNT-305: Roast checks the row off',
                  P.psql('SELECT done FROM roast_schedule '
                         'WHERE id=501') == 't')
            pg.goto(pg.url.split('/data/')[0]
                    + '/data/perspective/client/Roastery'
                    '/log')
            # Round 107: the Log page mount outlasts
            # the old fixed 3 s wait; wait on the
            # schedule card itself before clicking.
            pg.get_by_text('Roast Schedule').first.wait_for(
                timeout=30000)
            pg.wait_for_timeout(1500)
            xy = _sched_click(pg, 'Probe B', 'cell')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(1200)
            xy = _sched_click(pg, 'Done', 'btn')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(1500)
            check('HUNT-305: Done toggles the row on',
                  P.psql('SELECT done FROM roast_schedule '
                         'WHERE id=502') == 't')
            xy = _sched_click(pg, 'Probe B', 'cell')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(1200)
            # Round 53 (HUNT-384): with the row done and
            # reselected, the toggle button reads Reopen;
            # the second toggle goes through that label.
            xy = _sched_click(pg, 'Reopen', 'btn')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(1500)
            check('HUNT-305: Done toggles the row back '
                  'off',
                  P.psql('SELECT done FROM roast_schedule '
                         'WHERE id=502') == 'f')
            xy = _sched_click(pg, 'Probe B', 'cell')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(1200)
            xy = _sched_click(pg, 'Remove', 'btn')
            pg.mouse.click(xy[0], xy[1])
            pg.wait_for_timeout(1500)
            check('HUNT-305: Remove deletes the row',
                  P.psql('SELECT count(*) FROM '
                         'roast_schedule WHERE id=502')
                  == '0')
            pg.screenshot(
                path=os.path.join(
                    SHOTS, 'r45-suite-sched-dark-360.png'))
            ctx2 = b.new_context(
                viewport={'width': 320, 'height': 900})
            pg2 = R5.open_page(ctx2, '/log')
            pg2.wait_for_timeout(3000)
            g2 = pg2.evaluate(_GRID_JS)
            check('HUNT-306: schedule grid fits its '
                  'viewport at 320',
                  g2['sw'] <= g2['cw'], g2)
            b.close()
    finally:
        P.psql('TRUNCATE roast_schedule')
        P.write_tags([(TM, 'System')])
        run_cleanup()


def final_state_checks():
    counts = {}
    for label, q in (
            ('batches', 'SELECT count(*) FROM batches'),
            ('series', 'SELECT count(*) FROM '
             'batch_series'),
            ('events', 'SELECT count(*) FROM '
             'batch_events'),
            ('stock', 'SELECT count(*) FROM bean_stock'),
            ('blends', 'SELECT count(*) FROM '
             'blend_recipes'),
            ('schedule', 'SELECT count(*) FROM '
             'roast_schedule')):
        counts[label] = (P.psql(q) or '').strip()
    check('final state: 7 batches, 101 series, 0 '
          'events, stock, blends and schedule empty',
          counts == {'batches': '7', 'series': '101',
                     'events': '0', 'stock': '0',
                     'blends': '0', 'schedule': '0'},
          counts)
    check('final state: workspace tags at defaults',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag(SEL) == 1042
          and P.tag(TM) == 'System'
          and P.tag(B + '/RoRDeltaSpanSec') == 20
          and P.tag(B + '/AucBegin') == 'TP'
          and P.tag(B + '/BeanName') == 'Ethiopia Guji'
          and P.tag(B + '/CustomEvent1Name') == ''
          and P.tag(B + '/CustomEvent2Name') == ''
          and P.tag(B + '/CustomEvent3Name') == ''
          and P.tag(B + '/CustomEvent4Name') == ''
          and P.tag(B + '/ChargeWeightG') == 200.0
          and P.tag(B + '/HarvestYear') == 2025
          and P.tag(B + '/RoasterHeating') == 0
          and P.tag(B + '/TargetPlanJson') == ''
          and P.tag('[default]Roastery/BackgroundLabel')
          == '',
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(SEL), P.tag(TM), P.tag(B + '/BeanName'),
           P.tag('[default]Roastery/BackgroundLabel')))
    check('final state: calculator, editors at '
          'defaults including ScheduleEditor',
          P.tag(CALC + '/BlendTotalG') == 200.0
          and P.tag(CALC + '/BlendPct1') == 50.0
          and P.tag(CALC + '/BlendPct2') == 50.0
          and P.tag(CALC + '/BlendPct3') == 0.0
          and P.tag(CALC + '/BlendName1') == ''
          and P.tag(BLENDED + '/Name') == ''
          and P.tag(STOCKED + '/Name') == ''
          and P.tag(STOCKED + '/Grams') == 0.0
          and P.tag(SCHEDED + '/Bean') == ''
          and P.tag(SCHEDED + '/TargetG') == 0.0
          and P.tag(SCHEDED + '/Note') == '',
          (P.tag(CALC + '/BlendTotalG'),
           P.tag(BLENDED + '/Name'),
           P.tag(STOCKED + '/Name'),
           P.tag(SCHEDED + '/Bean'),
           P.tag(SCHEDED + '/TargetG')))


def main():
    static_checks()
    button_rule_checks()
    live_checks()
    ui_checks()
    final_state_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
