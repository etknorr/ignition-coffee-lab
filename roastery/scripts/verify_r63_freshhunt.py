#!/usr/bin/env python3
"""Round 63 fresh-hunt verification: the round that
fixed the three hunt defects (HUNT-444 to HUNT-446)
and built the two features the hunt report queued
behind them (HUNT-447 event unstamp, HUNT-448
whole-log backup and restore).

HUNT-444: core.config_submit (the full Settings form)
is a staging path like Quick Stage, but HUNT-439's
Roast Again staging clear was only wired into
quick_stage_submit, so changing the bean in the
Settings form left the MetaCard pairing the new bean
with the Roast Again source batch's outcome line.
config_submit now reads the workspace BeanName before
its writes, compares stripped against the submitted
name, and calls clear_roast_again_outcome() on a
change. A charge-only submit and a same-bean submit
keep the staging.

HUNT-445: the Summary Total loss expression had no
gate on the yield weight (WeightOutG minus
DefectsWeightG) being positive, so defects at or
above the out weight (100 out, 150 defects, 200
charge) read TOTAL LOSS 125.0% on the live card while
batches.loss_yield_density stored no total loss at
all. Total loss and Total yield now both gate on the
yield weight > 0 and read '--' otherwise.

HUNT-446: the Summary Moisture loss and Organic loss
expressions never got the HUNT-73 dialog rule: with
RoastedMoisturePct above MoisturePct the card read
MOISTURE LOSS -2.0% and ORGANIC LOSS 52.0% while the
library stored neither figure. Both lines now require
(MoisturePct - RoastedMoisturePct) > 0 and read '--'
otherwise.

HUNT-447: a stamp was permanent for the life of a
roast, so a fat-fingered Dry End or FC Start left
Eric roasting against wrong phases. The ControlDock
gains a native Undo Stamp button (enabled only while
Roasting with a manual phase stamp in place) calling
core.unstamp_last_event: the most recently stamped of
Dry End / FC Start / FC End returns to the -1 sentinel
(its Time cleared, TempF zeroed), its suggestion latch
is cleared so the crossing can suggest again, an FC
Start unstamp re-arms turning point tracking, and the
press capture stays append-only: an 'Unstamp <event>'
row lands beside the original stamp row, never a
deletion. Outside Roasting, or with nothing stamped,
the press is a plain no-op.

HUNT-448: whole-log backup and restore on the Log
page (BatchesPanel backup row: native Backup Log and
Restore Backup buttons, a file upload staging the
bundle text, and a note label bound to
view.custom.backupNote). batches.build_backup_text
emits one JSON bundle {'roasteryBackup': 2, batches,
settings (round 65 HUNT-461 added the settings
object and bumped the version; version 1 files
still restore),
beanStock, blendRecipes, roastSchedule} with
millisecond timestamps and full stored series;
restore_backup_text validates and plans the WHOLE
bundle before any insert (a malformed file writes
nothing), skips batches whose roastUUID or fingerprint
already exists, renumbers a batch whose number is held
by a different roast, merges stock with the existing
row winning, skips blends already saved by name, and
appends schedule rows as not done.
"""
import ast
import glob
import json
import os
import re
import subprocess
import sys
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
SETUP_A = (REPO + '/roastery/scripts/'
           'setup_roastery_artisan_tags.py')
BASE = ('http://localhost:8088/data/perspective/client'
        '/Roastery')
SHOTS = '/tmp/r63-shots'
PASSES = [0]
FAILS = []
UNI_BEAN = ('Café Niño Straße')
UNI_BEAN_DB = UNI_BEAN


def check(name, cond, detail=''):
    if cond:
        PASSES[0] += 1
        print('PASS', name, flush=True)
    else:
        FAILS.append(name)
        print('FAIL', name, str(detail)[:600], flush=True)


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
    "        ['[default]R63Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R63Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R63Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R63Probe', 'tagType': 'Folder',
              'tags': [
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
         'value': 0}]}
    st, out = api('POST', '/tags/import',
                  body=json.dumps(folder),
                  params={'provider': 'default',
                          'type': 'json',
                          'collisionPolicy': 'Overwrite'},
                  ctype='application/octet-stream')
    assert st == 200, (st, out)
    _seq[0] = int(P.tag('[default]R63Probe/ResultSeq')
                  or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R63Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=90):
    P.write_tags([('[default]R63Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R63Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R63Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R63Probe/Result') or ''
            if raw.startswith('ERR '):
                raise RuntimeError('probe error: '
                                   + raw[4:]
                                   + ' :: ' + cmd[:120])
            assert raw.startswith('OK '), raw
            return json.loads(raw[3:])
        time.sleep(0.3)
    raise RuntimeError('probe timeout: ' + cmd[:120])


def set_ws(**kw):
    pairs = [(B + k, v) for k, v in kw.items()]
    P.write_tags(pairs)
    time.sleep(0.4)


def members(*names):
    return probe(
        "RESULT = {'m': {n: v.value for n, v in "
        "zip(%r, system.tag.readBlocking(%r))}}\n"
        % (list(names), [B + n for n in names]))['m']


# ------------------------------------------------------------ static
def builder_regen_checks():
    tree = ast.parse(src(BUILDER))
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) \
                and isinstance(node.value, ast.Constant):
            for t in node.targets:
                if isinstance(t, ast.Name) \
                        and t.id in ('CORE_CODE',
                                     'BATCHES_CODE',
                                     'ARTISAN_CODE'):
                    vals[t.id] = node.value.value
    for var, path in (('CORE_CODE', CORE),
                      ('BATCHES_CODE', BATCHES),
                      ('ARTISAN_CODE', ARTISAN)):
        check('builder %s matches the project library'
              % var, vals.get(var) == src(path))


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native ia.input.button components;
    a component carrying an events.dom entry of any
    kind must be an ia.input.button."""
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
                        o.get('meta', {}).get('name'),
                        path))
    check('BUTTON RULE: no non-button component '
          'carries a DOM event', not bad, bad[:5])
    check('BUTTON RULE: native buttons present',
          buttons[0] >= 50, buttons[0])


def static_checks():
    core = src(CORE)
    batches = src(BATCHES)
    builder_regen_checks()
    button_rule_checks()

    cfg = fn_body(core, 'config_submit')
    check('HUNT-444 pin: config_submit reads the bean '
          'before the writes and clears the Roast Again '
          'staging on a change',
          "current_bean = read_members(['BeanName'])"
          in cfg and 'clear_roast_again_outcome(reset_levels=True)' in cfg
          and 'bean_changed' in cfg)
    summ = src(VIEWS + '/Summary/view.json')
    check('HUNT-445 pin: the Summary Total loss and '
          'Total yield expressions gate on a positive '
          'yield weight',
          summ.count('WeightOutG} - {[default]Roastery/'
                     'CurrentBatch/DefectsWeightG}) > 0')
          >= 2, summ.count('DefectsWeightG}) > 0'))
    check('HUNT-446 pin: the Summary Moisture loss and '
          'Organic loss expressions gate on a positive '
          'moisture loss',
          summ.count('MoisturePct} - {[default]Roastery/'
                     'CurrentBatch/RoastedMoisturePct}) > 0')
          >= 2, summ.count('RoastedMoisturePct}) > 0'))
    # HUNT-562 (round 78) namespaces custom unstamp
    # press rows so a custom named like a reserved
    # event cannot impersonate one.
    check('HUNT-447 pin: unstamp_last_event and its '
          'event table live in core',
          'def unstamp_last_event(' in core
          and 'UNSTAMP_EVENTS' in core
          and "record_press('Unstamp ' + _press_label)"
          in core
          and "_press_label = 'Custom: ' + label"
          in core)
    dock = load_view('ControlDock')
    undo = find_comp(dock, 'UndoStampButton')
    check('HUNT-447 pin: the dock Undo Stamp control is '
          'a native ia.input.button wired to '
          'unstamp_last_event',
          undo is not None
          and undo.get('type') == 'ia.input.button'
          and 'unstamp_last_event(self)' in json.dumps(undo))
    check('HUNT-447 pin: the Undo button enable binding '
          'keys on Roasting plus a stamped phase event',
          undo is not None and "= 'Roasting' &&" in
          json.dumps(undo)
          and 'DryEndElapsedSec' in json.dumps(undo))
    check('HUNT-448 pin: the backup builder and restore '
          'live in batches with the version marker',
          'def build_backup_text(' in batches
          and 'def restore_backup_text(' in batches
          and 'BACKUP_VERSION = 2' in batches
          and "BACKUP_MARKER = 'roasteryBackup'" in batches)
    panel = load_view('BatchesPanel')
    bb = find_comp(panel, 'BackupButton')
    rb = find_comp(panel, 'RestoreButton')
    note = find_comp(panel, 'BackupNote')
    check('HUNT-448 pin: Backup and Restore are native '
          'ia.input.button components',
          bb is not None
          and bb.get('type') == 'ia.input.button'
          and rb is not None
          and rb.get('type') == 'ia.input.button')
    check('HUNT-448 pin: the backup note label binds '
          'view.custom.backupNote',
          note is not None
          and 'view.custom.backupNote' in json.dumps(note))
    # Custom event slots 1-4 ship unnamed in tag setup:
    # the artisan script names each member with an empty
    # default, the v4 script builds all four from an
    # enumerate over four ('', '') pairs.
    named = [i for i in range(1, 5)
             if not re.search(
                 r"mem\('CustomEvent%dName', 'String',"
                 r" ''\)" % i, src(SETUP_A))]
    check('slots unnamed in artisan tags setup (1-4)',
          not named, named)
    check('slots unnamed in v4 tags setup (the '
          'enumerate carries four empty name pairs)',
          re.search(r"enumerate\(\[\('', ''\),\s*"
                    r"\('', ''\),\s*\('', ''\),\s*"
                    r"\('', ''\)\], start=1\)",
                    src(SETUP)) is not None)
    hits = []
    for path in glob.glob(PROJ + '/**/*', recursive=True):
        if os.path.isfile(path):
            try:
                if 'Fan Boost' in src(path):
                    hits.append(path)
            except (UnicodeDecodeError, OSError):
                pass
    check("no 'Fan Boost' string anywhere in the "
          'project', not hits, hits[:5])
    # HUNT-442 family guard, the r62 static pattern: no
    # text join in core/batches may use a chr() above
    # 127 as its separator, and the one outcome join
    # stays a unicode join with the Latin 1 fallback.
    bad_joins = []
    for label, text in (('core', core),
                        ('batches', batches)):
        for line in text.splitlines():
            if '.join(' in line and 'chr(' in line:
                for num in re.findall(r'chr\((\d+)\)',
                                      line):
                    if int(num) > 127:
                        bad_joins.append('%s: %s'
                                         % (label,
                                            line.strip()))
    check('no chr() above 127 in a core/batches text '
          'join', not bad_joins, bad_joins[:5])
    check('HUNT-442 regression pin: the outcome join is '
          'unicode and _toast_text keeps Latin 1',
          "u' \\u00b7 '.join(parts)" in batches
          and "decode('latin-1')" in core)


# ------------------------------------------------------- HUNT-444
CS = (
    "import roastery.core as rc\n"
    "class V: pass\n"
    "class S: pass\n"
    "s = S(); s.view = V(); s.view.custom = V()\n"
    "rc.config_submit(s, PAYLOAD)\n"
    "RESULT = {'saved': getattr(s.view.custom, "
    "'formSaved', None)}\n")


def cs(payload):
    return probe(CS.replace('PAYLOAD', repr(payload)))


def hunt444_checks():
    set_ws(BeanName='Ethiopia Guji', ChargeWeightG=200.0,
           State='Idle')
    P.write_tags([(RA_SRC, 1042),
                  (RA_OUT, 'dropped 252 F at 00:19')])
    time.sleep(0.4)
    cs({'BeanName': 'Totally Different Bean'})
    check('HUNT-444: a Settings bean change clears the '
          'Roast Again staging',
          int(P.tag(RA_SRC) or 0) == 0
          and (P.tag(RA_OUT) or '') == ''
          and P.tag(B + 'BeanName')
          == 'Totally Different Bean',
          (P.tag(RA_SRC), P.tag(RA_OUT),
           P.tag(B + 'BeanName')))
    P.write_tags([(RA_SRC, 1043), (RA_OUT, 'kept line')])
    time.sleep(0.4)
    cs({'ChargeWeightG': 180})
    check('HUNT-444: a charge-only Settings submit '
          'keeps the Roast Again staging',
          int(P.tag(RA_SRC) or 0) == 1043
          and (P.tag(RA_OUT) or '') == 'kept line'
          and float(P.tag(B + 'ChargeWeightG')) == 180)
    cs({'BeanName': 'Totally Different Bean'})
    check('HUNT-444: a same-bean Settings submit keeps '
          'the Roast Again staging',
          int(P.tag(RA_SRC) or 0) == 1043
          and (P.tag(RA_OUT) or '') == 'kept line')
    cs({'BeanName': '  Totally Different Bean  '})
    check('HUNT-444: a padded retype of the same bean '
          'keeps the staging (stripped comparison)',
          int(P.tag(RA_SRC) or 0) == 1043)
    P.write_tags([(RA_SRC, 0), (RA_OUT, '')])
    set_ws(BeanName='Ethiopia Guji', ChargeWeightG=200.0)


# ------------------------------------------------------------ UI
def _row_text(pg, caption):
    # The caption style class uppercases the rendered
    # text, so match case-insensitively and climb from
    # the leaf span to the row (the r62 shape).
    return pg.evaluate("""(caption) => {
      const want = caption.toLowerCase();
      const els = [...document.querySelectorAll('*')];
      for (const e of els) {
        if (e.children.length === 0
            && (e.innerText || '').trim().toLowerCase()
               === want) {
          let row = e.parentElement;
          for (let d = 0; d < 4 && row; d++) {
            const t = row.innerText || '';
            if (t.includes('%') || t.includes('--'))
              return t;
            row = row.parentElement;
          }
        }
      }
      return '';
    }""", caption)


def _dismiss(pg, timeout=25):
    t0 = time.time()
    clicked = False
    while time.time() - t0 < timeout:
        try:
            btn = pg.get_by_text('AGREE & CLOSE')
            if btn.count() > 0 and btn.first.is_visible():
                btn.first.click(timeout=5000)
                clicked = True
                pg.wait_for_timeout(900)
        except Exception:
            pass
        try:
            if pg.get_by_text('AGREE & CLOSE').count() == 0:
                if clicked or time.time() - t0 > 8:
                    return
        except Exception:
            pass
        pg.wait_for_timeout(400)


def _open(browser, path, w, h):
    ctx = browser.new_context(
        viewport={'width': w, 'height': h})
    pg = ctx.new_page()
    pg.goto(BASE + path, wait_until='domcontentloaded',
            timeout=60000)
    pg.wait_for_timeout(5000)
    _dismiss(pg)
    pg.wait_for_timeout(1500)
    return ctx, pg


def _btn(pg, name):
    return pg.get_by_role('button', name=name,
                          exact=True).first


def _wait_tag(path, want, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if P.tag(path) == want:
            return True
        time.sleep(0.6)
    return False


def _wait_member(name, pred, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = P.tag(B + name)
        if pred(v):
            return v
        time.sleep(0.6)
    return P.tag(B + name)


def summary_checks(browser):
    import verify_r5_detail_span as R5  # noqa: F401
    # The library figures for the two states, read in
    # the gateway so the card is compared against
    # loss_yield_density itself, not a hand copy.
    lib = probe(
        "import roastery.batches as rb\n"
        "RESULT = {'defect': rb.loss_yield_density("
        "{'ChargeWeightG': 200.0, 'WeightOutG': 100.0, "
        "'DefectsWeightG': 150.0, 'MoisturePct': 10.0, "
        "'RoastedMoisturePct': 12.0}), 'sane': "
        "rb.loss_yield_density({'ChargeWeightG': 200.0, "
        "'WeightOutG': 170.0, 'DefectsWeightG': 10.0, "
        "'MoisturePct': 11.0, "
        "'RoastedMoisturePct': 10.0})}\n")
    check('HUNT-445/446 library: the defect state '
          'stores no total loss, total yield, moisture '
          'loss or organic loss',
          'totalLossPct' not in lib['defect']
          and 'totalYieldPct' not in lib['defect']
          and 'moistureLossPct' not in lib['defect']
          and 'organicLossPct' not in lib['defect']
          and lib['defect'].get('weightLossPct') == 50.0,
          lib['defect'])
    sane = lib['sane']
    check('HUNT-445/446 library: the sane state stores '
          'the full figure set',
          all(k in sane for k in (
              'weightLossPct', 'totalLossPct',
              'totalYieldPct', 'moistureLossPct',
              'organicLossPct')), sane)
    ctx, pg = _open(browser, '/', 360, 800)
    try:
        # ---- HUNT-445 + HUNT-446 defect state
        set_ws(State='Complete', DropElapsedSec=600,
               ChargeWeightG=200.0, WeightOutG=100.0,
               DefectsWeightG=150.0, MoisturePct=10.0,
               RoastedMoisturePct=12.0)
        pg.reload(wait_until='domcontentloaded')
        pg.wait_for_timeout(5000)
        _dismiss(pg, 10)
        tl = _row_text(pg, 'Total loss')
        ty = _row_text(pg, 'Total yield')
        check("HUNT-445 UI: defects above the out "
              "weight read Total loss '--' and Total "
              "yield '--'",
              '--' in tl and '--' in ty
              and '125.0%' not in tl, (tl, ty))
        ml = _row_text(pg, 'Moisture loss')
        ol = _row_text(pg, 'Organic loss')
        check("HUNT-446 UI: roasted moisture above "
              "green reads Moisture loss '--' and "
              "Organic loss '--'",
              '--' in ml and '--' in ol
              and '-2.0%' not in ml, (ml, ol))
        pg.screenshot(
            path=SHOTS + '/r63-summary-defect-360.png')
        # ---- sane control state
        set_ws(WeightOutG=170.0, DefectsWeightG=10.0,
               MoisturePct=11.0, RoastedMoisturePct=10.0)
        pg.wait_for_timeout(2500)
        rows = {c: _row_text(pg, c) for c in (
            'Weight loss', 'Total loss', 'Total yield',
            'Moisture loss', 'Organic loss')}
        expect = {
            'Weight loss': '%.1f%%' % sane['weightLossPct'],
            'Total loss': '%.1f%%' % sane['totalLossPct'],
            'Total yield': '%.1f%%' % sane['totalYieldPct'],
            'Moisture loss': '%.1f%%'
            % sane['moistureLossPct'],
            'Organic loss': '%.1f%%'
            % sane['organicLossPct']}
        bad = {c: (rows[c], expect[c]) for c in expect
               if expect[c] not in rows[c]}
        check('HUNT-445/446 UI: the sane state reads '
              'the library figures on every line',
              not bad, bad)
        pg.screenshot(
            path=SHOTS + '/r63-summary-sane-360.png')
    finally:
        ctx.close()
    set_ws(State='Idle', DropElapsedSec=-1,
           WeightOutG=0.0, DefectsWeightG=0.0,
           MoisturePct=10.5, RoastedMoisturePct=0.0)


def unstamp_checks(browser):
    ctx, pg = _open(browser, '/', 360, 800)
    ws_no = [None]
    try:
        undo = _btn(pg, 'Undo Stamp')
        check('HUNT-447 UI: the Undo Stamp button '
              'renders at Idle, disabled',
              undo.count() > 0 and not undo.is_enabled())
        box_idle = undo.bounding_box()
        _btn(pg, 'Charge').click(timeout=20000)
        ok = _wait_tag(B + 'State', 'Roasting', 25)
        check('HUNT-447 setup: the simulated roast '
              'charges in a real session', ok,
              P.tag(B + 'State'))
        ws_no[0] = int(P.tag(B + 'BatchNumber'))
        pg.wait_for_timeout(2500)
        undo = _btn(pg, 'Undo Stamp')
        check('HUNT-447 UI: Undo stays disabled while '
              'Roasting with nothing stamped',
              undo.count() > 0 and not undo.is_enabled())
        box_empty = undo.bounding_box()
        r = probe(
            "import roastery.core as rc\n"
            "class V: pass\n"
            "class S: pass\n"
            "s = S(); s.view = V(); s.view.custom = V()\n"
            "RESULT = {'ret': rc.unstamp_last_event(s)}\n")
        check('HUNT-447: unstamp with nothing stamped '
              'is a no-op (returns False)',
              r['ret'] is False, r)
        _btn(pg, 'Dry End').click(timeout=20000)
        dry = _wait_member(
            'DryEndElapsedSec', lambda v: v is not None
            and v >= 0, 25)
        check('HUNT-447 setup: Dry End stamps',
              dry is not None and dry >= 0, dry)
        pg.wait_for_timeout(3000)
        _btn(pg, 'FC Start').click(timeout=20000)
        fc = _wait_member(
            'FirstCrackStartElapsedSec',
            lambda v: v is not None and v >= 0, 25)
        check('HUNT-447 setup: FC Start stamps',
              fc is not None and fc >= 0, fc)
        m = members('PhaseLabel', 'DryEndElapsedSec',
                    'FirstCrackStartElapsedSec')
        check('HUNT-447 setup: the phase reads '
              'Development after FC Start',
              m['PhaseLabel'] == 'Development', m)
        pg.wait_for_timeout(1200)
        undo = _btn(pg, 'Undo Stamp')
        check('HUNT-447 UI: Undo enables once a phase '
              'event is stamped', undo.is_enabled())
        box_on = undo.bounding_box()
        check('HUNT-447 UI: Undo geometry is stable '
              'across enable and disable at 360px',
              box_idle is not None and box_empty is not None
              and box_on is not None
              and abs(box_on['width'] - box_idle['width'])
              < 1.5 and abs(box_on['height']
                            - box_idle['height']) < 1.5
              and abs(box_empty['width'] - box_on['width'])
              < 1.5,
              (box_idle, box_empty, box_on))
        pg.screenshot(path=SHOTS + '/r63-undo-360.png')
        # Lower the FC target so the re-armed latch can
        # fire again on the live feed after the unstamp.
        set_ws(TargetFCTempF=200.0)
        undo.click(timeout=20000)
        fc2 = _wait_member(
            'FirstCrackStartElapsedSec',
            lambda v: v is not None and v == -1, 25)
        m = members('FirstCrackStartElapsedSec',
                    'FirstCrackStartTempF',
                    'DryEndElapsedSec', 'PhaseLabel',
                    '_FcSuggested')
        check('HUNT-447: Undo clears FC Start only '
              '(sentinel members, Dry End kept, phase '
              'reverts to Maillard)',
              fc2 == -1 and m['FirstCrackStartTempF'] == 0.0
              and m['DryEndElapsedSec'] == dry
              and m['PhaseLabel'] == 'Maillard', m)
        # The latch member itself is the re-arm proof;
        # firing again is proven by driving the
        # suggestion evaluator the way the temp change
        # handler does (the r48 pattern: the turning
        # point precondition is staged, since the
        # simulator's 392 F plateau confirms no TP on
        # this short a roast).
        if P.tag(B + 'TurningPointElapsedSec') is None \
                or P.tag(B + 'TurningPointElapsedSec') < 0:
            P.write_tags([(B + 'TurningPointElapsedSec',
                           5)])
            time.sleep(0.4)
        bt = float(P.tag(B + 'BeanTempF') or 0)
        probe(
            "import roastery.core as rc\n"
            "rc.evaluate_suggestions(%r, 30)\n"
            "RESULT = 1\n" % bt)
        sug = _wait_member(
            'SuggestionActive',
            lambda v: v in (True, 1), 20)
        m = members('SuggestionActive', 'SuggestionKind',
                    '_FcSuggested')
        check('HUNT-447: the FC suggestion latch is '
              're-armed and fires again',
              sug in (True, 1)
              and m['SuggestionKind'] == 'FCStart'
              and m['_FcSuggested'] in (True, 1), m)
        _btn(pg, 'FC Start').click(timeout=20000)
        fc3 = _wait_member(
            'FirstCrackStartElapsedSec',
            lambda v: v is not None and v >= 0, 25)
        check('HUNT-447: FC Start re-stamps after the '
              'unstamp', fc3 is not None and fc3 > dry,
              (fc, fc3))
        # Second Undo chain: FC again (latest), then
        # Dry End, until nothing is stamped.
        _btn(pg, 'Undo Stamp').click(timeout=20000)
        _wait_member('FirstCrackStartElapsedSec',
                     lambda v: v is not None and v == -1,
                     25)
        _btn(pg, 'Undo Stamp').click(timeout=20000)
        dry2 = _wait_member(
            'DryEndElapsedSec',
            lambda v: v is not None and v == -1, 25)
        m = members('DryEndElapsedSec', 'DryEndTempF',
                    'PhaseLabel')
        check('HUNT-447: a second Undo clears Dry End '
              'once FC Start is gone',
              dry2 == -1 and m['DryEndTempF'] == 0.0
              and m['PhaseLabel'] == 'Drying', m)
        # Re-stamp both, finish and save: the saved
        # document carries only the final stamps.
        _btn(pg, 'Dry End').click(timeout=20000)
        dry_f = _wait_member(
            'DryEndElapsedSec', lambda v: v is not None
            and v >= 0, 25)
        pg.wait_for_timeout(3000)
        _btn(pg, 'FC Start').click(timeout=20000)
        fc_f = _wait_member(
            'FirstCrackStartElapsedSec',
            lambda v: v is not None and v >= 0, 25)
        _btn(pg, 'Drop').click(timeout=20000)
        _wait_tag(B + 'State', 'Dropped', 25)
        _btn(pg, 'Finish').click(timeout=20000)
        _wait_tag(B + 'State', 'Complete', 25)
        r = probe(
            "import roastery.core as rc\n"
            "class V: pass\n"
            "class S: pass\n"
            "s = S(); s.view = V(); s.view.custom = V()\n"
            "RESULT = {'ret': rc.unstamp_last_event(s)}\n")
        # HUNT-509: unstamp at Complete is Undo Finish.
        check('HUNT-509: unstamp at Complete undoes Finish '
              '(returns True)', r['ret'] is True,
              r)
        set_ws(WeightOutG=170.0)
        _btn(pg, 'Save Batch').click(timeout=20000)
        pg.wait_for_timeout(4000)
        n = ws_no[0]
        doc = probe(
            "import roastery.batches as rb\n"
            "d = rb.get_batch(%d)\n"
            "doc = d['document'] if d else {}\n"
            "ev = doc.get('events') or {}\n"
            "RESULT = {'dry': (ev.get('dryEnd') or {})"
            ".get('t'), 'fc': (ev.get('fcStart') or {})"
            ".get('t'), 'phases': doc.get('phases')}\n"
            % n)
        check('HUNT-447: the saved batch document '
              'carries only the final stamps',
              doc['dry'] is not None
              and abs(doc['dry'] - dry_f) <= 1
              and doc['fc'] is not None
              and abs(doc['fc'] - fc_f) <= 1
              and doc['fc'] != fc, (doc, dry, fc, dry_f,
                                    fc_f))
        try:
            P.drain_pending()
        except Exception:
            pass
        time.sleep(1.0)
        rows = P.psql(
            "SELECT action FROM batch_events WHERE "
            "batch_number=%d ORDER BY id" % n)
        acts = [ln.strip() for ln in rows.splitlines()
                if ln.strip()]
        check("HUNT-447: 'Unstamp' press rows exist "
              'beside the original stamp rows '
              '(append-only)',
              acts.count('Unstamp First Crack Start') >= 2
              and acts.count('Unstamp Dry End') >= 1
              and acts.count('Dry End') >= 2
              and acts.count('First Crack Start') >= 3,
              acts)
        probe("import roastery.batches as rb\n"
              "rb.delete_batch(%d)\nRESULT = 1" % n)
    finally:
        ctx.close()
        if P.tag(B + 'State') != 'Idle':
            try:
                probe("import roastery.core as rc\n"
                      "rc.reset_batch()\nRESULT = 1")
            except Exception:
                pass
    set_ws(TargetFCTempF=385.0, WeightOutG=0.0)


# ------------------------------------------------------- HUNT-448
def _snapshot():
    """The bundle's whole footprint in the database as
    comparable text: batches and series at the
    backup's own millisecond precision (its documented
    format), side tables in full. The batches document
    reads with stockDeductedGrams and
    stockSettlePending removed on both sides: restore
    strips exactly those two keys (HUNT-540, round
    77), and the explicit strip check beside the
    snapshot comparison proves the restored document
    really lost them, so removing them here does not
    mask a missing strip."""
    q = {
        'batches': (
            "SELECT string_agg(batch_number || '~~' || "
            "coalesce(to_char(roast_start, 'YYYY-MM-DD "
            "HH24:MI:SS.MS'), '') || '~~' || "
            "coalesce(to_char(roast_end, 'YYYY-MM-DD "
            "HH24:MI:SS.MS'), '') || '~~' || bean_name "
            "|| '~~' || coalesce(drop_temp_f::text, '') "
            "|| '~~' || (data - 'stockDeductedGrams' "
            "- 'stockSettlePending')::text, "
            "E'\\n' ORDER BY "
            "batch_number) FROM batches"),
        'series': (
            "SELECT string_agg(batch_number || '~~' || "
            "t_offset_sec || '~~' || coalesce(to_char("
            "sample_ts, 'YYYY-MM-DD HH24:MI:SS.MS'), '') "
            "|| '~~' || bean_temp_f || '~~' || coalesce("
            "rate_of_rise_f::text, '') || '~~' || "
            "coalesce(fan_level::text, '') || '~~' || "
            "coalesce(heat_level::text, ''), E'\\n' "
            "ORDER BY batch_number, t_offset_sec, "
            "bean_temp_f) FROM batch_series"),
        'stock': (
            "SELECT string_agg(bean_name || '~~' || "
            "stock_g, E'\\n' ORDER BY bean_name) "
            "FROM bean_stock"),
        'blends': (
            "SELECT string_agg(recipe_name || '~~' || "
            "total_g || '~~' || name1 || '~~' || pct1 "
            "|| '~~' || name2 || '~~' || pct2 || '~~' || "
            "name3 || '~~' || pct3, E'\\n' ORDER BY "
            "recipe_name) FROM blend_recipes"),
        'schedule': (
            "SELECT string_agg(bean_name || '~~' || "
            "target_g || '~~' || note || '~~' || done, "
            "E'\\n' ORDER BY bean_name, target_g, note) "
            "FROM roast_schedule"),
    }
    return {k: P.psql(sql) for k, sql in q.items()}


def _counts():
    return {
        'batches': int(P.psql(
            'SELECT COUNT(*) FROM batches')),
        'series': int(P.psql(
            'SELECT COUNT(*) FROM batch_series')),
        'stock': int(P.psql(
            'SELECT COUNT(*) FROM bean_stock')),
        'blends': int(P.psql(
            'SELECT COUNT(*) FROM blend_recipes')),
        'schedule': int(P.psql(
            'SELECT COUNT(*) FROM roast_schedule'))}


def _backup():
    r = probe(
        "import roastery.batches as rb\n"
        "fn, text = rb.build_backup_text()\n"
        "RESULT = {'fn': fn, 'text': text}\n",
        timeout=120)
    return r['fn'], json.loads(r['text'])


def _restore(text):
    return probe(
        "import roastery.batches as rb\n"
        "try:\n"
        "    counts, msg = rb.restore_backup_text(TEXT)\n"
        "    RESULT = {'ok': True, 'counts': counts, "
        "'msg': msg}\n"
        "except Exception as e:\n"
        "    RESULT = {'ok': False, 'err': str(e)}\n"
        .replace('TEXT', repr(text)), timeout=120)


ADD_ROWS = """
    import time
    from roastery import core, batches
    class C(object):
        pass
    def fake():
        s = C()
        s.view = C()
        s.view.custom = C()
        s.session = C()
        s.session.custom = C()
        return s
    w = system.tag.writeBlocking
    r = system.tag.readBlocking
    CB = '[default]Roastery/CurrentBatch'
    name = (u'Caf' + unichr(233) + u' Ni' + unichr(241)
            + u'o Stra' + unichr(223) + u'e')
    out = {}
    out['bean'] = name
    s = fake()
    w(['[default]Roastery/StockEditor/Name',
       '[default]Roastery/StockEditor/Grams'],
      [name, 1000.0])
    batches.stock_editor_set(s)
    w(['[default]Roastery/BlendEditor/Name'],
      [u'R63 Blend'])
    w(['[default]Roastery/Calculator/BlendTotalG',
       '[default]Roastery/Calculator/BlendName1',
       '[default]Roastery/Calculator/BlendPct1',
       '[default]Roastery/Calculator/BlendName2',
       '[default]Roastery/Calculator/BlendPct2'],
      [200.0, name, 60.0, u'Other Bean', 40.0])
    batches.blend_editor_save(s)
    w(['[default]Roastery/ScheduleEditor/Bean',
       '[default]Roastery/ScheduleEditor/TargetG',
       '[default]Roastery/ScheduleEditor/Note'],
      [name, 200.0, u'r63 backup row'])
    batches.schedule_editor_add(s)
    row = [x for x in batches.schedule_rows()
           if x['bean'] == name][0]
    s.view.custom.schedSelId = row['id']
    try:
        batches.schedule_roast(s)
    except:
        # schedule_roast ends in a Perspective navigate,
        # which throws a Java throwable in gateway scope
        # (a bare except is the only catch that sees it)
        # AFTER the workspace staging has landed.
        pass
    out['staged'] = r([CB + '/BeanName'])[0].value
    core.charge()
    time.sleep(2)
    core.stamp_event('DryEnd', 'Dry End')
    time.sleep(1)
    core.stamp_event('FirstCrackStart', 'FC Start')
    time.sleep(1)
    core.drop()
    core.finish()
    out['save'] = batches.save_current_batch(s)
    # schedule_roast checked the row off; the bundle
    # carries no done flag and a restore appends rows
    # as not done, so reopen it here to keep the
    # pre-delete snapshot comparable byte for byte.
    s.view.custom.schedSelId = row['id']
    batches.schedule_toggle_done(s)
    out['batch'] = int(
        r([CB + '/BatchNumber'])[0].value)
    srows = [x for x in batches.stock_rows()
             if x['bean'] == name]
    out['stock'] = srows[0]['grams'] if srows else None
    RESULT = out
"""

DELETE_ROWS = """
    from roastery import batches
    class C(object):
        pass
    def fake():
        s = C()
        s.view = C()
        s.view.custom = C()
        s.session = C()
        s.session.custom = C()
        return s
    w = system.tag.writeBlocking
    name = (u'Caf' + unichr(233) + u' Ni' + unichr(241)
            + u'o Stra' + unichr(223) + u'e')
    s = fake()
    batches.delete_batch(NUM)
    w(['[default]Roastery/StockEditor/Name'], [name])
    batches.stock_editor_delete(s)
    w(['[default]Roastery/BlendEditor/Name'],
      [u'R63 Blend'])
    batches.blend_editor_delete(s)
    for row in [x for x in batches.schedule_rows()
                if x['bean'] == name]:
        s.view.custom.schedSelId = row['id']
        batches.schedule_delete(s)
    RESULT = {'left': len(batches.schedule_rows())}
"""


def backup_checks():
    fn, bundle = _backup()
    check('HUNT-448: the baseline backup carries the '
          'marker and version',
          bundle.get('roasteryBackup') == 2
          and fn.startswith('roastery-backup-'), fn)
    check('HUNT-448: the baseline backup holds 7 '
          'batches and 101 series rows',
          len(bundle.get('batches') or []) == 7
          and sum(len(e.get('series') or [])
                  for e in bundle['batches']) == 101,
          (len(bundle.get('batches') or []),
           sum(len(e.get('series') or [])
               for e in bundle['batches'])))
    check('HUNT-448: the baseline backup side tables '
          'are empty lists',
          bundle.get('beanStock') == []
          and bundle.get('blendRecipes') == []
          and bundle.get('roastSchedule') == [])

    add = probe(textwrap.dedent(ADD_ROWS), timeout=120)
    n = add['batch']
    check('HUNT-448 setup: the unicode batch and side '
          'rows land through the app paths',
          add['bean'] == UNI_BEAN_DB
          and add.get('staged') == UNI_BEAN_DB
          and n > 1048
          and add['stock'] == 800.0
          and _counts() == {'batches': 8, 'series': 101
                            + int(P.psql(
                                'SELECT COUNT(*) FROM '
                                'batch_series WHERE '
                                'batch_number=%d' % n)),
                            'stock': 1, 'blends': 1,
                            'schedule': 1},
          add)
    fn2, bundle2 = _backup()
    # ASCII-only JSON for the probe transport: the
    # bundle text rides a Jython byte-string literal,
    # where raw UTF-8 would be read back as Latin 1
    # mojibake; JSON \uXXXX escapes decode correctly
    # in restore_backup_text instead.
    text2 = json.dumps(bundle2)
    snap = _snapshot()
    counts_before = _counts()
    # HUNT-540 setup proof: the app-saved batch really
    # carries the actual-grams key restore must strip.
    grams_before = P.psql(
        "SELECT data ? 'stockDeductedGrams' FROM "
        "batches WHERE batch_number = %d" % n)
    probe(textwrap.dedent(
        DELETE_ROWS.replace('NUM', str(n))), timeout=120)
    gone = _counts()
    check('HUNT-448 setup: the added rows delete back '
          'to the baseline counts',
          gone == {'batches': 7, 'series': 101,
                   'stock': 0, 'blends': 0,
                   'schedule': 0}, gone)
    r = _restore(text2)
    check('HUNT-448: the restore reports the batch and '
          'side rows restored, none skipped',
          r['ok'] and r['counts']['restored'] == 1
          and r['counts']['stockAdded'] == 1
          and r['counts']['blendsAdded'] == 1
          and r['counts']['scheduleAdded'] == 1, r)
    # HUNT-457 (round 65) and HUNT-540 (round 77): the
    # deliberate differences are the restored batch's
    # stockDeducted flag, cleared because restore
    # deducts nothing (the pre-delete snapshot carries
    # it true from the app save that deducted), and
    # the stockDeductedGrams and stockSettlePending
    # keys restore strips, removed from both snapshot
    # reads in _snapshot and proven absent here.
    stripped = P.psql(
        "SELECT (data->>'stockDeducted') || '|' || "
        "(data ? 'stockDeductedGrams') || '|' || "
        "(data ? 'stockSettlePending') FROM batches "
        "WHERE batch_number = %d" % n)
    check('HUNT-540: restore strips stockDeductedGrams '
          'and stockSettlePending, flag cleared',
          grams_before == 't'
          and stripped == 'false|false|false',
          (grams_before, stripped))
    snap['batches'] = snap['batches'].replace(
        '"stockDeducted": true',
        '"stockDeducted": false')
    check('HUNT-448: the restored database state is '
          'identical to the pre-delete snapshot '
          '(HUNT-457 flag clear and HUNT-540 strips '
          'aside)',
          _snapshot() == snap
          and _counts() == counts_before,
          {k: (_snapshot()[k] == snap[k])
           for k in snap})
    r2 = _restore(text2)
    check('HUNT-448: a second restore skips every '
          'batch with no batch count change',
          r2['ok'] and r2['counts']['restored'] == 0
          and r2['counts']['skipped']
          == len(bundle2['batches'])
          and _counts()['batches']
          == counts_before['batches'], r2)
    # Number conflict: the unicode batch's entry made
    # into a DIFFERENT roast (shifted roast times and
    # a different roastUUID, so neither duplicate rule
    # can skip it) carrying batch 1042's taken number.
    from datetime import datetime, timedelta

    def _shift(ts):
        dt = datetime.strptime(ts[:23],
                               '%Y-%m-%dT%H:%M:%S.%f') \
            + timedelta(hours=2)
        return dt.strftime('%Y-%m-%dT%H:%M:%S.') \
            + '%03d+0000' % (dt.microsecond // 1000)

    entry = [e for e in bundle2['batches']
             if e['batchNumber'] == n][0]
    centry = dict(entry, batchNumber=1042)
    centry['roastStart'] = _shift(entry['roastStart'])
    centry['roastEnd'] = _shift(entry['roastEnd'])
    cdoc = dict(centry['document'])
    cart = dict(cdoc.get('artisan') or {})
    cident = dict(cart.get('identity') or {})
    cident['roastUUID'] = 'r63-conflict-other-roast'
    cart['identity'] = cident
    cdoc['artisan'] = cart
    centry['document'] = cdoc
    conflict = dict(bundle2)
    conflict['batches'] = [centry]
    conflict['beanStock'] = []
    conflict['blendRecipes'] = []
    conflict['roastSchedule'] = []
    r3 = _restore(json.dumps(conflict))
    newn = int(P.psql('SELECT MAX(batch_number) FROM '
                      'batches'))
    check('HUNT-448: a number conflict restore '
          'renumbers to the next free number',
          r3['ok'] and r3['counts']['renumbered'] == 1
          and r3['counts']['restored'] == 1
          and newn > n, (r3, newn))
    doc = probe(
        "import roastery.batches as rb\n"
        "d = rb.get_batch(%d)\n"
        "RESULT = {'docnum': (d['document'] or {})"
        ".get('batchNumber'), 'bean': d['beanName']}\n"
        % newn)
    check('HUNT-448: the renumbered batch document '
          'follows its new number',
          doc['docnum'] == newn
          and doc['bean'] == UNI_BEAN_DB, doc)
    probe("import roastery.batches as rb\n"
          "rb.delete_batch(%d)\nRESULT = 1" % newn)
    # Malformed bundles: refused with zero writes.
    base_counts = _counts()
    bads = {
        'not JSON': 'this is not json {',
        'no marker': json.dumps(
            {'batches': [], 'beanStock': [],
             'blendRecipes': [], 'roastSchedule': []}),
        'wrong version': json.dumps(
            {'roasteryBackup': 3, 'batches': [],
             'beanStock': [], 'blendRecipes': [],
             'roastSchedule': []}),
    }
    for label, text in bads.items():
        r = _restore(text)
        check('HUNT-448: a malformed bundle (%s) is '
              'refused with zero writes' % label,
              not r['ok'] and _counts() == base_counts,
              r)
    # Leave the section as it found the lab.
    probe(textwrap.dedent(
        DELETE_ROWS.replace('NUM', str(n))), timeout=120)
    check('HUNT-448 cleanup: the section leaves the '
          'baseline counts',
          _counts() == {'batches': 7, 'series': 101,
                        'stock': 0, 'blends': 0,
                        'schedule': 0}, _counts())


# ------------------------------------------------------------ final
def restore_baseline():
    r = subprocess.run(
        [sys.executable, LAB + '/cleanup_workspace.py'],
        capture_output=True, timeout=600)
    check('baseline: cleanup_workspace.py exits clean',
          r.returncode == 0,
          (r.stdout or b'')[-300:]
          + (r.stderr or b'')[-300:])
    P.write_tags([
        (B + 'RoRDeltaSpanSec', 20), (B + 'AucBegin', 'TP'),
        (B + 'ChargeWeightG', 200),
        (B + 'WeightOutG', 0.0),
        (B + 'DefectsWeightG', 0.0),
        (B + 'MoisturePct', 10.5),
        (B + 'RoastedMoisturePct', 0.0),
        (B + 'HarvestYear', 2025), (B + 'RoasterHeating', 0),
        (B + 'SimSeeking', False), (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'BeanName', 'Ethiopia Guji'),
        (B + 'BeanSizeMinMm', 0.0),
        (B + 'BeanSizeMaxMm', 0.0),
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
    check('final: batches are 1042 to 1048',
          P.psql('SELECT string_agg(batch_number::text, '
                 "',' ORDER BY batch_number) FROM batches")
          == '1042,1043,1044,1045,1046,1047,1048')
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
          and float(P.tag(B + 'WeightOutG')) == 0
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
          all(n in defs for n in BASELINE_NAMES),
          defs[:200])


def ui_checks():
    try:
        _ui_checks_inner()
    except Exception:
        import traceback
        check('UI section completed without an escape',
              False, traceback.format_exc()[-600:])


def _ui_checks_inner():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    with sync_playwright() as pw:
        browser = R5.launch(pw)
        try:
            summary_checks(browser)
            unstamp_checks(browser)
        finally:
            try:
                browser.close()
            except Exception:
                pass
    P.write_tags([('[default]Roastery/'
                   'SelectedBatchNumber', 1042)])


def main():
    static_checks()
    probe_setup()
    try:
        hunt444_checks()
        ui_checks()
        try:
            backup_checks()
        except Exception:
            import traceback
            check('backup section completed without an '
                  'escape', False,
                  traceback.format_exc()[-600:])
    finally:
        probe_teardown()
    restore_baseline()
    final_checks()
    print('R63 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
