#!/usr/bin/env python3
"""Round 59 fresh-hunt verification: the feature round.

Round 57's survey found headline Artisan parity complete
for Eric's SR800 setup, so round 59 surveyed the app's
own rough edges instead: the small quality-of-life gaps
a real home roaster feels on roast day. The ranked
survey (full text in the round 59 docs section):

A1  The Log cannot be searched (no filter on the batch
    tables; the Date column showed no year). BUILT as
    HUNT-422.
A2  No stock awareness anywhere near the roast (stock
    lived only on the Log page; a save deducted silently;
    the stock card's batch math ignored the staged
    charge weight). BUILT as HUNT-423.
A3  DEFECT: the dock Reset and a dock Charge at Complete
    kept the just saved batch number, so the next roast
    ran under a taken number and its save was refused.
    HUNT-420.
A4  Staging a bean needs the full 118 input Settings
    form. DEFERRED: a real layout build, and it overlaps
    the Settings form's role; not forced this round.
A5  DEFECT: batches.new_roast had no live roast guard;
    the Roast page New Roast paths reset a roast in
    progress. HUNT-421.
A6  Roast Again hides the source batch's outcome.
    DEFERRED: the figures are one Log detour away, and
    the MetaCard already grows by the stock line this
    round; not forced.
A7  'New Batch' beside 'New Roast' cost mis-taps into
    the manual entry editor. The Log header button is
    'Add Past Batch' now. HUNT-424.

HUNT-425 (found by this suite's own save proof): the
refresh broadcast's fallback send was the one unguarded
send in _send_all_sessions. A headless caller has no
session to cover, and the throw is a Java throwable,
so a headless save_current_batch landed fully and then
reported itself as failed partway. The fallback send is
guarded now, bare except per the HUNT-36 convention;
the save note checks below run headless and prove it.
CAND-B1 (Hunter B): a floating cluster covered the Log
tab label at 320px. DISMISSED by the coordinator's own
DOM probe: the cluster is the Perspective client's own
app bar reveal chrome (bar-reveal / panel-action
trial-clock / timer-icon classes), not app rendered and
not app positionable.

Checked clean by the round's hunters (details in the
docs): round 58's HUNT-413 to HUNT-419 under regression
with new hostile inputs; the live roast flow at 360
dark and 320 light; a 6 click fan burst lossless; the
newest features chained (schedule, stock, blends, Roast
Again, playback); math parity (phase shares sum to
100.0, DTR and weight loss exact).

The suite exits nonzero when any check fails (round 41
lesson). Live sections use SQL fixtures at batch numbers
90059 and 90060 and remove them afterwards; the final
section verifies the clean lab baseline.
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
BASELINE_NAMES = ['High bean temp', 'Drop approaching',
                  'First crack watch']
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
BASE = ('http://localhost:8088/data/perspective/client'
        '/Roastery')
SHOTS = '/tmp/r59-shots'
PASSES = [0]
FAILS = []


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
    "        ['[default]R59Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R59Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R59Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R59Probe', 'tagType': 'Folder', 'tags': [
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
    _seq[0] = int(P.tag('[default]R59Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R59Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=60):
    P.write_tags([('[default]R59Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R59Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R59Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R59Probe/Result') or ''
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
    skip = {'LAB', 'GW', 'PROJ', 'SCHEMAS'}

    def names_of(n):
        out = []
        for t in n.targets:
            if isinstance(t, ast.Name):
                out.append(t.id)
            elif isinstance(t, ast.Tuple):
                out += [e.id for e in t.elts
                        if isinstance(e, ast.Name)]
            else:
                return None
        return out

    nodes = []
    for n in tree.body:
        if isinstance(n, ast.Assign):
            nm = names_of(n)
            if nm is None or not nm or nm[0] in skip:
                continue
            nodes.append(n)
        elif isinstance(n, ast.FunctionDef):
            nodes.append(n)
    code = '\n\n'.join(ast.get_source_segment(src(BUILDER), n)
                       for n in nodes)
    scratch = tempfile.mkdtemp(prefix='r59-regen-')
    try:
        ns = {'os': os, 'json': json, 'copy': __import__('copy'),
              'shutil': shutil, 'sys': sys, 'PROJ': scratch,
              'LAB': LAB, 'GW': 'x',
              'SCHEMAS': LAB + '/knowledge/schemas-2027'}
        exec(compile(code, 'builder-extract', 'exec'), ns)
        for view_name, fn_name in (
                ('BatchesPanel', 'batches_panel_view'),
                ('MetaCard', 'meta_card_view'),
                ('LogPage', 'log_page_view')):
            ns['write_view'](('Views', view_name), ns[fn_name]())
            got = open(scratch + '/com.inductiveautomation'
                       '.perspective/views/Views/' + view_name
                       + '/view.json', encoding='utf-8').read()
            want = src(VIEWS + '/' + view_name + '/view.json')
            check('builder regeneration matches the repo %s '
                  'view byte for byte' % view_name, got == want)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def static_checks():
    core = src(CORE)
    batches = src(BATCHES)
    builder = src(BUILDER)

    check('HUNT-420: core names the SelectMaxNumber query',
          "NQ_BATCHES_SELECT_MAX = "
          "'Roastery/Batches/SelectMaxNumber'" in core)
    nxt = fn_body(core, '_next_untaken_number')
    check('HUNT-420: the next number follows the HUNT-86 '
          'rule', 'cur > max_db' in nxt
          and 'max(max_db, cur) + 1' in nxt, nxt[:300])
    adv = fn_body(core, '_advance_number_if_taken')
    check('HUNT-420: the advance runs SelectMaxNumber and '
          'writes only a changed number',
          'runNamedQuery(NQ_BATCHES_SELECT_MAX' in adv
          and 'if nxt != int(cur or 0):' in adv, adv[:300])
    rb = fn_body(core, 'reset_batch')
    check('HUNT-420: reset_batch advances a taken number',
          '_advance_number_if_taken()' in rb)
    ch = fn_body(core, 'charge')
    check('HUNT-420: charge advances a taken number '
          'before the press reconcile',
          '_advance_number_if_taken()' in ch
          and ch.index('_advance_number_if_taken()')
          < ch.index('reconcile_press_pending'), ch[:400])
    dp = fn_body(core, 'dock_press')
    check('HUNT-423: dock_press warns on the transition '
          'into Roasting only',
          "was_state != 'Roasting'" in dp
          and 'stock_charge_warning()' in dp
          and "show_toast(self, warn, 'warning')" in dp,
          dp[:400])

    nr = fn_body(batches, 'new_roast')
    check('HUNT-421: new_roast refuses during a live roast '
          'with the sibling toast text',
          "if state not in ('Idle', 'Complete'):" in nr
          and 'A roast is in progress. Finish or reset it '
          in nr and 'before starting another.' in nr,
          nr[:500])
    check('HUNT-422: the filter helpers exist',
          'def _filter_fold(v):' in batches
          and 'def filter_batches_dataset(self, ds):'
          in batches
          and 'def filter_text_changed(self, text):'
          in batches)
    ff = fn_body(batches, '_filter_fold')
    check('HUNT-422: the fold trims, lowers and folds the '
          'sharp s without a literal sharp s in the file',
          "u'\\u00df'" in ff and 'ß' not in batches)
    fds = fn_body(batches, 'filter_batches_dataset')
    check('HUNT-422: the filter matches bean or number, '
          'deletes descending and records the shown count',
          "'bean_name'" in fds and "'batch_number'" in fds
          and 'deleteRow' in fds
          and 'batchesShown' in fds, fds[:400])
    sbg = fn_body(batches, '_stock_batch_g')
    check('HUNT-423: the stock batch size reads the staged '
          'charge weight with the 200 g fallback',
          'ChargeWeightG' in sbg and 'STOCK_BATCH_G' in sbg,
          sbg[:300])
    sds = fn_body(batches, 'stock_dataset')
    check('HUNT-423: the stock card math uses the staged '
          'batch size', '_stock_batch_g()' in sds
          and '/ STOCK_BATCH_G' not in sds, sds[:300])
    check('HUNT-423: the stock line and warning helpers '
          'exist', 'def stock_line_text():' in batches
          and 'def stock_charge_warning():' in batches)
    scb = fn_body(batches, 'save_current_batch')
    check('HUNT-423: the save note names a landed '
          'deduction', "' Stock: deducted %s g" in scb
          and 'if _deducted:' in scb, scb[-800:])
    sas = fn_body(batches, '_send_all_sessions')
    check('HUNT-425: the broadcast fallback send is '
          'guarded', 'if not delivered:' in sas
          and 'try:' in sas.split('if not delivered:')[1]
          and 'except:' in sas.split('if not delivered:')[1],
          sas[-500:])

    for var, path in (('CORE_CODE', CORE),
                      ('BATCHES_CODE', BATCHES)):
        m = re.search(r"%s = r'''(.*?)'''" % var, builder,
                      re.S)
        check('builder %s matches the repo library byte '
              'for byte' % var,
              m is not None and m.group(1) == src(path))

    panel = load_view('BatchesPanel')
    check('HUNT-422: the panel carries the filter view '
          'props', panel['custom'].get('filterText') == ''
          and panel['custom'].get('batchesShown') == 0,
          panel['custom'])
    fin = find_comp(panel, 'BatchFilterIn')
    check('HUNT-422: the filter field is a text field with '
          'per keystroke updates and the change script',
          fin is not None
          and fin['type'] == 'ia.input.text-field'
          and fin['props'].get('deferUpdates') is False
          and 'filter_text_changed'
          in fin['propConfig']['props.text']['onChange']
          ['script'], fin)
    for tname in ('BatchTable', 'BatchTablePhone',
                  'BatchTableFullPhone'):
        t = find_comp(panel, tname)
        b = t['propConfig']['props.data']['binding']
        trs = b.get('transforms') or []
        col = [c for c in t['props']['columns']
               if c['field'] == 'roast_start'][0]
        check('HUNT-422: %s filters through the library '
              'and its date shows the year' % tname,
              any('filter_batches_dataset' in (tr.get('code')
                  or '') for tr in trs)
              and col['dateFormat'] == 'MM-DD-YY h:mm a',
              (trs, col))
    fel = find_comp(panel, 'FilterEmptyLabel')
    check('HUNT-422: the no match label keys off the '
          'filter text and the shown count, and does NOT '
          'carry roast-cols-full (that class is display '
          'none below 900px in the stylesheet, the trap '
          'the first live pass caught)',
          fel is not None
          and fel['props']['text']
          == 'No batches match the filter.'
          and 'filterText' in fel['propConfig']
          ['props.style.classes']['binding']['config']
          ['expression']
          and 'batchesShown' in fel['propConfig']
          ['props.style.classes']['binding']['config']
          ['expression']
          and 'roast-cols-full' not in fel['propConfig']
          ['props.style.classes']['binding']['config']
          ['expression']
          and 'roast-cols-full' not in fel['props']
          ['style']['classes'], fel)
    meta = load_view('MetaCard')
    check('HUNT-423: the MetaCard carries a Stock row '
          'bound through stock_line_text',
          any(d.get('props', {}).get('text') == 'Stock'
              for d in walk_dicts(meta))
          and any('stock_line_text()' in (
              (tr.get('code') or ''))
              for d in walk_dicts(meta)
              for tr in ((d.get('binding') or {})
                         .get('transforms') or [])))
    log = load_view('LogPage')
    texts = [d['props']['text'] for d in walk_dicts(log)
             if isinstance(d.get('props'), dict)
             and 'text' in d['props']]
    check('HUNT-424: the Log header button reads Add Past '
          'Batch and no LogPage control reads New Batch',
          'Add Past Batch' in texts
          and 'New Batch' not in texts, texts)

    builder_regen_checks()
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


# ------------------------------------------------------------ live probes
def hunt420_checks():
    set_ws(State='Complete', BatchNumber=1042)
    r = probe(textwrap.dedent("""
        import roastery.core as c
        c._dock_route_key('Reset')
        RESULT = {'state': c.read_members(['State'])['State'],
                  'num': c.read_members(['BatchNumber'])
                  ['BatchNumber']}
        """))
    check('HUNT-420 live: dock Reset at Complete advances '
          'the saved number', r == {'state': 'Idle',
          'num': 1049}, r)

    set_ws(State='Complete', BatchNumber=1042)
    r = probe(textwrap.dedent("""
        import roastery.core as c
        c.charge()
        RESULT = {'state': c.read_members(['State'])['State'],
                  'num': c.read_members(['BatchNumber'])
                  ['BatchNumber']}
        """))
    check('HUNT-420 live: Charge at Complete starts the '
          'new roast on a fresh number',
          r == {'state': 'Roasting', 'num': 1049}, r)
    probe("import roastery.core as c\nc.reset_batch()\n"
          "RESULT = True")

    set_ws(State='Idle', BatchNumber=1049)
    r = probe(textwrap.dedent("""
        import roastery.core as c
        c.charge()
        RESULT = {'state': c.read_members(['State'])['State'],
                  'num': c.read_members(['BatchNumber'])
                  ['BatchNumber']}
        """))
    check('HUNT-420 live: an untaken number is kept',
          r == {'state': 'Roasting', 'num': 1049}, r)
    probe("import roastery.core as c\nc.reset_batch()\n"
          "RESULT = True")

    set_ws(State='Idle', BatchNumber=1042)
    r = probe(textwrap.dedent("""
        import roastery.core as c
        c.reset_batch()
        RESULT = {'state': c.read_members(['State'])['State'],
                  'num': c.read_members(['BatchNumber'])
                  ['BatchNumber']}
        """))
    check('HUNT-420 live: reset alone advances a taken '
          'number', r == {'state': 'Idle', 'num': 1049}, r)
    set_ws(State='Idle', BatchNumber=1042)


def hunt421_checks():
    for state in ('Roasting', 'Dropped', 'Cooling'):
        set_ws(State=state, BatchNumber=1042)
        r = probe(textwrap.dedent("""
            import roastery.batches as b
            import roastery.core as c
            b.new_roast(None)
            RESULT = {'state': c.read_members(['State'])
                      ['State'],
                      'num': c.read_members(['BatchNumber'])
                      ['BatchNumber']}
            """))
        check('HUNT-421 live: new_roast refuses while %s '
              'and the roast survives' % state,
              r == {'state': state, 'num': 1042}, r)
    set_ws(State='Complete', BatchNumber=1042)
    r = probe(textwrap.dedent("""
        import roastery.batches as b
        import roastery.core as c
        try:
            b.new_roast(None)
        except:
            pass
        RESULT = {'state': c.read_members(['State'])['State'],
                  'num': c.read_members(['BatchNumber'])
                  ['BatchNumber']}
        """))
    check('HUNT-421 live: new_roast still proceeds at '
          'Complete', r == {'state': 'Idle', 'num': 1049}, r)
    set_ws(State='Idle', BatchNumber=1042)


def hunt423_probe_checks():
    set_ws(BeanName='Ethiopia Guji', ChargeWeightG=200)
    r = probe(textwrap.dedent("""
        import roastery.batches as b
        b._run(b.NQ_STOCK_SET, {'bean_name': 'Ethiopia Guji',
                                'stock_g': 100})
        RESULT = {'line': b.stock_line_text(),
                  'warn': b.stock_charge_warning()}
        """))
    check('HUNT-423 live: the stock line and the charge '
          'warning name the shortfall',
          r == {'line': '100 g on hand, short of a 200 g '
                'charge.',
                'warn': 'Low stock: 100 g of Ethiopia Guji '
                'on hand for a 200 g charge.'}, r)
    r = probe(textwrap.dedent("""
        import roastery.batches as b
        b._run(b.NQ_STOCK_SET, {'bean_name': 'Ethiopia Guji',
                                'stock_g': 850})
        RESULT = {'line': b.stock_line_text(),
                  'warn': b.stock_charge_warning()}
        """))
    check('HUNT-423 live: sufficient stock counts full '
          'charges and warns about nothing',
          r == {'line': '850 g on hand, 4 full charges at '
                '200 g.', 'warn': ''}, r)
    set_ws(ChargeWeightG=150)
    r = probe(textwrap.dedent("""
        import roastery.batches as b
        ds = b.stock_dataset()
        rows = []
        for i in range(ds.getRowCount()):
            rows.append([ds.getValueAt(i, c) for c in
                         range(ds.getColumnCount())])
        RESULT = {'line': b.stock_line_text(), 'rows': rows}
        """))
    row = [x for x in r['rows'] if x[0] == 'Ethiopia Guji']
    check('HUNT-423 live: the line and the stock card math '
          'follow the staged charge weight',
          r['line'] == '850 g on hand, 5 full charges at '
          '150 g.' and row and row[0][2] == 5.7
          and row[0][3] == 'OK', r)
    set_ws(ChargeWeightG=200, BeanName='Untracked Bean')
    r = probe(textwrap.dedent("""
        import roastery.batches as b
        RESULT = {'line': b.stock_line_text(),
                  'warn': b.stock_charge_warning()}
        """))
    check('HUNT-423 live: an untracked bean says so and '
          'never warns', r == {'line': 'Not tracked in '
          'stock.', 'warn': ''}, r)
    set_ws(BeanName='')
    r = probe("import roastery.batches as b\n"
              "RESULT = {'line': b.stock_line_text()}")
    check('HUNT-423 live: no bean staged asks for one',
          r == {'line': 'Set a bean to see stock.'}, r)
    set_ws(BeanName='Ethiopia Guji', ChargeWeightG=200)
    probe("import roastery.batches as b\n"
          "b._run(b.NQ_STOCK_DELETE, "
          "{'bean_name': 'Ethiopia Guji'})\nRESULT = True")


def filter_probe_checks():
    total = int(P.psql('SELECT COUNT(*) FROM batches'))
    guji = int(P.psql("SELECT COUNT(*) FROM batches WHERE "
                      "bean_name ILIKE '%guji%'"))

    def run_filter(text):
        return probe(textwrap.dedent("""
            import roastery.batches as b
            import system
            class _C(object):
                pass
            vw = _C()
            vw.custom = _C()
            vw.custom.filterText = %s
            vw.custom.batchesShown = -1
            me = _C()
            me.view = vw
            ds = system.db.runNamedQuery(
                'Roastery/Batches/SelectAll', {})
            out = b.filter_batches_dataset(me, ds)
            rows = []
            for i in range(out.getRowCount()):
                rows.append(out.getValueAt(i, 'batch_number'))
            RESULT = {'rows': rows,
                      'shown': vw.custom.batchesShown}
            """) % json.dumps(text))

    r = run_filter('guji')
    check('HUNT-422 live: a bean substring narrows the '
          'rows and records the count',
          len(r['rows']) == guji and r['shown'] == guji, r)
    r = run_filter('GUJI')
    check('HUNT-422 live: matching is case insensitive',
          len(r['rows']) == guji and r['shown'] == guji, r)
    r = run_filter('1044')
    check('HUNT-422 live: a batch number substring finds '
          'exactly that batch', r['rows'] == [1044]
          and r['shown'] == 1, r)
    r = run_filter('zzz')
    check('HUNT-422 live: no match empties the table and '
          'records zero', r['rows'] == []
          and r['shown'] == 0, r)
    r = run_filter('')
    check('HUNT-422 live: an empty filter passes every '
          'row through', len(r['rows']) == total
          and r['shown'] == total, r)


def save_note_checks():
    probe(textwrap.dedent("""
        import roastery.batches as b
        b._run(b.NQ_STOCK_SET, {'bean_name': 'Ethiopia Guji',
                                'stock_g': 1000})
        RESULT = True
        """))

    def save(number, bean):
        return probe(textwrap.dedent("""
            import roastery.batches as b
            import roastery.core as c
            import system
            class _C(object):
                pass
            vw = _C()
            vw.custom = _C()
            vw.custom.saveNote = ''
            me = _C()
            me.view = vw
            now = system.date.now()
            c.write_members([
                ('BatchNumber', %d), ('BeanName', %s),
                ('ChargeWeightG', 200),
                ('ChargeTime',
                 system.date.addMinutes(now, -10)),
                ('DropTime', now), ('DropTempF', 410.0),
                ('DropElapsedSec', 600),
                ('State', 'Complete')])
            b.save_current_batch(me)
            RESULT = {'note': vw.custom.saveNote}
            """) % (number, json.dumps(bean)))

    r = save(90059, 'Ethiopia Guji')
    check('HUNT-423 live: the save note names the '
          'deduction and the balance left',
          r == {'note': 'Saved batch 90059 to the database.'
                ' Stock: deducted 200 g, 800 g left.'}, r)
    left = P.psql("SELECT stock_g FROM bean_stock WHERE "
                  "bean_name = 'Ethiopia Guji'")
    check('HUNT-423 live: the deduction itself landed',
          left == '800', left)
    r = save(90060, 'Untracked Bean R59')
    check('HUNT-423 live: a save with no stock row keeps '
          'the plain note', r == {'note': 'Saved batch '
          '90060 to the database.'}, r)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           'IN (90059, 90060)')
    P.psql('DELETE FROM batch_events WHERE batch_number '
           'IN (90059, 90060)')
    P.psql('DELETE FROM batches WHERE batch_number '
           'IN (90059, 90060)')
    P.psql('DELETE FROM bean_stock')


# ------------------------------------------------------------ live UI
OVERFLOW_JS = """
() => {
  const de = document.documentElement;
  const vw = de.clientWidth;
  const clipped = [];
  document.querySelectorAll('*').forEach(el => {
    const cs = getComputedStyle(el);
    if (cs.textOverflow === 'ellipsis' &&
        cs.overflow === 'hidden') return;
    if (el.children.length === 0 && el.offsetParent !== null) {
      if (el.scrollWidth > el.clientWidth + 1) {
        const t = (el.textContent || '').trim().slice(0, 40);
        if (t) clipped.push(t);
      }
    }
  });
  return {vw: vw, docW: de.scrollWidth,
          clipped: clipped.slice(0, 10),
          nClipped: clipped.length};
}
"""


def measure(pg, label):
    m = pg.evaluate(OVERFLOW_JS)
    check(label + ': no horizontal overflow',
          m['docW'] <= m['vw'], m)
    check(label + ': no clipped leaf text',
          m['nClipped'] == 0, m['clipped'])


def dismiss_wait(pg, timeout=25):
    """The Maker Personal Use modal can land seconds
    after the page; polish2's dismiss only catches it if
    it is already up, and an early return on its absence
    fires before it ever appears. Poll: click the AGREE
    button whenever it shows, and only give up once the
    modal has been absent for a good while."""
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
            if pg.get_by_text('Personal Use Only').count() == 0:
                if clicked or time.time() - t0 > 10:
                    return
        except Exception:
            pass
        pg.wait_for_timeout(500)


def body_has(pg, text):
    try:
        return pg.evaluate(
            '(t) => document.body.innerText.includes(t)',
            text)
    except Exception:
        return False


def wait_body(pg, text, timeout=25):
    return P.wait_until(lambda: body_has(pg, text), timeout)


def ui_checks():
    os.makedirs(SHOTS, exist_ok=True)
    P.psql("INSERT INTO bean_stock (bean_name, stock_g) "
           "VALUES ('Ethiopia Guji', 100) ON CONFLICT "
           "(bean_name) DO UPDATE SET stock_g = 100")
    set_ws(BeanName='Ethiopia Guji', ChargeWeightG=200,
           State='Idle', BatchNumber=1042)
    TM = '[default]Roastery/AppSettings/ThemeMode'
    P.write_tags([(TM, 'Dark')])
    from playwright.sync_api import sync_playwright
    browser = None
    with sync_playwright() as pw:
        for attempt in range(3):
            try:
                browser = pw.chromium.launch()
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(5)
        try:
            pg = browser.new_page(
                viewport={'width': 360, 'height': 800})
            pg.goto(BASE + '/')
            dismiss_wait(pg)
            check('HUNT-423 UI: the MetaCard stock line '
                  'shows the shortfall at 360 dark',
                  wait_body(pg, '100 g on hand, short of a '
                            '200 g charge.'))
            measure(pg, 'Roast 360 dark')
            pg.screenshot(path=SHOTS
                          + '/r59-roast-360-dark.png')
            pg.get_by_role('button', name='Charge',
                           exact=True).first.click(timeout=20000)
            check('HUNT-423 UI: charging on short stock '
                  'raises the warning toast and still '
                  'charges',
                  wait_body(pg, 'Low stock: 100 g of '
                            'Ethiopia Guji on hand for a '
                            '200 g charge.', 12)
                  and P.wait_until(
                      lambda: P.tag(B + 'State') == 'Roasting',
                      15))
            probe("import roastery.core as c\n"
                  "c.reset_batch()\nRESULT = True")
            # HUNT-420 through the real dock: stage the
            # Complete state, reload so the dock paints
            # its Complete actions, click Reset.
            probe(textwrap.dedent("""
                import roastery.core as c
                c.write_members([('State', 'Complete'),
                                 ('BatchNumber', 1042)])
                c.update_dock_actions()
                RESULT = True
                """))
            pg.goto(BASE + '/')
            dismiss_wait(pg)
            pg.wait_for_timeout(2500)
            pg.get_by_role('button', name='Reset / New Roast',
                           exact=True).first.click(
                               timeout=20000)
            check('HUNT-420 UI: the dock Reset at Complete '
                  'advances the saved number',
                  P.wait_until(
                      lambda: P.tag(B + 'BatchNumber') == 1049,
                      20)
                  and P.tag(B + 'State') == 'Idle',
                  (P.tag(B + 'BatchNumber'), P.tag(B + 'State')))
            set_ws(BatchNumber=1042)

            pg.goto(BASE + '/log')
            dismiss_wait(pg)
            check('Log UI: the seeded batches render',
                  wait_body(pg, '1,044'))
            check('HUNT-422 UI: the Log date shows the '
                  'year', bool(pg.evaluate(
                      "() => /\\d{2}-\\d{2}-\\d{2} "
                      "\\d{1,2}:\\d{2}/.test("
                      "document.body.innerText)")))
            check('HUNT-424 UI: the header button reads '
                  'Add Past Batch',
                  pg.get_by_role('button',
                                 name='Add Past Batch')
                  .count() > 0)
            field = pg.get_by_placeholder(
                'Bean name or batch number')
            field.click(timeout=20000)
            field.fill('1044')
            ok = P.wait_until(
                lambda: body_has(pg, '1,044')
                and not body_has(pg, '1,043'), 20)
            check('HUNT-422 UI: typing a number narrows '
                  'the table to that batch', bool(ok))
            pg.screenshot(path=SHOTS
                          + '/r59-log-filter-360-dark.png')
            field.fill('zzz')
            check('HUNT-422 UI: a filter with no match '
                  'shows the no match note',
                  wait_body(pg, 'No batches match the '
                            'filter.', 20))
            field.fill('')
            check('HUNT-422 UI: clearing the filter '
                  'restores every row',
                  P.wait_until(lambda: body_has(pg, '1,043'),
                               20))
            measure(pg, 'Log 360 dark')

            P.write_tags([(TM, 'Light')])
            pg2 = browser.new_page(
                viewport={'width': 320, 'height': 800})
            pg2.goto(BASE + '/')
            dismiss_wait(pg2)
            check('HUNT-423 UI: the stock line renders at '
                  '320 light', wait_body(
                      pg2, '100 g on hand, short of a 200 g '
                      'charge.'))
            measure(pg2, 'Roast 320 light')
            pg2.screenshot(path=SHOTS
                           + '/r59-roast-320-light.png')
            pg2.goto(BASE + '/log')
            dismiss_wait(pg2)
            check('Log UI: batches render at 320 light',
                  wait_body(pg2, '1,044'))
            measure(pg2, 'Log 320 light')
            pg2.close()
            pg.close()
        finally:
            browser.close()
    P.write_tags([(TM, 'System')])
    P.psql('DELETE FROM bean_stock')


# ------------------------------------------------------------ final
def restore_baseline():
    # The tag writes come first: cleanup_workspace.py's
    # own flow presses dock actions (Charge, stamps,
    # Drop), so anything written after it would race its
    # presses; run it last so the slots it clears and the
    # events it deletes stay cleared.
    P.write_tags([(B + 'BatchNumber', 1042),
                  ('[default]Roastery/SelectedBatchNumber',
                   1042),
                  ('[default]Roastery/AppSettings/ThemeMode',
                   'System')])
    time.sleep(0.5)
    r = subprocess.run(
        [sys.executable, LAB + '/cleanup_workspace.py'],
        capture_output=True, timeout=300)
    check('baseline: cleanup_workspace.py exits clean',
          r.returncode == 0,
          (r.stdout or b'')[-300:] + (r.stderr or b'')[-300:])
    # cleanup_workspace.py does not restore SimSeeking;
    # the UI flows above leave it True (the sim seeking
    # during the charged minutes), so write it back here.
    P.write_tags([(B + 'SimSeeking', False)])
    time.sleep(1.0)


def final_state_checks():
    check('final: 7 batches',
          P.psql('SELECT COUNT(*) FROM batches') == '7')
    check('final: 101 series',
          P.psql('SELECT COUNT(*) FROM batch_series')
          == '101')
    check('final: 0 events',
          P.psql('SELECT COUNT(*) FROM batch_events') == '0')
    check('final: bean_stock empty',
          P.psql('SELECT COUNT(*) FROM bean_stock') == '0')
    check('final: blend_recipes empty',
          P.psql('SELECT COUNT(*) FROM blend_recipes') == '0')
    check('final: roast_schedule empty',
          P.psql('SELECT COUNT(*) FROM roast_schedule')
          == '0')
    defs = json.loads(P.tag(DEFS) or '[]')
    check('final: AlarmDefsJson at the 3 alarm baseline',
          [d.get('name') for d in defs] == BASELINE_NAMES,
          defs)
    check('final: State Idle', P.tag(B + 'State') == 'Idle',
          P.tag(B + 'State'))
    check('final: BatchNumber 1042',
          P.tag(B + 'BatchNumber') == 1042,
          P.tag(B + 'BatchNumber'))
    check('final: BeanName Ethiopia Guji',
          P.tag(B + 'BeanName') == 'Ethiopia Guji',
          P.tag(B + 'BeanName'))
    check('final: ChargeWeightG 200',
          P.tag(B + 'ChargeWeightG') == 200,
          P.tag(B + 'ChargeWeightG'))
    check('final: RoRDeltaSpanSec 20',
          P.tag(B + 'RoRDeltaSpanSec') == 20,
          P.tag(B + 'RoRDeltaSpanSec'))
    check('final: AucBegin TP',
          P.tag(B + 'AucBegin') == 'TP', P.tag(B + 'AucBegin'))
    check('final: SimSeeking False',
          P.tag(B + 'SimSeeking') in (False, 0),
          P.tag(B + 'SimSeeking'))
    check('final: ThemeMode System',
          P.tag('[default]Roastery/AppSettings/ThemeMode')
          == 'System',
          P.tag('[default]Roastery/AppSettings/ThemeMode'))
    check('final: detail staged on batch 1042',
          P.tag('[default]Roastery/SelectedBatchNumber')
          == 1042,
          P.tag('[default]Roastery/SelectedBatchNumber'))
    slots = P.read_tags(
        ['[default]Roastery/PressSlots/Slot%02d' % i
         for i in range(16)])
    check('final: PressSlots empty',
          all(not s for s in slots), slots)
    names = P.read_tags(
        [B + 'CustomEvent%dName' % i for i in range(1, 5)])
    check('final: custom event slots unnamed',
          all(not n for n in names), names)


def main():
    static_checks()
    probe_setup()
    try:
        hunt420_checks()
        hunt421_checks()
        hunt423_probe_checks()
        filter_probe_checks()
        save_note_checks()
        ui_checks()
    finally:
        probe_teardown()
    restore_baseline()
    final_state_checks()
    print('PASSES: %d, FAILURES: %d'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILED CHECKS:')
        for f in FAILS:
            print(' -', f)
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
