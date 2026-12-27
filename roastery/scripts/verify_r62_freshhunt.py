#!/usr/bin/env python3
"""Round 62 fresh-hunt verification: a pure testing
round hunting round 61's three features (Quick Stage
HUNT-433, Roast Again outcome HUNT-434, Summary Weight
out HUNT-435) under real use and in combination, the
HUNT-431 bare-except family under fresh fault shapes,
and the standing general pass. Two hunters worked in
parallel; seven defects were confirmed, each
reproduced in isolation before it was scored.

HUNT-436: the Summary card's Weight loss, Total loss,
Total yield and Organic loss lines did the raw
arithmetic with only a WeightOutG > 0 gate; the
HUNT-74 / loss_yield_density guards never reached
them when HUNT-435 put the field on the card. A
weight out typed above the charge (250 on a 200 g
charge, a scale misread) read WEIGHT LOSS -25.0%,
TOTAL LOSS -25.0% and TOTAL YIELD 125.0% on the card
while the document saved from that card's own Save
Batch row stored the guarded 0.0 and no yield at all.
The four expressions now carry the guards: loss and
total loss read 0.0 when the out weight reaches the
charge, yield clamps to 0..100, and organic loss
requires a positive weight loss and clamps to
0..100, matching loss_yield_density exactly.

HUNT-437: the Summary Weight out field binds
bidirectionally to WeightOutG, and a direct binding
has no clamp: typing -30 wrote -30.0 to the tag and
into the saved document, bypassing the HUNT-129
editor clamp and the HUNT-146 form clamp. The clamp
now lives on the member: the WeightOutG valueChanged
tag script (both tag setup scripts) calls
roastery.core.on_weight_out, which writes a negative
reading back as 0, so every writer gets the guard.

HUNT-438: Quick Stage's bean-change clear missed
three green-bean attributes: HarvestYear and
BeanSizeMinMm / BeanSizeMaxMm survived a bean change
and were saved under the new bean, the HUNT-369
hazard in numeric form. The clear now zeroes them
with moisture and density (QUICK_STAGE_ZERO_ON_BEAN_
CHANGE, plus HarvestYear to 0).

HUNT-439: Quick Stage after a Roast Again staging
left RoastAgainSource and RoastAgainOutcome set, so
the MetaCard paired the newly staged bean with the
source batch's outcome line. quick_stage_submit now
clears the outcome staging when the bean changes
(a charge-only stage keeps it).

HUNT-440: a trailing-space retype of the same bean
in Quick Stage compared unequal to the staged name,
ran the full descriptive clear, and stored the
padded name. The staged BeanName is stripped before
the comparison and the write.

HUNT-441: the Quick Stage form's declared limits
(charge max 2000, target 200 to 600) were not
enforced by the submit path: the shared clamp only
guards at 0 for these members, so a library submit
staged a 99999 F target behind a success toast, and
an empty payload toasted a staging that never
happened. The submit now refuses out-of-range
values by name and answers an empty payload with
'Nothing to stage'.

HUNT-442: the Roast Again outcome toast never
rendered for any real batch. roast_again_outcome_
text joined its segments with chr(183) in a byte
string, putting a raw 0xB7 byte in the result;
core._toast_text tried UTF-8, raised, and its
unicode() fallback decoded as UTF-8 and raised too,
so show_toast's bare except swallowed the toast.
The join is now a unicode join, and _toast_text
falls back to Latin 1 (which maps every byte), so
no byte string can silently kill a toast again.

HUNT-443: a selective fault on Roastery/Batches/
Update during Save stranded the stock deduction:
the deduction landed, the note claimed it, but the
stockDeducted flag persist was that query and its
except: pass hid the failure, so a later delete
(HUNT-363 settles only a recorded deduction) never
refunded. The save note now says the deduction
could not be recorded and that deleting the batch
will not refund the stock.

Dismissed: Hunter A's dock anomaly (the Quick
Stage dock not opening in their sessions) did not
reproduce in this suite's quiet-lab sessions; the
dock opens and submits at 360 dark and 320 light.
Settled items stay settled (see the round 62
section of the docs).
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
SHOTS = '/tmp/r62-shots'
PASSES = [0]
FAILS = []
OUTCOME_1042 = ('dropped 252 F at 00:19 \u00b7 '
                'Dry/Mai/Dev --/--/37 \u00b7 DTR 36.8% '  # HUNT-508
                '\u00b7 loss 14.0% \u00b7 AUC 1.4')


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
    "        ['[default]R62Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R62Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R62Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R62Probe', 'tagType': 'Folder',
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
    _seq[0] = int(P.tag('[default]R62Probe/ResultSeq')
                  or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R62Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=60):
    P.write_tags([('[default]R62Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R62Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R62Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R62Probe/Result') or ''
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
    builder = src(BUILDER)
    setup = src(SETUP)
    setup_a = src(SETUP_A)
    builder_regen_checks()
    button_rule_checks()

    qs = fn_body(core, 'quick_stage_submit')
    check('HUNT-438 pin: the numeric clear set exists',
          'QUICK_STAGE_ZERO_ON_BEAN_CHANGE' in core
          and "'BeanSizeMinMm'" in core
          and "'BeanSizeMaxMm'" in core
          and "pairs.append(('HarvestYear', 0))" in qs)
    check('HUNT-439 pin: Quick Stage clears the Roast '
          'Again staging on a bean change',
          'clear_roast_again_outcome(reset_levels=True)' in qs)
    check('HUNT-440 pin: the staged bean name is '
          'stripped in the submit',
          "v = v.strip()" in qs)
    check('HUNT-441 pin: the submit enforces the form '
          'range and refuses an empty payload',
          'outside the range the ' in qs
          and 'Nothing to stage' in qs
          and 'float(v) > 2000' in qs)
    check('HUNT-437 pin: on_weight_out lives in core '
          'and both tag setup scripts carry the script',
          'def on_weight_out(' in core
          and 'on_weight_out' in setup
          and 'on_weight_out' in setup_a)
    check('HUNT-442 pin: the outcome join is unicode '
          'and _toast_text has the Latin 1 fallback',
          "u' \\u00b7 '.join(parts)" in batches
          and "decode('latin-1')" in core)
    save = fn_body(batches, 'save_current_batch')
    # HUNT-525 (polish round 76): the flag rides the
    # Insert now, so there is no separate flag persist
    # to fail; the pin tracks the atomic order.
    check('HUNT-443 pin superseded by HUNT-525: '
          'deduction before Insert, flag in document',
          '_deducted = stock_deduct(' in save
          and "doc['stockDeducted'] = True" in save
          and save.index('_deducted = stock_deduct(')
              < save.index('_run(NQ_INSERT'))
    summ = src(VIEWS + '/Summary/view.json')
    check('HUNT-436 pin: the Summary loss lines carry '
          'the guards',
          'WeightOutG} >= {[default]Roastery/'
          'CurrentBatch/ChargeWeightG}, 0.0' in summ
          and '}, 100.0, if((' in summ
          and 'WeightOutG} < {[default]Roastery/'
          'CurrentBatch/ChargeWeightG}' in summ)
    check('HUNT-435 regression pin: the Summary Weight '
          'out field still binds bidirectionally',
          '"bidirectional": true' in summ
          and 'WOutIn' in summ)


# ------------------------------------------------------------ probes
QS = (
    "import roastery.core as rc\n"
    "class V: pass\n"
    "class S: pass\n"
    "s = S(); s.view = V(); s.view.custom = V()\n"
    "rc.quick_stage_submit(s, PAYLOAD)\n"
    "RESULT = {'note': getattr(s.view.custom, "
    "'stageNote', None)}\n")


def qs(payload):
    return probe(QS.replace('PAYLOAD', repr(payload)))


def probe_checks():
    # ---- HUNT-437: the member clamp
    P.write_tags([(B + 'WeightOutG', -30.0)])
    time.sleep(1.2)
    check('HUNT-437: a negative WeightOutG write reads '
          'back as 0', P.tag(B + 'WeightOutG') == 0.0,
          P.tag(B + 'WeightOutG'))
    P.write_tags([(B + 'WeightOutG', 172.0)])
    time.sleep(0.8)
    check('HUNT-437: a positive WeightOutG write is '
          'untouched', P.tag(B + 'WeightOutG') == 172.0,
          P.tag(B + 'WeightOutG'))
    P.write_tags([(B + 'WeightOutG', 0.0)])

    # ---- HUNT-442: outcome text shape
    r = probe(
        "import roastery.batches as rb, "
        "roastery.core as rc\n"
        "doc = {'totalSec': 19, 'dropTempF': 252.0, "
        "'events': {'fcStart': {'t': 12}}, "
        "'phases': {'dryingSec': 5, 'maillardSec': 7, "
        "'developmentSec': 7, 'dtrPct': 36.8}, "
        "'weightLossPct': 14.0, 'metadata': "
        "{'WeightOutG': 172.0}, 'auc': 1.4}\n"
        "t = rb.roast_again_outcome_text(doc)\n"
        "RESULT = {'uni': isinstance(t, unicode), "
        "'text': rc._toast_text(t)}\n")
    check('HUNT-442: the outcome text is unicode',
          r['uni'] is True, r)
    check('HUNT-442: the outcome text survives '
          '_toast_text intact',
          r['text'] == OUTCOME_1042, r)
    r = probe(
        "import roastery.core as rc\n"
        "RESULT = {'mid': rc._toast_text("
        "'a ' + chr(183) + ' b'), 'lat': "
        "rc._toast_text('caf' + chr(233))}\n")
    check('HUNT-442: a raw middle dot byte string no '
          'longer kills _toast_text',
          r['mid'] == 'a \u00b7 b', r)
    check('HUNT-442: a Latin 1 byte string decodes',
          r['lat'] == 'caf\u00e9', r)

    # ---- Quick Stage family
    set_ws(BeanName='Bean A Full', Origin='OriginA',
           Region='RegionA', Farm='FarmA',
           Altitude='2000', Variety='Heirloom',
           Process='Washed', MoisturePct=11.5,
           DensityGL=720.0, HarvestYear=2024,
           BeanSizeMinMm=15.0, BeanSizeMaxMm=18.0,
           ChargeWeightG=200.0, TargetDropTempF=415.0,
           State='Idle')
    qs({'BeanName': 'Bean A Full '})
    m = members('BeanName', 'Origin', 'MoisturePct',
                'HarvestYear', 'BeanSizeMinMm')
    check('HUNT-440: a padded retype of the same bean '
          'keeps its details',
          m['Origin'] == 'OriginA'
          and m['MoisturePct'] == 11.5
          and m['HarvestYear'] == 2024, m)
    check('HUNT-440: the stored name is stripped',
          m['BeanName'] == 'Bean A Full', m)
    qs({'BeanName': 'Bean B'})
    m = members('Origin', 'Region', 'Farm', 'Altitude',
                'Variety', 'Process', 'MoisturePct',
                'DensityGL', 'HarvestYear',
                'BeanSizeMinMm', 'BeanSizeMaxMm')
    check('HUNT-438: a bean change clears the string '
          'members', all(m[k] == '' for k in (
              'Origin', 'Region', 'Farm', 'Altitude',
              'Variety', 'Process')), m)
    check('HUNT-438: a bean change zeroes moisture, '
          'density, sizes and harvest year',
          m['MoisturePct'] == 0.0
          and m['DensityGL'] == 0.0
          and m['BeanSizeMinMm'] == 0.0
          and m['BeanSizeMaxMm'] == 0.0
          and m['HarvestYear'] == 0, m)
    r = qs({'TargetDropTempF': 99999})
    m = members('TargetDropTempF')
    check('HUNT-441: a 99999 F target is refused and '
          'nothing is written',
          m['TargetDropTempF'] == 415.0
          and r['note'] is not None
          and 'outside the range' in r['note'], (m, r))
    r = qs({'ChargeWeightG': 5000})
    m = members('ChargeWeightG')
    check('HUNT-441: a 5000 g charge is refused',
          m['ChargeWeightG'] == 200.0
          and r['note'] is not None
          and 'outside the range' in r['note'], (m, r))
    r = qs({})
    check('HUNT-441: an empty payload gets the honest '
          'note, not a success toast',
          r['note'] is not None
          and 'Nothing to stage' in r['note'], r)
    qs({'TargetDropTempF': 420})
    m = members('TargetDropTempF')
    check('QS regression: an in-range target stages',
          m['TargetDropTempF'] == 420.0, m)
    qs({'TargetDropTempF': 415})
    # HUNT-439: staging clears on a bean change only
    P.write_tags([(RA_SRC, 1042),
                  (RA_OUT, 'dropped 252 F at 00:19')])
    time.sleep(0.4)
    qs({'BeanName': 'Bean C'})
    check('HUNT-439: a Quick Stage bean change clears '
          'the Roast Again staging',
          int(P.tag(RA_SRC) or 0) == 0
          and (P.tag(RA_OUT) or '') == '')
    P.write_tags([(RA_SRC, 1043), (RA_OUT, 'x')])
    time.sleep(0.4)
    qs({'ChargeWeightG': 180})
    check('HUNT-439: a charge-only stage keeps the '
          'Roast Again staging',
          int(P.tag(RA_SRC) or 0) == 1043)
    P.write_tags([(RA_SRC, 0), (RA_OUT, '')])
    set_ws(ChargeWeightG=200.0)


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


def _row_text(pg, caption):
    # The caption style class uppercases the rendered
    # text (WEIGHT LOSS), so match case-insensitively
    # and climb from the leaf span to the row.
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
                # ---- HUNT-436: the Summary guards
                set_ws(State='Complete',
                       DropElapsedSec=600,
                       ChargeWeightG=200.0,
                       WeightOutG=250.0,
                       DefectsWeightG=0.0,
                       MoisturePct=11.0,
                       RoastedMoisturePct=10.0)
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                dismiss(pg, 10)
                wl = _row_text(pg, 'Weight loss')
                tl = _row_text(pg, 'Total loss')
                ty = _row_text(pg, 'Total yield')
                ol = _row_text(pg, 'Organic loss')
                check('HUNT-436 UI: weight out above '
                      'the charge reads 0.0% loss, 0.0% '
                      'total loss, 100.0% yield, no '
                      'organic loss',
                      '0.0%' in wl and '0.0%' in tl
                      and '100.0%' in ty and '--' in ol,
                      (wl, tl, ty, ol))
                pg.screenshot(
                    path=SHOTS + '/r62-summary-360-dark.png')
                set_ws(WeightOutG=170.0)
                pg.wait_for_timeout(2500)
                wl = _row_text(pg, 'Weight loss')
                ty = _row_text(pg, 'Total yield')
                ol = _row_text(pg, 'Organic loss')
                check('HUNT-436 UI: the in-range values '
                      'still compute (15.0 / 85.0 / 14.0)',
                      '15.0%' in wl and '85.0%' in ty
                      and '14.0%' in ol, (wl, ty, ol))

                # ---- HUNT-437: typing a negative into
                # the field never writes a negative.
                # HUNT-584 (round 81) put inputBounds
                # minimum 0 on the field, so the
                # component now refuses -30 outright and
                # the previous 170 stands; before that
                # the member clamp wrote it back as 0.
                # Pin updated by the round 81 finisher:
                # assert the refusal exactly, not 0.
                wout = pg.locator(
                    "[data-component="
                    "'ia.input.numeric-entry-field'] "
                    "input")
                check('HUNT-437 UI: the Summary weight '
                      'out field renders enabled after '
                      'drop', wout.count() > 0
                      and wout.first.is_enabled())
                wout.first.click(timeout=20000)
                wout.first.fill('-30')
                wout.first.press('Enter')
                pg.wait_for_timeout(2500)
                check('HUNT-437 UI: typing -30 is refused '
                      'by the minimum 0 field (HUNT-584), '
                      'WeightOutG stays 170, never negative',
                      float(P.tag(B + 'WeightOutG')) == 170,
                      P.tag(B + 'WeightOutG'))
                wout.first.click(timeout=20000)
                wout.first.fill('172')
                wout.first.press('Enter')
                pg.wait_for_timeout(2500)
                check('HUNT-437 UI: typing 172 writes '
                      '172', float(P.tag(
                          B + 'WeightOutG')) == 172,
                      P.tag(B + 'WeightOutG'))
                set_ws(State='Idle', DropElapsedSec=-1,
                       WeightOutG=0.0, MoisturePct=10.5,
                       RoastedMoisturePct=0.0)

                # ---- Quick Stage dock (the Hunter A
                # anomaly recheck) + HUNT-439 in the UI
                P.write_tags([(RA_SRC, 1042),
                              (RA_OUT, OUTCOME_1042)])
                time.sleep(0.4)
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                dismiss(pg, 10)
                stage = pg.get_by_role(
                    'button', name='Stage',
                    exact=True).first
                check('QS UI: the Stage button is '
                      'present and enabled at Idle',
                      stage.count() > 0
                      and stage.is_enabled())
                stage.click(timeout=20000)
                pg.wait_for_timeout(2500)
                dock = pg.locator('.docked-view-right')
                check('QS UI: the Quick Stage dock '
                      'opens (the round 62 hunter '
                      'anomaly does not reproduce)',
                      dock.count() > 0
                      and 'Stage Next Roast' in body(pg))
                fields = pg.locator(
                    "[data-component='ia.input.form'] "
                    "input.ia_form__field, "
                    "[data-component='ia.input.form'] "
                    "textarea.ia_form__field")
                idx = _field_index(pg, 'Bean name')
                check('QS UI: the dock form has a Bean '
                      'name field', idx >= 0, idx)
                if idx >= 0:
                    fields.nth(idx).fill('R62 UI Bean')
                pg.screenshot(
                    path=SHOTS + '/r62-quickstage-360-dark.png')
                dock.get_by_role(
                    'button', name='Stage',
                    exact=True).first.click(timeout=20000)
                pg.wait_for_timeout(2500)
                check('HUNT-439 UI: the Quick Stage '
                      'submit stages the new bean and '
                      'clears the Roast Again outcome',
                      P.tag(B + 'BeanName')
                      == 'R62 UI Bean'
                      and int(P.tag(RA_SRC) or 0) == 0
                      and (P.tag(RA_OUT) or '') == '',
                      (P.tag(B + 'BeanName'),
                       P.tag(RA_SRC), P.tag(RA_OUT)))
                check('QS UI: the MetaCard no longer '
                      'shows the source outcome row',
                      'SOURCE OUTCOME' not in body(pg))
            finally:
                ctx.close()

            # ---- HUNT-442: the Roast Again toast
            ctx, pg = open_pg(browser, '/log', 1280, 900)
            try:
                import re as _re
                cell = pg.locator('div').filter(
                    has_text=_re.compile(r'^1,042$')).first
                cell.click(timeout=20000)
                pg.wait_for_timeout(1500)
                btns = pg.evaluate("""() => {
                  const els = [...document
                    .querySelectorAll(
                      '[data-component-path]')];
                  return els.filter(e => e.getAttribute(
                    'data-component')
                    === 'ia.input.button')
                    .map(e => ({path: e.getAttribute(
                      'data-component-path'),
                      text: (e.innerText || '')
                        .trim().slice(0, 50)}));
                }""")
                ra = [b for b in btns
                      if b['text'] == 'Roast Again']
                check('HUNT-442 UI: the Roast Again '
                      'button is found on the Log page',
                      len(ra) > 0, btns[:8])
                if ra:
                    pg.locator(
                        '[data-component-path="%s"]'
                        % ra[0]['path']).first.click(
                        timeout=20000)
                    seen = ''
                    t0 = time.time()
                    while time.time() - t0 < 15:
                        pg.wait_for_timeout(1200)
                        seen = body(pg)
                        if 'Last time:' in seen:
                            break
                    check('HUNT-442 UI: the templating '
                          'toast renders with the '
                          'outcome line',
                          'templated on batch 1042'
                          in seen
                          and 'Last time:' in seen
                          and 'Dry/Mai/Dev 26/37/37'
                          in seen, seen[-400:])
                    pg.screenshot(
                        path=SHOTS
                        + '/r62-ra-toast-1280.png')
            finally:
                ctx.close()

            # ---- 320px light: dock geometry
            P.write_tags([('[default]Roastery/'
                           'AppSettings/ThemeMode',
                           'Light')])
            ctx, pg = open_pg(browser, '/', 320, 740)
            try:
                pg.get_by_role(
                    'button', name='Stage',
                    exact=True).first.click(timeout=20000)
                pg.wait_for_timeout(2500)
                overflow = pg.evaluate(
                    "() => document.documentElement"
                    ".scrollWidth")
                check('QS UI: the dock fits 320px '
                      'light with no horizontal '
                      'overflow',
                      'Stage Next Roast' in body(pg)
                      and overflow <= 320, overflow)
                pg.screenshot(
                    path=SHOTS
                    + '/r62-quickstage-320-light.png')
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


# ------------------------------------------------- HUNT-443 save
SELFAULT = r'''
from java.lang import RuntimeException
REAL_DB = system.db
TARGET = '__TARGET__'
class SelDB(object):
    def runNamedQuery(self, *a, **k):
        path = a[0] if a else None
        if TARGET == '*' or path == TARGET:
            raise RuntimeException(
                'sel fault on ' + str(path))
        return REAL_DB.runNamedQuery(*a, **k)
    def __getattr__(self, name):
        return getattr(REAL_DB, name)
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
    db = SelDB()
    perspective = FakePerspective()
    def __getattr__(self, name):
        return getattr(system, name)
class Bag(object):
    pass
class FakeView(object):
    def getChild(self, name):
        return None
class FakeSelf(object):
    def __init__(self):
        self.view = FakeView()
        self.view.custom = Bag()
        self.session = Bag()
        self.session.custom = Bag()
    def getChild(self, name):
        return None
def attempt(fn):
    try:
        r = fn()
        return 'returned %r' % (r,)
    except Exception as e:
        return 'PYEXC %s' % str(e)[:100]
    except:
        return 'BARE-ESCAPE'
import roastery.batches as b
import roastery.core as c
import roastery.artisan as a
_real = (b.system, c.system, a.system)
_fake = FakeSystem()
b.system = _fake
c.system = _fake
a.system = _fake
SELF = FakeSelf()
'''
UNPATCH = """
b.system = _real[0]
c.system = _real[1]
a.system = _real[2]
RESULT = OUT
"""
SAVE_BODY = """
    OUT = {}
    OUT['save'] = attempt(
        lambda: b.save_current_batch(SELF))
    OUT['note'] = getattr(SELF.view.custom,
                          'saveNote', None)
    """
PRIMARY = 'C$0:0:3:1:0$0:2[0].0:0'


def _run_fault(target, body):
    return probe(SELFAULT.replace('__TARGET__', target)
                 + textwrap.dedent(body) + UNPATCH)


def fault_save_checks():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright

    def dismiss(pg, timeout=15):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                btn = pg.get_by_text('AGREE & CLOSE')
                if btn.count() > 0 \
                        and btn.first.is_visible():
                    btn.first.click(timeout=5000)
                    pg.wait_for_timeout(900)
                    continue
            except Exception:
                pass
            try:
                if pg.get_by_text('AGREE & CLOSE') \
                        .count() == 0:
                    return
            except Exception:
                return
            pg.wait_for_timeout(400)

    def wait_tag(path, want, timeout=25):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if P.tag(path) == want:
                return True
            time.sleep(0.7)
        return False

    def click_path(pg, path):
        pg.locator('[data-component-path="%s"]'
                   % path).first.click(timeout=20000)

    P.psql("DELETE FROM bean_stock WHERE "
           "bean_name='R62 Fault Bean'")
    P.psql("INSERT INTO bean_stock (bean_name, "
           "stock_g) VALUES ('R62 Fault Bean', 500)")
    probe("import roastery.core as c\n"
          "c.reset_batch()\nRESULT = 1")
    time.sleep(0.4)
    set_ws(BeanName='R62 Fault Bean',
           ChargeWeightG=200.0, WeightOutG=0.0)
    bn = int(P.tag(B + 'BatchNumber'))
    with sync_playwright() as pw:
        browser = R5.launch(pw)
        try:
            pg = browser.new_page(
                viewport={'width': 1600, 'height': 1000})
            pg.goto(BASE + '/',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            dismiss(pg)
            click_path(pg, PRIMARY)
            ok = wait_tag(B + 'State', 'Roasting', 20)
            check('HUNT-443 setup: the fault roast '
                  'charges', ok, P.tag(B + 'State'))
            pg.wait_for_timeout(3000)
            for _ in range(10):
                if P.tag(B + 'State') in (
                        'Dropped', 'Complete'):
                    break
                try:
                    click_path(pg, PRIMARY)
                except Exception:
                    pass
                pg.wait_for_timeout(2200)
            for _ in range(6):
                if P.tag(B + 'State') == 'Complete':
                    break
                try:
                    click_path(pg, PRIMARY)
                except Exception:
                    pass
                wait_tag(B + 'State', 'Complete', 5)
                pg.wait_for_timeout(800)
            check('HUNT-443 setup: the fault roast '
                  'completes',
                  P.tag(B + 'State') == 'Complete',
                  P.tag(B + 'State'))
        finally:
            try:
                browser.close()
            except Exception:
                pass
    set_ws(WeightOutG=170.0)
    r = _run_fault('Roastery/Batches/Update', SAVE_BODY)
    note = r['note'] or ''
    # HUNT-525: an Update fault no longer strands the
    # deduction; the flag landed with the Insert.
    check('HUNT-443 superseded by HUNT-525: the '
          'Update-faulted save returns with the '
          'deduction note',
          r['save'].startswith('returned')
          and 'Stock: deducted 200 g' in note, r)
    check('HUNT-525: the deduction and the flag both '
          'landed',
          P.psql("SELECT stock_g FROM bean_stock "
                 "WHERE bean_name='R62 Fault Bean'")
          == '300'
          and 'stockDeducted' in P.psql(
              'SELECT data::text FROM batches WHERE '
              'batch_number=%d' % bn))
    r = probe(
        "class Bag(object):\n        pass\n"
        "class FakeView(object):\n        pass\n"
        "class FakeSelf(object):\n"
        "    def __init__(self):\n"
        "        self.view = FakeView()\n"
        "        self.view.custom = Bag()\n"
        "    def getChild(self, name):\n"
        "        return None\n"
        "import roastery.batches as b\n"
        "SELF = FakeSelf()\n"
        "SELF.view.custom.selBatchNumber = %d\n"
        "SELF.view.custom.confirmDelete = True\n"
        "b.confirm_delete(SELF)\n"
        "RESULT = SELF.view.custom.selNote\n" % bn)
    check('HUNT-525: deleting the batch refunds the '
          'recorded deduction',
          P.psql("SELECT stock_g FROM bean_stock "
                 "WHERE bean_name='R62 Fault Bean'")
          == '500'
          and P.psql('SELECT COUNT(*) FROM batches '
                     'WHERE batch_number=%d' % bn)
          == '0', r)
    P.psql("DELETE FROM bean_stock WHERE "
           "bean_name='R62 Fault Bean'")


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
        (B + 'WeightOutG', 0.0),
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


def main():
    static_checks()
    probe_setup()
    try:
        probe_checks()
        ui_checks()
        fault_save_checks()
    finally:
        probe_teardown()
    restore_baseline()
    final_checks()
    print('R62 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
