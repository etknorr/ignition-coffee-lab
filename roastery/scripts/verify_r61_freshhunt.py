#!/usr/bin/env python3
"""Round 61 fresh-hunt verification: a feature round
reconsidering round 59's deferred A4 and A6, plus one
candidate the survey found stronger than both, plus
the standing hunting pass over round 60's fixes.

HUNT-431: round 60's bare-except conversion (HUNT-426)
covered only round 59's paths. The same Java-throwable
escape (a faulted named query throws a Java throwable
that except Exception does not catch in Jython, the
round 4 HUNT-36 convention) was live across most of
roastery.batches and the Artisan import path: the
BatchDetail startup series and press reads, the Log
count guard, the stock, blend and schedule editor
actions, confirm_delete, open_editor, the compare
startup and press reads, stage_detail, Roast Again's
source and curve reads, schedule_roast's SetDone write
(it escaped after the workspace was already reset and
staged, the HUNT-281 shape), and import_upload's
handler, which missed import_profile's fault the same
way. Every DB-failure guard in batches, core's
remaining session helpers, and artisan now uses a
bare except with a designed fallback or an honest
note, and this suite proves the family under a
simulated Java throwable fault, full and selective.

HUNT-432: confirm_delete announced 'Deleted batch N.'
for a batch another session had already deleted:
delete_batch deleted 0 rows and the return was never
checked. The note now tells the truth ('Batch N no
longer exists.'), and _drop_hidden_selection clears a
dead selection the same way when the batch is gone,
filter or no filter.

HUNT-433 (feature A4): Quick Stage. Staging the next
roast meant the full Settings metadata form, all
fourteen fields on another page, for the three values
that change per roast. The MetaCard gains a Stage
button (native ia.input.button, enabled at Idle and
Complete only) opening a right dock on the Roast page
with a three-field Perspective Form (bean name, charge
weight, target drop temp). core.quick_stage_submit
runs the same coerce and clamp path as the full form;
a bean change clears the old bean's descriptive
members in the same write (the HUNT-369 stale-details
hazard), a charge-only change clears nothing, a blank
bean name is refused, and a live roast refuses the
submit outright. Subset payloads are the config_submit
skip-absent pattern, and schedule_roast is the in-app
precedent that bean plus charge weight alone is a
complete staging write. Artisan has no quick-stage
equivalent (its only route is the full Roast
Properties dialog), so this is a deliberate divergence
for Eric's phone-as-remote workflow.

HUNT-434 (feature A6): Roast Again shows the source
batch's outcome. The templating toast and a new
MetaCard 'Source outcome' row (present only while a
staging is live, the roast-hidden pattern) carry one
line computed from the stored document by
batches.roast_again_outcome_text: drop temp and time,
phase shares, DTR, weight loss (only when a weight
out was actually measured), and AUC. The staging
lives on two root memory tags (RoastAgainSource,
RoastAgainOutcome) written before the ghost step, and
clears on reset, on a fresh save, and when the source
batch is deleted.

HUNT-435 (candidate N1): the Summary card's Weight
out line is now a bidirectional numeric entry field
(the BatchDetail Calculator precedent), enabled once
the roast has dropped. Weight out is the one post
drop scale reading, the card's loss, yield and total
loss lines all key off it, and its own foot row holds
Save Batch; before this the only WeightOutG inputs in
the app were the Settings form and the batch editor,
so Eric had to leave the Roast page to type the one
number the card in front of him was waiting on. The
row is always present, so nothing on the card moves
when it enables.

Dismissed and settled items stay settled (see the
round 61 section of the docs). A staged charge weight
of 0 saves as 0.0 consistently on every surface;
whether 0 g should be refused is Eric's design call
and was not raised as a defect.
"""
import ast
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time

LAB = '/home/hatch/workspace/ignition-lab'
REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
sys.path.insert(0, LAB)
import verify_roastery_polish2 as P  # noqa: E402
from api27m import api  # noqa: E402

B = '[default]Roastery/CurrentBatch/'
DEFS = B + 'AlarmDefsJson'
RA_SRC = '[default]Roastery/RoastAgainSource'
RA_OUT = '[default]Roastery/RoastAgainOutcome'
BASELINE_NAMES = ['High bean temp', 'Drop approaching',
                  'First crack watch']
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery'
           '/artisan/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
SETUP = REPO + '/roastery/scripts/setup_roastery_v4_tags.py'
BASE = ('http://localhost:8088/data/perspective/client'
        '/Roastery')
SHOTS = '/tmp/r61-shots'
PASSES = [0]
FAILS = []
OUTCOME_1042 = ('dropped 252 F at 00:19 · '
                'Dry/Mai/Dev 26/37/37 · DTR 36.8% · '
                'loss 14.0% · AUC 1.4')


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


def load_view(name):
    return json.load(open(VIEWS + '/' + name + '/view.json',
                          encoding='utf-8'))


def find_comp(node, name):
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            return node
        for v in node.values():
            hit = find_comp(v, name)
            if hit is not None:
                return hit
    elif isinstance(node, list):
        for v in node:
            hit = find_comp(v, name)
            if hit is not None:
                return hit
    return None


def walk_dicts(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            for x in walk_dicts(v):
                yield x
    elif isinstance(node, list):
        for v in node:
            for x in walk_dicts(v):
                yield x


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
    "        ['[default]R61Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R61Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R61Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R61Probe', 'tagType': 'Folder', 'tags': [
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
    _seq[0] = int(P.tag('[default]R61Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R61Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=60):
    P.write_tags([('[default]R61Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R61Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R61Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R61Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: ' + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


def set_ws(**kw):
    pairs = [(B + k, v) for k, v in kw.items()]
    P.write_tags(pairs)
    time.sleep(0.4)


# ------------------------------------------------------------ static
def builder_regen_checks():
    tree = ast.parse(src(BUILDER))
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) \
                and isinstance(node.value, ast.Constant):
            for t in node.targets:
                if isinstance(t, ast.Name) \
                        and t.id in ('CORE_CODE', 'BATCHES_CODE',
                                     'ARTISAN_CODE'):
                    vals[t.id] = node.value.value
    for var, path in (('CORE_CODE', CORE),
                      ('BATCHES_CODE', BATCHES),
                      ('ARTISAN_CODE', ARTISAN)):
        check('builder %s matches the project library'
              % var, vals.get(var) == src(path))


def static_checks():
    core = src(CORE)
    batches = src(BATCHES)
    artisan = src(ARTISAN)
    builder = src(BUILDER)
    setup = src(SETUP)
    builder_regen_checks()

    # ---- HUNT-431: the guard family is bare with notes
    for fn, note in (
            ('stock_editor_set',
             'Set failed: the database did not answer.'),
            ('stock_editor_delete',
             'Remove failed: the database did not answer.'),
            ('blend_editor_save',
             'Save failed: the database did not answer.'),
            ('blend_editor_delete',
             'Delete failed: the database did not answer.'),
            ('schedule_editor_add',
             'Add failed: the database did not answer.'),
            ('schedule_toggle_done',
             'Update failed: the database did not answer.'),
            ('schedule_delete',
             'Remove failed: the database did not answer.')):
        # HUNT-559 (round 78) wrapped the stock editor
        # writes in the save lock; the guard lives in
        # the locked inner function.
        body = (fn_body(batches, fn)
                + fn_body(batches, '_' + fn + '_locked'))
        check('HUNT-431 static: %s guards its write '
              'bare and notes the fault' % fn,
              re.search(r'(?m)^    except:$', body)
              and note in body, body[:200])
    for fn in ('refresh_stock', 'refresh_blends',
               'refresh_schedule'):
        body = fn_body(batches, fn)
        check('HUNT-431 static: %s self-guards its read'
              % fn, re.search(r'(?m)^    except:$', body)
              and ('_run(' in body or 'stock_rows(' in body
                   or 'blend_rows(' in body
                   or 'schedule_rows(' in body
                   or '_dataset(' in body), body[:200])
    check('HUNT-431 static: detail_startup guards the '
          'series and press reads bare',
          fn_body(batches, 'detail_startup').count(
              'except:') >= 2)
    check('HUNT-431 static: compare_startup falls back '
          'on a faulted options read',
          'except:' in fn_body(batches, 'compare_startup'))
    check('HUNT-431 static: open_editor guards the '
          'source read',
          'except:' in fn_body(batches, 'open_editor')
          and 'The database did not answer. Try again.'
          in fn_body(batches, 'open_editor'))
    check('HUNT-431 static: stage_detail returns False '
          'on a faulted read without unstaging',
          'except:' in fn_body(batches, 'stage_detail'))
    sched = fn_body(batches, 'schedule_roast')
    check('HUNT-431 static: schedule_roast guards the '
          'SetDone write and completes with a warning',
          'except:' in sched
          and 'could not be checked off' in sched)
    cd = fn_body(batches, 'confirm_delete')
    check('HUNT-431 static: confirm_delete guards the '
          'delete bare and keeps the banner armed',
          'except:' in cd
          and 'Could not delete batch' in cd)
    for fn in ('import_upload', 'stage_background_upload'):
        body = fn_body(artisan, fn)
        check('HUNT-431 static: artisan %s catches the '
              'Java throwable bare' % fn,
              re.search(r'(?m)^    except:$', body)
              and 'exc_info' in body, body[:200])
    for fn in ('_press_slot_contexts', 'theme_mode'):
        body = fn_body(core, fn)
        check('HUNT-431 static: core %s guards bare'
              % fn, re.search(r'(?m)^    except:$', body)
              and not re.search(r'(?m)^    except Exception:',
                                body), body[:200])

    # ---- HUNT-432: honest delete reporting
    check('HUNT-432 static: confirm_delete checks the '
          'deleted count for its note',
          'if deleted:' in cd
          and 'Batch %d no longer exists.' in cd)
    drop = fn_body(batches, '_drop_hidden_selection')
    check('HUNT-432 static: the selection drop clears '
          'a batch that no longer exists',
          'no longer exists, so the ' in drop
          and 'selection was cleared.' in drop
          and 'get_batch(number)' in drop)

    # ---- HUNT-433: Quick Stage
    for fn in ('quick_stage_form_data', 'open_quick_stage',
               'quick_stage_refresh', 'quick_stage_submit'):
        check('HUNT-433 static: core.%s exists' % fn,
              ('def %s(' % fn) in core)
    qs = fn_body(core, 'quick_stage_submit')
    check('HUNT-433 static: the submit re-guards the '
          'live state, refuses a blank bean and clears '
          'the descriptive members on a bean change',
          "state not in ('Idle', 'Complete')" in qs
          and 'Type the bean name to stage.' in qs
          and 'QUICK_STAGE_CLEAR_ON_BEAN_CHANGE' in qs
          and 'QUICK_STAGE_MEMBERS' in qs, qs[:200])
    check('HUNT-433 static: the builder builds the '
          'QuickStage view and the quickStage dock',
          'def quick_stage_view():' in builder
          and "'id': 'quickStage'" in builder
          and "'Views/QuickStage'" in builder)
    qv = load_view('QuickStage')
    form = find_comp(qv['root'], 'QuickStageForm')
    check('HUNT-433 static: the dock carries one '
          'Perspective Form named quickStage',
          form is not None
          and form.get('type') == 'ia.input.form'
          and form['props'].get('name') == 'quickStage')
    check('HUNT-433 static: the dock view refreshes on '
          'startup and on the open message',
          'roastery-quickstage-open' in src(
              VIEWS + '/QuickStage/view.json'))
    mc = load_view('MetaCard')
    stage_btn = find_comp(mc['root'], 'StageButton')
    check('HUNT-433 static: the MetaCard Stage control '
          'is a native button wired to open_quick_stage',
          stage_btn is not None
          and stage_btn.get('type') == 'ia.input.button'
          and 'open_quick_stage' in json.dumps(stage_btn))

    # ---- HUNT-434: Roast Again outcome
    check('HUNT-434 static: the outcome helper and the '
          'staging tags exist',
          'def roast_again_outcome_text(' in batches
          and 'ROAST_AGAIN_OUTCOME_TAG' in core
          and 'def clear_roast_again_outcome(' in core)
    check('HUNT-434 static: the setup script creates '
          'the two staging tags',
          "mem('RoastAgainSource'" in setup
          and "mem('RoastAgainOutcome'" in setup)
    ra = fn_body(batches, 'roast_again')
    check('HUNT-434 static: roast_again computes the '
          'outcome before the reset and stages it '
          'before the ghost step',
          ra.index('roast_again_outcome_text(doc)')
          < ra.index('core.reset_batch()')
          < ra.index('ROAST_AGAIN_SOURCE_TAG')
          < ra.index('set_background(self)'), ra[:200])
    check('HUNT-434 static: a fresh save clears the '
          'staging',
          'clear_roast_again_outcome()'
          in fn_body(batches, 'save_current_batch'))
    row7 = find_comp(mc['root'], 'Row7')
    check('HUNT-434 static: the MetaCard outcome row '
          'binds the tag and hides when empty',
          row7 is not None
          and 'RoastAgainOutcome' in json.dumps(row7)
          and 'roast-hidden' in json.dumps(row7))

    # ---- HUNT-435: Summary weight out entry
    sm = load_view('Summary')
    wout = find_comp(sm['root'], 'WOut')
    field = find_comp(sm['root'], 'WOutIn')
    check('HUNT-435 static: the Summary weight out row '
          'is a bidirectional numeric entry on '
          'WeightOutG',
          wout is not None and field is not None
          and field.get('type')
          == 'ia.input.numeric-entry-field'
          and field.get('propConfig', {}).get(
              'props.value', {}).get('binding', {}).get(
              'config', {}).get('bidirectional') is True
          and 'WeightOutG' in json.dumps(field))
    check('HUNT-435 static: the old weight out text '
          'line is gone',
          'not entered' not in src(
              VIEWS + '/Summary/view.json'))
    button_rule_checks()


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native ia.input.button components; a
    component carrying an events.dom entry of any kind
    must be an ia.input.button."""
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    buttons = [0]
    bad = []
    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in walk_dicts(doc):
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


# ------------------------------------------------------------ probes
FAULT = r'''
from java.lang import RuntimeException
class FakeDB(object):
    def runNamedQuery(self, *a, **k):
        raise RuntimeException('simulated DB failure')
class FakePerspective(object):
    def navigate(self, *a, **k):
        pass
    def sendMessage(self, *a, **k):
        pass
    def openDock(self, *a, **k):
        pass
    def closeDock(self, *a, **k):
        pass
    def __getattr__(self, name):
        return getattr(system.perspective, name)
class FakeSystem(object):
    db = FakeDB()
    perspective = FakePerspective()
    def __getattr__(self, name):
        return getattr(system, name)
class Bag(object):
    pass
class FakeView(object):
    def getChild(self, name):
        if name in ('BatchTable', 'BatchesPanelRoot'):
            return FakeTable()
        return None
class FakeTable(object):
    def __init__(self):
        self.props = Bag()
        self.custom = Bag()
    def refreshBinding(self, *a):
        pass
    def getChild(self, name):
        return self
class FakeSelf(object):
    def __init__(self):
        self.view = FakeView()
        self.view.custom = Bag()
        self.session = Bag()
        self.session.custom = Bag()
    def getChild(self, name):
        if name == 'BatchTable':
            return FakeTable()
        return None
def attempt(fn):
    try:
        r = fn()
        return 'returned %r' % (r,)
    except Exception as e:
        return 'PYEXC %s' % str(e)[:80]
    except:
        return 'BARE-ESCAPE'
'''
PATCH = """
import roastery.batches as b
import roastery.core as c
import roastery.artisan as a
_real = (b.system, c.system, a.system)
_fake = FakeSystem()
b.system = _fake
c.system = _fake
a.system = _fake
SELF = FakeSelf()
"""
UNPATCH = """
b.system = _real[0]
c.system = _real[1]
a.system = _real[2]
RESULT = OUT
"""


def fault_probe_checks():
    """HUNT-431: the whole guard family under a simulated
    Java throwable. Every handler returns with its
    designed fallback or failure note; nothing escapes
    bare (the HUNT-426 failure shape)."""
    P.write_tags([
        ('[default]Roastery/StockEditor/Name', 'Probe Bean'),
        ('[default]Roastery/StockEditor/Grams', 500),
        ('[default]Roastery/BlendEditor/Name', 'Probe Blend'),
        ('[default]Roastery/Calculator/BlendTotalG', 300),
        ('[default]Roastery/Calculator/BlendName1', 'Bean A'),
        ('[default]Roastery/Calculator/BlendPct1', 100),
        ('[default]Roastery/Calculator/BlendName2', ''),
        ('[default]Roastery/Calculator/BlendPct2', 0),
        ('[default]Roastery/Calculator/BlendName3', ''),
        ('[default]Roastery/Calculator/BlendPct3', 0),
        ('[default]Roastery/ScheduleEditor/Bean',
         'Probe Bean'),
        ('[default]Roastery/ScheduleEditor/TargetG', 200),
        ('[default]Roastery/ScheduleEditor/Note', 'probe'),
    ])
    time.sleep(0.5)
    r = probe(FAULT + PATCH + textwrap.dedent("""
        OUT = {}
        OUT['stock_set'] = attempt(
            lambda: b.stock_editor_set(SELF))
        OUT['stock_set_note'] = getattr(
            SELF.view.custom, 'stockNote', None)
        OUT['stock_del'] = attempt(
            lambda: b.stock_editor_delete(SELF))
        OUT['stock_del_note'] = getattr(
            SELF.view.custom, 'stockNote', None)
        OUT['blend_save'] = attempt(
            lambda: b.blend_editor_save(SELF))
        OUT['blend_save_note'] = getattr(
            SELF.view.custom, 'blendNote', None)
        OUT['blend_del'] = attempt(
            lambda: b.blend_editor_delete(SELF))
        OUT['blend_del_note'] = getattr(
            SELF.view.custom, 'blendNote', None)
        OUT['sched_add'] = attempt(
            lambda: b.schedule_editor_add(SELF))
        OUT['sched_add_note'] = getattr(
            SELF.view.custom, 'schedNote', None)
        """) + UNPATCH)
    check('HUNT-431 live: stock Set fails honest under '
          'a DB fault',
          r['stock_set'] == 'returned None'
          and (r['stock_set_note'] or '').startswith(
              'Set failed: the database did not answer.'),
          r)
    check('HUNT-431 live: stock Remove fails honest '
          'under a DB fault',
          r['stock_del'] == 'returned None'
          and (r['stock_del_note'] or '').startswith(
              'Remove failed: the database did not '
              'answer.'), r)
    check('HUNT-431 live: blend Save fails honest under '
          'a DB fault',
          r['blend_save'] == 'returned None'
          and (r['blend_save_note'] or '').startswith(
              'Save failed: the database did not answer.'),
          r)
    check('HUNT-431 live: blend Delete fails honest '
          'under a DB fault',
          r['blend_del'] == 'returned None'
          and (r['blend_del_note'] or '').startswith(
              'Delete failed: the database did not '
              'answer.'), r)
    check('HUNT-431 live: schedule Add fails honest '
          'under a DB fault',
          r['sched_add'] == 'returned None'
          and (r['sched_add_note'] or '').startswith(
              'Add failed: the database did not answer.'),
          r)

    r = probe(FAULT + PATCH + textwrap.dedent("""
        OUT = {}
        SELF.view.custom.schedSelId = 1
        OUT['sched_done'] = attempt(
            lambda: b.schedule_toggle_done(SELF))
        OUT['sched_del'] = attempt(
            lambda: b.schedule_delete(SELF))
        OUT['refresh'] = attempt(
            lambda: b.refresh_table(SELF))
        OUT['detail'] = attempt(
            lambda: b.detail_startup(SELF))
        OUT['compare'] = attempt(
            lambda: b.compare_startup(SELF))
        OUT['editor'] = attempt(
            lambda: b.open_editor(SELF))
        OUT['stage'] = attempt(
            lambda: b.stage_detail(1042))
        OUT['again'] = attempt(
            lambda: b.roast_again(SELF))
        SELF.view.custom.selBatchNumber = 1042
        SELF.view.custom.confirmDelete = True
        OUT['confirm'] = attempt(
            lambda: b.confirm_delete(SELF))
        OUT['confirm_note'] = getattr(
            SELF.view.custom, 'selNote', None)
        OUT['confirm_armed'] = getattr(
            SELF.view.custom, 'confirmDelete', None)
        class FakeFile(object):
            name = 'probe.alog'
            def getBytes(self):
                import java.lang as _jl
                return _jl.String(
                    "{'roastUUID': 'r61-probe-uuid'}"
                ).getBytes('UTF-8')
        class FakeEvent(object):
            file = FakeFile()
        OUT['upload'] = attempt(
            lambda: a.import_upload(SELF, FakeEvent()))
        OUT['upload_note'] = getattr(
            SELF.view.custom, 'importNote', None)
        """) + UNPATCH)
    for key, label in (
            ('sched_done', 'schedule Done'),
            ('sched_del', 'schedule Remove'),
            ('refresh', 'the Log refresh'),
            ('detail', 'BatchDetail startup'),
            ('compare', 'compare startup'),
            ('editor', 'open_editor'),
            ('again', 'Roast Again')):
        check('HUNT-431 live: %s returns under a DB '
              'fault' % label,
              (r.get(key) or '').startswith('returned'),
              r.get(key))
    check('HUNT-431 live: the Artisan upload contains '
          'the fault and notes it',
          (r.get('upload') or '').startswith('returned')
          and (r.get('upload_note') or '').startswith(
              'Import failed:'), r.get('upload_note'))
    check('HUNT-431 live: stage_detail reads a fault '
          'as a refusal, not an escape',
          r.get('stage') == 'returned False', r.get('stage'))
    check('HUNT-431 live: confirm_delete keeps the '
          'banner armed and notes the fault',
          (r.get('confirm') or '').startswith('returned')
          and (r.get('confirm_note') or '').startswith(
              'Could not delete batch 1042.')
          and r.get('confirm_armed') is True, r)

    # Selective fault: only the schedule SetDone write
    # fails. The roast stages and the flow completes
    # (before HUNT-431 the throwable escaped after the
    # reset, the HUNT-281 shape).
    P.psql("DELETE FROM roast_schedule")
    P.psql("INSERT INTO roast_schedule (bean_name, "
           "target_g, note, done) VALUES ('Fault Bean', "
           "180, 'r61 selective', false)")
    rid = int(P.psql(
        "SELECT id FROM roast_schedule WHERE bean_name "
        "= 'Fault Bean'"))
    r = probe(textwrap.dedent(r'''
        from java.lang import RuntimeException
        class SelDB(object):
            def runNamedQuery(self, *a, **k):
                if a and 'SetDone' in str(a[0]):
                    raise RuntimeException(
                        'selective SetDone failure')
                return system.db.runNamedQuery(*a, **k)
        class FakePerspective(object):
            def navigate(self, *a, **k):
                pass
            def sendMessage(self, *a, **k):
                pass
            def __getattr__(self, name):
                return getattr(system.perspective, name)
        class FakeSystem(object):
            db = SelDB()
            perspective = FakePerspective()
            def __getattr__(self, name):
                return getattr(system, name)
        class Bag(object):
            pass
        class FakeView(object):
            pass
        class FakeSelf(object):
            def __init__(self):
                self.view = FakeView()
                self.view.custom = Bag()
            def getChild(self, name):
                return None
        import roastery.batches as b
        import roastery.core as c
        _real = (b.system, c.system)
        _fake = FakeSystem()
        b.system = _fake
        c.system = _fake
        SELF = FakeSelf()
        SELF.view.custom.schedSelId = %d
        try:
            b.schedule_roast(SELF)
            out = 'returned'
        except Exception as e:
            out = 'PYEXC ' + str(e)
        except:
            out = 'BARE-ESCAPE'
        b.system = _real[0]
        c.system = _real[1]
        RESULT = {'flow': out,
                  'bean': c.read_members(
                      ['BeanName'])['BeanName'],
                  'charge': c.read_members(
                      ['ChargeWeightG'])['ChargeWeightG']}
        ''') % rid)
    check('HUNT-431 live: schedule_roast completes '
          'when only SetDone faults, workspace staged',
          r == {'flow': 'returned', 'bean': 'Fault Bean',
                'charge': 180.0}, r)
    check('HUNT-431 live: the faulted SetDone left the '
          'schedule row unchecked',
          P.psql("SELECT done FROM roast_schedule WHERE "
                 "id = %d" % rid) in ('f', 'false'))
    P.psql('DELETE FROM roast_schedule')
    probe("import roastery.core as c\n"
          "c.reset_batch()\nRESULT = True")


def d6_probe_checks():
    """HUNT-432: delete reporting tells the truth, and a
    selection for a batch that no longer exists clears
    even when the filter does not hide it."""
    r = probe(textwrap.dedent("""
        class Bag(object):
            pass
        class FakeView(object):
            pass
        class FakeSelf(object):
            def __init__(self):
                self.view = FakeView()
                self.view.custom = Bag()
            def getChild(self, name):
                return None
        import roastery.batches as b
        SELF = FakeSelf()
        SELF.view.custom.selBatchNumber = 977001
        SELF.view.custom.selLabel = 'Batch 977001'
        SELF.view.custom.filterText = ''
        b._drop_hidden_selection(SELF)
        OUT = {'after_drop': SELF.view.custom.selBatchNumber,
               'drop_note': getattr(
                   SELF.view.custom, 'selNote', None)}
        SELF.view.custom.selBatchNumber = 977001
        SELF.view.custom.confirmDelete = True
        b.confirm_delete(SELF)
        OUT['confirm_note'] = getattr(
            SELF.view.custom, 'selNote', None)
        OUT['after_confirm'] = (
            SELF.view.custom.selBatchNumber)
        RESULT = OUT
        """))
    check('HUNT-432 live: a dead selection clears with '
          'an honest note even unfiltered',
          r['after_drop'] == 0
          and r['drop_note'] == (
              'Batch 977001 no longer exists, so the '
              'selection was cleared.'), r)
    check('HUNT-432 live: confirming a delete for an '
          'already deleted batch says so',
          r['confirm_note'] == 'Batch 977001 no longer '
          'exists.' and r['after_confirm'] == 0, r)


def insert_fixture(num, bean, doc_extra=None):
    doc = {
        'auc': 1.4,
        'events': {
            'drop': {'t': 19, 'ts': '2026-11-20T10:00:19',
                     'tempF': 252.0},
            'charge': {'t': 0, 'ts': '2026-11-20T10:00:00',
                       'tempF': 390.0}},
        'phases': {'dtrPct': 36.8, 'dryingSec': 5,
                   'maillardSec': 7, 'developmentSec': 7},
        'beanName': bean,
        'metadata': {'BeanName': bean,
                     'ChargeWeightG': 200.0,
                     'WeightOutG': 172.0},
        'roastEnd': '2026-11-20T10:00:19',
        'totalSec': 19, 'dropTempF': 252.0,
        'roastStart': '2026-11-20T10:00:00',
        'batchNumber': num, 'roastDegree': 'Cinnamon',
        'weightLossPct': 14.0}
    if doc_extra:
        doc.update(doc_extra)
    js = json.dumps(doc).replace("'", "''")
    esc = bean.replace("'", "''")
    P.psql("INSERT INTO batches (batch_number, "
           "roast_start, roast_end, bean_name, "
           "drop_temp_f, data) VALUES (%d, "
           "'2026-11-20T10:00:00+00', "
           "'2026-11-20T10:00:19+00', '%s', 252.0, "
           "'%s') ON CONFLICT (batch_number) DO NOTHING"
           % (num, esc, js))


FAKE_PLAIN = r'''
class Bag(object):
    pass
class FakeView(object):
    pass
class FakePerspective(object):
    def navigate(self, *a, **k):
        pass
    def sendMessage(self, *a, **k):
        pass
    def openDock(self, *a, **k):
        pass
    def closeDock(self, *a, **k):
        pass
    def __getattr__(self, name):
        return getattr(system.perspective, name)
class FakeSystem(object):
    perspective = FakePerspective()
    def __getattr__(self, name):
        return getattr(system, name)
class FakeSelf(object):
    def __init__(self):
        self.view = FakeView()
        self.view.custom = Bag()
        self.session = Bag()
        self.session.custom = Bag()
    def getChild(self, name):
        return None
SELF = FakeSelf()
import roastery.batches as _b
import roastery.core as _c
_real = (_b.system, _c.system)
_fake = FakeSystem()
_b.system = _fake
_c.system = _fake
'''
UNPATCH_PLAIN = """
_b.system = _real[0]
_c.system = _real[1]
"""


def feature_probe_checks():
    """HUNT-433, HUNT-434, HUNT-435's library halves,
    live against the gateway."""
    # ---- outcome text units
    r = probe(textwrap.dedent("""
        import roastery.batches as b
        batch = b.get_batch(1042)
        OUT = {'full': b.roast_again_outcome_text(
                   batch['document']),
               'empty': b.roast_again_outcome_text({}),
               'stub': b.roast_again_outcome_text({
                   'dropTempF': 400.0, 'totalSec': 500,
                   'phases': {'dryingSec': 200,
                              'maillardSec': 180,
                              'developmentSec': 120,
                              'dtrPct': 24.0},
                   'weightLossPct': 0.0,
                   'metadata': {'WeightOutG': 0},
                   'auc': 0})}
        b48 = b.get_batch(1048)
        OUT['b1048'] = b.roast_again_outcome_text(
            b48['document'])
        RESULT = OUT
        """))
    check('HUNT-434 live: the outcome text for batch '
          '1042 matches the stored figures',
          r['full'] == OUTCOME_1042, r)
    check('HUNT-434 live: an empty document reads as '
          'no outcome', r['empty'] == '', r)
    check('HUNT-434 live: unmeasured loss and zero AUC '
          'stay out of the line',
          r['stub'] == ('dropped 400 F at 08:20 · '
                        'Dry/Mai/Dev 100/--/--'), r)  # HUNT-504
    check('HUNT-434 live: batch 1048 (weight out never '
          'measured) shows no loss segment',
          'loss' not in (r['b1048'] or 'x'), r)

    # ---- Quick Stage submit flows (smoke-proven shapes)
    probe("import roastery.core as c\n"
          "c.write_members([('Origin', 'Yirgacheffe'), "
          "('Farm', 'Test Farm'), ('MoisturePct', 10.5)])"
          "\nRESULT = 1")
    r = probe(FAKE_PLAIN + textwrap.dedent("""
        import roastery.core as c
        c.quick_stage_submit(SELF, {
            'BeanName': 'R61 Probe Bean',
            'ChargeWeightG': 180, 'TargetDropTempF': 420})
        vals = c.read_members([
            'BeanName', 'ChargeWeightG', 'TargetDropTempF',
            'Origin', 'Farm', 'MoisturePct', 'DensityGL'])
        RESULT = [vals['BeanName'], vals['ChargeWeightG'],
                  vals['TargetDropTempF'], vals['Origin'],
                  vals['Farm'], vals['MoisturePct'],
                  vals['DensityGL']]
        """) + UNPATCH_PLAIN)
    check('HUNT-433 live: a bean change stages the '
          'three fields and clears the old bean details',
          r == ['R61 Probe Bean', 180.0, 420.0, '', '',
                0.0, 0.0], r)
    probe("import roastery.core as c\n"
          "c.write_members([('Origin', 'Huila')])"
          "\nRESULT = 1")
    r = probe(FAKE_PLAIN + textwrap.dedent("""
        import roastery.core as c
        c.quick_stage_submit(SELF, {
            'BeanName': 'R61 Probe Bean',
            'ChargeWeightG': 150, 'TargetDropTempF': 420})
        vals = c.read_members(['ChargeWeightG', 'Origin'])
        RESULT = [vals['ChargeWeightG'], vals['Origin']]
        """) + UNPATCH_PLAIN)
    check('HUNT-433 live: a charge-only change clears '
          'nothing', r == [150.0, 'Huila'], r)
    r = probe(FAKE_PLAIN + textwrap.dedent("""
        import roastery.core as c
        c.quick_stage_submit(SELF, {
            'BeanName': '  ', 'ChargeWeightG': 150,
            'TargetDropTempF': 420})
        RESULT = SELF.view.custom.stageNote
        """) + UNPATCH_PLAIN)
    check('HUNT-433 live: a blank bean name is refused '
          'in the dock note',
          r == 'Type the bean name to stage.', r)
    set_ws(State='Roasting')
    r = probe(FAKE_PLAIN + textwrap.dedent("""
        import roastery.core as c
        c.quick_stage_submit(SELF, {
            'BeanName': 'Other Bean',
            'ChargeWeightG': 111, 'TargetDropTempF': 400})
        vals = c.read_members(['BeanName', 'ChargeWeightG'])
        RESULT = [SELF.view.custom.stageNote,
                  vals['BeanName'], vals['ChargeWeightG']]
        """) + UNPATCH_PLAIN)
    check('HUNT-433 live: a live roast refuses the '
          'submit and nothing is written',
          r == ['A roast is in progress. Finish or reset '
                'it before staging the next one.',
                'R61 Probe Bean', 150.0], r)
    set_ws(State='Idle')
    r = probe("import roastery.core as c\n"
              "RESULT = c.quick_stage_form_data()")
    check('HUNT-433 live: the dock form data reads the '
          'staged workspace',
          r == {'BeanName': 'R61 Probe Bean',
                'ChargeWeightG': 150.0,
                'TargetDropTempF': 420.0}, r)

    # ---- Roast Again staging chain on batch 1042
    P.write_tags([('[default]Roastery/'
                   'SelectedBatchNumber', 1042)])
    probe(FAKE_PLAIN + textwrap.dedent("""
        import roastery.batches as b
        b.roast_again(SELF)
        RESULT = 1
        """) + UNPATCH_PLAIN)
    time.sleep(0.5)
    check('HUNT-434 live: Roast Again stages the source '
          'and its outcome line',
          int(P.tag(RA_SRC) or 0) == 1042
          and P.tag(RA_OUT) == OUTCOME_1042,
          (P.tag(RA_SRC), P.tag(RA_OUT)))
    check('HUNT-434 live: the workspace templated on '
          'the source bean',
          P.tag(B + 'BeanName') == 'Ethiopia Guji')
    probe("import roastery.core as c\n"
          "c.reset_batch()\nRESULT = 1")
    time.sleep(0.3)
    check('HUNT-434 live: a reset clears the staging',
          int(P.tag(RA_SRC) or 0) == 0
          and (P.tag(RA_OUT) or '') == '')

    # ---- delete of the source clears the staging
    insert_fixture(90862, 'R61 Fixture Bean')
    P.write_tags([('[default]Roastery/'
                   'SelectedBatchNumber', 90862)])
    probe(FAKE_PLAIN + textwrap.dedent("""
        import roastery.batches as b
        b.roast_again(SELF)
        RESULT = 1
        """) + UNPATCH_PLAIN)
    time.sleep(0.5)
    staged = int(P.tag(RA_SRC) or 0)
    probe(FAKE_PLAIN + textwrap.dedent("""
        import roastery.batches as b
        SELF.view.custom.selBatchNumber = 90862
        SELF.view.custom.confirmDelete = True
        b.confirm_delete(SELF)
        RESULT = SELF.view.custom.selNote
        """) + UNPATCH_PLAIN)
    time.sleep(0.3)
    check('HUNT-434 live: deleting the Roast Again '
          'source clears its staging',
          staged == 90862
          and int(P.tag(RA_SRC) or 0) == 0
          and (P.tag(RA_OUT) or '') == ''
          and P.psql('SELECT COUNT(*) FROM batches '
                     'WHERE batch_number = 90862') == '0',
          staged)
    probe("import roastery.core as c\n"
          "c.reset_batch()\nRESULT = 1")
    P.write_tags([('[default]Roastery/'
                   'SelectedBatchNumber', 1042)])


# ------------------------------------------------------------ UI
def ui_checks():
    try:
        _ui_checks_inner()
    except Exception:
        import traceback
        check('UI section completed without an escape',
              False, traceback.format_exc()[-600:])
        try:
            P.psql('DELETE FROM batch_series WHERE '
                   'batch_number >= 90800')
            P.psql('DELETE FROM batch_events WHERE '
                   'batch_number >= 90800')
            P.psql('DELETE FROM batches WHERE '
                   'batch_number >= 90800')
            P.psql('DELETE FROM bean_stock')
            P.psql('DELETE FROM roast_schedule')
        except Exception:
            pass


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


def _ui_checks_inner():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright

    def dismiss(pg, timeout=25):
        t0 = time.time()
        clicked = False
        while time.time() - t0 < timeout:
            try:
                btn = pg.get_by_text('AGREE & CLOSE')
                if btn.count() > 0 \
                        and btn.first.is_visible():
                    btn.first.click(timeout=5000)
                    clicked = True
                    pg.wait_for_timeout(900)
            except Exception:
                pass
            try:
                if pg.get_by_text('AGREE & CLOSE').count() \
                        == 0:
                    if clicked or time.time() - t0 > 8:
                        return
            except Exception:
                pass
            pg.wait_for_timeout(400)

    def body(pg):
        return pg.evaluate(
            "() => document.body.innerText")

    def open_pg(browser, path, w, h):
        ctx = browser.new_context(
            viewport={'width': w, 'height': h})
        pg = ctx.new_page()
        pg.goto(BASE + path, wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(5000)
        dismiss(pg)
        pg.wait_for_timeout(1500)
        return ctx, pg

    os.makedirs(SHOTS, exist_ok=True)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    with sync_playwright() as pw:
        browser = R5.launch(pw)
        try:
            ctx, pg = open_pg(browser, '/', 360, 800)
            try:
                # ---- HUNT-433: the Stage dock flow
                stage = pg.get_by_role(
                    'button', name='Stage', exact=True).first
                check('HUNT-433 UI: the MetaCard Stage '
                      'button is present and enabled at '
                      'Idle', stage.count() > 0
                      and stage.is_enabled())
                stage.click(timeout=20000)
                pg.wait_for_timeout(2500)
                dock = pg.locator('.docked-view-right')
                check('HUNT-433 UI: the Quick Stage dock '
                      'opens on the Roast page',
                      dock.count() > 0
                      and 'Stage Next Roast' in body(pg))
                fields = pg.locator(
                    "[data-component='ia.input.form'] "
                    "input.ia_form__field, "
                    "[data-component='ia.input.form'] "
                    "textarea.ia_form__field")
                for label, value in (
                        ('Bean name', 'R61 UI Bean'),
                        ('Charge weight (g)', '175'),
                        ('Target drop temp (F)', '418')):
                    idx = _field_index(pg, label)
                    check('HUNT-433 UI: the dock form '
                          'has a %s field' % label,
                          idx >= 0, idx)
                    if idx >= 0:
                        fields.nth(idx).fill(value)
                pg.screenshot(
                    path=SHOTS + '/r61-quickstage-360-dark.png')
                dock.get_by_role(
                    'button', name='Stage',
                    exact=True).first.click(timeout=20000)
                pg.wait_for_timeout(2500)
                check('HUNT-433 UI: the submit stages '
                      'the bean and charge on the '
                      'workspace',
                      P.tag(B + 'BeanName') == 'R61 UI Bean'
                      and float(P.tag(
                          B + 'ChargeWeightG')) == 175
                      and float(P.tag(
                          B + 'TargetDropTempF')) == 418,
                      (P.tag(B + 'BeanName'),
                       P.tag(B + 'ChargeWeightG'),
                       P.tag(B + 'TargetDropTempF')))
                check('HUNT-433 UI: the MetaCard shows '
                      'the staged bean and the dock '
                      'closed',
                      'R61 UI Bean' in body(pg)
                      and 'Stage Next Roast'
                      not in body(pg))
                pg.screenshot(
                    path=SHOTS + '/r61-staged-360-dark.png')

                # ---- the Stage button disables live
                set_ws(State='Roasting')
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                dismiss(pg, 10)
                stage = pg.get_by_role(
                    'button', name='Stage', exact=True).first
                check('HUNT-433 UI: the Stage button is '
                      'disabled while a roast is live',
                      stage.count() > 0
                      and not stage.is_enabled())
                set_ws(State='Idle')

                # ---- HUNT-435: the Summary weight out
                set_ws(State='Complete', DropElapsedSec=600,
                       WeightOutG=0, ChargeWeightG=200,
                       BeanName='Ethiopia Guji')
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                dismiss(pg, 10)
                wout = pg.locator(
                    "[data-component="
                    "'ia.input.numeric-entry-field'] input")
                check('HUNT-435 UI: the Summary weight '
                      'out field renders after drop',
                      wout.count() > 0
                      and wout.first.is_enabled())
                wout.first.click(timeout=20000)
                wout.first.fill('170')
                wout.first.press('Enter')
                pg.wait_for_timeout(2500)
                check('HUNT-435 UI: typing the weight '
                      'out writes the member and the '
                      'loss line computes',
                      float(P.tag(B + 'WeightOutG')) == 170
                      and '15.0%' in body(pg),
                      P.tag(B + 'WeightOutG'))
                pg.screenshot(
                    path=SHOTS + '/r61-wout-360-dark.png')
                set_ws(State='Idle', DropElapsedSec=-1,
                       WeightOutG=0)
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                dismiss(pg, 10)
                wout = pg.locator(
                    "[data-component="
                    "'ia.input.numeric-entry-field'] input")
                check('HUNT-435 UI: the field is '
                      'disabled before drop',
                      wout.count() > 0
                      and not wout.first.is_enabled())

                # ---- HUNT-434: the outcome row (the
                # tags are written directly here; the
                # library staging chain is proven in the
                # probe section)
                P.write_tags([(RA_SRC, 1042),
                              (RA_OUT, OUTCOME_1042)])
                time.sleep(0.4)
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                dismiss(pg, 10)
                txt = body(pg)
                check('HUNT-434 UI: the MetaCard shows '
                      'the source outcome row while a '
                      'staging is live',
                      'SOURCE OUTCOME' in txt
                      and 'dropped 252 F' in txt)
                pg.screenshot(
                    path=SHOTS + '/r61-outcome-360-dark.png')
                P.write_tags([(RA_SRC, 0), (RA_OUT, '')])
                time.sleep(0.4)
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                dismiss(pg, 10)
                check('HUNT-434 UI: the row is gone '
                      'after a reset',
                      'SOURCE OUTCOME' not in body(pg))
            finally:
                ctx.close()

            # ---- 320px light: the dock fits the
            # narrowest standard width
            P.write_tags([('[default]Roastery/AppSettings/'
                           'ThemeMode', 'Light')])
            ctx, pg = open_pg(browser, '/', 320, 740)
            try:
                pg.get_by_role(
                    'button', name='Stage',
                    exact=True).first.click(timeout=20000)
                pg.wait_for_timeout(2500)
                overflow = pg.evaluate(
                    "() => document.documentElement"
                    ".scrollWidth")
                check('HUNT-433 UI: the Quick Stage '
                      'dock fits 320px with no horizontal '
                      'overflow',
                      'Stage Next Roast' in body(pg)
                      and overflow <= 320, overflow)
                pg.screenshot(
                    path=SHOTS + '/r61-quickstage-320-light.png')
                pg.locator('.docked-view-right') \
                    .get_by_role('button', name='Close',
                                 exact=True) \
                    .first.click(timeout=20000)
                pg.wait_for_timeout(1500)
            finally:
                ctx.close()
        finally:
            try:
                browser.close()
            except Exception:
                pass
    P.write_tags([('[default]Roastery/'
                   'SelectedBatchNumber', 1042)])


# ------------------------------------------------------------ final
def restore_baseline():
    r = subprocess.run(
        [sys.executable, LAB + '/cleanup_workspace.py'],
        capture_output=True, timeout=300)
    check('baseline: cleanup_workspace.py exits clean',
          r.returncode == 0,
          (r.stdout or b'')[-300:]
          + (r.stderr or b'')[-300:])
    P.write_tags([
        (B + 'RoRDeltaSpanSec', 20), (B + 'AucBegin', 'TP'),
        (B + 'ChargeWeightG', 200),
        (B + 'HarvestYear', 2025), (B + 'RoasterHeating', 0),
        (B + 'SimSeeking', False), (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'BeanName', 'Ethiopia Guji'),
        (B + 'TargetChargeTempF', 200.0),
        (B + 'TargetDryEndSec', 240),
        (B + 'TargetDryEndTempF', 300.0),
        (B + 'TargetFCSec', 510),
        (B + 'TargetFCTempF', 385.0),
        (B + 'TargetDropSec', 630),
        (B + 'TargetDropTempF', 415.0),
        (B + 'TargetPlanJson', ''),
        ('[default]Roastery/SelectedBatchNumber', 1042),
        (RA_SRC, 0), (RA_OUT, ''),
        # The fault probes stage the editor tags; the
        # clean state restores them and the Calculator
        # to the setup defaults (BlendTotalG 200, the
        # 50/50/0 split). Round 61's first battery run
        # caught the omission: r41 reads the calculator
        # defaults and failed on the staged 300 total
        # the probes had left behind.
        ('[default]Roastery/Calculator/BlendTotalG',
         200.0),
        ('[default]Roastery/Calculator/BlendName1', ''),
        ('[default]Roastery/Calculator/BlendPct1', 50.0),
        ('[default]Roastery/Calculator/BlendName2', ''),
        ('[default]Roastery/Calculator/BlendPct2', 50.0),
        ('[default]Roastery/Calculator/BlendName3', ''),
        ('[default]Roastery/Calculator/BlendPct3', 0.0),
        ('[default]Roastery/StockEditor/Name', ''),
        ('[default]Roastery/StockEditor/Grams', 0.0),
        ('[default]Roastery/BlendEditor/Name', ''),
        ('[default]Roastery/ScheduleEditor/Bean', ''),
        ('[default]Roastery/ScheduleEditor/TargetG', 0.0),
        ('[default]Roastery/ScheduleEditor/Note', ''),
        ('[default]Roastery/AppSettings/'
         'PeriscopeAvailable', True),
        ('[default]Roastery/AppSettings/ThemeMode',
         'System')])
    time.sleep(1.0)


def final_checks():
    check('final: 7 batches',
          P.psql('SELECT COUNT(*) FROM batches') == '7')
    check('final: 101 series',
          P.psql('SELECT COUNT(*) FROM batch_series')
          == '101')
    check('final: 0 events',
          P.psql('SELECT COUNT(*) FROM batch_events')
          == '0')
    check('final: stock, blends and schedule empty',
          P.psql('SELECT COUNT(*) FROM bean_stock') == '0'
          and P.psql('SELECT COUNT(*) FROM blend_recipes')
          == '0'
          and P.psql('SELECT COUNT(*) FROM roast_schedule')
          == '0')
    check('final: workspace idle on 1042',
          P.tag(B + 'State') == 'Idle'
          and int(P.tag(B + 'BatchNumber')) == 1042)
    check('final: detail staged on batch 1042',
          int(P.tag('[default]Roastery/'
                    'SelectedBatchNumber')) == 1042)
    check('final: Roast Again staging cleared',
          int(P.tag(RA_SRC) or 0) == 0
          and (P.tag(RA_OUT) or '') == '')
    check('final: calculator and editor staging at '
          'defaults',
          float(P.tag('[default]Roastery/Calculator/'
                      'BlendTotalG')) == 200
          and float(P.tag('[default]Roastery/Calculator/'
                          'BlendPct1')) == 50
          and float(P.tag('[default]Roastery/Calculator/'
                          'BlendPct2')) == 50
          and float(P.tag('[default]Roastery/Calculator/'
                          'BlendPct3')) == 0
          and not P.tag('[default]Roastery/StockEditor/'
                        'Name')
          and not P.tag('[default]Roastery/BlendEditor/'
                        'Name')
          and not P.tag('[default]Roastery/'
                        'ScheduleEditor/Bean'))
    check('final: workspace defaults',
          P.tag(B + 'BeanName') == 'Ethiopia Guji'
          and float(P.tag(B + 'ChargeWeightG')) == 200
          and int(P.tag(B + 'RoRDeltaSpanSec')) == 20
          and P.tag(B + 'AucBegin') == 'TP'
          and int(P.tag(B + 'HarvestYear')) == 2025
          and int(P.tag(B + 'RoasterHeating')) == 0)
    check('final: app settings defaults',
          P.tag('[default]Roastery/AppSettings/ThemeMode')
          == 'System'
          and P.tag('[default]Roastery/AppSettings/'
                    'PeriscopeAvailable') in (True, 1)
          and P.tag(B + 'CompareAlignEvent') == 'charge'
          and P.tag(B + 'PlaybackEnabled') in (True, 1)
          and P.tag(B + 'SimSeeking') in (False, 0))
    slots = [P.tag('[default]Roastery/PressSlots/Slot%02d'
                   % i) for i in range(16)]
    check('final: PressSlots empty',
          all(not s for s in slots), slots)
    names = []
    for i in range(1, 5):
        names.append(P.tag(B + 'CustomEvent%dName' % i))
    check('final: custom slots unnamed',
          all(not n for n in names), names)
    defs = P.tag(DEFS) or ''
    check('final: alarm baseline intact',
          all(n in defs for n in BASELINE_NAMES), defs[:200])


def main():
    static_checks()
    probe_setup()
    try:
        fault_probe_checks()
        d6_probe_checks()
        feature_probe_checks()
    finally:
        probe_teardown()
    ui_checks()
    restore_baseline()
    final_checks()
    print('R61 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
