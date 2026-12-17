#!/usr/bin/env python3
"""Round 49 fresh hunt verification.

THE HUNT: the batch lifecycle and the Log page. Batch
create / edit / save / delete flows, delete cascades
across series, events, stock deductions and schedule
rows, duplicate batch numbers and number reuse after
delete, the batch list under many batches, the edit
slide over's recompute with hostile values, and the
Docker packaging parity surface (static comparison).

HUNT-324 (hunter A, medium): deleting a saved batch
never refunded its round 41 stock deduction, so the
stock table silently diverged from the log.
delete_batch now refunds the batch's recorded charge
weight to its recorded bean through the new
stock_refund (best effort, and only onto a stock row
that still exists, so a delete can never fabricate
stock). The .alog import compensation delete passes
settle_stock=False: an imported batch was never
deducted, and a refund there would fabricate grams.

HUNT-325 (hunter A, medium; hunter B's stale row is
the same family): confirm_delete cleared only the Log
view's staged props. The SelectedBatchNumber tag, the
staged DetailDocJson / DetailDS and a ghost sourced
from the deleted batch all survived, BatchDetail
opened titling the dead batch, and its three export
handlers raised 'Batch N is not in the log.' uncaught.
confirm_delete now unstages the batch everywhere (tag
to 0, detail staging emptied, ghost cleared when its
label names the batch), and the export handlers are
guarded with a toast besides.

HUNT-326 (hunter A, medium-low): Use as Ghost on a
deleted batch staged an empty ghost (curve '[]',
drop -1) and navigated to the Roast page.
set_background now refuses a missing batch the way
Roast Again does.

HUNT-327 (hunter A): press rows for a deleted batch
resurrect through the PressSlots reconciler, because
delete_batch does not evict the batch's ring slots.
HELD, not fixed: ring clearing in the app is the
HUNT-53 fix, which stays unbuilt awaiting Eric's
word; the lab mitigation (clear the slots before
deleting event rows) stands. Recorded here so the
decision is explicit; no check asserts the held
behavior either way.

HUNT-328 (hunter A, low): get_batch and delete_batch
converted with bare int(), which truncates, so
get_batch(9903.9) returned batch 9903 and
delete_batch(9903.9) deleted it. Both now read
through _batch_number_or_none, the HUNT-297
integral-or-miss rule.

HUNT-329 and HUNT-330 (hunter A): _apply_form fed
text members to core.coerce raw, whose text branch
is str(value): a container payload stored its Python
repr as the bean name (the HUNT-282 leak, still open
on this path), and a padded name stored its padding
into the bean_name column. A non-string text value
now reads as absent (the _text rule) and a string is
trimmed on save, the stock / schedule / blend editor
rule.

HUNT-331: DISMISSED. A temp-only edit on a batch
whose stored events are out of order is refused,
because _apply_events validates the merged document.
The refusal is visible and specific, the same submit
can repair the times (the editor is the repair
surface), and the app's own paths never store an
out-of-order document; silently saving into one
would persist phases that cannot be recomputed.

HUNT-332 (hunter A, medium): _update_submit had no
stock call at all, so editing a saved batch's charge
weight or bean name never settled the deduction.
_stock_settle_edit now settles it (bean change:
refund old in full, deduct new in full; same bean:
settle the delta), reading the old bean and weight
from primitives captured BEFORE _apply_form runs,
because _apply_form mutates the document in place
(the first version of this fix compared the new
document against itself and settled nothing; the
live proof caught it).

HUNT-333 (hunter A): a deleted batch's number is
reused by the next untaken number rule (HUNT-86,
by design); the harm was the stale ghost and detail
staging bleeding into the reused number, which the
HUNT-325 unstaging removes. Proven below: after the
delete, New Roast reuses the number with a clean
background and no staged detail.

HUNT-334 (hunter B, HIGH): the deleted batch stayed
in the visible phone table, selectable, editable and
re-deletable, because refresh_table refreshed only
the desktop BatchTable while the phone widths render
BatchTablePhone / BatchTableFullPhone. All three
tables refresh now. open_editor also refuses a
selection whose batch no longer exists instead of
opening a blank editor.

HUNT-335 (hunter B, medium): the batch table column
headers did not sort (no column was marked
sortable), so a long log offered only the pager.
Every column of the three batch tables is sortable
now; proven through real header clicks.

HUNT-336 (hunter B, low-medium): at 320 the delete
confirm banner's label truncated and its Confirm
Delete button wrapped to two lines, growing the
banner. The banner label is the short question now
('Delete batch N?'; the full sentence already stands
in the selection note below it), and banner buttons
never wrap or shrink (advanced stylesheet).

HUNT-337 (hunter B, low): the phone table's 'Drop
(F)' header grazed the right edge at 360 and 320:
the columns summed to exactly the 284 px grid, so
the table's scrollbar grazed the last header. The
widths now sum to 268 (50 / 94 / 64 / 60).

HUNT-338 (hunter B, low): the editor rendered its
refusal notes in the success green. The submit paths
now set an editNoteKind ('ok', 'error' or neutral)
through _set_edit_note, and the EditNoteLabel's
style classes bind on it (roast-note-success,
roast-note-error, roast-note), with the line
reserved in every kind.

HUNT-339: DISMISSED. The All columns phone table is
an opt-in wide table; its inner horizontal scroll
is its design (the default phone table is the
narrow-optimized surface and is clean at 320).

HUNT-340 (hunter B, low): creating with a missing
bean name left Save disabled with only the required
asterisk as a cue. The create editor now states the
requirement up front in its note (neutral kind).

DOCKER PARITY (static): the packaged init SQL and
scripts/setup_roastery_db.py carry the same six
application tables, the press_counter unique index
and the series FK cascade; the repo project and the
gateway both serve 24 named queries. Verified in
static_checks.

Checks: the fix proofs at the library level (324,
325, 326, 328, 329, 330, 332, 333, 338 kinds), the
Log page through real clicks (334, 335, 336, 337,
338 color, 340), static guards (view shape, builder
sync, Docker parity), the button rule guard, and
the clean final state.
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
SHOTS = os.path.join(LAB, 'r49-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
BLENDED = '[default]Roastery/BlendEditor'
SCHEDED = '[default]Roastery/ScheduleEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
SLOTS = '[default]Roastery/PressSlots/Slot%02d'
BGL = '[default]Roastery/BackgroundLabel'
BGJ = '[default]Roastery/BackgroundCurveJson'
DJ = '[default]Roastery/DetailDocJson'
LIB_FIXTURES = [9949, 9950, 9951, 9952, 9953, 9954, 9955]
UI_FIXTURES = [2101, 2102, 2103, 2104]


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
    path = '/tmp/r49_%s.jy' % name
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


def _clone_doc(number, bean_name=None, weight=None):
    raw = P.psql("SELECT data::text FROM batches "
                 "WHERE batch_number = 1042")
    doc = json.loads(raw)
    doc['batchNumber'] = number
    doc['artisan'] = {}
    # HUNT-363 (polish round 52): these clones stand in
    # for batches saved through the app whose stock
    # deduction stands, which since round 52 is exactly
    # a document carrying stockDeducted. Without the
    # flag the HUNT-324/HUNT-332 settlement checks
    # below would be testing the unflagged path round
    # 52 deliberately closed.
    doc['stockDeducted'] = True
    if bean_name is not None:
        doc['beanName'] = bean_name
        doc.setdefault('metadata', {})['BeanName'] = bean_name
    if weight is not None:
        doc.setdefault('metadata', {})['ChargeWeightG'] = weight
    return doc


def _insert_doc(number, doc, bean_name, series=False,
                roast_start=None):
    payload = json.dumps(doc).replace("'", "''")
    start = ("'%s'::timestamptz" % roast_start) if roast_start \
        else 'roast_start'
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data)"
           " SELECT %d, %s, roast_end, '%s',"
           " drop_temp_f, '%s'::jsonb FROM batches"
           " WHERE batch_number = 1042"
           % (number, start, bean_name.replace("'", "''"),
              payload))
    if series:
        P.psql("INSERT INTO batch_series (batch_number,"
               " t_offset_sec, bean_temp_f) SELECT %d,"
               " t_offset_sec, bean_temp_f FROM batch_series"
               " WHERE batch_number = 1042" % number)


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


def _view(name):
    return json.loads(src(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/%s/view.json' % name))


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            for n in _walk(v):
                yield n
    elif isinstance(node, list):
        for v in node:
            for n in _walk(v):
                yield n


def _named(name, root):
    for n in _walk(root):
        if (n.get('meta') or {}).get('name') == name:
            return n
    return None


def static_checks():
    check('builder sync: CORE_CODE, BATCHES_CODE, '
          'ARTISAN_CODE and STYLESHEET_CSS literals match '
          'the repo files',
          _builder_literal('BATCHES_CODE') == src(BATCHES)
          and _builder_literal('CORE_CODE') == src(CORE)
          and _builder_literal('ARTISAN_CODE') == src(ARTISAN)
          and _builder_literal('STYLESHEET_CSS') == src(
              PROJ + '/com.inductiveautomation.perspective'
              '/stylesheet/stylesheet.css'))
    panel = _view('BatchesPanel')
    for tname in ('BatchTable', 'BatchTablePhone',
                  'BatchTableFullPhone'):
        t = _named(tname, panel['root'])
        cols = t['props']['columns']
        check('HUNT-335: %s columns all sortable' % tname,
              all(c.get('sortable') is True for c in cols),
              [c.get('field') for c in cols
               if c.get('sortable') is not True])
    phone = _named('BatchTablePhone', panel['root'])
    widths = [c['width'] for c in phone['props']['columns']]
    check('HUNT-337: phone table widths sum to 268 '
          '(50/94/64/60 against the 284 grid)',
          widths == [50, 94, 64, 60], widths)
    label = _named('ConfirmLabel', panel['root'])
    expr = label['propConfig']['props.text']['binding'][
        'config']['expression']
    check('HUNT-336: confirm banner label is the short '
          'question', expr == "'Delete batch ' + "
          "{view.custom.selBatchNumber} + '?'", expr)
    edit = _view('BatchEdit')
    note = _named('EditNoteLabel', edit['root'])
    classes_expr = note['propConfig'][
        'props.style.classes']['binding']['config'][
            'expression']
    check('HUNT-338: editor note classes bind on '
          'editNoteKind, custom prop declared',
          'editNoteKind' in classes_expr
          and 'roast-note-error' in classes_expr
          and edit['custom'].get('editNoteKind') == '',
          classes_expr)
    sc = (PROJ + '/com.inductiveautomation.perspective'
          '/style-classes')
    have = sorted(os.listdir(sc))
    check('HUNT-338: roast-note-error and '
          'roast-note-editor style classes exist',
          'roast-note-error' in have
          and 'roast-note-editor' in have, have[-6:])
    css = src(PROJ + '/com.inductiveautomation.perspective'
              '/stylesheet/stylesheet.css')
    check('HUNT-336/338: stylesheet carries the banner '
          'button nowrap rule and the note reserves',
          '.psc-roast-banner .psc-roast-btn' in css
          and '.psc-roast-note-error' in css
          and '.psc-roast-note-editor' in css)
    # Docker parity (static): both DDL paths carry the
    # six application tables, the cascade and the
    # press_counter dedupe index; the named query sets
    # match at 24 in the repo and on the gateway.
    init_sql = src(REPO + '/roastery/services/db/init/'
                   '02-roastery-app-tables.sql')
    setup_py = src(REPO + '/roastery/scripts/'
                   'setup_roastery_db.py')
    tables = ('batches', 'batch_series', 'batch_events',
              'bean_stock', 'blend_recipes', 'roast_schedule')
    check('docker parity: init SQL and setup script '
          'both define the six tables, the series FK '
          'cascade and the press_counter unique index',
          all(('CREATE TABLE IF NOT EXISTS %s' % t) in init_sql
              and ('CREATE TABLE IF NOT EXISTS %s' % t) in setup_py
              for t in tables)
          and 'ON DELETE CASCADE' in init_sql
          and 'ON DELETE CASCADE' in setup_py
          and 'batch_events_press_counter_uidx' in init_sql
          and 'batch_events_press_counter_uidx' in setup_py)
    import glob
    repo_nq = glob.glob(PROJ + '/ignition/named-query'
                        '/Roastery/*/*/resource.json')
    gw_nq = glob.glob(GW + '/ignition/named-query'
                      '/Roastery/*/*/resource.json')
    check('docker parity: 24 named queries in the repo '
          'project and on the gateway',
          len(repo_nq) == 24 and len(gw_nq) == 24,
          (len(repo_nq), len(gw_nq)))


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



def _stock(bean):
    v = P.psql("SELECT stock_g FROM bean_stock "
               "WHERE bean_name = '%s'"
               % bean.replace("'", "''"))
    return v.strip() if v else None


def live_checks():
    for n in LIB_FIXTURES:
        P.psql('DELETE FROM batches WHERE batch_number = %d' % n)
    P.psql('TRUNCATE bean_stock')

    # HUNT-328: strict number reads.
    _insert_doc(9949, _clone_doc(9949, 'Proof Bean', 200.0),
                'Proof Bean')
    P.psql("INSERT INTO bean_stock VALUES ('Proof Bean', 500)")
    r = run_snippet('strict', """
        import roastery.batches as B
        got = B.get_batch(9949.9)
        dele = B.delete_batch(9949.9)
        still = B.get_batch(9949) is not None
        RESULT = {'got_none': got is None, 'del': dele,
                  'still': still}
    """)
    check('HUNT-328: get_batch(9949.9) is a miss, '
          'delete_batch(9949.9) deletes nothing',
          r['got_none'] and r['del'] == 0 and r['still'], r)

    # HUNT-324: delete refunds; no row, no fabrication.
    r = run_snippet('refund', """
        import roastery.batches as B
        RESULT = {'del': B.delete_batch(9949)}
    """)
    check('HUNT-324: deleting a saved batch refunds '
          'its deduction (500 -> 700)',
          r['del'] == 1 and _stock('Proof Bean') == '700',
          (r, _stock('Proof Bean')))
    _insert_doc(9950, _clone_doc(9950, 'NoRow Bean', 200.0),
                'NoRow Bean')
    r = run_snippet('refund2', """
        import roastery.batches as B
        RESULT = {'del': B.delete_batch(9950)}
    """)
    check('HUNT-324: a delete with no stock row '
          'fabricates no stock',
          r['del'] == 1 and _stock('NoRow Bean') is None, r)

    # HUNT-329 / HUNT-330: form text members.
    r = run_snippet('form', """
        import roastery.batches as B
        doc = {'metadata': {'BeanName': 'Orig',
                            'Origin': 'KeepMe',
                            'ChargeWeightG': 200.0},
               'beanName': 'Orig'}
        out = B._apply_form(doc, {'BeanName': ['Evil', 'List'],
                                  'Origin': {'a': 1}})
        kept = out['metadata']['BeanName'] == 'Orig' \\
            and out['metadata']['Origin'] == 'KeepMe'
        doc2 = {'metadata': {'BeanName': 'Orig'},
                'beanName': 'Orig'}
        out2 = B._apply_form(doc2,
                             {'BeanName': '  Padded Bean  '})
        RESULT = {'kept': kept,
                  'bean': out2['metadata']['BeanName'],
                  'col': out2['beanName']}
    """)
    check('HUNT-329: container text in the editor form '
          'reads as absent, never a stored repr',
          r['kept'], r)
    check('HUNT-330: a padded bean name is trimmed on '
          'save, metadata and column alike',
          r['bean'] == 'Padded Bean'
          and r['col'] == 'Padded Bean', r)

    # HUNT-332 / HUNT-338: edit settlement and note kinds.
    _insert_doc(9952, _clone_doc(9952, 'Settle Bean', 250.0),
                'Settle Bean')
    P.psql("INSERT INTO bean_stock VALUES ('Settle Bean', 750)")
    P.psql("INSERT INTO bean_stock VALUES ('Settle Bean 2', 300)")
    P.write_tags([(SEL, 9952)])
    r = run_snippet('editweight', """
        import roastery.batches as B
        B._update_submit(self, {'ChargeWeightG': 400.0})
        RESULT = {'note': self.view.custom.editNote,
                  'kind': self.view.custom.editNoteKind}
    """)
    # HUNT-524 (polish round 76): the editor note
    # names the stock outcome now.
    check('HUNT-332: a charge weight edit settles the '
          'delta (750 -> 600) and notes ok',
          r['note'] == ('Saved batch 9952. Stock: '
                        'deducted 150 g more.')
          and r['kind'] == 'ok'
          and _stock('Settle Bean') == '600',
          (r, _stock('Settle Bean')))
    r = run_snippet('editrename', """
        import roastery.batches as B
        B._update_submit(self, {'BeanName': 'Settle Bean 2'})
        RESULT = {'note': self.view.custom.editNote}
    """)
    check('HUNT-332: a bean rename refunds the old bean '
          'in full (600 -> 1000) and deducts the new '
          '(300 -> 0 at the floor)',
          _stock('Settle Bean') == '1000'
          and _stock('Settle Bean 2') == '0',
          (_stock('Settle Bean'), _stock('Settle Bean 2')))
    r = run_snippet('editrefuse', """
        import roastery.batches as B
        B._update_submit(self, {'Ev_fcStart_t': '07:00',
                                'Ev_drop_t': '06:00'})
        RESULT = {'note': self.view.custom.editNote,
                  'kind': self.view.custom.editNoteKind}
    """)
    check('HUNT-338: a refused edit notes the error '
          'kind and saves nothing',
          r['kind'] == 'error'
          and 'Nothing was saved' in r['note'], r)

    # HUNT-326: ghost refusal for a deleted batch.
    P.write_tags([(SEL, 9948)])
    run_snippet('bgclear', """
        from roastery import core
        core.clear_background()
        RESULT = {'ok': True}
    """)
    run_snippet('ghostrefuse', """
        import roastery.batches as B
        B.set_background(self)
        RESULT = {'done': True}
    """)
    vals = P.read_tags([BGL, BGJ])
    check('HUNT-326: Use as Ghost on a deleted batch '
          'stages nothing',
          vals[0] in ('', None) and vals[1] in ('', None),
          vals)

    # HUNT-325: confirm_delete unstages everywhere.
    _insert_doc(9953, _clone_doc(9953, 'Stage Bean', 200.0),
                'Stage Bean', series=True)
    run_snippet('stage', """
        import roastery.batches as B
        ok = B.stage_detail(9953)
        B.set_background(self)
        RESULT = {'staged': ok}
    """)
    vals = P.read_tags([SEL, BGL, DJ])
    check('setup: detail and ghost staged for 9953',
          vals[0] == 9953 and '9953' in (vals[1] or '')
          and bool(vals[2]), vals)
    r = run_snippet('confirmdel', """
        import roastery.batches as B
        self.view.custom.selBatchNumber = 9953
        B.confirm_delete(self)
        RESULT = {'note': self.view.custom.selNote}
    """)
    vals = P.read_tags([SEL, BGL, BGJ, DJ])
    gone = P.psql('SELECT count(*) FROM batches '
                  'WHERE batch_number = 9953').strip()
    check('HUNT-325: confirm_delete unstages the batch '
          '(selection 0, ghost and detail cleared)',
          gone == '0' and vals[0] == 0
          and vals[1] in ('', None)
          and vals[2] in ('', None)
          and vals[3] in ('', None),
          (gone, vals, r))

    # HUNT-333: the reused number starts clean. The
    # workspace sits at the just-saved number (the
    # HUNT-86 untaken rule keeps a staged number that
    # is ahead of the database max).
    _insert_doc(9955, _clone_doc(9955, 'Reuse Bean', 200.0),
                'Reuse Bean', series=True)
    P.write_tags([(B + '/BatchNumber', 9955)])
    run_snippet('stage2', """
        import roastery.batches as B
        B.stage_detail(9955)
        B.set_background(self)
        RESULT = {'ok': True}
    """)
    run_snippet('confirmdel2', """
        import roastery.batches as B
        self.view.custom.selBatchNumber = 9955
        B.confirm_delete(self)
        RESULT = {'note': self.view.custom.selNote}
    """)
    run_snippet('newroast', """
        import roastery.batches as B
        B.new_roast(self)
        RESULT = {'ok': True}
    """)
    vals = P.read_tags([B + '/BatchNumber', BGL, DJ])
    check('HUNT-333: New Roast reuses the deleted max '
          'number with no ghost or detail bleed',
          vals[0] == 9955 and vals[1] in ('', None)
          and vals[2] in ('', None), vals)
    run_snippet('resetws', """
        from roastery import core
        core.reset_batch()
        RESULT = {'ok': True}
    """)



_NUMBERS_JS = """
() => {
  const tbls=[...document.querySelectorAll(
    '[data-component="ia.display.table"]')]
    .filter(t=>{const r=t.getBoundingClientRect();
      return r.width>100 && r.height>200;});
  if(!tbls.length) return [];
  const tbl=tbls[0];
  const tx=tbl.getBoundingClientRect().x;
  const cells=[...tbl.querySelectorAll('*')]
    .filter(e=>e.children.length===0
      &&/^[\\d,]+$/.test((e.textContent||'').trim())
      &&e.getBoundingClientRect().x-tx<45)
    .map(e=>({s:(e.textContent||'').trim(),
              y:e.getBoundingClientRect().y}));
  cells.sort((a,b)=>a.y-b.y);
  return cells.map(c=>c.s);
}
"""

_HEADER_FIT_JS = """
() => {
  const tbls=[...document.querySelectorAll(
    '[data-component="ia.display.table"]')]
    .filter(t=>{const r=t.getBoundingClientRect();
      return r.width>100 && r.height>200;});
  if(!tbls.length) return null;
  const tbl=tbls[0];
  const tr=tbl.getBoundingClientRect();
  const cells=[...tbl.querySelectorAll(
    '.ia_table__head__header__cell')]
    .filter(e=>(e.textContent||'').trim()==='Drop (F)');
  if(!cells.length) return null;
  const cell=cells[0];
  const content=cell.querySelector('.content')||cell;
  const cr=content.getBoundingClientRect();
  const hr=tbl.querySelector('.ia_table__head__header')
    .getBoundingClientRect();
  return {cellRight: cr.right, headRight: hr.right,
          tblRight: tr.right, tblSw: tbl.scrollWidth,
          tblCw: tbl.clientWidth};
}
"""


def _click_in_table(pg, text):
    """Click the deepest element carrying exactly this
    text inside the visible batch table (header labels
    live in elements that also hold the sort icon, so a
    leaf-only search misses them)."""
    xy = pg.evaluate("""
    (text) => {
      const tbls=[...document.querySelectorAll(
        '[data-component="ia.display.table"]')]
        .filter(t=>{const r=t.getBoundingClientRect();
          return r.width>100 && r.height>200;});
      if(!tbls.length) return null;
      const tbl=tbls[0];
      const els=[...tbl.querySelectorAll('*')]
        .filter(e=>(e.textContent||'').trim()===text);
      if(!els.length) return null;
      els.sort((a,b)=>a.querySelectorAll('*').length
                    -b.querySelectorAll('*').length);
      const el=els[0];
      el.scrollIntoView({block:'center'});
      const r=el.getBoundingClientRect();
      return [r.x+r.width/2, r.y+r.height/2];
    }""", text)
    if xy:
        pg.mouse.click(xy[0], xy[1])
    return xy


def ui_checks():
    """The Log page through real clicks: the phone
    table refresh on delete (HUNT-334), header sorting
    (HUNT-335), the confirm banner at 320 (HUNT-336),
    the phone header fit (HUNT-337), the editor note
    color (HUNT-338) and the create hint (HUNT-340)."""
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    for n in UI_FIXTURES:
        P.psql('DELETE FROM batches WHERE batch_number = %d' % n)
    _insert_doc(2101, _clone_doc(2101, 'Zulu Delete', 200.0),
                'Zulu Delete', series=True,
                roast_start='2026-06-01T10:00:00+00:00')
    _insert_doc(2102, _clone_doc(2102, 'Editor Bean', 200.0),
                'Editor Bean', series=True,
                roast_start='2026-06-02T10:00:00+00:00')
    _insert_doc(2103, _clone_doc(2103, 'Sort Alpha', 200.0),
                'Sort Alpha', roast_start='2026-01-01T10:00:00+00:00')
    _insert_doc(2104, _clone_doc(2104, 'Sort Charlie', 200.0),
                'Sort Charlie',
                roast_start='2026-12-01T10:00:00+00:00')
    P.write_tags([(TM, 'Dark')])
    try:
        with sync_playwright() as pw:
            b = R5.launch(pw)
            ctx = b.new_context(
                viewport={'width': 320, 'height': 1000})
            pg = R5.open_page(ctx, '/log')
            pg.wait_for_timeout(3000)
            fit = pg.evaluate(_HEADER_FIT_JS)
            check('HUNT-337: phone table header fits at '
                  '320 (the Drop (F) header cell and the '
                  'header row end inside the table, no '
                  'horizontal scroll)', fit is not None
                  and fit['cellRight'] <= fit['tblRight'] + 1
                  and fit['headRight'] <= fit['tblRight'] + 1
                  and fit['tblSw'] <= fit['tblCw'] + 1,
                  fit)
            before = pg.evaluate(_NUMBERS_JS)
            xy = _click_in_table(pg, 'Batch')
            pg.wait_for_timeout(1500)
            asc = pg.evaluate(_NUMBERS_JS)
            xy2 = _click_in_table(pg, 'Batch')
            pg.wait_for_timeout(1500)
            desc = pg.evaluate(_NUMBERS_JS)
            nums = lambda ss: [int(s.replace(',', ''))
                               for s in ss]
            check('HUNT-335: Batch header click sorts '
                  'ascending, second click descending',
                  bool(xy) and bool(xy2)
                  and nums(asc) == sorted(nums(asc))
                  and nums(desc) == sorted(nums(desc),
                                            reverse=True)
                  and nums(asc) != nums(before), 
                  {'before': before[:4], 'asc': asc[:4],
                   'desc': desc[:4]})
            # Delete flow on the phone table. The row
            # click races the sort re-render, so verify
            # the selection landed and retry.
            for _try in range(3):
                _click_in_table(pg, '2,101')
                pg.wait_for_timeout(1500)
                if P.tag(SEL) == 2101:
                    break
            pg.get_by_role('button', name='Delete') \
                .first.click(timeout=15000)
            pg.wait_for_timeout(1200)
            banner = pg.evaluate("""
            () => {
              const leaves=[...document.querySelectorAll('*')]
                .filter(e=>e.children.length===0);
              const lab=leaves.find(e=>(e.textContent||'')
                .trim()==='Delete batch 2101?');
              const btn=[...document.querySelectorAll('button')]
                .find(e=>(e.innerText||'').trim()
                  ==='Confirm Delete');
              if(!lab || !btn) return null;
              const r=btn.getBoundingClientRect();
              return {label: true, btnH: r.height,
                      btnText: btn.innerText};
            }""")
            check('HUNT-336: confirm banner at 320 shows '
                  'the short question and a one-line '
                  'Confirm Delete button',
                  banner is not None and banner['label']
                  and banner['btnH'] <= 44
                  and '\n' not in banner['btnText'].strip(),
                  banner)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r49-confirm-banner-dark-320.png'))
            pg.get_by_role('button', name='Confirm Delete') \
                .first.click(timeout=15000)
            pg.wait_for_timeout(3000)
            after = pg.evaluate(_NUMBERS_JS)
            sel = P.tag(SEL)
            check('HUNT-334: the deleted row leaves the '
                  'visible phone table and the selection '
                  'tag clears',
                  '2,101' not in after and sel == 0,
                  {'after': after[:4], 'sel': sel})
            pg.screenshot(path=os.path.join(
                SHOTS, 'r49-after-delete-dark-320.png'))
            ctx.close()

            ctx = b.new_context(
                viewport={'width': 360, 'height': 1000})
            pg = R5.open_page(ctx, '/log')
            pg.wait_for_timeout(3000)
            for _try in range(3):
                _click_in_table(pg, '2,102')
                pg.wait_for_timeout(1500)
                if P.tag(SEL) == 2102:
                    break
            pg.get_by_role('button', name='Edit') \
                .first.click(timeout=15000)
            pg.wait_for_timeout(3500)
            # Hostile edit: FC Start (05:00) after the
            # stored Drop (00:19 on the seed clone).
            inp = pg.locator('#Ev_fcStart_t')
            inp.scroll_into_view_if_needed(timeout=15000)
            inp.fill('05:00', timeout=15000)
            pg.wait_for_timeout(400)
            filled = inp.input_value()
            check('setup: editor opened and the FC '
                  'Start time field filled',
                  filled == '05:00', filled)
            dock = pg.locator('.docked-view-right')
            dock.get_by_role('button', name='Save Batch') \
                .first.click(timeout=15000)
            pg.wait_for_timeout(2500)
            note = pg.evaluate("""
            () => {
              const leaf=[...document.querySelectorAll('*')]
                .find(e=>e.children.length===0
                  &&(e.textContent||'')
                    .includes('Nothing was saved'));
              if(!leaf) return null;
              return {text: leaf.textContent.trim(),
                      color: getComputedStyle(leaf).color};
            }""")
            check('HUNT-338: the refusal note renders in '
                  'the error red, not the success green',
                  note is not None
                  and note['color'] == 'rgb(220, 38, 38)',
                  note)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r49-editor-refusal-dark-360.png'))
            dock.get_by_role('button', name='Close') \
                .first.click(timeout=15000)
            pg.wait_for_timeout(1500)
            pg.get_by_role('button', name='Add Past Batch') \
                .first.click(timeout=15000)
            pg.wait_for_timeout(3500)
            hint = pg.evaluate("""
            () => {
              const leaf=[...document.querySelectorAll('*')]
                .find(e=>e.children.length===0
                  &&(e.textContent||'').includes(
                    'A batch number and a bean name are required'));
              return !!leaf;
            }""")
            check('HUNT-340: the create editor states '
                  'the requirement up front', hint)
            pg.screenshot(path=os.path.join(
                SHOTS, 'r49-create-hint-dark-360.png'))
            dock.get_by_role('button', name='Close') \
                .first.click(timeout=15000)
            pg.wait_for_timeout(1000)
            ctx.close()
            b.close()
    finally:
        pass


def unstage_fixtures():
    nums = ', '.join(str(n) for n in
                     LIB_FIXTURES + UI_FIXTURES)
    # HUNT-53 order: slots first, then the event rows.
    P.write_tags([(SLOTS % i, '') for i in range(16)])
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
    unstage_fixtures()
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=300)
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
                  (B + '/TargetDropTempF', 415),
                  (TM, 'System')])
    run_snippet('ghostclear', """
        from roastery import core
        core.clear_background()
        RESULT = {'cleared': True}
    """)
    time.sleep(2)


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
    slots_empty = all(not P.tag(SLOTS % i)
                      for i in range(16))
    check('final state: workspace tags at defaults, '
          'shares unpublished, press slots empty',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag(SEL) == 1042
          and P.tag(TM) == 'System'
          and P.tag(B + '/RoRDeltaSpanSec') == 20
          and P.tag(B + '/AucBegin') == 'TP'
          and P.tag(B + '/BeanName') == 'Ethiopia Guji'
          and P.tag(B + '/FanLevel') == 5
          and P.tag(B + '/HeatLevel') == 5
          and P.tag(B + '/PhaseDrySharePct') == -1
          and P.tag(B + '/PhaseMaiSharePct') == -1
          and P.tag(B + '/PhaseDevSharePct') == -1
          and P.tag(B + '/CustomEvent1Name') == ''
          and P.tag(B + '/CustomEvent2Name') == ''
          and P.tag(B + '/CustomEvent3Name') == ''
          and P.tag(B + '/CustomEvent4Name') == ''
          and P.tag(B + '/ChargeWeightG') == 200.0
          and P.tag(B + '/HarvestYear') == 2025
          and P.tag(B + '/RoasterHeating') == 0
          and P.tag(B + '/TargetPlanJson') == ''
          and P.tag(B + '/PlaybackActive') is False
          and P.tag(B + '/PlaybackEnabled') is True
          and P.tag(B + '/SuggestionActive') is False
          and P.tag(BGL) == ''
          and slots_empty,
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(SEL), P.tag(TM), P.tag(B + '/BeanName'),
           P.tag(B + '/PhaseDrySharePct'), P.tag(BGL),
           slots_empty))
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
    run_cleanup()
    static_checks()
    button_rule_checks()
    live_checks()
    try:
        ui_checks()
    except Exception as exc:  # keep the lab restorable
        import traceback
        tb = traceback.format_exc()
        with open('/tmp/r49_ui_traceback.txt', 'w') as f:
            f.write(tb)
        tail = ' / '.join(ln.strip() for ln in
                          tb.strip().splitlines()[-3:])
        check('ui_checks completed without an exception',
              False, tail)
    run_cleanup()
    final_state_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
