"""Round 54 fresh hunt: concurrency and second sessions.

Eric's real usage is two live sessions on one workspace:
the phone as a remote while the trend runs on the
computer. The gateway state (tags, the database) is shared
by design; what must NOT leak across sessions is one
session's in-flight intent. Round 54 proved five defects
live with two real browser sessions and fixed them:

HUNT-386: the batch editor's submit read its mode and
target from the shared EditorCreateMode and
SelectedBatchNumber tags at submit time. A second session
clicking a row (or opening its own editor) while this
editor sat open retargeted the save onto the other
session's batch, flipped a create into an update of an
existing batch, or flipped an edit into a create that
refused 'already exists' and lost the edit. The editor
now carries the mode and target it opened with in its
own view props (editorCarried, set by editor_refresh),
and the submits act on the carried values; the tags
remain only as the fallback for a submit whose view
never refreshed.

HUNT-387: the panel refresh messages
(roastery-batches-refresh, roastery-detail-refresh) were
session scoped (page scoped for the .alog import), so a
second session's Log never learned about a create or a
delete until it navigated: the tables' query bindings do
not poll, the message is their only refresh. sendMessage
has no all sessions scope, so the sends now go through a
broadcast helper that delivers per session over
getSessionInfo, and save_current_batch, which sent no
refresh at all, broadcasts one too: a roast saved on the
phone appears on the desktop's Log while it sits there.

HUNT-388: a delete refreshed only the tables. A
BatchDetail open in another session on the deleted batch
kept rendering it in full, buttons live, because that
view re-reads its (cleared) staging only on the detail
refresh message. confirm_delete now broadcasts it too,
to every session. The same hunt found the second layer:
detail_startup's unstaged path reset only the title and
the analyzer, so a view that had already rendered the
batch kept its subtitle, tiles, seed note, events,
metadata and presses even after the refresh arrived;
the unstaged path now resets every staged prop to the
view's own defaults.

HUNT-389: a stale Log row acted silently. Clicking a row
this session rendered before another session deleted the
batch staged a selection for a batch that was gone, with
Edit, Delete and Ghost offered on it, and Details did
nothing at all. select_row now refuses the stale click
(no selection staged, the note says the batch no longer
exists, this session's tables refresh, and the shared
selection tag is left alone), and open_detail says so
with a toast, the way open_editor already did.

HUNT-390: the BatchDetail seed note rendered at height
0. The SeedNoteLabel was the one child of its column
with no position, so it was the only shrinkable item
among fixed basis siblings and the flex shrink took its
whole height; the chart card covered the glyph row. It
carries the same shrink 0 position as its siblings now,
and an empty note still hides outright through the
roast-hidden class, so nothing is reserved when there is
no note.

Observed and left as design, recorded in the round docs:
the per editor staging tags are shared, so one session's
uncommitted stock editor typing is visible in the other's
stock editor (both sessions are Eric; the staging tags
are the app's one workspace pattern for every editor),
and Settings are gateway tags, so a setting changed in
one session applies live in the other. The two session
roast itself, theme changes, per session Compare picks
and a fresh session arriving mid roast were all proven
correct by the hunt and are not rechecked here beyond
the static guards.

Static checks pin the fix strings in the library and the
builder, the carried prop and the note position in the
views (regenerated from the builder and compared byte
for byte), and Eric's button rule across every view.
The live checks drive two real browser sessions through
the retarget, the mode flips, the cross session refresh,
the detail blanking, the stale row, and the note height.
Scratch batches live at 9960 to 9965; the seed set is
restored at the end.
"""

import ast
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r5_detail_span as R5  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery'
           '/artisan/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r54-shots')
SCRATCH = '/tmp/r54-builder'
FAILS = []
PASSES = [0]

SEL = '[default]Roastery/SelectedBatchNumber'
CREATE_MODE = '[default]Roastery/EditorCreateMode'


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


def view(name):
    with open(os.path.join(VIEWS, name, 'view.json'),
              encoding='utf-8') as f:
        return json.load(f)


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


def comp(doc, name):
    for o in walk(doc):
        if isinstance(o, dict) and \
                o.get('meta', {}).get('name') == name:
            return o
    return None


def static_checks():
    b = src(BATCHES)
    a = src(ARTISAN)
    # HUNT-538 (round 77): the carried edit state is
    # edit:<number>:<opened fingerprint>, falling back
    # to plain edit:<number> with no fingerprint.
    check('HUNT-386: editor_refresh records the carried '
          'mode and target on the view',
          "self.view.custom.editorCarried = 'create'" in b
          and "'edit:%d:%s' % (number, _fp)" in b
          and "else 'edit:%d' % number" in b)
    check('HUNT-386: the submit dispatches on the carried '
          'state and falls back to the tags',
          'def _editor_carried(self):' in b
          and "carried == 'create'" in b
          and "carried.startswith('edit:')" in b
          and '_update_submit(' in b
          and '_parts[1] if len(_parts) > 1 else None'
          in b)
    check('HUNT-386: _update_submit prefers the carried '
          'number over the selection tag',
          'def _update_submit(self, event, carried_number=None,'
          in b and 'opened_fingerprint=None):' in b
          and 'if carried_number is not None and '
          'carried_number > 0:' in b
          # HUNT-538: a stale opened fingerprint refuses.
          and '_now_fp != opened_fingerprint' in b)
    check('HUNT-387: the broadcast helper delivers per '
          'session over getSessionInfo, and no all scope '
          'send remains anywhere',
          'def _send_all_sessions(message_type):' in b
          and 'system.perspective.getSessionInfo()' in b
          and 'sessionId=sid' in b
          and "scope='all'" not in b
          and "scope='all'" not in a)
    # Round 63 suite maintenance: HUNT-448's backup
    # restore adds a third plain broadcast (a restore
    # rewrites the whole log, so every session's tables
    # refresh; there is no single detail target, so it
    # is plain, not detail=True). The pin follows.
    # Round 75 suite maintenance: HUNT-515's re-save
    # update adds a fourth plain broadcast (the stored
    # batch changed under the same number, so every
    # session's tables refresh). The pin follows.
    # Round 76 suite maintenance: HUNT-523 restages
    # the detail batch on a workspace update and on
    # the roast save, so those two broadcasts carry
    # detail=detail (True only when the saved batch
    # is the staged one) instead of plain. The pin
    # follows: detail=True stays 2 (editor save and
    # delete), plain drops to 2 (create and restore),
    # detail=detail is 2.
    check('HUNT-387: saves and deletes broadcast with '
          'the detail refresh, creates and roast saves '
          'without it',
          b.count('_broadcast_refresh(detail=True)') == 2
          and b.count('_broadcast_refresh()') == 2
          and b.count('_broadcast_refresh(detail=detail)')
          == 2,
          'detail=%d plain=%d staged=%d' % (
              b.count('_broadcast_refresh(detail=True)'),
              b.count('_broadcast_refresh()'),
              b.count('_broadcast_refresh(detail=detail)')))
    check('HUNT-387: open_detail broadcasts the detail '
          'refresh, and the import broadcast reaches '
          'every session',
          '_send_all_sessions(DETAIL_REFRESH_MESSAGE)' in b
          and 'batches._broadcast_refresh()' in a
          and "scope='page')" not in a)
    seg = b.split('def confirm_delete')[1].split('\ndef ')[0]
    check('HUNT-388: confirm_delete broadcasts the '
          'detail refresh alongside the table refresh',
          '_broadcast_refresh(detail=True)' in seg)
    seg = b.split('def detail_startup')[1].split('\ndef ')[0]
    check('HUNT-388: the unstaged detail path resets '
          'the staged props, not just the title',
          'c.metaDs = None' in seg
          and 'c.eventsDs = None' in seg
          and 'c.pressDs = None' in seg
          and "setattr(c, prop, '--')" in seg)
    check('HUNT-389: select_row refuses a stale row',
          'if number > 0 and get_batch(number) is None:' in b
          and "'Batch %d no longer exists.' % number" in b)
    seg = b.split('def open_detail')[1].split('\ndef ')[0]
    check('HUNT-389: open_detail speaks up when staging '
          'fails',
          'show_toast' in seg and 'no longer exists' in seg)


def load_builder():
    """AST extract the builder the way verify_r16_sync
    does, pointed at a scratch project dir."""
    source = src(BUILDER)
    tree = ast.parse(source)
    skip = {'LAB', 'GW', 'PROJ', 'SCHEMAS'}

    def assign_names(node):
        names = []
        for target in node.targets:
            if isinstance(target, ast.Name):
                names.append(target.id)
            elif isinstance(target, ast.Tuple):
                names += [e.id for e in target.elts
                          if isinstance(e, ast.Name)]
            else:
                return None
        return names

    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            names = assign_names(node)
            if names is None or not names or names[0] in skip:
                continue
            nodes.append(node)
        elif isinstance(node, ast.FunctionDef):
            nodes.append(node)
    code = '\n\n'.join(ast.get_source_segment(source, n)
                       for n in nodes)
    ns = {'os': os, 'json': json, 'copy': __import__('copy'),
          'shutil': __import__('shutil'), 'sys': sys,
          'PROJ': SCRATCH,
          'LAB': LAB, 'GW': 'x',
          'SCHEMAS': os.path.join(LAB, 'knowledge',
                                  'schemas-2027')}
    exec(compile(code, 'builder-extract', 'exec'), ns)
    return ns


def view_checks():
    edit = view('BatchEdit')
    check('HUNT-386: BatchEdit custom carries '
          'editorCarried, default empty',
          edit['custom'].get('editorCarried') == '')
    detail = view('BatchDetail')
    note = comp(detail, 'SeedNoteLabel')
    check('HUNT-390: the seed note carries shrink 0 like '
          'its siblings',
          note is not None
          and (note.get('position') or {}).get('shrink') == 0
          and (note.get('position') or {}).get('basis')
          == 'auto', (note or {}).get('position'))
    ns = load_builder()
    ns['write_view'](['Views', 'BatchEdit'],
                     ns['batch_edit_view']())
    ns['write_view'](['Views', 'BatchDetail'],
                     ns['batch_detail_view']())
    for name in ('BatchEdit', 'BatchDetail'):
        emitted = open(os.path.join(
            SCRATCH, 'com.inductiveautomation.perspective',
            'views', 'Views', name, 'view.json'), 'rb').read()
        repo = open(os.path.join(
            VIEWS, name, 'view.json'), 'rb').read()
        check('builder emits %s byte identical to the repo '
              'view' % name, emitted == repo,
              'emitted=%d repo=%d' % (len(emitted), len(repo)))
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

    def scan(node, vname):
        if isinstance(node, dict):
            t = node.get('type')
            if t:
                if t == 'ia.input.button':
                    buttons[0] += 1
                dom = (node.get('events') or {}).get('dom')
                if dom and t != 'ia.input.button':
                    bad.append('%s:%s (%s)' % (
                        vname, (node.get('meta') or {}
                                ).get('name', '?'), t))
            for v in node.values():
                scan(v, vname)
        elif isinstance(node, list):
            for v in node:
                scan(v, vname)

    for path in files:
        with open(path, encoding='utf-8') as f:
            scan(json.load(f),
                 os.path.basename(os.path.dirname(path)))
    check('BUTTON RULE: every DOM event handler in every '
          'view sits on a native button', not bad,
          '; '.join(bad[:4]))
    check('BUTTON RULE: native buttons present across the '
          'project', buttons[0] >= 60, buttons[0])


def _field_index(pg, label):
    return pg.evaluate("""(label) => {
      const inputs = document.querySelectorAll(
        "[data-component='ia.input.form'] "
        + "input.ia_form__field, "
        + "[data-component='ia.input.form'] "
        + "textarea.ia_form__field");
      for (let i = 0; i < inputs.length; i++) {
        let node = inputs[i], text = '';
        for (let d = 0; d < 5 && node; d++) {
          node = node.parentElement;
          if (!node) break;
          text = (node.innerText || '').split('\\n')[0].trim();
          if (text) break;
        }
        if (text === label) return i;
      }
      return -1;
    }""", label)


def _body(pg):
    return pg.locator('body').inner_text()


def _wait_text(pg, needle, timeout=14):
    import time
    end = time.time() + timeout
    while time.time() < end:
        if needle in _body(pg):
            return True
        pg.wait_for_timeout(600)
    return needle in _body(pg)


def _wait_gone(pg, needle, timeout=14):
    import time
    end = time.time() + timeout
    while time.time() < end:
        if needle not in _body(pg):
            return True
        pg.wait_for_timeout(600)
    return needle not in _body(pg)


def _click_row(pg, number):
    pg.locator('text=%s' % format(number, ',')).first.click(
        timeout=25000)
    pg.wait_for_timeout(1200)


def _fill(pg, label, value):
    idx = _field_index(pg, label)
    if idx < 0:
        return False
    form = pg.locator('[data-component="ia.input.form"]')
    fields = form.locator(
        'input.ia_form__field, textarea.ia_form__field')
    fields.nth(idx).fill(value)
    # The form validates on blur (proven in the round 54
    # hunt): a fill alone leaves the create form's Save
    # button disabled even with both required fields set.
    fields.nth(idx).press('Tab')
    pg.wait_for_timeout(400)
    return True


def _save(pg):
    pg.get_by_role('button', name='Save Batch').first.click(
        timeout=25000)
    pg.wait_for_timeout(2500)


def _ui_create(pg, number, bean):
    pg.get_by_role('button', name='Add Past Batch').first.click(
        timeout=25000)
    pg.wait_for_timeout(4000)
    ok = _fill(pg, 'Batch number', str(number)) \
        and _fill(pg, 'Bean name', bean)
    _save(pg)
    return ok


def _ui_open_edit(pg, number):
    _click_row(pg, number)
    pg.get_by_role('button', name='Edit').first.click(
        timeout=25000)
    pg.wait_for_timeout(4000)


def _ui_delete(pg, number):
    _click_row(pg, number)
    pg.get_by_role('button', name='Delete').first.click(
        timeout=25000)
    pg.wait_for_timeout(1200)
    pg.get_by_role('button',
                   name='Confirm Delete').first.click(
                       timeout=25000)
    pg.wait_for_timeout(2500)


def _bean(number):
    return P.psql('SELECT bean_name FROM batches WHERE '
                  'batch_number = %d' % number)


def _sql_delete(number):
    P.psql('DELETE FROM batch_events WHERE batch_number = %d'
           % number)
    P.psql('DELETE FROM batch_series WHERE batch_number = %d'
           % number)
    P.psql('DELETE FROM batches WHERE batch_number = %d'
           % number)


def ui_checks():
    os.makedirs(SHOTS, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = R5.launch(pw)
        try:
            actx = b.new_context(
                viewport={'width': 1360, 'height': 900},
                timezone_id='America/Denver')
            bctx = b.new_context(
                viewport={'width': 360, 'height': 800},
                timezone_id='America/Denver')
            pa = R5.open_page(actx, '/log')
            pb = R5.open_page(bctx, '/log')

            # ---- HUNT-386 test 1: the retarget.
            check('setup: scratch batch 9960 created through '
                  'the editor', _ui_create(pa, 9960,
                                           'R54 SCRATCH')
                  and _bean(9960) == 'R54 SCRATCH',
                  _bean(9960))
            pa = R5.open_page(actx, '/log')
            _ui_open_edit(pa, 9960)
            check('HUNT-386: the editor opens on 9960',
                  'Edit Batch 9960' in _body(pa))
            _fill(pa, 'Bean name', 'R54 RETARGET')
            # Session B's footprint: a row click on 1045,
            # which is all the shared tag move ever was.
            P.write_tags([(SEL, 1045)])
            _save(pa)
            check('HUNT-386: the save lands on the batch '
                  'the editor opened on',
                  _bean(9960) == 'R54 RETARGET', _bean(9960))
            check('HUNT-386: the other session\'s batch is '
                  'untouched', _bean(1045) == 'Ethiopia Guji',
                  _bean(1045))
            check('HUNT-386: the success note names 9960',
                  'Saved batch 9960.' in _body(pa))

            # ---- HUNT-386 test 2: create flipped to update.
            pa = R5.open_page(actx, '/log')
            pa.get_by_role('button',
                           name='Add Past Batch').first.click(
                               timeout=25000)
            pa.wait_for_timeout(4000)
            _fill(pa, 'Batch number', '9961')
            _fill(pa, 'Bean name', 'R54 CREATE')
            P.write_tags([(CREATE_MODE, False), (SEL, 1043)])
            _save(pa)
            check('HUNT-386: a create stays a create when '
                  'another session opens its editor',
                  _bean(9961) == 'R54 CREATE', _bean(9961))
            check('HUNT-386: batch 1043 is not overwritten '
                  'by the flipped create',
                  _bean(1043) == 'Ethiopia Guji', _bean(1043))

            # ---- HUNT-386 test 3: edit flipped to create.
            pa = R5.open_page(actx, '/log')
            _ui_open_edit(pa, 1044)
            _fill(pa, 'Bean name', 'R54 EDIT1044')
            P.write_tags([(CREATE_MODE, True)])
            _save(pa)
            check('HUNT-386: an edit stays an edit when '
                  'another session clicks New Batch',
                  _bean(1044) == 'R54 EDIT1044', _bean(1044))
            check('HUNT-386: no already-exists refusal',
                  'already exists' not in _body(pa))
            _fill(pa, 'Bean name', 'Ethiopia Guji')
            _save(pa)
            check('restore: batch 1044 bean name restored',
                  _bean(1044) == 'Ethiopia Guji', _bean(1044))
            P.write_tags([(CREATE_MODE, False), (SEL, 1042)])

            # ---- HUNT-387: cross session Log refresh.
            pa = R5.open_page(actx, '/log')
            pb = R5.open_page(bctx, '/log')
            _ui_delete(pb, 1048)
            check('HUNT-387: setup, 1048 deleted in '
                  'session B',
                  P.psql('SELECT COUNT(*) FROM batches '
                         'WHERE batch_number = 1048') == '0')
            check('HUNT-387: session A\'s idle Log drops '
                  'the deleted row on its own',
                  _wait_gone(pa, '1,048'))
            pb = R5.open_page(bctx, '/log')
            _ui_create(pb, 9962, 'R54 FROM B')
            check('HUNT-387: session A\'s idle Log gains '
                  'the batch session B created',
                  _wait_text(pa, 'R54 FROM B'))
            pb = R5.open_page(bctx, '/log')
            _ui_delete(pb, 9962)

            # ---- HUNT-388: an open detail blanks on a
            # delete in the other session.
            pa = R5.open_page(actx, '/log')
            _ui_create(pa, 9963, 'R54 DETAIL')
            pa = R5.open_page(actx, '/log')
            _click_row(pa, 9963)
            pa.get_by_role('button',
                           name='Details').first.click(
                               timeout=25000)
            pa.wait_for_timeout(4000)
            check('HUNT-388: setup, session A detail shows '
                  '9963', 'R54 DETAIL' in _body(pa))
            pb = R5.open_page(bctx, '/log')
            _ui_delete(pb, 9963)
            check('HUNT-388: session A\'s open detail '
                  'blanks when session B deletes the batch',
                  _wait_text(pa, 'No batch staged'))
            check('HUNT-388: the deleted batch\'s content '
                  'leaves session A\'s detail',
                  _wait_gone(pa, 'R54 DETAIL'))

            # ---- HUNT-389: the stale row and Details.
            pb = R5.open_page(bctx, '/log')
            _ui_create(pb, 9964, 'R54 STALE')
            pa = R5.open_page(actx, '/log')
            check('HUNT-389: setup, session A sees 9964',
                  _wait_text(pa, 'R54 STALE'))
            P.write_tags([(SEL, 1043)])
            _sql_delete(9964)
            _click_row(pa, 9964)
            check('HUNT-389: clicking the stale row says '
                  'the batch no longer exists',
                  'Batch 9964 no longer exists.' in _body(pa))
            check('HUNT-389: the stale click leaves the '
                  'shared selection tag alone',
                  str(P.tag(SEL)) == '1043', P.tag(SEL))
            check('HUNT-389: the stale row refreshes away',
                  _wait_gone(pa, '9,964'))
            pa.screenshot(path=os.path.join(
                SHOTS, 'stale-row-1360.png'))

            pb = R5.open_page(bctx, '/log')
            _ui_create(pb, 9965, 'R54 GONE')
            pa = R5.open_page(actx, '/log')
            check('HUNT-389: setup, session A sees 9965',
                  _wait_text(pa, 'R54 GONE'))
            _click_row(pa, 9965)
            _sql_delete(9965)
            pa.get_by_role('button',
                           name='Details').first.click(
                               timeout=25000)
            check('HUNT-389: Details on a vanished batch '
                  'says so instead of doing nothing',
                  _wait_text(pa,
                             'Batch 9965 no longer exists.',
                             timeout=10))
            check('HUNT-389: session A stays on the Log',
                  '/log' in pa.url and 'detail' not in pa.url,
                  pa.url)

            # ---- HUNT-390: the seed note has height.
            for ctx, width, tag in ((actx, 1360, '1360'),
                                    (bctx, 360, '360')):
                pgx = R5.open_page(ctx, '/log')
                _click_row(pgx, 1045)
                pgx.get_by_role('button',
                                name='Details').first.click(
                                    timeout=25000)
                pgx.wait_for_timeout(4000)
                h = pgx.evaluate("""() => {
                  const els = document.querySelectorAll(
                    '.psc-roast-note');
                  for (const el of els) {
                    if ((el.innerText || '').includes(
                        'Short early record')) {
                      return el.getBoundingClientRect()
                        .height;
                    }
                  }
                  return -1;
                }""")
                check('HUNT-390: the seed note renders at '
                      'full height at %s' % tag, h >= 8, h)
                pgx.screenshot(path=os.path.join(
                    SHOTS, 'seed-note-%s.png' % tag))
            actx.close()
            bctx.close()
        finally:
            b.close()
    restore()


def restore():
    # The reseed refuses a non-empty batches table, so the
    # restore wipes all three batch tables first (the
    # scratch rows and whatever the flows left), then
    # reseeds and cleans up.
    P.psql('DELETE FROM batch_events')
    P.psql('DELETE FROM batch_series')
    P.psql('DELETE FROM batches')
    P.write_tags([(SEL, 1042), (CREATE_MODE, False)])
    for script in ('reseed_from_roastlog.py',
                   'cleanup_workspace.py'):
        out = subprocess.run(
            [os.path.join(LAB, 'wsvenv/bin/python'),
             os.path.join(LAB, script)],
            capture_output=True, text=True, timeout=600)
        print('restore %s rc=%d' % (script, out.returncode),
              flush=True)
    check('restore: the seed set is back (7 batches, 101 '
          'series, 0 events)',
          P.psql('SELECT COUNT(*) FROM batches') == '7'
          and P.psql('SELECT COUNT(*) FROM batch_series')
          == '101'
          and P.psql('SELECT COUNT(*) FROM batch_events')
          == '0',
          '%s/%s/%s' % (
              P.psql('SELECT COUNT(*) FROM batches'),
              P.psql('SELECT COUNT(*) FROM batch_series'),
              P.psql('SELECT COUNT(*) FROM batch_events')))


def main():
    static_checks()
    view_checks()
    ui_checks()
    print('r54 freshhunt: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
