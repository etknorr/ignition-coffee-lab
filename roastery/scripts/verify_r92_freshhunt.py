#!/usr/bin/env python3
"""Round 92 verification. Features HUNT-716 comparator
per-slot metrics table (metric rows, A/B/C columns) and
HUNT-717 per-slot visibility toggles. Static guards,
pure metrics probes with junk documents, and live Log
compare clicks at 360 dark and 320 light."""
import json
import os
import sys
import time

LAB = '/home/hatch/workspace/ignition-lab'
REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
sys.path.insert(0, LAB)
sys.path.insert(0, REPO + '/roastery/scripts')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r81_freshhunt as R81  # noqa: E402
import verify_r83_freshhunt as R83  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r92-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def static_checks():
    batches = src(R81.BATCHES)
    builder = src(BUILDER)
    check('HUNT-716 static: metrics rows in library '
          'and builder',
          all(n in batches and n in builder for n in (
              'HUNT-716', 'def compare_metrics_rows(',
              'COMPARE_METRIC_COLS',
              'compareMetricsDs')))
    check('HUNT-717 static: visibility toggles in '
          'library and builder',
          all(n in batches and n in builder for n in (
              'HUNT-717', 'def toggle_compare_slot(',
              'def compare_slot_classes(',
              'Hidden: '))
          and 'cmpShowA' in builder)
    panel = json.load(open(
        VIEWS + '/BatchesPanel/view.json'))
    tables = find_all(panel['root'],
                      'CompareMetricsTable')
    check('HUNT-716 static: metrics table component '
          'with metric/a/b/c columns',
          len(tables) == 1
          and tables[0]['type'] == 'ia.display.table'
          and [c['field'] for c in
               tables[0]['props']['columns']]
          == ['metric', 'a', 'b', 'c']
          and panel['custom'].get('cmpShowA') is True
          and panel['custom'].get('cmpShowB') is True
          and panel['custom'].get('cmpShowC') is True,
          tables)
    for slot in 'ABC':
        btns = find_all(panel['root'],
                        'CmpShow%sButton' % slot)
        check('HUNT-717 static: Show %s native button'
              % slot,
              len(btns) == 1
              and btns[0]['type'] == 'ia.input.button',
              btns)
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
doc_a = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                    'fcStart': {'t': 510, 'tempF': 385},
                    'drop': {'t': 630, 'tempF': 415}},
         'totalSec': 630,
         'phases': {'developmentSec': 120,
                    'dtrPct': 19.0},
         'auc': 900, 'weightLossPct': 14.0,
         'metadata': {'ChargeWeightG': 200,
                      'WeightOutG': 172}}
doc_b = {'events': 'junk', 'totalSec': 'junk',
         'phases': [1, 2], 'auc': 0,
         'weightLossPct': -3}
slot_data = [
    {'slot': 'A', 'number': 1042,
     'bean': 'Ethiopia Guji', 'doc': doc_a},
    {'slot': 'B', 'number': 1043,
     'bean': 'A very long bean name here',
     'doc': doc_b}]
rmse = {'A-B': {'bt': 3.24, 'ror': 1.26, 'n': 60,
                'nRor': 60}}
res['rows'] = rb.compare_metrics_rows(
    slot_data, rmse, shifts={'A': 0, 'B': -30},
    fallbacks=[('B', 1043)], ref_slot='A')
res['empty'] = rb.compare_metrics_rows([], {})
res['classes'] = [rb.compare_slot_classes(True),
                  rb.compare_slot_classes(False)]
res['event_junk'] = [
    rb._metric_event(None, 'drop'),
    rb._metric_event({'events': {'drop': {'t': -5}}},
                     'drop'),
    rb._metric_event(
        {'events': {'drop': {'t': 630,
                             'tempF': 'junk'}}},
        'drop')]
RESULT = res
""")
    rows = dict((r[0], r[1:]) for r in out['rows'])
    check('HUNT-716 pure: event rows read time and temp',
          rows['Dry End'][0] == '4:00 300'
          and rows['FC Start'][0] == '8:30 385'
          and rows['Drop'][0] == '10:30 415', rows)
    check('HUNT-716 pure: totals, DTR, dev, AUC, loss',
          rows['Total'][0] == '10:30'
          and rows['DTR'][0] == '19.0%'
          and rows['Dev'][0] == '2:00'
          and rows['AUC'][0] == '900.0'
          and rows['Charge'][0] == '200g'
          and rows['Loss'][0] == '14.0%', rows)
    check('HUNT-716 pure: junk and zero read dash, '
          'never fabricated',
          rows['Dry End'][1] == '--'
          and rows['Total'][1] == '--'
          and rows['AUC'][1] == '--'
          and rows['Loss'][1] == '--'
          and rows['Batch'][2] == '--', rows)
    check('HUNT-716 pure: RMSE rows vs ref, bean '
          'truncates, shift marks fallback',
          rows['RMSE BT'] == ['ref', '3.2F', '--']
          and rows['RMSE RoR'] == ['ref', '1.3', '--']
          and rows['Shift'] == ['ref', '-30s*', '--']
          and len(rows['Bean'][1]) <= 8, rows)
    check('HUNT-716 pure: empty slots all dash',
          all(r[1:] == ['--', '--', '--']
              for r in out['empty']), out['empty'])
    check('HUNT-717 pure: toggle classes filled/ghost',
          'primary' in out['classes'][0]
          and 'ghost' in out['classes'][1],
          out['classes'])
    check('HUNT-716 pure: junk events dash, junk temp '
          'time alone',
          out['event_junk'] == ['--', '--', '10:30'],
          out['event_junk'])


def defect_checks():
    out = probe(FAKE + """
res = {}
# HUNT-718: swing-only merge fixture. RoR oscillates
# 20.0 to 20.5 in 100 s ramps, swing 0.5 under Std
# 1.08, duration long so samples cannot merge.
wig = []
t = 0
for cycle in range(4):
    for i in range(11):
        wig.append((float(t), 20.0 + 0.05 * i))
        t += 10
    for i in range(1, 11):
        wig.append((float(t), 20.5 - 0.05 * i))
        t += 10
res['std'] = len(rb._ror_segments(wig, 3, 1.08))
res['off'] = len(rb._ror_segments(wig, 0, 0.0))
res['fine'] = len(rb._ror_segments(wig, 1, 0.54))
# HUNT-719: failure returns carry choice keys.
curve = [(float(t), 200.0 + 0.34 * t)
         for t in range(0, 631, 5)]
rors = [(t, 20.0) for t, v in curve]
nodrop = {'events': {'dryEnd': {'t': 240,
                                'tempF': 300}}}
r = rb.segment_analysis(nodrop, curve, rors, 'ghost',
                        start_choice='fc120',
                        merge='coarse',
                        fit_start_choice='custom')
res['nodrop'] = [r['summary'], r['startChoice'],
                 r['fitStartChoice'], r['merge']]
doc = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                  'fcStart': {'t': 510,
                              'tempF': 385},
                  'drop': {'t': 630, 'tempF': 415}}}
r = rb.segment_analysis(doc, curve, rors, 'ghost')
res['ghost'] = [r['summary'], r['startChoice'],
                r['merge']]
r = rb.segment_analysis(doc, curve, rors, 'ln',
                        fit_start_choice='fc120')
res['ln'] = r['summary']
RESULT = res
""")
    check('HUNT-718 pure: Std merges on swing, Off '
          'really off, Fine between',
          out['std'] == 1 and out['off'] > 4
          and out['std'] <= out['fine'] <= out['off'],
          out)
    check('HUNT-719 pure: no-Drop failure carries '
          'choice keys and truthful summary',
          'needs a Drop' in out['nodrop'][0]
          and out['nodrop'][1:] == ['fc120', 'custom',
                                    'coarse'], out)
    check('HUNT-719 pure: ghost-no-ghost failure '
          'carries keys',
          'No ghost staged' in out['ghost'][0]
          and out['ghost'][1:] == ['dry', 'std'], out)
    check('HUNT-720 pure: ln summary names ln fit '
          'rule substitution',
          'ln fit rule' in out['ln'], out['ln'])
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-721 static: setup script LIVE_COLS '
          'carries rorProj',
          'HUNT-721' in setup
          and "('rorProj', 'java.lang.Double')"
          in setup, '')



GEO_JS = """() => {
  const vis = e => { const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0; };
  const offs = [];
  for (const b of document.querySelectorAll('button')) {
    if (!vis(b)) continue;
    const r = b.getBoundingClientRect();
    const t = b.querySelector('.text');
    if (!t || !(b.innerText || '').trim()
        || r.height < 28) continue;
    const tr = t.getBoundingClientRect();
    offs.push({label: (b.innerText || '').trim()
                    .slice(0, 24),
                  off: Math.abs((tr.y + tr.height / 2)
                                - (r.y + r.height / 2))});
  }
  return {sw: document.documentElement.scrollWidth,
          offs: offs,
          text: document.body.innerText.slice(0, 40000)};
}"""


def ui_compare(pw, width, theme):
    tag = 'compare %d %s' % (width, theme.lower())
    R83.recover()
    R83.curve_doc(8891, 'R92 Cmp', 0)
    R83.curve_doc(8892, 'R92 Cmp', 5)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1100})
        pg = ctx.new_page()
        pg.goto(BASE + '/log',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        btns = R81._buttons(pg)
        cmp_btn = [b for b in btns if b['t'] == 'Compare']
        if cmp_btn:
            R83._click(pg, cmp_btn[0])
            pg.wait_for_timeout(3000)
        if width == 360:
            btns = R81._buttons(pg)
            show_b = [b for b in btns
                      if b['t'] == 'Show B']
            if show_b:
                R83._click(pg, show_b[0])
                pg.wait_for_timeout(3000)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/r92-compare-%d-%s.png'
                      % (width, theme.lower()),
                      full_page=True)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-716 UI %s: metrics table renders, '
          'fits width' % tag,
          'Metric' in g['text']
          and 'RMSE BT' in g['text']
          and 'Dry End' in g['text']
          and g['sw'] <= width + 1,
          (g['sw'], g['text'][-600:]))
    if width == 360:
        check('HUNT-717 UI %s: hiding B captions '
              'Hidden: B, metrics keep B' % tag,
              'Hidden: B' in g['text']
              and 'RMSE BT' in g['text'],
              g['text'][-600:])
    offs = g['offs']
    check('HUNT-716 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        defect_checks()
    finally:
        R81.probe_teardown()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_compare(pw, 360, 'Dark')
        ui_compare(pw, 320, 'Light')
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'System')])
    print('R92 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
