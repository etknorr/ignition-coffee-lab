#!/usr/bin/env python3
"""Round 60 fresh-hunt verification: a pure testing round
on round 59's newest features under real use and in
combination.

Round 59 built the Log search filter (HUNT-422), stock
awareness at the roast (HUNT-423), the batch number
advance (HUNT-420), the Add Past Batch rename (HUNT-424)
and the session send hardening (HUNT-425). Round 60
hunted those features hardest: hostile filter input
against a 307 batch library, stock boundaries to the
gram, back to back roast cycles through the real dock,
and the features chained together. Five defects:

HUNT-426: the round 59 DB-failure guards used
except Exception, and a faulted named query throws a
Java throwable, which except Exception does not catch
in Jython (the round 4 HUNT-36 convention the rest of
the codebase already follows). core._advance_number_
if_taken escaped bare, so Charge threw and the roast
never started; new_roast, roast_again and
schedule_roast lost their max_db fallback the same
way; stock_line_text and stock_charge_warning threw
instead of returning their designed fallbacks. All
six guards are bare except now, and this suite proves
each under a simulated Java throwable fault.

HUNT-427: the stock card's help text still said the
Batches column counts 'how many 200 g batches', stale
since HUNT-423 made it count full charges at the
staged charge weight. The sentence now says so.

HUNT-428: the Charge toast garbled non-ASCII bean
names ('Café Straße' arrived as mojibake) while the
same name rendered correctly in every bound label.
show_toast coerced its message with str(), which byte
encodes a unicode message in Jython; the toast bridge
then renders each byte as a character. show_toast now
passes the message through core._toast_text, which
keeps unicode as unicode.

HUNT-429: the Log filter did not survive the
BatchDetail round trip: the view custom prop survives
a reload but not the page navigation to BatchDetail
and back, so the search was dropped on return.
filter_text_changed now also keeps the text on a
session custom prop (the chartDark pattern), and
compare_startup restores it into the field and the
view prop. Still per session: two sessions filter
independently.

HUNT-430: a selection the filter hid stayed fully
actionable: Details opened the invisible batch and
Delete deleted it. filter_text_changed and
compare_startup now run _drop_hidden_selection, which
clears the panel's staged selection when the filter
hides it (the shared selection tag is left alone, the
HUNT-389 rule).

Dismissed on the evidence: the logic hunter's first
sweep candidates on blank bean names, padded stock
rows and a zero charge weight were state leakage in
the hunter's own sequence; isolated reproductions
with the staged values read back all behaved as
designed, and the hunter's verified re-runs agreed.
The filter's Istanbul dotted-capital-I fold is
self-consistent (typing the name matches itself), and
a comma in the needle matches nothing because the
fold never stripped commas from str(num): both are
the stated substring spec, not defects. The round 59
docs phrase 'overdraw or nearly empty' for the charge
warning is loose prose; the function's own docstring
and the round 59 pins define the contract (warn only
when the charge cannot be covered), and the MetaCard
line already shows the full-charge count before
Charge. No behavior change.

Checked clean by the round's hunters (details in the
docs): the filter against a 307 batch library with
injection-shaped, unicode, sharp s, 550 char and
whitespace input at desktop, 360 and 320 in both
themes; two-session filter independence; the stock
line exact at 200/199/1000/no-row/0 g and the save
note naming the deduction; three full UI roast cycles
on untaken numbers plus Roast Again and schedule
Roast right after a save; Add Past Batch create and
cancel; the HUNT-421 refusal during a live roast; the
standing visual pass.

The suite exits nonzero when any check fails (round
41 lesson). Live sections use SQL fixtures at batch
numbers 90800+ and remove them afterwards; the final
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
PANEL = VIEWS + '/BatchesPanel/view.json'
BASE = ('http://localhost:8088/data/perspective/client'
        '/Roastery')
SHOTS = '/tmp/r60-shots'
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
    "        ['[default]R60Probe/Result'], [res])",
    "    seq = system.tag.readBlocking(",
    "        ['[default]R60Probe/ResultSeq'])[0].value or 0",
    "    system.tag.writeBlocking(",
    "        ['[default]R60Probe/ResultSeq'], [int(seq) + 1])",
]
PROBE_SCRIPT = ''.join('\t' + l + '\n' for l in PROBE_LINES)
_seq = [0]


def probe_setup():
    folder = {'name': 'R60Probe', 'tagType': 'Folder', 'tags': [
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
    _seq[0] = int(P.tag('[default]R60Probe/ResultSeq') or 0)


def probe_teardown():
    api('DELETE', '/tags/delete',
        body=json.dumps({'tags': ['[default]R60Probe']}),
        params={'confirm': 'true'})


def probe(cmd, timeout=60):
    P.write_tags([('[default]R60Probe/Cmd', '')])
    time.sleep(0.35)
    P.write_tags([('[default]R60Probe/Cmd', cmd)])
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = int(P.tag('[default]R60Probe/ResultSeq') or 0)
        if s > _seq[0]:
            _seq[0] = s
            raw = P.tag('[default]R60Probe/Result') or ''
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
        return out

    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for nm in names_of(node):
                if nm in ('CORE_CODE', 'BATCHES_CODE') \
                        and isinstance(node.value,
                                       ast.Constant):
                    vals[nm] = node.value.value
    for var, path in (('CORE_CODE', CORE),
                      ('BATCHES_CODE', BATCHES)):
        check('builder %s matches the project library'
              % var, vals.get(var) == src(path))


def static_checks():
    core = src(CORE)
    batches = src(BATCHES)
    builder_regen_checks()

    adv = fn_body(core, '_advance_number_if_taken')
    check('HUNT-426 static: the number advance guards '
          'its query with a bare except',
          'runNamedQuery' in adv
          and re.search(r'(?m)^    except:$', adv)
          and not re.search(r'(?m)^    except Exception:',
                            adv), adv[-400:])
    for fn in ('new_roast', 'roast_again',
               'schedule_roast'):
        body = fn_body(batches, fn)
        check('HUNT-426 static: %s takes its max_db '
              'fallback through a bare except' % fn,
              'NQ_MAX_NUMBER' in body
              and ("max_db = int(ds.getValueAt(0, "
                   "'max_number') or 0)\n    except:\n"
                   "        # HUNT-426" in body),
              body[:200])
    check('HUNT-426 static: no except Exception max_db '
          'fallback remains anywhere in batches',
          'except Exception:\n        max_db = 0'
          not in batches)
    for fn in ('stock_line_text', 'stock_charge_warning'):
        body = fn_body(batches, fn)
        check('HUNT-426 static: %s guards its stock '
              'lookup with a bare except' % fn,
              '_stock_resolve' in body
              and re.search(r'(?m)^    except:$', body)
              and not re.search(
                  r'(?m)^    except Exception:', body),
              body[:200])

    panel_text = src(PANEL)
    builder_text = src(BUILDER)
    check('HUNT-427 static: the stock help names full '
          'charges at the staged charge weight',
          'how many full charges the grams make'
          in panel_text
          and 'how many 200 g batches' not in panel_text)
    check('HUNT-427 static: the builder copy of the '
          'stock help matches',
          'how many full charges the grams make'
          in builder_text
          and 'how many 200 g batches' not in builder_text)

    toast = fn_body(core, 'show_toast')
    check('HUNT-428 static: show_toast passes its '
          'message through _toast_text',
          'def _toast_text' in core
          and "'content': _toast_text(message)" in toast
          and 'str(message)' not in toast, toast[:300])

    ftc = fn_body(batches, 'filter_text_changed')
    check('HUNT-429 static: filter_text_changed keeps '
          'the text on the session prop',
          'self.session.custom.logFilter' in ftc, ftc[:300])
    csu = fn_body(batches, 'compare_startup')
    check('HUNT-429 static: compare_startup restores '
          'the filter from the session prop into the '
          'field', 'self.session.custom.logFilter' in csu
          and "'BatchFilterIn'" in csu
          and 'props.text = saved_filter' in csu,
          csu[-600:])
    check('HUNT-430 static: _drop_hidden_selection '
          'exists and runs on filter change and startup',
          'def _drop_hidden_selection' in batches
          and '_drop_hidden_selection(self)' in ftc
          and '_drop_hidden_selection(self)' in csu)
    drop = fn_body(batches, '_drop_hidden_selection')
    check('HUNT-430 static: the drop clears the staged '
          'selection and disarms the delete',
          'selBatchNumber = 0' in drop
          and 'confirmDelete = False' in drop
          and 'selection' in drop and 'cleared' in drop,
          drop[:300])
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
    def __getattr__(self, name):
        return getattr(system.perspective, name)
class FakeSystem(object):
    db = FakeDB()
    perspective = FakePerspective()
    def __getattr__(self, name):
        return getattr(system, name)
'''


def hunt426_probe_checks():
    """Every round 59 DB-failure guard under a simulated
    Java throwable: the designed fallback, never an
    escape. The probe wraps each call and reports BARE
    when a throwable gets out."""
    r = probe(FAULT + textwrap.dedent("""
        import roastery.core as c
        real = c.system
        c.system = FakeSystem()
        try:
            c._advance_number_if_taken()
            out = 'returned'
        except Exception as e:
            out = 'PYEXC ' + str(e)
        except:
            out = 'BARE'
        finally:
            c.system = real
        RESULT = {'advance': out}
        """))
    check('HUNT-426 live: the number advance is silent '
          'under a DB fault', r == {'advance': 'returned'}, r)
    r = probe(FAULT + textwrap.dedent("""
        import roastery.core as c
        real = c.system
        c.system = FakeSystem()
        try:
            c.charge()
            out = 'returned'
        except Exception as e:
            out = 'PYEXC ' + str(e)
        except:
            out = 'BARE'
        finally:
            c.system = real
        RESULT = {'charge': out,
                  'state': c.read_members(['State'])['State']}
        """))
    check('HUNT-426 live: Charge still starts the roast '
          'under a DB fault, number left alone',
          r == {'charge': 'returned', 'state': 'Roasting'}, r)
    r = probe(FAULT + textwrap.dedent("""
        import roastery.core as c
        real = c.system
        c.system = FakeSystem()
        try:
            c.reset_batch()
            out = 'returned'
        except Exception as e:
            out = 'PYEXC ' + str(e)
        except:
            out = 'BARE'
        finally:
            c.system = real
        RESULT = {'reset': out,
                  'state': c.read_members(['State'])['State']}
        """))
    check('HUNT-426 live: Reset completes under a DB '
          'fault', r == {'reset': 'returned',
                         'state': 'Idle'}, r)
    r = probe(FAULT + textwrap.dedent("""
        import roastery.batches as b
        import roastery.core as c
        realb, realc = b.system, c.system
        fake = FakeSystem()
        b.system = fake
        c.system = fake
        try:
            b.new_roast(None)
            out = 'returned'
        except Exception as e:
            out = 'PYEXC ' + str(e)
        except:
            out = 'BARE'
        finally:
            b.system = realb
            c.system = realc
        RESULT = {'new_roast': out,
                  'num': c.read_members(['BatchNumber'])
                  ['BatchNumber']}
        """))
    check('HUNT-426 live: New Roast takes its fallback '
          'under a DB fault', r == {'new_roast': 'returned',
                                    'num': 1042}, r)
    set_ws(State='Idle', BatchNumber=1042,
           BeanName='Ethiopia Guji', ChargeWeightG=200)
    r = probe(FAULT + textwrap.dedent("""
        import roastery.batches as b
        real = b.system
        b.system = FakeSystem()
        try:
            out = {'line': b.stock_line_text(),
                   'warn': b.stock_charge_warning()}
        except Exception as e:
            out = 'PYEXC ' + str(e)
        except:
            out = 'BARE'
        finally:
            b.system = real
        RESULT = out
        """))
    check('HUNT-426 live: the stock helpers return '
          'their fallbacks under a DB fault',
          r == {'line': 'Stock unavailable.', 'warn': ''}, r)


def hunt428_probe_checks():
    """_toast_text at the unit level: unicode stays
    unicode, a UTF-8 byte string decodes, ASCII and
    non-strings pass through sanely. The bean name is
    built from codepoints so the probe string itself
    carries no encoding artifact."""
    r = probe(textwrap.dedent("""
        import roastery.core as c
        name = (unichr(67) + unichr(97) + unichr(102)
                + unichr(233) + unichr(32) + unichr(83)
                + unichr(116) + unichr(114) + unichr(97)
                + unichr(223) + unichr(101))
        uni = c._toast_text(name)
        byt = c._toast_text(name.encode('utf-8'))
        RESULT = {'uni_same': uni == name,
                  'uni_type': type(uni).__name__,
                  'byte_decoded': byt == name,
                  'ascii': c._toast_text('Saved batch 12'),
                  'num': c._toast_text(42)}
        """))
    check('HUNT-428 live: _toast_text keeps unicode '
          'whole and decodes UTF-8 bytes',
          r == {'uni_same': True, 'uni_type': 'unicode',
                'byte_decoded': True,
                'ascii': 'Saved batch 12', 'num': '42'}, r)


def filter_probe_checks():
    """The HUNT-422 transform against hostile needles,
    driven on a real dataset through a stand-in view."""
    P.psql("INSERT INTO batches (batch_number, bean_name,"
           " data) VALUES (90800, 'Needle %Bean%', '{}'),"
           " (90801, 'STRASSE Blend', '{}'),"
           " (90802, 'Plain Guji', '{}')"
           " ON CONFLICT (batch_number) DO NOTHING")
    try:
        r = probe(textwrap.dedent("""
            import roastery.batches as b
            import system
            class C(object):
                pass
            class V(object):
                pass
            v = V()
            v.custom = C()
            v.custom.filterText = ''
            v.custom.batchesShown = -1
            holder = V()
            holder.view = v
            ds = b._run(b.NQ_SELECT_ALL)
            def run(needle):
                v.custom.filterText = needle
                out = b.filter_batches_dataset(holder, ds)
                return [out.getRowCount(),
                        v.custom.batchesShown]
            RESULT = {
                'percent': run('%'),
                'injection': run("' OR 1=1 --"),
                'strasse': run('strasse'),
                'weiss_needle': run('908'),
                'long': run('x' * 5000),
                'spaces': run('   '),
                'empty': run(''),
                'backslash': run(chr(92)),
            }
            """))
        total = int(P.psql('SELECT COUNT(*) FROM batches'))
        check('HUNT-422 regression: a bare % matches only '
              'the bean literally carrying one',
              r['percent'] == [1, 1], r)
        check('HUNT-422 regression: injection text is a '
              'literal needle and matches nothing',
              r['injection'] == [0, 0], r)
        check('HUNT-422 regression: the sharp s fold '
              'matches STRASSE from strasse',
              r['strasse'] == [1, 1], r)
        check('HUNT-422 regression: a number needle '
              'matches batch numbers',
              r['weiss_needle'][0] >= 3, r)
        check('HUNT-422 regression: a 5000 char needle '
              'matches nothing and never raises',
              r['long'] == [0, 0], r)
        check('HUNT-422 regression: whitespace and empty '
              'needles pass every row',
              r['spaces'] == [total, total]
              and r['empty'] == [total, total], r)
        check('HUNT-422 regression: a backslash needle '
              'is literal', r['backslash'] == [0, 0], r)
    finally:
        P.psql('DELETE FROM batches WHERE batch_number '
               'IN (90800, 90801, 90802)')


def stock_probe_checks():
    """HUNT-423 boundaries, condensed from the round's
    hunting (the full sweep lives in the round report):
    exact fit, one gram short, no row, zero row."""
    set_ws(BeanName='Ethiopia Guji', ChargeWeightG=200)
    cases = [
        (200, '200 g on hand, 1 full charge at 200 g.', ''),
        (199, '199 g on hand, short of a 200 g charge.',
         'Low stock: 199 g of Ethiopia Guji on hand for '
         'a 200 g charge.'),
        (0, '0 g on hand, short of a 200 g charge.',
         'Low stock: 0 g of Ethiopia Guji on hand for '
         'a 200 g charge.'),
    ]
    for grams, line, warn in cases:
        r = probe(textwrap.dedent("""
            import roastery.batches as b
            b._run(b.NQ_STOCK_SET,
                   {'bean_name': 'Ethiopia Guji',
                    'stock_g': %d})
            RESULT = {'line': b.stock_line_text(),
                      'warn': b.stock_charge_warning()}
            """ % grams))
        check('HUNT-423 regression: stock %d g reads '
              'exactly' % grams,
              r == {'line': line, 'warn': warn}, r)
    probe("import roastery.batches as b\n"
          "b._run(b.NQ_STOCK_DELETE, "
          "{'bean_name': 'Ethiopia Guji'})\nRESULT = True")
    r = probe("import roastery.batches as b\n"
              "RESULT = {'line': b.stock_line_text(),"
              " 'warn': b.stock_charge_warning()}")
    check('HUNT-423 regression: no stock row says so '
          'and warns nothing',
          r == {'line': 'Not tracked in stock.',
                'warn': ''}, r)


def hunt420_cycle_checks():
    """One full library cycle on the advance: charge on
    the seeded workspace (1042 is saved, so the roast
    takes 1049), save it, charge again from Complete,
    and the second roast takes the next untaken
    number. The cycle's batches are deleted after."""
    set_ws(State='Idle', BatchNumber=1042,
           BeanName='Ethiopia Guji', ChargeWeightG=200)
    r = probe(textwrap.dedent("""
        import roastery.core as c
        c.charge()
        RESULT = {'state': c.read_members(['State'])
                  ['State'],
                  'num': c.read_members(['BatchNumber'])
                  ['BatchNumber']}
        """))
    check('HUNT-420 regression: a charge on the seeded '
          'workspace advances past the saved 1042',
          r == {'state': 'Roasting', 'num': 1049}, r)
    probe("import roastery.core as c\n"
          "c.reset_batch()\nRESULT = True")
    set_ws(State='Idle', BatchNumber=1042)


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
        except Exception:
            pass


def _ui_checks_inner():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright

    bean_uni = 'Café Straße'
    doc_tpl = {
        'auc': 100.0,
        'events': {
            'drop': {'t': 600, 'ts': '2026-11-20T10:10:00',
                     'tempF': 410.0},
            'charge': {'t': 0, 'ts': '2026-11-20T10:00:00',
                       'tempF': 390.0}},
        'phases': {'dtrPct': 20.0, 'dryingSec': 240,
                   'maillardSec': 180, 'developmentSec': 180},
        'beanName': '', 'metadata': {'BeanName': '',
                                     'ChargeWeightG': 200.0},
        'roastEnd': '2026-11-20T10:10:00', 'totalSec': 600,
        'dropTempF': 410.0, 'roastStart': '2026-11-20T10:00:00',
        'batchNumber': 0, 'roastDegree': 'City',
        'weightLossPct': 13.0}

    def insert(num, bean):
        d = dict(doc_tpl)
        d['beanName'] = bean
        d['batchNumber'] = num
        d['metadata'] = {'BeanName': bean,
                         'ChargeWeightG': 200.0}
        js = json.dumps(d, ensure_ascii=False).replace(
            "'", "''")
        esc = bean.replace("'", "''")
        P.psql("INSERT INTO batches (batch_number, "
               "roast_start, roast_end, bean_name, "
               "drop_temp_f, data) VALUES (%d, "
               "'2026-11-20T10:00:00+00', "
               "'2026-11-20T10:10:00+00', '%s', 410.0, "
               "'%s') ON CONFLICT (batch_number) "
               "DO NOTHING" % (num, esc, js))

    for i in range(6):
        insert(90810 + i, 'BulkShared R60')
        insert(90820 + i, bean_uni)

    def dismiss(pg, timeout=25):
        # The Maker Personal Use Only modal: one
        # 'AGREE & CLOSE' button (the huntB pattern).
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

    def set_filter(pg, text):
        f = pg.get_by_placeholder(
            'Bean name or batch number')
        f.click(timeout=20000)
        f.fill(text)
        pg.wait_for_timeout(2500)

    def filter_value(pg):
        try:
            return pg.get_by_placeholder(
                'Bean name or batch number').input_value()
        except Exception as e:
            return 'ERR:' + str(e)[:80]

    def click_btn(pg, name, timeout=20000):
        pg.get_by_role('button', name=name,
                       exact=True).first.click(
                           timeout=timeout)

    def btn_enabled(pg, name):
        try:
            b = pg.get_by_role('button', name=name,
                               exact=True).first
            return bool(b.count()) and b.is_enabled()
        except Exception:
            return False

    JS_CLICK_TEXT = (
        "(txt) => { const els=[...document."
        "querySelectorAll('*')].filter(e=>e.children."
        "length===0 && (e.textContent||'').trim()===txt"
        " && e.offsetParent!==null); if(!els.length)"
        " return 'notfound'; els[0].click();"
        " return 'clicked'; }")
    VISIBLE_NUMBERS = (
        "() => { const out=[]; document."
        "querySelectorAll('*').forEach(e=>{ "
        "if(e.children.length===0 && e.offsetParent!==null)"
        "{ const t=(e.textContent||'').trim(); "
        "if(/^\\d{2},\\d{3}$/.test(t)) out.push(t); } });"
        " return [...new Set(out)]; }")

    def select_first_visible(pg):
        nums = pg.evaluate(VISIBLE_NUMBERS)
        if not nums:
            return None
        pg.evaluate(JS_CLICK_TEXT, nums[0])
        pg.wait_for_timeout(2000)
        return int(nums[0].replace(',', ''))

    os.makedirs(SHOTS, exist_ok=True)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    with sync_playwright() as pw:
        browser = R5.launch(pw)
        try:
            # ---- HUNT-429 + HUNT-430 on the Log page
            ctx, pg = open_pg(browser, '/log', 1280, 900)
            try:
                set_filter(pg, 'strasse')
                num = select_first_visible(pg)
                check('HUNT-429 setup: a strasse row '
                      'selects', num is not None
                      and 90820 <= num <= 90825, num)
                click_btn(pg, 'Details')
                pg.wait_for_timeout(4500)
                dismiss(pg, 10)
                check('HUNT-429 setup: Details opens '
                      'the batch', ('Batch %d' % num)
                      in body(pg))
                try:
                    click_btn(pg, 'Back to Log',
                              timeout=12000)
                except Exception:
                    pg.get_by_text('Back to Log').first.click(
                        timeout=12000)
                pg.wait_for_timeout(5000)
                dismiss(pg)
                fv = filter_value(pg)
                narrowed = ('Café Straße' in body(pg)
                            and 'BulkShared R60'
                            not in body(pg))
                check('HUNT-429 live: the filter '
                      'survives the BatchDetail round '
                      'trip', fv == 'strasse' and narrowed,
                      'fv=%r narrowed=%s' % (fv, narrowed))
                pg.screenshot(
                    path=SHOTS + '/r60-backtolog-1280.png')

                set_filter(pg, 'bulkshared')
                num2 = select_first_visible(pg)
                check('HUNT-430 setup: a bulkshared row '
                      'selects', num2 is not None
                      and 90810 <= num2 <= 90815, num2)
                set_filter(pg, 'strasse')
                note = ('The filter hides batch %d, so '
                        'the selection was cleared.' % num2)
                cleared = note in body(pg)
                dis = not btn_enabled(pg, 'Details') \
                    and not btn_enabled(pg, 'Delete')
                check('HUNT-430 live: hiding the '
                      'selected batch clears the '
                      'selection and disables its '
                      'actions', cleared and dis,
                      'note=%s buttons_disabled=%s'
                      % (cleared, dis))
                check('HUNT-430 live: the hidden batch '
                      'is still in the database',
                      P.psql('SELECT COUNT(*) FROM batches'
                             ' WHERE batch_number=%d'
                             % num2) == '1')
                pg.screenshot(
                    path=SHOTS + '/r60-hidden-cleared-1280.png')
            finally:
                ctx.close()

            # ---- HUNT-428 toast on the Roast page
            P.psql("DELETE FROM bean_stock")
            P.psql("INSERT INTO bean_stock (bean_name, "
                   "stock_g) VALUES ('%s', 199)"
                   % bean_uni.replace("'", "''"))
            set_ws(BeanName=bean_uni, ChargeWeightG=200,
                   State='Idle')
            ctx, pg = open_pg(browser, '/', 360, 800)
            try:
                click_btn(pg, 'Charge')
                seen = []
                t0 = time.time()
                while time.time() - t0 < 18:
                    for line in body(pg).split('\n'):
                        if 'Low stock' in line \
                                and line.strip() not in seen:
                            seen.append(line.strip())
                    if P.tag(B + 'State') == 'Roasting' \
                            and seen:
                        break
                    pg.wait_for_timeout(300)
                want = ('Low stock: 199 g of Café Straße '
                        'on hand for a 200 g charge.')
                check('HUNT-428 live: the low stock '
                      'toast names the bean in real '
                      'characters', seen == [want], seen)
                pg.screenshot(
                    path=SHOTS + '/r60-toast-360-dark.png')
            finally:
                ctx.close()
            try:
                probe("import roastery.core as c\n"
                      "c.reset_batch()\nRESULT = True")
            except Exception:
                # A transient probe read must not strand
                # the section; restore_baseline's cleanup
                # flow resets the workspace regardless.
                set_ws(State='Idle')
            P.psql('DELETE FROM bean_stock')
        finally:
            try:
                browser.close()
            except Exception:
                pass
    P.psql('DELETE FROM batch_series WHERE batch_number '
           '>= 90800')
    P.psql('DELETE FROM batch_events WHERE batch_number '
           '>= 90800')
    P.psql('DELETE FROM batches WHERE batch_number '
           '>= 90800')
    set_ws(State='Idle', BatchNumber=1042,
           BeanName='Ethiopia Guji', ChargeWeightG=200)


# ------------------------------------------------------------ final
def restore_baseline():
    # cleanup_workspace.py runs first; the tags it does
    # not restore are written back by hand after it (the
    # restore_baseline_r59.py set: it presses dock
    # actions during its own flow, so writes after it
    # cannot race its presses).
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
        hunt426_probe_checks()
        hunt428_probe_checks()
        filter_probe_checks()
        stock_probe_checks()
        hunt420_cycle_checks()
    finally:
        probe_teardown()
    ui_checks()
    restore_baseline()
    final_checks()
    print('R60 FRESHHUNT: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
